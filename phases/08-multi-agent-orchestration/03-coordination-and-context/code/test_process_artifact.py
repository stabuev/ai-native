from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


ARTIFACT = Path(__file__).resolve().parents[1] / "outputs" / "multi_agent_process.py"
SPEC = spec_from_file_location("multi_agent_process", ARTIFACT)
MODULE = module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def test_unresolved_conflict_blocks_fan_in():
    report = MODULE.run_process(conflict_action=None)

    assert report.status == "needs_resolution"
    assert report.final_text is None
    assert report.blocked_before_resolution is True
    assert report.conflict_ids == ("conflict-1",)


def test_explicit_lead_decision_unblocks_and_completes_process():
    report = MODULE.run_process(conflict_action="keep_existing")

    assert report.status == "completed"
    assert "спрос смещается" in report.final_text
    assert "источник покрывает" in report.final_text
    assert report.blocked_before_resolution is True
    assert report.event_kinds == (
        "accepted",
        "accepted",
        "conflict",
        "resolved",
        "accepted",
    )


def test_accepting_proposed_version_changes_the_fan_in_input():
    report = MODULE.run_process(conflict_action="accept_proposed")

    assert report.status == "completed"
    assert "спрос не изменился" in report.final_text
