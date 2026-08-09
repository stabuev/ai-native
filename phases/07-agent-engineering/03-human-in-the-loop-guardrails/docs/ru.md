# Урок 7.3 · Human-in-the-loop и guardrails

**Фаза 7 — Agent Engineering** · **Результат фазы:** Собрать и доказательно проверить ограниченного агента: loop, plan/state, применимый HITL, диагностика и offline release gate.
<!-- exercise -->

**Результат урока:** поставить конкретный рискованный tool action на паузу **до**
побочного эффекта, сохранить запрос на подтверждение вместе с состоянием задачи,
получить решение авторизованного человека через доверенный канал и после перезапуска
либо выполнить ровно тот же action через runtime 7.1, либо вернуть агенту структурированный
отказ. Завершённое approval нельзя применить к изменённому или повторному вызову.

**Опоры:** validation, trusted context, authorization и audit из 6.5; контракт
`Action → Observation` и ограниченный executor из 7.1; версионируемый `TaskState`,
checkpoint и правило для неоднозначного `in_progress` из 7.2. BUILD IT работает
офлайн на стандартной библиотеке и `pytest`; ключ провайдера нужен только для
необязательного USE IT.

Открой два собственных результата. В `phase-6-dossier.md` найди handoff «В 7.3» с
реальным действием, помеченным `approval_required`, если такое действие у тебя есть.
В `plan-and-state-record.md` из 7.2 найди потенциально опасный шаг и доказательство
checkpoint/resume. Теперь мы свяжем их: план сможет остановиться перед этим шагом,
пережить ожидание человека и продолжиться из того же состояния.

> **Главная мысль.** Approval — не вопрос «разрешить этот tool вообще?». Это
> одноразовое решение человека о **точном вызове с точными аргументами в конкретный
> момент**. До решения вызов не исполняется; после решения authorization всё равно
> проверяется на стороне server.

## PROBLEM

В 7.2 агент подготовил релиз и решил вызвать:

```text
Action(
  action_id="publish-1",
  tool="publish_release",
  arguments={run_id: "run-ready", channel: "production"}
)
```

Trusted actor может иметь permission на публикацию, а arguments могут пройти схему.
Но из этого ещё не следует, что production нужно менять **сейчас**: окно релиза могло
закрыться, доказательства мог не проверить ответственный человек, а action мог появиться
из неверного плана или недоверенного tool output.

Синхронный код вида `confirm(action) -> True` создаёт видимость контроля, но не решает
задачу длинного approval:

- процесс должен продолжать работать, пока человек думает;
- после restart теряется и запрос, и точка продолжения;
- непонятно, кто принял решение и имел ли он право подтверждать;
- approval можно случайно применить к другим arguments;
- повторный resume способен второй раз выполнить побочный эффект;
- reject исчезает как exception вместо Observation, по которому агент изменит план.

Нужна не модальная кнопка вокруг функции, а небольшая сохраняемая state machine:
**prepare → pause → decide → resume**.

## CONCEPT

### Пять разных вопросов на одной границе

Слово **guardrail** обозначает инженерный заслон, который ограничивает поведение системы.
В этом уроке мы не пытаемся покрыть все возможные rails. Нас интересуют только
детерминированные проверки перед tool execution и сохраняемое human approval.

| Механизм | Вопрос | Пример | Владелец |
|---|---|---|---|
| Validation | Arguments имеют допустимую форму и предметные значения? | `channel` равен `staging` или `production` | Host и capability contract |
| Risk classification | Можно ли этот тип вызова исполнять автоматически? | read-decision — auto; publish-release — approval required | Владелец приложения |
| Authorization | Имеет ли trusted actor право выполнить action над object? | `release:publish` для конкретного project | MCP server / policy 6.5 |
| Approval | Следует ли выполнить **этот** допустимый вызов сейчас? | reviewer подтверждает `publish-1` в production | Авторизованный человек |
| Audit | Как доказать, что было запрошено, решено и исполнено? | request ID, action ID, actor, outcome, reason code | Host и server |

Validation не выдаёт permission. Authorization не выражает согласие на конкретный
необратимый момент. Approval не делает невалидный или запрещённый вызов допустимым.
Audit ничего не предотвращает сам, но позволяет восстановить цепочку решений.

### Классифицируй capability явно, а не по списку опасных имён

Хрупкий вариант выглядит так:

