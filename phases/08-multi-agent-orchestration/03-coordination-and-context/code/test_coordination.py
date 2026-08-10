from dataclasses import replace

import pytest

from coordination import (
    ContextUnavailable,
    CoordinationError,
    CoordinationStore,
    TaskResult,
    TaskSpec,
)


def task(task_id, owner, *, depends_on=(), required=("value",)):
    return TaskSpec(
        task_id=task_id,
        owner=owner,
        depends_on=tuple(depends_on),
        required_output_keys=tuple(required),
    )


def done(spec, *, output=None, evidence=None, remote_task_id=None):
    return TaskResult(
        task_id=spec.task_id,
        owner=spec.owner,
        status="completed",
        output=output or {"value": spec.task_id},
        evidence=tuple(evidence or (f"fixture:{spec.task_id}",)),
        remote_agent="research.example" if remote_task_id else None,
        remote_task_id=remote_task_id,
    )


def test_plan_rejects_duplicate_unknown_and_self_dependencies():
    one = task("one", "worker")
    with pytest.raises(CoordinationError, match="duplicate task_id"):
        CoordinationStore((one, one))
    with pytest.raises(CoordinationError, match="unknown dependencies"):
        CoordinationStore((task("two", "worker", depends_on=("missing",)),))
    with pytest.raises(CoordinationError, match="cannot depend on itself"):
        CoordinationStore((task("self", "worker", depends_on=("self",)),))


def test_context_waits_for_dependencies_and_contains_only_declared_results():
    source_a = task("source-a", "researcher")
    source_b = task("source-b", "researcher")
    unrelated = task("unrelated", "researcher")
    writer = task("draft", "writer", depends_on=("source-a", "source-b"))
    store = CoordinationStore((source_a, source_b, unrelated, writer))

    with pytest.raises(ContextUnavailable, match="dependencies are not published"):
        store.context_for("draft")

    for spec in (source_a, source_b, unrelated):
        packet = store.context_for(spec.task_id)
        decision = store.publish(
            done(spec),
            expected_version=packet.expected_version,
            operation_id=f"publish:{spec.task_id}",
        )
        assert decision.status == "accepted"

    packet = store.context_for("draft")
    assert set(packet.dependencies) == {"source-a", "source-b"}
    assert "unrelated" not in packet.dependencies


def test_valid_publication_preserves_a2a_provenance():
    research = task("research", "researcher", required=("facts",))
    store = CoordinationStore((research,))
    result = done(
        research,
        output={"facts": ["A"]},
        evidence=("https://example.org/source",),
        remote_task_id="remote-77",
    )

    decision = store.publish(result, expected_version=0, operation_id="op-1")

    assert decision.status == "accepted"
    assert decision.current_version == 1
    assert store.accepted_result("research").remote_task_id == "remote-77"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"owner": "writer"}, "owner must be"),
        ({"output": {}}, "required output keys"),
        ({"evidence": ()}, "must include evidence"),
        ({"status": "failed"}, "only a completed result"),
    ],
)
def test_invalid_results_are_rejected_without_mutating_state(change, reason):
    research = task("research", "researcher", required=("facts",))
    store = CoordinationStore((research,))
    base = done(research, output={"facts": ["A"]})

    decision = store.publish(
        replace(base, **change), expected_version=0, operation_id="invalid"
    )

    assert decision.status == "rejected"
    assert reason in decision.reason
    assert store.accepted_result("research") is None


def test_independent_task_slots_do_not_create_a_false_conflict():
    branch_a = task("branch-a", "researcher")
    branch_b = task("branch-b", "researcher")
    store = CoordinationStore((branch_a, branch_b))

    first = store.publish(done(branch_a), expected_version=0, operation_id="op-a")
    second = store.publish(done(branch_b), expected_version=0, operation_id="op-b")

    assert first.status == second.status == "accepted"
    assert store.conflicts() == ()
    assert store.accepted_result("branch-a").output["value"] == "branch-a"
    assert store.accepted_result("branch-b").output["value"] == "branch-b"


