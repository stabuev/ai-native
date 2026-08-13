"""Build a FinOps review from validated request records.

The module is deliberately offline.  It includes an explicit adapter for the cascade
trace from lesson 9.3, reconciles actual spend with the plan, and calculates
outcome-aware unit economics.  Static routes can provide the same request-level record
directly.  All monetary values are ``Decimal`` and are rounded only for display.
"""

from collections import defaultdict
from decimal import Decimal, InvalidOperation


DEMO_PLAN = {
    "period": "2026-08",
    "currency": "USD",
    "owner": "ai-platform",
    "baseline_cost": "49.00",
    "planned_cost": "21.50",
    "budget_limit": "25.00",
    "warning_ratio": "0.80",
}


def _attempt(model_id, status, generation_cost, assessment_cost):
    return {
        "model_id": model_id,
        "status": status,
        "generation_cost": generation_cost,
        "assessment_cost": assessment_cost,
    }


DEMO_RECORDS = (
    {
        "request_id": "req-001",
        "team": "support",
        "feature": "reply_draft",
        "task_class": "faq_reply",
        "gate_id": "faq-gate-v1",
        "status": "accepted",
        "reason": "gate_passed",
        "attempts": (_attempt("fixture/economy-v1", "accepted", "1.00", "0.25"),),
        "accepted_by": "fixture/economy-v1",
        "generation_cost": "1.00",
        "assessment_cost": "0.25",
        "total_cost": "1.25",
        "cache_mode": "prompt_cache",
        "cache_hit": False,
        "batch_mode": "sync",
    },
    {
        "request_id": "req-002",
        "team": "support",
        "feature": "reply_draft",
        "task_class": "faq_reply",
        "gate_id": "faq-gate-v1",
        "status": "accepted",
        "reason": "gate_passed",
        "attempts": (_attempt("fixture/economy-v1", "accepted", "1.00", "0.25"),),
        "accepted_by": "fixture/economy-v1",
        "generation_cost": "1.00",
        "assessment_cost": "0.25",
        "total_cost": "1.25",
        "cache_mode": "prompt_cache",
        "cache_hit": True,
        "batch_mode": "batch",
    },
    {
        "request_id": "req-003",
        "team": "legal",
        "feature": "policy_review",
        "task_class": "policy_exception_review",
        "gate_id": "policy-gate-v2",
        "status": "accepted",
        "reason": "gate_passed",
        "attempts": (
            _attempt("fixture/economy-v1", "gate_failed", "1.00", "0.25"),
            _attempt("fixture/balanced-v1", "gate_failed", "4.00", "0.25"),
            _attempt("fixture/frontier-v1", "accepted", "12.00", "0.25"),
        ),
        "accepted_by": "fixture/frontier-v1",
        "generation_cost": "17.00",
        "assessment_cost": "0.75",
        "total_cost": "17.75",
        "cache_mode": "none",
        "cache_hit": None,
        "batch_mode": "sync",
    },
    {
        "request_id": "req-004",
        "team": "legal",
        "feature": "policy_review",
        "task_class": "policy_exception_review",
        "gate_id": "policy-gate-v2",
        "status": "unresolved",
        "reason": "attempt_limit_reached",
        "attempts": (
            _attempt("fixture/economy-v1", "gate_failed", "1.00", "0.25"),
            _attempt("fixture/balanced-v1", "gate_failed", "4.00", "0.25"),
        ),
        "accepted_by": None,
        "generation_cost": "5.00",
        "assessment_cost": "0.50",
        "total_cost": "5.50",
        "cache_mode": "prompt_cache",
        "cache_hit": False,
        "batch_mode": "sync",
    },
)