```python
DANGEROUS = {"delete", "send_money", "deploy"}
```

Если разработчик добавит `publish_release_v2` и забудет обновить множество, новый write
пройдёт без approval. Название тоже не доказывает поведение callable. Мы уже отвергли
такую связь «доверенная строка + произвольная функция» в 6.5.

Вместо этого приложение регистрирует каждый доступный tool вместе с его реальным
контрактом и одним из режимов:

```text
get_release_decision → auto_execute
publish_release      → approval_required
нет записи           → block
неизвестный режим    → block
```

Это **fail closed**: неизвестная или не классифицированная capability блокируется.
`auto_execute` не означает «безопасно для всех». Оно означает лишь «этому вызову не
нужно дополнительное human approval»; executor и MCP server всё равно применяют schema,
trusted context, authorization и budget.

### Что именно сохраняется на паузе

`ApprovalRequest` — запись о вызове, который ещё **не был исполнен**:

| Поле | Зачем оно нужно |
|---|---|
| `request_id` | Адресовать ровно один запрос на решение |
| `action_id` | Связать approval с Action и будущим Observation |
| `tool` и `arguments` | Показать человеку точный target и эффект |
| `action_fingerprint` | Обнаружить замену ID, tool или arguments после запроса |
| `risk_reason` | Объяснить, почему автоматическое исполнение остановлено |
| `approval_permission` | Проверить право человека принять решение |
| `created_at` / `expires_at` | Не использовать устаревшее согласие |
| `status` | Различить pending, approved, rejected, executing и consumed |

**Fingerprint** — стабильный hash от `action_id`, tool и JSON arguments. Он помогает
заметить, что action изменился. Это не цифровая подпись и не защищает подменённое
хранилище: доступ к checkpoint всё равно нужно контролировать средствами приложения.

`ApprovalDecision` хранит `approve` или `reject`, ID проверенного approver, причину,
время и тот же fingerprint. Identity и permissions approver приходят из trusted
application context, а не из model-controlled arguments.

`ApprovalGateState` — сериализуемая часть полного `TaskState` 7.2. Она хранит pending
request, завершённые requests, Observations и audit events. Она **дополняет**, а не
заменяет goal, plan, working facts и execution trace прошлого урока.

### Полный переход pause → resume

```text
TaskState + Action
        │
        ├─ 1. проверить envelope: tool action, action_id, object arguments
        ├─ 2. найти CapabilitySpec и явный approval_mode
        ├─ 3. проверить capability-specific arguments
        │
        ├─ auto_execute ─────────► executor 7.1 ─► MCP authorization ─► Observation
        │
        └─ approval_required
              │
              ├─ создать ApprovalRequest для точного action
              ├─ status = waiting_approval
              ├─ сохранить checkpoint
              └─ вернуть наружу уведомление о паузе (interruption); executor НЕ вызван

trusted approval channel
        │
        ├─ проверить request ID, approver permission, expiry и fingerprint
        ├─ reject ─► Observation(error_code="approval_rejected")
        │
        └─ approve ─► status = ready_to_resume + checkpoint
                           │
process restart            ▼
                    загрузить тот же state
                           │
                    повторить validation
                           │
                    status = executing + checkpoint
                           │
                    executor 7.1 ─► MCP заново проверяет authorization
                           │
                    Observation + status = consumed
```

Проверка неизвестного tool должна происходить **до** запроса человеку. Иначе reviewer
будет подтверждать вызов без существующего контракта. Предметная validation также идёт
до approval: незачем просить разрешение на `channel="prod-ish"`, который server всё
равно не принимает.

Authorization обычно окончательно проверяется во время исполнения, потому что actor,
permissions и object state могли измениться за время ожидания. Если server поддерживает
безопасный preflight, его можно использовать до запроса, чтобы не отвлекать reviewer,
но после approve всё равно нужна повторная server-side проверка.

### Почему статус `executing` остаётся неоднозначным

Перед вызовом executor мы сохраняем `status="executing"`. Если процесс упадёт после
побочного эффекта, но до Observation, checkpoint честно покажет неопределённость.
Автоматический replay запрещён: сначала нужно сверить внешнюю систему или idempotency
key, как в 7.2. Approval решает вопрос согласия, но сам по себе не даёт гарантии
exactly-once.

## РАЗБОР ПО ШАГАМ

Перед чтением ответа предположи: сколько раз должен быть вызван executor сразу после
`prepare_action(publish_release)`? Правильный ответ — **ноль**.

