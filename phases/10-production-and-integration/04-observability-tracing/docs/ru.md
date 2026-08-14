# Урок 10.4 · Трейс AI-запроса: причинный путь и безопасная диагностика

**Фаза 10 — Production и интеграция** · **Результат фазы:** встроить ИИ в рабочий инструмент и доказательно управлять rollout, расходом и диагностикой отдельного запроса.
<!-- exercise -->

**Результат урока:** для одного безопасного rollout-scoped `request_id` построить связанный **trace** —
причинное дерево выполнения — с уникальными идентификаторами его шагов (**spans**),
разрешёнными metadata и наблюдаемым статусом ошибки; по этому дереву локализовать failed
step и реальное узкое место, а затем описать перенос того же контракта в выбранную
систему наблюдаемости.

**Опоры:** structured trace и диагностика agent run из 7.4, trajectory eval из 7.5,
safe event, `request_id`, `rollout_segment` и `rollout_id` из 10.1,
health-сигналы из 10.2, usage ledger и
`manifest_fingerprint` из 10.3. Обязательная практика работает офлайн на Python 3 и
`pytest`, без ключей и сети. Реальный backend нужен только для необязательного переноса.

**Это финал Фазы 10.** В 7.4 ты получал готовый trace и искал первое доказуемое
нарушение инварианта. Теперь решим предшествующую production-задачу: как породить trace,
которому можно доверять, связать его с остальными evidence запроса и не превратить
диагностику в новую утечку данных.

> **Главная мысль.** Trace полезен не потому, что содержит всё, а потому, что сохраняет
> причинный путь, безопасные признаки и связь с конкретным запросом.

## От агрегата к одному запросу

Представь rollout функции `ticket_triage`. Монитор 10.2 показывает:

```text
served p95 = 4.2 s
failed rate = 0.3%
decision = continue
```

Usage ledger 10.3 показывает допустимый cost per request. Но пользователь сообщает:
«Запрос `req-8421` отвечал девять секунд, а агент дважды сходил в один tool». По
агрегату нельзя восстановить путь именно этого запроса. Среднее и percentile описывают
группу; они намеренно скрывают детали отдельных выполнений.

Для `req-8421` нужен другой вид evidence:

```text
request req-8421
└─ invoke_agent ticket_triage           9.0 s от начала до конца
   ├─ retrieval                         1.2 s собственного времени
   ├─ execute_tool search_kb            0.5 s собственного времени · error=TimeoutError
   ├─ execute_tool search_kb            0.6 s собственного времени · retry
   └─ chat example-model-v1             6.1 s собственного времени
```

Теперь видно не только «долго», но и причинный путь: какой шаг был дочерним, где
произошла ошибка, был ли retry и какой внутренний шаг занял больше всего собственного
времени. Это **trace**, или трасса одного выполнения.

Trace не раскрывает скрытое рассуждение модели и сам по себе не доказывает качество
ответа. Он делает наблюдаемыми операции приложения: вызов модели, retrieval, tool,
retry, status и время. Качество результата по-прежнему проверяет eval из 7.5.

## Четыре сигнала — четыре разных вопроса

**Observability**, или наблюдаемость, — способность исследовать поведение системы по
сигналам, которые она создаёт во время работы. Это не название одного dashboard и не
синоним логирования.

| Evidence | Единица наблюдения | На какой вопрос отвечает |
|---|---|---|
| Safe event 10.1 | один request в rollout scope | Чем завершилось обслуживание: AI, fallback или failure? |
| Health metrics 10.2 | окно запросов | Rollout здоров в выбранном segment или пора hold/rollback? |
| Usage record 10.3 | один request + сводка | Сколько измерено и рассчитано, при каких условиях запуска? |
| Trace 10.4 | причинное дерево одного request | На каком внутреннем шаге ушло время или возникла ошибка? |

Ни один сигнал не заменяет остальные. Из длительности span нельзя восстановить точную
стоимость, из счёта — место отказа, а из trace одного запроса — частоту проблемы во всём
окне.

Связующим ключом остаётся `request_id`:

```text
safe event ───────────┐
health observation ──┤
usage record ─────────┼─ request_id=req-8421
trace report ─────────┘
       │
       ├─ rollout_segment + rollout_id → точный scope 10.1–10.2
       └─ manifest_fingerprint → условия запуска из 10.3
```

`trace_id` решает другую задачу: объединяет spans одного причинного дерева. Не заменяй
им `request_id`; один бизнес-запрос может пройти через несколько процессов и traces, а
один conversation — включать много запросов.

