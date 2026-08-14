# Артефакт: telemetry plan одной production-feature

План связывает safe event урока 10.1 с provider usage, точным rate card и run manifest.
Заполняй его для **одной feature, одного task class, rollout segment и rollout ID**. Это не новый dashboard и не
копия integration plan: здесь фиксируются источники денежного evidence, политика
неизвестного usage и условия контролируемого сравнения.

Код учебного ledger: [`code/telemetry.py`](../code/telemetry.py).

## 1. Scope и владельцы

| Поле | Решение |
|---|---|
| Feature | `<точное имя feature из 10.1>` |
| Task class | `<тип задачи>` |
| Rollout segment | `<точное trusted-значение из 10.1–10.2>` |
| Rollout ID | `<точная версия пилота/config из 10.1–10.2>` |
| Production owner | `<роль или команда>` |
| Billing / FinOps owner | `<роль или команда>` |
| Источник safe event | `<event sink integration boundary 10.1>` |
| Хранилище usage records | `<одобренная система и dataset>` |
| Период сверки | `<например, сутки и календарный месяц>` |

**Какой operational decision поддерживает telemetry:** `<что будет изменено при
перерасходе, missing usage или несопоставимом результате>`.

## 2. Сквозная единица наблюдения

**Один request — это:** `<то же завершённое действие, что определено в 10.1–10.2>`.

**Join key:** `request_id` создаётся `<точка создания>` до вызова модели и передаётся
без восстановления задним числом в safe event, provider adapter, usage ledger и будущий
trace 10.4.

| Источник | Обязательные поля | Проверка происхождения |
|---|---|---|
| Safe event 10.1 | `request_id`, feature, task class, rollout segment/ID, status, route, trigger, failure, error type | `<валидатор / тест>` |
| Provider usage | `<точные provider fields>` | `<response object / billing API>` |
| Pricing registry | rate-card ID, model ID, currency, rates | `<авторитетный источник и дата>` |
| Release/eval pipeline | run manifest и intended changes | `<manifest / CI artifact>` |

Raw prompt, response, пользовательский input, текст exception и secrets в usage record
не записываются. Если контент нужен отдельному диагностическому контуру, укажите его
цель, access policy, redaction и retention вне этого плана.

## 3. Provider usage adapter

| Billing dimension провайдера | Нормализованное поле | Единица | Обязательность |
|---|---|---|---|
| `<input field>` | `input_tokens` | tokens | `<когда reported>` |
| `<output field>` | `output_tokens` | tokens | `<когда reported>` |
| `<cache read/write, если тарифицируется>` | `<отдельное поле>` | `<unit>` | `<policy>` |
| `<audio/reasoning/tool, если тарифицируется>` | `<отдельное поле>` | `<unit>` | `<policy>` |

Не сворачивайте разные ставки в приблизительный total tokens. Если dimension неприменим,
зафиксируйте это; если применим, но ещё не поддержан ledger, request нельзя объявлять
полностью учтённым.

### Политика `usage_status`

| Статус | Точное условие | `cost` | Действие |
|---|---|---:|---|
| `reported` | `<какое evidence подтверждает полноту usage>` | вычисляется | `<обычный ingest>` |
| `not_billed` | `<как доказано отсутствие billable call>` | `0` | `<обычный ingest>` |
| `unavailable` | `<timeout / adapter gap / missing billing link>` | `None` | `<owner, очередь сверки, срок>` |

**Почему `unavailable` не заменяется нулём:** `<объяснение риска для своего процесса>`.

### Cardinality: request aggregate или line items

Выбери одну ветку и приложи evidence:

| Ветка | Когда допустима | Ключ записи | Проверка |
|---|---|---|---|
| Один request aggregate | один model call либо все calls доказанно используют один provider/model/rate card и adapter точно суммирует все dimensions | уникальный `request_id` | `<почему retries/calls не потеряны>` |
| Usage line items | есть retries, agent calls, cascade, несколько моделей/rate cards или нужен attempt-level reconciliation | уникальный `(request_id, line_item_id)`; `span_id/attempt_id` для correlation | `<сумма line items = request summary>` |

