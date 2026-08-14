from dataclasses import replace
from decimal import Decimal

import pytest

from telemetry import (
    RateCard,
    RunManifest,
    TokenUsage,
    UsageLedger,
    compare_manifests,
)


def _event(
    request_id="req-001",
    *,
    status="ok",
    rollout_segment="internal_support_pilot",
    rollout_id="ticket-summary-r1",
    trigger=None,
    failure=None,
):
    route = {"ok": "ai", "degraded": "fallback", "failed": "none"}[status]
    if status == "failed" and failure is None:
        failure = "unexpected_ai_error"
    return {
        "request_id": request_id,
        "feature": "ticket_summary",
        "task_class": "support_ticket",
        "rollout_segment": rollout_segment,
        "rollout_id": rollout_id,
        "status": status,
        "route": route,
        "trigger": trigger,
        "failure": failure,
        "error_type": "TimeoutError" if trigger == "recoverable_ai_error" else None,
    }


def _manifest():
    return RunManifest(
        provider="example-provider",
        model_id="model-stable",
        prompt_version="summary-v3",
        temperature=0.0,
        max_output_tokens=300,
        code_version="release-42",
        workload_version="support-eval-v2",
        grader_version="summary-rubric-v1",
    )


def _card(**changes):
    values = {
        "rate_card_id": "example-usd-2026-08",
        "provider": "example-provider",
        "model_id": "model-stable",
        "currency": "USD",
        "input_per_million": Decimal("3"),
        "output_per_million": Decimal("15"),
    }
    values.update(changes)
    return RateCard(**values)


def _record(ledger, event=None, **changes):
    values = {
        "event": event or _event(),
        "usage_status": "reported",
        "usage": TokenUsage(1200, 180),
        "manifest": _manifest(),
        "rate_card": _card(),
    }
    values.update(changes)
    return ledger.record(**values)


def test_reported_usage_is_joined_to_safe_request_and_evidence():
    record = _record(UsageLedger())

    assert record["request_id"] == "req-001"
    assert record["rollout_segment"] == "internal_support_pilot"
    assert record["rollout_id"] == "ticket-summary-r1"
    assert record["manifest_fingerprint"] == _manifest().fingerprint()
    assert record["rate_card_id"] == "example-usd-2026-08"
    assert record["cost"] == Decimal("0.0063")


def test_summary_aggregates_usage_by_feature_without_rounding_money():
    ledger = UsageLedger()
    _record(ledger)
    _record(
        ledger,
        event={**_event("req-002"), "feature": "ticket_summary"},
        usage=TokenUsage(1, 1),
    )

    summary = ledger.summary(feature="ticket_summary")
    assert summary["requests"] == 2
    assert summary["input_tokens"] == 1201
    assert summary["output_tokens"] == 181
    assert summary["cost_by_currency"] == {"USD": Decimal("0.006318")}


def test_summary_isolates_rollout_segment_and_rollout_id():
    ledger = UsageLedger()
    _record(ledger)
    _record(
        ledger,
        event=_event("req-control", rollout_segment="control"),
        usage=TokenUsage(10, 1),
    )
    _record(
        ledger,
        event=_event("req-old", rollout_id="ticket-summary-r0"),
        usage=TokenUsage(20, 2),
    )

    summary = ledger.summary(
        feature="ticket_summary",
        rollout_segment="internal_support_pilot",
        rollout_id="ticket-summary-r1",
    )

    assert summary["requests"] == 1
    assert summary["input_tokens"] == 1200
    assert summary["scope"] == {
        "feature": "ticket_summary",
        "rollout_segment": "internal_support_pilot",
        "rollout_id": "ticket-summary-r1",
    }


def test_by_feature_keeps_attribution_instead_of_only_a_grand_total():
    ledger = UsageLedger()
    _record(ledger)
    _record(
        ledger,
        event={**_event("req-002"), "feature": "reply_draft"},
        usage=TokenUsage(100, 20),
    )

    assert ledger.by_feature()["ticket_summary"]["requests"] == 1
    assert ledger.by_feature()["reply_draft"]["output_tokens"] == 20


def test_unavailable_usage_is_counted_as_unknown_not_zero_cost():
    ledger = UsageLedger()
    record = _record(
        ledger,
        event=_event(
            status="degraded",
            trigger="recoverable_ai_error",
        ),
        usage_status="unavailable",
        usage=None,
    )

    assert record["cost"] is None
    assert ledger.summary()["unavailable_usage_requests"] == 1
    assert ledger.summary()["cost_by_currency"] == {}


