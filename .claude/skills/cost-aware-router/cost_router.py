"""Run and compare an offline, evidence-gated model cascade.

The fixture IDs and costs are deliberately fictional. Replace them with exact model
IDs, modes, and rate cards from lessons 9.1–9.2 before using the mechanism elsewhere.
"""

from collections import Counter
from decimal import Decimal, InvalidOperation


DEMO_LADDER = (
    {
        "model_id": "fixture/economy-v1",
        "mode": "fixture",
        "rate_card_id": "fixture-rate-card-v1",
        "generation_cost": "1.00",
    },
    {
        "model_id": "fixture/balanced-v1",
        "mode": "fixture",
        "rate_card_id": "fixture-rate-card-v1",
        "generation_cost": "4.00",
    },
    {
        "model_id": "fixture/frontier-v1",
        "mode": "fixture",
        "rate_card_id": "fixture-rate-card-v1",
        "generation_cost": "12.00",
    },
)

DEMO_GATE = {
    "gate_id": "policy-exception-review-v2",
    "min_score": "0.90",
    "require_critical_pass": True,
}


class GenerationFailed(RuntimeError):
    """A paid generation attempt failed before an answer could be assessed."""


class AssessmentFailed(RuntimeError):
    """The runtime assessor failed, so answer quality is unknown."""

    def __init__(self, message, *, cost="0"):
        super().__init__(message)
        self.cost = _decimal(cost, "assessment failure cost")


def _non_empty_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _decimal(value, field, *, maximum=None):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{field} must be a decimal number") from None
    if not number.is_finite() or number < 0:
        raise ValueError(f"{field} must be finite and non-negative")
    if maximum is not None and number > maximum:
        raise ValueError(f"{field} must be no greater than {maximum}")
    return number


def _normalize_ladder(ladder):
    if isinstance(ladder, (str, bytes)) or not isinstance(ladder, (list, tuple)):
        raise ValueError("ladder must be a list or tuple")
    if not ladder:
        raise ValueError("ladder must not be empty")

    normalized = []
    seen = set()
    previous_cost = None
    required = {"model_id", "mode", "rate_card_id", "generation_cost"}

    for raw in ladder:
        if not isinstance(raw, dict):
            raise ValueError("each ladder candidate must be a dictionary")
        missing = required - raw.keys()
        if missing:
            raise ValueError(f"candidate is missing fields: {', '.join(sorted(missing))}")

        candidate = {
            "model_id": _non_empty_text(raw["model_id"], "model_id"),
            "mode": _non_empty_text(raw["mode"], "mode"),
            "rate_card_id": _non_empty_text(raw["rate_card_id"], "rate_card_id"),
            "generation_cost": _decimal(raw["generation_cost"], "generation_cost"),
        }
        identity = (candidate["model_id"], candidate["mode"])
        if identity in seen:
            raise ValueError(f"duplicate ladder candidate: {identity[0]} / {identity[1]}")
        if previous_cost is not None and candidate["generation_cost"] < previous_cost:
            raise ValueError("ladder generation costs must be non-decreasing")

        seen.add(identity)
        previous_cost = candidate["generation_cost"]
        normalized.append(candidate)

    return normalized


def _normalize_gate(gate):
    if not isinstance(gate, dict):
        raise ValueError("gate must be a dictionary")
    required = {"gate_id", "min_score", "require_critical_pass"}
    missing = required - gate.keys()
    if missing:
        raise ValueError(f"gate is missing fields: {', '.join(sorted(missing))}")
    if not isinstance(gate["require_critical_pass"], bool):
        raise ValueError("require_critical_pass must be boolean")
    return {
        "gate_id": _non_empty_text(gate["gate_id"], "gate_id"),
        "min_score": _decimal(gate["min_score"], "min_score", maximum=Decimal("1")),
        "require_critical_pass": gate["require_critical_pass"],
    }


