"""Durable human approval boundary for lesson 7.3.

The module adds an approval sub-state to the Action -> Observation runtime from
7.1 and the checkpointable task state from 7.2.  A risky tool call is validated,
stored and paused before the executor is invoked.  A trusted application channel
can then approve or reject that exact call and resume it in another process.

This layer never replaces authorization: the injected executor still has to call
the MCP server, which rechecks trusted context and server-side policy.
"""

from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable


@dataclass(frozen=True)
class Action:
    """Observable tool decision from the 7.1 runtime contract."""

    kind: str
    action_id: str | None = None
    tool: str | None = None
    arguments: dict[str, object] = field(default_factory=dict)
    answer: object = None


@dataclass(frozen=True)
class Observation:
    """Result returned to the agent loop after execution or a safe refusal."""

    action_id: str
    ok: bool
    output: object = None
    error_code: str | None = None


Validator = Callable[[dict[str, object]], tuple[bool, str]]
Executor = Callable[[Action], Observation]


@dataclass(frozen=True)
class CapabilitySpec:
    """Application-owned risk metadata bound to one real capability."""

    name: str
    approval_mode: str  # auto_execute | approval_required
    validator: Validator
    risk_reason: str = ""
    approval_permission: str | None = None
    approval_ttl: int = 3600


@dataclass(frozen=True)
class ApproverContext:
    """Trusted reviewer identity supplied by the host, never by tool arguments."""

    actor_id: str
    permissions: frozenset[str]


@dataclass(frozen=True)
class ApprovalDecision:
    decision: str  # approve | reject
    approver_id: str
    reason: str
    decided_at: int
    action_fingerprint: str


@dataclass
class ApprovalRequest:
    request_id: str
    action: Action
    action_fingerprint: str
    risk_reason: str
    approval_permission: str
    created_at: int
    expires_at: int
    status: str = "pending"  # pending | approved | rejected | expired | stale | executing | consumed
    decision: ApprovalDecision | None = None


@dataclass(frozen=True)
class AuditEvent:
    event: str
    at: int
    request_id: str | None
    action_id: str
    actor_id: str | None
    reason: str


@dataclass
class ApprovalGateState:
    """Serializable approval sub-state to embed into TaskState from lesson 7.2."""

    task_id: str
    status: str = "running"  # running | waiting_approval | ready_to_resume | executing
    pending_request: ApprovalRequest | None = None
    history: list[ApprovalRequest] = field(default_factory=list)
    observations: list[Observation] = field(default_factory=list)
    audit_log: list[AuditEvent] = field(default_factory=list)


@dataclass(frozen=True)
class GateOutcome:
    kind: str  # executed | paused | blocked
    observation: Observation | None = None
    request: ApprovalRequest | None = None


class ApprovalStateError(Exception):
    """Approval state cannot be continued safely without operator action."""


def validate_release_read(arguments: dict[str, object]) -> tuple[bool, str]:
    run_id = arguments.get("run_id")
    if not isinstance(run_id, str) or not run_id.strip():
        return False, "run_id must be a non-empty string"
    if set(arguments) != {"run_id"}:
        return False, "get_release_decision accepts only run_id"
    return True, "ok"


def validate_release_publish(arguments: dict[str, object]) -> tuple[bool, str]:
    run_id = arguments.get("run_id")
    channel = arguments.get("channel")
    if not isinstance(run_id, str) or not run_id.strip():
        return False, "run_id must be a non-empty string"
    if channel not in {"staging", "production"}:
        return False, "channel must be staging or production"
    if set(arguments) != {"run_id", "channel"}:
        return False, "publish_release accepts only run_id and channel"
    return True, "ok"


def reference_capabilities() -> dict[str, CapabilitySpec]:
    """Explicit classification: an unknown or unclassified capability fails closed."""

    return {
        "get_release_decision": CapabilitySpec(
            name="get_release_decision",
            approval_mode="auto_execute",
            validator=validate_release_read,
        ),
        "publish_release": CapabilitySpec(
            name="publish_release",
            approval_mode="approval_required",
            validator=validate_release_publish,
            risk_reason="changes the externally visible production release",
            approval_permission="release:approve",
            approval_ttl=900,
        ),
    }


def action_fingerprint(action: Action) -> str:
    """Bind approval to the exact action ID, tool and JSON arguments."""

    payload = {
        "action_id": action.action_id,
        "tool": action.tool,
        "arguments": action.arguments,
    }
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def _copy_action(action: Action) -> Action:
    arguments = json.loads(
        json.dumps(action.arguments, ensure_ascii=False, sort_keys=True)
    )
    return Action(
        kind=action.kind,
        action_id=action.action_id,
        tool=action.tool,
        arguments=arguments,
        answer=action.answer,
    )


