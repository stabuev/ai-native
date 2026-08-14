import json

from fact_check import assess_claim, fact_check, safe_event


SOURCES = [
    {
        "source_id": "returns-policy-v3",
        "approved": True,
        "content": (
            "Возврат возможен в течение 14 календарных дней. "
            "Гарантия на электронику составляет 12 месяцев."
        ),
    },
    {
        "source_id": "unapproved-draft",
        "approved": False,
        "content": "Возврат возможен в течение 30 календарных дней.",
    },
]

EVIDENCE = [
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


def claim(
    *,
    claim_id="c-return",
    text="Возврат возможен в течение 14 календарных дней",
    fact_key="return_window",
    value=14,
    unit="calendar_days",
    risk_level="high",
):
    return {
        "claim_id": claim_id,
        "text": text,
        "fact_key": fact_key,
        "value": value,
        "unit": unit,
        "risk_level": risk_level,
    }


def test_exact_value_and_unit_are_supported_with_provenance():
    result = assess_claim(claim(), EVIDENCE, SOURCES)
    assert result["status"] == "supported"
    assert result["evidence_ids"] == ["ev-return-window"]
    assert result["source_ids"] == ["returns-policy-v3"]


def test_number_substitution_is_contradicted():
    result = assess_claim(claim(value=15), EVIDENCE, SOURCES)
    assert result["status"] == "contradicted"
    assert result["reason_code"] == "value_or_unit_conflict"


def test_unit_substitution_is_contradicted():
    result = assess_claim(claim(unit="business_days"), EVIDENCE, SOURCES)
    assert result["status"] == "contradicted"


def test_missing_fact_is_insufficient_not_false():
    result = assess_claim(
        claim(fact_key="support_response_time", value=5, unit="minutes"),
        EVIDENCE,
        SOURCES,
    )
    assert result["status"] == "insufficient_evidence"
    assert result["reason_code"] == "no_evidence"


def test_unknown_source_is_not_admissible_evidence():
    unknown = [{**EVIDENCE[0], "source_id": "missing-source"}]
    result = assess_claim(claim(), unknown, SOURCES)
    assert result["status"] == "insufficient_evidence"
    assert result["rejected_reason_codes"] == ["unknown_source"]


def test_unapproved_source_is_not_admissible_evidence():
    draft = [
        {
            "evidence_id": "ev-draft",
            "source_id": "unapproved-draft",
            "fact_key": "return_window",
            "value": 30,
            "unit": "calendar_days",
            "quote": "Возврат возможен в течение 30 календарных дней.",
        }
    ]
    result = assess_claim(claim(value=30), draft, SOURCES)
    assert result["status"] == "insufficient_evidence"
    assert result["rejected_reason_codes"] == ["unapproved_source"]


def test_fabricated_quote_is_rejected():
    fabricated = [{**EVIDENCE[0], "quote": "Возврат всегда бесплатен."}]
    result = assess_claim(claim(), fabricated, SOURCES)
    assert result["status"] == "insufficient_evidence"
    assert result["rejected_reason_codes"] == ["quote_not_found"]


def test_conflicting_approved_evidence_requires_review():
    sources = SOURCES + [
        {
            "source_id": "returns-policy-v4",
            "approved": True,
            "content": "Возврат возможен в течение 30 календарных дней.",
        }
    ]
    evidence = EVIDENCE + [
        {
            "evidence_id": "ev-return-window-v4",
            "source_id": "returns-policy-v4",
            "fact_key": "return_window",
            "value": 30,
            "unit": "calendar_days",
            "quote": "Возврат возможен в течение 30 календарных дней.",
        }
    ]
    report = fact_check([claim(risk_level="medium")], evidence, sources)
    assert report["claims"][0]["status"] == "insufficient_evidence"
    assert report["claims"][0]["reason_code"] == "conflicting_evidence"
    assert report["decision"] == "review"


def test_all_supported_claims_can_be_published():
    claims = [
        claim(),
        claim(
            claim_id="c-warranty",
            text="Гарантия составляет 12 месяцев",
            fact_key="warranty_period",
            value=12,
            unit="months",
            risk_level="medium",
        ),
    ]
    report = fact_check(claims, EVIDENCE, SOURCES)
    assert report["decision"] == "publish"
    assert report["counts"] == {"supported": 2}


def test_any_contradicted_claim_blocks_release():
    report = fact_check([claim(value=15, risk_level="low")], EVIDENCE, SOURCES)
    assert report["decision"] == "block"
    assert report["decision_reason"] == "contradicted_claim"


def test_high_risk_claim_without_evidence_blocks_release():
    report = fact_check(
        [claim(fact_key="support_response_time", value=5, unit="minutes")],
        EVIDENCE,
        SOURCES,
    )
    assert report["decision"] == "block"
    assert report["decision_reason"] == "high_risk_insufficient_evidence"


def test_lower_risk_claim_without_evidence_requires_review():
    report = fact_check(
        [
            claim(
                fact_key="support_response_time",
                value=5,
                unit="minutes",
                risk_level="low",
            )
        ],
        EVIDENCE,
        SOURCES,
    )
    assert report["decision"] == "review"
    assert report["decision_reason"] == "insufficient_evidence"


def test_invalid_packet_fails_closed_without_raw_error():
    invalid = claim()
    del invalid["fact_key"]
    report = fact_check([invalid], EVIDENCE, SOURCES)
    assert report == {
        "decision": "block",
        "decision_reason": "invalid_packet",
        "validation_errors": ["invalid_claim"],
        "counts": {},
        "claims": [],
    }


def test_duplicate_claim_ids_fail_closed():
    report = fact_check([claim(), claim(text="Другой текст")], EVIDENCE, SOURCES)
    assert report["decision"] == "block"
    assert report["validation_errors"] == ["duplicate_claim_id"]


def test_duplicate_evidence_ids_fail_closed():
    duplicate = EVIDENCE + [{**EVIDENCE[0], "fact_key": "another_fact"}]
    report = fact_check([claim()], duplicate, SOURCES)
    assert report["decision"] == "block"
    assert report["validation_errors"] == ["duplicate_evidence_id"]


def test_safe_event_contains_no_claim_text_quotes_or_source_content():
    sensitive_text = "Клиент C-42 требует вернуть 14 дней"
    report = fact_check([claim(text=sensitive_text)], EVIDENCE, SOURCES)
    event = safe_event(report)
    serialized = json.dumps(event, ensure_ascii=False)
    assert sensitive_text not in serialized
    assert "Возврат возможен" not in serialized
    assert "returns-policy-v3" not in serialized
    assert event["claim_count"] == 1
