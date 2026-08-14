import asyncio

import pytest

from tracer import Tracer


TRACE_ID = "a" * 32
FINGERPRINT = "b" * 16


def _fake_clock(values):
    iterator = iter(values)
    return lambda: next(iterator)


def _fake_ids(*span_ids):
    iterator = iter((TRACE_ID, *span_ids))
    return lambda _nbytes: next(iterator)


def _tracer(clock_values, *span_ids):
    return Tracer(
        request_id="req-104",
        feature="ticket_triage",
        task_class="support_ticket",
        rollout_segment="internal_support_pilot",
        rollout_id="ticket-triage-r1",
        manifest_fingerprint=FINGERPRINT,
        clock=_fake_clock(clock_values),
        id_factory=_fake_ids(*span_ids),
    )


def test_nested_spans_use_ids_and_keep_correlation():
    tracer = _tracer([0, 1, 3, 5], "1" * 16, "2" * 16)
    with tracer.span(
        "invoke_agent",
        attributes={"gen_ai.agent.name": "support"},
    ) as root:
        with tracer.span("retrieval", attributes={"retrieval.top_k": 3}) as child:
            pass

    assert child["parent_span_id"] == root["span_id"]
    assert child["trace_id"] == root["trace_id"] == TRACE_ID
    assert {span["request_id"] for span in tracer.spans} == {"req-104"}
    assert {span["rollout_segment"] for span in tracer.spans} == {
        "internal_support_pilot"
    }
    assert {span["rollout_id"] for span in tracer.spans} == {"ticket-triage-r1"}
    assert {span["manifest_fingerprint"] for span in tracer.spans} == {FINGERPRINT}


def test_duplicate_names_remain_distinct():
    tracer = _tracer(
        [0, 1, 2, 2, 3, 4],
        "1" * 16,
        "2" * 16,
        "3" * 16,
    )
    attrs = {"gen_ai.tool.name": "search_kb"}
    with tracer.span("invoke_agent") as root:
        with tracer.span("execute_tool", attributes=attrs):
            pass
        with tracer.span("execute_tool", attributes=attrs):
            pass

    tools = [span for span in tracer.spans if span["operation"] == "execute_tool"]
    assert tools[0]["name"] == tools[1]["name"] == "execute_tool search_kb"
    assert tools[0]["span_id"] != tools[1]["span_id"]
    assert {span["parent_span_id"] for span in tools} == {root["span_id"]}


def test_bottleneck_uses_exclusive_time_and_skips_root():
    tracer = _tracer(
        [0, 1, 3, 3, 8, 9],
        "1" * 16,
        "2" * 16,
        "3" * 16,
    )
    with tracer.span("invoke_agent") as root:
        with tracer.span("retrieval") as retrieval:
            pass
        with tracer.span(
            "chat", attributes={"gen_ai.request.model": "model-v1"}
        ) as chat:
            pass

    assert tracer.exclusive_duration(root) == 2
    assert tracer.exclusive_duration(retrieval) == 2
    assert tracer.exclusive_duration(chat) == 5
    assert tracer.bottleneck()["span_id"] == chat["span_id"]


def test_total_duration_is_root_envelope():
    tracer = _tracer([0, 1, 4, 6], "1" * 16, "2" * 16)
    with tracer.span("invoke_agent"):
        with tracer.span("chat"):
            pass
    assert tracer.total_duration() == 6


def test_error_is_safe_and_context_recovers():
    tracer = _tracer(
        [0, 1, 3, 3, 4, 5],
        "1" * 16,
        "2" * 16,
        "3" * 16,
    )
    with tracer.span("invoke_agent") as root:
        try:
            with tracer.span(
                "execute_tool", attributes={"gen_ai.tool.name": "billing"}
            ) as failed:
                raise TimeoutError("customer secret must not enter the trace")
        except TimeoutError:
            pass
        with tracer.span("chat") as recovered:
            pass

    assert failed["status"] == "error"
    assert failed["error_type"] == "TimeoutError"
    assert recovered["parent_span_id"] == root["span_id"]
    assert "customer secret" not in repr(tracer.spans)


def test_cancellation_closes_span_as_error():
    tracer = _tracer([0, 2], "1" * 16)
    with pytest.raises(asyncio.CancelledError):
        with tracer.span("invoke_agent") as root:
            raise asyncio.CancelledError
    assert root["status"] == "error"
    assert root["error_type"] == "CancelledError"
    assert root["duration"] == 2