def _fingerprint_matches(request: ApprovalRequest) -> bool:
    try:
        return action_fingerprint(request.action) == request.action_fingerprint
    except (TypeError, ValueError):
        return False


def _safe_refusal(
    state: ApprovalGateState,
    action_id: str,
    error_code: str,
    reason: str,
    now: int,
) -> GateOutcome:
    observation = Observation(action_id=action_id, ok=False, error_code=error_code)
    state.observations.append(observation)
    state.audit_log.append(
        AuditEvent(
            event="blocked",
            at=now,
            request_id=None,
            action_id=action_id,
            actor_id=None,
            reason=reason,
        )
    )
    return GateOutcome(kind="blocked", observation=observation)


def _validate_action_envelope(action: Action) -> tuple[bool, str]:
    if action.kind != "tool":
        return False, "approval boundary accepts only tool actions"
    if not isinstance(action.action_id, str) or not action.action_id:
        return False, "tool action requires a non-empty action_id"
    if not isinstance(action.tool, str) or not action.tool:
        return False, "tool action requires a non-empty tool name"
    if not isinstance(action.arguments, dict):
        return False, "tool arguments must be an object"
    try:
        action_fingerprint(action)
    except (TypeError, ValueError):
        return False, "tool arguments must be JSON-serializable"
    return True, "ok"


def _validate_against_spec(
    action: Action,
    capabilities: dict[str, CapabilitySpec],
) -> tuple[CapabilitySpec | None, str]:
    spec = capabilities.get(action.tool or "")
    if spec is None or spec.name != action.tool:
        return None, "unknown capability"
    if spec.approval_mode not in {"auto_execute", "approval_required"}:
        return None, "capability has no valid approval classification"
    if spec.approval_mode == "approval_required":
        if not spec.approval_permission or spec.approval_ttl <= 0:
            return None, "approval-required capability has incomplete policy"
    try:
        ok, reason = spec.validator(action.arguments)
    except Exception:
        return None, "capability validator failed safely"
    if not ok:
        return None, reason
    return spec, "ok"


def _checked_execute(action: Action, executor: Executor) -> Observation:
    observation = executor(action)
    if not isinstance(observation, Observation):
        raise ApprovalStateError("executor must return Observation")
    if observation.action_id != action.action_id:
        raise ApprovalStateError("executor returned mismatched action_id")
    return observation


def prepare_action(
    state: ApprovalGateState,
    action: Action,
    capabilities: dict[str, CapabilitySpec],
    executor: Executor,
    *,
    now: int,
    checkpoint: "JsonCheckpointStore | None" = None,
) -> GateOutcome:
    """Execute explicitly safe action or persist an interruption before side effect."""

    if state.pending_request is not None or state.status != "running":
        raise ApprovalStateError("resolve the current approval state before a new action")

    ok, reason = _validate_action_envelope(action)
    action_id = action.action_id if isinstance(action.action_id, str) else ""
    if not ok:
        outcome = _safe_refusal(state, action_id, "invalid_action", reason, now)
        if checkpoint:
            checkpoint.save(state)
        return outcome

    spec, reason = _validate_against_spec(action, capabilities)
    if spec is None:
        if reason == "unknown capability":
            code = "unknown_capability"
        elif "approval" in reason or "classification" in reason:
            code = "capability_not_classified"
        else:
            code = "invalid_arguments"
        outcome = _safe_refusal(state, action_id, code, reason, now)
        if checkpoint:
            checkpoint.save(state)
        return outcome

    if spec.approval_mode == "auto_execute":
        observation = _checked_execute(action, executor)
        state.observations.append(observation)
        if checkpoint:
            checkpoint.save(state)
        return GateOutcome(kind="executed", observation=observation)

    stored_action = _copy_action(action)
    fingerprint = action_fingerprint(stored_action)
    request = ApprovalRequest(
        request_id=f"approval-{stored_action.action_id}-{fingerprint[:12]}",
        action=stored_action,
        action_fingerprint=fingerprint,
        risk_reason=spec.risk_reason,
        approval_permission=spec.approval_permission or "",
        created_at=now,
        expires_at=now + spec.approval_ttl,
    )
    state.pending_request = request
    state.status = "waiting_approval"
    state.audit_log.append(
        AuditEvent(
            event="approval_requested",
            at=now,
            request_id=request.request_id,
            action_id=stored_action.action_id or "",
            actor_id=None,
            reason=spec.risk_reason,
        )
    )
    if checkpoint:
        checkpoint.save(state)
    return GateOutcome(kind="paused", request=request)


