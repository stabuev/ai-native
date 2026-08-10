from dataclasses import replace

import pytest

from a2a import (
    A2AContractError,
    AgentCard,
    AgentInterface,
    AgentSkill,
    CapabilityRequirement,
    TaskSpec,
    accept_task_response,
    evaluate_card,
    make_send_message,
    select_agent,
)


SKILL = AgentSkill(
    "evidence-research",
    "Собирает факты со ссылками",
    ("application/json",),
    ("application/json",),
)
CARD = AgentCard(
    "research.example",
    "Удалённый исследователь",
    (SKILL,),
    (AgentInterface("https://agents.example/a2a", "HTTP+JSON", "1.0"),),
    ("oauth2",),
)
REQUIREMENT = CapabilityRequirement(
    "evidence-research",
    "application/json",
    "application/json",
    "HTTP+JSON",
    "1.0",
    ("oauth2",),
    ("research.example",),
)
TASK = TaskSpec(
    "research-risks",
    "researcher",
    "Найти подтверждённый риск",
    "Вернуть хотя бы один риск со ссылкой",
    input={"topic": "рынок"},
    required_output_keys=("risks",),
    allowed_tools=("web-search",),
    max_steps=4,
)


def completed_response(
    *,
    client_task_id="research-risks",
    output=None,
    evidence=None,
):
    return {
        "task": {
            "id": "remote-77",
            "status": {"state": "TASK_STATE_COMPLETED"},
            "artifacts": [
                {
                    "artifactId": "report-1",
                    "parts": [
                        {
                            "data": {
                                "clientTaskId": client_task_id,
                                "output": output if output is not None else {"risks": ["r1"]},
                                "evidence": evidence if evidence is not None else ["source:1"],
                            }
                        }
                    ],
                }
            ],
        }
    }


def test_evaluate_card_accepts_every_required_dimension():
    report = evaluate_card(REQUIREMENT, CARD)

    assert report.accepted is True
    assert report.interface.url == "https://agents.example/a2a"
    assert report.security_scheme == "oauth2"


def test_evaluate_card_explains_mode_and_version_mismatches():
    requirement = replace(
        REQUIREMENT,
        output_mode="text/csv",
        protocol_version="9.9",
    )

    report = evaluate_card(requirement, CARD)

    assert report.accepted is False
    assert "unsupported output mode 'text/csv'" in report.reasons
    assert any("binding/version" in reason for reason in report.reasons)


def test_evaluate_card_rejects_untrusted_or_insecure_agent():
    insecure = replace(
        CARD,
        supported_interfaces=(
            AgentInterface("http://agents.example/a2a", "HTTP+JSON", "1.0"),
        ),
    )
    requirement = replace(REQUIREMENT, trusted_agent_names=("another.example",))

    report = evaluate_card(requirement, insecure)

    assert report.accepted is False
    assert any("trust policy" in reason for reason in report.reasons)
    assert "remote A2A endpoint must use HTTPS" in report.reasons


def test_select_agent_uses_caller_order_and_skips_incompatible_card():
    wrong = replace(CARD, name="wrong.example", skills=())

    selected = select_agent(REQUIREMENT, [wrong, CARD])

    assert selected.card.name == "research.example"
    assert selected.interface.protocol_binding == "HTTP+JSON"


def test_select_agent_reports_why_nobody_is_compatible():
    with pytest.raises(A2AContractError, match="missing skill"):
        select_agent(REQUIREMENT, [replace(CARD, skills=())])


def test_make_send_message_maps_local_contract_without_credentials():
    selected = select_agent(REQUIREMENT, [CARD])

    request = make_send_message(TASK, selected, message_id="msg-001")
    payload = request["message"]["parts"][0]["data"]

    assert request["message"]["role"] == "ROLE_USER"
    assert request["message"]["messageId"] == "msg-001"
    assert payload["clientTaskId"] == TASK.task_id
    assert payload["logicalOwner"] == TASK.owner
    assert payload["requiredOutputKeys"] == ["risks"]
    assert payload["maxSteps"] == 4
    assert "oauth" not in str(request).lower()
    assert "token" not in str(request).lower()


def test_make_send_message_rejects_nested_secret_field():
    selected = select_agent(REQUIREMENT, [CARD])
    unsafe = replace(TASK, input={"topic": "рынок", "auth": {"api-token": "value"}})

    with pytest.raises(A2AContractError, match="secret-like"):
        make_send_message(unsafe, selected, message_id="msg-001")


def test_accept_completed_task_maps_artifact_to_local_result():
    selected = select_agent(REQUIREMENT, [CARD])

    result = accept_task_response(TASK, selected, completed_response())

    assert result.status == "completed"
    assert result.task_id == TASK.task_id
    assert result.owner == TASK.owner
    assert result.remote_agent == "research.example"
    assert result.remote_task_id == "remote-77"
    assert result.output == {"risks": ["r1"]}
    assert result.evidence == ("source:1",)


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (
            {
                "task": {
                    "id": "remote-77",
                    "status": {"state": "TASK_STATE_COMPLETED"},
                    "artifacts": [],
                }
            },
            "no Artifact",
        ),
        (completed_response(client_task_id="another-task"), "matching clientTaskId"),
        (completed_response(output={"summary": "missing risks"}), "required output keys"),
        (completed_response(evidence=[]), "non-empty evidence"),
    ],
)
def test_accept_completed_task_rejects_broken_result_contract(response, error):
    selected = select_agent(REQUIREMENT, [CARD])

    with pytest.raises(A2AContractError, match=error):
        accept_task_response(TASK, selected, response)


def test_input_required_is_blocked_not_failed():
    selected = select_agent(REQUIREMENT, [CARD])
    response = {
        "task": {
            "id": "remote-77",
            "status": {
                "state": "TASK_STATE_INPUT_REQUIRED",
                "message": {
                    "role": "ROLE_AGENT",
                    "parts": [{"text": "Уточни период исследования"}],
                },
            },
        }
    }

    result = accept_task_response(TASK, selected, response)

    assert result.status == "blocked"
    assert result.error == "Уточни период исследования"


def test_failed_remote_task_becomes_failed_local_result():
    selected = select_agent(REQUIREMENT, [CARD])
    response = {
        "task": {
            "id": "remote-77",
            "status": {"state": "TASK_STATE_REJECTED"},
        }
    }

    result = accept_task_response(TASK, selected, response)

    assert result.status == "failed"
    assert result.error == "TASK_STATE_REJECTED"


def test_nonterminal_or_direct_message_cannot_be_accepted_as_task_result():
    selected = select_agent(REQUIREMENT, [CARD])

    with pytest.raises(A2AContractError, match="not terminal"):
        accept_task_response(
            TASK,
            selected,
            {"task": {"id": "remote-77", "status": {"state": "TASK_STATE_WORKING"}}},
        )
    with pytest.raises(A2AContractError, match="tracked Task"):
        accept_task_response(
            TASK,
            selected,
            {"message": {"role": "ROLE_AGENT", "parts": [{"text": "готово"}]}},
        )
