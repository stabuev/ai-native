# Урок 10.3 · Usage-телеметрия и сравнимость прогонов

**Фаза 10 — Production и интеграция** · **Результат фазы:** встроить ИИ в рабочий
инструмент и доказательно управлять rollout, расходом и диагностикой отдельного запроса.
<!-- exercise -->

**Результат урока:** связать безопасное событие одного request с usage провайдера,
точным rate card и условиями запуска; затем отличить контролируемое сравнение от
сравнения, в котором одновременно изменилось несколько факторов.

**Опоры:** safe event, `request_id`, `rollout_segment` и `rollout_id` из 10.1,
health-monitoring из 10.2, rate card из
9.1, FinOps-record из 9.4 и контролируемое сравнение из 2.5/7.5. Обязательная практика
работает офлайн на Python 3 и `pytest`, без ключей и сети. Для переноса понадобится
provider usage или billing API и одобренное хранилище телеметрии.

Монитор 10.2 уже отвечает: **здоров ли rollout и нужно ли его продолжить, удержать или
откатить?** Теперь к тому же `request_id` нужно добавить другой слой доказательств:
сколько ресурсов потребил запрос, по какому тарифу рассчитана стоимость и в каких
условиях он выполнялся.

> **MOTTO.** Не записал источник usage, тариф и условия запуска — не знаешь ни сколько
> стоил request, ни что именно сравниваешь.

## Проблема: ноль, неизвестность и другой эксперимент выглядят одинаково

Представь три request одной feature:

1. `req-001` успешно вызвал модель; провайдер вернул 1200 входных и 180 выходных токенов.
2. `req-002` завершился таймаутом и ушёл в fallback; адаптер не получил usage, хотя провайдер мог успеть выполнить часть работы.
3. `req-003` сразу ушёл в fallback, потому что feature flag был выключен; модель вообще не вызывалась.

Если записать только известные токены, вторую и третью ситуации легко принять за один и
тот же нулевой расход. Но выводы разные:

- для `req-003` ноль подтверждён: оплачиваемого вызова не было;
- для `req-002` стоимость **неизвестна**, а не равна нулю;
- для `req-001` токены ещё нужно умножить на конкретный тариф в конкретной валюте.

Теперь предположим, что после изменения промпта качество выросло. В старой записи есть
только короткий hash конфига. По нему нельзя увидеть, что одновременно обновился grader
или набор случаев. Значит, hash помогает найти manifest, но не заменяет сами условия и
не доказывает честность вывода «новый prompt лучше».

В этом уроке мы строим один связный переход:

```text
safe event 10.1 ─┐
provider usage ──┼─ по request_id → usage record → summary → FinOps 9.4
rate card ───────┤
run manifest ────┘                         │
                                            └→ trace одного request в 10.4
```

## Сначала договоримся о словах

**Телеметрия** — автоматически записанные факты о работе системы. Health-события 10.2
тоже являются телеметрией. В 10.3 мы намеренно сужаем предмет до **usage-телеметрии**:
потреблённые единицы, рассчитанная стоимость и условия запуска.

**Usage** — измеренное провайдером потребление запроса: например, входные и выходные
токены. Это не цена. Одинаковые 1000 токенов могут стоить по-разному для разных моделей,
категорий токенов и дат тарифа.

**Attribution**, или привязка расхода, отвечает на вопрос «к какому request, feature и
типу задачи относится эта стоимость?». Общий счёт без такой привязки годится для оплаты,
но плохо помогает найти причину перерасхода.

**Rate card** — версионированный набор ставок: provider, точный model ID, валюта,
цена единицы и идентификатор версии тарифа. Сохранить только итоговую сумму недостаточно:
без rate card её нельзя перепроверить после изменения цен.

**Run manifest** — запись известных условий запуска: provider, model ID, версия prompt,
параметры генерации, версия кода, workload и grader. В manifest входят идентификаторы и
версии, но не raw prompt, response, пользовательский текст или секреты.

**Fingerprint** — короткий стабильный hash канонически сериализованного manifest. Он
удобен для группировки и поиска, но не шифрует manifest и не заменяет его. Поэтому в
usage record сохраняются и fingerprint, и сами разрешённые поля manifest.

**Контролируемый контекст сравнения** означает, что изменились ровно заранее названные
условия, а остальные записанные условия совпали. Это необходимое evidence для сравнения,
но ещё не доказательство улучшения: результаты нужно измерить одним валидным grader на
сопоставимых случаях.

