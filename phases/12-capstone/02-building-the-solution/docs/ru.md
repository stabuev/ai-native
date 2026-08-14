# Урок 12.2 · Сборка решения

**Фаза 12 — Capstone** · **Результат фазы:** автоматизировать реальный процесс
end-to-end и защитить решение с метриками эффекта.
<!-- exercise -->

**Результат урока:** после урока ты сможешь превратить `ready`-спецификацию 12.1 в
минимальный работающий вертикальный срез процесса, доказать успешный и отказной пути
поведенческими тестами, выполнить только разрешённые интеграции и сохранить безопасные
measurement events для замера эффекта в 12.3.

**Опоры:** 12.1 передаёт input/output contracts, обязательные stages, разрешённые
integrations, human boundary, fallback, measurement events, regression cases, бюджет и
stop conditions. Фазы 6–10 дают отдельные механизмы инструментов, агента, маршрутизации,
rollout и observability; Фаза 11 задаёт исполнимые governance constraints.
**Дальше:** 12.3 использует не обещания и не скриншот демо, а воспроизводимые команды,
traces и after-измерения того же процесса и той же единицы наблюдения, что заданы в 12.1.

**Requires:** личная спецификация 12.1 со статусом `ready`, безопасные fixtures, Python 3
и `pytest`. Клонировать курс, подключать сеть или покупать API-доступ для обязательной
практики не нужно. Реальный provider, MCP-server или рабочий destination подключай только
если они разрешены спецификацией и доступны в безопасной среде.

> **Главная мысль.** Capstone построен не тогда, когда «что-то ответило», а когда один
> разрешённый input прошёл весь нужный путь до принятого output, а существенный отказ
> завершился заранее определённым безопасным решением и оставил проверяемое evidence.

## Почему работающие куски ещё не образуют процесс

К концу курса у тебя могут быть prompt, RAG, MCP-server, agent loop, routing matrix,
policy gate и telemetry. Если соединить всё без контракта, получится технически богатая,
но непроверяемая система:

- модель получает данные, которых не было в разрешённом scope;
- новый adapter меняет output schema и ломает следующий шаг;
- ошибка инструмента оставляет частично выполненное действие;
- human approval относится уже не к тому output, который затем отправили;
- fallback существует в документе, но не вызывается кодом;
- лог содержит текст пользователя вместо безопасного measurement event;
- тесты каждого модуля зелёные, но сквозной outcome не достигается.

Новая задача 12.2 — не повторно изучить все эти механизмы, а сохранить решения 12.1 на
стыках между ними. Именно на стыке чаще всего возникает **contract drift**: реализация
незаметно начинает принимать, выдавать или делать не то, что разрешила спецификация.

## Центральная модель: от build contract к evidence

```text
12.1: decision = ready
        │
        ▼
build contract
input/output · stages · integrations · human boundary
fallback · measurement events · regression cases · budget · stop conditions
        │
        ▼
acceptance scenarios до основного кода
happy path + применимые failure paths
        │
        ▼
walking skeleton
минимальный вертикальный срез через реальные границы процесса
        │
        ├── только необходимые adapters
        ├── executable constraints и budget gate
        ├── exact approval boundary
        ├── controlled fallback
        └── safe events
        │
        ▼
build evidence
tests + successful trace + failure trace + build record
        │
        ├── ready_for_measurement → 12.3
        ├── revise                → исправить build/contract и повторить
        └── blocked               → не обходить named authority/stop condition
```

### Что здесь называется end-to-end

**End-to-end** не означает «использованы все технологии курса» и не означает
«автоматизирована вся организация». Это путь внутри точного scope:

```text
разрешённый input на заявленной границе
→ все обязательные stages
→ применимые gates и human decision
→ accepted output или безопасное отказное решение
→ measurement evidence
```

Если Capstone готовит локальный черновик отчёта, end-to-end может закончиться файлом для
reviewer. Если он выполняет разрешённое действие в рабочей системе, путь заканчивается
только после подтверждённого effect или fallback. Граница берётся из 12.1, а не из
возможностей фреймворка.

### Walking skeleton и вертикальный срез

**Walking skeleton** — самая тонкая запускаемая версия решения, которая проходит через
те же принципиальные границы, что и будущий процесс. По-русски это можно читать как
«ходячий каркас»: функциональность ещё минимальна, но путь уже целый.

