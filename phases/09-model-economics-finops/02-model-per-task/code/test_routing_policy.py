from copy import deepcopy
from decimal import Decimal

import pytest

from routing_policy import DEMO_TASKS, assess_candidate, compile_policy, select_model


def test_selects_cheapest_candidate_that_passes_every_gate():
    task = DEMO_TASKS[0]

    result = select_model(task["candidates"], task["requirements"])

    assert result["status"] == "selected"
    assert result["selected_model_id"] == "fixture/balanced-v1"
    assert result["selected"]["cost_per_run"] == Decimal("0.001")
    economy = result["evaluations"][0]
    assert economy["eligible"] is False
    assert economy["reasons"] == ["quality_below_min"]


def test_candidate_exactly_on_thresholds_is_eligible():
    task = DEMO_TASKS[0]
    candidate = deepcopy(task["candidates"][1])
    candidate["quality"] = task["requirements"]["min_quality"]
    candidate["critical_pass_rate"] = task["requirements"]["min_critical_pass_rate"]
    candidate["p95_latency_ms"] = task["requirements"]["max_p95_latency_ms"]

    result = assess_candidate(candidate, task["requirements"])

    assert result["eligible"] is True
    assert result["reasons"] == []


def test_good_average_does_not_hide_critical_regression():
    task = DEMO_TASKS[1]

    result = assess_candidate(task["candidates"][0], task["requirements"])

    assert result["quality"] == Decimal("0.93")
    assert result["eligible"] is False
    assert result["reasons"] == ["critical_pass_rate_below_min"]


def test_capability_and_latency_are_hard_gates():
    task = DEMO_TASKS[2]
    candidate = deepcopy(task["candidates"][0])
    candidate["p95_latency_ms"] = "5000"

    result = assess_candidate(candidate, task["requirements"])

    assert "missing_capability:tool_use" in result["reasons"]
    assert "latency_above_max" in result["reasons"]


def test_results_from_another_eval_are_not_treated_as_comparable():
    task = DEMO_TASKS[0]
    candidate = deepcopy(task["candidates"][1])
    candidate["eval_id"] = "different-prompt-and-cases"

    result = assess_candidate(candidate, task["requirements"])

    assert result["eligible"] is False
    assert result["reasons"] == ["eval_id_mismatch"]


def test_no_eligible_candidate_returns_review_instead_of_silent_default():
    task = DEMO_TASKS[0]
    requirements = deepcopy(task["requirements"])
    requirements["min_quality"] = "0.99"

    result = select_model(task["candidates"], requirements)

    assert result["status"] == "review"
    assert result["selected_model_id"] is None
    assert result["selected"] is None


def test_compile_policy_uses_the_same_fixed_workload_for_before_and_after():
    result = compile_policy(DEMO_TASKS)

    assert result["status"] == "ready"
    assert [item["selected_model_id"] for item in result["decisions"]] == [
        "fixture/balanced-v1",
        "fixture/balanced-v1",
        "fixture/frontier-v1",
    ]
    assert result["baseline_period"] == Decimal("124")
    assert result["routed_period"] == Decimal("46")
    assert result["savings"] == Decimal("78")
    assert result["savings_pct"] == Decimal("78") / Decimal("124") * Decimal("100")


def test_unresolved_task_blocks_final_savings_claim():
    tasks = deepcopy(DEMO_TASKS)
    tasks[1]["requirements"]["min_quality"] = "0.999"

    result = compile_policy(tasks)

    assert result["status"] == "review"
    assert result["baseline_period"] == Decimal("124")
    assert result["routed_period"] is None
    assert result["savings"] is None
    assert result["savings_pct"] is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("quality", "1.1"),
        ("critical_pass_rate", "NaN"),
        ("p95_latency_ms", "-1"),
        ("cost_per_run", "-0.01"),
    ],
)
def test_invalid_candidate_measurements_are_rejected(field, value):
    task = DEMO_TASKS[0]
    candidate = deepcopy(task["candidates"][1])
    candidate[field] = value

    with pytest.raises(ValueError):
        assess_candidate(candidate, task["requirements"])


def test_duplicate_task_class_is_rejected():
    tasks = [deepcopy(DEMO_TASKS[0]), deepcopy(DEMO_TASKS[0])]

    with pytest.raises(ValueError, match="duplicate task_class"):
        compile_policy(tasks)


def test_empty_candidate_set_is_rejected():
    task = DEMO_TASKS[0]

    with pytest.raises(ValueError, match="must not be empty"):
        select_model([], task["requirements"])