## Одна запись связывает четыре источника

### 1. Safe event сообщает, что произошло с request

Из 10.1 приходит metadata-only событие:

```python
{
    "request_id": "req-001",
    "feature": "ticket_summary",
    "task_class": "support_ticket",
    "rollout_segment": "internal_support_pilot",
    "rollout_id": "ticket-summary-r1",
    "status": "ok",             # ok | degraded | failed
    "route": "ai",              # ai | fallback | none
    "trigger": None,
    "failure": None,
    "error_type": None,
}
```

10.3 не изобретает второй статусный контракт. Та же запись должна оставаться пригодной
для health-monitor 10.2: `ok` обслужен AI, `degraded` — валидным fallback, `failed` — не
обслужен. Сырой текст исключения по-прежнему запрещён; для агрегации достаточно
безопасного класса вроде `TimeoutError`.

### 2. Usage имеет три состояния, а не два

Статус результата и статус измерения usage отвечают на разные вопросы. Поэтому
`usage_status` задаётся явно:

| `usage_status` | Что известно | Токены | Стоимость |
|---|---|---:|---:|
| `reported` | провайдер вернул billable usage | целые числа ≥ 0 | вычисляется по rate card |
| `not_billed` | адаптер знает, что оплачиваемого вызова не было | `None` | точный `0` |
| `unavailable` | вызов мог потребить ресурсы, но evidence не получена | `None` | `None`, а не ноль |

Не выводи `usage_status` только из `status`. Например, `degraded` после невалидного
ответа модели может иметь `reported` usage: токены потрачены, хотя пользователю вернулся
fallback. А таймаут может оставить usage неизвестным.

### 3. Стоимость вычисляется, а не копируется готовым float

Для минимального двухкомпонентного тарифа:

```text
cost = input_tokens  × input_per_million  / 1 000 000
     + output_tokens × output_per_million / 1 000 000
```

При ставках `$3 / 1M input` и `$15 / 1M output` request `1200 + 180` стоит:

```text
(1200 × 3 + 180 × 15) / 1 000 000
= 6300 / 1 000 000
= 0.0063 USD
```

В коде деньги представлены `Decimal`. Внутреннее вычисление не округляется: формат
экрана `$0.01` не должен уничтожать маленькие request-level расходы, которые затем
складываются тысячами. Валюты также не суммируются между собой — summary возвращает
`cost_by_currency`.

Учебный `RateCard` содержит только input/output. Реальные провайдеры могут отдельно
тарифицировать cache read/write, audio, reasoning, batch или инструменты. Adapter должен
добавить подтверждённые billing dimensions, а не прятать их в «примерную цену токена».

### Граница учебного ledger: один billing context

`UsageLedger.record(...)` намеренно создаёт одну request-level запись с одним
`TokenUsage`, одним manifest и одним rate card и отклоняет повторный `request_id`. Это
достаточный учебный контракт для одного model call или для точного adapter-агрегата,
если все внутренние calls используют одинаковые provider, model, currency и ставки.

Agent, retry или cascade может породить несколько billable calls, в том числе к разным
моделям. Такие данные нельзя заранее свернуть в один `TokenUsage` и оценить одним rate
card. Production-схема хранит несколько **usage line items** под одним `request_id`:

```text
request_id, line_item_id, span_id/attempt_id,
provider, model_id, usage_status, billing dimensions,
rate_card_id, cost, currency
```

Уникален line item, а не весь `request_id`. Request summary считается после сохранения
деталей; `unavailable` остаётся видимым для конкретной попытки. `span_id` из 10.4 может
связать model-call с соответствующей строкой расхода. Учебный код не реализует это
расширение, но план переноса обязан выбрать: доказанный single-call/однотарифный
aggregate или line-item ledger.

### 4. Manifest делает изменения видимыми

Минимальный manifest урока:

```text
provider, model_id, prompt_version,
temperature, max_output_tokens, seed,
code_version, workload_version, grader_version
```

Здесь `workload_version` — версия набора или контракта входов, а `grader_version` —
версия правила оценки. Они важны даже если главный объект эксперимента — prompt: смена
случаев или линейки оценки способна изменить score без улучшения самой системы.

Fingerprint вычисляется из канонического JSON: ключи отсортированы, разделители заданы,
`NaN` запрещён. Его смысл узкий:

```text
одинаковый fingerprint
→ совпали все поля manifest, которые мы решили записывать
→ НЕ следует одинаковый output, одинаковый input или полная идентичность среды
```