def _normalize_assessment(raw):
    if not isinstance(raw, dict):
        raise ValueError("assessment must be a dictionary")
    required = {"score", "critical_pass", "cost"}
    missing = required - raw.keys()
    if missing:
        raise ValueError(f"assessment is missing fields: {', '.join(sorted(missing))}")
    if not isinstance(raw["critical_pass"], bool):
        raise ValueError("assessment critical_pass must be boolean")
    return {
        "score": _decimal(raw["score"], "assessment score", maximum=Decimal("1")),
        "critical_pass": raw["critical_pass"],
        "cost": _decimal(raw["cost"], "assessment cost"),
    }


def _finish(status, reason, task_class, gate, answer, accepted_by, attempts):
    generation_cost = sum(
        (item["generation_cost"] for item in attempts), Decimal("0")
    )
    assessment_cost = sum(
        (item["assessment_cost"] for item in attempts), Decimal("0")
    )
    return {
        "status": status,
        "reason": reason,
        "task_class": task_class,
        "gate_id": gate["gate_id"],
        "answer": answer,
        "accepted_by": accepted_by,
        "attempts": attempts,
        "generation_cost": generation_cost,
        "assessment_cost": assessment_cost,
        "total_cost": generation_cost + assessment_cost,
    }


def run_cascade(
    task_class,
    request,
    ladder,
    gate,
    answer_fn,
    assess_fn,
    *,
    max_attempts=None,
):
    """Return the first gated answer or an explicit unresolved result.

    ``answer_fn(model_id, mode, request)`` returns an answer and may raise
    ``GenerationFailed``. ``assess_fn(task_class, request, answer)`` returns
    ``{score, critical_pass, cost}`` and may raise ``AssessmentFailed``.
    """

    task_class = _non_empty_text(task_class, "task_class")
    candidates = _normalize_ladder(ladder)
    normalized_gate = _normalize_gate(gate)

    if max_attempts is None:
        limit = len(candidates)
    elif isinstance(max_attempts, bool) or not isinstance(max_attempts, int):
        raise ValueError("max_attempts must be a positive integer")
    elif max_attempts <= 0:
        raise ValueError("max_attempts must be a positive integer")
    else:
        limit = min(max_attempts, len(candidates))

    attempts = []
    had_gate_failure = False

    for stage, candidate in enumerate(candidates[:limit], start=1):
        attempt = {
            "stage": stage,
            "model_id": candidate["model_id"],
            "mode": candidate["mode"],
            "rate_card_id": candidate["rate_card_id"],
            "status": None,
            "score": None,
            "critical_pass": None,
            "generation_cost": candidate["generation_cost"],
            "assessment_cost": Decimal("0"),
            "cumulative_cost": None,
            "error": None,
        }

        try:
            answer = answer_fn(candidate["model_id"], candidate["mode"], request)
        except GenerationFailed as error:
            attempt["status"] = "generation_failed"
            attempt["error"] = str(error)
            attempts.append(attempt)
            attempt["cumulative_cost"] = sum(
                (item["generation_cost"] + item["assessment_cost"] for item in attempts),
                Decimal("0"),
            )
            continue

        try:
            assessment = _normalize_assessment(assess_fn(task_class, request, answer))
        except AssessmentFailed as error:
            attempt["status"] = "assessment_failed"
            attempt["assessment_cost"] = error.cost
            attempt["error"] = str(error)
            attempts.append(attempt)
            attempt["cumulative_cost"] = sum(
                (item["generation_cost"] + item["assessment_cost"] for item in attempts),
                Decimal("0"),
            )
            return _finish(
                "unresolved",
                "assessment_failed",
                task_class,
                normalized_gate,
                None,
                None,
                attempts,
            )

        attempt["score"] = assessment["score"]
        attempt["critical_pass"] = assessment["critical_pass"]
        attempt["assessment_cost"] = assessment["cost"]
        score_passed = assessment["score"] >= normalized_gate["min_score"]
        critical_passed = (
            assessment["critical_pass"]
            or not normalized_gate["require_critical_pass"]
        )
        accepted = score_passed and critical_passed
        attempt["status"] = "accepted" if accepted else "gate_failed"
        attempts.append(attempt)
        attempt["cumulative_cost"] = sum(
            (item["generation_cost"] + item["assessment_cost"] for item in attempts),
            Decimal("0"),
        )

        if accepted:
            return _finish(
                "accepted",
                "gate_passed",
                task_class,
                normalized_gate,
                answer,
                candidate["model_id"],
                attempts,
            )
        had_gate_failure = True

    if limit < len(candidates):
        reason = "attempt_limit_reached"
    elif had_gate_failure:
        reason = "gate_not_met"
    else:
        reason = "generation_failed"
    return _finish(
        "unresolved",
        reason,
        task_class,
        normalized_gate,
        None,
        None,
        attempts,
    )


