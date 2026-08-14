import pytest

from monitoring import HealthMonitor, MonitoringPolicy, nearest_rank


def event(
    request_id,
    status="ok",
    *,
    feature="ticket_summary",
    rollout_segment="internal_support_pilot",
    rollout_id="ticket-summary-r1",
    trigger=None,
    failure=None,
):
    route = {"ok": "ai", "degraded": "fallback", "failed": "none"}[status]
    if status == "failed" and failure is None:
        failure = "invalid_fallback_output"
    return {
        "request_id": request_id,
        "feature": feature,
        "task_class": "support_ticket",
        "rollout_segment": rollout_segment,
        "rollout_id": rollout_id,
        "status": status,
        "route": route,
        "trigger": trigger,
        "failure": failure,
        "error_type": "TimeoutError" if trigger == "recoverable_ai_error" else None,
    }


def policy(**overrides):
    values = {
        "min_requests": 5,
        "max_degraded_rate": 0.20,
        "max_failed_rate": 0.10,
        "max_p95_latency_ms": 1000,
    }
    values.update(overrides)
    return MonitoringPolicy(**values)


def populated_monitor():
    monitor = HealthMonitor()
    rows = [
        ("ok", None, 100),
        ("ok", None, 200),
        ("ok", None, 300),
        ("degraded", "recoverable_ai_error", 400),
        ("failed", "invalid_ai_output", 5000),
    ]
    for index, (status, trigger, latency) in enumerate(rows, start=1):
        monitor.record(
            event(f"req-{index}", status, trigger=trigger),
            observed_at=100 + index,
            latency_ms=latency,
        )
    return monitor


def test_nearest_rank_uses_ceil_not_python_round():
    assert nearest_rank([1, 2, 3, 4, 5], 50) == 3


def test_snapshot_preserves_ok_degraded_and_failed_states():
    snapshot = populated_monitor().snapshot(now=110, window_seconds=20)
    assert snapshot["total"] == 5
    assert snapshot["ok_rate"] == 0.6
    assert snapshot["degraded_rate"] == 0.2
    assert snapshot["failed_rate"] == 0.2
    assert snapshot["trigger_counts"] == {
        "recoverable_ai_error": 1,
        "invalid_ai_output": 1,
    }


def test_failed_latency_does_not_make_served_latency_look_slow():
    snapshot = populated_monitor().snapshot(now=110, window_seconds=20)
    assert snapshot["served_p95_latency_ms"] == 400


def test_snapshot_uses_time_window_and_feature_segment():
    monitor = populated_monitor()
    monitor.record(event("other", feature="other_feature"), observed_at=109, latency_ms=999)
    monitor.record(
        event("control", rollout_segment="control"),
        observed_at=109,
        latency_ms=999,
    )
    monitor.record(
        event("old-rollout", rollout_id="ticket-summary-r0"),
        observed_at=109,
        latency_ms=999,
    )
    monitor.record(event("old"), observed_at=80, latency_ms=999)
    snapshot = monitor.snapshot(
        now=110,
        window_seconds=20,
        feature="ticket_summary",
        rollout_segment="internal_support_pilot",
        rollout_id="ticket-summary-r1",
    )
    assert snapshot["total"] == 5
    assert snapshot["scope"] == {
        "feature": "ticket_summary",
        "rollout_segment": "internal_support_pilot",
        "rollout_id": "ticket-summary-r1",
    }
    assert snapshot["window"] == {
        "start_exclusive": 90.0,
        "end_inclusive": 110.0,
    }


def test_low_sample_holds_rollout_even_when_all_requests_are_ok():
    monitor = HealthMonitor()
    for index in range(4):
        monitor.record(event(f"req-{index}"), observed_at=index + 1, latency_ms=100)
    result = monitor.evaluate(policy(min_requests=5), now=10, window_seconds=20)
    assert result["decision"] == "hold"
    assert result["reasons"] == ["insufficient_sample"]


def test_hard_failure_rolls_back_before_minimum_sample():
    monitor = HealthMonitor()
    monitor.record(
        event("req-critical", status="failed", failure="unexpected_ai_error"),
        observed_at=1,
        latency_ms=5,
    )

    result = monitor.evaluate(
        policy(min_requests=50, rollback_on_any_failure=True),
        now=10,
        window_seconds=20,
    )

    assert result["decision"] == "rollback"
    assert result["reasons"] == ["hard_failed_request"]
    assert result["snapshot"]["failed_requests"] == 1


def test_failed_rate_breach_rolls_back_with_evidence():
    result = populated_monitor().evaluate(policy(), now=110, window_seconds=20)
    assert result["decision"] == "rollback"
    assert "failed_rate" in result["reasons"]
    assert result["snapshot"]["recent_problems"][-1]["request_id"] == "req-5"


def test_degraded_rate_breach_rolls_back():
    result = populated_monitor().evaluate(
        policy(max_degraded_rate=0.10, max_failed_rate=0.25),
        now=110,
        window_seconds=20,
    )
    assert result["decision"] == "rollback"
    assert result["reasons"] == ["degraded_rate"]


def test_served_latency_breach_rolls_back():
    result = populated_monitor().evaluate(
        policy(max_failed_rate=0.25, max_p95_latency_ms=399),
        now=110,
        window_seconds=20,
    )
    assert result["decision"] == "rollback"
    assert result["reasons"] == ["served_p95_latency_ms"]


def test_healthy_window_continues_rollout():
    monitor = HealthMonitor()
    for index in range(5):
        monitor.record(event(f"req-{index}"), observed_at=index + 1, latency_ms=100 + index)
    result = monitor.evaluate(policy(), now=10, window_seconds=20)
    assert result["decision"] == "continue"
    assert result["reasons"] == []


@pytest.mark.parametrize("field", ["prompt", "response", "error_message"])
def test_raw_content_fields_are_rejected(field):
    unsafe = {**event("req-1"), field: "sensitive text"}
    with pytest.raises(ValueError, match="raw content fields are forbidden"):
        HealthMonitor().record(unsafe, observed_at=1, latency_ms=100)


def test_invalid_operational_fields_are_rejected():
    invalid = {**event("req-1"), "status": "success"}
    with pytest.raises(ValueError, match="status"):
        HealthMonitor().record(invalid, observed_at=1, latency_ms=100)
    with pytest.raises(ValueError, match="latency_ms"):
        HealthMonitor().record(event("req-2"), observed_at=1, latency_ms=-1)
    with pytest.raises(ValueError, match="latency_ms"):
        HealthMonitor().record(event("req-3"), observed_at=1, latency_ms=float("nan"))
    inconsistent = {**event("req-4"), "route": "fallback"}
    with pytest.raises(ValueError, match="route does not match status"):
        HealthMonitor().record(inconsistent, observed_at=1, latency_ms=100)
    missing_scope = {**event("req-5"), "rollout_segment": " "}
    with pytest.raises(ValueError, match="rollout_segment"):
        HealthMonitor().record(missing_scope, observed_at=1, latency_ms=100)


def test_policy_rejects_impossible_thresholds():
    with pytest.raises(ValueError, match="max_failed_rate"):
        policy(max_failed_rate=1.1)
    with pytest.raises(ValueError, match="rollback_on_any_failure"):
        policy(rollback_on_any_failure="yes")