@pytest.mark.parametrize(
    "key",
    [
        "prompt",
        "gen_ai.input.messages",
        "gen_ai.tool.call.arguments",
        "gen_ai.prompt.variable.customer_name",
    ],
)
def test_forbidden_content_attributes_rejected(key):
    tracer = _tracer([], "1" * 16)
    with pytest.raises(ValueError, match="raw content"):
        with tracer.span("chat", attributes={key: "secret"}):
            pass
    assert tracer.spans == []


def test_unknown_attribute_rejected():
    tracer = _tracer([], "1" * 16)
    with pytest.raises(ValueError, match="safe allowlist"):
        with tracer.span("chat", attributes={"customer_id": "42"}):
            pass


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("gen_ai.usage.input_tokens", -1, "non-negative integer"),
        ("retrieval.top_k", 0, "positive integer"),
    ],
)
def test_attribute_contract_validates_counts(key, value, message):
    tracer = _tracer([], "1" * 16)
    with pytest.raises(ValueError, match=message):
        with tracer.span("chat", attributes={key: value}):
            pass


@pytest.mark.parametrize(
    ("request_id", "fingerprint"),
    [
        ("", FINGERPRINT),
        ("req-1", "not-a-fingerprint"),
        ("req-1", "B" * 16),
    ],
)
def test_invalid_correlation_contract_rejected(request_id, fingerprint):
    with pytest.raises(ValueError):
        Tracer(
            request_id=request_id,
            feature="ticket_triage",
            task_class="support_ticket",
            rollout_segment="internal_support_pilot",
            rollout_id="ticket-triage-r1",
            manifest_fingerprint=fingerprint,
        )


@pytest.mark.parametrize(
    "field", ["feature", "task_class", "rollout_segment", "rollout_id"]
)
def test_rollout_scope_is_required(field):
    values = {
        "request_id": "req-1",
        "feature": "ticket_triage",
        "task_class": "support_ticket",
        "rollout_segment": "internal_support_pilot",
        "rollout_id": "ticket-triage-r1",
        "manifest_fingerprint": FINGERPRINT,
    }
    values[field] = " "

    with pytest.raises(ValueError, match=field):
        Tracer(**values)


def test_second_root_rejected():
    tracer = _tracer([0, 1], "1" * 16, "2" * 16)
    with tracer.span("invoke_agent"):
        pass
    with pytest.raises(RuntimeError, match="one root"):
        with tracer.span("chat"):
            pass


def test_context_isolated_for_concurrent_tasks():
    async def scenario():
        tracer = Tracer(
            request_id="req-async",
            feature="ticket_triage",
            task_class="support_ticket",
            rollout_segment="internal_support_pilot",
            rollout_id="ticket-triage-r1",
            manifest_fingerprint=FINGERPRINT,
        )
        first_started = asyncio.Event()
        second_started = asyncio.Event()
        release = asyncio.Event()

        async def worker(tool_name, started):
            with tracer.span(
                "execute_tool",
                attributes={"gen_ai.tool.name": tool_name},
            ):
                started.set()
                await release.wait()

        with tracer.span("invoke_agent") as root:
            first = asyncio.create_task(worker("search_a", first_started))
            second = asyncio.create_task(worker("search_b", second_started))
            await first_started.wait()
            await second_started.wait()
            release.set()
            await asyncio.gather(first, second)
        return tracer, root

    tracer, root = asyncio.run(scenario())
    tools = [span for span in tracer.spans if span["operation"] == "execute_tool"]
    assert len(tools) == 2
    assert {span["parent_span_id"] for span in tools} == {root["span_id"]}


def test_report_localizes_error_and_bottleneck():
    tracer = _tracer(
        [0, 1, 4, 4, 9, 10],
        "1" * 16,
        "2" * 16,
        "3" * 16,
    )
    with tracer.span("invoke_agent"):
        try:
            with tracer.span(
                "execute_tool", attributes={"gen_ai.tool.name": "search"}
            ):
                raise ConnectionError("raw details")
        except ConnectionError:
            pass
        with tracer.span(
            "chat", attributes={"gen_ai.request.model": "model-v1"}
        ):
            pass

    report = tracer.report()
    assert report["root_status"] == "ok"
    assert report["has_failed_spans"] is True
    assert "status" not in report
    assert report["bottleneck"]["name"] == "chat model-v1"
    assert report["failed_spans"] == [
        {
            "span_id": "2" * 16,
            "name": "execute_tool search",
            "error_type": "ConnectionError",
        }
    ]
