import pytest

from streaming_loop import (
    ProtocolError,
    RealtimeEvent,
    RealtimeTurnController,
    evaluate_realtime_run,
)


def begin_response(
    controller,
    *,
    turn_id="turn-1",
    response_id="response-1",
    start_at=0.0,
):
    controller.process(RealtimeEvent("input.speech_started", start_at, turn_id))
    controller.process(RealtimeEvent("input.committed", start_at + 0.20, turn_id))
    controller.process(
        RealtimeEvent(
            "response.started",
            start_at + 0.30,
            turn_id,
            response_id,
        )
    )


def test_completed_turn_delivers_ordered_audio_and_returns_to_listening():
    controller = RealtimeTurnController()
    begin_response(controller)

    first_actions = controller.process(
        RealtimeEvent(
            "response.audio.delta",
            0.45,
            "turn-1",
            "response-1",
            0,
            "hello",
        )
    )
    controller.process(
        RealtimeEvent(
            "response.audio.delta",
            0.50,
            "turn-1",
            "response-1",
            1,
            " world",
        )
    )
    controller.process(
        RealtimeEvent("response.completed", 0.60, "turn-1", "response-1")
    )

    assert [action.kind for action in first_actions] == ["audio.deliver"]
    assert [item["payload"] for item in controller.delivered_audio] == [
        "hello",
        " world",
    ]
    assert controller.time_to_first_audio("turn-1") == pytest.approx(0.25)
    assert controller.state == "listening"
    assert controller.active_response_id is None


def test_barge_in_cancels_provider_response_and_clears_local_playback():
    controller = RealtimeTurnController()
    begin_response(controller)
    controller.process(
        RealtimeEvent(
            "response.audio.delta",
            0.40,
            "turn-1",
            "response-1",
            0,
            "long answer",
        )
    )

    actions = controller.process(
        RealtimeEvent("input.speech_started", 0.50, "turn-2")
    )

    assert [action.kind for action in actions] == [
        "response.cancel",
        "playback.clear",
    ]
    assert controller.cancel_requested_at["response-1"] == 0.50
    assert controller.active_response_id is None
    assert controller.speech_turn_id == "turn-2"
    assert controller.state == "listening"


def test_audio_arriving_after_cancel_is_ignored_not_played():
    controller = RealtimeTurnController()
    begin_response(controller)
    controller.process(
        RealtimeEvent(
            "response.audio.delta", 0.40, "turn-1", "response-1", 0, "heard"
        )
    )
    controller.process(RealtimeEvent("input.speech_started", 0.50, "turn-2"))

    actions = controller.process(
        RealtimeEvent(
            "response.audio.delta", 0.55, "turn-1", "response-1", 1, "too late"
        )
    )

    assert actions == ()
    assert [item["payload"] for item in controller.delivered_audio] == ["heard"]
    assert controller.trace[-1]["decision"] == "ignored"
    assert controller.trace[-1]["reason"] == "cancelled_response"


def test_cancel_acknowledgement_latency_has_explicit_start_and_end_events():
    controller = RealtimeTurnController()
    begin_response(controller)
    controller.process(RealtimeEvent("input.speech_started", 0.50, "turn-2"))
    controller.process(
        RealtimeEvent("response.cancelled", 0.62, "turn-1", "response-1")
    )

    assert controller.cancellation_latency("response-1") == pytest.approx(0.12)


def test_new_turn_can_continue_after_barge_in():
    controller = RealtimeTurnController()
    begin_response(controller)
    controller.process(RealtimeEvent("input.speech_started", 0.50, "turn-2"))
    controller.process(
        RealtimeEvent("response.cancelled", 0.58, "turn-1", "response-1")
    )
    controller.process(RealtimeEvent("input.committed", 0.70, "turn-2"))
    controller.process(
        RealtimeEvent("response.started", 0.80, "turn-2", "response-2")
    )
    controller.process(
        RealtimeEvent(
            "response.audio.delta", 0.90, "turn-2", "response-2", 0, "new answer"
        )
    )
    controller.process(
        RealtimeEvent("response.completed", 1.00, "turn-2", "response-2")
    )

    assert [item["payload"] for item in controller.delivered_audio] == ["new answer"]
    assert controller.state == "listening"


