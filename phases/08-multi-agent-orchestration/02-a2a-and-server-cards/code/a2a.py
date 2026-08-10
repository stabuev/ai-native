"""Минимальный офлайн-адаптер A2A-контракта для урока 8.2.

Это не сетевой сервер и не полная реализация спецификации A2A. Код делает три
проверяемых шага на границе оркестратора: проверяет совместимость Agent Card,
собирает протокольно похожее Message и принимает Task/Artifact обратно в локальный
TaskResult из модели урока 8.1.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence
from urllib.parse import urlparse


class A2AContractError(ValueError):
    """Удалённому агенту нельзя безопасно отдать задачу или принять его ответ."""


@dataclass(frozen=True)
class TaskSpec:
    """Самодостаточная копия нужной части контракта задачи из урока 8.1."""

    task_id: str
    owner: str
    goal: str
    success_criterion: str
    input: Mapping[str, Any] = field(default_factory=dict)
    required_output_keys: tuple[str, ...] = ()
    allowed_tools: tuple[str, ...] = ()
    max_steps: int | None = None


@dataclass(frozen=True)
class TaskResult:
    """Локальный результат с аудиторской привязкой к удалённому исполнителю."""

    task_id: str
    owner: str
    status: str
    output: Mapping[str, Any] = field(default_factory=dict)
    evidence: tuple[str, ...] = ()
    error: str | None = None
    remote_agent: str | None = None
    remote_task_id: str | None = None


@dataclass(frozen=True)
class AgentSkill:
    """Одна заявленная способность и поддерживаемые форматы её данных."""

    skill_id: str
    description: str
    input_modes: tuple[str, ...]
    output_modes: tuple[str, ...]


@dataclass(frozen=True)
class AgentInterface:
    """Адрес и вариант протокола, по которому клиент умеет вызвать агента."""

    url: str
    protocol_binding: str
    protocol_version: str


@dataclass(frozen=True)
class AgentCard:
    """Учебное подмножество публичной Agent Card A2A."""

    name: str
    description: str
    skills: tuple[AgentSkill, ...]
    supported_interfaces: tuple[AgentInterface, ...]
    security_schemes: tuple[str, ...]


@dataclass(frozen=True)
class CapabilityRequirement:
    """Что локальному оркестратору действительно нужно от удалённого агента."""

    skill_id: str
    input_mode: str
    output_mode: str
    protocol_binding: str
    protocol_version: str
    accepted_security_schemes: tuple[str, ...]
    trusted_agent_names: tuple[str, ...]


@dataclass(frozen=True)
class CompatibilityReport:
    """Объяснимое решение о карточке, а не неявный score по словам."""

    accepted: bool
    reasons: tuple[str, ...]
    interface: AgentInterface | None = None
    security_scheme: str | None = None


@dataclass(frozen=True)
class AgentSelection:
    """Проверенная карточка и конкретный совместимый интерфейс для отправки."""

    card: AgentCard
    interface: AgentInterface
    security_scheme: str


def evaluate_card(
    requirement: CapabilityRequirement,
    card: AgentCard,
) -> CompatibilityReport:
    """Проверить capability, форматы, binding/version, HTTPS, auth и trust policy."""

    reasons: list[str] = []

    if card.name not in requirement.trusted_agent_names:
        reasons.append(f"agent {card.name!r} is outside the trust policy")

    skill = next(
        (candidate for candidate in card.skills if candidate.skill_id == requirement.skill_id),
        None,
    )
    if skill is None:
        reasons.append(f"missing skill {requirement.skill_id!r}")
    else:
        if requirement.input_mode not in skill.input_modes:
            reasons.append(f"unsupported input mode {requirement.input_mode!r}")
        if requirement.output_mode not in skill.output_modes:
            reasons.append(f"unsupported output mode {requirement.output_mode!r}")

    interface = next(
        (
            candidate
            for candidate in card.supported_interfaces
            if candidate.protocol_binding == requirement.protocol_binding
            and candidate.protocol_version == requirement.protocol_version
        ),
        None,
    )
    if interface is None:
        reasons.append(
            "no compatible protocol binding/version "
            f"{requirement.protocol_binding!r}/{requirement.protocol_version!r}"
        )
    elif urlparse(interface.url).scheme.lower() != "https":
        reasons.append("remote A2A endpoint must use HTTPS")

    security_scheme = next(
        (
            scheme
            for scheme in requirement.accepted_security_schemes
            if scheme in card.security_schemes
        ),
        None,
    )
    if security_scheme is None:
        reasons.append("no mutually accepted security scheme")

    return CompatibilityReport(
        accepted=not reasons,
        reasons=tuple(reasons),
        interface=interface if not reasons else None,
        security_scheme=security_scheme if not reasons else None,
    )


def select_agent(
    requirement: CapabilityRequirement,
    cards: Sequence[AgentCard],
) -> AgentSelection:
    """Взять первую совместимую карточку из уже ранжированного клиентом списка.

    A2A задаёт форму Agent Card, но не универсальный алгоритм ранжирования агентов.
    Поэтому порядок ``cards`` здесь — явная политика вызывающего приложения/реестра.
    """

    rejected: list[str] = []
    for card in cards:
        report = evaluate_card(requirement, card)
        if report.accepted:
            assert report.interface is not None
            assert report.security_scheme is not None
            return AgentSelection(card, report.interface, report.security_scheme)
        rejected.append(f"{card.name}: {', '.join(report.reasons)}")

    details = "; ".join(rejected) if rejected else "no Agent Cards supplied"
    raise A2AContractError(f"no compatible remote agent: {details}")


_SECRET_MARKERS = ("secret", "token", "password", "api_key", "apikey")


def _contains_secret_key(value: Any) -> bool:
    if isinstance(value, Mapping):
        for key, nested in value.items():
            normalized = str(key).lower().replace("-", "_")
            if any(marker in normalized for marker in _SECRET_MARKERS):
                return True
            if _contains_secret_key(nested):
                return True
    elif isinstance(value, (list, tuple)):
        return any(_contains_secret_key(item) for item in value)
    return False


def make_send_message(
    task: TaskSpec,
    selection: AgentSelection,
    *,
    message_id: str,
) -> dict[str, Any]:
    """Преобразовать локальный TaskSpec в JSON-shaped A2A SendMessage request.

    Credentials намеренно отсутствуют: Agent Card объявляет схему, а реальные токены
    передаются транспортом после отдельного процесса аутентификации.
    """

    if not task.task_id or not task.owner or not task.goal or not task.success_criterion:
        raise A2AContractError("TaskSpec identifiers, goal and criterion must be non-empty")
    if not message_id:
        raise A2AContractError("message_id must be non-empty")
    if _contains_secret_key(task.input):
        raise A2AContractError("task input contains a secret-like field")

    payload = {
        "clientTaskId": task.task_id,
        "logicalOwner": task.owner,
        "goal": task.goal,
        "successCriterion": task.success_criterion,
        "input": dict(task.input),
        "requiredOutputKeys": list(task.required_output_keys),
        "allowedTools": list(task.allowed_tools),
        "maxSteps": task.max_steps,
    }
    return {
        "message": {
            "role": "ROLE_USER",
            "messageId": message_id,
            "parts": [{"data": payload}],
        },
        "metadata": {
            "selectedAgent": selection.card.name,
            "protocolBinding": selection.interface.protocol_binding,
        },
    }


def _status_text(status: Mapping[str, Any]) -> str | None:
    message = status.get("message")
    if not isinstance(message, Mapping):
        return None
    parts = message.get("parts", ())
    texts = [part.get("text") for part in parts if isinstance(part, Mapping)]
    joined = " ".join(text for text in texts if isinstance(text, str) and text)
    return joined or None


def _result_payload(task_object: Mapping[str, Any], client_task_id: str) -> Mapping[str, Any]:
    artifacts = task_object.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise A2AContractError("completed remote task has no Artifact")

    candidates: list[Mapping[str, Any]] = []
    for artifact in artifacts:
        if not isinstance(artifact, Mapping):
            continue
        parts = artifact.get("parts", ())
        for part in parts if isinstance(parts, list) else ():
            if isinstance(part, Mapping) and isinstance(part.get("data"), Mapping):
                candidates.append(part["data"])

    matching = [item for item in candidates if item.get("clientTaskId") == client_task_id]
    if not matching:
        raise A2AContractError("Artifact is missing the matching clientTaskId")
    return matching[0]


def accept_task_response(
    task: TaskSpec,
    selection: AgentSelection,
    response: Mapping[str, Any],
) -> TaskResult:
    """Принять Task/Artifact и преобразовать его в проверяемый локальный TaskResult."""

    task_object = response.get("task")
    if not isinstance(task_object, Mapping):
        raise A2AContractError(
            "this workflow requires a tracked Task; a direct Message is not enough"
        )
    remote_task_id = task_object.get("id")
    status = task_object.get("status")
    if not isinstance(remote_task_id, str) or not remote_task_id:
        raise A2AContractError("remote Task has no stable id")
    if not isinstance(status, Mapping) or not isinstance(status.get("state"), str):
        raise A2AContractError("remote Task has no valid status.state")

    state = status["state"]
    common = {
        "task_id": task.task_id,
        "owner": task.owner,
        "remote_agent": selection.card.name,
        "remote_task_id": remote_task_id,
    }

    if state == "TASK_STATE_COMPLETED":
        payload = _result_payload(task_object, task.task_id)
        output = payload.get("output")
        evidence = payload.get("evidence")
        if not isinstance(output, Mapping):
            raise A2AContractError("Artifact output must be an object")
        missing = set(task.required_output_keys) - set(output)
        if missing:
            raise A2AContractError(f"Artifact misses required output keys: {sorted(missing)}")
        if not isinstance(evidence, list) or not evidence or not all(
            isinstance(item, str) and item for item in evidence
        ):
            raise A2AContractError("completed result must contain non-empty evidence")
        return TaskResult(
            status="completed",
            output=dict(output),
            evidence=tuple(evidence),
            **common,
        )

    detail = _status_text(status) or state
    if state in {"TASK_STATE_INPUT_REQUIRED", "TASK_STATE_AUTH_REQUIRED"}:
        return TaskResult(status="blocked", error=detail, **common)
    if state in {
        "TASK_STATE_FAILED",
        "TASK_STATE_CANCELED",
        "TASK_STATE_REJECTED",
    }:
        return TaskResult(status="failed", error=detail, **common)
    raise A2AContractError(f"remote Task is not terminal or interrupted: {state}")


if __name__ == "__main__":
    skill = AgentSkill(
        "evidence-research",
        "Собирает факты со ссылками",
        ("application/json",),
        ("application/json",),
    )
    card = AgentCard(
        "research.example",
        "Удалённый исследователь",
        (skill,),
        (AgentInterface("https://agents.example/a2a", "HTTP+JSON", "1.0"),),
        ("oauth2",),
    )
    requirement = CapabilityRequirement(
        "evidence-research",
        "application/json",
        "application/json",
        "HTTP+JSON",
        "1.0",
        ("oauth2",),
        ("research.example",),
    )
    task = TaskSpec(
        "research-risks",
        "researcher",
        "Найти подтверждённый риск",
        "Вернуть хотя бы один риск со ссылкой",
        input={"topic": "рынок"},
        required_output_keys=("risks",),
    )

    selected = select_agent(requirement, [card])
    request = make_send_message(task, selected, message_id="msg-001")
    response = {
        "task": {
            "id": "remote-77",
            "status": {"state": "TASK_STATE_COMPLETED"},
            "artifacts": [
                {
                    "artifactId": "report-1",
                    "parts": [
                        {
                            "data": {
                                "clientTaskId": "research-risks",
                                "output": {"risks": ["спрос снизился"]},
                                "evidence": ["https://example.org/source"],
                            }
                        }
                    ],
                }
            ],
        }
    }
    result = accept_task_response(task, selected, response)
    print("endpoint:", selected.interface.url)
    print("message:", request["message"])
    print("result:", result)