def _archive_without_execution(
    state: ApprovalGateState,
    request: ApprovalRequest,
    *,
    status: str,
    error_code: str,
    event: str,
    now: int,
    actor_id: str | None,
    reason: str,
    checkpoint: "JsonCheckpointStore | None",
) -> Observation:
    request.status = status
    state.audit_log.append(
        AuditEvent(
            event=event,
            at=now,
            request_id=request.request_id,
            action_id=request.action.action_id or "",
            actor_id=actor_id,
            reason=reason,
        )
    )
    observation = Observation(
        action_id=request.action.action_id or "",
        ok=False,
        output={"approval": status, "reason": reason},
        error_code=error_code,
    )
    state.observations.append(observation)
    state.history.append(request)
    state.pending_request = None
    state.status = "running"
    if checkpoint:
        checkpoint.save(state)
    return observation


def decide_approval(
    state: ApprovalGateState,
    capabilities: dict[str, CapabilitySpec],
    *,
    request_id: str,
    decision: str,
    approver: ApproverContext,
    reason: str,
    now: int,
    checkpoint: "JsonCheckpointStore | None" = None,
) -> Observation | None:
    """Record a trusted approve/reject decision; never execute the capability here."""

    request = state.pending_request
    if request is None or state.status != "waiting_approval":
        raise ApprovalStateError("no pending approval request")
    if request.request_id != request_id:
        raise ApprovalStateError("approval decision does not match pending request")
    if not approver.actor_id:
        raise ApprovalStateError("trusted approver requires actor_id")
    if request.approval_permission not in approver.permissions:
        raise ApprovalStateError("approver lacks required permission")
    if decision not in {"approve", "reject"}:
        raise ApprovalStateError("decision must be approve or reject")
    if not isinstance(reason, str) or not reason.strip():
        raise ApprovalStateError("approval decision requires a non-empty reason")

    if now > request.expires_at:
        return _archive_without_execution(
            state,
            request,
            status="expired",
            error_code="approval_expired",
            event="approval_expired",
            now=now,
            actor_id=approver.actor_id,
            reason="approval request expired before decision",
            checkpoint=checkpoint,
        )

    spec = capabilities.get(request.action.tool or "")
    if (
        spec is None
        or spec.approval_mode != "approval_required"
        or spec.approval_permission != request.approval_permission
    ):
        return _archive_without_execution(
            state,
            request,
            status="stale",
            error_code="approval_stale",
            event="approval_stale",
            now=now,
            actor_id=approver.actor_id,
            reason="capability approval policy changed",
            checkpoint=checkpoint,
        )

    if not _fingerprint_matches(request):
        return _archive_without_execution(
            state,
            request,
            status="stale",
            error_code="approval_stale",
            event="approval_stale",
            now=now,
            actor_id=approver.actor_id,
            reason="action changed after approval request",
            checkpoint=checkpoint,
        )

    request.decision = ApprovalDecision(
        decision=decision,
        approver_id=approver.actor_id,
        reason=reason,
        decided_at=now,
        action_fingerprint=request.action_fingerprint,
    )
    state.audit_log.append(
        AuditEvent(
            event=f"approval_{decision}d" if decision == "approve" else "approval_rejected",
            at=now,
            request_id=request.request_id,
            action_id=request.action.action_id or "",
            actor_id=approver.actor_id,
            reason=reason,
        )
    )

    if decision == "reject":
        return _archive_without_execution(
            state,
            request,
            status="rejected",
            error_code="approval_rejected",
            event="action_not_executed",
            now=now,
            actor_id=approver.actor_id,
            reason=reason,
            checkpoint=checkpoint,
        )

    request.status = "approved"
    state.status = "ready_to_resume"
    if checkpoint:
        checkpoint.save(state)
    return None