## Из чего состоит причинное дерево

### Trace ID, span ID и parent span ID

**Span** — запись одной наблюдаемой операции. В учебном контракте у неё есть:

- `trace_id` — общий 32-символьный hex ID всего trace;
- `span_id` — уникальный 16-символьный hex ID конкретного шага;
- `parent_span_id` — ID непосредственного родителя или `None` у корня;
- `operation` и безопасные attributes;
- начало, конец, длительность, `status` и безопасный `error_type`;
- `request_id`, `feature`, `task_class`, `rollout_segment`, `rollout_id` и `manifest_fingerprint` для связи с 10.1–10.3.

Родителем служит ID, а не имя. Два последовательных `execute_tool search_kb` имеют
одинаковое человекочитаемое имя, но разные `span_id`. Иначе retry невозможно отличить
от первого вызова, а дерево становится неоднозначным.

```text
span_id=1111  invoke_agent       parent=None
span_id=2222  execute_tool       parent=1111
span_id=3333  execute_tool       parent=1111   ← то же имя, другой шаг
```

Вложенность означает причинную связь, а не просто близость времени: дочерняя операция
запущена в контексте родительской. В production этот контекст может пересекать функции,
асинхронные задачи и сетевые границы. Учебный tracer реализует execution-local контекст
в одном Python-процессе; настоящий OpenTelemetry backend дополнительно распространяет
его между сервисами.

### Operation и attributes — разные вещи

`operation` — низкокардинальный тип шага: например, `invoke_agent`, `plan`, `retrieval`,
`chat` или `execute_tool`. Значений мало, поэтому по ним можно строить устойчивые
фильтры.

Attributes уточняют шаг:

```python
{
    "gen_ai.provider.name": "example_provider",
    "gen_ai.request.model": "example-model-v1",
}
```

Для tool безопасным признаком обычно будет стабильное имя `gen_ai.tool.name`, а не
сырые arguments. Для retrieval — настроечный `retrieval.top_k`, а не найденный документ.
Allowlist учебного tracer намеренно узок: новое поле сначала получает цель, owner,
правило доступа и retention — срок хранения — и только затем добавляется в схему.

Актуальные [OpenTelemetry semantic conventions for GenAI](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md)
используют операции вроде `invoke_agent`, `plan` и `execute_tool`, но пока имеют статус
**Development**. Поэтому production mapping нужно версионировать, а не считать вечным.

## Ошибка должна быть видна, её содержимое — не обязательно

Если tool выбросил `TimeoutError`, span завершается так:

```python
{
    "status": "error",
    "error_type": "TimeoutError",
}
```

Класс ошибки позволяет группировать timeout отдельно от validation failure. Текст
исключения в trace не нужен: он способен содержать URL с токеном, пользовательский текст
или ответ внешней системы.

`try/finally` всё ещё обязателен: span должен получить конец и покинуть текущий контекст
даже при исключении. Но одного `finally` недостаточно. Старый tracer закрывал шаг, не
оставляя признака, что тот завершился ошибкой; визуально failed tool выглядел успешным.

Исключение может быть обработано родителем:

```text
invoke_agent status=ok
├─ execute_tool status=error error_type=TimeoutError
└─ execute_tool status=ok                       ← безопасный retry
```

Это не противоречие. Корневой workflow завершился, но trace сохраняет внутренний failure.
Диагностический report поэтому перечисляет failed spans отдельно, даже если ошибка была
перехвачена.

## Почему самый долгий span — почти всегда неправильный ответ

У span есть две длительности:

- **inclusive duration** — всё время от начала до конца, включая детей;
- **exclusive duration** — собственное время span, не покрытое прямыми детьми.

Если `invoke_agent` длился 9 секунд и содержит все внутренние шаги, он почти неизбежно
окажется самым длинным по inclusive duration. Назвать его bottleneck — значит повторить
вопрос «агент медленный», а не локализовать причину.

Пример:

| Span | Inclusive | Дети внутри | Exclusive |
|---|---:|---:|---:|
| `invoke_agent` | 9.0 s | 8.2 s | 0.8 s |
| `retrieval` | 1.2 s | 0 | 1.2 s |
| `execute_tool` | 0.9 s | 0 | 0.9 s |
| `chat` | 6.1 s | 0 | **6.1 s** |

