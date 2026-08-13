from copy import deepcopy
from decimal import Decimal

import pytest

from finops import DEMO_PLAN, DEMO_RECORDS, build_finops_report, make_finops_record


def _records():
    return deepcopy(list(DEMO_RECORDS))


def _plan(**changes):
    plan = dict(DEMO_PLAN)
    plan.update(changes)
    return plan


def test_adapter_wraps_a_9_3_trace_in_the_callers_operational_metadata():
    source = _records()[0]
    trace_fields = {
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
    trace = {field: source[field] for field in trace_fields}

    record = make_finops_record(
        trace,
        request_id="runtime-001",
        team="support",
        feature="reply_draft",
        cache_mode="prompt_cache",
        cache_hit=True,
        batch_mode="sync",
    )

    assert record["request_id"] == "runtime-001"
    assert record["attempts"][0]["model_id"] == "fixture/economy-v1"
    assert record["total_cost"] == Decimal("1.25")
    assert build_finops_report([record], _plan())["counts"]["accepted"] == 1


def test_demo_reconciles_actual_cost_with_plan_without_rounding():
    report = build_finops_report(_records(), _plan())

    assert report["costs"]["planned"] == Decimal("21.50")
    assert report["costs"]["actual"] == Decimal("25.75")
    assert report["costs"]["variance_to_plan"] == Decimal("4.25")
    assert report["costs"]["variance_pct_to_plan"] == (
        Decimal("4.25") / Decimal("21.50") * Decimal("100")
    )


def test_generation_and_assessment_costs_stay_separate():
    costs = build_finops_report(_records(), _plan())["costs"]

    assert costs["generation"] == Decimal("24.00")
    assert costs["assessment"] == Decimal("1.75")
    assert costs["generation"] + costs["assessment"] == costs["actual"]


def test_cost_is_aggregated_by_operational_dimensions():
    report = build_finops_report(_records(), _plan())

    assert report["by_team"] == {
        "legal": Decimal("23.25"),
        "support": Decimal("2.50"),
    }
    assert report["by_task_class"] == {
        "faq_reply": Decimal("2.50"),
        "policy_exception_review": Decimal("23.25"),
    }
    assert report["by_status"] == {
        "accepted": Decimal("20.25"),
        "unresolved": Decimal("5.50"),
    }


def test_generation_cost_is_attributed_to_every_attempted_model():
    by_model = build_finops_report(_records(), _plan())["by_attempted_model"]

    assert by_model == {
        "fixture/balanced-v1": Decimal("8.00"),
        "fixture/economy-v1": Decimal("4.00"),
        "fixture/frontier-v1": Decimal("12.00"),
    }


def test_outcome_and_escalation_rates_use_request_denominator():
    report = build_finops_report(_records(), _plan())

    assert report["counts"]["accepted"] == 3
    assert report["counts"]["unresolved"] == 1
    assert report["counts"]["escalated"] == 2
    assert report["rates"]["accepted_rate"] == Decimal("0.75")
    assert report["rates"]["unresolved_rate"] == Decimal("0.25")
    assert report["rates"]["escalation_rate"] == Decimal("0.5")


def test_cost_per_accepted_includes_unresolved_spend():
    report = build_finops_report(_records(), _plan())

    assert report["costs"]["cost_per_accepted"] == Decimal("25.75") / 3
    assert report["costs"]["cost_per_accepted"] != Decimal("20.25") / 3


def test_cache_hit_rate_excludes_requests_where_cache_is_not_applicable():
    report = build_finops_report(_records(), _plan())

    assert report["counts"]["cache_eligible"] == 3
    assert report["counts"]["cache_hits"] == 1
    assert report["rates"]["cache_hit_rate"] == Decimal(1) / Decimal(3)


def test_no_cache_eligible_requests_returns_no_data_not_zero_percent():
    records = _records()
    for record in records:
        record["cache_mode"] = "none"
        record["cache_hit"] = None

    report = build_finops_report(records, _plan())

    assert report["counts"]["cache_eligible"] == 0
    assert report["rates"]["cache_hit_rate"] is None


@pytest.mark.parametrize(
    ("actual_limit", "expected"),
    [("100.00", "within_budget"), ("30.00", "warning"), ("25.00", "over_limit")],
)
def test_budget_status_distinguishes_normal_warning_and_over_limit(
    actual_limit, expected
):
    report = build_finops_report(_records(), _plan(budget_limit=actual_limit))

    assert report["budget"]["status"] == expected


def test_duplicate_request_id_is_rejected():
    records = _records()
    records[1]["request_id"] = records[0]["request_id"]

    with pytest.raises(ValueError, match="duplicate request_id"):
        build_finops_report(records, _plan())


def test_record_total_must_equal_generation_plus_assessment():
    records = _records()
    records[0]["total_cost"] = "1.24"

    with pytest.raises(ValueError, match="total_cost must equal"):
        build_finops_report(records, _plan())


def test_attempt_costs_must_reconcile_with_record_costs():
    records = _records()
    records[0]["attempts"][0]["assessment_cost"] = "0.24"

    with pytest.raises(ValueError, match="attempt costs do not reconcile"):
        build_finops_report(records, _plan())


def test_accepted_by_must_match_the_accepted_attempt():
    records = _records()
    records[0]["accepted_by"] = "fixture/frontier-v1"

    with pytest.raises(ValueError, match="accepted_by must match"):
        build_finops_report(records, _plan())


def test_unresolved_record_cannot_hide_an_accepted_result():
    records = _records()
    records[3]["accepted_by"] = "fixture/balanced-v1"

    with pytest.raises(ValueError, match="unresolved record cannot"):
        build_finops_report(records, _plan())


def test_cache_hit_requires_an_eligible_cache_mode():
    records = _records()
    records[0]["cache_mode"] = "none"

    with pytest.raises(ValueError, match="cache_hit must be None"):
        build_finops_report(records, _plan())


@pytest.mark.parametrize("bad_cost", ["-0.01", "NaN", "Infinity", True])
def test_invalid_money_is_rejected(bad_cost):
    records = _records()
    records[0]["total_cost"] = bad_cost

    with pytest.raises(ValueError):
        build_finops_report(records, _plan())


def test_zero_accepted_outcomes_return_no_unit_cost():
    records = [_records()[3]]

    report = build_finops_report(records, _plan())

    assert report["counts"]["accepted"] == 0
    assert report["costs"]["cost_per_accepted"] is None


def test_zero_planned_cost_returns_no_variance_percentage():
    report = build_finops_report(_records(), _plan(planned_cost="0"))

    assert report["costs"]["variance_to_plan"] == Decimal("25.75")
    assert report["costs"]["variance_pct_to_plan"] is None
