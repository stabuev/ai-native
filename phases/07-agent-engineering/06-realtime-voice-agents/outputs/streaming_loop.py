"""Provider-neutral realtime turn controller for lesson 7.6.

The controller does not process audio and does not call a provider.  It makes the
session-control contract observable: ordered events, turn ownership, response
cancellation, stale audio suppression, latency metrics, and an inspectable trace.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


EVENT_KINDS = {
    "input.speech_started",
    "input.committed",
    "response.started",
    "response.audio.delta",
    "response.completed",
    "response.cancelled",
}


class ProtocolError(ValueError):
    """The event contradicts the turn protocol and must not mutate the session."""


@dataclass(frozen=True)
class RealtimeEvent:
    """One ordered fact received from VAD, the client, or a provider adapter."""

    kind: str
    at: float
    turn_id: str
    response_id: str | None = None
    sequence: int | None = None
    payload: str | None = None


@dataclass(frozen=True)
class ControlAction:
    """A side effect for the provider adapter or local audio player."""

    kind: str
    response_id: str | None = None
    payload: str | None = None


class RealtimeTurnController:
    """Apply realtime events while enforcing cancellation and ordering invariants."""

    def __init__(self) -> None:
        self.state = "listening"  # listening | waiting_response | responding
        self.speech_turn_id: str | None = None
        self.pending_turn_id: str | None = None
        self.active_turn_id: str | None = None
        self.active_response_id: str | None = None

        self.committed_at: dict[str, float] = {}
        self.first_audio_at: dict[str, float] = {}
        self.cancel_requested_at: dict[str, float] = {}
        self.cancel_ack_at: dict[str, float] = {}

        self.cancelled_response_ids: set[str] = set()
        self.known_response_ids: set[str] = set()
        self.next_sequence: dict[str, int] = {}
        self.delivered_audio: list[dict[str, object]] = []
        self.trace: list[dict[str, object]] = []
        self._last_event_at: float | None = None

    def process(self, event: RealtimeEvent) -> tuple[ControlAction, ...]:
        """Validate and apply one event, returning explicit control actions."""
        if not isinstance(event, RealtimeEvent):
            raise TypeError("event must be RealtimeEvent")

        try:
            self._validate_event(event)
            actions, decision, reason = self._dispatch(event)
        except ProtocolError as error:
            self._record(event, "rejected", str(error), ())
            raise

        self._last_event_at = event.at
        self._record(event, decision, reason, actions)
        return actions

    def _validate_event(self, event: RealtimeEvent) -> None:
        if event.kind not in EVENT_KINDS:
            raise ProtocolError(f"unsupported event kind: {event.kind}")
        if not isinstance(event.turn_id, str) or not event.turn_id.strip():
            raise ProtocolError("turn_id must be a non-empty string")
        if (
            isinstance(event.at, bool)
            or not isinstance(event.at, (int, float))
            or not isfinite(event.at)
            or event.at < 0
        ):
            raise ProtocolError("at must be a finite non-negative timestamp")
        if self._last_event_at is not None and event.at < self._last_event_at:
            raise ProtocolError("events must be processed in timestamp order")

        if event.kind.startswith("input."):
            if any(
                value is not None
                for value in (event.response_id, event.sequence, event.payload)
            ):
                raise ProtocolError("input events cannot carry response fields")
            return

        if not isinstance(event.response_id, str) or not event.response_id.strip():
            raise ProtocolError("response events require response_id")

        if event.kind == "response.audio.delta":
            if (
                isinstance(event.sequence, bool)
                or not isinstance(event.sequence, int)
                or event.sequence < 0
            ):
                raise ProtocolError("audio delta requires a non-negative sequence")
            if not isinstance(event.payload, str) or not event.payload:
                raise ProtocolError("audio delta requires a non-empty payload")
        elif event.sequence is not None or event.payload is not None:
            raise ProtocolError("only audio delta may carry sequence and payload")

    def _dispatch(
        self, event: RealtimeEvent
    ) -> tuple[tuple[ControlAction, ...], str, str]:
        handlers = {
            "input.speech_started": self._on_speech_started,
            "input.committed": self._on_input_committed,
            "response.started": self._on_response_started,
            "response.audio.delta": self._on_audio_delta,
            "response.completed": self._on_response_completed,
            "response.cancelled": self._on_response_cancelled,
        }
        return handlers[event.kind](event)

    def _on_speech_started(
        self, event: RealtimeEvent
    ) -> tuple[tuple[ControlAction, ...], str, str]:
        if event.turn_id in self.committed_at or event.turn_id == self.speech_turn_id:
            raise ProtocolError(f"turn already started: {event.turn_id}")

        actions: tuple[ControlAction, ...] = ()
        reason = "user_started_speaking"
        if self.active_response_id is not None:
            interrupted_response = self.active_response_id
            self.cancelled_response_ids.add(interrupted_response)
            self.cancel_requested_at[interrupted_response] = event.at
            actions = (
                ControlAction("response.cancel", interrupted_response),
                ControlAction("playback.clear", interrupted_response),
            )
            reason = "barge_in"

        # New speech supersedes a response that has not started yet as well as a
        # response that has just been cancelled.
        self.speech_turn_id = event.turn_id
        self.pending_turn_id = None
        self.active_turn_id = None
        self.active_response_id = None
        self.state = "listening"
        return actions, "accepted", reason

    def _on_input_committed(
        self, event: RealtimeEvent
    ) -> tuple[tuple[ControlAction, ...], str, str]:
        if self.speech_turn_id != event.turn_id:
            raise ProtocolError("input must start before it can be committed")

        self.committed_at[event.turn_id] = event.at
        self.pending_turn_id = event.turn_id
        self.speech_turn_id = None
        self.state = "waiting_response"
        return (), "accepted", "input_ready_for_agent"

    def _on_response_started(
        self, event: RealtimeEvent
    ) -> tuple[tuple[ControlAction, ...], str, str]:
        response_id = event.response_id
        assert response_id is not None
        if self.state != "waiting_response" or self.pending_turn_id != event.turn_id:
            raise ProtocolError("response can start only for the committed pending turn")
        if response_id in self.known_response_ids:
            raise ProtocolError(f"response_id already used: {response_id}")

        self.known_response_ids.add(response_id)
        self.next_sequence[response_id] = 0
        self.active_turn_id = event.turn_id
        self.active_response_id = response_id
        self.pending_turn_id = None
        self.state = "responding"
        return (), "accepted", "response_became_active"

    def _on_audio_delta(
        self, event: RealtimeEvent
    ) -> tuple[tuple[ControlAction, ...], str, str]:
        response_id = event.response_id
        assert response_id is not None
        assert event.sequence is not None
        assert event.payload is not None

        if response_id in self.cancelled_response_ids:
            return (), "ignored", "cancelled_response"
        if response_id != self.active_response_id:
            return (), "ignored", "stale_or_unknown_response"
        if event.turn_id != self.active_turn_id:
            raise ProtocolError("active response belongs to another turn")

        expected = self.next_sequence[response_id]
        if event.sequence < expected:
            return (), "ignored", "duplicate_audio_sequence"
        if event.sequence > expected:
            raise ProtocolError(
                f"audio sequence gap: expected {expected}, got {event.sequence}"
            )

        self.next_sequence[response_id] = expected + 1
        self.first_audio_at.setdefault(event.turn_id, event.at)
        self.delivered_audio.append(
            {
                "turn_id": event.turn_id,
                "response_id": response_id,
                "sequence": event.sequence,
                "payload": event.payload,
                "at": event.at,
            }
        )
        action = ControlAction("audio.deliver", response_id, event.payload)
        return (action,), "accepted", "audio_delivered"

    def _on_response_completed(
        self, event: RealtimeEvent
    ) -> tuple[tuple[ControlAction, ...], str, str]:
        response_id = event.response_id
        assert response_id is not None
        if response_id in self.cancelled_response_ids:
            return (), "ignored", "cancelled_response"
        if response_id != self.active_response_id:
            return (), "ignored", "stale_or_unknown_response"
        if event.turn_id != self.active_turn_id:
            raise ProtocolError("active response belongs to another turn")

        self.active_turn_id = None
        self.active_response_id = None
        self.state = "listening"
        return (), "accepted", "response_finished"

    def _on_response_cancelled(
        self, event: RealtimeEvent
    ) -> tuple[tuple[ControlAction, ...], str, str]:
        response_id = event.response_id
        assert response_id is not None
        if response_id not in self.cancelled_response_ids:
            return (), "ignored", "unexpected_cancel_ack"
        if response_id in self.cancel_ack_at:
            return (), "ignored", "duplicate_cancel_ack"

        self.cancel_ack_at[response_id] = event.at
        return (), "accepted", "cancel_acknowledged"

    def _record(
        self,
        event: RealtimeEvent,
        decision: str,
        reason: str,
        actions: tuple[ControlAction, ...],
    ) -> None:
        self.trace.append(
            {
                "kind": event.kind,
                "at": event.at,
                "turn_id": event.turn_id,
                "response_id": event.response_id,
                "sequence": event.sequence,
                "decision": decision,
                "reason": reason,
                "actions": [action.kind for action in actions],
            }
        )

    def time_to_first_audio(self, turn_id: str) -> float | None:
        """Seconds from committed user input to the first delivered audio chunk."""
        if turn_id not in self.committed_at or turn_id not in self.first_audio_at:
            return None
        return round(self.first_audio_at[turn_id] - self.committed_at[turn_id], 6)

    def cancellation_latency(self, response_id: str) -> float | None:
        """Seconds from local cancel request to provider cancellation acknowledgement."""
        if (
            response_id not in self.cancel_requested_at
            or response_id not in self.cancel_ack_at
        ):
            return None
        return round(
            self.cancel_ack_at[response_id]
            - self.cancel_requested_at[response_id],
            6,
        )


def evaluate_realtime_run(
    controller: RealtimeTurnController,
    *,
    turn_id: str,
    response_id: str,
    max_ttfa: float,
    max_cancel_latency: float,
) -> dict[str, object]:
    """Apply the lesson 7.5 idea: explicit checks and evidence, not one vague score."""
    if max_ttfa <= 0 or max_cancel_latency <= 0:
        raise ValueError("latency limits must be positive")

    ttfa = controller.time_to_first_audio(turn_id)
    cancel_latency = controller.cancellation_latency(response_id)
    cancel_required = response_id in controller.cancel_requested_at
    cancel_at = controller.cancel_requested_at.get(response_id)
    late_audio_delivered = any(
        item["response_id"] == response_id
        and cancel_at is not None
        and item["at"] > cancel_at
        for item in controller.delivered_audio
    )

    checks = {
        "input_committed": turn_id in controller.committed_at,
        "first_audio_observed": ttfa is not None,
        "ttfa_within_slo": ttfa is not None and ttfa <= max_ttfa,
        "cancel_acknowledged": not cancel_required or cancel_latency is not None,
        "cancel_latency_within_slo": (
            not cancel_required
            or (cancel_latency is not None and cancel_latency <= max_cancel_latency)
        ),
        "no_audio_delivered_after_cancel": not late_audio_delivered,
    }
    return {
        "turn_id": turn_id,
        "response_id": response_id,
        "metrics": {
            "ttfa": ttfa,
            "cancel_latency": cancel_latency,
        },
        "checks": checks,
        "decision": "accept" if all(checks.values()) else "reject",
    }


def _demo() -> None:
    controller = RealtimeTurnController()
    events = [
        RealtimeEvent("input.speech_started", 0.00, "turn-1"),
        RealtimeEvent("input.committed", 0.40, "turn-1"),
        RealtimeEvent("response.started", 0.55, "turn-1", "response-1"),
        RealtimeEvent(
            "response.audio.delta", 0.62, "turn-1", "response-1", 0, "Здравствуйте"
        ),
        RealtimeEvent("input.speech_started", 0.90, "turn-2"),
        RealtimeEvent(
            "response.audio.delta", 0.94, "turn-1", "response-1", 1, "!"
        ),
        RealtimeEvent("response.cancelled", 1.00, "turn-1", "response-1"),
    ]
    for event in events:
        actions = controller.process(event)
        if actions:
            print(event.kind, "->", [action.kind for action in actions])

    report = evaluate_realtime_run(
        controller,
        turn_id="turn-1",
        response_id="response-1",
        max_ttfa=0.30,
        max_cancel_latency=0.15,
    )
    print("delivered:", [item["payload"] for item in controller.delivered_audio])
    print("report:", report)


if __name__ == "__main__":
    _demo()
