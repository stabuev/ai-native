"""Урок 9.1: проверяемая смета модельных вызовов для одного процесса.

Калькулятор не знает «универсальных скидок». Каждая rate card явно связывает
billable meter с ценой в USD за миллион единиц. Это позволяет считать разные
модели, режимы и провайдеров одной формулой, не приписывая им чужие тарифы.
"""

from decimal import Decimal, InvalidOperation


MILLION = Decimal("1000000")


# Проверено 2026-08-10 по официальным страницам провайдеров. Это учебный
# снимок, а не вечная таблица: перед рабочей сметой обнови rates и checked_at.
SONNET_46_STANDARD = {
    "provider": "Anthropic Claude API",
    "model": "claude-sonnet-4-6",
    "mode": "standard",
    "checked_at": "2026-08-10",
    "source": "https://platform.claude.com/docs/en/about-claude/pricing",
    "rates": {
        "input": Decimal("3.00"),
        "cache_write_5m": Decimal("3.75"),
        "cache_read": Decimal("0.30"),
        "output": Decimal("15.00"),
    },
}

SONNET_46_BATCH = {
    "provider": "Anthropic Claude API",
    "model": "claude-sonnet-4-6",
    "mode": "batch",
    "checked_at": "2026-08-10",
    "source": "https://platform.claude.com/docs/en/about-claude/pricing",
    "rates": {
        "input": Decimal("1.50"),
        "cache_write_5m": Decimal("1.875"),
        "cache_read": Decimal("0.15"),
        "output": Decimal("7.50"),
    },
}

DEEPSEEK_V4_FLASH_STANDARD = {
    "provider": "DeepSeek API",
    "model": "deepseek-v4-flash",
    "mode": "standard",
    "checked_at": "2026-08-10",
    "source": "https://api-docs.deepseek.com/quick_start/pricing",
    "rates": {
        "input_cache_miss": Decimal("0.14"),
        "input_cache_hit": Decimal("0.0028"),
        "output": Decimal("0.28"),
    },
}


def _non_negative_decimal(value, label):
    """Преобразовать число в Decimal и отклонить отрицательное/нечисловое."""
    if isinstance(value, bool):
        raise ValueError(f"{label} должно быть числом, не bool")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"{label} должно быть числом") from error
    if not result.is_finite() or result < 0:
        raise ValueError(f"{label} должно быть конечным и неотрицательным")
    return result


def validate_rate_card(rate_card):
    """Проверить минимальный provenance и цены rate card."""
    if not isinstance(rate_card, dict):
        raise ValueError("rate_card должен быть словарём")
    required = ("provider", "model", "mode", "checked_at", "source", "rates")
    missing = [field for field in required if not rate_card.get(field)]
    if missing:
        raise ValueError(f"в rate card отсутствуют поля: {', '.join(missing)}")
    if not isinstance(rate_card["rates"], dict) or not rate_card["rates"]:
        raise ValueError("rates должен быть непустым словарём")
    for meter, price in rate_card["rates"].items():
        if not isinstance(meter, str) or not meter.strip():
            raise ValueError("имя billable meter должно быть непустой строкой")
        _non_negative_decimal(price, f"ставка {meter}")


def call_cost(rate_card, usage):
    """Посчитать USD за один вызов как сумму usage[meter] × rate[meter].

    `usage` хранит количество токенов или других тарифицируемых единиц по тем
    же именам, что `rate_card["rates"]`. Неизвестный meter и отрицательный
    usage считаются ошибкой входного контракта.
    """
    validate_rate_card(rate_card)
    if not isinstance(usage, dict) or not usage:
        raise ValueError("usage должен быть непустым словарём")

    total = Decimal("0")
    for meter, amount in usage.items():
        if meter not in rate_card["rates"]:
            raise KeyError(
                f"meter {meter!r} отсутствует в rate card "
                f"{rate_card['model']} / {rate_card['mode']}"
            )
        units = _non_negative_decimal(amount, f"usage {meter}")
        price = _non_negative_decimal(rate_card["rates"][meter], f"ставка {meter}")
        total += units * price / MILLION
    return total


def line_cost(line):
    """Посчитать стоимость одной строки call mix на один run."""
    if not isinstance(line, dict):
        raise ValueError("строка call mix должна быть словарём")
    required = ("name", "rate_card", "usage", "calls_per_run", "attempts_per_call")
    missing = [field for field in required if field not in line]
    if missing:
        raise ValueError(f"в строке call mix отсутствуют поля: {', '.join(missing)}")
    if not isinstance(line["name"], str) or not line["name"].strip():
        raise ValueError("name должен быть непустой строкой")

    calls = _non_negative_decimal(line["calls_per_run"], "calls_per_run")
    attempts = _non_negative_decimal(line["attempts_per_call"], "attempts_per_call")
    if calls == 0 or attempts == 0:
        raise ValueError("calls_per_run и attempts_per_call должны быть больше нуля")
    return call_cost(line["rate_card"], line["usage"]) * calls * attempts


def process_budget(lines, runs):
    """Вернуть детализацию стоимости одного run и всего периода без округления."""
    run_count = _non_negative_decimal(runs, "runs")
    if run_count == 0:
        raise ValueError("runs должно быть больше нуля")
    if not isinstance(lines, list) or not lines:
        raise ValueError("lines должен быть непустым списком")

    breakdown = []
    per_run = Decimal("0")
    for line in lines:
        per_run_line = line_cost(line)
        per_call = call_cost(line["rate_card"], line["usage"])
        breakdown.append(
            {
                "name": line["name"],
                "per_call_usd": per_call,
                "per_run_usd": per_run_line,
            }
        )
        per_run += per_run_line

    return {
        "runs": run_count,
        "per_run_usd": per_run,
        "period_usd": per_run * run_count,
        "breakdown": breakdown,
    }


def _scenario(worker_attempts):
    """Учебный call mix из handoff 8.4."""
    return [
        {
            "name": "market-worker",
            "rate_card": SONNET_46_STANDARD,
            "usage": {"input": 8_000, "output": 1_200},
            "calls_per_run": 1,
            "attempts_per_call": worker_attempts,
        },
        {
            "name": "risks-worker",
            "rate_card": SONNET_46_STANDARD,
            "usage": {"input": 7_000, "output": 1_000},
            "calls_per_run": 1,
            "attempts_per_call": worker_attempts,
        },
        {
            "name": "writer",
            "rate_card": SONNET_46_STANDARD,
            "usage": {"input": 12_000, "output": 1_800},
            "calls_per_run": 1,
            "attempts_per_call": 1,
        },
    ]


if __name__ == "__main__":
    monthly_runs = 3_000
    for label, lines in (("base", _scenario(1)), ("upper", _scenario(2))):
        result = process_budget(lines, monthly_runs)
        print(
            f"{label:<5}: ${result['per_run_usd']:.6f} / run; "
            f"${result['period_usd']:.2f} / {monthly_runs} runs"
        )