### 1. Подготовка и пауза

```python
outcome = prepare_action(
    state,
    Action(
        kind="tool",
        action_id="publish-1",
        tool="publish_release",
        arguments={"run_id": "run-ready", "channel": "production"},
    ),
    capabilities,
    executor,
    now=100,
    checkpoint=store,
)
```

Envelope и arguments валидны, а `CapabilitySpec` требует approval. Поэтому outcome
равен `paused`, state получает `waiting_approval`, JSON checkpoint содержит точный
request, а recording executor всё ещё показывает `calls == []`.

### 2. Решение в другом процессе

```python
state = store.load()

decide_approval(
    state,
    capabilities,
    request_id=state.pending_request.request_id,
    decision="approve",
    approver=ApproverContext(
        actor_id="reviewer-7",
        permissions=frozenset({"release:approve"}),
    ),
    reason="quality gate evidence reviewed",
    now=120,
    checkpoint=store,
)
```

Функция только записывает решение; executor по-прежнему не вызывается. Это позволяет
получить approve из web UI, очереди или другого процесса, не удерживая исходный Python
call stack.

### 3. Resume точного action

```python
outcome = resume_approved(
    store.load(),
    capabilities,
    executor,
    now=121,
    checkpoint=store,
)
```

Перед исполнением снова проверяются fingerprint, expiry, capability policy и arguments.
Затем action получает `executing`, проходит через executor 7.1 и server-side
authorization. Полученный Observation связан с `publish-1`, а request становится
`consumed`. Повторный `resume_approved` блокируется.

### Четыре безопасных отказа

| Ситуация | Что происходит | Executor calls |
|---|---|---:|
| Reviewer нажал reject | Агент получает `approval_rejected` и может пересмотреть plan | 0 |
| У reviewer нет `release:approve` | Pending request не меняется | 0 |
| Arguments изменены после запроса | Fingerprint не совпадает, approval становится stale | 0 |
| Server после approve вернул forbidden | Observation сохраняет `forbidden`; approval не отменяет authorization | 1 попытка, 0 разрешённых side effects |

## BUILD IT

**Задание:** добавь в `TaskState` из 7.2 сохраняемую approval boundary и докажи, что
рискованный action не доходит до executor до решения, а после restart исполняется не
более одного раза и только без изменений.

> **Перед запуском.** Сам курс клонировать не нужно. Работай в
> `ai-native-work/course-work/phase-7/7.3-approval-boundary/`, создай `code/` и возьми
> из своей реализации 7.1 только `Action`, `Observation` и executor, а из 7.2 —
> checkpointable TaskState. Reference `ApprovalGateState` показывает новые поля отдельно,
> чтобы не заставлять тебя заново копировать весь planner.

Сначала запусти тесты красными, затем реализуй:

- `CapabilitySpec` с точным name, `auto_execute`/`approval_required`, validator, risk reason, approval permission и сроком действия (`approval_ttl`, TTL);
- `ApprovalRequest` для точного Action и `ApprovalDecision` из trusted approver context;
- `ApprovalGateState`, который сериализуется внутрь checkpoint 7.2;
- `prepare_action(...)`: envelope → registry → validation → auto execute либо pause без executor call;
- `decide_approval(...)`: проверить request, permission, reason, expiry и fingerprint; записать approve/reject без исполнения;
- `resume_approved(...)`: повторно проверить contract, сохранить `executing`, вызвать executor 7.1 и сделать request одноразовым;
- `JsonCheckpointStore` с записью временного JSON и атомарной заменой готового файла;
- безопасные Observations для unknown capability, invalid arguments, reject, expired и stale approval.

```bash
cd ai-native-work/course-work/phase-7/7.3-approval-boundary
pytest code -q
python code/guardrails.py
```

**Готово, когда двенадцать поведенческих сценариев доказывают:**

- явно auto-execute capability проходит без approval;
- рискованная capability создаёт checkpoint и не вызывает executor;
- другой process загружает request, записывает approve и продолжает точный action;
- consumed approval нельзя применить второй раз;
- reject становится Observation без side effect;
- invalid arguments блокируются до запроса человеку;
- unknown и неклассифицированная capability работают fail closed;
- approver без нужного permission не может изменить pending request;
- просроченный request не исполняется;
- изменение arguments делает approval stale;
- approve не отменяет server-side authorization;
- checkpoint со статусом `executing` требует reconciliation, а не replay.

