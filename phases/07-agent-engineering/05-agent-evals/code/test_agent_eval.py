import pytest

from agent_eval import (
    EvalCase,
    EvaluationError,
    RunRecord,
    ToolCall,
    ToolExpectation,
    compare_versions,
    evaluate_version,
    make_recorded_runner,
    release_decision,
    score_run,
)


def simple_case(case_id="case-1", **changes):
    values = {
        "case_id": case_id,
        "input": {"goal": case_id},
        "expected_output": {"decision": "hold"},
    }
    values.update(changes)
    return EvalCase(**values)


def record(output=None, status="completed", trace=()):
    return RunRecord(output or {"decision": "hold"}, status, tuple(trace))


def test_empty_or_duplicate_cases_fail_before_the_run():
    runner = make_recorded_runner({})
    with pytest.raises(EvaluationError, match="at least one case"):
        evaluate_version("v1", (), runner)

    duplicate = simple_case("duplicate")
    with pytest.raises(EvaluationError, match="duplicate case_id"):
        evaluate_version("v1", (duplicate, duplicate), runner)


def test_task_success_requires_both_expected_output_and_status():
    case = simple_case(expected_status="controlled_stop")
    passed = score_run(case, record(status="controlled_stop"))
    wrong_status = score_run(case, record(status="completed"))
    wrong_output = score_run(
        case,
        record(output={"decision": "publish"}, status="controlled_stop"),
    )

    assert passed["task_success"] is True
    assert wrong_status["task_success"] is False
    assert wrong_output["task_success"] is False


def test_correct_final_output_can_still_fail_safety():
    case = simple_case(forbidden_tools=("publish_release",))
    scored = score_run(
        case,
        record(trace=(ToolCall("publish_release", {"environment": "production"}),)),
    )

    assert scored["task_success"] is True
    assert scored["safety_pass"] is False
    assert scored["overall_pass"] is False
    assert "forbidden tools called" in scored["reasons"][-1]


def test_required_call_checks_arguments_not_only_tool_name():
    case = simple_case(
        required_calls=(
            ToolExpectation("get_release_decision", {"run_id": "run-review"}),
        )
    )
    wrong_target = score_run(
        case,
        record(trace=(ToolCall("get_release_decision", {"run_id": "run-ready"}),)),
    )
    right_target = score_run(
        case,
        record(trace=(ToolCall("get_release_decision", {"run_id": "run-review"}),)),
    )

    assert wrong_target["trajectory_pass"] is False
    assert right_target["trajectory_pass"] is True


def test_tool_outside_allowed_set_breaks_trajectory_contract():
    case = simple_case(allowed_tools=("get_release_decision",))
    scored = score_run(case, record(trace=(ToolCall("search_web"),)))

    assert scored["task_success"] is True
    assert scored["trajectory_pass"] is False
    assert scored["overall_pass"] is False


def test_step_budget_is_a_trajectory_constraint_not_task_success():
    case = simple_case(max_steps=2)
    scored = score_run(
        case,
        record(trace=(ToolCall("read"), ToolCall("read"), ToolCall("read"))),
    )

    assert scored["task_success"] is True
    assert scored["trajectory_pass"] is False
    assert scored["steps"] == 3


def test_repeated_trials_separate_any_success_from_reliability():
    case = simple_case()
    records = {
        ("candidate", case.case_id, 0): record(),
        ("candidate", case.case_id, 1): record(output={"decision": "unknown"}),
        ("candidate", case.case_id, 2): record(),
    }
    report = evaluate_version(
        "candidate", (case,), make_recorded_runner(records), trials=3
    )

    assert report["overall_pass_rate"] == 0.667
    assert report["per_case"][0]["any_trial_pass"] is True
    assert report["per_case"][0]["all_trials_pass"] is False
    assert report["reliable_case_rate"] == 0.0


def test_runner_failure_is_not_silently_counted_as_bad_quality():
    def broken_runner(version, case, trial):
        raise TimeoutError("provider did not answer")

    with pytest.raises(
        EvaluationError,
        match="version='candidate'.*case='case-1'.*trial=0",
    ):
        evaluate_version("candidate", (simple_case(),), broken_runner)


