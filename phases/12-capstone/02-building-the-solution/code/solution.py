"""Provider-neutral walking skeleton for lesson 12.2.

The runner does not require an agent, MCP, memory, RAG, or model routing. Those
components belong in a personal Capstone only when the specification from 12.1
requires them. The mandatory mechanism here is the integration boundary:

validate scope -> process -> enforce budget -> pause for exact approval when
needed -> apply an effect -> emit safe events. Pre-effect failures can use a
controlled fallback; an ambiguous external effect fails closed.

The example uses deterministic adapters and needs only the standard library.
"""

import hashlib
from dataclasses import dataclass
from typing import Callable, Dict, FrozenSet, Optional, Tuple


Event = Dict[str, object]


@dataclass(frozen=True)
class BuildContract:
    """Executable subset of the 12.1 handoff used by this walking skeleton."""

    contract_id: str
    allowed_task_types: FrozenSet[str]
    allowed_destinations: FrozenSet[str]
    approval_destinations: FrozenSet[str] = frozenset()
    max_cost_usd: Optional[float] = None

    def __post_init__(self):
        if not self.contract_id.strip():
            raise ValueError("contract_id must not be empty")
        if not self.allowed_task_types:
            raise ValueError("allowed_task_types must not be empty")
        if not self.allowed_destinations:
            raise ValueError("allowed_destinations must not be empty")
        if not self.approval_destinations <= self.allowed_destinations:
            raise ValueError("approval destinations must also be allowed")
        if self.max_cost_usd is not None and self.max_cost_usd <= 0:
            raise ValueError("max_cost_usd must be positive")


@dataclass(frozen=True)
class Request:
    request_id: str
    task_type: str
    payload: str
    destination: str


@dataclass(frozen=True)
class StepResult:
    """Output plus the safe measurements required by the 12.1 contract."""

    output: str
    cost_usd: float
    usage_units: int
    duration_ms: int

    def __post_init__(self):
        if self.cost_usd < 0 or self.usage_units < 0 or self.duration_ms < 0:
            raise ValueError("measurements must be non-negative")


@dataclass(frozen=True)
class Checkpoint:
    """Exact prepared output paused before an approved effect.

    This teaching checkpoint lives in memory. If the personal specification
    requires restart durability, replace it with the mechanism from lesson 7.3.
    """

    request: Request
    step: StepResult
    events: Tuple[Event, ...]
    output_digest: str


@dataclass(frozen=True)
class ApprovalDecision:
    """A human decision bound to one request and one prepared output."""

    request_id: str
    output_digest: str
    approved: bool
    reviewer: str


@dataclass(frozen=True)
class RunResult:
    status: str
    output: Optional[str]
    reason: Optional[str]
    events: Tuple[Event, ...]
    checkpoint: Optional[Checkpoint] = None


class EffectNotApplied(Exception):
    """An effect adapter can prove that no external effect occurred."""


