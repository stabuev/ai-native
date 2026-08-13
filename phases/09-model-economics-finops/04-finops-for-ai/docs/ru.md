# Урок 9.4 · FinOps: от trace к бюджету и cost per outcome

**Фаза 9 — Экономика и оркестрация моделей (FinOps)** · **Результат фазы:** Спроектировать доказательную маршрутизацию моделей, проверить её runtime-экономику на неизменном workload и сверить actual с бюджетом, не скрывая `unresolved` outcomes.
<!-- exercise -->

**Requires (только для переноса в production):** доступ к usage/billing-данным выбранного провайдера. Обязательная практика работает офлайн, без ключей и сети.

**Это финал Фазы 9 — сверка плана с фактом.** В 9.1 ты зафиксировал baseline и смету
процесса, в 9.2 собрал доказательную routing policy, а в 9.3 решил, каким task classes
нужен runtime-каскад. Для них появился trace попыток; доказанные статические маршруты
остались одношаговыми. Теперь нужно ответить не «сколько стоил один красивый прогон», а
**что произошло с бюджетом и результатами на всём периоде**.

Учебные `49.00 → 21.50 → 25.75` ниже продолжают **локальный fixture 9.3**, а не суммы
примеров 9.1 и 9.2. В сквозной работе эти три ориентира берутся из одного собственного
процесса: baseline 9.1, planned policy/cascade 9.2–9.3 и actual trace периода.

После урока ты сможешь взять trace фиксированного периода, проверить его целостность, посчитать actual spend и outcome-метрики, сверить их с планом и оформить решение, которое можно передать владельцу бюджета.

> **MOTTO.** Сверяй расход с планом по результатам, а не по одному общему счёту.

## PROBLEM

Роутер был рассчитан на `21.50` за контрольный workload. После запуска журнал показывает `25.75`. Это уже перерасход или ещё допустимое отклонение? Из одной суммы не видно:

- сколько денег ушло на принятые результаты, а сколько — на `unresolved`;
- как часто каскад эскалировал и оплачивал несколько моделей;
- не съела ли проверяющая модель часть ожидаемой экономии;
- к каким командам и классам задач относится расход;
- сколько стоит **один принятый результат**, а не один вызов API;
- достигнут ли порог предупреждения или уже превышен лимит.

Для ответа нужен **FinOps-review**. FinOps здесь — совместная дисциплина инженерии и управления расходами: мы связываем техническое потребление с владельцем, результатом и решением. Код собирает доказательства, но не принимает управленческое решение за человека.

## CONCEPT: от отдельных trace к решению

### Сначала договоримся о словах

| Термин | Простое значение в этом уроке |
|---|---|
| **Trace** | запись пути одного запроса: какие попытки были сделаны, чем они закончились и сколько стоили |
| **Тег / разрез** | поле, по которому расход можно сгруппировать: `team`, `feature`, `task_class`, `status` |
| **Baseline** | сопоставимая стоимость исходного маршрута; в сквозной работе — из 9.1, в локальном demo — direct comparator 9.3 |
| **Plan** | ожидаемая стоимость выбранной policy или каскада; в личной работе — из 9.2–9.3, в demo — cascade 9.3 |
| **Actual** | фактическая сумма всех записанных расходов периода |
| **Variance** | отклонение факта от плана: `actual − plan` |
| **Outcome** | проверенный исход запроса: `accepted` либо `unresolved` |
| **Cost per accepted** | все расходы периода, включая неудачные попытки, делённые на число принятых результатов |
| **Eligible** | запрос, к которому метрика применима; например, cache-hit нельзя ждать там, где кэш был выключен |

`assessor` из 9.3 — это проверяющая модель или другой runtime-проверяющий механизм. Его стоимость хранится отдельно как `assessment_cost`; она не исчезает только потому, что не создаёт пользовательский ответ.

### Единица наблюдения

Одна запись соответствует **одному законченному запросу**, а не одному model call. Внутри неё может быть несколько попыток каскада:

```text
request
├─ identity: request_id, team, feature, task_class, gate_id
├─ outcome: status, reason, accepted_by
├─ attempts[]: model_id, status, generation_cost, assessment_cost
├─ totals: generation_cost, assessment_cost, total_cost
└─ modes: cache_mode/cache_hit, batch_mode
```

