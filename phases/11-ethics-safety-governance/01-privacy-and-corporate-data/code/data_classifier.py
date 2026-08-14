"""Fail-closed data gate for lesson 11.1.

The regex detector is deliberately narrow: it recognizes several direct identifiers
and secret formats, but it is not a production DLP system. A data owner supplies the
declared level; detection may raise that level, never lower it. A channel profile then
produces an allow, block, or escalate decision without exposing raw findings in events.
"""

from dataclasses import dataclass
import re


LEVELS = ("public", "internal", "confidential", "restricted")

PATTERNS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "phone": re.compile(r"(?:\+7|8)[\s-]?\(?\d{3}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}"),
    "card": re.compile(r"\b\d(?:[ -]?\d){12,15}\b"),
    "secret": re.compile(r"(?:sk-[A-Za-z0-9_-]{8,}|AKIA[0-9A-Z]{12,})"),
}

TYPE_LEVEL = {
    "email": "confidential",
    "phone": "confidential",
    "card": "restricted",
    "secret": "restricted",
}

INTERNAL_MARKER = re.compile(
    r"внутрен|конфиденциаль|для служебного",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ChannelPolicy:
    """Verified properties of one concrete product/channel configuration."""

    name: str
    approved: bool
    max_level: str
    training_disabled: bool
    retention_days: int | None
    region: str | None


@dataclass(frozen=True)
class SendDecision:
    """A decision whose payload exists only when sending is allowed."""

    action: str
    level: str
    reason: str
    channel: str
    detected_types: tuple[str, ...]
    payload: str | None

    def safe_event(self) -> dict:
        """Return low-cardinality evidence without source text or payload."""

        return {
            "action": self.action,
            "level": self.level,
            "reason": self.reason,
            "channel": self.channel,
            "detected_types": list(self.detected_types),
        }


def detect_sensitive_types(text: str) -> tuple[str, ...]:
    """Return only matched categories, never raw values."""

    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return tuple(kind for kind, pattern in PATTERNS.items() if pattern.search(text))


def _higher_level(left: str, right: str) -> str:
    return max((left, right), key=LEVELS.index)


def classify_sensitivity(text: str, declared_level: str) -> str:
    """Combine owner declaration and detector signals; detection only raises risk."""

    if declared_level not in LEVELS:
        raise ValueError(f"unknown declared level: {declared_level!r}")

    level = declared_level
    if INTERNAL_MARKER.search(text):
        level = _higher_level(level, "internal")
    for kind in detect_sensitive_types(text):
        level = _higher_level(level, TYPE_LEVEL[kind])
    return level


def redact(text: str) -> str:
    """Replace the narrow set of recognized values with category placeholders."""

    if not isinstance(text, str):
        raise TypeError("text must be a string")
    for kind, pattern in PATTERNS.items():
        text = pattern.sub(f"[{kind.upper()}]", text)
    return text


def _channel_error(channel: ChannelPolicy) -> str | None:
    if not isinstance(channel, ChannelPolicy):
        return "invalid_channel_policy"
    if not channel.name.strip() or channel.max_level not in LEVELS:
        return "invalid_channel_policy"
    if not isinstance(channel.approved, bool) or not isinstance(channel.training_disabled, bool):
        return "invalid_channel_policy"
    if channel.retention_days is not None and (
        not isinstance(channel.retention_days, int) or channel.retention_days < 0
    ):
        return "invalid_channel_policy"
    if channel.region is not None and not channel.region.strip():
        return "invalid_channel_policy"
    return None


def _decision(
    *,
    action: str,
    level: str,
    reason: str,
    channel: ChannelPolicy,
    detected_types: tuple[str, ...],
    payload: str | None = None,
) -> SendDecision:
    return SendDecision(
        action=action,
        level=level,
        reason=reason,
        channel=channel.name if isinstance(channel, ChannelPolicy) else "<invalid>",
        detected_types=detected_types,
        payload=payload,
    )


def decide_send(
    text: str,
    *,
    declared_level: str,
    channel: ChannelPolicy,
    allowed_regions: tuple[str, ...] = (),
) -> SendDecision:
    """Evaluate one outbound text. Unknown or unsafe state never returns a payload."""

    if not isinstance(text, str):
        return _decision(
            action="block",
            level="unknown",
            reason="invalid_input",
            channel=channel,
            detected_types=(),
        )

    detected_types = detect_sensitive_types(text)
    if declared_level not in LEVELS:
        return _decision(
            action="block",
            level="unknown",
            reason="invalid_data_level",
            channel=channel,
            detected_types=detected_types,
        )

    if _channel_error(channel):
        return _decision(
            action="block",
            level=classify_sensitivity(text, declared_level),
            reason="invalid_channel_policy",
            channel=channel,
            detected_types=detected_types,
        )

    if not all(isinstance(region, str) and region.strip() for region in allowed_regions):
        return _decision(
            action="block",
            level=classify_sensitivity(text, declared_level),
            reason="invalid_region_policy",
            channel=channel,
            detected_types=detected_types,
        )

    level = classify_sensitivity(text, declared_level)
    if not channel.approved:
        return _decision(
            action="block",
            level=level,
            reason="channel_not_approved",
            channel=channel,
            detected_types=detected_types,
        )
    if LEVELS.index(level) > LEVELS.index(channel.max_level):
        return _decision(
            action="block",
            level=level,
            reason="sensitivity_exceeds_channel",
            channel=channel,
            detected_types=detected_types,
        )

    if level != "public" and not channel.training_disabled:
        return _decision(
            action="block",
            level=level,
            reason="training_use_not_disabled",
            channel=channel,
            detected_types=detected_types,
        )
    if level != "public" and channel.retention_days is None:
        return _decision(
            action="escalate",
            level=level,
            reason="retention_unknown",
            channel=channel,
            detected_types=detected_types,
        )
    if level != "public" and channel.region is None:
        return _decision(
            action="escalate",
            level=level,
            reason="region_unknown",
            channel=channel,
            detected_types=detected_types,
        )
    if allowed_regions and channel.region not in allowed_regions:
        return _decision(
            action="escalate",
            level=level,
            reason="region_not_allowed",
            channel=channel,
            detected_types=detected_types,
        )

    payload = redact(text)
    action = "allow_redacted" if payload != text else "allow"
    reason = "recognized_values_redacted" if action == "allow_redacted" else "policy_satisfied"
    return _decision(
        action=action,
        level=level,
        reason=reason,
        channel=channel,
        detected_types=detected_types,
        payload=payload,
    )


if __name__ == "__main__":
    approved_channel = ChannelPolicy(
        name="approved-eu-api",
        approved=True,
        max_level="confidential",
        training_disabled=True,
        retention_days=30,
        region="EU",
    )
    sample = "Обращение C-42, контакт test@example.com"
    result = decide_send(
        sample,
        declared_level="confidential",
        channel=approved_channel,
        allowed_regions=("EU",),
    )
    print("Safe event:", result.safe_event())
    print("Payload:", result.payload)
