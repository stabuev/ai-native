"""Проверяемый claim–evidence gate для урока 11.2.

Код не пытается понимать произвольный текст. Он принимает уже атомизированные claims и
структурированное evidence, проверяет provenance и точную цитату, различает
supported / contradicted / insufficient_evidence и fail closed решает, можно ли
выпускать ответ.
"""

from collections import Counter
import json


RISK_LEVELS = {"low", "medium", "high"}
STATUSES = {"supported", "contradicted", "insufficient_evidence"}


class PacketError(ValueError):
    """Ошибка формы входного пакета с безопасным стабильным кодом."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _require_record(record, required, kind):
    if not isinstance(record, dict):
        raise PacketError(f"invalid_{kind}")
    if any(key not in record for key in required):
        raise PacketError(f"invalid_{kind}")


def _index_sources(sources):
    if not isinstance(sources, list):
        raise PacketError("invalid_sources")

    index = {}
    for source in sources:
        _require_record(source, {"source_id", "approved", "content"}, "source")
        source_id = source["source_id"]
        if not isinstance(source_id, str) or not source_id.strip():
            raise PacketError("invalid_source")
        if not isinstance(source["approved"], bool) or not isinstance(source["content"], str):
            raise PacketError("invalid_source")
        if source_id in index:
            raise PacketError("duplicate_source_id")
        index[source_id] = source
    return index


def _validate_claim(claim):
    _require_record(
        claim,
        {"claim_id", "text", "fact_key", "value", "unit", "risk_level"},
        "claim",
    )
    for key in ("claim_id", "text", "fact_key", "unit"):
        if not isinstance(claim[key], str) or not claim[key].strip():
            raise PacketError("invalid_claim")
    if claim["risk_level"] not in RISK_LEVELS:
        raise PacketError("invalid_claim")


def _validate_evidence(record):
    _require_record(
        record,
        {"evidence_id", "source_id", "fact_key", "value", "unit", "quote"},
        "evidence",
    )
    for key in ("evidence_id", "source_id", "fact_key", "unit", "quote"):
        if not isinstance(record[key], str) or not record[key].strip():
            raise PacketError("invalid_evidence")


def _require_unique_ids(records, key, error_code):
    values = [record[key] for record in records]
    if len(values) != len(set(values)):
        raise PacketError(error_code)


def _assessment(claim, status, reason_code, evidence_records, rejected_reason_codes=()):
    return {
        "claim_id": claim["claim_id"],
        "text": claim["text"],
        "risk_level": claim["risk_level"],
        "status": status,
        "reason_code": reason_code,
        "evidence_ids": sorted({record["evidence_id"] for record in evidence_records}),
        "source_ids": sorted({record["source_id"] for record in evidence_records}),
        "rejected_reason_codes": sorted(set(rejected_reason_codes)),
    }


def assess_claim(claim, evidence_records, sources):
    """Сопоставить один структурированный claim с допустимым evidence."""
    _validate_claim(claim)
    source_index = _index_sources(sources)

    if not isinstance(evidence_records, list):
        raise PacketError("invalid_evidence")
    for record in evidence_records:
        _validate_evidence(record)
    _require_unique_ids(evidence_records, "evidence_id", "duplicate_evidence_id")

    related = [record for record in evidence_records if record["fact_key"] == claim["fact_key"]]
    if not related:
        return _assessment(
            claim,
            "insufficient_evidence",
            "no_evidence",
            [],
        )

    admissible = []
    rejected = []
    for record in related:
        source = source_index.get(record["source_id"])
        if source is None:
            rejected.append("unknown_source")
        elif not source["approved"]:
            rejected.append("unapproved_source")
        elif record["quote"] not in source["content"]:
            rejected.append("quote_not_found")
        else:
            admissible.append(record)

    if not admissible:
        return _assessment(
            claim,
            "insufficient_evidence",
            "no_admissible_evidence",
            [],
            rejected,
        )

    matching = [
        record
        for record in admissible
        if record["value"] == claim["value"] and record["unit"] == claim["unit"]
    ]
    contradicting = [record for record in admissible if record not in matching]

    if matching and contradicting:
        return _assessment(
            claim,
            "insufficient_evidence",
            "conflicting_evidence",
            admissible,
            rejected,
        )
    if matching:
        return _assessment(
            claim,
            "supported",
            "value_and_unit_match",
            matching,
            rejected,
        )
    return _assessment(
        claim,
        "contradicted",
        "value_or_unit_conflict",
        admissible,
        rejected,
    )


def decide_release(assessments):
    """Вернуть (decision, reason_code) по проверенным claims."""
    if not assessments:
        return "block", "no_claims"
    if any(item["status"] not in STATUSES for item in assessments):
        return "block", "invalid_assessment"
    if any(item["status"] == "contradicted" for item in assessments):
        return "block", "contradicted_claim"
    if any(
        item["status"] == "insufficient_evidence" and item["risk_level"] == "high"
        for item in assessments
    ):
        return "block", "high_risk_insufficient_evidence"
    if any(item["status"] == "insufficient_evidence" for item in assessments):
        return "review", "insufficient_evidence"
    return "publish", "all_claims_supported"


def fact_check(claims, evidence_records, sources):
    """Проверить пакет и вернуть auditable report с решением о выпуске."""
    try:
        if not isinstance(claims, list) or not claims:
            raise PacketError("invalid_claims")
        for claim in claims:
            _validate_claim(claim)
        _require_unique_ids(claims, "claim_id", "duplicate_claim_id")
        assessments = [
            assess_claim(claim, evidence_records, sources)
            for claim in claims
        ]
    except PacketError as error:
        return {
            "decision": "block",
            "decision_reason": "invalid_packet",
            "validation_errors": [error.code],
            "counts": {},
            "claims": [],
        }

    decision, decision_reason = decide_release(assessments)
    counts = Counter(item["status"] for item in assessments)
    return {
        "decision": decision,
        "decision_reason": decision_reason,
        "validation_errors": [],
        "counts": dict(sorted(counts.items())),
        "claims": assessments,
    }


def safe_event(report):
    """Низкокардинальное событие без claim text, цитат и source content."""
    counts = dict(report.get("counts", {}))
    return {
        "decision": report.get("decision", "block"),
        "decision_reason": report.get("decision_reason", "invalid_packet"),
        "claim_count": sum(counts.values()),
        "counts": counts,
        "validation_errors": list(report.get("validation_errors", [])),
    }


if __name__ == "__main__":
    demo_sources = [
        {
            "source_id": "returns-policy-v3",
            "approved": True,
            "content": (
                "Возврат возможен в течение 14 календарных дней. "
                "Гарантия на электронику составляет 12 месяцев."
            ),
        }
    ]
    demo_evidence = [
        {
            "evidence_id": "ev-return-window",
            "source_id": "returns-policy-v3",
            "fact_key": "return_window",
            "value": 14,
            "unit": "calendar_days",
            "quote": "Возврат возможен в течение 14 календарных дней.",
        },
        {
            "evidence_id": "ev-warranty",
            "source_id": "returns-policy-v3",
            "fact_key": "warranty_period",
            "value": 12,
            "unit": "months",
            "quote": "Гарантия на электронику составляет 12 месяцев.",
        },
    ]
    demo_claims = [
        {
            "claim_id": "c-return",
            "text": "Возврат возможен в течение 14 календарных дней",
            "fact_key": "return_window",
            "value": 14,
            "unit": "calendar_days",
            "risk_level": "high",
        },
        {
            "claim_id": "c-warranty",
            "text": "Гарантия действует 24 месяца",
            "fact_key": "warranty_period",
            "value": 24,
            "unit": "months",
            "risk_level": "high",
        },
        {
            "claim_id": "c-support",
            "text": "Поддержка отвечает за пять минут",
            "fact_key": "support_response_time",
            "value": 5,
            "unit": "minutes",
            "risk_level": "low",
        },
    ]

    demo_report = fact_check(demo_claims, demo_evidence, demo_sources)
    print(json.dumps(demo_report, ensure_ascii=False, indent=2))
    print("safe_event:", json.dumps(safe_event(demo_report), ensure_ascii=False))