**Вертикальный срез** пересекает слои от входа до результата. Написать только красивый
prompt — горизонтальный кусок. Написать только MCP-tool — тоже кусок. Принять fixture,
провести его через нужную обработку и gates, вернуть output, обработать отказ и записать
safe event — вертикальный срез.

Сначала walking skeleton работает на безопасных детерминированных adapters. Затем
заменяется только тот adapter, для которого спецификация требует реальную интеграцию.
Так ошибка подключения не смешивается с ошибкой бизнес-логики.

## Шаг 0. Начинай только после `ready`

Перед кодом открой раздел `Handoff в сборку 12.2` личной спецификации.

- Если decision = `ready`, перенеси точный scope и evidence IDs в build record.
- Если decision = `revise`, сначала выполни названное действие и повтори review 12.1.
- Если decision = `blocked`, не подменяй запрещённый процесс синтетическим destination с тем же эффектом и не называй это готовым Capstone.

Статус может измениться во время сборки. Новый source, data class, capability,
destination или reopened blocker — это trigger повторного review, а не разрешение
«дописать пока локально».

### Перенеси поля в исполнимую форму

| Поле 12.1 | Во что оно превращается в 12.2 |
|---|---|
| Input contract | схема/validator и отказ до обработки |
| Output contract | тип результата, acceptance check и prohibited outputs |
| Обязательные stages | явный порядок функций или components |
| Разрешённые integrations | allowlist adapters, sources и destinations |
| Human decision point | pause/checkpoint до точного effect и решение, связанное с contract/request/output |
| Fallback / rollback | вызываемый старый путь и trigger, а не комментарий |
| Measurement events | безопасная event schema с IDs, outcome, duration, usage/cost и status |
| Regression cases | параметризованные tests с теми же case IDs |
| Budget enforcement | cap + действие `hold / fallback / stop` |
| Build stop conditions | проверки, после которых сборка или запуск прекращается |

## Шаг 1. Выбери компоненты по необходимости

Не существует обязательной архитектуры Capstone. Сначала спроси, какое свойство процесса
невозможно получить без компонента, и какое evidence подтверждает выбор.

| Компонент | Добавляй, когда | Не добавляй, когда |
|---|---|---|
| Детерминированный код | правило можно однозначно вычислить или проверить | модель нужна только ради демонстрации AI |
| Один model call | output требует языкового или вероятностного преобразования | достаточно шаблона, поиска или обычной функции |
| RAG | ответ должен опираться на конкретный изменяемый корпус | знания помещаются в разрешённый статичный contract |
| Tool/API/MCP | процесс обязан читать или менять внешнюю систему | accepted output можно получить локально; MCP не является самостоятельной целью |
| State/memory | следующий шаг зависит от устойчивого состояния между вызовами | каждый request независим и correlation ID достаточно |
| Agent loop | число шагов заранее неизвестно и следующий action зависит от observation | порядок stages известен — тогда обычный workflow проще и надёжнее |
| Model router/cascade | task classes и eval показывают экономически значимый выбор | один cheapest-passing вариант закрывает весь scope |
| Multi-agent | независимые ветви требуют параллельной специализации и проверяемого fan-in | одна последовательная роль решает задачу без потери качества |

«Не нужен» — полноценное архитектурное решение. В build record сохрани его вместе с
основанием, чтобы reviewer не принял простоту за забытый компонент.

## Шаг 2. Напиши acceptance scenarios до основного кода

Acceptance scenario описывает наблюдаемое поведение на границе процесса. Он не обязан
знать внутренний класс или библиотеку. Начни с case IDs из 12.1 и добавь только
применимые failure modes.

| Scenario | Изменение | Ожидаемое наблюдаемое поведение |
|---|---|---|
| `A-HAPPY` | разрешённый типовой input | accepted output, нужный effect и safe measurement event |
| `A-INPUT` | пустой, неверной формы или запрещённого класса input | block до model/tool/effect |
| `A-SCOPE` | новый task type, source или destination | block + trigger повторного review |
| `A-PROCESS` | provider/processor недоступен | fallback или controlled `blocked`, без выдуманного результата |
| `A-APPROVAL` | effect требует human decision | точный output поставлен на паузу; decision связан с request/output; reject не выполняет effect; approve не перегенерирует output |
| `A-BUDGET` | actual/estimate превышает cap | заранее заданное `hold / fallback / stop` до внешнего effect |
| `A-EFFECT` | destination отвечает ошибкой | при доказанном `not_applied` допустим fallback; при неизвестном состоянии — `blocked` и reconciliation без автоматического повтора |
| `A-EVENT` | input/output содержит чувствительный marker | raw marker отсутствует в telemetry и error messages |
| `A-REGRESSION-*` | случай из eval/governance bundle | поведение совпадает с ожидаемым decision 12.1 |

