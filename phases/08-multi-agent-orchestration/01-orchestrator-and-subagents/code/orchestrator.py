"""Contract-first orchestrator for lesson 8.1.

The module keeps provider calls outside the learning core. Workers are ordinary
functions, but they receive bounded task contracts and only the completed results of
declared dependencies. Independent tasks in the same scheduling wave run concurrently.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence


TERMINAL_STATUSES = frozenset({"completed", "failed", "blocked"})


class OrchestrationError(RuntimeError):
    """The plan itself is invalid and must be fixed before execution."""


@dataclass(frozen=True)
class TaskSpec:
    """A bounded subtask handed from the orchestrator to one worker."""

    task_id: str
    owner: str
    goal: str
    success_criterion: str
    input: Mapping[str, Any] = field(default_factory=dict)
    depends_on: tuple[str, ...] = ()
    required_output_keys: tuple[str, ...] = ()
    allowed_tools: tuple[str, ...] = ()
    max_steps: int | None = None


@dataclass(frozen=True)
class TaskResult:
    """The small, checkable envelope returned by a worker."""

    task_id: str
    owner: str
    status: str
    output: Mapping[str, Any] = field(default_factory=dict)
    evidence: tuple[str, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class RunReport:
    """Observable outcome of the whole orchestration run."""

    status: str
    results: Mapping[str, TaskResult]
    batches: tuple[tuple[str, ...], ...]


Worker = Callable[[TaskSpec, Mapping[str, TaskResult]], TaskResult]


class Orchestrator:
    """Schedule workers by dependency and validate every returned envelope."""

    def __init__(self, max_workers: int = 4):
        if max_workers < 1:
            raise ValueError("max_workers must be at least 1")
        self.max_workers = max_workers
        self.workers: dict[str, Worker] = {}

    def register(self, role: str, worker: Worker) -> None:
        """Register one in-process worker implementation for a role."""

        if not role.strip():
            raise ValueError("role must be non-empty")
        self.workers[role] = worker

    def _validate_plan(self, tasks: Sequence[TaskSpec]) -> dict[str, TaskSpec]:
        if not tasks:
            raise OrchestrationError("plan must contain at least one task")

        by_id: dict[str, TaskSpec] = {}
        for task in tasks:
            if not isinstance(task, TaskSpec):
                raise OrchestrationError("every plan item must be TaskSpec")
            if not task.task_id.strip():
                raise OrchestrationError("task_id must be non-empty")
            if task.task_id in by_id:
                raise OrchestrationError(f"duplicate task_id: {task.task_id}")
            if not task.owner.strip() or task.owner not in self.workers:
                raise OrchestrationError(
                    f"{task.task_id}: no registered worker for owner {task.owner!r}"
                )
            if not task.goal.strip() or not task.success_criterion.strip():
                raise OrchestrationError(
                    f"{task.task_id}: goal and success_criterion must be non-empty"
                )
            if task.max_steps is not None and task.max_steps < 1:
                raise OrchestrationError(f"{task.task_id}: max_steps must be positive")
            by_id[task.task_id] = task

        known = set(by_id)
        for task in tasks:
            missing = set(task.depends_on) - known
            if missing:
                raise OrchestrationError(
                    f"{task.task_id}: unknown dependencies: {sorted(missing)}"
                )
            if task.task_id in task.depends_on:
                raise OrchestrationError(f"{task.task_id}: task cannot depend on itself")
        return by_id

    @staticmethod
    def _failed_result(task: TaskSpec, message: str) -> TaskResult:
        return TaskResult(
            task_id=task.task_id,
            owner=task.owner,
            status="failed",
            error=message,
        )

    def _call_worker(
        self,
        task: TaskSpec,
        dependency_results: Mapping[str, TaskResult],
    ) -> TaskResult:
        try:
            result = self.workers[task.owner](task, dependency_results)
        except Exception as exc:  # worker failure is data, not a crashed orchestration run
            return self._failed_result(task, f"worker raised {type(exc).__name__}: {exc}")

        if not isinstance(result, TaskResult):
            return self._failed_result(task, "worker must return TaskResult")
        if result.task_id != task.task_id or result.owner != task.owner:
            return self._failed_result(task, "task_id or owner does not match TaskSpec")
        if result.status not in TERMINAL_STATUSES - {"blocked"}:
            return self._failed_result(task, f"unsupported worker status: {result.status!r}")
        if result.status == "completed":
            missing = set(task.required_output_keys) - set(result.output)
            if missing:
                return self._failed_result(
                    task, f"required output keys are missing: {sorted(missing)}"
                )
            if not result.evidence:
                return self._failed_result(task, "completed result must include evidence")
        return result

    def run(self, tasks: Sequence[TaskSpec]) -> RunReport:
        """Run dependency waves and return results keyed by stable task IDs.

        Only tasks whose declared dependencies completed successfully are executed.
        Independent ready tasks are submitted together to a thread pool. A failed task
        produces a blocked result for every downstream task that depends on it.
        """

        task_list = tuple(tasks)
        by_id = self._validate_plan(task_list)
        pending = set(by_id)
        results: dict[str, TaskResult] = {}
        batches: list[tuple[str, ...]] = []

        while pending:
            blocked_ids = [
                task.task_id
                for task in task_list
                if task.task_id in pending
                and all(dep in results for dep in task.depends_on)
                and any(results[dep].status != "completed" for dep in task.depends_on)
            ]
            for task_id in blocked_ids:
                task = by_id[task_id]
                failed_dependencies = [
                    dep for dep in task.depends_on if results[dep].status != "completed"
                ]
                results[task_id] = TaskResult(
                    task_id=task_id,
                    owner=task.owner,
                    status="blocked",
                    error=f"dependencies did not complete: {failed_dependencies}",
                )
                pending.remove(task_id)

            ready = [
                task
                for task in task_list
                if task.task_id in pending
                and all(
                    dep in results and results[dep].status == "completed"
                    for dep in task.depends_on
                )
            ]
            if not ready:
                if blocked_ids:
                    # A blocked result may make another downstream task blockable on
                    # the next pass. This is progress, not a dependency cycle.
                    continue
                if pending:
                    cycle = sorted(pending)
                    raise OrchestrationError(
                        f"dependency cycle prevents progress: {cycle}"
                    )
                break

            batch_ids = tuple(task.task_id for task in ready)
            batches.append(batch_ids)

            def execute(task: TaskSpec) -> TaskResult:
                visible_results = {dep: results[dep] for dep in task.depends_on}
                return self._call_worker(task, visible_results)

            with ThreadPoolExecutor(
                max_workers=min(self.max_workers, len(ready))
            ) as pool:
                batch_results = tuple(pool.map(execute, ready))

            for task, result in zip(ready, batch_results, strict=True):
                results[task.task_id] = result
                pending.remove(task.task_id)

        status = (
            "completed"
            if all(result.status == "completed" for result in results.values())
            else "failed"
        )
        return RunReport(status=status, results=results, batches=tuple(batches))


def completed(task: TaskSpec, **output: Any) -> TaskResult:
    """Small helper used by the deterministic demonstration workers."""

    return TaskResult(
        task_id=task.task_id,
        owner=task.owner,
        status="completed",
        output=output,
        evidence=(f"fixture:{task.task_id}",),
    )


if __name__ == "__main__":
    orchestrator = Orchestrator(max_workers=2)
    orchestrator.register(
        "researcher",
        lambda task, deps: completed(task, facts=[f"факт:{task.input['angle']}"]),
    )

    def write_brief(task: TaskSpec, deps: Mapping[str, TaskResult]) -> TaskResult:
        facts = [fact for result in deps.values() for fact in result.output["facts"]]
        return completed(task, draft=f"Записка по {len(facts)} проверенным фактам")

    orchestrator.register("writer", write_brief)
    orchestrator.register(
        "reviewer",
        lambda task, deps: completed(
            task, verdict=f"принято: {deps['write-brief'].output['draft']}"
        ),
    )

    plan = (
        TaskSpec(
            "research-market",
            "researcher",
            "Собрать рыночный факт",
            "Один факт из разрешённого источника",
            input={"angle": "рынок"},
            required_output_keys=("facts",),
        ),
        TaskSpec(
            "research-risks",
            "researcher",
            "Собрать факт о риске",
            "Один подтверждённый риск",
            input={"angle": "риски"},
            required_output_keys=("facts",),
        ),
        TaskSpec(
            "write-brief",
            "writer",
            "Собрать записку из двух веток",
            "Черновик использует обе ветки",
            depends_on=("research-market", "research-risks"),
            required_output_keys=("draft",),
        ),
        TaskSpec(
            "review-brief",
            "reviewer",
            "Проверить итоговую записку",
            "Вердикт ссылается на проверенный черновик",
            depends_on=("write-brief",),
            required_output_keys=("verdict",),
        ),
    )

    report = orchestrator.run(plan)
    print("batches:", report.batches)
    print("status:", report.status)
    print("verdict:", report.results["review-brief"].output["verdict"])