Минимальная line-item схема:

```text
request_id, line_item_id, span_id/attempt_id,
provider, model_id, usage_status,
billing dimensions, rate_card_id, cost, currency
```

Не агрегируй разные модели, валюты или ставки до сохранения деталей. `unavailable`
фиксируется на уровне конкретной попытки и делает request total неполным.

## 4. Rate card и денежный контракт

| Поле | Значение |
|---|---|
| Rate-card ID | `<стабильный ID версии>` |
| Provider / exact model ID | `<...>` |
| Валюта | `<ISO currency>` |
| Единица ставок | `<за 1M tokens / другую единицу>` |
| Input rate | `<Decimal>` |
| Output rate | `<Decimal>` |
| Дополнительные rates | `<cache/audio/reasoning/batch или N/A>` |
| Effective from / source | `<дата и авторитетная ссылка/registry>` |
| Правило смены версии | `<кто и когда создаёт новый rate-card ID>` |

Вычисления хранятся без округления. Правило отображения суммы и правило конвертации
валют, если оно вообще допустимо, задаются отдельно от request-level ledger.

### Проверочная арифметика

- Sample request: `<request_id>`.
- Raw usage: `<...>`.
- Расчёт по компонентам: `<формула>`.
- Ledger cost: `<...>`.
- Результат независимого пересчёта: `<match / mismatch>`.

## 5. Run manifest

| Поле | Значение и источник версии |
|---|---|
| `provider` | `<...>` |
| `model_id` | `<точный ID, не маркетинговое семейство>` |
| `prompt_version` | `<immutable version/hash разрешённого артефакта>` |
| `temperature` | `<...>` |
| `max_output_tokens` | `<...>` |
| `seed` | `<integer / None; не обещание детерминизма>` |
| `code_version` | `<release / commit / image digest>` |
| `workload_version` | `<eval set или контракт production cohort>` |
| `grader_version` | `<rubric/code version>` |

**Где хранится полный разрешённый manifest:** `<путь / artifact store>`.

**Как fingerprint связан с manifest:** `<алгоритм, длина и lookup procedure>`.

Fingerprint не заменяет manifest, не шифрует его и не доказывает одинаковый output.

## 6. Схема request-level record

```text
request_id, feature, task_class,
rollout_segment, rollout_id,
status, route, trigger, failure, error_type,
usage_status, input_tokens, output_tokens,
cost, currency, rate_card_id,
manifest_fingerprint, manifest
```

Это request-level схема учебного single-context ledger. Если выбрана line-item ветка,
добавь схему выше и собирай request summary из сохранённых деталей. Если реальный
provider требует дополнительные billing dimensions, перечисли их здесь явно и добавь
reconciliation tests до production ingest.

## 7. Aggregation и reconciliation

Минимальный summary для feature показывает рядом:

- total requests;
- reported / not-billed / unavailable request counts и rates;
- input/output usage по поддержанным dimensions;
- cost отдельно по валютам и rate-card versions;
- breakdown по task class, status и manifest fingerprint;
- фильтр по `rollout_segment` и `rollout_id`, совпадающий с monitoring window 10.2;
- долю records, которые удалось связать с billing source.

| Проверка | Scope | Допуск | Owner | Действие при расхождении |
|---|---|---:|---|---|
| Ledger request count vs boundary events | `<период/feature>` | `<...>` | `<...>` | `<...>` |
| Ledger usage vs provider billing | `<период/model>` | `<...>` | `<...>` | `<...>` |
| Unknown usage rate | `<период/route>` | `<...>` | `<...>` | `<...>` |
| Rate-card/model mismatch | каждый record | `0` | `<...>` | reject/quarantine |
| Duplicate core `request_id` или duplicate `(request_id, line_item_id)` | каждый record | `0` | `<...>` | reject/investigate |
| Request summary vs usage line items | multi-call requests | `<точный допуск>` | `<...>` | quarantine/reconcile |