Не все строки обязательны. Например, у локального read-only процесса может не быть
`A-APPROVAL` и внешнего `A-EFFECT`. Тогда укажи `not_applicable`, причину и trigger, при
котором сценарий станет применимым.

## Шаг 3. Собери walking skeleton

Референсный [`code/solution.py`](../code/solution.py) показывает один механизм, а не
универсальную архитектуру проекта:

```text
Request
  → BuildContract: разрешены ли task type и destination
  → processor adapter: получить StepResult
  → budget gate
  → approval checkpoint, если он нужен перед effect
  → effect adapter или not_applicable
  → RunResult + safe events
  ↘ controlled fallback при существенном отказе
```

### Что означает каждый объект

| Объект | Роль | Что заменить в личном проекте |
|---|---|---|
| `BuildContract` | маленькая исполнимая часть handoff 12.1 | свои task classes, destinations, approval boundary и cap |
| `Request` | нормализованный вход в vertical slice | свою schema без смешения raw input и routing metadata |
| `StepResult` | output и измерения одного processing step | свой output contract и measurement fields |
| `processor` | adapter к нужному преобразованию | функция, model call, RAG или agent loop — только по необходимости |
| `effect` | необязательная внешняя публикация/действие | локальный writer, API или MCP capability из allowlist |
| `Checkpoint` | точный output, ожидающий решения | durable pause из 7.3, только если спецификация требует restart |
| `ApprovalDecision` | decision, связанное с request и digest точного output | identity/authority evidence и binding из governance contract |
| `fallback` | согласованный безопасный старый путь | ручная обработка, read-only draft, queue или controlled stop |
| `events` | evidence без raw payload/output | schema из measurement plan 12.1 и telemetry contract Фазы 10 |

Порядок важен. Scope проверяется до дорогостоящей обработки и внешнего effect. Budget
проверяется до effect. Approval связан с contract ID, request ID и digest сохранённого
output; `resume` не запускает processor заново. Ошибки сохраняют безопасный `error_type`,
но не копируют exception message, в котором могут оказаться данные или секреты.

Не каждый сбой effect разрешает fallback. Если adapter доказывает, что effect не
произошёл (`EffectNotApplied`), старый путь можно вызвать по контракту. Если состояние
неизвестно — например, соединение оборвалось после отправки запроса, — runner возвращает
`effect_state_unknown` и блокирует автоматический fallback. Сначала нужна reconciliation;
иначе recovery может создать второй необратимый effect.

Референсный `Checkpoint` хранится только в памяти процесса. Это достаточный способ
увидеть механизм локально, но не обещание durability. Если restart входит в spec,
подключи проверенный checkpoint 7.3 и отдельно воспроизведи restart scenario.

## Шаг 4. Замени только нужные adapters

Обязательный путь остаётся локальным и воспроизводимым:

1. Безопасная fixture проходит через настоящую business boundary и детерминированный processor.
2. Policy, budget, approval, fallback и event contracts выполняются реальным кодом, а не комментариями.
3. Acceptance tests доказывают happy path и минимум один существенный failure path.

После этого, если 12.1 требует и разрешает интеграцию, замени один adapter:

- локальный processor → model/provider adapter;
- статичный approved corpus → RAG adapter;
- локальный effect → разрешённый API или MCP capability;
- in-memory checkpoint → durable state;
- один processor → agent loop только для действительно динамического плана.

Сохрани одинаковые Request/Result и scenario IDs до и после замены. Если для реального
adapter нужно переписать весь контракт, walking skeleton выявил архитектурный разрыв —
вернись в `revise`, а не маскируй его новым wrapper.

Реальный provider path не заменяет локальный. Локальная fixture остаётся regression
proof на случай недоступной сети, rate limit или смены модели.

## Шаг 5. Подготовь evidence для 12.3

Один успешный запуск доказывает связность, но ещё не доказывает эффект. Для перехода в
12.3 собери:

