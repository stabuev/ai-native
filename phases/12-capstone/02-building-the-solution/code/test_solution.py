import json

from solution import (
    ApprovalDecision,
    BuildContract,
    EffectNotApplied,
    ProcessRunner,
    Request,
    StepResult,
)


def make_contract(**overrides):
    values = {
        "contract_id": "capstone-spec-v1",
        "allowed_task_types": frozenset({"support_draft"}),
        "allowed_destinations": frozenset({"preview", "send"}),
        "approval_destinations": frozenset(),
        "max_cost_usd": 0.01,
    }
    values.update(overrides)
    return BuildContract(**values)


def step(output="draft", cost=0.002):
    return StepResult(output=output, cost_usd=cost, usage_units=12, duration_ms=40)


def test_happy_path_crosses_contract_processor_effect_and_events():
    delivered = []
    runner = ProcessRunner(
        make_contract(),
        processor=lambda request: step(output=f"draft:{request.request_id}"),
        effect=lambda request, output: delivered.append((request.request_id, output)),
    )

    result = runner.run(Request("req-1", "support_draft", "safe fixture", "preview"))

    assert result.status == "success"
    assert result.output == "draft:req-1"
    assert delivered == [("req-1", "draft:req-1")]
    assert [(event["stage"], event["status"]) for event in result.events] == [
        ("run", "received"),
        ("contract", "allowed"),
        ("process", "completed"),
        ("budget", "allowed"),
        ("effect", "completed"),
        ("run", "completed"),
    ]


def test_disallowed_destination_blocks_before_processor_or_effect():
    called = []
    runner = ProcessRunner(
        make_contract(),
        processor=lambda request: called.append("processor"),
        effect=lambda request, output: called.append("effect"),
    )

    result = runner.run(Request("req-2", "support_draft", "safe fixture", "public_web"))

    assert result.status == "blocked"
    assert result.reason == "destination_not_allowed"
    assert called == []


def test_approval_pauses_exact_output_and_resume_does_not_reprocess():
    processor_calls = []
    delivered = []

    def processor(request):
        processor_calls.append(request.request_id)
        return step(output="reviewed draft")

    runner = ProcessRunner(
        make_contract(approval_destinations=frozenset({"send"})),
        processor=processor,
        effect=lambda request, output: delivered.append(output),
    )

    pending = runner.run(Request("req-3", "support_draft", "safe fixture", "send"))
    decision = ApprovalDecision(
        request_id="req-3",
        output_digest=pending.checkpoint.output_digest,
        approved=True,
        reviewer="operator-1",
    )
    completed = runner.resume(pending.checkpoint, decision)

    assert pending.status == "needs_approval"
    assert delivered == ["reviewed draft"]
    assert processor_calls == ["req-3"]
    assert completed.status == "success"


def test_approval_for_another_output_is_blocked_without_effect():
    delivered = []
    runner = ProcessRunner(
        make_contract(approval_destinations=frozenset({"send"})),
        processor=lambda request: step(output="exact draft"),
        effect=lambda request, output: delivered.append(output),
    )

    pending = runner.run(Request("req-bound", "support_draft", "safe fixture", "send"))
    wrong_decision = ApprovalDecision(
        request_id="req-bound",
        output_digest="digest-for-another-output",
        approved=True,
        reviewer="operator-1",
    )
    result = runner.resume(pending.checkpoint, wrong_decision)

    assert result.status == "blocked"
    assert result.reason == "approval_output_mismatch"
    assert delivered == []


def test_rejected_approval_uses_fallback_without_effect():
    delivered = []
    runner = ProcessRunner(
        make_contract(approval_destinations=frozenset({"send"})),
        processor=lambda request: step(),
        effect=lambda request, output: delivered.append(output),
        fallback=lambda request, reason: f"manual:{reason}",
    )

    pending = runner.run(Request("req-4", "support_draft", "safe fixture", "send"))
    decision = ApprovalDecision(
        request_id="req-4",
        output_digest=pending.checkpoint.output_digest,
        approved=False,
        reviewer="operator-1",
    )
    rejected = runner.resume(pending.checkpoint, decision)

    assert rejected.status == "fallback"
    assert rejected.reason == "approval_rejected"
    assert rejected.output == "manual:approval_rejected"
    assert delivered == []


def test_processor_failure_uses_controlled_fallback():
    def broken_processor(request):
        raise TimeoutError("raw provider details must not enter events")

    runner = ProcessRunner(
        make_contract(),
        processor=broken_processor,
        fallback=lambda request, reason: f"manual:{reason}",
    )

    result = runner.run(Request("req-5", "support_draft", "safe fixture", "preview"))

    assert result.status == "fallback"
    assert result.reason == "processor_failed"
    assert result.events[-2]["error_type"] == "TimeoutError"


def test_budget_cap_stops_effect_and_uses_fallback():
    delivered = []
    runner = ProcessRunner(
        make_contract(max_cost_usd=0.001),
        processor=lambda request: step(cost=0.003),
        effect=lambda request, output: delivered.append(output),
        fallback=lambda request, reason: f"manual:{reason}",
    )

    result = runner.run(Request("req-6", "support_draft", "safe fixture", "preview"))

    assert result.status == "fallback"
    assert result.reason == "budget_exceeded"
    assert delivered == []


def test_proven_not_applied_effect_uses_fallback():
    def not_applied_effect(request, output):
        raise EffectNotApplied("adapter proved that no external effect occurred")

    runner = ProcessRunner(
        make_contract(),
        processor=lambda request: step(),
        effect=not_applied_effect,
        fallback=lambda request, reason: f"manual:{reason}",
    )

    result = runner.run(Request("req-7", "support_draft", "safe fixture", "preview"))

    assert result.status == "fallback"
    assert result.reason == "effect_not_applied"
    assert result.events[-2]["error_type"] == "EffectNotApplied"


def test_ambiguous_effect_failure_blocks_without_automatic_fallback():
    fallback_calls = []

    def ambiguous_effect(request, output):
        raise ConnectionError("the adapter cannot prove whether the effect occurred")

    runner = ProcessRunner(
        make_contract(),
        processor=lambda request: step(),
        effect=ambiguous_effect,
        fallback=lambda request, reason: fallback_calls.append(reason),
    )

    result = runner.run(Request("req-8", "support_draft", "safe fixture", "preview"))

    assert result.status == "blocked"
    assert result.reason == "effect_state_unknown"
    assert result.events[-1]["error_type"] == "ConnectionError"
    assert fallback_calls == []


def test_safe_events_do_not_contain_raw_payload_or_output():
    secret_marker = "PRIVATE-CUSTOMER-TEXT"
    runner = ProcessRunner(make_contract(), processor=lambda request: step(output=secret_marker))

    result = runner.run(Request("req-9", "support_draft", secret_marker, "preview"))
    serialized_events = json.dumps(result.events, ensure_ascii=False)

    assert secret_marker not in serialized_events
    assert result.output == secret_marker