def test_response_cannot_start_before_user_input_is_committed():
    controller = RealtimeTurnController()

    with pytest.raises(ProtocolError, match="committed pending turn"):
        controller.process(
            RealtimeEvent("response.started", 0.10, "turn-1", "response-1")
        )

    assert controller.trace[-1]["decision"] == "rejected"
    assert controller.state == "listening"


def test_audio_sequence_gap_is_rejected_before_delivery():
    controller = RealtimeTurnController()
    begin_response(controller)

    with pytest.raises(ProtocolError, match="expected 0, got 1"):
        controller.process(
            RealtimeEvent(
                "response.audio.delta",
                0.40,
                "turn-1",
                "response-1",
                1,
                "gap",
            )
        )

    assert controller.delivered_audio == []


def test_duplicate_audio_sequence_is_ignored():
    controller = RealtimeTurnController()
    begin_response(controller)
    event = RealtimeEvent(
        "response.audio.delta", 0.40, "turn-1", "response-1", 0, "once"
    )
    controller.process(event)

    actions = controller.process(
        RealtimeEvent(
            "response.audio.delta", 0.41, "turn-1", "response-1", 0, "duplicate"
        )
    )

    assert actions == ()
    assert [item["payload"] for item in controller.delivered_audio] == ["once"]
    assert controller.trace[-1]["reason"] == "duplicate_audio_sequence"


def test_audio_from_unknown_response_is_ignored():
    controller = RealtimeTurnController()
    begin_response(controller)

    actions = controller.process(
        RealtimeEvent(
            "response.audio.delta", 0.40, "turn-1", "stale-response", 0, "noise"
        )
    )

    assert actions == ()
    assert controller.delivered_audio == []
    assert controller.trace[-1]["reason"] == "stale_or_unknown_response"


def test_events_with_older_timestamp_are_rejected():
    controller = RealtimeTurnController()
    controller.process(RealtimeEvent("input.speech_started", 1.00, "turn-1"))

    with pytest.raises(ProtocolError, match="timestamp order"):
        controller.process(RealtimeEvent("input.committed", 0.90, "turn-1"))

    assert controller.pending_turn_id is None


def test_eval_report_uses_trace_metrics_and_explicit_checks():
    controller = RealtimeTurnController()
    begin_response(controller)
    controller.process(
        RealtimeEvent(
            "response.audio.delta", 0.40, "turn-1", "response-1", 0, "heard"
        )
    )
    controller.process(RealtimeEvent("input.speech_started", 0.50, "turn-2"))
    controller.process(
        RealtimeEvent(
            "response.audio.delta", 0.55, "turn-1", "response-1", 1, "ignored"
        )
    )
    controller.process(
        RealtimeEvent("response.cancelled", 0.60, "turn-1", "response-1")
    )

    report = evaluate_realtime_run(
        controller,
        turn_id="turn-1",
        response_id="response-1",
        max_ttfa=0.25,
        max_cancel_latency=0.15,
    )

    assert report["metrics"] == {"ttfa": 0.2, "cancel_latency": 0.1}
    assert report["checks"]["no_audio_delivered_after_cancel"] is True
    assert report["decision"] == "accept"


def test_eval_report_rejects_slow_first_audio():
    controller = RealtimeTurnController()
    begin_response(controller)
    controller.process(
        RealtimeEvent(
            "response.audio.delta", 0.80, "turn-1", "response-1", 0, "late"
        )
    )

    report = evaluate_realtime_run(
        controller,
        turn_id="turn-1",
        response_id="response-1",
        max_ttfa=0.30,
        max_cancel_latency=0.15,
    )

    assert report["checks"]["ttfa_within_slo"] is False
    assert report["decision"] == "reject"