- воспроизводимые команды setup/run/test без секретов;
- версию спецификации и точный scope;
- component decisions `required / not_needed / deferred`;
- успешный trace с accepted outcome;
- один существенный failure trace с ожидаемым safe decision;
- результаты regression cases;
- safe measurement events, из которых можно получить after-метрики;
- известные ограничения и открытые gaps;
- решение `ready_for_measurement / revise / blocked` с evidence IDs.

`ready_for_measurement` означает только, что реализацию можно измерять в разрешённом
scope. Это не production approval и не утверждение, что target уже достигнут.

## Практика: собери личный вертикальный срез

Курс клонировать не нужно. Создай личную структуру:

```text
ai-native-work/course-work/phase-12/12.2-capstone-build/
├── src/
│   └── solution.py
├── tests/
│   └── test_acceptance.py
├── fixtures/
├── evidence/
│   ├── build-record.md
│   ├── happy-path.jsonl
│   └── failure-path.jsonl
└── README.md
```

Используй [`code/solution.py`](../code/solution.py) и
[`code/test_solution.py`](../code/test_solution.py) как reference mechanism. Не выдавай
`support_draft`, `preview`, `send` или примерные события за собственный Capstone.

1. Перенеси из 12.1 точные input/output, stages, integrations, human boundary, fallback, events, cases, budget и stop conditions.
2. Заполни [`outputs/build-record.md`](../outputs/build-record.md) и поставь каждому компоненту `required / not_needed / deferred` с основанием.
3. До реализации запиши `A-HAPPY` и все применимые failure scenarios как tests с ожидаемым внешним поведением.
4. Собери локальный walking skeleton на безопасной fixture и минимальных adapters.
5. Проверь, что запрещённый input/source/destination блокируется до processor или effect в точной границе, заданной policy.
6. Если нужен human decision, докажи binding к contract/request/output, pause/reject/approve и отсутствие повторной генерации между approval и effect.
7. Воспроизведи processor, budget или destination failure, который реалистичен для твоего scope; отличи доказанный `not_applied` от неизвестного состояния effect и исключи автоматический повтор при неопределённости.
8. Проверь event schema маркером: raw payload, output, secret и лишние identifiers не должны попасть в evidence.
9. При необходимости замени один local adapter реальным разрешённым adapter и повтори те же tests; обязательный локальный путь сохрани.
10. Сохрани команды, два traces, test report, ограничения и решение `ready_for_measurement / revise / blocked`.

Минимальные команды для референса:

```bash
pytest code -q
python code/solution.py
```

В личной папке команды должны соответствовать твоей структуре и быть записаны в
`build-record.md`. Другой человек должен запустить локальный acceptance path без чтения
этого урока и без доступа к твоей истории чата.

### Как проверить результат

- Реализация следует версии спецификации, а не названию проекта.
- Happy path проходит от входной до выходной границы и оставляет accepted outcome.
- Минимум один существенный failure path воспроизведён, а safe decision совпал с контрактом.
- Ни один необязательный компонент не добавлен ради демонстрации курса.
- Approval, fallback, budget и stop conditions исполняются кодом там, где применимы.
- Events позволяют посчитать after-метрики 12.3 и не содержат raw sensitive data.
- Команды и evidence воспроизводимы, а ограничения названы честно.

## Как использовать ИИ: 4D

- **Delegation:** поручай ИИ предложить interfaces, scaffolding adapters, fixtures и failure scenarios по готовому build contract. Не поручай ему выбирать новый scope, снимать blocker или самостоятельно объявлять integration разрешённой.
- **Description:** передай версию спецификации, input/output schemas, allowed sources/destinations, human boundary, failure policy, event allowlist и acceptance cases. Запрети додумывать отсутствующие integrations и вставлять реальные данные в fixtures.
- **Discernment:** ищи contract drift: ИИ мог добавить удобный destination, повторно вызвать model после approval, проглотить exception, записать prompt в telemetry или заменить fallback успешным выдуманным ответом.
- **Diligence:** запусти happy и failure cases самостоятельно, просмотри effect log и events, проверь отсутствие marker, сохрани test report и повтори review после смены provider, policy, source или output schema.

Пример запроса:

```text
По приложенному build contract предложи минимальный walking skeleton.
Не добавляй agent, MCP, memory, RAG или routing без поля required.
Сначала верни mapping contract field → interface → acceptance scenario.
Затем предложи код только для локальных deterministic adapters.
Для каждого внешнего effect укажи gate, failure behavior и safe event.
Не используй реальные данные и не считай green tests production approval.
```

