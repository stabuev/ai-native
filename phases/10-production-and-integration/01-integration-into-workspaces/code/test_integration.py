import pytest

from integration import AIBoundary, IntegrationResult, IntegrationUnavailable


def _valid(result):
    return (
        isinstance(result, dict)
        and isinstance(result.get("summary"), str)
        and bool(result["summary"].strip())
        and isinstance(result.get("needs_review"), bool)
    )


def _fallback(_text):
    return {"summary": "Передано человеку", "needs_review": True}


def _boundary(ai_fn=lambda _text: {"summary": "Готово", "needs_review": False}, **changes):
    events = []
    options = {
        "ai_fn": ai_fn,
        "fallback_fn": _fallback,
        "validate_fn": _valid,
        "event_sink": events.append,
    }
    options.update(changes)
    return AIBoundary(**options), events


def _run(boundary, **changes):
    context = {
        "request_id": "req-001",
        "feature": "ticket_summary",
        "task_class": "support_ticket",
        "rollout_segment": "internal_support_pilot",
        "rollout_id": "ticket-summary-r1",
    }
    context.update(changes)
    return boundary.run("текст тикета", **context)


def test_valid_ai_output_uses_ai_route_and_emits_success():
    boundary, events = _boundary()

    result = _run(boundary)

    assert result == IntegrationResult(
        {"summary": "Готово", "needs_review": False}, "ai", False
    )
    assert events == [
        {
            "request_id": "req-001",
            "feature": "ticket_summary",
            "task_class": "support_ticket",
            "rollout_segment": "internal_support_pilot",
            "rollout_id": "ticket-summary-r1",
            "status": "ok",
            "route": "ai",
            "trigger": None,
            "failure": None,
            "error_type": None,
        }
    ]


def test_disabled_feature_skips_ai_and_uses_valid_fallback():
    calls = []
    boundary, events = _boundary(ai_fn=lambda text: calls.append(text))

    result = _run(boundary, enabled=False)

    assert calls == []
    assert result.route == "fallback"
    assert result.degraded is True
    assert events[0]["trigger"] == "feature_disabled"


def test_declared_recoverable_error_degrades_and_keeps_safe_error_type():
    def timeout(_text):
        raise TimeoutError("secret provider response")

    boundary, events = _boundary(ai_fn=timeout)

    result = _run(boundary)

    assert result.value["needs_review"] is True
    assert events[0]["trigger"] == "recoverable_ai_error"
    assert events[0]["error_type"] == "TimeoutError"
    assert "secret provider response" not in repr(events)


def test_unexpected_programming_error_is_recorded_and_not_disguised_as_fallback():
    fallback_calls = []

    def bug(_text):
        raise KeyError("missing implementation field")

    boundary, events = _boundary(
        ai_fn=bug,
        fallback_fn=lambda text: fallback_calls.append(text),
    )

    with pytest.raises(KeyError):
        _run(boundary)

    assert fallback_calls == []
    assert events[0]["failure"] == "unexpected_ai_error"
    assert events[0]["error_type"] == "KeyError"


def test_invalid_ai_output_uses_fallback_even_without_exception():
    boundary, events = _boundary(
        ai_fn=lambda _text: {"summary": "", "needs_review": False}
    )

    result = _run(boundary)

    assert result.route == "fallback"
    assert events[0]["trigger"] == "invalid_ai_output"


def test_invalid_fallback_is_an_explicit_integration_failure():
    boundary, events = _boundary(
        fallback_fn=lambda _text: {"summary": "", "needs_review": True}
    )

    with pytest.raises(IntegrationUnavailable, match="fallback output is invalid"):
        _run(boundary, enabled=False)

    assert events[0]["status"] == "failed"
    assert events[0]["failure"] == "invalid_fallback_output"


def test_fallback_exception_is_wrapped_as_an_explicit_integration_failure():
    def broken_fallback(_text):
        raise RuntimeError("manual queue unavailable")

    boundary, events = _boundary(fallback_fn=broken_fallback)

    with pytest.raises(IntegrationUnavailable, match="fallback execution failed"):
        _run(boundary, enabled=False)

    assert events[0]["route"] == "none"
    assert events[0]["failure"] == "fallback_error"


def test_validator_contract_error_is_not_misreported_as_bad_model_output():
    boundary, events = _boundary(validate_fn=lambda _result: "yes")

    with pytest.raises(TypeError, match="validate_fn must return bool"):
        _run(boundary)

    assert events[0]["failure"] == "ai_validation_error"


@pytest.mark.parametrize(
    "field",
    ["request_id", "feature", "task_class", "rollout_segment", "rollout_id"],
)
def test_operational_context_fields_are_required(field):
    boundary, events = _boundary()

    with pytest.raises(ValueError, match=field):
        _run(boundary, **{field: " "})

    assert events == []


def test_feature_flag_decision_must_be_boolean():
    boundary, events = _boundary()

    with pytest.raises(ValueError, match="enabled must be boolean"):
        _run(boundary, enabled="yes")

    assert events == []