def summarize_results(results):
    """Summarize cost per accepted outcome without hiding unresolved requests."""

    if isinstance(results, (str, bytes)) or not isinstance(results, (list, tuple)):
        raise ValueError("results must be a list or tuple")
    if not results:
        raise ValueError("results must not be empty")

    total_cost = sum((item["total_cost"] for item in results), Decimal("0"))
    accepted = [item for item in results if item["status"] == "accepted"]
    accepted_by = Counter(item["accepted_by"] for item in accepted)
    return {
        "requests": len(results),
        "accepted": len(accepted),
        "unresolved": len(results) - len(accepted),
        "total_cost": total_cost,
        "cost_per_accepted": total_cost / len(accepted) if accepted else None,
        "accepted_by": dict(sorted(accepted_by.items())),
    }


def compare_workload(
    requests,
    task_class,
    ladder,
    gate,
    answer_fn,
    assess_fn,
    *,
    max_attempts=None,
    direct_candidate=None,
):
    """Compare cascade and direct policy under the same gate and workload."""

    if isinstance(requests, (str, bytes)) or not isinstance(requests, (list, tuple)):
        raise ValueError("requests must be a list or tuple")
    if not requests:
        raise ValueError("requests must not be empty")

    candidates = _normalize_ladder(ladder)
    direct = direct_candidate or candidates[-1]
    direct_ladder = [direct]

    cascade_results = [
        run_cascade(
            task_class,
            request,
            candidates,
            gate,
            answer_fn,
            assess_fn,
            max_attempts=max_attempts,
        )
        for request in requests
    ]
    direct_results = [
        run_cascade(
            task_class,
            request,
            direct_ladder,
            gate,
            answer_fn,
            assess_fn,
            max_attempts=1,
        )
        for request in requests
    ]
    cascade_summary = summarize_results(cascade_results)
    direct_summary = summarize_results(direct_results)

    same_outcome_profile = all(
        cascade_item["status"] == direct_item["status"]
        for cascade_item, direct_item in zip(cascade_results, direct_results)
    )
    comparable = same_outcome_profile and cascade_summary["accepted"] > 0
    savings = None
    savings_pct = None
    if comparable:
        savings = direct_summary["total_cost"] - cascade_summary["total_cost"]
        if direct_summary["total_cost"]:
            savings_pct = savings / direct_summary["total_cost"] * Decimal("100")

    return {
        "comparison_status": "comparable" if comparable else "not_comparable",
        "cascade": cascade_summary,
        "direct": direct_summary,
        "savings": savings,
        "savings_pct": savings_pct,
        "cascade_results": cascade_results,
        "direct_results": direct_results,
    }


def demo_answer(model_id, mode, request):
    return f"{model_id}|{mode}|{request}"


def demo_assess(task_class, request, answer):
    del task_class
    model_id = answer.split("|", 1)[0]
    if "пограничный" in request.lower():
        score = {
            "fixture/economy-v1": "0.62",
            "fixture/balanced-v1": "0.84",
            "fixture/frontier-v1": "0.95",
        }[model_id]
    else:
        score = {
            "fixture/economy-v1": "0.94",
            "fixture/balanced-v1": "0.96",
            "fixture/frontier-v1": "0.97",
        }[model_id]
    return {"score": score, "critical_pass": True, "cost": "0.25"}


if __name__ == "__main__":
    demo = compare_workload(
        ["обычный A", "обычный B", "обычный C", "пограничный D"],
        "policy_exception_review",
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        demo_assess,
    )
    print("cascade:", demo["cascade"])
    print("direct:", demo["direct"])
    print("savings:", demo["savings"], demo["savings_pct"])