Учебный `bottleneck()` исключает корень и сравнивает **exclusive duration** внутренних
spans. Для параллельных детей их пересекающиеся интервалы объединяются, а не складываются
дважды. Это локальная эвристика, не полный анализ **critical path** — самой длинной
причинно связанной цепочки операций, — но она честно отвечает на вопрос практики: какой
внутренний шаг забрал больше всего собственного времени.

## Почему обычного общего стека недостаточно

В синхронном коде стек работает естественно:

```text
вход invoke_agent → [invoke_agent]
вход retrieval    → [invoke_agent, retrieval]
выход retrieval   → [invoke_agent]
```

Но агент способен запустить два tools параллельно. Если обе задачи изменяют один общий
список, второй tool может случайно стать ребёнком первого. Получится ложная причинность.

`ContextVar` хранит текущий неизменяемый tuple spans отдельно для каждого execution
context. Асинхронные задачи наследуют родительский `invoke_agent`, но изменения одной
ветки не становятся стеком другой:

```text
invoke_agent
├─ execute_tool search_a
└─ execute_tool search_b
```

Учебный tracer не реализует передачу заголовков между процессами, **sampling** — выбор
подмножества traces для хранения — или **exporter**, который отправляет записи в
backend. При переносе это отдаётся SDK и **collector** — промежуточному компоненту,
который принимает и маршрутизирует телеметрию; смысл идентификаторов, status и data
policy сохраняется.

## BUILD IT: correlation-aware tracer

Скопируй со страницы `tracer.py` и `test_tracer.py` в свою папку
`course-work/10.4/` либо реализуй контракт самостоятельно. Нужны только Python 3 и
`pytest`.

### 1. `Tracer(...)`

Конструктор принимает:

- обязательный request envelope: `request_id`, `feature`, `task_class`, `rollout_segment`, `rollout_id`;
- 16-символьный `manifest_fingerprint` из 10.3;
- подменяемые `clock` и `id_factory` для детерминированной проверки;
- один экземпляр соответствует одному request, одному `trace_id` и одному root span.

### 2. `span(operation, attributes=None)`

Контекст-менеджер должен:

- принять только известную operation и attributes из safe allowlist;
- выдать уникальный `span_id`, унаследовать `trace_id` и найти `parent_span_id` из текущего `ContextVar`;
- всегда записать `end` и `duration`;
- при исключении записать `status="error"` и только имя класса в `error_type`, затем пробросить исключение дальше;
- не допустить второго root span в том же tracer.

### 3. `exclusive_duration(span)` и `bottleneck()`

`exclusive_duration` вычитает объединённые интервалы прямых детей. `bottleneck()`
рассматривает завершённые внутренние spans, но не root envelope.

### 4. `report()`

Report возвращает correlation fields, `root_status`, отдельный признак
`has_failed_spans`, полную длительность root, локализованный bottleneck и список failed
spans с безопасными `error_type`. Generic `status` намеренно отсутствует: успешный root
может содержать обработанный failed child, а request-status `ok/degraded/failed` остаётся
истиной integration boundary 10.1. Report не копирует raw content, не рассчитывает
стоимость и не объявляет ответ качественным.

**Готово, когда** 23 behavioral checks зелёные. Они проверяют IDs и parenthood,
повторяющиеся имена, rollout-scoped correlation с 10.1/10.3, разделение root/child и request status, inclusive/exclusive time, error status,
восстановление контекста, запрет raw content и неизвестных attributes, числовые
инварианты, один root и две параллельные ветки.

```bash
python -m pytest course-work/10.4/test_tracer.py -q
python course-work/10.4/tracer.py
```