И обратная ситуация:

```text
baseline prompt_version=v3
candidate prompt_version=v4
intended_changes={prompt_version}

fingerprints различаются, но контекст контролируемый:
изменился ровно заявленный фактор
```

Если одновременно стал другим `grader_version`, функция вернёт
`confounded_context`: observed delta нельзя приписать только новому prompt. Это не
запрещает сравнить две системы целиком, но запрещает более узкое причинное утверждение.

## Разбор трёх requests

До чтения результата попробуй предсказать две колонки: `usage_status` и `cost`.

| Request | Что произошло | Правильная запись |
|---|---|---|
| `req-001` | AI вернул результат и usage `1200/180` | `reported`, `0.0063 USD` |
| `req-002` | timeout → fallback, usage не получен | `unavailable`, `cost=None` |
| `req-003` | feature flag выключен до вызова | `not_billed`, `cost=0` |

После трёх записей вызов `summary(feature="ticket_summary", rollout_segment="internal_support_pilot", rollout_id="ticket-summary-r1")` должен показать одновременно:

```python
{
    "scope": {
        "feature": "ticket_summary",
        "rollout_segment": "internal_support_pilot",
        "rollout_id": "ticket-summary-r1",
    },
    "requests": 3,
    "reported_usage_requests": 1,
    "not_billed_requests": 1,
    "unavailable_usage_requests": 1,
    "input_tokens": 1200,
    "output_tokens": 180,
    "cost_by_currency": {"USD": Decimal("0.0063")},
}
```

Число `0.0063` здесь — **подтверждённая видимая стоимость**, а не полный фактический
расход трёх requests: у одного request usage неизвестен. Dashboard, который показывает
только сумму и скрывает `unavailable_usage_requests`, создаёт ложную точность.

## BUILD IT: usage ledger и проверка контекста сравнения

Код здесь нужен: студент должен самостоятельно реализовать точное денежное вычисление,
различить ноль и отсутствие evidence, сохранить сквозную связь по `request_id` и
диагностировать незаявленное изменение условий.

Работай в собственной папке `course-work/10.3/`; репозиторий курса клонировать не
нужно. Со страницы урока скопируй только `code/test_telemetry.py`. Первый запуск
закончится ошибкой импорта — это ожидаемая красная точка. Затем создай рядом
`telemetry.py`.

### 1. `TokenUsage`

Dataclass с `input_tokens` и `output_tokens`. Оба значения — целые числа не меньше нуля;
`bool`, дроби и отрицательные значения отклоняются.

### 2. `RateCard`

Хранит `rate_card_id`, provider, model ID, currency и две ставки типа `Decimal`.
Метод `cost(usage)` возвращает точный `Decimal` по формуле выше и не округляет его.

### 3. `RunManifest`

Хранит девять условий из основной части. `payload()` возвращает словарь разрешённых
полей, `fingerprint()` — первые 16 hex-символов SHA-256 канонического JSON. Fingerprint
идентифицирует manifest, но метод не обещает детерминизм модели.

### 4. `compare_manifests(baseline, candidate, intended_changes=())`

Функция возвращает:

- фактические `changes` со значениями baseline/candidate;
- `unexpected_changes` — изменились, хотя не были заявлены;
- `missing_intended_changes` — заявлены, но фактически совпали;
- решение `controlled_context` только когда оба списка пусты, иначе `confounded_context`;
- fingerprints обоих manifest.

Не вычисляй здесь score и не объявляй candidate лучше: эта функция проверяет только
условия, а оценка результата остаётся eval-harness 2.5/7.5.

### 5. `UsageLedger.record(...)`

Принимает safe event 10.1, `usage_status`, usage или `None`, manifest и rate card.
Функция должна:

- проверить статусный контракт и запретить raw content/exception fields;
- отклонить повторный `request_id` до двойного счёта;
- проверить соответствие provider/model в manifest и rate card;
- различить `reported`, `not_billed` и `unavailable`;
- сохранить request attribution, включая rollout segment/ID, токены, точный cost, currency, `rate_card_id`, fingerprint и разрешённый manifest.

### 6. `summary(feature=None, rollout_segment=None, rollout_id=None)` и `by_feature()`

Summary сохраняет применённый rollout scope в evidence, считает requests каждого
usage-status, известные токены и cost отдельно по валютам и позволяет изолировать тот
же scope, что монитор 10.2. `by_feature()`
не позволяет общему счёту скрыть, какая feature создала расход.