Такой уровень выбран намеренно. Если считать строкой каждую попытку, легко принять три model calls одного эскалировавшего запроса за три успешных результата. Если хранить только итог запроса, пропадёт цена ранних неудачных ступеней. Поэтому отчёт использует оба уровня: request — для outcomes, attempts — для attribution расходов по моделям.

### Четыре шага FinOps-review

```text
trace 9.3 + team/feature/cache/batch metadata
                    │
          1. validate and reconcile
                    │
          2. aggregate by dimensions
                    │
          3. calculate unit economics
                    │
          4. compare actual with plan and limit
                    │
          evidence → owner → action → review date
```

#### 1. Проверить записи до агрегации

Неверная строка портит все последующие цифры. Минимальные инварианты:

```text
generation_cost + assessment_cost = total_cost
sum(attempt costs) = request costs
accepted   → есть ровно одна accepted-попытка и совпадающий accepted_by
unresolved → нет accepted_by и нет accepted-попытки
request_id уникален в периоде
```

Стоимость должна быть конечным неотрицательным `Decimal`. Денежные значения нельзя незаметно округлять после каждой строки: несколько маленьких ошибок могут изменить состояние бюджета на границе лимита.

#### 2. Агрегировать по тем измерениям, которые меняют решение

- `by_team` показывает владельца расхода;
- `by_feature` связывает расход с продуктовой функцией;
- `by_task_class` показывает, где routing policy не соответствует workload;
- `by_status` отделяет цену принятых результатов от цены `unresolved`;
- `by_attempted_model` включает generation cost **каждой** попытки, а не только финальной модели;
- generation и assessment считаются отдельно.

Стоимость assessor нельзя приписывать проверяемой модели только потому, что она находится в той же attempt-строке: assessor может иметь другой model ID и rate card. Пока handoff 9.3 не хранит `assessor_model_id`, отчёт показывает assessment отдельной статьёй без ложной model attribution.

Разрез не нужен только потому, что его можно построить. Например, группировка по случайному `request_id` не помогает управлять бюджетом: каждая группа всё равно содержит одну строку.

#### 3. Считать результат, а не вызов

Для периода с `N` запросами:

```text
accepted rate   = accepted / N
unresolved rate = unresolved / N
escalation rate = requests with more than one attempt / N

cost per accepted = total actual cost / accepted
```

В числитель `cost per accepted` входит **весь** расход: неудачные генерации, проверки и полностью `unresolved`-запросы. Если выкинуть их из числителя, плохой каскад будет выглядеть дешевле именно потому, что чаще не решает задачу.

Если `accepted = 0`, метрика равна `None`, то есть «нет данных для расчёта», а не нулю. Нулевая стоимость результата означала бы бесплатный достигнутый результат; здесь результатов вообще нет.

Cache-hit rate тоже требует правильного знаменателя:

```text
cache hit rate = cache hits / cache-eligible requests
```

Запрос с `cache_mode="none"` не является промахом. Он исключается из знаменателя. Если eligible-запросов нет, результат снова `None`, а не ложные `0%`.

#### 4. Сверить actual с тремя разными ориентирами

Они отвечают на разные вопросы:

| Ориентир | Вопрос |
|---|---|
| `baseline_cost` | насколько actual отличается от исходного маршрута |
| `planned_cost` | совпали ли ожидания routing/cascade с фактом |
| `budget_limit` | нарушена ли утверждённая граница расхода |

```text
variance_to_plan = actual − planned
variance_pct = variance_to_plan / planned × 100%
```

Отрицательная дельта к baseline ещё не обязательно является доказанной экономией. Называть её savings можно только при сопоставимых workload, gate и outcome-профиле — это условие ты проверял в 9.3. Иначе система могла «сэкономить», оставив больше запросов нерешёнными.

У бюджета два порога:

- `warning_threshold = budget_limit × warning_ratio` — время проверить тренд до нарушения лимита;
- `budget_limit` — жёсткая граница выбранного периода.

В учебном отчёте состояния такие:

```text
actual < warning threshold  → within_budget
warning threshold ≤ actual ≤ limit → warning
actual > limit → over_limit
```

## РАЗБОР ПО ШАГАМ

Возьмём четыре trace. Exact model IDs намеренно учебные: они не притворяются актуальным каталогом провайдера.

