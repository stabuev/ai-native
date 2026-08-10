"""A runnable phase-8 process with governed context handoff.

Keep this file next to ``../code/coordination.py`` and run:

    python outputs/multi_agent_process.py

The deterministic workers stand in for local or A2A agents. The important part is
the boundary around their results: minimal dependency context, publish-once task
slots, explicit conflict resolution, and an audit trail.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys


LESSON_CODE = Path(__file__).resolve().parents[1] / "code"
if str(LESSON_CODE) not in sys.path:
    sys.path.insert(0, str(LESSON_CODE))

from coordination import (  # noqa: E402
    ContextUnavailable,
    CoordinationStore,
    TaskResult,
    TaskSpec,
)


@dataclass(frozen=True)
class ProcessReport:
    status: str
    final_text: str | None
    blocked_before_resolution: bool
    conflict_ids: tuple[str, ...]
    event_kinds: tuple[str, ...]


def _publish_sources(store: CoordinationStore) -> None:
    market = TaskResult(
        task_id="market",
        owner="researcher",
        status="completed",
        output={"claims": ["спрос смещается к локальным решениям"]},
        evidence=("https://example.org/market",),
        remote_agent="research.example",
        remote_task_id="remote-market-1",
    )
    risks = TaskResult(
        task_id="risks",
        owner="analyst",
        status="completed",
        output={"risks": ["источник покрывает только один регион"]},
        evidence=("fixture:risk-register",),
    )
    store.publish(market, expected_version=0, operation_id="publish:market")
    store.publish(risks, expected_version=0, operation_id="publish:risks")


def run_process(*, conflict_action: str | None = "keep_existing") -> ProcessReport:
    """Run fan-out → governed publication → fan-in.

    ``conflict_action=None`` deliberately leaves the conflict unresolved and proves
    that the writer cannot receive a context packet. Otherwise the lead explicitly
    chooses ``keep_existing`` or ``accept_proposed`` before fan-in continues.
    """

    tasks = (
        TaskSpec("market", "researcher", required_output_keys=("claims",)),
        TaskSpec("risks", "analyst", required_output_keys=("risks",)),
        TaskSpec(
            "brief",
            "writer",
            depends_on=("market", "risks"),
            required_output_keys=("text",),
        ),
    )
    store = CoordinationStore(tasks)
    _publish_sources(store)

    competing_market = TaskResult(
        task_id="market",
        owner="researcher",
        status="completed",
        output={"claims": ["спрос не изменился"]},
        evidence=("https://example.org/alternate",),
        remote_agent="research.example",
        remote_task_id="remote-market-2",
    )
    conflict = store.publish(
        competing_market,
        expected_version=0,
        operation_id="publish:market:competing",
    )

    blocked_before_resolution = False
    try:
        store.context_for("brief")
    except ContextUnavailable:
        blocked_before_resolution = True

    if conflict_action is None:
        return ProcessReport(
            status="needs_resolution",
            final_text=None,
            blocked_before_resolution=blocked_before_resolution,
            conflict_ids=(conflict.conflict_id,),
            event_kinds=tuple(event.kind for event in store.events),
        )

    store.resolve(
        conflict.conflict_id,
        action=conflict_action,
        resolved_by="lead",
    )
    packet = store.context_for("brief")
    claims = packet.dependencies["market"].output["claims"]
    risks = packet.dependencies["risks"].output["risks"]
    final_text = f"Вывод: {claims[0]}. Ограничение: {risks[0]}."
    final_result = TaskResult(
        task_id="brief",
        owner="writer",
        status="completed",
        output={"text": final_text},
        evidence=("task:market", "task:risks"),
    )
    final_decision = store.publish(
        final_result,
        expected_version=packet.expected_version,
        operation_id="publish:brief",
    )

    return ProcessReport(
        status="completed" if final_decision.status == "accepted" else "failed",
        final_text=final_text,
        blocked_before_resolution=blocked_before_resolution,
        conflict_ids=tuple(item.conflict_id for item in store.conflicts()),
        event_kinds=tuple(event.kind for event in store.events),
    )


if __name__ == "__main__":
    unresolved = run_process(conflict_action=None)
    completed = run_process(conflict_action="keep_existing")
    print("До решения lead:", unresolved)
    print("После решения lead:", completed)
