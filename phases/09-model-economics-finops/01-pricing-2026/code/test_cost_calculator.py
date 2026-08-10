from decimal import Decimal

import pytest

from cost_calculator import (
    DEEPSEEK_V4_FLASH_STANDARD,
    SONNET_46_BATCH,
    SONNET_46_STANDARD,
    call_cost,
    line_cost,
    process_budget,
)


def make_line(name, usage, attempts=1, card=SONNET_46_STANDARD):
    return {
        "name": name,
        "rate_card": card,
        "usage": usage,
        "calls_per_run": 1,
        "attempts_per_call": attempts,
    }


def test_call_cost_uses_separate_input_and_output_meters():
    assert call_cost(
        SONNET_46_STANDARD,
        {"input": 1_000_000, "output": 1_000_000},
    ) == Decimal("18.00")


def test_cache_write_and_read_are_different_billable_meters():
    warmup = call_cost(SONNET_46_STANDARD, {"cache_write_5m": 1_000_000})
    hit = call_cost(SONNET_46_STANDARD, {"cache_read": 1_000_000})
    assert warmup == Decimal("3.75")
    assert hit == Decimal("0.30")


def test_provider_specific_cache_rate_is_not_a_global_discount():
    assert call_cost(
        DEEPSEEK_V4_FLASH_STANDARD,
        {"input_cache_hit": 1_000_000},
    ) == Decimal("0.0028")
    with pytest.raises(KeyError):
        call_cost(DEEPSEEK_V4_FLASH_STANDARD, {"cache_read": 1_000_000})


def test_batch_is_a_separate_rate_card():
    usage = {"input": 10_000, "output": 500}
    assert call_cost(SONNET_46_BATCH, usage) == call_cost(SONNET_46_STANDARD, usage) / 2


def test_process_budget_aggregates_call_mix_and_volume():
    lines = [
        make_line("market-worker", {"input": 8_000, "output": 1_200}),
        make_line("risks-worker", {"input": 7_000, "output": 1_000}),
        make_line("writer", {"input": 12_000, "output": 1_800}),
    ]
    result = process_budget(lines, runs=3_000)
    assert result["per_run_usd"] == Decimal("0.141")
    assert result["period_usd"] == Decimal("423.000")
    assert [row["name"] for row in result["breakdown"]] == [
        "market-worker",
        "risks-worker",
        "writer",
    ]


def test_upper_scenario_counts_worker_retries_but_not_deduplicated_writer():
    lines = [
        make_line("market-worker", {"input": 8_000, "output": 1_200}, attempts=2),
        make_line("risks-worker", {"input": 7_000, "output": 1_000}, attempts=2),
        make_line("writer", {"input": 12_000, "output": 1_800}, attempts=1),
    ]
    result = process_budget(lines, runs=3_000)
    assert result["per_run_usd"] == Decimal("0.219")
    assert result["period_usd"] == Decimal("657.000")


@pytest.mark.parametrize(
    "usage",
    [
        {"input": -1, "output": 10},
        {"input": 10, "output": Decimal("NaN")},
    ],
)
def test_impossible_usage_is_rejected(usage):
    with pytest.raises(ValueError):
        call_cost(SONNET_46_STANDARD, usage)


def test_unknown_meter_is_rejected_instead_of_silently_ignored():
    with pytest.raises(KeyError):
        call_cost(SONNET_46_STANDARD, {"thinking": 100})


def test_zero_attempts_is_rejected():
    with pytest.raises(ValueError):
        line_cost(make_line("worker", {"input": 100}, attempts=0))


def test_incomplete_call_mix_line_is_rejected_with_clear_contract_error():
    with pytest.raises(ValueError, match="отсутствуют поля"):
        process_budget([{"name": "worker"}], runs=1)


def test_calculation_keeps_sub_cent_precision_until_display():
    assert call_cost(
        DEEPSEEK_V4_FLASH_STANDARD,
        {"input_cache_miss": 1},
    ) == Decimal("0.00000014")