| Request | Team / task class | Outcome | Attempts | Generation | Assessment | Total | Cache |
|---|---|---|---:|---:|---:|---:|---|
| `req-001` | support / faq | accepted economy | 1 | 1.00 | 0.25 | 1.25 | miss |
| `req-002` | support / faq | accepted economy | 1 | 1.00 | 0.25 | 1.25 | hit |
| `req-003` | legal / policy | accepted frontier | 3 | 17.00 | 0.75 | 17.75 | not eligible |
| `req-004` | legal / policy | unresolved | 2 | 5.00 | 0.50 | 5.50 | miss |

Перед расчётом попробуй предсказать:

1. Можно ли делить расходы только на три `accepted`-строки и забыть `req-004`?
2. Какой знаменатель у cache-hit rate: четыре, три или два?
3. Можно ли назвать разницу с baseline экономией, не зная outcome-профиль baseline?

### Проверка арифметики

```text
generation = 1.00 + 1.00 + 17.00 + 5.00 = 24.00
assessment = 0.25 + 0.25 + 0.75 + 0.50 = 1.75
actual     = 24.00 + 1.75 = 25.75

accepted rate   = 3 / 4 = 75%
unresolved rate = 1 / 4 = 25%
escalation rate = 2 / 4 = 50%
cache hit rate  = 1 / 3 eligible ≈ 33.3%

cost per accepted = 25.75 / 3 ≈ 8.58
```

Ответы на прогноз:

1. Нет: `5.50` нерешённого запроса — реальный расход периода, поэтому он входит в `25.75 / 3`.
2. Три: `req-003` не использовал кэш и не мог дать ни hit, ни miss.
3. Нет: код покажет дельту, а отчёт потребует доказательство сопоставимости перед словом «экономия».

Теперь добавим план:

| Показатель | Значение |
|---|---:|
| Direct comparator из локального fixture 9.3 | 49.00 |
| Planned cascade cost из локального fixture 9.3 | 21.50 |
| Warning threshold: 80% лимита | 20.00 |
| Budget limit | 25.00 |
| Actual | 25.75 |

```text
variance to plan = 25.75 − 21.50 = +4.25
variance pct     = 4.25 / 21.50 ≈ +19.77%
budget status    = over_limit, потому что 25.75 > 25.00
variance to baseline = 25.75 − 49.00 = −23.25
```

Отчёт показывает сразу три сигнала: расходы выше плана, лимит превышен, четверть запросов не принята. Правильное следующее действие — не «включить кэш везде» и не «поставить более дешёвую модель», а открыть дорогой `policy_exception_review`, разобрать причину `unresolved` и проверить распределение workload. Только после диагноза выбирается изменение policy, gate, лестницы, кэша или лимита.

## BUILD IT: отчёт actual vs plan

Код здесь нужен: результат урока включает воспроизводимую проверку денежных и outcome-инвариантов, агрегацию нескольких trace и решение на границе бюджета.

**Задание:** в своей личной папке создай `course-work/9.4/finops.py` и реализуй
`make_finops_record(trace, ...)` и `build_finops_report(records, plan)` только на
стандартной библиотеке. Репозиторий курса клонировать не нужно: тест и эталон доступны
на странице урока.

### Контракт `records`

Каждая запись содержит:

```text
request_id, team, feature, task_class, gate_id,
status, reason, attempts, accepted_by,
generation_cost, assessment_cost, total_cost,
cache_mode, cache_hit, batch_mode
```

Каждая попытка в `attempts` содержит `model_id`, `status`, `generation_cost`, `assessment_cost`. Для `cache_mode="none"` поле `cache_hit` равно `None`; при включённом кэше — строго `True` или `False`.

### Явный adapter 9.3 → 9.4

Router 9.3 и вызывающий процесс отвечают за разные части записи:

| Источник | Какие поля добавляет |
|---|---|
| `run_cascade()` из 9.3 | `task_class`, `gate_id`, outcome, attempts и costs |
| вызывающий процесс | уникальный `request_id`, `team`, `feature`, фактические cache/batch modes |

Не заставляй router угадывать команду или фичу: эти данные знает точка интеграции. Не
восстанавливай их задним числом по модели или тексту запроса. Функция
`make_finops_record(trace, ...)` оборачивает результат 9.3 в operational envelope,
сразу проверяет общий контракт и возвращает готовую запись для отчёта:

```python
record = make_finops_record(
    cascade_result,
    request_id="req-042",
    team="legal",
    feature="policy_review",
    cache_mode="prompt_cache",
    cache_hit=False,
    batch_mode="sync",
)
```

