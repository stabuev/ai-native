from copy import deepcopy
from decimal import Decimal

import pytest

from cost_router import (
    AssessmentFailed,
    DEMO_GATE,
    DEMO_LADDER,
    GenerationFailed,
    compare_workload,
    demo_answer,
    demo_assess,
    run_cascade,
    summarize_results,
)


TASK_CLASS = "policy_exception_review"


def test_first_candidate_that_passes_is_accepted_with_assessment_cost():
    result = run_cascade(
        TASK_CLASS,
        "обычный запрос",
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        demo_assess,
    )

    assert result["status"] == "accepted"
    assert result["accepted_by"] == "fixture/economy-v1"
    assert result["generation_cost"] == Decimal("1.00")
    assert result["assessment_cost"] == Decimal("0.25")
    assert result["total_cost"] == Decimal("1.25")
    assert result["attempts"][0]["status"] == "accepted"


def test_borderline_request_escalates_and_keeps_full_trace():
    result = run_cascade(
        TASK_CLASS,
        "пограничный запрос",
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        demo_assess,
    )

    assert result["status"] == "accepted"
    assert result["accepted_by"] == "fixture/frontier-v1"
    assert [attempt["status"] for attempt in result["attempts"]] == [
        "gate_failed",
        "gate_failed",
        "accepted",
    ]
    assert result["generation_cost"] == Decimal("17.00")
    assert result["assessment_cost"] == Decimal("0.75")
    assert result["total_cost"] == Decimal("17.75")
    assert result["attempts"][-1]["cumulative_cost"] == Decimal("17.75")


def test_last_candidate_failure_is_unresolved_not_silently_accepted():
    def never_passes(task_class, request, answer):
        return {"score": "0.10", "critical_pass": True, "cost": "0.25"}

    result = run_cascade(
        TASK_CLASS,
        "запрос",
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        never_passes,
    )

    assert result["status"] == "unresolved"
    assert result["reason"] == "gate_not_met"
    assert result["answer"] is None
    assert result["accepted_by"] is None
    assert result["attempts"][-1]["status"] == "gate_failed"


def test_critical_slice_failure_escalates_even_with_high_average_score():
    def protected_gate(task_class, request, answer):
        economy = "economy" in answer
        return {
            "score": "0.98",
            "critical_pass": not economy,
            "cost": "0.20",
        }

    result = run_cascade(
        TASK_CLASS,
        "защищённый случай",
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        protected_gate,
    )

    assert result["accepted_by"] == "fixture/balanced-v1"
    assert result["attempts"][0]["score"] == Decimal("0.98")
    assert result["attempts"][0]["critical_pass"] is False


def test_assessment_failure_is_not_treated_as_low_quality():
    def broken_assessor(task_class, request, answer):
        raise AssessmentFailed("grader timeout", cost="0.07")

    result = run_cascade(
        TASK_CLASS,
        "запрос",
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        broken_assessor,
    )

    assert result["status"] == "unresolved"
    assert result["reason"] == "assessment_failed"
    assert result["attempts"][0]["status"] == "assessment_failed"
    assert result["assessment_cost"] == Decimal("0.07")
    assert len(result["attempts"]) == 1


def test_generation_failure_is_traced_and_next_candidate_can_run():
    def flaky_answer(model_id, mode, request):
        if model_id == "fixture/economy-v1":
            raise GenerationFailed("provider timeout")
        return demo_answer(model_id, mode, request)

    result = run_cascade(
        TASK_CLASS,
        "обычный запрос",
        DEMO_LADDER,
        DEMO_GATE,
        flaky_answer,
        demo_assess,
    )

    assert result["status"] == "accepted"
    assert result["accepted_by"] == "fixture/balanced-v1"
    assert result["attempts"][0]["status"] == "generation_failed"
    assert result["generation_cost"] == Decimal("5.00")
    assert result["assessment_cost"] == Decimal("0.25")


def test_max_attempts_produces_explicit_unresolved_status():
    result = run_cascade(
        TASK_CLASS,
        "пограничный запрос",
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        demo_assess,
        max_attempts=2,
    )

    assert result["status"] == "unresolved"
    assert result["reason"] == "attempt_limit_reached"
    assert len(result["attempts"]) == 2