REQUIRED_RECORD_FIELDS = {
    "request_id",
    "team",
    "feature",
    "task_class",
    "gate_id",
    "status",
    "reason",
    "attempts",
    "accepted_by",
    "generation_cost",
    "assessment_cost",
    "total_cost",
    "cache_mode",
    "cache_hit",
    "batch_mode",
}
REQUIRED_PLAN_FIELDS = {
    "period",
    "currency",
    "owner",
    "baseline_cost",
    "planned_cost",
    "budget_limit",
    "warning_ratio",
}
ATTEMPT_STATUSES = {
    "accepted",
    "gate_failed",
    "generation_failed",
    "assessment_failed",
}
TRACE_RESULT_FIELDS = {
    "task_class",
    "gate_id",
    "status",
    "reason",
    "attempts",
    "accepted_by",
    "generation_cost",
    "assessment_cost",
    "total_cost",
}


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _decimal(value, field, *, maximum=None, positive=False):
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a decimal number")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{field} must be a decimal number") from None
    if not number.is_finite() or number < 0:
        raise ValueError(f"{field} must be finite and non-negative")
    if positive and number == 0:
        raise ValueError(f"{field} must be greater than zero")
    if maximum is not None and number > maximum:
        raise ValueError(f"{field} must be no greater than {maximum}")
    return number


def _normalize_attempt(raw, request_id):
    if not isinstance(raw, dict):
        raise ValueError(f"{request_id}: each attempt must be a dictionary")
    required = {"model_id", "status", "generation_cost", "assessment_cost"}
    missing = required - raw.keys()
    if missing:
        raise ValueError(
            f"{request_id}: attempt is missing fields: {', '.join(sorted(missing))}"
        )
    status = _text(raw["status"], "attempt status")
    if status not in ATTEMPT_STATUSES:
        raise ValueError(f"{request_id}: unsupported attempt status: {status}")
    return {
        "model_id": _text(raw["model_id"], "attempt model_id"),
        "status": status,
        "generation_cost": _decimal(
            raw["generation_cost"], "attempt generation_cost"
        ),
        "assessment_cost": _decimal(
            raw["assessment_cost"], "attempt assessment_cost"
        ),
    }


def _normalize_record(raw):
    if not isinstance(raw, dict):
        raise ValueError("each record must be a dictionary")
    missing = REQUIRED_RECORD_FIELDS - raw.keys()
    if missing:
        raise ValueError(f"record is missing fields: {', '.join(sorted(missing))}")

    request_id = _text(raw["request_id"], "request_id")
    if isinstance(raw["attempts"], (str, bytes)) or not isinstance(
        raw["attempts"], (list, tuple)
    ):
        raise ValueError(f"{request_id}: attempts must be a list or tuple")
    if not raw["attempts"]:
        raise ValueError(f"{request_id}: attempts must not be empty")
    attempts = [_normalize_attempt(item, request_id) for item in raw["attempts"]]

    status = _text(raw["status"], "status")
    if status not in {"accepted", "unresolved"}:
        raise ValueError(f"{request_id}: status must be accepted or unresolved")
    accepted_attempts = [item for item in attempts if item["status"] == "accepted"]
    accepted_by = raw["accepted_by"]
    if status == "accepted":
        accepted_by = _text(accepted_by, "accepted_by")
        if len(accepted_attempts) != 1 or accepted_attempts[0]["model_id"] != accepted_by:
            raise ValueError(
                f"{request_id}: accepted_by must match the single accepted attempt"
            )
    elif accepted_by is not None or accepted_attempts:
        raise ValueError(
            f"{request_id}: unresolved record cannot contain accepted_by or accepted attempt"
        )

    generation_cost = _decimal(raw["generation_cost"], "generation_cost")
    assessment_cost = _decimal(raw["assessment_cost"], "assessment_cost")
    total_cost = _decimal(raw["total_cost"], "total_cost")
    attempt_generation = sum(
        (item["generation_cost"] for item in attempts), Decimal("0")
    )
    attempt_assessment = sum(
        (item["assessment_cost"] for item in attempts), Decimal("0")
    )
    if generation_cost != attempt_generation or assessment_cost != attempt_assessment:
        raise ValueError(f"{request_id}: attempt costs do not reconcile with record costs")
    if total_cost != generation_cost + assessment_cost:
        raise ValueError(
            f"{request_id}: total_cost must equal generation_cost + assessment_cost"
        )

    cache_mode = _text(raw["cache_mode"], "cache_mode")
    cache_hit = raw["cache_hit"]
    if cache_mode == "none":
        if cache_hit is not None:
            raise ValueError(f"{request_id}: cache_hit must be None when cache_mode=none")
    elif not isinstance(cache_hit, bool):
        raise ValueError(
            f"{request_id}: cache_hit must be boolean when caching is enabled"
        )

    return {
        "request_id": request_id,
        "team": _text(raw["team"], "team"),
        "feature": _text(raw["feature"], "feature"),
        "task_class": _text(raw["task_class"], "task_class"),
        "gate_id": _text(raw["gate_id"], "gate_id"),
        "status": status,
        "reason": _text(raw["reason"], "reason"),
        "attempts": attempts,
        "accepted_by": accepted_by,
        "generation_cost": generation_cost,
        "assessment_cost": assessment_cost,
        "total_cost": total_cost,
        "cache_mode": cache_mode,
        "cache_hit": cache_hit,
        "batch_mode": _text(raw["batch_mode"], "batch_mode"),
    }