def resume_approved(
    state: ApprovalGateState,
    capabilities: dict[str, CapabilitySpec],
    executor: Executor,
    *,
    now: int,
    checkpoint: "JsonCheckpointStore | None" = None,
) -> GateOutcome:
    """Resume the exact approved call; revalidation and server authorization still apply."""

    request = state.pending_request
    if state.status == "executing" or (request and request.status == "executing"):
        raise ApprovalStateError("executing action requires reconciliation before replay")
    if request is None or state.status != "ready_to_resume":
        raise ApprovalStateError("no approved action to resume")
    if request.status != "approved" or request.decision is None:
        raise ApprovalStateError("pending request has no approval decision")
    if request.decision.decision != "approve":
        raise ApprovalStateError("only approved action can resume")

    if now > request.expires_at:
        observation = _archive_without_execution(
            state,
            request,
            status="expired",
            error_code="approval_expired",
            event="approval_expired",
            now=now,
            actor_id=request.decision.approver_id,
            reason="approval expired before execution",
            checkpoint=checkpoint,
        )
        return GateOutcome(kind="blocked", observation=observation)

    if not _fingerprint_matches(request):
        observation = _archive_without_execution(
            state,
            request,
            status="stale",
            error_code="approval_stale",
            event="approval_stale",
            now=now,
            actor_id=request.decision.approver_id,
            reason="approved action was modified",
            checkpoint=checkpoint,
        )
        return GateOutcome(kind="blocked", observation=observation)

    spec, validation_reason = _validate_against_spec(request.action, capabilities)
    if (
        spec is None
        or spec.approval_mode != "approval_required"
        or spec.approval_permission != request.approval_permission
    ):
        observation = _archive_without_execution(
            state,
            request,
            status="stale",
            error_code="approval_stale",
            event="approval_stale",
            now=now,
            actor_id=request.decision.approver_id,
            reason=validation_reason,
            checkpoint=checkpoint,
        )
        return GateOutcome(kind="blocked", observation=observation)

    request.status = "executing"
    state.status = "executing"
    if checkpoint:
        checkpoint.save(state)

    observation = _checked_execute(request.action, executor)

    request.status = "consumed"
    state.audit_log.append(
        AuditEvent(
            event="approved_action_executed",
            at=now,
            request_id=request.request_id,
            action_id=request.action.action_id or "",
            actor_id=request.decision.approver_id,
            reason=observation.error_code or "executor returned observation",
        )
    )
    state.observations.append(observation)
    state.history.append(request)
    state.pending_request = None
    state.status = "running"
    if checkpoint:
        checkpoint.save(state)
    return GateOutcome(kind="executed", observation=observation)


def _decision_from_dict(raw: dict[str, object] | None) -> ApprovalDecision | None:
    return ApprovalDecision(**raw) if raw else None


def _request_from_dict(raw: dict[str, object]) -> ApprovalRequest:
    return ApprovalRequest(
        request_id=raw["request_id"],
        action=Action(**raw["action"]),
        action_fingerprint=raw["action_fingerprint"],
        risk_reason=raw["risk_reason"],
        approval_permission=raw["approval_permission"],
        created_at=raw["created_at"],
        expires_at=raw["expires_at"],
        status=raw["status"],
        decision=_decision_from_dict(raw.get("decision")),
    )


class JsonCheckpointStore:
    """Atomically persist the approval sub-state as JSON."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def save(self, state: ApprovalGateState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(asdict(state), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(self.path)

    def load(self) -> ApprovalGateState:
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        pending = raw["pending_request"]
        return ApprovalGateState(
            task_id=raw["task_id"],
            status=raw["status"],
            pending_request=_request_from_dict(pending) if pending else None,
            history=[_request_from_dict(item) for item in raw["history"]],
            observations=[Observation(**item) for item in raw["observations"]],
            audit_log=[AuditEvent(**item) for item in raw["audit_log"]],
        )


def reference_executor(action: Action) -> Observation:
    """Offline double of the 7.1 executor/MCP boundary, not a security boundary."""

    if action.tool == "get_release_decision":
        return Observation(
            action_id=action.action_id or "",
            ok=True,
            output={"decision": "publish", "failed_checks": []},
        )
    if action.tool == "publish_release":
        return Observation(
            action_id=action.action_id or "",
            ok=True,
            output={"published": True, **action.arguments},
        )
    return Observation(
        action_id=action.action_id or "",
        ok=False,
        error_code="unknown_tool",
    )


if __name__ == "__main__":
    capabilities = reference_capabilities()
    action = Action(
        kind="tool",
        action_id="publish-1",
        tool="publish_release",
        arguments={"run_id": "run-ready", "channel": "production"},
    )

    calls: list[str] = []

    def recording_executor(candidate: Action) -> Observation:
        calls.append(candidate.action_id or "")
        return reference_executor(candidate)

    with TemporaryDirectory() as directory:
        store = JsonCheckpointStore(Path(directory) / "approval.json")
        state = ApprovalGateState(task_id="release-task")
        paused = prepare_action(
            state,
            action,
            capabilities,
            recording_executor,
            now=100,
            checkpoint=store,
        )
        print("paused:", paused.request.request_id, "executor calls:", calls)

        resumed = store.load()  # another process can load the same state
        decide_approval(
            resumed,
            capabilities,
            request_id=resumed.pending_request.request_id,
            decision="approve",
            approver=ApproverContext("reviewer-7", frozenset({"release:approve"})),
            reason="quality gate evidence reviewed",
            now=120,
            checkpoint=store,
        )
        outcome = resume_approved(
            store.load(),
            capabilities,
            recording_executor,
            now=121,
            checkpoint=store,
        )
        print("result:", outcome.observation.output, "executor calls:", calls)