**Готово, когда** 19 behavioral checks зелёные. Они проверяют точную стоимость и
агрегацию, attribution по feature, неизвестный и подтверждённо нулевой usage, дубликат
`request_id`, raw content, статусный контракт 10.1, типы токенов и ставок, соответствие
rate card, стабильность fingerprint и оба решения comparison check.

```bash
python -m pytest course-work/10.3/test_telemetry.py -q
python course-work/10.3/telemetry.py
```

Внизу, в [«Исходниках урока»](#lesson-files), доступны тесты и эталон. При любом из трёх
путей — самостоятельная реализация, сверка с решением или делегирование ИИ — объясни,
почему `unavailable` не равен нулю и почему разные fingerprints могут образовать
контролируемое сравнение.

## Перенос в production-контур

Учебный ledger не вызывает модель. В рабочей интеграции provider adapter и boundary
делят ответственность:

| Источник | Что он добавляет |
|---|---|
| integration boundary 10.1 | `request_id`, feature, task class, rollout segment/ID, status, route и безопасную причину |
| provider adapter | нормализованный request aggregate либо line items каждого billable call; явный статус отсутствия usage |
| pricing registry | версионированный rate card и валюту |
| release/eval pipeline | manifest и заранее названное intended change |

Один safe event можно отправить в два потребителя: `HealthMonitor.record(...)` из 10.2
добавит окно и latency, а `UsageLedger.record(...)` этого урока — usage/cost и manifest.
Связь сохраняется через `request_id`; не нужно смешивать все поля в один неуправляемый
лог.

Для собственного процесса выполни перенос:

1. Возьми одну feature, task class, rollout segment и rollout ID из integration plan 10.1.
2. Определи cardinality: один billable context на request или несколько calls/retries/models.
3. Найди авторитетный источник usage и зафиксируй mapping каждого billing dimension.
4. Опиши, когда adapter ставит `reported`, `not_billed` и `unavailable` для request или каждого line item.
5. Зафиксируй rate-card ID, валюту, единицу ставок и правило смены версии.
6. Назови manifest fields и источник каждой версии; не включай рабочий контент.
7. Проведи один повтор без изменений и одно контролируемое изменение.
8. Сверь usage totals с provider billing за тот же scope и период.
9. Передай request summaries и, если они нужны, line items в FinOps-review 9.4, не выдавая видимую сумму за полную, пока есть `unavailable`.

## SHIP IT: telemetry plan

**Артефакт:** [`outputs/telemetry-plan.md`](../outputs/telemetry-plan.md)

Это не второй ассистент и не универсальный dashboard. Ассистент уже встроен через
boundary 10.1, а rollout управляется планом 10.2. Новый артефакт фиксирует, как именно
существующий процесс получает auditable usage records и по каким evidence разрешено
сравнивать два прогона.

План принят, когда другой человек может без чтения учебного кода:

- проследить одну запись от `request_id` до provider usage и тарифа;
- объяснить, почему выбран один request aggregate либо несколько line items, и не потерять retries/cascade;
- отличить подтверждённый ноль от неизвестного расхода;
- пересчитать cost и понять, почему валюты не сложены;
- открыть manifest по fingerprint и увидеть все изменения;
- воспроизвести один controlled и один confounded comparison;
- найти owner и действие для missing usage, расхождения с billing и смены rate card.

## 4D и ответственность

- **Delegation:** ИИ может написать adapter или запрос агрегации; владелец процесса определяет источники истины, допустимые поля, тариф и причинное утверждение сравнения.
- **Description:** передай точные схемы safe event, provider usage, line-item cardinality, rate card и manifest, а также три состояния missingness и ожидаемые инварианты.
- **Discernment:** проверь, не превращены ли unknown costs в нули, не потеряны ли retries/cache/batch dimensions и не изменился ли незаявленный workload или grader.
- **Diligence:** сверь sample requests с billing, воспроизведи duplicate/raw-content rejection и сохрани comparison report вместе с метриками результата.

## Частые ошибки

- **Записать `cost=0`, когда usage не пришёл.** Ноль означает доказанное отсутствие billable call; неизвестность должна остаться `None` и отдельным счётчиком.
- **Передавать готовую стоимость float-числом.** Без ставок, валюты и версии rate card сумму нельзя проверить, а преждевременное округление накапливает ошибку.
- **Считать только общий счёт.** Без `request_id`, feature, task class и rollout scope невозможно связать перерасход с рабочим процессом и outcome.
- **Смешать валюты или billing dimensions.** USD и EUR нельзя складывать без отдельного правила конвертации; cached и uncached tokens нельзя оценивать одной выдуманной ставкой.
- **Хранить только fingerprint.** Hash показывает совпадение записанного payload, но не объясняет различия; сохраняй и разрешённый manifest.
- **Свернуть cascade в один тариф.** Если calls используют разные модели или rate cards, сначала сохрани line items; один request-level total без деталей нельзя независимо пересчитать.
- **Считать разные fingerprints запретом на сравнение.** В контролируемом эксперименте fingerprint обязан измениться вместе с заявленным фактором. Опасны незаявленные изменения, а не сам факт различия.
- **Считать одинаковый fingerprint гарантией одинакового ответа.** Модель и внешняя среда могут оставаться недетерминированными; manifest также не содержит raw input.
- **Поменять prompt и grader одновременно.** Рост score нельзя приписать prompt, если линейка измерения тоже стала другой.
- **Положить prompt, response или текст exception в usage record.** Для attribution нужны metadata и IDs; рабочий контент требует отдельного решения о доступе и retention.
- **Заменить ledger dashboard-скриншотом.** График — представление. Источником проверки остаются request-level records, версии ставок и manifest.

## ПРОВЕРЬ СЕБЯ

Сценарии проверяют решения о missing usage, денежном evidence и сравнимости, а не
запоминание имён методов.

{{quiz}}

## Дополнительное чтение

Все материалы ниже необязательны. Выберите одну ветку под свою задачу; читать весь список не нужно.

### Если стандартизируете поля usage

- [OpenTelemetry — Generative AI Metrics](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-metrics.md) — прочитайте **Metric: `gen_ai.client.token.usage`** и сопоставьте `gen_ai.provider.name`, `gen_ai.request.model` и `gen_ai.token.type` со своим адаптером. Обратите внимание: спецификация пока имеет статус **Development**, поэтому зафиксируйте её версию; если провайдер не вернул счётчики, стандарт не предлагает подставлять выдуманный ноль.

### Если сверяете ledger с биллингом провайдера

Выберите документацию только того провайдера, которого используете. Цель — не запомнить API, а развести телеметрию отдельного запроса и агрегаты для финансовой сверки.

- [Anthropic — Usage and Cost API](https://platform.claude.com/docs/en/manage-claude/usage-cost-api) — сравните разделы **Usage API** и **Cost API**: какие виды входных, кэшированных и выходных токенов попадут в ваш ledger, а какие денежные категории останутся отдельным источником истины для reconciliation.
- [OpenAI — Organization Usage](https://developers.openai.com/api/reference/resources/admin/subresources/organization/subresources/usage) — откройте **Completions** и **Costs** и проверьте, как request-level запись урока соотносится с агрегатами по проектам и line items. Не превращайте расчёт по rate card в замену счёту провайдера.

### Если переносите manifest в трекер экспериментов

- [MLflow — Tracking](https://mlflow.org/docs/latest/ml/tracking/) — прочитайте **Concepts → Runs**, **Tracking Runs** и **Tracking Datasets**. Разложите поля `RunManifest` по parameters, tags, artifacts и dataset metadata, а затем проверьте, что трекер сохраняет сам manifest и diff, а не только короткий fingerprint.
- [Pineau et al. — Improving Reproducibility in Machine Learning Research](https://arxiv.org/abs/2003.12206) — прочитайте abstract и checklist в приложении. Сопоставьте исследовательские требования к коду, данным и результатам с operational manifest урока и отметьте, какие доказательства ваша система пока не сохраняет.

### Если хотите глубже понять границу детерминизма

- [Thinking Machines — Defeating Nondeterminism in LLM Inference](https://thinkingmachines.ai/blog/defeating-nondeterminism-in-llm-inference/) — прочитайте **How do we make kernels batch-invariant?** и **Experiments → How nondeterministic are completions?** Материал объясняет, как нагрузка сервера, размер batch и численные reduction-операции могут менять вывод даже при одинаковом manifest — и почему «контекст совпал» не означает «ответ повторится бит-в-бит».

---
**Часы:** ~4 · **DoD:** 19 behavioral checks зелёные; ledger связывает точный rollout scope,
три состояния usage, точный rate card и полный manifest; production plan явно выбирает
single-context aggregate или multi-call line items; comparison report отличает
заявленное изменение от confounded context; telemetry plan содержит источники, сверки,
owners и действия. ✅ **Урок готов**
