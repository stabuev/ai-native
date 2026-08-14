"""Usage telemetry and controlled-comparison evidence for lesson 10.3.

The ledger joins a safe integration event from lesson 10.1 with provider-reported
token usage, an explicit rate card, and a versioned run manifest.  Raw prompts,
responses, and exception messages are deliberately rejected.
"""

from dataclasses import asdict, dataclass
from decimal import Decimal
import hashlib
import json
from math import isfinite


ALLOWED_STATUSES = {"ok", "degraded", "failed"}
EXPECTED_ROUTE_BY_STATUS = {"ok": "ai", "degraded": "fallback", "failed": "none"}
REQUIRED_EVENT_FIELDS = {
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
USAGE_STATUSES = {"reported", "not_billed", "unavailable"}


def _non_empty_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _finite_number(value, field, *, minimum=0):
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not isfinite(value)
        or value < minimum
    ):
        raise ValueError(f"{field} must be a finite number >= {minimum}")


@dataclass(frozen=True)
class TokenUsage:
    """Provider-reported billable token counts for one request."""

    input_tokens: int
    output_tokens: int

    def __post_init__(self):
        for value, field in (
            (self.input_tokens, "input_tokens"),
            (self.output_tokens, "output_tokens"),
        ):
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"{field} must be a non-negative integer")


@dataclass(frozen=True)
class RateCard:
    """Versioned prices used to turn reported usage into an auditable cost."""

    rate_card_id: str
    provider: str
    model_id: str
    currency: str
    input_per_million: Decimal
    output_per_million: Decimal

    def __post_init__(self):
        for value, field in (
            (self.rate_card_id, "rate_card_id"),
            (self.provider, "provider"),
            (self.model_id, "model_id"),
            (self.currency, "currency"),
        ):
            normalized = _non_empty_text(value, field)
            if field == "currency":
                normalized = normalized.upper()
            object.__setattr__(self, field, normalized)
        for value, field in (
            (self.input_per_million, "input_per_million"),
            (self.output_per_million, "output_per_million"),
        ):
            if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
                raise ValueError(f"{field} must be a non-negative finite Decimal")

    def cost(self, usage):
        if not isinstance(usage, TokenUsage):
            raise ValueError("usage must be TokenUsage")
        million = Decimal("1000000")
        return (
            Decimal(usage.input_tokens) * self.input_per_million
            + Decimal(usage.output_tokens) * self.output_per_million
        ) / million