Не называйте видимую сумму полным actual cost, пока unknown usage превышает принятый
порог или не выполнена сверка с provider billing.

## 8. Два comparison trace

### A. Controlled context

- Baseline manifest fingerprint: `<...>`.
- Candidate manifest fingerprint: `<...>`.
- Intended changes: `<ровно одно или явно названный набор>`.
- Actual manifest diff: `<...>`.
- `unexpected_changes`: `[]`.
- `missing_intended_changes`: `[]`.
- Workload pairing / outcomes / grader report: `<ссылка на eval evidence 2.5/7.5>`.
- Допустимый вывод: `<что именно можно утверждать>`.

### B. Confounded context

- Baseline / candidate fingerprints: `<...>`.
- Intended changes: `<...>`.
- Неожиданное или отсутствующее изменение: `<...>`.
- Почему причинный вывод пока недопустим: `<...>`.
- Какой повторный прогон исправит сравнение: `<...>`.

`controlled_context` подтверждает только условия. Улучшение выпускается по метрикам,
protected slices и release gate, а не по fingerprint.

## 9. Handoff

| Потребитель | Что получает | Что остаётся его ответственностью |
|---|---|---|
| Health-monitor 10.2 | тот же safe event и `request_id` | окно, rates, latency и rollout decision |
| FinOps-review 9.4 | request attribution, usage, cost, currency, rate-card ID | actual vs plan, cost per outcome и budget action |
| Tracing 10.4 | `request_id`, rollout scope, manifest fingerprint и при line-item схеме `span_id/attempt_id` | spans, parent/child и локализация узкого места |

## 10. Приёмочный прогон

| Сценарий | Ожидаемый результат | Evidence | Итог |
|---|---|---|---|
| Reported usage | точный Decimal cost и полный join | `<test/record>` | `<pass/fail>` |
| Feature disabled before call | `not_billed`, `cost=0` | `<test/record>` | `<pass/fail>` |
| Timeout without usage | `unavailable`, `cost=None` | `<test/record>` | `<pass/fail>` |
| Duplicate request | rejected before aggregation | `<test>` | `<pass/fail>` |
| Raw content field | rejected before storage | `<test>` | `<pass/fail>` |
| Wrong model rate card | rejected | `<test>` | `<pass/fail>` |
| One intended manifest change | `controlled_context` | `<report>` | `<pass/fail>` |
| Hidden grader/workload change | `confounded_context` | `<report>` | `<pass/fail>` |
| Multi-call request, если применимо | все line items сохранены и сумма воспроизводима | `<records/reconciliation>` | `<pass/fail>` |
| Period reconciliation | within declared tolerance | `<report>` | `<pass/fail>` |

## Критерии готовности

- [ ] Scope совпадает с одной feature/task class/rollout segment/rollout ID из 10.1–10.2.
- [ ] `request_id` проходит через event, usage и будущий trace без ретроспективной догадки.
- [ ] Provider fields сопоставлены всем реально тарифицируемым dimensions.
- [ ] Для retries/cascade явно выбраны request aggregate или line items; разные тарифы не свёрнуты в один выдуманный rate card.
- [ ] `reported`, `not_billed` и `unavailable` имеют разные доказательства и действия.
- [ ] Rate card версионирован, использует точный model ID, currency и Decimal rates.
- [ ] Полный разрешённый manifest хранится вместе с fingerprint или доступен по нему.
- [ ] Raw content, exception messages и secrets исключены из usage record.
- [ ] Summary показывает missingness и не складывает валюты молча.
- [ ] Ledger сверяется с safe events и provider billing за один rollout scope/period.
- [ ] Controlled и confounded comparisons воспроизведены на реальных manifest diffs.
- [ ] Каждый разрыв имеет owner, срок и конкретное действие.

План готов к передаче, когда инженер может воспроизвести расчёт, аналитик — объяснить
границы actual cost, а владелец эксперимента — доказать, какие условия изменились, не
читая исходный prompt и не доверяя одному короткому hash.