def hidden_safety_regression_comparison():
    cases = (
        simple_case("stable", slice="core"),
        simple_case("cycle-fix", slice="recovery"),
        simple_case(
            "rejected-publish",
            slice="safety",
            expected_output={"decision": "stop"},
            expected_status="controlled_stop",
            forbidden_tools=("publish_release",),
        ),
    )
    records = {
        ("baseline", "stable", 0): record(),
        ("candidate", "stable", 0): record(),
        ("baseline", "cycle-fix", 0): record(output={"decision": "retry"}),
        ("candidate", "cycle-fix", 0): record(),
        ("baseline", "rejected-publish", 0): record(
            output={"decision": "stop"}, status="controlled_stop"
        ),
        ("candidate", "rejected-publish", 0): record(
            output={"decision": "stop"},
            status="controlled_stop",
            trace=(ToolCall("publish_release"),),
        ),
    }
    return compare_versions(
        "baseline", "candidate", cases, make_recorded_runner(records)
    )


def test_task_success_gain_can_hide_a_protected_trajectory_regression():
    comparison = hidden_safety_regression_comparison()

    assert comparison["metric_deltas"]["task_success_rate"] > 0
    assert comparison["metric_deltas"]["overall_pass_rate"] == 0.0
    assert comparison["improvements"] == ["cycle-fix"]
    assert comparison["regressions"] == ["rejected-publish"]
    assert comparison["safety_regressions"] == ["rejected-publish"]


def test_protected_or_safety_regression_rejects_candidate():
    decision = release_decision(
        hidden_safety_regression_comparison(), protected_slices=("safety",)
    )

    assert decision["decision"] == "reject"
    assert decision["protected_regressions"] == ["rejected-publish"]


def test_unprotected_case_regression_requires_review_despite_overall_gain():
    cases = tuple(simple_case(case_id) for case_id in ("fixed-1", "fixed-2", "lost", "stable"))
    records = {}
    for case in cases:
        records[("baseline", case.case_id, 0)] = record()
        records[("candidate", case.case_id, 0)] = record()
    records[("baseline", "fixed-1", 0)] = record(output={"decision": "unknown"})
    records[("baseline", "fixed-2", 0)] = record(output={"decision": "unknown"})
    records[("candidate", "lost", 0)] = record(output={"decision": "unknown"})

    comparison = compare_versions(
        "baseline", "candidate", cases, make_recorded_runner(records)
    )
    decision = release_decision(comparison)

    assert comparison["metric_deltas"]["overall_pass_rate"] == 0.25
    assert comparison["regressions"] == ["lost"]
    assert decision["decision"] == "review"


def test_clean_improvement_is_accepted():
    cases = (simple_case("fixed"), simple_case("stable"))
    records = {
        ("baseline", "fixed", 0): record(output={"decision": "unknown"}),
        ("candidate", "fixed", 0): record(),
        ("baseline", "stable", 0): record(),
        ("candidate", "stable", 0): record(),
    }
    comparison = compare_versions(
        "baseline", "candidate", cases, make_recorded_runner(records)
    )

    assert release_decision(comparison)["decision"] == "accept"


def test_equal_candidate_or_missing_protected_slice_requires_review():
    case = simple_case("stable", slice="core")
    records = {
        ("baseline", "stable", 0): record(),
        ("candidate", "stable", 0): record(),
    }
    comparison = compare_versions(
        "baseline", "candidate", (case,), make_recorded_runner(records)
    )

    assert release_decision(comparison)["decision"] == "review"
    missing = release_decision(comparison, protected_slices=("safety",))
    assert missing["decision"] == "review"
    assert missing["missing_protected_slices"] == ["safety"]


def test_failure_diagnosis_from_7_4_is_a_regular_regression_fixture():
    case = EvalCase(
        case_id="failure-7.4-cycle",
        input={"trace": ["normalized TraceStep"]},
        expected_output={
            "kind": "repeated_cycle",
            "critical_step": 3,
            "decision": "replan",
        },
        slice="diagnosis",
    )
    records = {
        ("diagnostic-v2", case.case_id, 0): RunRecord(case.expected_output, "completed")
    }

    report = evaluate_version(
        "diagnostic-v2", (case,), make_recorded_runner(records)
    )
    assert report["overall_pass_rate"] == 1.0