@dataclass(frozen=True)
class RunManifest:
    """Named conditions that must be visible before two runs are compared."""

    provider: str
    model_id: str
    prompt_version: str
    temperature: float
    max_output_tokens: int
    code_version: str
    workload_version: str
    grader_version: str
    seed: int | None = None

    def __post_init__(self):
        for value, field in (
            (self.provider, "provider"),
            (self.model_id, "model_id"),
            (self.prompt_version, "prompt_version"),
            (self.code_version, "code_version"),
            (self.workload_version, "workload_version"),
            (self.grader_version, "grader_version"),
        ):
            object.__setattr__(self, field, _non_empty_text(value, field))
        _finite_number(self.temperature, "temperature")
        object.__setattr__(self, "temperature", float(self.temperature))
        if (
            not isinstance(self.max_output_tokens, int)
            or isinstance(self.max_output_tokens, bool)
            or self.max_output_tokens <= 0
        ):
            raise ValueError("max_output_tokens must be a positive integer")
        if self.seed is not None and (
            not isinstance(self.seed, int) or isinstance(self.seed, bool)
        ):
            raise ValueError("seed must be an integer or None")

    def payload(self):
        return asdict(self)

    def fingerprint(self):
        """Stable ID for the recorded manifest, not a determinism guarantee."""
        canonical = json.dumps(
            self.payload(),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()[:16]


def compare_manifests(baseline, candidate, *, intended_changes=()):
    """Check whether all manifest changes are explicit and intentional.

    A ``controlled_context`` means the recorded conditions support a controlled
    comparison.  It does not prove identical model output or a quality improvement.
    """
    if not isinstance(baseline, RunManifest) or not isinstance(candidate, RunManifest):
        raise ValueError("baseline and candidate must be RunManifest")

    known_fields = set(baseline.payload())
    intended = set(intended_changes)
    unknown = intended - known_fields
    if unknown:
        raise ValueError(f"unknown intended changes: {sorted(unknown)}")

    changes = {
        field: {"baseline": baseline.payload()[field], "candidate": candidate.payload()[field]}
        for field in sorted(known_fields)
        if baseline.payload()[field] != candidate.payload()[field]
    }
    changed_fields = set(changes)
    unexpected = sorted(changed_fields - intended)
    missing = sorted(intended - changed_fields)
    controlled = not unexpected and not missing
    return {
        "decision": "controlled_context" if controlled else "confounded_context",
        "changes": changes,
        "unexpected_changes": unexpected,
        "missing_intended_changes": missing,
        "baseline_fingerprint": baseline.fingerprint(),
        "candidate_fingerprint": candidate.fingerprint(),
    }


def _validate_safe_event(event):
    if not isinstance(event, dict):
        raise ValueError("event must be a dict")
    missing = REQUIRED_EVENT_FIELDS - event.keys()
    if missing:
        raise ValueError(f"event is missing required fields: {sorted(missing)}")
    forbidden = FORBIDDEN_CONTENT_FIELDS & {str(key).lower() for key in event}
    if forbidden:
        raise ValueError(f"raw content fields are forbidden: {sorted(forbidden)}")

    if event["status"] not in ALLOWED_STATUSES:
        raise ValueError("status must be ok, degraded, or failed")
    if event["route"] != EXPECTED_ROUTE_BY_STATUS[event["status"]]:
        raise ValueError("route does not match status")
    if event["status"] == "ok" and (
        event["trigger"] is not None or event["failure"] is not None
    ):
        raise ValueError("ok events cannot have trigger or failure")
    if event["status"] == "degraded" and (
        event["trigger"] is None or event["failure"] is not None
    ):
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
        _non_empty_text(event[field], field)


class UsageLedger:
    """Join one safe request with usage, price evidence, and run conditions."""

    def __init__(self):
        self.records = []
        self._request_ids = set()

    def record(
        self,
        event,
        *,
        usage_status,
        usage,
        manifest,
        rate_card,
    ):
        _validate_safe_event(event)
        if event["request_id"] in self._request_ids:
            raise ValueError("request_id must be unique")
        if usage_status not in USAGE_STATUSES:
            raise ValueError("usage_status must be reported, not_billed, or unavailable")
        if not isinstance(manifest, RunManifest):
            raise ValueError("manifest must be RunManifest")
        if not isinstance(rate_card, RateCard):
            raise ValueError("rate_card must be RateCard")
        if (rate_card.provider, rate_card.model_id) != (
            manifest.provider,
            manifest.model_id,
        ):
            raise ValueError("rate card provider/model must match the run manifest")

        if usage_status == "reported":
            if not isinstance(usage, TokenUsage):
                raise ValueError("reported usage requires TokenUsage")
            input_tokens = usage.input_tokens
            output_tokens = usage.output_tokens
            cost = rate_card.cost(usage)
        else:
            if usage is not None:
                raise ValueError(f"{usage_status} usage must not include token counts")
            input_tokens = None
            output_tokens = None
            cost = Decimal("0") if usage_status == "not_billed" else None

        record = {
            **{field: event[field] for field in sorted(REQUIRED_EVENT_FIELDS)},
            "usage_status": usage_status,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost": cost,
            "currency": rate_card.currency,
            "rate_card_id": rate_card.rate_card_id,
            "manifest_fingerprint": manifest.fingerprint(),
            "manifest": manifest.payload(),
        }
        self.records.append(record)
        self._request_ids.add(event["request_id"])
        return record

    @staticmethod
    def _summary(records):
        cost_by_currency = {}
        for record in records:
            if record["cost"] is not None:
                currency = record["currency"]
                cost_by_currency[currency] = (
                    cost_by_currency.get(currency, Decimal("0")) + record["cost"]
                )
        return {
            "requests": len(records),
            "reported_usage_requests": sum(
                record["usage_status"] == "reported" for record in records
            ),
            "not_billed_requests": sum(
                record["usage_status"] == "not_billed" for record in records
            ),
            "unavailable_usage_requests": sum(
                record["usage_status"] == "unavailable" for record in records
            ),
            "input_tokens": sum(
                record["input_tokens"] or 0 for record in records
            ),
            "output_tokens": sum(
                record["output_tokens"] or 0 for record in records
            ),
            "cost_by_currency": cost_by_currency,
        }

    def summary(
        self,
        *,
        feature=None,
        rollout_segment=None,
        rollout_id=None,
    ):
        for value, field in (
            (feature, "feature"),
            (rollout_segment, "rollout_segment"),
            (rollout_id, "rollout_id"),
        ):
            if value is not None:
                _non_empty_text(value, field)
        records = [
            record
            for record in self.records
            if (feature is None or record["feature"] == feature)
            and (
                rollout_segment is None
                or record["rollout_segment"] == rollout_segment
            )
            and (rollout_id is None or record["rollout_id"] == rollout_id)
        ]
        return {
            "scope": {
                "feature": feature,
                "rollout_segment": rollout_segment,
                "rollout_id": rollout_id,
            },
            **self._summary(records),
        }

    def by_feature(self):
        features = sorted({record["feature"] for record in self.records})
        return {feature: self.summary(feature=feature) for feature in features}


def _event(request_id, *, status="ok", trigger=None, failure=None):
    route = {"ok": "ai", "degraded": "fallback", "failed": "none"}[status]
    if status == "failed" and failure is None:
        failure = "unexpected_ai_error"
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
    manifest = RunManifest(
        provider="example-provider",
        model_id="model-stable",
        prompt_version="summary-v3",
        temperature=0.0,
        max_output_tokens=300,
        code_version="release-42",
        workload_version="support-eval-v2",
        grader_version="summary-rubric-v1",
    )
    card = RateCard(
        rate_card_id="example-usd-2026-08",
        provider="example-provider",
        model_id="model-stable",
        currency="USD",
        input_per_million=Decimal("3"),
        output_per_million=Decimal("15"),
    )

    ledger = UsageLedger()
    ledger.record(
        _event("req-001"),
        usage_status="reported",
        usage=TokenUsage(1200, 180),
        manifest=manifest,
        rate_card=card,
    )
    ledger.record(
        _event("req-002", status="degraded", trigger="recoverable_ai_error"),
        usage_status="unavailable",
        usage=None,
        manifest=manifest,
        rate_card=card,
    )
    print("records:", ledger.records)
    print(
        "summary:",
        ledger.summary(
            feature="ticket_summary",
            rollout_segment="internal_support_pilot",
            rollout_id="ticket-summary-r1",
        ),
    )

    candidate = RunManifest(
        **{**manifest.payload(), "prompt_version": "summary-v4"}
    )
    print(
        "comparison:",
        compare_manifests(
            manifest,
            candidate,
            intended_changes={"prompt_version"},
        ),
    )
