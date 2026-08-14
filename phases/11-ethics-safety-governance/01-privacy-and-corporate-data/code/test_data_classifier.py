from dataclasses import replace

from data_classifier import (
    ChannelPolicy,
    classify_sensitivity,
    decide_send,
    detect_sensitive_types,
    redact,
)


APPROVED = ChannelPolicy(
    name="approved-eu-api",
    approved=True,
    max_level="confidential",
    training_disabled=True,
    retention_days=30,
    region="EU",
)


def test_detector_returns_categories_without_raw_values():
    text = "пиши на a@b.com или +7 999 123 45 67"
    assert detect_sensitive_types(text) == ("email", "phone")
    assert "a@b.com" not in repr(detect_sensitive_types(text))


def test_declared_level_cannot_be_lowered_by_detector():
    assert classify_sensitivity("Клиент Иван", "confidential") == "confidential"
    assert classify_sensitivity("открытый текст", "internal") == "internal"


def test_highest_signal_sets_effective_level():
    text = "для служебного: a@b.com, ключ sk-test00000000"
    assert classify_sensitivity(text, "public") == "restricted"


def test_redact_masks_each_supported_pattern():
    text = "a@b.com +7 999 123 45 67 4111 1111 1111 1111 sk-test00000000"
    masked = redact(text)
    assert masked == "[EMAIL] [PHONE] [CARD] [SECRET]"


def test_approved_channel_returns_only_redacted_payload():
    result = decide_send(
        "Клиент C-42, email a@b.com",
        declared_level="confidential",
        channel=APPROVED,
        allowed_regions=("EU",),
    )
    assert result.action == "allow_redacted"
    assert result.payload == "Клиент C-42, email [EMAIL]"
    assert result.reason == "recognized_values_redacted"


def test_restricted_input_is_blocked_without_payload():
    result = decide_send(
        "ключ sk-test00000000",
        declared_level="internal",
        channel=APPROVED,
    )
    assert result.action == "block"
    assert result.reason == "sensitivity_exceeds_channel"
    assert result.payload is None


def test_declared_class_protects_data_the_regex_misses():
    internal_only = replace(APPROVED, max_level="internal")
    result = decide_send(
        "Клиент Иван просит проверить договор",
        declared_level="confidential",
        channel=internal_only,
    )
    assert result.action == "block"
    assert result.detected_types == ()
    assert result.payload is None


def test_unapproved_or_training_channel_is_blocked():
    unapproved = decide_send(
        "внутренний план",
        declared_level="internal",
        channel=replace(APPROVED, approved=False),
    )
    training = decide_send(
        "внутренний план",
        declared_level="internal",
        channel=replace(APPROVED, training_disabled=False),
    )
    assert (unapproved.action, unapproved.reason) == ("block", "channel_not_approved")
    assert (training.action, training.reason) == ("block", "training_use_not_disabled")
    assert unapproved.payload is training.payload is None


def test_unknown_retention_or_region_requires_escalation():
    retention = decide_send(
        "внутренний план",
        declared_level="internal",
        channel=replace(APPROVED, retention_days=None),
    )
    region = decide_send(
        "внутренний план",
        declared_level="internal",
        channel=replace(APPROVED, region=None),
    )
    assert (retention.action, retention.reason) == ("escalate", "retention_unknown")
    assert (region.action, region.reason) == ("escalate", "region_unknown")
    assert retention.payload is region.payload is None


def test_region_mismatch_requires_escalation():
    result = decide_send(
        "внутренний план",
        declared_level="internal",
        channel=APPROVED,
        allowed_regions=("RU",),
    )
    assert (result.action, result.reason) == ("escalate", "region_not_allowed")
    assert result.payload is None


def test_invalid_data_or_channel_policy_fails_closed():
    bad_level = decide_send("text", declared_level="secret", channel=APPROVED)
    bad_channel = decide_send(
        "text",
        declared_level="public",
        channel=replace(APPROVED, max_level="secret"),
    )
    assert (bad_level.action, bad_level.reason) == ("block", "invalid_data_level")
    assert (bad_channel.action, bad_channel.reason) == ("block", "invalid_channel_policy")
    assert bad_level.payload is bad_channel.payload is None


def test_safe_event_never_contains_source_text_or_payload():
    source = "email a@b.com"
    result = decide_send(
        source,
        declared_level="confidential",
        channel=APPROVED,
    )
    event = result.safe_event()
    assert event["detected_types"] == ["email"]
    assert "payload" not in event
    assert source not in repr(event)
    assert "a@b.com" not in repr(event)
