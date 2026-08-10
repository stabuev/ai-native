"""Governed state handoff for lesson 8.3.

The store does not expose one mutable dictionary to every worker. A task receives
only declared dependency results, then publishes one validated result into its own
stable task slot. Exact retries are idempotent; a competing publication becomes an
explicit conflict and cannot silently overwrite accepted state.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace
from typing import Any, Mapping, Sequence


class CoordinationError(ValueError):
    """The plan or a state transition violates the coordination contract."""


class ContextUnavailable(CoordinationError):
    """A task cannot receive a safe context packet yet."""


@dataclass(frozen=True)
class TaskSpec:
    """The part of the orchestration contract needed by the state store."""

    task_id: str
    owner: str
    depends_on: tuple[str, ...] = ()
    required_output_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class TaskResult:
    """A validated local or A2A result ready for publication."""

    task_id: str
    owner: str
    status: str
    output: Mapping[str, Any] = field(default_factory=dict)
    evidence: tuple[str, ...] = ()
    remote_agent: str | None = None
    remote_task_id: str | None = None


@dataclass(frozen=True)
class ContextPacket:
    """The minimal snapshot handed to one worker."""

    task: TaskSpec
    dependencies: Mapping[str, TaskResult]
    expected_version: int


@dataclass(frozen=True)
class PublishDecision:
    """Observable result of one publication attempt."""

    status: str
    task_id: str
    current_version: int
    reason: str
    conflict_id: str | None = None
    original_status: str | None = None


@dataclass(frozen=True)
class ConflictRecord:
    """Both versions of a publication that require an explicit lead decision."""

    conflict_id: str
    task_id: str
    accepted: TaskResult
    proposed: TaskResult
    expected_version: int
    current_version: int
    operation_id: str
    reason: str
    resolution: str | None = None
    resolved_by: str | None = None


@dataclass(frozen=True)
class ResolutionDecision:
    """Result of the lead's explicit conflict policy."""

    conflict_id: str
    action: str
    task_id: str
    current_version: int
    resolved_by: str


@dataclass(frozen=True)
class AuditEvent:
    """Deterministic audit trail without payload secrets or hidden reasoning."""

    kind: str
    task_id: str
    actor: str
    detail: str