def make_finops_record(
    trace,
    *,
    request_id,
    team,
    feature,
    cache_mode="none",
    cache_hit=None,
    batch_mode="sync",
):
    """Wrap one 9.3 cascade result in the operational envelope required by 9.4.

    The router owns attempts, outcome, and their costs.  The calling application owns
    request identity, attribution tags, and the cache/batch mode used for the request.
    Returning a normalized record makes the handoff executable instead of implicit.
    """

    if not isinstance(trace, dict):
        raise ValueError("trace must be a dictionary")
    missing = TRACE_RESULT_FIELDS - trace.keys()
    if missing:
        raise ValueError(f"trace is missing fields: {', '.join(sorted(missing))}")
    record = {
        "request_id": request_id,
        "team": team,
        "feature": feature,
        "task_class": trace["task_class"],
        "gate_id": trace["gate_id"],
        "status": trace["status"],
        "reason": trace["reason"],
        "attempts": trace["attempts"],
        "accepted_by": trace["accepted_by"],
        "generation_cost": trace["generation_cost"],
        "assessment_cost": trace["assessment_cost"],
        "total_cost": trace["total_cost"],
        "cache_mode": cache_mode,
        "cache_hit": cache_hit,
        "batch_mode": batch_mode,
    }
    return _normalize_record(record)


def _normalize_plan(raw):
    if not isinstance(raw, dict):
        raise ValueError("plan must be a dictionary")
    missing = REQUIRED_PLAN_FIELDS - raw.keys()
    if missing:
        raise ValueError(f"plan is missing fields: {', '.join(sorted(missing))}")
    return {
        "period": _text(raw["period"], "period"),
        "currency": _text(raw["currency"], "currency"),
        "owner": _text(raw["owner"], "owner"),
        "baseline_cost": _decimal(raw["baseline_cost"], "baseline_cost"),
        "planned_cost": _decimal(raw["planned_cost"], "planned_cost"),
        "budget_limit": _decimal(raw["budget_limit"], "budget_limit"),
        "warning_ratio": _decimal(
            raw["warning_ratio"],
            "warning_ratio",
            maximum=Decimal("1"),
            positive=True,
        ),
    }


def _cost_by(records, field):
    totals = defaultdict(lambda: Decimal("0"))
    for record in records:
        totals[record[field]] += record["total_cost"]
    return dict(sorted(totals.items()))


def _rate(numerator, denominator):
    return Decimal(numerator) / Decimal(denominator) if denominator else None