class ProcessRunner:
    """Run one vertical slice through contract, adapters, gates, and evidence."""

    def __init__(
        self,
        contract: BuildContract,
        processor: Callable[[Request], StepResult],
        effect: Optional[Callable[[Request, str], None]] = None,
        fallback: Optional[Callable[[Request, str], str]] = None,
    ):
        self.contract = contract
        self.processor = processor
        self.effect = effect
        self.fallback = fallback

    def _emit(self, events, request, stage, status, **safe_fields):
        event = {
            "contract_id": self.contract.contract_id,
            "request_id": request.request_id,
            "task_type": request.task_type,
            "stage": stage,
            "status": status,
        }
        event.update(safe_fields)
        events.append(event)

    @staticmethod
    def _finish(status, output, reason, events, checkpoint=None):
        return RunResult(status, output, reason, tuple(events), checkpoint)

    def _approval_digest(self, request, step):
        bound_value = "\x00".join(
            (self.contract.contract_id, request.request_id, request.destination, step.output)
        )
        return hashlib.sha256(bound_value.encode("utf-8")).hexdigest()

    def _validate(self, request):
        if not request.request_id.strip():
            return "missing_request_id"
        if not request.payload.strip():
            return "empty_payload"
        if request.task_type not in self.contract.allowed_task_types:
            return "task_type_not_allowed"
        if request.destination not in self.contract.allowed_destinations:
            return "destination_not_allowed"
        return None

    def _use_fallback(self, request, reason, events):
        if self.fallback is None:
            self._emit(events, request, "fallback", "unavailable", reason=reason)
            return self._finish("blocked", None, reason, events)

        try:
            output = self.fallback(request, reason)
        except Exception as exc:  # log the safe type, never the raw message
            self._emit(
                events,
                request,
                "fallback",
                "failed",
                reason=reason,
                error_type=type(exc).__name__,
            )
            return self._finish("blocked", None, "fallback_failed", events)

        self._emit(events, request, "fallback", "completed", reason=reason)
        return self._finish("fallback", output, reason, events)

    def _commit(self, request, step, events):
        if self.effect is not None:
            try:
                self.effect(request, step.output)
            except EffectNotApplied as exc:
                self._emit(
                    events,
                    request,
                    "effect",
                    "not_applied",
                    error_type=type(exc).__name__,
                )
                return self._use_fallback(request, "effect_not_applied", events)
            except Exception as exc:
                self._emit(
                    events,
                    request,
                    "effect",
                    "unknown",
                    error_type=type(exc).__name__,
                )
                return self._finish("blocked", None, "effect_state_unknown", events)
            self._emit(events, request, "effect", "completed")
        else:
            self._emit(events, request, "effect", "not_applicable")

        self._emit(events, request, "run", "completed")
        return self._finish("success", step.output, None, events)

    def run(self, request):
        """Prepare and, when allowed, complete one request."""

        events = []
        self._emit(events, request, "run", "received")

        violation = self._validate(request)
        if violation:
            self._emit(events, request, "contract", "blocked", reason=violation)
            return self._finish("blocked", None, violation, events)
        self._emit(events, request, "contract", "allowed")

        try:
            step = self.processor(request)
        except Exception as exc:
            self._emit(
                events,
                request,
                "process",
                "failed",
                error_type=type(exc).__name__,
            )
            return self._use_fallback(request, "processor_failed", events)

        self._emit(
            events,
            request,
            "process",
            "completed",
            usage_units=step.usage_units,
            cost_usd=step.cost_usd,
            duration_ms=step.duration_ms,
        )

        limit = self.contract.max_cost_usd
        if limit is not None and step.cost_usd > limit:
            self._emit(
                events,
                request,
                "budget",
                "blocked",
                actual_cost_usd=step.cost_usd,
                limit_usd=limit,
            )
            return self._use_fallback(request, "budget_exceeded", events)
        self._emit(events, request, "budget", "allowed", limit_usd=limit)

        if request.destination in self.contract.approval_destinations:
            self._emit(events, request, "approval", "pending")
            checkpoint = Checkpoint(
                request,
                step,
                tuple(events),
                self._approval_digest(request, step),
            )
            return self._finish(
                "needs_approval",
                step.output,
                "human_approval_required",
                events,
                checkpoint,
            )

        return self._commit(request, step, events)

    def resume(self, checkpoint, decision):
        """Resume the exact prepared output without running the processor again."""

        request = checkpoint.request
        events = list(checkpoint.events)
        invalid_reason = None
        if not decision.reviewer.strip():
            invalid_reason = "missing_reviewer"
        elif decision.request_id != request.request_id:
            invalid_reason = "approval_request_mismatch"
        elif decision.output_digest != checkpoint.output_digest:
            invalid_reason = "approval_output_mismatch"

        if invalid_reason:
            self._emit(events, request, "approval", "invalid", reason=invalid_reason)
            return self._finish("blocked", None, invalid_reason, events)

        if not decision.approved:
            self._emit(events, request, "approval", "rejected")
            return self._use_fallback(request, "approval_rejected", events)

        self._emit(events, request, "approval", "approved")
        return self._commit(request, checkpoint.step, events)


def example_processor(request):
    """A deterministic adapter; replace it with only what the 12.1 spec needs."""

    return StepResult(
        output=f"черновик: {request.payload}",
        cost_usd=0.002,
        usage_units=len(request.payload.split()),
        duration_ms=40,
    )


def example_fallback(request, reason):
    return f"ручной путь для {request.request_id}: {reason}"


if __name__ == "__main__":
    delivered = []
    contract = BuildContract(
        contract_id="capstone-spec-v1",
        allowed_task_types=frozenset({"support_draft"}),
        allowed_destinations=frozenset({"preview", "send"}),
        approval_destinations=frozenset({"send"}),
        max_cost_usd=0.01,
    )
    runner = ProcessRunner(
        contract,
        example_processor,
        effect=lambda request, output: delivered.append((request.request_id, output)),
        fallback=example_fallback,
    )

    preview = runner.run(Request("req-1", "support_draft", "ответ о возврате", "preview"))
    pending = runner.run(Request("req-2", "support_draft", "ответ о доставке", "send"))
    decision = ApprovalDecision(
        request_id="req-2",
        output_digest=pending.checkpoint.output_digest,
        approved=True,
        reviewer="operator-1",
    )
    sent = runner.resume(pending.checkpoint, decision)

    print("preview:", preview.status, preview.output)
    print("approval:", pending.status, "->", sent.status)
    print("delivered:", delivered)