Если для task class каскад в 9.3 обоснованно не нужен, не создавай фиктивный cascade
trace. Точка интеграции пишет тот же request-level контракт напрямую: одна оплаченная
попытка, фактический outcome и ID правила, по которому outcome определён. Пока outcome
ещё не наблюдался, запись нельзя молча назвать `accepted`: дождись evidence или явно
оставь review незавершённым.

### Контракт `plan`

```text
period, currency, owner,
baseline_cost, planned_cost, budget_limit, warning_ratio
```

### Что должна вернуть функция

- scope периода: период, валюта и владелец;
- counts и rates: requests, accepted, unresolved, escalated, cache eligible/hits;
- costs: baseline, planned, actual, generation, assessment, variance и cost per accepted;
- budget status: `within_budget`, `warning` или `over_limit`;
- суммы по team, feature, task class и status, а также generation spend каждой attempted model.

Не округляй расчёты внутри функции. Возвращай `Decimal`; форматирование до двух знаков относится к отчёту, а не к учётному слою.

### Что проверяют тесты

- точную сверку `21.50 planned → 25.75 actual → +4.25 variance`;
- handoff trace с точной формой результата 9.3 через `make_finops_record`;
- раздельные generation `24.00` и assessment `1.75`;
- агрегацию по рабочим разрезам и generation spend всех попыток моделей;
- accepted, unresolved, escalation и cost per accepted;
- cache-hit только среди eligible-запросов;
- три состояния бюджета;
- дубликат `request_id`, несходящиеся суммы и противоречивый outcome;
- отрицательные и нечисловые деньги;
- `None`, когда нет accepted outcomes или применимых cache-запросов.

```bash
python -m pytest course-work/9.4/test_finops.py -q
python course-work/9.4/finops.py
```

Демо должно показать `actual=25.75`, `planned=21.50`, `over_limit`, accepted rate `75%`, cache-hit rate `33.3%` и cost per accepted `8.58`.