def build_finops_report(records, plan):
    """Validate traces and return an outcome-aware actual-vs-plan report."""

    if isinstance(records, (str, bytes)) or not isinstance(records, (list, tuple)):
        raise ValueError("records must be a list or tuple")
    if not records:
        raise ValueError("records must not be empty")

    normalized = []
    seen_request_ids = set()
    for raw in records:
        record = _normalize_record(raw)
        if record["request_id"] in seen_request_ids:
            raise ValueError(f"duplicate request_id: {record['request_id']}")
        seen_request_ids.add(record["request_id"])
        normalized.append(record)
    normalized_plan = _normalize_plan(plan)

    requests = len(normalized)
    accepted = sum(1 for item in normalized if item["status"] == "accepted")
    unresolved = requests - accepted
    escalated = sum(1 for item in normalized if len(item["attempts"]) > 1)
    cache_eligible = [item for item in normalized if item["cache_hit"] is not None]
    cache_hits = sum(1 for item in cache_eligible if item["cache_hit"])

    generation_cost = sum(
        (item["generation_cost"] for item in normalized), Decimal("0")
    )
    assessment_cost = sum(
        (item["assessment_cost"] for item in normalized), Decimal("0")
    )
    actual_cost = generation_cost + assessment_cost

    by_attempted_model = defaultdict(lambda: Decimal("0"))
    for record in normalized:
        for attempt in record["attempts"]:
            by_attempted_model[attempt["model_id"]] += attempt["generation_cost"]

    warning_threshold = (
        normalized_plan["budget_limit"] * normalized_plan["warning_ratio"]
    )
    if actual_cost > normalized_plan["budget_limit"]:
        budget_status = "over_limit"
    elif normalized_plan["budget_limit"] > 0 and actual_cost >= warning_threshold:
        budget_status = "warning"
    else:
        budget_status = "within_budget"

    planned_cost = normalized_plan["planned_cost"]
    variance_to_plan = actual_cost - planned_cost
    variance_pct_to_plan = (
        variance_to_plan / planned_cost * Decimal("100")
        if planned_cost
        else None
    )

    return {
        "scope": {
            "period": normalized_plan["period"],
            "currency": normalized_plan["currency"],
            "owner": normalized_plan["owner"],
        },
        "counts": {
            "requests": requests,
            "accepted": accepted,
            "unresolved": unresolved,
            "escalated": escalated,
            "cache_eligible": len(cache_eligible),
            "cache_hits": cache_hits,
        },
        "rates": {
            "accepted_rate": _rate(accepted, requests),
            "unresolved_rate": _rate(unresolved, requests),
            "escalation_rate": _rate(escalated, requests),
            "cache_hit_rate": _rate(cache_hits, len(cache_eligible)),
        },
        "costs": {
            "baseline": normalized_plan["baseline_cost"],
            "planned": planned_cost,
            "actual": actual_cost,
            "generation": generation_cost,
            "assessment": assessment_cost,
            "variance_to_plan": variance_to_plan,
            "variance_pct_to_plan": variance_pct_to_plan,
            "variance_to_baseline": actual_cost
            - normalized_plan["baseline_cost"],
            "cost_per_accepted": actual_cost / accepted if accepted else None,
        },
        "budget": {
            "status": budget_status,
            "limit": normalized_plan["budget_limit"],
            "warning_threshold": warning_threshold,
            "remaining": normalized_plan["budget_limit"] - actual_cost,
        },
        "by_team": _cost_by(normalized, "team"),
        "by_feature": _cost_by(normalized, "feature"),
        "by_task_class": _cost_by(normalized, "task_class"),
        "by_status": _cost_by(normalized, "status"),
        "by_attempted_model": dict(sorted(by_attempted_model.items())),
    }


def _percent(value):
    return "no data" if value is None else f"{value * Decimal('100'):.1f}%"


if __name__ == "__main__":
    demo = build_finops_report(DEMO_RECORDS, DEMO_PLAN)
    print("actual / planned:", demo["costs"]["actual"], "/", demo["costs"]["planned"])
    print("budget:", demo["budget"])
    print("outcomes:", demo["counts"])
    print("accepted rate:", _percent(demo["rates"]["accepted_rate"]))
    print("cache hit rate among eligible:", _percent(demo["rates"]["cache_hit_rate"]))
    print("cost per accepted:", f"{demo['costs']['cost_per_accepted']:.2f}")
    print("by task class:", demo["by_task_class"])
