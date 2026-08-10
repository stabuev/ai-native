"""Compile an evidence-backed static model-routing policy.

The mandatory exercise is offline. Candidate measurements are recorded fixtures rather
than live provider claims: the same mechanism can later consume observations from a real
eval and rate cards from lesson 9.1.
"""

from datetime import date
from decimal import Decimal, InvalidOperation


CANDIDATE_FIELDS = {
    "model_id",
    "mode",
    "rate_card_id",
    "checked_at",
    "eval_id",
    "quality",
    "critical_pass_rate",
    "p95_latency_ms",
    "cost_per_run",
    "capabilities",
}

REQUIREMENT_FIELDS = {
    "eval_id",
    "min_quality",
    "min_critical_pass_rate",
    "max_p95_latency_ms",
    "required_capabilities",
}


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


def _capabilities(value, field):
    if isinstance(value, str) or not isinstance(value, (list, tuple, set, frozenset)):
        raise ValueError(f"{field} must be a collection of capability names")
    return frozenset(_non_empty_text(item, field) for item in value)


def _normalize_candidate(candidate):
    if not isinstance(candidate, dict):
        raise ValueError("candidate must be a dictionary")
    missing = CANDIDATE_FIELDS - candidate.keys()
    if missing:
        raise ValueError(f"candidate is missing fields: {', '.join(sorted(missing))}")

    checked_at = _non_empty_text(candidate["checked_at"], "checked_at")
    try:
        date.fromisoformat(checked_at)
    except ValueError:
        raise ValueError("checked_at must use YYYY-MM-DD") from None

    return {
        "model_id": _non_empty_text(candidate["model_id"], "model_id"),
        "mode": _non_empty_text(candidate["mode"], "mode"),
        "rate_card_id": _non_empty_text(candidate["rate_card_id"], "rate_card_id"),
        "checked_at": checked_at,
        "eval_id": _non_empty_text(candidate["eval_id"], "eval_id"),
        "quality": _decimal(candidate["quality"], "quality", maximum=Decimal("1")),
        "critical_pass_rate": _decimal(
            candidate["critical_pass_rate"],
            "critical_pass_rate",
            maximum=Decimal("1"),
        ),
        "p95_latency_ms": _decimal(candidate["p95_latency_ms"], "p95_latency_ms"),
        "cost_per_run": _decimal(candidate["cost_per_run"], "cost_per_run"),
        "capabilities": _capabilities(candidate["capabilities"], "capabilities"),
    }


def _normalize_requirements(requirements):
    if not isinstance(requirements, dict):
        raise ValueError("requirements must be a dictionary")
    missing = REQUIREMENT_FIELDS - requirements.keys()
    if missing:
        raise ValueError(f"requirements are missing fields: {', '.join(sorted(missing))}")

    return {
        "eval_id": _non_empty_text(requirements["eval_id"], "eval_id"),
        "min_quality": _decimal(
            requirements["min_quality"], "min_quality", maximum=Decimal("1")
        ),
        "min_critical_pass_rate": _decimal(
            requirements["min_critical_pass_rate"],
            "min_critical_pass_rate",
            maximum=Decimal("1"),
        ),
        "max_p95_latency_ms": _decimal(
            requirements["max_p95_latency_ms"], "max_p95_latency_ms"
        ),
        "required_capabilities": _capabilities(
            requirements["required_capabilities"], "required_capabilities"
        ),
    }


def _assessment(candidate, requirements):
    reasons = []
    if candidate["eval_id"] != requirements["eval_id"]:
        reasons.append("eval_id_mismatch")

    missing_capabilities = sorted(
        requirements["required_capabilities"] - candidate["capabilities"]
    )
    reasons.extend(f"missing_capability:{item}" for item in missing_capabilities)

    if candidate["quality"] < requirements["min_quality"]:
        reasons.append("quality_below_min")
    if candidate["critical_pass_rate"] < requirements["min_critical_pass_rate"]:
        reasons.append("critical_pass_rate_below_min")
    if candidate["p95_latency_ms"] > requirements["max_p95_latency_ms"]:
        reasons.append("latency_above_max")

    return {
        "model_id": candidate["model_id"],
        "eligible": not reasons,
        "reasons": reasons,
        "cost_per_run": candidate["cost_per_run"],
        "quality": candidate["quality"],
        "critical_pass_rate": candidate["critical_pass_rate"],
        "p95_latency_ms": candidate["p95_latency_ms"],
    }


def assess_candidate(candidate, requirements):
    """Check one candidate against comparable evidence and hard requirements."""
    normalized_candidate = _normalize_candidate(candidate)
    normalized_requirements = _normalize_requirements(requirements)
    return _assessment(normalized_candidate, normalized_requirements)


def select_model(candidates, requirements):
    """Choose the cheapest eligible candidate or return an explicit review status."""
    if isinstance(candidates, (str, bytes)) or not isinstance(candidates, (list, tuple)):
        raise ValueError("candidates must be a list or tuple")
    if not candidates:
        raise ValueError("candidates must not be empty")

    normalized_requirements = _normalize_requirements(requirements)
    normalized_candidates = [_normalize_candidate(item) for item in candidates]
    evaluations = [
        _assessment(candidate, normalized_requirements)
        for candidate in normalized_candidates
    ]

    eligible = [
        candidate
        for candidate, evaluation in zip(normalized_candidates, evaluations)
        if evaluation["eligible"]
    ]
    if not eligible:
        return {
            "status": "review",
            "selected_model_id": None,
            "selected": None,
            "evaluations": evaluations,
        }

    selected = min(
        eligible,
        key=lambda item: (
            item["cost_per_run"],
            item["p95_latency_ms"],
            item["model_id"],
        ),
    )
    return {
        "status": "selected",
        "selected_model_id": selected["model_id"],
        "selected": selected,
        "evaluations": evaluations,
    }


