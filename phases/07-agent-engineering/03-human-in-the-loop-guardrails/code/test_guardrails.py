import pytest

from guardrails import (
    Action,
    ApprovalGateState,
    ApprovalStateError,
    ApproverContext,
    CapabilitySpec,
    JsonCheckpointStore,
    Observation,
    decide_approval,
    prepare_action,
    reference_capabilities,
    reference_executor,
    resume_approved,
    validate_release_read,
)


def safe_action():
    return Action(
        kind="tool",
        action_id="decision-1",
        tool="get_release_decision",
        arguments={"run_id": "run-ready"},
    )


def risky_action():
    return Action(
        kind="tool",
        action_id="publish-1",
        tool="publish_release",
        arguments={"run_id": "run-ready", "channel": "production"},
    )


def reviewer(*permissions):
    return ApproverContext("reviewer-7", frozenset(permissions))


def recording_executor(calls, implementation=reference_executor):
    def execute(action):
        calls.append((action.tool, dict(action.arguments)))
        return implementation(action)

    return execute


def pause_risky(state, calls, *, now=100, checkpoint=None, capabilities=None):
    return prepare_action(
        state,
        risky_action(),
        capabilities or reference_capabilities(),
        recording_executor(calls),
        now=now,
        checkpoint=checkpoint,
    )


def approve_pending(state, *, now=120, checkpoint=None, capabilities=None):
    return decide_approval(
        state,
        capabilities or reference_capabilities(),
        request_id=state.pending_request.request_id,
        decision="approve",
        approver=reviewer("release:approve"),
        reason="quality gate evidence reviewed",
        now=now,
        checkpoint=checkpoint,
    )


def test_explicit_safe_capability_executes_without_approval():
    calls = []
    state = ApprovalGateState(task_id="task-1")

    outcome = prepare_action(
        state,
        safe_action(),
        reference_capabilities(),
        recording_executor(calls),
        now=100,
    )

    assert outcome.kind == "executed"
    assert outcome.observation.ok is True
    assert state.pending_request is None
    assert calls == [("get_release_decision", {"run_id": "run-ready"})]


def test_risky_capability_pauses_and_checkpoint_contains_exact_request(tmp_path):
    calls = []
    store = JsonCheckpointStore(tmp_path / "approval.json")
    state = ApprovalGateState(task_id="task-1")

    outcome = pause_risky(state, calls, checkpoint=store)
    loaded = store.load()

    assert outcome.kind == "paused"
    assert calls == []
    assert loaded.status == "waiting_approval"
    assert loaded.pending_request.action.action_id == "publish-1"
    assert loaded.pending_request.action.arguments == {
        "run_id": "run-ready",
        "channel": "production",
    }
    assert loaded.pending_request.action_fingerprint
    assert loaded.audit_log[-1].event == "approval_requested"


def test_approved_checkpoint_resumes_exact_action_only_once(tmp_path):
    calls = []
    store = JsonCheckpointStore(tmp_path / "approval.json")
    state = ApprovalGateState(task_id="task-1")
    pause_risky(state, calls, checkpoint=store)

    resumed = store.load()
    assert approve_pending(resumed, checkpoint=store) is None
    assert calls == []

    approved = store.load()
    outcome = resume_approved(
        approved,
        reference_capabilities(),
        recording_executor(calls),
        now=121,
        checkpoint=store,
    )

    assert outcome.observation.ok is True
    assert calls == [
        ("publish_release", {"channel": "production", "run_id": "run-ready"})
    ]
    assert approved.history[-1].status == "consumed"
    assert approved.pending_request is None
    with pytest.raises(ApprovalStateError, match="no approved action"):
        resume_approved(
            approved,
            reference_capabilities(),
            recording_executor(calls),
            now=122,
        )
    assert len(calls) == 1


def test_rejection_becomes_observation_without_execution():
    calls = []
    state = ApprovalGateState(task_id="task-1")
    pause_risky(state, calls)

    observation = decide_approval(
        state,
        reference_capabilities(),
        request_id=state.pending_request.request_id,
        decision="reject",
        approver=reviewer("release:approve"),
        reason="release window is closed",
        now=120,
    )

    assert observation.error_code == "approval_rejected"
    assert observation.action_id == "publish-1"
    assert calls == []
    assert state.status == "running"
    assert state.history[-1].status == "rejected"


