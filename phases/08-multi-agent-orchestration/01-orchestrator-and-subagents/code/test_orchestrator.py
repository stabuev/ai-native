from threading import Barrier

import pytest

from orchestrator import (
    OrchestrationError,
    Orchestrator,
    TaskResult,
    TaskSpec,
)


def task(task_id, owner, *, depends_on=(), required_output_keys=("value",)):
    return TaskSpec(
        task_id=task_id,
        owner=owner,
        goal=f"Выполнить {task_id}",
        success_criterion=f"Вернуть {required_output_keys}",
        depends_on=tuple(depends_on),
        required_output_keys=tuple(required_output_keys),
    )


def done(spec, **output):
    return TaskResult(
        task_id=spec.task_id,
        owner=spec.owner,
        status="completed",
        output=output or {"value": spec.task_id},
        evidence=(f"fixture:{spec.task_id}",),
    )


def test_independent_tasks_share_a_concurrent_batch():
    barrier = Barrier(2, timeout=2)

    def parallel_worker(spec, dependencies):
        assert dependencies == {}
        barrier.wait()
        return done(spec)

    orchestrator = Orchestrator(max_workers=2)
    orchestrator.register("researcher", parallel_worker)
    report = orchestrator.run(
        (task("market", "researcher"), task("risks", "researcher"))
    )

    assert report.status == "completed"
    assert report.batches == (("market", "risks"),)
    assert set(report.results) == {"market", "risks"}


def test_fan_in_receives_real_results_from_both_dependencies():
    orchestrator = Orchestrator(max_workers=2)
    orchestrator.register("researcher", lambda spec, deps: done(spec))

    def writer(spec, dependencies):
        assert set(dependencies) == {"market", "risks"}
        values = sorted(result.output["value"] for result in dependencies.values())
        return done(spec, draft=" + ".join(values))

    orchestrator.register("writer", writer)
    report = orchestrator.run(
        (
            task("market", "researcher"),
            task("risks", "researcher"),
            task(
                "draft",
                "writer",
                depends_on=("market", "risks"),
                required_output_keys=("draft",),
            ),
        )
    )

    assert report.batches == (("market", "risks"), ("draft",))
    assert report.results["draft"].output == {"draft": "market + risks"}


def test_worker_sees_only_declared_dependency_results():
    orchestrator = Orchestrator()
    orchestrator.register("source", lambda spec, deps: done(spec))

    def consumer(spec, dependencies):
        assert set(dependencies) == {"allowed"}
        return done(spec)

    orchestrator.register("consumer", consumer)
    report = orchestrator.run(
        (
            task("allowed", "source"),
            task("unrelated", "source"),
            task("consumer", "consumer", depends_on=("allowed",)),
        )
    )

    assert report.status == "completed"


def test_same_role_results_are_kept_by_task_id_not_overwritten():
    orchestrator = Orchestrator()
    orchestrator.register("researcher", lambda spec, deps: done(spec))
    report = orchestrator.run(
        (task("branch-a", "researcher"), task("branch-b", "researcher"))
    )

    assert report.results["branch-a"].output["value"] == "branch-a"
    assert report.results["branch-b"].output["value"] == "branch-b"


def test_contract_violation_fails_result_and_blocks_dependent_task():
    dependent_called = False
    orchestrator = Orchestrator()
    orchestrator.register(
        "researcher",
        lambda spec, deps: TaskResult(
            task_id=spec.task_id,
            owner=spec.owner,
            status="completed",
            output={},
            evidence=(),
        ),
    )

    def writer(spec, dependencies):
        nonlocal dependent_called
        dependent_called = True
        return done(spec)

    orchestrator.register("writer", writer)
    report = orchestrator.run(
        (
            task("facts", "researcher", required_output_keys=("facts",)),
            task("draft", "writer", depends_on=("facts",)),
        )
    )

    assert report.status == "failed"
    assert report.results["facts"].status == "failed"
    assert "required output keys" in report.results["facts"].error
    assert report.results["draft"].status == "blocked"
    assert dependent_called is False


def test_worker_exception_becomes_failed_result_instead_of_crashing_run():
    orchestrator = Orchestrator()

    def broken_worker(spec, dependencies):
        raise TimeoutError("provider timeout")

    orchestrator.register("researcher", broken_worker)
    report = orchestrator.run((task("facts", "researcher"),))

    assert report.status == "failed"
    assert report.results["facts"].status == "failed"
    assert "TimeoutError" in report.results["facts"].error


def test_failure_blocks_the_whole_downstream_chain():
    orchestrator = Orchestrator()
    orchestrator.register(
        "worker",
        lambda spec, deps: TaskResult(
            task_id=spec.task_id,
            owner=spec.owner,
            status="failed",
            error="source unavailable",
        ),
    )
    orchestrator.register("writer", lambda spec, deps: done(spec))
    report = orchestrator.run(
        (
            task("source", "worker"),
            task("draft", "writer", depends_on=("source",)),
            task("review", "writer", depends_on=("draft",)),
        )
    )

    assert report.results["source"].status == "failed"
    assert report.results["draft"].status == "blocked"
    assert report.results["review"].status == "blocked"


def test_unknown_owner_and_missing_dependency_fail_before_any_work():
    calls = []
    orchestrator = Orchestrator()
    orchestrator.register("known", lambda spec, deps: calls.append(spec.task_id))

    with pytest.raises(OrchestrationError, match="no registered worker"):
        orchestrator.run((task("x", "missing"),))
    with pytest.raises(OrchestrationError, match="unknown dependencies"):
        orchestrator.run((task("x", "known", depends_on=("absent",)),))

    assert calls == []


def test_duplicate_ids_and_dependency_cycle_are_rejected():
    orchestrator = Orchestrator()
    orchestrator.register("worker", lambda spec, deps: done(spec))
    duplicate = task("same", "worker")

    with pytest.raises(OrchestrationError, match="duplicate task_id"):
        orchestrator.run((duplicate, duplicate))
    with pytest.raises(OrchestrationError, match="dependency cycle"):
        orchestrator.run(
            (
                task("a", "worker", depends_on=("b",)),
                task("b", "worker", depends_on=("a",)),
            )
        )