def test_mixed_workload_is_compared_under_the_same_gate():
    result = compare_workload(
        ["обычный A", "обычный B", "обычный C", "пограничный D"],
        TASK_CLASS,
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        demo_assess,
    )

    assert result["comparison_status"] == "comparable"
    assert result["cascade"]["accepted"] == 4
    assert result["direct"]["accepted"] == 4
    assert result["cascade"]["total_cost"] == Decimal("21.50")
    assert result["direct"]["total_cost"] == Decimal("49.00")
    assert result["savings"] == Decimal("27.50")


def test_cascade_can_cost_more_on_an_unfavourable_workload():
    result = compare_workload(
        [f"пограничный {number}" for number in range(4)],
        TASK_CLASS,
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        demo_assess,
    )

    assert result["comparison_status"] == "comparable"
    assert result["cascade"]["total_cost"] == Decimal("71.00")
    assert result["direct"]["total_cost"] == Decimal("49.00")
    assert result["savings"] == Decimal("-22.00")


def test_different_outcome_counts_block_a_savings_claim():
    def top_regresses(task_class, request, answer):
        score = "0.95" if "economy" in answer else "0.10"
        return {"score": score, "critical_pass": True, "cost": "0.25"}

    result = compare_workload(
        ["обычный A", "обычный B"],
        TASK_CLASS,
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        top_regresses,
    )

    assert result["cascade"]["accepted"] == 2
    assert result["direct"]["accepted"] == 0
    assert result["comparison_status"] == "not_comparable"
    assert result["savings"] is None
    assert result["savings_pct"] is None


def test_same_accepted_count_on_different_requests_is_not_comparable():
    def routes_disagree(task_class, request, answer):
        cascade_candidate = "economy" in answer
        first_request = request == "A"
        passed = cascade_candidate == first_request
        return {
            "score": "0.95" if passed else "0.10",
            "critical_pass": True,
            "cost": "0.25",
        }

    result = compare_workload(
        ["A", "B"],
        TASK_CLASS,
        DEMO_LADDER,
        DEMO_GATE,
        demo_answer,
        routes_disagree,
        max_attempts=1,
    )

    assert result["cascade"]["accepted"] == 1
    assert result["direct"]["accepted"] == 1
    assert result["comparison_status"] == "not_comparable"
    assert result["savings"] is None


def test_zero_accepted_outcomes_do_not_create_a_fake_cost_metric():
    results = [
        run_cascade(
            TASK_CLASS,
            "запрос",
            DEMO_LADDER,
            DEMO_GATE,
            demo_answer,
            lambda task, request, answer: {
                "score": "0.10",
                "critical_pass": True,
                "cost": "0.25",
            },
        )
    ]

    summary = summarize_results(results)

    assert summary["accepted"] == 0
    assert summary["unresolved"] == 1
    assert summary["cost_per_accepted"] is None


@pytest.mark.parametrize(
    "assessment",
    [
        {"score": "1.1", "critical_pass": True, "cost": "0.1"},
        {"score": "NaN", "critical_pass": True, "cost": "0.1"},
        {"score": "0.9", "critical_pass": "yes", "cost": "0.1"},
        {"score": "0.9", "critical_pass": True, "cost": "-0.1"},
    ],
)
def test_invalid_assessment_contract_is_rejected(assessment):
    with pytest.raises(ValueError):
        run_cascade(
            TASK_CLASS,
            "запрос",
            DEMO_LADDER,
            DEMO_GATE,
            demo_answer,
            lambda task, request, answer: assessment,
        )


def test_empty_or_unsorted_ladder_is_rejected():
    with pytest.raises(ValueError, match="must not be empty"):
        run_cascade(
            TASK_CLASS,
            "запрос",
            [],
            DEMO_GATE,
            demo_answer,
            demo_assess,
        )

    ladder = deepcopy(list(DEMO_LADDER))
    ladder[1]["generation_cost"] = "0.50"
    with pytest.raises(ValueError, match="non-decreasing"):
        run_cascade(
            TASK_CLASS,
            "запрос",
            ladder,
            DEMO_GATE,
            demo_answer,
            demo_assess,
        )