Внизу, в [«Исходниках урока»](#lesson-files), доступны три способа пройти упражнение: собрать самостоятельно, свериться с эталоном или делегировать реализацию ИИ и проверить её теми же тестами.

## ПЕРЕНОС В РЕАЛЬНЫЙ КОНТУР

Обязательная практика уже учит полному решению на сохранённом trace. В production меняется источник данных, но не логика отчёта:

1. Сохрани usage из ответа API или billing API вместе с `request_id`.
2. Добавь команду, фичу и task class в момент запроса — задним числом attribution обычно ненадёжен.
3. Привяжи exact model/mode и rate card, если провайдер отдаёт usage, но не готовую стоимость.
4. Запускай отчёт в одном явно названном периоде и одной валюте.
5. Отправляй warning владельцу до лимита; при `over_limit` используй заранее согласованное действие, а не молчаливое отключение критичного процесса.

Низкий cache-hit rate сам по себе не говорит, что кэш нужно «включить шире». Сначала проверь eligibility, стабильность exact prefix, TTL, cache writes и фактическое повторное использование. Точно так же высокая assessment share — повод изучить trace, а не автоматически убрать quality gate.

## SHIP IT: FinOps-review для владельца бюджета

**Артефакт:** [`outputs/finops-dashboard.md`](../outputs/finops-dashboard.md)

Это не декоративный дашборд, а передаваемая запись решения: scope и источники, reconciliation, outcomes, разрезы, статус бюджета, диагноз, действие, владелец и дата пересмотра.

После заполнения добавь ссылку на этот review в раздел `estimate → actual` артефакта
9.1. Не копируй две независимо редактируемые таблицы: FinOps-review 9.4 является
источником actual и решения, а смета 9.1 хранит исходные допущения и ссылку на сверку.

Артефакт завершает Фазу 9:

```text
9.1 baseline и rate cards
  → 9.2 доказательная routing policy
  → 9.3 runtime cascade и trace
  → 9.4 actual vs plan и решение по бюджету
```

В Фазе 10 начнётся автоматизация этого контура: 10.1 сохранит attribution tags и
действие при превышении бюджета в плане интеграции, 10.2 добавит мониторинг и реакцию,
а 10.3 автоматически соберёт production usage и fingerprint конфигурации. Базовая
телеметрия 10.3 закрывает **стоимостную часть** записи; attempts, outcome и cache
eligibility по-прежнему добавляет интеграция по контракту 9.4. Полный бизнес-ROI появится
в 12.3, когда к actual cost добавятся время, качество, стоимость внедрения и обоснованная
выгода.

## ЧАСТЫЕ ОШИБКИ

- **Складывать непроверенные записи.** Одна несходящаяся строка делает неверными total, variance и status бюджета. Сначала инварианты, потом агрегация.
- **Считать вызовы результатами.** Три попытки одного каскада — один request outcome, а не три успешных ответа.
- **Выкидывать unresolved из стоимости.** Тогда худший маршрут выглядит дешевле за счёт невыполненной работы.
- **Относить весь расход к accepted model.** При эскалации generation spend распределён по ранним моделям; assessment оставляй отдельной статьёй, пока в trace нет точного `assessor_model_id`.
- **Считать отсутствие кэша промахом.** `cache_mode="none"` исключается из знаменателя cache-hit rate.
- **Округлять каждую строку.** Округляй только представление; решения на границе лимита должны использовать точные значения.
- **Называть отрицательную дельту экономией без сопоставимости.** Сначала одинаковые workload, gate и outcomes, затем savings claim.
- **Ставить алерт без владельца и действия.** Сигнал, после которого никто ничего не делает, не управляет бюджетом.
- **Автоматически убирать gate или расширять кэш по одному агрегату.** Агрегат показывает, где искать; причина находится в trace и контракте workload.

## ПРОВЕРЬ СЕБЯ

Ответь на сценарные вопросы — проверка сразу покажет, не перепутаны ли вызов, результат, применимый знаменатель и граница бюджета.

{{quiz}}

## Дополнительное чтение

Все материалы ниже **необязательны**: для завершения урока достаточно текста, практики и артефакта. Выбери одну ветку по интересу, а не читай список целиком.

### Концептуальная модель

- [FinOps Foundation — FinOps for AI Overview](https://www.finops.org/wg/finops-for-ai-overview/) — открыть части про cost allocation, tagging, quotas и связь AI-расходов с business outcomes; это широкий организационный контекст отчёта урока.
- [FinOps Foundation — Unit Economics](https://www.finops.org/framework/capabilities/unit-economics/) — перейти от технических unit metrics вроде cost per token к outcome-метрикам вроде cost per case resolved; полезно для выбора знаменателя.
- [CloudZero — FinOps for AI](https://www.cloudzero.com/blog/finops-for-ai/) — независимый практический взгляд на attribution и бизнес-ценность; использовать как перспективу, а не как точный API-контракт.

### Точные данные провайдера

- [Anthropic — Pricing](https://platform.claude.com/docs/en/about-claude/pricing) — проверить meters и режимы конкретной модели перед переводом usage в деньги.
- [Anthropic — Usage & Cost API](https://platform.claude.com/docs/en/manage-claude/usage-cost-api) — открыть Usage API, Cost API и grouping/filtering: model, workspace, API key, service tier и cache token types.
- [OpenAI — Usage API](https://platform.openai.com/docs/api-reference/usage) — ветка для программного получения organization usage по типам API; доступ и набор разрезов зависят от роли администратора и текущего API-контракта.

### Готовые инструменты и бюджеты

- [Helicone — Cost Tracking & Optimization](https://docs.helicone.ai/guides/cookbooks/cost-tracking) — посмотреть sessions и custom properties для стоимости полного workflow, а не одиночного вызова.
- [LiteLLM — Tag Budgets](https://docs.litellm.ai/docs/proxy/tag_budgets) — посмотреть `max_budget`, `soft_budget`, `budget_duration` и наследование тегов через virtual key; практическая реализация warning и hard limit.

### Более широкий рыночный контекст

- [CloudZero — State of AI Costs 2025](https://www.cloudzero.com/state-of-ai-costs/) — опрос 500 engineering professionals: заявленный средний AI-бюджет на 2025 год выше на 36%, а уверенность в точном измерении ROI заметно расходится с общей самооценкой. Это мотивация для attribution, но не нормативный benchmark для твоей команды.

---
**Часы:** ~4 · **DoD:** 24 behavioral checks зелёные; adapter 9.3→9.4 проверен; суммы trace сходятся; unresolved входит в cost per accepted; cache denominator учитывает eligibility; actual сверяется с plan и budget limit; артефакт содержит решение и handoff в Фазу 10. ✅ **Урок готов**