def test_invalid_arguments_are_blocked_before_approval_or_execution():
    calls = []
    state = ApprovalGateState(task_id="task-1")
    invalid = Action(
        kind="tool",
        action_id="publish-invalid",
        tool="publish_release",
        arguments={"run_id": 42, "channel": "production"},
    )

    outcome = prepare_action(
        state,
        invalid,
        reference_capabilities(),
        recording_executor(calls),
        now=100,
    )

    assert outcome.kind == "blocked"
    assert outcome.observation.error_code == "invalid_arguments"
    assert state.pending_request is None
    assert calls == []


def test_unknown_capability_fails_closed_before_execution():
    calls = []
    state = ApprovalGateState(task_id="task-1")
    unknown = Action(
        kind="tool",
        action_id="mystery-1",
        tool="new_write_tool",
        arguments={},
    )

    outcome = prepare_action(
        state,
        unknown,
        reference_capabilities(),
        recording_executor(calls),
        now=100,
    )

    assert outcome.observation.error_code == "unknown_capability"
    assert calls == []


def test_capability_without_valid_classification_fails_closed():
    calls = []
    state = ApprovalGateState(task_id="task-1")
    capabilities = {
        "get_release_decision": CapabilitySpec(
            name="get_release_decision",
            approval_mode="maybe",
            validator=validate_release_read,
        )
    }

    outcome = prepare_action(
        state,
        safe_action(),
        capabilities,
        recording_executor(calls),
        now=100,
    )

    assert outcome.observation.error_code == "capability_not_classified"
    assert calls == []


def test_unauthorized_reviewer_cannot_approve():
    calls = []
    state = ApprovalGateState(task_id="task-1")
    pause_risky(state, calls)

    with pytest.raises(ApprovalStateError, match="lacks required permission"):
        decide_approval(
            state,
            reference_capabilities(),
            request_id=state.pending_request.request_id,
            decision="approve",
            approver=reviewer("release:read"),
            reason="looks fine",
            now=120,
        )

    assert state.status == "waiting_approval"
    assert state.pending_request.status == "pending"
    assert calls == []


def test_expired_request_cannot_execute():
    calls = []
    state = ApprovalGateState(task_id="task-1")
    pause_risky(state, calls, now=100)

    observation = decide_approval(
        state,
        reference_capabilities(),
        request_id=state.pending_request.request_id,
        decision="approve",
        approver=reviewer("release:approve"),
        reason="late review",
        now=1001,
    )

    assert observation.error_code == "approval_expired"
    assert state.history[-1].status == "expired"
    assert calls == []


def test_changed_arguments_invalidate_existing_approval():
    calls = []
    state = ApprovalGateState(task_id="task-1")
    pause_risky(state, calls)
    approve_pending(state)
    state.pending_request.action.arguments["channel"] = "staging"

    outcome = resume_approved(
        state,
        reference_capabilities(),
        recording_executor(calls),
        now=121,
    )

    assert outcome.kind == "blocked"
    assert outcome.observation.error_code == "approval_stale"
    assert state.history[-1].status == "stale"
    assert calls == []


def test_server_authorization_is_still_checked_after_human_approval():
    calls = []

    def denied_by_server(action):
        return Observation(
            action_id=action.action_id,
            ok=False,
            error_code="forbidden",
        )

    state = ApprovalGateState(task_id="task-1")
    pause_risky(state, calls)
    approve_pending(state)
    outcome = resume_approved(
        state,
        reference_capabilities(),
        recording_executor(calls, denied_by_server),
        now=121,
    )

    assert outcome.observation.error_code == "forbidden"
    assert state.observations[-1].error_code == "forbidden"
    assert len(calls) == 1


def test_executing_checkpoint_requires_reconciliation_before_replay(tmp_path):
    calls = []
    store = JsonCheckpointStore(tmp_path / "ambiguous.json")
    state = ApprovalGateState(task_id="task-1")
    pause_risky(state, calls)
    approve_pending(state)
    state.pending_request.status = "executing"
    state.status = "executing"
    store.save(state)

    resumed = store.load()
    with pytest.raises(ApprovalStateError, match="requires reconciliation"):
        resume_approved(
            resumed,
            reference_capabilities(),
            recording_executor(calls),
            now=121,
        )

    assert calls == []