def test_not_billed_request_has_explicit_zero_and_no_tokens():
    ledger = UsageLedger()
    record = _record(
        ledger,
        event=_event(status="degraded", trigger="feature_disabled"),
        usage_status="not_billed",
        usage=None,
    )

    assert record["input_tokens"] is None
    assert record["cost"] == Decimal("0")
    assert ledger.summary()["not_billed_requests"] == 1


def test_duplicate_request_id_is_rejected_before_double_counting():
    ledger = UsageLedger()
    _record(ledger)

    with pytest.raises(ValueError, match="unique"):
        _record(ledger)


def test_raw_content_and_exception_messages_are_rejected():
    for forbidden in ("prompt", "response", "error_message"):
        with pytest.raises(ValueError, match="forbidden"):
            _record(UsageLedger(), event={**_event(), forbidden: "secret text"})


def test_boundary_status_route_and_failure_contract_is_preserved():
    bad_route = {**_event(), "route": "fallback"}
    bad_failure = _event(status="failed", failure="unexpected_ai_error")
    bad_failure["failure"] = None

    with pytest.raises(ValueError, match="route"):
        _record(UsageLedger(), event=bad_route)
    with pytest.raises(ValueError, match="require failure"):
        _record(UsageLedger(), event=bad_failure)


def test_reported_missing_or_unreported_present_usage_is_rejected():
    with pytest.raises(ValueError, match="requires TokenUsage"):
        _record(UsageLedger(), usage=None)
    with pytest.raises(ValueError, match="must not include"):
        _record(UsageLedger(), usage_status="unavailable")


def test_token_usage_rejects_negative_non_integer_and_boolean_counts():
    for value in (-1, 1.5, True):
        with pytest.raises(ValueError, match="non-negative integer"):
            TokenUsage(value, 0)


def test_rate_card_requires_exact_non_negative_decimal_rates():
    with pytest.raises(ValueError, match="Decimal"):
        _card(input_per_million=3.0)
    with pytest.raises(ValueError, match="Decimal"):
        _card(output_per_million=Decimal("-1"))


def test_rate_card_must_match_manifest_provider_and_model():
    with pytest.raises(ValueError, match="must match"):
        _record(UsageLedger(), rate_card=_card(model_id="another-model"))


def test_fingerprint_is_canonical_but_not_a_determinism_claim():
    first = _manifest()
    second = RunManifest(**first.payload())
    equivalent_number = replace(first, temperature=0)

    assert first.fingerprint() == second.fingerprint()
    assert first.fingerprint() == equivalent_number.fingerprint()
    assert len(first.fingerprint()) == 16


def test_each_recorded_manifest_change_changes_its_fingerprint():
    baseline = _manifest()
    candidates = (
        replace(baseline, model_id="model-next"),
        replace(baseline, prompt_version="summary-v4"),
        replace(baseline, temperature=0.7),
        replace(baseline, workload_version="support-eval-v3"),
        replace(baseline, grader_version="summary-rubric-v2"),
    )

    assert all(item.fingerprint() != baseline.fingerprint() for item in candidates)


def test_one_declared_change_forms_a_controlled_comparison_context():
    baseline = _manifest()
    candidate = replace(baseline, prompt_version="summary-v4")

    report = compare_manifests(
        baseline,
        candidate,
        intended_changes={"prompt_version"},
    )

    assert report["decision"] == "controlled_context"
    assert set(report["changes"]) == {"prompt_version"}
    assert report["baseline_fingerprint"] != report["candidate_fingerprint"]


def test_unexpected_change_makes_the_comparison_context_confounded():
    baseline = _manifest()
    candidate = replace(
        baseline,
        prompt_version="summary-v4",
        grader_version="summary-rubric-v2",
    )

    report = compare_manifests(
        baseline,
        candidate,
        intended_changes={"prompt_version"},
    )

    assert report["decision"] == "confounded_context"
    assert report["unexpected_changes"] == ["grader_version"]


def test_declared_but_absent_change_is_not_silently_accepted():
    report = compare_manifests(
        _manifest(),
        _manifest(),
        intended_changes={"prompt_version"},
    )

    assert report["decision"] == "confounded_context"
    assert report["missing_intended_changes"] == ["prompt_version"]


def test_unknown_intended_change_name_is_rejected():
    with pytest.raises(ValueError, match="unknown intended"):
        compare_manifests(
            _manifest(),
            _manifest(),
            intended_changes={"magic_parameter"},
        )
