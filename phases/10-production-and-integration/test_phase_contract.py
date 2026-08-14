"""Maintainer checks for the executable contract shared by lessons 10.1-10.4.

This file is not a fifth student exercise.  It catches drift between lesson-local
implementations while every lesson remains runnable from scratch in its own folder.
"""

from decimal import Decimal
import importlib.util
from pathlib import Path
import sys

import pytest


PHASE_DIR = Path(__file__).resolve().parent


def _load(module_name, relative_path):
    spec = importlib.util.spec_from_file_location(
        module_name, PHASE_DIR / relative_path
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


integration = _load(
    "phase10_integration", "01-integration-into-workspaces/code/integration.py"
)
monitoring = _load(
    "phase10_monitoring", "02-deploy-and-monitoring/code/monitoring.py"
)
telemetry = _load(
    "phase10_telemetry", "03-telemetry-and-reproducibility/code/telemetry.py"
)
tracing = _load(
    "phase10_tracing", "04-observability-tracing/code/tracer.py"
)


SCOPE = {
    "feature": "ticket_summary",
    "task_class": "support_ticket",
    "rollout_segment": "internal_support_pilot",
    "rollout_id": "ticket-summary-r1",
}


def _valid_summary(result):
    return (
        isinstance(result, dict)
        and isinstance(result.get("summary"), str)
        and bool(result["summary"].strip())
        and isinstance(result.get("needs_review"), bool)
    )


def _boundary(ai_fn=None):
    events = []
    boundary = integration.AIBoundary(
        ai_fn
        or (lambda _text: {"summary": "Готово", "needs_review": False}),
        lambda _text: {"summary": "Передано человеку", "needs_review": True},
        _valid_summary,
        events.append,
    )
    return boundary, events


def _manifest():
    return telemetry.RunManifest(
        provider="example-provider",
        model_id="model-stable",
        prompt_version="summary-v3",
        temperature=0.0,
        max_output_tokens=300,
        code_version="release-42",
        workload_version="support-eval-v2",
        grader_version="summary-rubric-v1",
    )


def _rate_card():
    return telemetry.RateCard(
        rate_card_id="example-usd-2026-08",
        provider="example-provider",
        model_id="model-stable",
        currency="USD",
        input_per_million=Decimal("3"),
        output_per_million=Decimal("15"),
    )


def test_one_request_keeps_scope_across_event_monitor_usage_and_trace():
    boundary, events = _boundary()
    boundary.run("текст тикета", request_id="req-e2e", **SCOPE)
    event = events[0]

    monitor = monitoring.HealthMonitor()
    monitor.record(event, observed_at=100, latency_ms=420)
    decision = monitor.evaluate(
        monitoring.MonitoringPolicy(
            min_requests=1,
            max_degraded_rate=0.1,
            max_failed_rate=0.01,
            max_p95_latency_ms=1000,
        ),
        now=100,
        window_seconds=60,
        **{key: SCOPE[key] for key in ("feature", "rollout_segment", "rollout_id")},
    )

    manifest = _manifest()
    usage_record = telemetry.UsageLedger().record(
        event,
        usage_status="reported",
        usage=telemetry.TokenUsage(1200, 180),
        manifest=manifest,
        rate_card=_rate_card(),
    )

    tracer = tracing.Tracer(
        request_id="req-e2e",
        manifest_fingerprint=manifest.fingerprint(),
        **SCOPE,
    )
    with tracer.span("invoke_agent"):
        with tracer.span(
            "chat", attributes={"gen_ai.request.model": "model-stable"}
        ):
            pass
    trace_report = tracer.report()

    assert decision["decision"] == "continue"
    for field, expected in {"request_id": "req-e2e", **SCOPE}.items():
        assert event[field] == expected
        assert monitor.events[0][field] == expected
        assert usage_record[field] == expected
        assert trace_report[field] == expected
    assert usage_record["manifest_fingerprint"] == trace_report["manifest_fingerprint"]
    assert trace_report["root_status"] == "ok"
    assert trace_report["has_failed_spans"] is False


def test_control_events_do_not_inflate_pilot_degradation_rate():
    boundary, events = _boundary()
    boundary.run("pilot", request_id="req-pilot", **SCOPE)
    boundary.run(
        "control",
        request_id="req-control",
        enabled=False,
        **{**SCOPE, "rollout_segment": "control"},
    )

    monitor = monitoring.HealthMonitor()
    for index, event in enumerate(events, start=1):
        monitor.record(event, observed_at=index, latency_ms=100)
    snapshot = monitor.snapshot(
        now=10,
        window_seconds=20,
        feature=SCOPE["feature"],
        rollout_segment=SCOPE["rollout_segment"],
        rollout_id=SCOPE["rollout_id"],
    )

    assert snapshot["total"] == 1
    assert snapshot["ok_rate"] == 1.0
    assert snapshot["degraded_rate"] == 0.0


def test_hard_failure_rolls_back_before_statistical_sample_is_full():
    def broken_ai(_text):
        raise KeyError("implementation defect")

    boundary, events = _boundary(broken_ai)
    with pytest.raises(KeyError):
        boundary.run("ticket", request_id="req-critical", **SCOPE)

    monitor = monitoring.HealthMonitor()
    monitor.record(events[0], observed_at=1, latency_ms=5)
    decision = monitor.evaluate(
        monitoring.MonitoringPolicy(
            min_requests=50,
            max_degraded_rate=0.1,
            max_failed_rate=0.01,
            max_p95_latency_ms=1000,
            rollback_on_any_failure=True,
        ),
        now=10,
        window_seconds=20,
        feature=SCOPE["feature"],
        rollout_segment=SCOPE["rollout_segment"],
        rollout_id=SCOPE["rollout_id"],
    )

    assert decision["decision"] == "rollback"
    assert decision["reasons"] == ["hard_failed_request"]
