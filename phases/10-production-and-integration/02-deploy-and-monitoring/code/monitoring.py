"""Windowed health signals and rollout decisions for lesson 10.2.

The monitor consumes the safe integration event defined in lesson 10.1.  The event
sink adds observation time and latency; prompt, response and raw exception text never
enter this layer.  The example is deliberately offline and deterministic.
"""

from dataclasses import dataclass
from math import ceil, isfinite


ALLOWED_STATUSES = {"ok", "degraded", "failed"}
EXPECTED_ROUTE_BY_STATUS = {"ok": "ai", "degraded": "fallback", "failed": "none"}
REQUIRED_FIELDS = {
    "request_id",
    "feature",
    "task_class",
    "rollout_segment",
    "rollout_id",
    "status",
    "route",
    "trigger",
    "failure",
    "error_type",
}
FORBIDDEN_CONTENT_FIELDS = {
    "prompt",
    "response",
    "input",
    "output",
    "content",
    "error",
    "error_message",
    "exception",
    "exception_message",
}


def _is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
    )


def nearest_rank(values, percentile):
    """Return an exact nearest-rank percentile, or ``None`` for no values."""
    if not 0 < percentile <= 100:
        raise ValueError("percentile must be in (0, 100]")
    if not values:
        return None
    if not all(_is_number(value) for value in values):
        raise ValueError("percentile values must be finite numbers")
    ordered = sorted(values)
    rank = ceil(percentile / 100 * len(ordered))
    return ordered[rank - 1]


@dataclass(frozen=True)
class MonitoringPolicy:
    """Evidence gates for one rollout segment."""

    min_requests: int
    max_degraded_rate: float
    max_failed_rate: float
    max_p95_latency_ms: float
    rollback_on_any_failure: bool = False

    def __post_init__(self):
        if not isinstance(self.min_requests, int) or isinstance(self.min_requests, bool):
            raise ValueError("min_requests must be an integer")
        if self.min_requests <= 0:
            raise ValueError("min_requests must be positive")
        for value, name in (
            (self.max_degraded_rate, "max_degraded_rate"),
            (self.max_failed_rate, "max_failed_rate"),
        ):
            if not _is_number(value) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1")
        if not _is_number(self.max_p95_latency_ms) or self.max_p95_latency_ms < 0:
            raise ValueError("max_p95_latency_ms must be non-negative")
        if not isinstance(self.rollback_on_any_failure, bool):
            raise ValueError("rollback_on_any_failure must be boolean")