class CoordinationStore:
    """Publish-once task slots plus minimal context packets and conflict records."""

    def __init__(self, tasks: Sequence[TaskSpec]):
        if not tasks:
            raise CoordinationError("plan must contain at least one task")

        self._tasks: dict[str, TaskSpec] = {}
        for task in tasks:
            if not task.task_id.strip() or not task.owner.strip():
                raise CoordinationError("task_id and owner must be non-empty")
            if task.task_id in self._tasks:
                raise CoordinationError(f"duplicate task_id: {task.task_id}")
            self._tasks[task.task_id] = task

        for task in tasks:
            unknown = set(task.depends_on) - set(self._tasks)
            if unknown:
                raise CoordinationError(
                    f"{task.task_id}: unknown dependencies: {sorted(unknown)}"
                )
            if task.task_id in task.depends_on:
                raise CoordinationError(f"{task.task_id}: task cannot depend on itself")

        self._results: dict[str, TaskResult] = {}
        self._versions = {task_id: 0 for task_id in self._tasks}
        self._operations: dict[
            str, tuple[TaskResult, int, PublishDecision]
        ] = {}
        self._conflicts: dict[str, ConflictRecord] = {}
        self._events: list[AuditEvent] = []

    @staticmethod
    def _copy_result(result: TaskResult) -> TaskResult:
        return replace(result, output=deepcopy(dict(result.output)))

    def _has_unresolved_conflict(self, task_id: str) -> bool:
        return any(
            item.task_id == task_id and item.resolution is None
            for item in self._conflicts.values()
        )

    def _validate_result(self, result: TaskResult) -> str | None:
        task = self._tasks.get(result.task_id)
        if task is None:
            return "unknown task_id"
        if result.owner != task.owner:
            return f"owner must be {task.owner!r}"
        if result.status != "completed":
            return "only a completed result can enter shared working state"
        missing = set(task.required_output_keys) - set(result.output)
        if missing:
            return f"required output keys are missing: {sorted(missing)}"
        if not result.evidence:
            return "completed result must include evidence"
        missing_dependencies = set(task.depends_on) - set(self._results)
        if missing_dependencies:
            return f"dependencies are not published: {sorted(missing_dependencies)}"
        blocked_dependencies = [
            dep for dep in task.depends_on if self._has_unresolved_conflict(dep)
        ]
        if blocked_dependencies:
            return f"dependencies have unresolved conflicts: {blocked_dependencies}"
        return None

    def context_for(self, task_id: str) -> ContextPacket:
        """Return only declared dependencies and the task slot's current version."""

        if task_id not in self._tasks:
            raise ContextUnavailable(f"unknown task_id: {task_id}")
        task = self._tasks[task_id]
        missing = [dep for dep in task.depends_on if dep not in self._results]
        if missing:
            raise ContextUnavailable(f"dependencies are not published: {missing}")
        conflicted = [
            dep for dep in task.depends_on if self._has_unresolved_conflict(dep)
        ]
        if conflicted:
            raise ContextUnavailable(
                f"dependencies have unresolved conflicts: {conflicted}"
            )
        dependencies = {
            dep: self._copy_result(self._results[dep]) for dep in task.depends_on
        }
        return ContextPacket(
            task=task,
            dependencies=dependencies,
            expected_version=self._versions[task_id],
        )

    def publish(
        self,
        result: TaskResult,
        *,
        expected_version: int,
        operation_id: str,
    ) -> PublishDecision:
        """Validate and publish once; never overwrite a task slot implicitly."""

        operation_id = operation_id.strip()
        task_id = result.task_id
        current_version = self._versions.get(task_id, 0)
        if not operation_id:
            return PublishDecision(
                "rejected", task_id, current_version, "operation_id must be non-empty"
            )

        previous = self._operations.get(operation_id)
        if previous is not None:
            previous_result, previous_expected, previous_decision = previous
            if previous_result == result and previous_expected == expected_version:
                return PublishDecision(
                    status="duplicate",
                    task_id=task_id,
                    current_version=self._versions.get(task_id, 0),
                    reason="the same operation was already processed",
                    conflict_id=previous_decision.conflict_id,
                    original_status=previous_decision.status,
                )
            return PublishDecision(
                "rejected",
                task_id,
                current_version,
                "operation_id was reused with a different payload",
            )

        validation_error = self._validate_result(result)
        if validation_error:
            self._events.append(
                AuditEvent("rejected", task_id, result.owner, validation_error)
            )
            return PublishDecision(
                "rejected", task_id, current_version, validation_error
            )

        stored_result = self._copy_result(result)
        current = self._results.get(task_id)
        if current is None:
            if expected_version != 0:
                reason = (
                    f"stale snapshot: expected version {expected_version}, current is 0"
                )
                self._events.append(
                    AuditEvent("rejected", task_id, result.owner, reason)
                )
                return PublishDecision("rejected", task_id, 0, reason)

            self._results[task_id] = stored_result
            self._versions[task_id] = 1
            decision = PublishDecision(
                "accepted", task_id, 1, "result committed to its task slot"
            )
            self._operations[operation_id] = (
                stored_result,
                expected_version,
                decision,
            )
            self._events.append(
                AuditEvent("accepted", task_id, result.owner, operation_id)
            )
            return decision

        reason = (
            "stale snapshot"
            if expected_version != self._versions[task_id]
            else "task slot is already published"
        )
        conflict_id = f"conflict-{len(self._conflicts) + 1}"
        conflict = ConflictRecord(
            conflict_id=conflict_id,
            task_id=task_id,
            accepted=self._copy_result(current),
            proposed=stored_result,
            expected_version=expected_version,
            current_version=self._versions[task_id],
            operation_id=operation_id,
            reason=reason,
        )
        self._conflicts[conflict_id] = conflict
        decision = PublishDecision(
            "conflict",
            task_id,
            self._versions[task_id],
            reason,
            conflict_id=conflict_id,
        )
        self._operations[operation_id] = (
            stored_result,
            expected_version,
            decision,
        )
        self._events.append(
            AuditEvent("conflict", task_id, result.owner, conflict_id)
        )
        return decision

    def resolve(
        self,
        conflict_id: str,
        *,
        action: str,
        resolved_by: str,
    ) -> ResolutionDecision:
        """Apply an explicit lead policy: keep the accepted result or replace it."""

        if conflict_id not in self._conflicts:
            raise CoordinationError(f"unknown conflict_id: {conflict_id}")
        if action not in {"keep_existing", "accept_proposed"}:
            raise CoordinationError(
                "action must be 'keep_existing' or 'accept_proposed'"
            )
        if not resolved_by.strip():
            raise CoordinationError("resolved_by must be non-empty")

        conflict = self._conflicts[conflict_id]
        if conflict.resolution is not None:
            raise CoordinationError(f"{conflict_id} is already resolved")
        if (
            action == "accept_proposed"
            and self._versions[conflict.task_id] != conflict.current_version
        ):
            raise CoordinationError(
                f"{conflict_id} was created for an older task-slot version"
            )

        if action == "accept_proposed":
            self._results[conflict.task_id] = self._copy_result(conflict.proposed)
            self._versions[conflict.task_id] += 1

        self._conflicts[conflict_id] = replace(
            conflict,
            resolution=action,
            resolved_by=resolved_by,
        )
        self._events.append(
            AuditEvent("resolved", conflict.task_id, resolved_by, action)
        )
        return ResolutionDecision(
            conflict_id=conflict_id,
            action=action,
            task_id=conflict.task_id,
            current_version=self._versions[conflict.task_id],
            resolved_by=resolved_by,
        )

    def accepted_result(self, task_id: str) -> TaskResult | None:
        """Return a defensive copy of the accepted result."""

        result = self._results.get(task_id)
        return self._copy_result(result) if result is not None else None

    def conflicts(self, *, unresolved_only: bool = False) -> tuple[ConflictRecord, ...]:
        """Return defensive copies of conflict records for lead review."""

        items = self._conflicts.values()
        if unresolved_only:
            items = (item for item in items if item.resolution is None)
        return tuple(
            replace(
                item,
                accepted=self._copy_result(item.accepted),
                proposed=self._copy_result(item.proposed),
            )
            for item in items
        )

    @property
    def events(self) -> tuple[AuditEvent, ...]:
        return tuple(self._events)


if __name__ == "__main__":
    tasks = (
        TaskSpec("research", "researcher", required_output_keys=("facts",)),
        TaskSpec(
            "draft",
            "writer",
            depends_on=("research",),
            required_output_keys=("text",),
        ),
    )
    store = CoordinationStore(tasks)
    packet = store.context_for("research")
    accepted = TaskResult(
        "research",
        "researcher",
        "completed",
        {"facts": ["A", "B"]},
        ("source:1",),
        remote_agent="research.example",
        remote_task_id="remote-77",
    )
    print(store.publish(accepted, expected_version=packet.expected_version, operation_id="op-1"))

    competing = replace(accepted, output={"facts": ["X"]}, remote_task_id="remote-78")
    conflict = store.publish(competing, expected_version=0, operation_id="op-2")
    print(conflict)
    print("accepted state:", store.accepted_result("research"))
    store.resolve(conflict.conflict_id, action="keep_existing", resolved_by="lead")
    print("draft context:", store.context_for("draft").dependencies)