def compile_policy(tasks):
    """Select one model per task class and compare a fixed workload with its baseline."""
    if isinstance(tasks, (str, bytes)) or not isinstance(tasks, (list, tuple)):
        raise ValueError("tasks must be a list or tuple")
    if not tasks:
        raise ValueError("tasks must not be empty")

    decisions = []
    names = set()
    baseline_period = Decimal("0")
    routed_period = Decimal("0")
    unresolved = False

    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("each task must be a dictionary")
        missing = {"task_class", "runs", "baseline_cost_per_run", "requirements", "candidates"} - task.keys()
        if missing:
            raise ValueError(f"task is missing fields: {', '.join(sorted(missing))}")

        task_class = _non_empty_text(task["task_class"], "task_class")
        if task_class in names:
            raise ValueError(f"duplicate task_class: {task_class}")
        names.add(task_class)

        runs = task["runs"]
        if isinstance(runs, bool) or not isinstance(runs, int) or runs <= 0:
            raise ValueError("runs must be a positive integer")
        baseline_cost = _decimal(task["baseline_cost_per_run"], "baseline_cost_per_run")
        selection = select_model(task["candidates"], task["requirements"])

        baseline_period += baseline_cost * runs
        selected_cost = None
        if selection["status"] == "selected":
            selected_cost = selection["selected"]["cost_per_run"]
            routed_period += selected_cost * runs
        else:
            unresolved = True

        decisions.append(
            {
                "task_class": task_class,
                "runs": runs,
                "baseline_cost_per_run": baseline_cost,
                "status": selection["status"],
                "selected_model_id": selection["selected_model_id"],
                "selected_cost_per_run": selected_cost,
                "evaluations": selection["evaluations"],
            }
        )

    if unresolved:
        return {
            "status": "review",
            "decisions": decisions,
            "baseline_period": baseline_period,
            "routed_period": None,
            "savings": None,
            "savings_pct": None,
        }

    savings = baseline_period - routed_period
    savings_pct = (
        savings / baseline_period * Decimal("100")
        if baseline_period
        else None
    )
    return {
        "status": "ready",
        "decisions": decisions,
        "baseline_period": baseline_period,
        "routed_period": routed_period,
        "savings": savings,
        "savings_pct": savings_pct,
    }


def _candidate(model_id, eval_id, quality, critical, latency, cost, capabilities):
    """Keep the recorded demo fixture compact; not part of the exercise contract."""
    return {
        "model_id": model_id,
        "mode": "recorded-offline-fixture",
        "rate_card_id": f"{model_id}-2026-07",
        "checked_at": "2026-07-15",
        "eval_id": eval_id,
        "quality": quality,
        "critical_pass_rate": critical,
        "p95_latency_ms": latency,
        "cost_per_run": cost,
        "capabilities": capabilities,
    }


DEMO_TASKS = [
    {
        "task_class": "ticket_labeling",
        "runs": 10_000,
        "baseline_cost_per_run": "0.006",
        "requirements": {
            "eval_id": "support-label-v3",
            "min_quality": "0.90",
            "min_critical_pass_rate": "1.00",
            "max_p95_latency_ms": "1200",
            "required_capabilities": ["structured_output"],
        },
        "candidates": [
            _candidate("fixture/economy-v1", "support-label-v3", ".88", "1", "350", ".0003", ["structured_output"]),
            _candidate("fixture/balanced-v1", "support-label-v3", ".95", "1", "700", ".001", ["structured_output"]),
            _candidate("fixture/frontier-v1", "support-label-v3", ".97", "1", "1000", ".006", ["structured_output"]),
        ],
    },
    {
        "task_class": "incident_summary",
        "runs": 1_000,
        "baseline_cost_per_run": "0.04",
        "requirements": {
            "eval_id": "incident-summary-v2",
            "min_quality": "0.92",
            "min_critical_pass_rate": "1.00",
            "max_p95_latency_ms": "2500",
            "required_capabilities": ["long_context"],
        },
        "candidates": [
            _candidate("fixture/economy-v1", "incident-summary-v2", ".93", ".80", "600", ".003", ["long_context"]),
            _candidate("fixture/balanced-v1", "incident-summary-v2", ".94", "1", "1300", ".012", ["long_context"]),
            _candidate("fixture/frontier-v1", "incident-summary-v2", ".98", "1", "2100", ".04", ["long_context"]),
        ],
    },
    {
        "task_class": "architecture_review",
        "runs": 200,
        "baseline_cost_per_run": "0.12",
        "requirements": {
            "eval_id": "arch-review-v4",
            "min_quality": "0.96",
            "min_critical_pass_rate": "1.00",
            "max_p95_latency_ms": "4000",
            "required_capabilities": ["tool_use"],
        },
        "candidates": [
            _candidate("fixture/economy-v1", "arch-review-v4", ".80", ".50", "500", ".004", []),
            _candidate("fixture/balanced-v1", "arch-review-v4", ".94", "1", "1800", ".03", ["tool_use"]),
            _candidate("fixture/frontier-v1", "arch-review-v4", ".98", "1", "3200", ".12", ["tool_use"]),
        ],
    },
]


if __name__ == "__main__":
    report = compile_policy(DEMO_TASKS)
    for decision in report["decisions"]:
        print(f"{decision['task_class']:<22} -> {decision['selected_model_id']}")
    print(f"baseline: ${report['baseline_period']:.4f}")
    print(f"routed:   ${report['routed_period']:.4f}")
    print(f"saved:    ${report['savings']:.4f} ({report['savings_pct']:.2f}%)")