class HealthMonitor:
    """Store safe boundary events and evaluate a recent rollout window."""

    def __init__(self):
        self.events = []

    def record(self, event, *, observed_at, latency_ms):
        """Add operational metadata to one safe event from lesson 10.1."""
        if not isinstance(event, dict):
            raise ValueError("event must be a dict")

        missing = REQUIRED_FIELDS - event.keys()
        if missing:
            raise ValueError(f"event is missing required fields: {sorted(missing)}")

        forbidden = FORBIDDEN_CONTENT_FIELDS & {str(key).lower() for key in event}
        if forbidden:
            raise ValueError(f"raw content fields are forbidden: {sorted(forbidden)}")

        if event["status"] not in ALLOWED_STATUSES:
            raise ValueError("status must be ok, degraded, or failed")
        if event["route"] != EXPECTED_ROUTE_BY_STATUS[event["status"]]:
            raise ValueError("route does not match status")
        if event["status"] == "ok" and (event["trigger"] is not None or event["failure"] is not None):
            raise ValueError("ok events cannot have trigger or failure")
        if event["status"] == "degraded" and (event["trigger"] is None or event["failure"] is not None):
            raise ValueError("degraded events require trigger and no failure")
        if event["status"] == "failed" and event["failure"] is None:
            raise ValueError("failed events require failure")
        for field in (
            "request_id",
            "feature",
            "task_class",
            "rollout_segment",
            "rollout_id",
        ):
            if not isinstance(event[field], str) or not event[field].strip():
                raise ValueError(f"{field} must be a non-empty string")
        if not _is_number(observed_at):
            raise ValueError("observed_at must be a numeric timestamp")
        if not _is_number(latency_ms) or latency_ms < 0:
            raise ValueError("latency_ms must be non-negative")

        self.events.append(
            {
                **event,
                "observed_at": float(observed_at),
                "latency_ms": float(latency_ms),
            }
        )

    def _window(
        self,
        *,
        now,
        window_seconds,
        feature=None,
        rollout_segment=None,
        rollout_id=None,
    ):
        if not _is_number(now):
            raise ValueError("now must be a numeric timestamp")
        if not _is_number(window_seconds) or window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        for value, field in (
            (feature, "feature"),
            (rollout_segment, "rollout_segment"),
            (rollout_id, "rollout_id"),
        ):
            if value is not None and (
                not isinstance(value, str) or not value.strip()
            ):
                raise ValueError(f"{field} must be a non-empty string or None")

        start = now - window_seconds
        return [
            event
            for event in self.events
            if start < event["observed_at"] <= now
            and (feature is None or event["feature"] == feature)
            and (
                rollout_segment is None
                or event["rollout_segment"] == rollout_segment
            )
            and (rollout_id is None or event["rollout_id"] == rollout_id)
        ]

    def snapshot(
        self,
        *,
        now,
        window_seconds,
        feature=None,
        rollout_segment=None,
        rollout_id=None,
    ):
        """Calculate health signals for one rollout scope and recent window."""
        events = self._window(
            now=now,
            window_seconds=window_seconds,
            feature=feature,
            rollout_segment=rollout_segment,
            rollout_id=rollout_id,
        )
        total = len(events)

        def rate(status):
            if total == 0:
                return 0.0
            return sum(event["status"] == status for event in events) / total

        served_latencies = [
            event["latency_ms"]
            for event in events
            if event["status"] in {"ok", "degraded"}
        ]
        trigger_counts = {}
        for event in events:
            if event["trigger"] is not None:
                trigger_counts[event["trigger"]] = trigger_counts.get(event["trigger"], 0) + 1

        recent_problems = [
            {
                key: event[key]
                for key in (
                    "request_id",
                    "feature",
                    "rollout_segment",
                    "rollout_id",
                    "status",
                    "route",
                    "trigger",
                    "failure",
                    "error_type",
                    "latency_ms",
                )
            }
            for event in sorted(events, key=lambda item: item["observed_at"])
            if event["status"] != "ok"
        ][-5:]

        return {
            "scope": {
                "feature": feature,
                "rollout_segment": rollout_segment,
                "rollout_id": rollout_id,
            },
            "window": {
                "start_exclusive": float(now - window_seconds),
                "end_inclusive": float(now),
            },
            "total": total,
            "ok_rate": rate("ok"),
            "degraded_rate": rate("degraded"),
            "failed_rate": rate("failed"),
            "failed_requests": sum(
                event["status"] == "failed" for event in events
            ),
            "served_p95_latency_ms": nearest_rank(served_latencies, 95),
            "trigger_counts": trigger_counts,
            "recent_problems": recent_problems,
        }

    def evaluate(
        self,
        policy,
        *,
        now,
        window_seconds,
        feature=None,
        rollout_segment=None,
        rollout_id=None,
    ):
        """Return ``continue``, ``hold`` or ``rollback`` with explicit evidence."""
        if not isinstance(policy, MonitoringPolicy):
            raise ValueError("policy must be a MonitoringPolicy")

        snapshot = self.snapshot(
            now=now,
            window_seconds=window_seconds,
            feature=feature,
            rollout_segment=rollout_segment,
            rollout_id=rollout_id,
        )
        if policy.rollback_on_any_failure and snapshot["failed_requests"] > 0:
            return {
                "decision": "rollback",
                "reasons": ["hard_failed_request"],
                "snapshot": snapshot,
            }
        if snapshot["total"] < policy.min_requests:
            return {
                "decision": "hold",
                "reasons": ["insufficient_sample"],
                "snapshot": snapshot,
            }

        reasons = []
        if snapshot["degraded_rate"] > policy.max_degraded_rate:
            reasons.append("degraded_rate")
        if snapshot["failed_rate"] > policy.max_failed_rate:
            reasons.append("failed_rate")
        p95 = snapshot["served_p95_latency_ms"]
        if p95 is not None and p95 > policy.max_p95_latency_ms:
            reasons.append("served_p95_latency_ms")

        return {
            "decision": "rollback" if reasons else "continue",
            "reasons": reasons,
            "snapshot": snapshot,
        }


def _event(request_id, status="ok", *, trigger=None, failure=None):
    route = {"ok": "ai", "degraded": "fallback", "failed": "none"}[status]
    if status == "failed" and failure is None:
        failure = "invalid_fallback_output"
    return {
        "request_id": request_id,
        "feature": "ticket_summary",
        "task_class": "support_ticket",
        "rollout_segment": "internal_support_pilot",
        "rollout_id": "ticket-summary-r1",
        "status": status,
        "route": route,
        "trigger": trigger,
        "failure": failure,
        "error_type": "TimeoutError" if trigger == "recoverable_ai_error" else None,
    }


if __name__ == "__main__":
    monitor = HealthMonitor()
    for index in range(20):
        status = "ok"
        trigger = None
        if index == 18:
            status, trigger = "degraded", "recoverable_ai_error"
        if index == 19:
            status, trigger = "failed", "invalid_ai_output"
        monitor.record(
            _event(f"req-{index:03d}", status, trigger=trigger),
            observed_at=100 + index,
            latency_ms=200 + index * 20,
        )

    policy = MonitoringPolicy(
        min_requests=20,
        max_degraded_rate=0.10,
        max_failed_rate=0.02,
        max_p95_latency_ms=1000,
    )
    print(
        monitor.evaluate(
            policy,
            now=120,
            window_seconds=60,
            feature="ticket_summary",
            rollout_segment="internal_support_pilot",
            rollout_id="ticket-summary-r1",
        )
    )