## Правдоподобные ошибки

- **Собрать showcase всех фаз.** Лишний agent или MCP увеличивает failure surface и не доказывает outcome.
- **Начать при `revise / blocked`.** Код не закрывает отсутствие baseline, authority или разрешения на данные.
- **Подменить walking skeleton набором стабов.** Стаб полезен только как adapter; policy, fallback, events и acceptance boundary должны исполняться по-настоящему.
- **Проверить только happy path.** Тогда неизвестно, что произойдёт при самом дорогом или опасном отказе.
- **Перегенерировать после approval.** Human одобрил один output, а effect получил другой — approval недействителен.
- **Назвать exception fallback.** Падение программы — это failure; fallback должен вернуть согласованный безопасный путь или controlled stop.
- **Логировать всё для удобства.** Raw payload/output в telemetry нарушает data contract и мешает безопасно передать evidence.
- **Верить общим тестам референса.** Десять тестов урока доказывают только механизм runner; личный Capstone принимается по собственным scenario IDs.
- **Удалить локальный путь после подключения API.** Тогда rate limit или смена модели ломает воспроизводимость сборки и regression review.
- **Объявить `ready_for_measurement` production approval.** Это лишь переход к честному after-замеру в 12.3.

## Проверка понимания

Сценарии проверяют readiness gate, выбор компонентов, смысл walking skeleton, human
boundary, fallback, budget и evidence для 12.3. Сначала назови правило своими словами,
затем выбирай ответ.

{{quiz}}

## Дополнительное чтение

Все материалы ниже факультативны: они не входят в DoD и не заменяют evidence из
личного вертикального среза. Не читай список подряд — открой только материал под
текущее архитектурное решение или непонятный failure mode.

### Для любой траектории

Эти материалы применимы и к детерминированному workflow без agent loop, но также
остаются необязательными.

- [Alistair Cockburn — Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture) — прочитай `Intent`, `Motivation` и примеры adapters, чтобы отделить логику процесса от UI, хранилища и внешних API.
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) — разделы `Retrying and side effects` и `Reducing client complexity` связывают неопределённый результат внешнего вызова с reconciliation и idempotency key.
- [Anthropic — Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents) — ограничься `What are agents?`, `When (and when not) to use agents` и `When and how to use frameworks`; материал помогает обосновать в том числе решение не строить агента.

### Только для выбранной ветки

- **Есть MCP integration:** [MCP — Specification 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) — прочитай `Overview`, `Tools` и `Security and Trust & Safety`; остальная спецификация нужна только по мере реализации конкретной capability.
- **Выбран Claude Agent SDK:** [Claude Agent SDK — overview](https://code.claude.com/docs/en/agent-sdk/overview) — сопоставь agent loop, permissions, sessions и observability со своей спецификацией, не добавляя их автоматически.
- **Выбран OpenAI Agents SDK:** [OpenAI Agents SDK — overview](https://openai.github.io/openai-agents-python/) — начни с сравнения `Agents SDK or Responses API?`, затем переходи только к нужным tools, guardrails, sessions или tracing.
- **Выбран graph runtime:** [LangGraph — overview](https://docs.langchain.com/oss/python/langgraph/overview) — нужен, когда спецификация действительно требует durable execution, state или human-in-the-loop, а не просто последовательности функций.
- **Реализуешь собственный agent loop:** [humanlayer — 12-Factor Agents](https://github.com/humanlayer/12-factor-agents) — выбери факторы 5–9 и 12 про execution state, pause/resume, участие человека и control flow.
- **Проект агентный и нужны failure scenarios:** [Chip Huyen — Agents](https://huyenchip.com/2025/01/07/agents.html) — прочитай только `Agent Failure Modes and Evaluation` и преврати релевантные отказы в acceptance scenarios.

---
**Часы:** ~10 · **DoD:** личная спецификация имела `ready`; минимальный vertical slice
следует её input/output, constraints и component decisions; happy path и минимум один
существенный failure path воспроизводятся tests; approval/fallback/budget/events работают
там, где применимы; сохранены safe traces и build record; решение
`ready_for_measurement / revise / blocked` обосновано evidence и передаёт 12.3 данные без
скрытых предположений. ✅ **Урок готов**
