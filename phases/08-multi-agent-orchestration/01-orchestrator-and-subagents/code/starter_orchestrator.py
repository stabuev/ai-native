"""Starter for the contract-first orchestrator from lesson 8.1."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence


class OrchestrationError(RuntimeError):
    """The plan itself is invalid and must be fixed before execution."""


@dataclass(frozen=True)
class TaskSpec:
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
    task_id: str
    owner: str
    status: str
    output: Mapping[str, Any] = field(default_factory=dict)
    evidence: tuple[str, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class RunReport:
    status: str
    results: Mapping[str, TaskResult]
    batches: tuple[tuple[str, ...], ...]


Worker = Callable[[TaskSpec, Mapping[str, TaskResult]], TaskResult]


class Orchestrator:
    def __init__(self, max_workers: int = 4):
        # TODO: validate max_workers and create a role -> worker registry.
        raise NotImplementedError

    def register(self, role: str, worker: Worker) -> None:
        # TODO: reject an empty role and register the worker.
        raise NotImplementedError

    def run(self, tasks: Sequence[TaskSpec]) -> RunReport:
        """Validate the plan, run dependency waves, and check every result.

        Required behavior is specified by test_orchestrator.py. Keep results keyed by
        task_id, pass a worker only its declared dependency results, run independent
        ready tasks in one concurrent batch, and block downstream work after failure.
        """

        raise NotImplementedError