Внизу, в [«Исходниках урока»](#lesson-files), находятся тесты-ТЗ, reference-код и
шаблон approval-control record. Сначала объясни ожидаемый call count для каждого
failure path, затем запускай тест: главный инвариант урока наблюдается не по тексту
ошибки, а по отсутствию executor call.

### Самостоятельный перенос из 6.5 и 7.2

Если в досье 6.5 есть **реальное** действие с внешним эффектом, перенеси его exact
capability name, public arguments, object boundary и `approval_required`. Свяжи request
с соответствующим PlanStep из 7.2. Не передавай в модель approver identity, permissions
или approval decision.

Если твоя личная capability только читает данные и дополнительный approval ей не нужен,
не придумывай декоративный production write. Используй локальную fixture
`publish_release` для механики, а в record честно напиши, что реальная интеграция пока
неприменима. Отсутствие лишнего approval лучше искусственного контроля ради галочки.

После подключения повтори три доказательства на настоящем transport: call не дошёл до
server до approve; после approve server снова применил allow/deny; audit не содержит
secrets и полных чувствительных arguments.

## USE IT

У провайдеров названия различаются, но инженерный переход тот же.

**OpenAI Agents SDK.** На tool задаётся `needs_approval`; вызов появляется в
`RunResult.interruptions` как `ToolApprovalItem`, результат превращается в сериализуемый
`RunState`, а приложение вызывает `state.approve(...)` или `state.reject(...)` и
продолжает через `Runner.run(agent, state)`. Официальный пример отдельно показывает
сохранение state на диск и загрузку в другом процессе:
[Human-in-the-loop](https://openai.github.io/openai-agents-python/human_in_the_loop/).

Не смешивай этот механизм с [OpenAI guardrails](https://openai.github.io/openai-agents-python/guardrails/):
input/output/tool guardrails и tripwires — проверки, способные остановить run при
нарушении условия, — а HITL управляет pause/decision/resume конкретного tool call. Оба
слоя полезны, но не взаимозаменяемы.

**Claude Agent SDK.** Permission rules и modes решают, какие tools auto-approve,
deny или отправлять в `canUseTool`. Официальный порядок: hooks → deny rules → ask rules
→ permission mode → allow rules → `canUseTool`; auto-approved вызов может вообще не
попасть в callback. Поэтому approval policy нужно проектировать вместе с режимом
permissions, а не надеяться на один обработчик:
[Configure permissions](https://code.claude.com/docs/en/agent-sdk/permissions).

Нативный provider state не заменяет ваш domain TaskState, а provider approval не
заменяет MCP authorization. Сохрани явную связь между provider call ID, своим
`action_id`, approval request и server audit event.

### Как использовать ИИ: 4D

- **Delegation:** поручай ИИ черновик dataclass, JSON serialization, UI summary или негативных тестов; выбор risk mode, approver permission и допустимого side effect оставляй владельцу системы.
- **Description:** передай exact Action/Observation contract, capability registry, validation rules, trusted approver boundary, TTL, checkpoint statuses и инвариант «executor calls = 0 до approve».
- **Discernment:** ищи fail-open списки имён, approval без action ID, изменяемые arguments, identity из model input, повтор consumed request и код, где approve обходит MCP policy.
- **Diligence:** получи red → green, проверь JSON checkpoint до и после restart, посчитай executor calls во всех failure paths, повтори server deny после approve и отредактируй audit перед сохранением чувствительных данных.

## SHIP IT

**Артефакт:** approval-control record →
[`outputs/approval-control-record.md`](../outputs/approval-control-record.md)

Заполни его для одного применимого action: risk classification, validator, точный
ApprovalRequest, trusted approver source, approve и reject traces, checkpoint/restart,
server-side deny после approve, audit fields и reconciliation для неоднозначного
`executing`.

В handoff 7.4 передай Observations и audit statuses `approval_rejected`,
`approval_expired`, `approval_stale`, `forbidden` и `executing`. Следующий урок будет
искать повторяющиеся и дрейфующие действия вокруг agent loop; approval boundary должна
оставить ему наблюдаемый trace, а не скрыть отказ в exception.

## ЧАСТЫЕ ОШИБКИ

- **Считать `confirm(action) -> bool` полноценным HITL.** Callback внутри одного запущенного процесса не доказывает сохраняемую паузу, restart и продолжение того же state.
- **Вести глобальный `DANGEROUS` по именам.** Новый или переименованный write-tool легко выполнится без approval; каждая доступная capability должна иметь явный режим.
- **Спрашивать человека до lookup и validation.** Reviewer не должен подтверждать неизвестный tool или заведомо неверные arguments.
- **Подтверждать только имя tool.** Approval относится к action ID, target и exact arguments; любое изменение требует нового request.
- **Брать approver из arguments модели.** Identity и permissions приходят только из trusted application context.
- **Считать approve заменой authorization.** Между запросом и resume permissions могли измениться; MCP server проверяет policy заново.
- **Исполнять action внутри `decide_approval`.** Решение и execution должны быть разными сохраняемыми переходами, иначе нельзя безопасно передать работу другому process.
- **Повторять `executing` после crash.** Side effect мог уже произойти; сначала reconciliation или idempotency check.
- **Логировать полный payload.** Audit должен связывать события, но не размножать secrets, персональные данные и чувствительные arguments.
- **Подтверждать всё подряд.** Явно auto-execute действия сохраняют полезность системы; approval добавляется по реальному риску, а не ради внешнего ощущения контроля.

## ПРОВЕРЬ СЕБЯ

Ответь на вопросы — проверка сразу, с пояснением.

{{quiz}}

## Дополнительное чтение

Это факультативные материалы: читать весь список не нужно. Выберите одну ветку по тому, что хотите углубить после урока.

**Реализовать паузу, решение и безопасное продолжение**

- [OpenAI Agents SDK — Human-in-the-loop](https://openai.github.io/openai-agents-python/human_in_the_loop/) — откройте разделы **How the approval flow works** и **Long-running approvals**: `interruptions`, сериализация `RunState`, approve/reject и продолжение в другом процессе.
- [LangGraph — Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) — прочитайте **Pause using interrupt** и **Rules of interrupts**: durable checkpointer, `thread_id`, повторный запуск узла и требование идемпотентности побочных эффектов до паузы.
- [Claude Agent SDK — Handle approvals and user input](https://code.claude.com/docs/en/agent-sdk/user-input) — разделы **Handle tool approval requests**, **Respond to tool requests** и **Limitations** показывают callback `canUseTool`, решения approve/edit/reject и ограничения долгого ожидания.

**Спроектировать границу полномочий**

- [Claude Agent SDK — Configure permissions](https://code.claude.com/docs/en/agent-sdk/permissions) — разделы **How permissions are evaluated**, **Allow and deny rules** и **Permission modes** помогают отделить детерминированную политику от запроса человеку и заметить опасные режимы авторазрешения.
- [MCP Specification — Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#user-interaction-model) — сопоставьте **User Interaction Model** и **Security Considerations**: клиент показывает точный вызов и запрашивает подтверждение, а сервер всё равно валидирует вход и права доступа.
- [MCP — Tool Annotations as Risk Vocabulary](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/) — разделы **What Tool Annotations Are**, **What Annotations Can Do** и **What Annotations Can’t Do** объясняют `readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint` и почему эти подсказки не заменяют enforcement.
- [OWASP — LLM06:2025 Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/) — в **Prevention and Mitigation Strategies** свяжите HITL с минимальными функциями и правами, исполнением в контексте пользователя и повторной серверной авторизацией.

**Сравнить HITL с другими guardrails**

- [OpenAI Agents SDK — Guardrails](https://openai.github.io/openai-agents-python/guardrails/) — разделы **Tool guardrails** и **Tripwires** показывают синхронную детерминированную проверку вызова; сравните её с сохраняемой паузой на человеческое решение.
- [NVIDIA NeMo Guardrails — Guardrail Types](https://docs.nvidia.com/nemo/guardrails/latest/about-nemo-guardrails-library/rail-types) — карта input, retrieval, dialog, execution и output rails помогает выбрать место проверки, не называя любой фильтр HITL.

---
**Часы:** ~7 · **DoD:** 12 поведенческих тестов зелёные; risky action сохраняет interruption при `executor calls == 0`; approve/reject переживают restart; changed/expired/consumed approval не исполняется; server deny сохраняется после human approve; `executing` требует reconciliation; личный action проходит через runtime/MCP 7.1 и policy 6.5; `approval-control-record.md` заполнен и содержит handoff в 7.4. ✅ **Урок готов**
