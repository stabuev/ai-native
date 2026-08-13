# Артефакт: FinOps-review actual vs plan

Передаваемая запись решения по бюджету AI-процесса. Расчёт строится кодом из
[`code/finops.py`](../code/finops.py), а вывод и действие заполняет владелец процесса.

Ниже сначала показан заполненный учебный пример. Скопируй структуру в свой файл и замени
цифры ссылками на собственные budget/trace evidence.

## 1. Scope и происхождение данных

| Поле | Учебный пример | Свой процесс |
|---|---|---|
| Период | `2026-08` | `<YYYY-MM / даты>` |
| Валюта | `USD` | `<...>` |
| Владелец бюджета | `ai-platform` | `<роль / команда>` |
| Baseline / comparator | direct comparator локального fixture 9.3 | `<budget 9.1: ссылка / версия>` |
| Planned | policy/cascade 9.2–9.3 | `<ссылка / версия>` |
| Actual source | 4 request records: cascade trace 9.3 и/или одношаговый static route | `<таблица / лог / export>` |
| Rate cards | fixture-rate-card-v1 | `<IDs + checked_at>` |
| Gate / outcome definition | faq-gate-v1, policy-gate-v2 | `<IDs + evidence>` |
| Сопоставимость с baseline | **не доказана в примере** | `<да / нет + почему>` |

Один отчёт использует один явно названный период, валюту и определение outcome. Если
workload или gate изменились, дельту стоимости показывай, но не называй savings.

## 2. Reconciliation бюджета

| Метрика | Значение | Как читать |
|---|---:|---|
| Baseline / direct comparator | 49.00 | direct route локального fixture 9.3; не сумма demo 9.1 |
| Planned routed cost | 21.50 | ожидание policy/cascade |
| Actual generation | 24.00 | все оплаченные генерации, включая неудачные |
| Actual assessment | 1.75 | все проверки runtime-gate |
| **Actual total** | **25.75** | generation + assessment |
| Variance to plan | +4.25 / +19.77% | факт выше ожидания |
| Variance to baseline | −23.25 | только дельта, пока не доказана сопоставимость outcomes |
| Warning threshold | 20.00 | 80% от лимита |
| Budget limit | 25.00 | утверждённая граница периода |
| **Budget status** | **over_limit** | превышение на 0.75 |

Проверка: `24.00 + 1.75 = 25.75`; сумма costs всех attempts совпадает с request totals.

## 3. Outcomes и unit economics

| Метрика | Значение | Знаменатель / правило |
|---|---:|---|
| Requests | 4 | уникальные `request_id` |
| Accepted | 3 / 75% | requests |
| Unresolved | 1 / 25% | requests |
| Escalated | 2 / 50% | requests с `len(attempts) > 1` |
| Cache hit | 1 / 3 = 33.3% | только cache-eligible requests |
| **Cost per accepted** | **25.75 / 3 = 8.58** | весь actual, включая unresolved spend |

Если `accepted = 0`, cost per accepted помечается `нет данных`, а не `0`. Если caching
ни к одному запросу не применим, cache-hit rate также равен `нет данных`.

## 4. Разрезы, которые объясняют отклонение

### По команде

| Team | Actual | Доля | Наблюдение |
|---|---:|---:|---|
| support | 2.50 | 9.7% | оба FAQ приняты на первой ступени |
| legal | 23.25 | 90.3% | две эскалации, одна завершилась unresolved |

### По task class и outcome

| Task class | Accepted | Unresolved | Actual | Гипотеза для проверки |
|---|---:|---:|---:|---|
| faq_reply | 2 | 0 | 2.50 | ранняя ступень подходит этому workload |
| policy_exception_review | 1 | 1 | 23.25 | сложный класс не соответствует плановой смеси либо ladder/gate требует пересмотра |

### По attempted model

| Model | Generation cost её попыток | Почему это не `accepted_by`-разрез |
|---|---:|---|
| fixture/economy-v1 | 4.00 | вызвана во всех четырёх requests |
| fixture/balanced-v1 | 8.00 | оплачена в двух эскалациях |
| fixture/frontier-v1 | 12.00 | приняла один результат |

Приписывать `17.75` запроса `req-003` только frontier-модели неверно: `5.00` generation
spend уже ушло на две ранние попытки, а `0.75` assessment показано отдельной статьёй.
Без `assessor_model_id` его нельзя честно распределить по моделям assessor.

## 5. Диагноз и действие

### Учебное решение

- **Сигнал:** actual выше plan на `4.25`, budget limit превышен на `0.75`, unresolved rate `25%`.
- **Где искать:** `legal / policy_exception_review` формирует `23.25` из `25.75`.
- **Что пока не заключаем:** отрицательная дельта к baseline не названа экономией; низкий cache-hit не доказывает, что кэш надо включить для всех.
- **Действие:** владелец policy вместе с владельцем gate разбирают `req-003` и `req-004`, проверяют фактическую долю сложных входов и причину unresolved.
- **Decision gate:** менять ladder, gate или бюджет только после повторного сравнения на одном workload и outcome-контракте.
- **Owner:** `legal-ai-owner`.
- **Срок:** `<дата>`.
- **Следующая проверка:** новый фиксированный период после одного согласованного изменения.

### Шаблон для своего решения

```text
Сигнал: <какая метрика и насколько отклонилась>
Локализация: <team / feature / task class / outcome / attempted model>
Evidence: <trace IDs, budget version, gate ID, rate cards>
Гипотеза причины: <что именно проверяем, не выдавая гипотезу за факт>
Действие: <одно изменение или сбор недостающих данных>
Owner: <роль / команда>
Due / review date: <дата>
Success criterion: <какая метрика должна измениться и что обязано не ухудшиться>
Rollback / escalation: <что делать при нарушении качества или лимита>
```

## 6. Handoff дальше по курсу

- **Назад в 9.1:** поставить ссылку на этот review в разделе `estimate → actual`, не
  дублируя независимо редактируемые фактические суммы.
- **В 10.1:** передать feature/task-class tags, budget owner и действие при превышении в план безопасной интеграции.
- **В 10.2:** превратить warning/hard limit и outcome-сигналы в мониторинг с владельцем реакции.
- **В 10.3:** автоматизировать стоимостную часть записи — usage, cost и fingerprint
  модели/prompt/config; request identity, attempts, outcome и cache eligibility остаются
  ответственностью точки интеграции.
- **В 12.3:** использовать проверенный actual cost и cost per outcome вместе со временем, качеством, стоимостью внедрения и обоснованной выгодой для ROI.

## Критерии приёмки

- [ ] Scope содержит период, валюту, владельца и источники baseline/plan/actual.
- [ ] Все request и attempt costs сходятся; дубликатов `request_id` нет.
- [ ] Generation и assessment показаны отдельно.
- [ ] Accepted, unresolved и escalation используют request-level знаменатель.
- [ ] Cost per accepted включает unresolved spend.
- [ ] Cache-hit использует только eligible-запросы и допускает `нет данных`.
- [ ] Есть разрез, который локализует главный cost/outcome driver.
- [ ] Warning threshold и hard limit различены; статус следует из чисел.
- [ ] Дельта названа savings только при доказанной сопоставимости workload, gate и outcomes.
- [ ] Решение содержит evidence, действие, owner, срок и критерий повторной проверки.
- [ ] Смета 9.1 ссылается на этот review как на единый источник actual.
