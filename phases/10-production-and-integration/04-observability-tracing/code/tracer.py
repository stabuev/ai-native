"""A correlation-aware, metadata-only tracer for lesson 10.4.

One ``Tracer`` instance represents one request and one trace.  It connects the
rollout-scoped request envelope from 10.1 with the run-manifest fingerprint from
10.3, assigns unique span IDs, records safe error classes, and diagnoses bottlenecks
using exclusive rather than inclusive duration.  Raw prompts, responses, tool
arguments, results, and exception messages are deliberately outside the contract.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from math import isfinite
import re
import secrets
import time


ALLOWED_OPERATIONS = {
    "invoke_agent",
    "plan",
    "retrieval",
    "chat",
    "execute_tool",
}

SAFE_ATTRIBUTE_KEYS = {
    "gen_ai.agent.name",
    "gen_ai.agent.version",
    "gen_ai.provider.name",
    "gen_ai.request.model",
    "gen_ai.tool.name",
    "gen_ai.tool.type",
    "gen_ai.usage.input_tokens",
    "gen_ai.usage.output_tokens",
    "retrieval.top_k",
    "retry.count",
    "result.status",
    "usage_status",
}

FORBIDDEN_CONTENT_KEYS = {
    "prompt",
    "response",
    "input",
    "output",
    "content",
    "message",
    "messages",
    "arguments",
    "result",
    "error",
    "error_message",
    "exception",
    "exception_message",
    "gen_ai.input.messages",
    "gen_ai.output.messages",
    "gen_ai.system_instructions",
    "gen_ai.tool.call.arguments",
    "gen_ai.tool.call.result",
    "gen_ai.prompt.variable",
}

NON_NEGATIVE_INTEGER_ATTRIBUTES = {
    "gen_ai.usage.input_tokens",
    "gen_ai.usage.output_tokens",
    "retry.count",
}
POSITIVE_INTEGER_ATTRIBUTES = {"retrieval.top_k"}
HEX_16 = re.compile(r"^[0-9a-f]{16}$")
HEX_32 = re.compile(r"^[0-9a-f]{32}$")


def _non_empty_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _validate_attributes(attributes):
    if attributes is None:
        return {}
    if not isinstance(attributes, dict):
        raise ValueError("attributes must be a dict or None")

    keys = {str(key) for key in attributes}
    forbidden = keys & FORBIDDEN_CONTENT_KEYS
    forbidden_prefixes = {
        key for key in keys if key.startswith("gen_ai.prompt.variable.")
    }
    if forbidden or forbidden_prefixes:
        rejected = sorted(forbidden | forbidden_prefixes)
        raise ValueError(f"raw content attributes are forbidden: {rejected}")

    unknown = keys - SAFE_ATTRIBUTE_KEYS
    if unknown:
        raise ValueError(f"attributes are not in the safe allowlist: {sorted(unknown)}")

    safe = {}
    for key, value in attributes.items():
        if not isinstance(value, (str, int, float, bool)) or value is None:
            raise ValueError(f"{key} must be a non-null scalar")
        if isinstance(value, str) and not value.strip():
            raise ValueError(f"{key} must be non-empty")
        if isinstance(value, float) and not isfinite(value):
            raise ValueError(f"{key} must be finite")
        if key in NON_NEGATIVE_INTEGER_ATTRIBUTES and (
            not isinstance(value, int) or isinstance(value, bool) or value < 0
        ):
            raise ValueError(f"{key} must be a non-negative integer")
        if key in POSITIVE_INTEGER_ATTRIBUTES and (
            not isinstance(value, int) or isinstance(value, bool) or value <= 0
        ):
            raise ValueError(f"{key} must be a positive integer")
        safe[key] = value.strip() if isinstance(value, str) else value
    return safe


class Tracer:
    """Collect one causally linked, metadata-only trace for one request."""

    def __init__(
        self,
        *,
        request_id,
        feature,
        task_class,
        rollout_segment,
        rollout_id,
        manifest_fingerprint,
        clock=None,
        id_factory=None,
    ):
        self.request_id = _non_empty_text(request_id, "request_id")
        self.feature = _non_empty_text(feature, "feature")
        self.task_class = _non_empty_text(task_class, "task_class")
        self.rollout_segment = _non_empty_text(
            rollout_segment, "rollout_segment"
        )
        self.rollout_id = _non_empty_text(rollout_id, "rollout_id")
        fingerprint = _non_empty_text(
            manifest_fingerprint, "manifest_fingerprint"
        )
        if not HEX_16.fullmatch(fingerprint):
            raise ValueError("manifest_fingerprint must be 16 lowercase hex characters")
        self.manifest_fingerprint = fingerprint
        self._clock = clock or time.perf_counter
        if not callable(self._clock):
            raise ValueError("clock must be callable")
        self._id_factory = id_factory or secrets.token_hex
        if not callable(self._id_factory):
            raise ValueError("id_factory must be callable")

        self.trace_id = self._new_id(16, "trace_id", HEX_32)
        self.spans = []
        self._span_ids = set()
        self._root_span_id = None
        # An immutable tuple is essential: every asyncio task gets its own context.
        self._active = ContextVar(f"trace_stack_{id(self)}", default=())

    def _new_id(self, nbytes, field, pattern):
        value = self._id_factory(nbytes)
        if not isinstance(value, str) or not pattern.fullmatch(value):
            expected = 32 if field == "trace_id" else 16
            raise ValueError(f"{field} must be {expected} lowercase hex characters")
        return value

    def _new_span_id(self):
        value = self._new_id(8, "span_id", HEX_16)
        if value in self._span_ids:
            raise ValueError("span_id must be unique inside a trace")
        self._span_ids.add(value)
        return value

    @staticmethod
    def _span_name(operation, attributes):
        suffix_key = {
            "invoke_agent": "gen_ai.agent.name",
            "plan": "gen_ai.agent.name",
            "chat": "gen_ai.request.model",
            "execute_tool": "gen_ai.tool.name",
        }.get(operation)
        suffix = attributes.get(suffix_key) if suffix_key else None
        return f"{operation} {suffix}" if suffix else operation

    @contextmanager
    def span(self, operation, *, attributes=None):
        """Record one operation and keep causal context across nested/async work."""
        if operation not in ALLOWED_OPERATIONS:
            raise ValueError(f"unsupported operation: {operation!r}")
        safe_attributes = _validate_attributes(attributes)
        stack = self._active.get()
        parent = stack[-1] if stack else None
        if parent is None and self._root_span_id is not None:
            raise RuntimeError("one Tracer instance may contain only one root span")

        span_id = self._new_span_id()
        record = {
            "trace_id": self.trace_id,
            "span_id": span_id,
            "parent_span_id": parent["span_id"] if parent else None,
            "request_id": self.request_id,
            "feature": self.feature,
            "task_class": self.task_class,
            "rollout_segment": self.rollout_segment,
            "rollout_id": self.rollout_id,
            "manifest_fingerprint": self.manifest_fingerprint,
            "name": self._span_name(operation, safe_attributes),
            "operation": operation,
            "attributes": safe_attributes,
            "status": "running",
            "error_type": None,
            "start": self._clock(),
        }
        if parent is None:
            self._root_span_id = span_id
        self.spans.append(record)
        token = self._active.set(stack + (record,))

        try:
            yield record
        except BaseException as error:
            record["status"] = "error"
            record["error_type"] = type(error).__name__
            raise
        else:
            record["status"] = "ok"
        finally:
            record["end"] = self._clock()
            record["duration"] = record["end"] - record["start"]
            self._active.reset(token)

    def _finished_root(self):
        for span in self.spans:
            if span["parent_span_id"] is None and "duration" in span:
                return span
        return None

    def total_duration(self):
        """Return the root envelope duration, not the sum of nested spans."""
        root = self._finished_root()
        return root["duration"] if root else None

    def exclusive_duration(self, span):
        """Return time in ``span`` not covered by any direct child interval."""
        if span not in self.spans or "duration" not in span:
            raise ValueError("span must be a finished record from this tracer")
        intervals = sorted(
            (child["start"], child["end"])
            for child in self.spans
            if child["parent_span_id"] == span["span_id"] and "end" in child
        )
        covered = 0.0
        current_start = current_end = None
        for start, end in intervals:
            start = max(start, span["start"])
            end = min(end, span["end"])
            if end <= start:
                continue
            if current_end is None or start > current_end:
                if current_end is not None:
                    covered += current_end - current_start
                current_start, current_end = start, end
            else:
                current_end = max(current_end, end)
        if current_end is not None:
            covered += current_end - current_start
        return max(0.0, span["duration"] - covered)

    def bottleneck(self):
        """Return the non-root finished span with the largest exclusive duration."""
        candidates = [
            span
            for span in self.spans
            if span["parent_span_id"] is not None and "duration" in span
        ]
        return (
            max(candidates, key=self.exclusive_duration) if candidates else None
        )

    def report(self):
        """Return a small diagnosis that can be joined with 10.1-10.3 evidence."""
        failed = [span for span in self.spans if span["status"] == "error"]
        bottleneck = self.bottleneck()
        root = self._finished_root()
        return {
            "request_id": self.request_id,
            "trace_id": self.trace_id,
            "feature": self.feature,
            "task_class": self.task_class,
            "rollout_segment": self.rollout_segment,
            "rollout_id": self.rollout_id,
            "manifest_fingerprint": self.manifest_fingerprint,
            "root_status": root["status"] if root else "running",
            "has_failed_spans": bool(failed),
            "duration": root["duration"] if root else None,
            "bottleneck": (
                {
                    "span_id": bottleneck["span_id"],
                    "name": bottleneck["name"],
                    "exclusive_duration": self.exclusive_duration(bottleneck),
                }
                if bottleneck
                else None
            ),
            "failed_spans": [
                {
                    "span_id": span["span_id"],
                    "name": span["name"],
                    "error_type": span["error_type"],
                }
                for span in failed
            ],
        }


if __name__ == "__main__":
    tracer = Tracer(
        request_id="req-104-demo",
        feature="ticket_triage",
        task_class="support_ticket",
        rollout_segment="internal_support_pilot",
        rollout_id="ticket-triage-r1",
        manifest_fingerprint="a1b2c3d4e5f60718",
    )
    with tracer.span(
        "invoke_agent",
        attributes={"gen_ai.agent.name": "ticket_triage"},
    ):
        with tracer.span("retrieval", attributes={"retrieval.top_k": 3}):
            time.sleep(0.01)
        with tracer.span(
            "chat",
            attributes={
                "gen_ai.provider.name": "example_provider",
                "gen_ai.request.model": "example-model-v1",
            },
        ):
            time.sleep(0.02)
    print(tracer.report())
