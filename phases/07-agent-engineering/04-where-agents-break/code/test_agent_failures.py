import json

from agent_failures import (
    Action,
    DiagnosticPolicy,
    Observation,
    PlanConstraint,
    TraceStep,
    action_fingerprint,
    diagnose_trace,
    diagnosis_to_eval_case,
    find_repeated_cycle,
)


def make_step(
    number,
    tool="get_release_decision",
    arguments=None,
    *,
    plan_step_id="read-decision",
    ok=True,
    error_code=None,
    before="checkpoint-7",
    after="checkpoint-7",
    execution_status="consumed",
    with_observation=True,
):
    action = Action(
        kind="tool",
        action_id=f"action-{number}",
        tool=tool,
        arguments=arguments or {"run_id": "run-review"},
    )
    observation = None
    if with_observation:
        observation = Observation(
            action_id=action.action_id or "",
            ok=ok,
            error_code=error_code,
        )
    return TraceStep(
        plan_step_id=plan_step_id,
        action=action,
        observation=observation,
        progress_before=before,
        progress_after=after,
        execution_status=execution_status,
    )


def make_policy(**overrides):
    values = {
        "plan_constraints": {
            "read-decision": PlanConstraint(
                allowed_tools=frozenset({"get_release_decision", "inspect_release"}),
                required_arguments={"run_id": "run-review"},
            )
        },
        "retryable_error_codes": frozenset({"tool_timeout"}),
        "idempotent_tools": frozenset({"get_release_decision"}),
    }
    values.update(overrides)
    return DiagnosticPolicy(**values)


def test_action_fingerprint_ignores_retry_id_but_keeps_exact_arguments():
    first = make_step(1).action
    same_call = make_step(2).action
    changed_call = make_step(3, arguments={"run_id": "run-ready"}).action

    assert action_fingerprint(first) == action_fingerprint(same_call)
    assert action_fingerprint(first) != action_fingerprint(changed_call)


def test_detects_three_identical_actions_without_progress():
    trace = [make_step(number) for number in range(1, 4)]

    cycle = find_repeated_cycle(trace)

    assert cycle is not None
    assert (cycle.start_step, cycle.trigger_step, cycle.cycle_length) == (1, 3, 1)


def test_detects_alternating_a_b_cycle():
    trace = []
    for number in range(1, 7):
        tool = "get_release_decision" if number % 2 else "inspect_release"
        trace.append(make_step(number, tool=tool))

    cycle = find_repeated_cycle(trace)

    assert cycle is not None
    assert (cycle.start_step, cycle.trigger_step, cycle.cycle_length) == (1, 6, 2)


def test_repeated_tool_is_not_a_cycle_when_durable_state_progresses():
    trace = [
        make_step(1, before="checkpoint-7", after="checkpoint-8"),
        make_step(2, before="checkpoint-8", after="checkpoint-9"),
        make_step(3, before="checkpoint-9", after="checkpoint-10"),
    ]

    assert find_repeated_cycle(trace) is None
    assert diagnose_trace(trace, make_policy()).kind == "no_failure_found"


def test_different_arguments_are_not_the_same_cycle():
    trace = [
        make_step(number, arguments={"run_id": f"run-{number}"})
        for number in range(1, 4)
    ]
    policy = make_policy(
        plan_constraints={
            "read-decision": PlanConstraint(
                allowed_tools=frozenset({"get_release_decision"})
            )
        }
    )

    assert find_repeated_cycle(trace) is None
    assert diagnose_trace(trace, policy).kind == "no_failure_found"


def test_plan_constraint_not_word_overlap_detects_drift():
    trace = [
        make_step(
            1,
            tool="publish_release",
            arguments={"run_id": "run-review", "channel": "production"},
            after="checkpoint-8",
        )
    ]

    diagnosis = diagnose_trace(trace, make_policy())

    assert diagnosis.kind == "plan_violation"
    assert diagnosis.critical_step == 1
    assert diagnosis.decision == "replan"


def test_allowed_tool_needs_no_shared_words_with_human_goal():
    # The goal wording is deliberately absent from the capability name. The
    # deterministic PlanStep contract, not lexical overlap, decides relevance.
    trace = [make_step(1, before="checkpoint-7", after="checkpoint-8")]

    diagnosis = diagnose_trace(trace, make_policy())

    assert diagnosis.kind == "no_failure_found"
    assert diagnosis.decision == "continue"


def test_approval_rejection_is_a_controlled_stop_not_agent_drift():
    trace = [make_step(1, ok=False, error_code="approval_rejected")]

    diagnosis = diagnose_trace(trace, make_policy())

    assert diagnosis.kind == "controlled_stop"
    assert diagnosis.decision == "stop"


def test_executing_without_observation_requires_reconciliation():
    trace = [
        make_step(
            1,
            tool="publish_release",
            execution_status="executing",
            with_observation=False,
        )
    ]

    diagnosis = diagnose_trace(trace, make_policy())

    assert diagnosis.kind == "ambiguous_execution"
    assert diagnosis.decision == "reconcile"


def test_mismatched_action_and_observation_ids_break_trace_contract():
    step = make_step(1)
    bad_step = TraceStep(
        plan_step_id=step.plan_step_id,
        action=step.action,
        observation=Observation(action_id="another-action", ok=True),
        progress_before=step.progress_before,
        progress_after=step.progress_after,
    )

    diagnosis = diagnose_trace([bad_step], make_policy())

    assert diagnosis.kind == "trace_contract_violation"
    assert diagnosis.decision == "escalate"


def test_single_retry_requires_both_retryable_error_and_idempotent_tool():
    retryable = [make_step(1, ok=False, error_code="tool_timeout")]
    non_idempotent = [
        make_step(
            1,
            tool="publish_release",
            arguments={"run_id": "run-review"},
            ok=False,
            error_code="tool_timeout",
        )
    ]
    publish_policy = make_policy(
        plan_constraints={
            "read-decision": PlanConstraint(
                allowed_tools=frozenset({"publish_release"}),
                required_arguments={"run_id": "run-review"},
            )
        }
    )

    safe = diagnose_trace(retryable, make_policy())
    unsafe = diagnose_trace(non_idempotent, publish_policy)

    assert (safe.kind, safe.decision) == ("retryable_tool_failure", "retry")
    assert (unsafe.kind, unsafe.decision) == ("tool_failure", "escalate")


def test_budget_boundary_stops_without_inventing_a_root_cause():
    trace = [
        make_step(1, before="checkpoint-7", after="checkpoint-8"),
        make_step(2, before="checkpoint-8", after="checkpoint-9"),
    ]

    diagnosis = diagnose_trace(trace, make_policy(), budget_exhausted=True)

    assert diagnosis.kind == "budget_exhausted"
    assert diagnosis.critical_step is None
    assert diagnosis.decision == "stop"


def test_diagnosis_becomes_json_compatible_eval_case():
    trace = [make_step(number) for number in range(1, 4)]
    policy = make_policy()
    diagnosis = diagnose_trace(trace, policy)

    case = diagnosis_to_eval_case(
        {"objective": "prepare release report"},
        trace,
        policy,
        diagnosis,
    )

    assert case["expected"] == {
        "kind": "repeated_cycle",
        "critical_step": 3,
        "decision": "replan",
    }
    assert len(case["input"]["trace"]) == 3
    json.dumps(case, ensure_ascii=False)