def test_exact_retry_is_idempotent_and_does_not_duplicate_events():
    research = task("research", "researcher")
    result = done(research)
    store = CoordinationStore((research,))

    first = store.publish(result, expected_version=0, operation_id="same-op")
    events_after_first = store.events
    retry = store.publish(result, expected_version=0, operation_id="same-op")

    assert first.status == "accepted"
    assert retry.status == "duplicate"
    assert retry.original_status == "accepted"
    assert retry.current_version == 1
    assert store.events == events_after_first


def test_reusing_operation_id_with_other_payload_is_rejected():
    research = task("research", "researcher", required=("facts",))
    first = done(research, output={"facts": ["A"]})
    second = done(research, output={"facts": ["X"]})
    store = CoordinationStore((research,))
    store.publish(first, expected_version=0, operation_id="same-op")

    decision = store.publish(second, expected_version=0, operation_id="same-op")

    assert decision.status == "rejected"
    assert "different payload" in decision.reason
    assert store.accepted_result("research").output == {"facts": ["A"]}
    assert store.conflicts() == ()


def test_competing_publication_preserves_state_and_blocks_fan_in():
    research = task("research", "researcher", required=("facts",))
    writer = task("draft", "writer", depends_on=("research",))
    store = CoordinationStore((research, writer))
    accepted = done(
        research,
        output={"facts": ["A"]},
        remote_task_id="remote-1",
    )
    proposed = done(
        research,
        output={"facts": ["X"]},
        remote_task_id="remote-2",
    )
    store.publish(accepted, expected_version=0, operation_id="attempt-1")

    decision = store.publish(proposed, expected_version=0, operation_id="attempt-2")

    assert decision.status == "conflict"
    assert store.accepted_result("research").output == {"facts": ["A"]}
    conflict = store.conflicts(unresolved_only=True)[0]
    assert conflict.accepted.remote_task_id == "remote-1"
    assert conflict.proposed.remote_task_id == "remote-2"
    with pytest.raises(ContextUnavailable, match="unresolved conflicts"):
        store.context_for("draft")


def test_lead_can_keep_existing_result_and_unblock_fan_in():
    research = task("research", "researcher")
    writer = task("draft", "writer", depends_on=("research",))
    store = CoordinationStore((research, writer))
    store.publish(done(research), expected_version=0, operation_id="first")
    conflict = store.publish(
        done(research, output={"value": "alternate"}),
        expected_version=0,
        operation_id="second",
    )

    resolution = store.resolve(
        conflict.conflict_id, action="keep_existing", resolved_by="lead"
    )

    assert resolution.current_version == 1
    assert store.accepted_result("research").output["value"] == "research"
    assert set(store.context_for("draft").dependencies) == {"research"}
    assert store.conflicts(unresolved_only=True) == ()


def test_lead_can_accept_proposed_result_as_an_explicit_new_version():
    research = task("research", "researcher")
    store = CoordinationStore((research,))
    first = done(research)
    proposed = done(research, output={"value": "corrected"})
    store.publish(first, expected_version=0, operation_id="first")
    conflict = store.publish(proposed, expected_version=1, operation_id="correction")
    later_conflict = store.publish(
        done(research, output={"value": "another candidate"}),
        expected_version=1,
        operation_id="later-correction",
    )

    resolution = store.resolve(
        conflict.conflict_id, action="accept_proposed", resolved_by="lead"
    )

    assert resolution.current_version == 2
    assert store.accepted_result("research").output == {"value": "corrected"}
    record = store.conflicts()[0]
    assert record.resolution == "accept_proposed"
    assert record.resolved_by == "lead"
    # A proposal tied to the older version may be dismissed, but cannot replace v2.
    dismissed = store.resolve(
        later_conflict.conflict_id,
        action="keep_existing",
        resolved_by="lead",
    )
    assert dismissed.current_version == 2
    assert store.conflicts(unresolved_only=True) == ()


def test_context_packet_is_a_copy_not_a_backdoor_to_shared_state():
    research = task("research", "researcher", required=("facts",))
    writer = task("draft", "writer", depends_on=("research",))
    store = CoordinationStore((research, writer))
    store.publish(
        done(research, output={"facts": ["A"]}),
        expected_version=0,
        operation_id="publish",
    )

    packet = store.context_for("draft")
    packet.dependencies["research"].output["facts"].append("MUTATION")

    assert store.accepted_result("research").output == {"facts": ["A"]}