Внизу, в [«Исходниках урока»](#lesson-files), доступны тесты и эталон. При любом из трёх
путей — самостоятельная реализация, сверка с решением или делегирование ИИ — объясни,
почему два одинаковых имени не означают один span и почему inclusive duration корня не
локализует bottleneck.

## Перенос в observability-backend

Не начинай перенос со списка платформ. Сначала зафиксируй контракт одной feature:

1. Выбери feature, rollout segment/ID и `request_id`, которые уже проходят через boundary 10.1.
2. Назови root operation и 3–6 внутренних операций, меняющих диагностическое решение.
3. Для каждой operation сопоставь имя и attributes со схемой выбранного SDK.
4. Передай request envelope как correlation metadata, а `manifest_fingerprint` — как ссылку на условия запуска 10.3.
5. Если один request содержит несколько model calls, свяжи каждый usage line item 10.3 с `span_id` или отдельным `attempt_id`; не вычисляй стоимость из duration.
6. Оставь raw input/output, tool arguments/results и exception message выключенными, пока для них нет отдельной цели, redaction, доступа и retention.
7. Проведи успешный запрос, перехваченную ошибку и параллельные ветки.
8. Убедись, что trace находится по `request_id` внутри правильного rollout scope, failed span виден, а usage/cost сверяется через ledger, а не вычисляется из duration.

Phoenix, LangSmith, Langfuse и другие продукты отличаются SDK, хранением, evals и
интерфейсом. Это ветки реализации, а не разные определения trace. Если инструмент
автоматически пишет prompts или tool payloads, сначала измени настройки сбора, а не
принимай defaults как политику данных.

## SHIP IT: tracing plan

**Артефакт:** [`outputs/tracing-plan.md`](../outputs/tracing-plan.md)

План заменяет старый skill, который просто копировал учебный tracer и быстро разошёлся
с исходником. Новый артефакт нужен не агенту-команде, а команде эксплуатации: он
фиксирует, какие spans и поля будут создаваться, как найти trace, что намеренно не
собирается и какое действие следует из диагноза.

План принят, когда другой человек может без чтения учебного кода:

- найти trace по `request_id` и связать его с safe event, usage record и manifest;
- отличить повтор operation от повторного span по IDs;
- увидеть failed step без доступа к тексту исключения;
- проверить вычисление bottleneck и не выбрать root только из-за inclusive time;
- назвать sampling, retention, доступ, owner и поведение при отказе exporter;
- воспроизвести success, handled failure и concurrent branches;
- передать перечень trace-данных в классификацию и политику хранения урока 11.1.

## PHASE CHECKPOINT: собери evidence bundle Фазы 10

Trace завершает диагностический слой, но сам по себе не доказывает результат фазы. Для
**одной и той же** feature, task class, rollout segment и rollout ID собери четыре
связанных evidence:

| Слой | Артефакт | Что должно совпасть |
|---|---|---|
| Integration | `outputs/integration-plan.md` 10.1 | output/fallback contract, request envelope и rollback gates |
| Monitoring | `outputs/monitoring-plan.md` 10.2 | тот же rollout scope, окно, policy, snapshot и выполненное decision |
| Usage | `outputs/telemetry-plan.md` 10.3 | тот же scope, request records/line items, rate cards, manifest и reconciliation |
| Trace | `outputs/tracing-plan.md` 10.4 | request lookup, spans, safe export и связь с manifest/usage |

Bundle принят, когда можно выбрать один `request_id` из monitoring snapshot, найти его
safe event, usage evidence и trace; объяснить различие их статусов; показать фактически
выполненное `continue`, `hold` или `rollback`; передать единый перечень собираемых,
передаваемых и хранимых данных в 11.1. Отдельные заполненные шаблоны без общей feature и
scope не закрывают результат фазы.

## 4D и ответственность

- **Delegation:** ИИ может предложить instrumentation mapping и код adapter; владелец процесса определяет диагностический вопрос, обязательные spans и допустимые данные.
- **Description:** передай AI точный rollout-scoped correlation contract, allowlist, правила parenthood, root/child status, inclusive/exclusive time и acceptance scenarios.
- **Discernment:** проверь, не стал ли root ложным bottleneck, не перепутаны ли одинаковые имена, не потерян ли context в параллельной ветке и не попал ли raw content.
- **Diligence:** воспроизведи success и failure, сверь trace с safe event и ledger, зафиксируй mapping версии стандарта, sampling, retention, доступ и владельца.

## Частые ошибки

- **Заменить metrics traces.** Trace одного request локализует путь, но не показывает частоту проблемы в rollout window.
- **Использовать имя как parent.** Повторные `chat` и `execute_tool` становятся неразличимыми; нужны уникальные IDs.
- **Объявить root bottleneck.** Его inclusive time включает детей; сравнивай внутренние spans по exclusive time или анализируй critical path.
- **Закрыть span, но не записать failure.** `finally` сохраняет длительность, однако без status и error type упавший tool выглядит успешным.
- **Назвать любой failed child статусом request.** Обработанная ошибка остаётся в `failed_spans`, но итоговый `ok/degraded/failed` определяет boundary 10.1, а не trace report.
- **Сохранить exception message или tool payload.** Для группировки достаточно безопасного класса и metadata; содержимое требует отдельной data policy.
- **Считать общий mutable stack контекстом.** Параллельные ветки загрязняют parenthood друг друга; нужен execution-local context и propagation между сервисами.
- **Скопировать все defaults backend.** Автоматическая instrumentation может включать opt-in content; проверяй фактический payload exporter.
- **Считать trace объяснением мышления модели.** Он показывает наблюдаемые операции приложения, а не скрытое reasoning и не качество ответа.
- **Вычислять cost из duration.** Точное usage и rate card принадлежат ledger 10.3; duration отвечает на другой вопрос.

## ПРОВЕРЬ СЕБЯ

Сценарии проверяют диагностику, correlation и data policy, а не названия методов.

{{quiz}}

## Дополнительное чтение

Все материалы ниже необязательны. Сначала выберите один источник про стандарт, затем — только ветку своего backend или отдельную задачу про sampling и privacy. Читать весь список не нужно.

### Если уточняете переносимый tracing-контракт

- [OpenTelemetry — Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/) — откройте **SpanContext**, **Span Creation** и **Span operations**. Сопоставьте правила для `trace_id`, `span_id`, parent/root и завершения span с учебным tracer; отдельно запишите, за что отвечает SDK, а за что — код приложения.
- [OpenTelemetry — Semantic Conventions for GenAI agent and framework spans](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md) — сравните **Invoke agent internal span**, **Plan span** и **Execute tool span** с операциями своего runtime. Спецификация пока имеет статус Development, поэтому зафиксируйте выбранную версию или commit в tracing plan, а не считайте текущие имена вечным контрактом.

### Если проектируете data policy и sampling

- [OpenTelemetry — Semantic Conventions for GenAI client spans](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md) — разберите **Capturing instructions, inputs, and outputs** и предупреждения для input/output, system instructions и tool definitions. Сопоставьте opt-in поля со своей allowlist и письменно укажите, какие поля останутся выключенными и почему.
- [OpenTelemetry Demo — Tail Sampling by Service Criticality](https://opentelemetry.io/docs/demo/sample-configurations/tail-sampling-service-criticality/) — изучите **Collector Configuration** и **How It Works**. Адаптируйте пример так, чтобы сохранять ошибки и медленные критичные traces, а затем опишите, как sampling меняет полноту данных; это пример политики, а не универсальная настройка.

### Если переносите контракт в конкретный backend

Выберите только один backend и проверяйте фактически экспортируемый payload: учебная allowlist важнее полей, которые автоматически собирает tutorial или SDK.

- [Phoenix — Your First Traces](https://arize.com/docs/phoenix/tracing/tutorial/your-first-traces) — начните с **Grouping Operations with Parent Spans** и воспроизведите root/child-структуру урока. До отправки рабочих данных перехватите экспорт и проверьте каждый attribute по своей allowlist, особенно inputs и outputs.
- [LangSmith — Observability quickstart](https://docs.langchain.com/langsmith/observability-quickstart) и [Prevent logging of sensitive data](https://docs.langchain.com/langsmith/mask-inputs-outputs) — сначала воспроизведите вложенные runs, затем примените **Hide inputs and outputs**, **Hide metadata** или **Custom transformation** до сетевой отправки. Результат должен сохранить структуру trace, но не содержимое запроса.
- [Langfuse — What does a good trace look like?](https://langfuse.com/docs/observability/best-practices) и [Masking sensitive LLM data](https://langfuse.com/docs/observability/features/masking) — сравните границы trace/request/session и глубину вложенности, затем настройте **Configure masking**. Если используете несколько exporters, проверьте каждый: masking одного клиента не изменяет копию span, которую получил другой exporter.

### Если хотите понять архитектурные компромиссы

- [Sigelman et al., 2010 — Dapper (Google)](https://research.google/pubs/dapper-a-large-scale-distributed-systems-tracing-infrastructure/) — прочитайте §2 **Distributed Tracing in Dapper** и §4 **Managing Tracing Overhead**; при работе с чувствительными данными добавьте §8 **Security and Privacy Considerations**. Сравните повсеместную инструментализацию и sampling Dapper с узкой allowlist урока и отметьте ограничения, которые актуальны для вашего сервиса.

---
**Часы:** ~4 · **DoD:** 23 behavioral checks зелёные; trace связан с rollout-scoped request
и manifest; root status отделён от failed children и request status; spans имеют
уникальные IDs и безопасный error status; bottleneck считается по exclusive time;
tracing plan фиксирует mapping, data policy, sampling, retention, owners, три приёмочных
сценария и phase evidence bundle. ✅ **Урок готов**
