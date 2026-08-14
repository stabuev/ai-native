"""A safe, observable boundary around one optional AI step.

The example is deliberately offline.  A production caller replaces ``ai_fn`` with a
provider call and sends emitted events to the monitoring layer introduced in lesson
10.2.  No prompt, response, or exception message is written to an event.
"""

from dataclasses import dataclass


class IntegrationUnavailable(RuntimeError):
    """Neither the AI path nor the declared fallback produced a valid result."""


@dataclass(frozen=True)
class IntegrationResult:
    """The value returned to the process and the route that produced it."""

    value: object
    route: str
    degraded: bool


def _non_empty_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


class AIBoundary:
    """Run one validated AI step behind a per-request flag and safe fallback.

    ``recoverable_errors`` is an explicit policy.  Only those errors may degrade to the
    fallback.  Unexpected programming or contract errors are recorded and re-raised so
    that the boundary does not make a broken deployment look healthy.
    """

    def __init__(
        self,
        ai_fn,
        fallback_fn,
        validate_fn,
        event_sink,
        *,
        recoverable_errors=(TimeoutError, ConnectionError),
    ):
        for value, name in (
            (ai_fn, "ai_fn"),
            (fallback_fn, "fallback_fn"),
            (validate_fn, "validate_fn"),
            (event_sink, "event_sink"),
        ):
            if not callable(value):
                raise ValueError(f"{name} must be callable")
        if not isinstance(recoverable_errors, tuple) or not recoverable_errors:
            raise ValueError("recoverable_errors must be a non-empty tuple")
        if not all(isinstance(item, type) and issubclass(item, Exception) for item in recoverable_errors):
            raise ValueError("recoverable_errors must contain exception classes")

        self.ai_fn = ai_fn
        self.fallback_fn = fallback_fn
        self.validate_fn = validate_fn
        self.event_sink = event_sink
        self.recoverable_errors = recoverable_errors

    def _event(
        self,
        context,
        *,
        status,
        route,
        trigger=None,
        failure=None,
        error_type=None,
    ):
        event = {
            **context,
            "status": status,
            "route": route,
            "trigger": trigger,
            "failure": failure,
            "error_type": error_type,
        }
        self.event_sink(event)

    def _is_valid(self, value):
        verdict = self.validate_fn(value)
        if not isinstance(verdict, bool):
            raise TypeError("validate_fn must return bool")
        return verdict

    def _fallback(self, value, context, *, trigger, error_type=None):
        try:
            fallback_value = self.fallback_fn(value)
        except Exception as error:
            self._event(
                context,
                status="failed",
                route="none",
                trigger=trigger,
                failure="fallback_error",
                error_type=type(error).__name__,
            )
            raise IntegrationUnavailable("fallback execution failed") from error

        try:
            fallback_valid = self._is_valid(fallback_value)
        except Exception as error:
            self._event(
                context,
                status="failed",
                route="none",
                trigger=trigger,
                failure="fallback_validation_error",
                error_type=type(error).__name__,
            )
            raise IntegrationUnavailable("fallback validation failed") from error

        if not fallback_valid:
            self._event(
                context,
                status="failed",
                route="none",
                trigger=trigger,
                failure="invalid_fallback_output",
            )
            raise IntegrationUnavailable("fallback output is invalid")

        self._event(
            context,
            status="degraded",
            route="fallback",
            trigger=trigger,
            error_type=error_type,
        )
        return IntegrationResult(fallback_value, "fallback", True)

    def run(
        self,
        value,
        *,
        request_id,
        feature,
        task_class,
        rollout_segment,
        rollout_id,
        enabled=True,
    ):
        """Return a validated result or raise an explicit integration failure."""

        if not isinstance(enabled, bool):
            raise ValueError("enabled must be boolean")
        context = {
            "request_id": _non_empty_text(request_id, "request_id"),
            "feature": _non_empty_text(feature, "feature"),
            "task_class": _non_empty_text(task_class, "task_class"),
            "rollout_segment": _non_empty_text(
                rollout_segment, "rollout_segment"
            ),
            "rollout_id": _non_empty_text(rollout_id, "rollout_id"),
        }

        if not enabled:
            return self._fallback(value, context, trigger="feature_disabled")

        try:
            ai_value = self.ai_fn(value)
        except Exception as error:
            if isinstance(error, self.recoverable_errors):
                return self._fallback(
                    value,
                    context,
                    trigger="recoverable_ai_error",
                    error_type=type(error).__name__,
                )
            self._event(
                context,
                status="failed",
                route="none",
                failure="unexpected_ai_error",
                error_type=type(error).__name__,
            )
            raise

        try:
            ai_valid = self._is_valid(ai_value)
        except Exception as error:
            self._event(
                context,
                status="failed",
                route="none",
                failure="ai_validation_error",
                error_type=type(error).__name__,
            )
            raise

        if not ai_valid:
            return self._fallback(value, context, trigger="invalid_ai_output")

        self._event(context, status="ok", route="ai")
        return IntegrationResult(ai_value, "ai", False)


if __name__ == "__main__":
    events = []

    def ai_summary(text):
        if "таймаут" in text:
            raise TimeoutError("provider details stay out of the event")
        if "мусор" in text:
            return {"summary": "", "needs_review": False}
        return {"summary": " ".join(text.split()[:5]), "needs_review": False}

    def manual_queue(_text):
        return {"summary": "Передано человеку", "needs_review": True}

    def valid_summary(result):
        return (
            isinstance(result, dict)
            and isinstance(result.get("summary"), str)
            and bool(result["summary"].strip())
            and isinstance(result.get("needs_review"), bool)
        )

    boundary = AIBoundary(ai_summary, manual_queue, valid_summary, events.append)
    common = {
        "feature": "ticket_summary",
        "task_class": "support_ticket",
        "rollout_segment": "internal_support_pilot",
        "rollout_id": "ticket-summary-r1",
    }
    print(boundary.run("Обычный длинный тикет клиента", request_id="req-1", **common))
    print(boundary.run("Провайдер вернул таймаут", request_id="req-2", **common))
    print(boundary.run("Модель вернула мусор", request_id="req-3", **common))
    print(boundary.run("ИИ выключен", request_id="req-4", enabled=False, **common))
    print("events:", events)
