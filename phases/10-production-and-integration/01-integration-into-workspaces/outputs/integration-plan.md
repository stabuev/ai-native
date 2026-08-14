# Артефакт: план безопасной интеграции AI-шага

Документ фиксирует одно решение о встраивании в существующий процесс. Это не список
пожеланий «добавить AI», а контракт между владельцем процесса, инженером и будущим
мониторингом. Исполняемый механизм — [`code/integration.py`](../code/integration.py).

Ниже показан заполненный учебный пример. Скопируй структуру в личный файл и замени
пример evidence своего процесса.

## 1. Решение и граница

| Поле | Учебный пример | Свой процесс |
|---|---|---|
| Процесс | обработка support ticket | `<название>` |
| Владелец процесса | support operations | `<роль / команда>` |
| Пользователь результата | support agent | `<кто принимает следующий шаг>` |
| Существующий шаг | человек читает тикет и формирует краткое описание | `<до AI>` |
| Точка встраивания | AI предлагает саммари до просмотра агентом | `<один ограниченный шаг>` |
| Следующий потребитель | UI тикета показывает summary и `needs_review` | `<система / человек>` |
| Почему шаг обратим | AI не отправляет ответ и не меняет тикет; можно вернуть ручную очередь | `<evidence>` |
| Out of scope | автоответ клиенту, изменение приоритета, закрытие тикета | `<что AI не делает>` |

**Решение:** `<встроить / пилотировать / не встраивать пока>`.

**Основание:** `<ссылка на baseline процесса, eval/release gate, FinOps-review 9.4 и
ограничения>`.

Если точку нельзя отделить от необратимого side effect, обычная fallback-обёртка
недостаточна: вернись к authorization и HITL из 6.5/7.3.

## 2. Input/output contract

### Input

```text
type: support ticket text
required: non-empty body
data class: internal
forbidden: credentials, payment data, unrelated conversation history
```

Свой input contract:

```text
<тип, обязательные поля, допустимый scope, запрещённые данные>
```

### Output

```json
{
  "summary": "непустая строка",
  "needs_review": true
}
```

| Проверка | Учебное правило | Свой validator |
|---|---|---|
| Форма | output — `dict` | `<...>` |
| Обязательные поля | `summary`, `needs_review` | `<...>` |
| Типы | `summary: str`, `needs_review: bool` | `<...>` |
| Минимальный смысловой gate | `summary.strip()` непустой | `<...>` |
| Более глубокое качество | Eval ID / release gate из 2.5 или 7.5 | `<ссылка>` |

AI и fallback проходят **один** минимальный output contract. Если fallback намеренно
создаёт другой бизнес-исход, различие должно быть представлено полем вроде
`needs_review`, а не спрятано в тексте.

## 3. Маршруты и failure policy

| Ситуация | Класс | Разрешённый итог | Event status / поле причины | Действие |
|---|---|---|---|---|
| AI вернул valid output | обычный путь | AI result | `ok / —` | продолжить |
| Flag выключен | planned degradation | ручная очередь | `degraded / trigger=feature_disabled` | продолжить через fallback |
| Provider timeout | recoverable failure | ручная очередь | `degraded / trigger=recoverable_ai_error` | продолжить, считать degradation |
| Пустой summary | invalid AI output | ручная очередь | `degraded / trigger=invalid_ai_output` | сохранить case для eval |
| Неожиданный `KeyError` | deployment defect | результата нет | `failed / failure=unexpected_ai_error` | поднять ошибку, alert owner |
| Fallback упал или невалиден | полный отказ | результата нет | `failed / failure=fallback_*` | `IntegrationUnavailable`, incident path |

### Явный список recoverable errors

```text
TimeoutError     — да: запрос безопасно уходит человеку
ConnectionError  — да: запрос безопасно уходит человеку
KeyError         — нет: вероятен defect deployment
TypeError        — нет: вероятен defect contract/integration
```

Свой список:

```text
<error class> — <fallback разрешён / нет> — <почему>
```

### Fallback contract

- **Путь:** `manual_review_queue`.
- **Возвращает:** `{"summary": "Передано человеку", "needs_review": true}`.
- **Что теряет пользователь:** готовое саммари не появляется автоматически.
- **Что сохраняется:** тикет остаётся доступен и явно ждёт человека.
- **Что делать при отказе fallback:** не подставлять фиктивное саммари; создать failed
  event и передать `IntegrationUnavailable` incident boundary.

Свой fallback: `<путь, допустимый результат, потеря функции, полный failure path>`.

## 4. Trusted context и данные

| Поле / решение | Источник | Проверка |
|---|---|---|
| `request_id` | application runtime | уникален в периоде |
| `feature` | deployment config | `ticket_summary` |
| `task_class` | trusted routing policy | `support_ticket` |
| `rollout_segment` | trusted targeting / feature-flag context | стабильное имя управляемой cohort, например `internal_support_pilot` |
| `rollout_id` | deployment / rollout configuration | стабильная версия пилота, например `ticket-summary-r1` |
| `enabled` | feature-flag decision для request/segment | строго `bool`, не ответ модели |
| actor / permissions | authenticated application context | AI не расширяет доступ |
| input data | текущий тикет | только разрешённые поля |
| event content | integration boundary | без prompt, response и raw exception message |

Дополнить для своего процесса:

```text
identity source: <...>
action/object permissions: <...>
data classification: <...>
allowed destination/provider/configuration: <...>
retention/redaction owner: <...>
```

Одного обещания «платформа корпоративная» недостаточно. Нужны точная редакция, admin
configuration и подтверждение владельца данных.

## 5. Rollout и rollback

### Этапы запуска

| Этап | Сегмент | Длительность / sample | Что сравниваем | Решение принимает |
|---|---|---|---|---|
| Offline | записанный fixture | 14 behavioral checks + Eval ID | все маршруты и contract | engineer |
| Pilot | внутренняя support-группа | `<период / N>` | AI vs fallback по одному outcome contract | product + support owner |
| Expand | `<доля / сегменты>` | `<...>` | quality, degradation, latency, cost | `<owner>` |
| Default | `<eligible scope>` | постоянный review | те же guards, flag остаётся | `<owner>` |

Rollout не расширяется только потому, что «ошибок мало». Нужны одновременно технический
и outcome-gate.

### Decision gates

| Сигнал | Pilot gate | Rollback trigger | Источник дальше |
|---|---:|---:|---|
| valid AI output rate | `≥ <...>` | `< <...>` | boundary events + 10.2 |
| degradation rate | `≤ <...>` | `> <...>` | boundary events + 10.2 |
| failed requests | `0` для protected slice | `> 0`; в 10.2 задаётся `rollback_on_any_failure=True` | boundary events + 10.2 |
| outcome quality | не хуже baseline | critical regression | eval / human review |
| p95 latency | `≤ <...>` | `> <...>` | 10.2 |
| actual vs budget | в пределах plan/warning | `over_limit` action | 9.4 + 10.3 |

- **Rollback action:** `<выключить feature для какого scope; куда уйдут новые requests>`.
- **Rollback owner:** `<роль / on-call>`.
- **Срок реакции:** `<...>`.
- **Условие повторного включения:** `<какое evidence должно появиться>`.

## 6. Событие для 10.2

Минимальная схема:

```json
{
  "request_id": "req-001",
  "feature": "ticket_summary",
  "task_class": "support_ticket",
  "rollout_segment": "internal_support_pilot",
  "rollout_id": "ticket-summary-r1",
  "status": "ok | degraded | failed",
  "route": "ai | fallback | none",
  "trigger": "feature_disabled | recoverable_ai_error | invalid_ai_output | null",
  "failure": "unexpected_ai_error | ai_validation_error | fallback_error | fallback_validation_error | invalid_fallback_output | null",
  "error_type": "TimeoutError | null"
}
```

10.1 определяет **смысл** событий. В 10.2 event sink добавит измеренные приложением
`observed_at` и `latency_ms`, затем соберёт окно, показатели здоровья и решение
`continue` / `hold` / `rollback`. Не добавляй в event рабочий контент «на всякий случай».

## 7. Handoff FinOps 9.4 → production

| Поле / решение 9.4 | Где сохраняется в интеграции |
|---|---|
| `request_id`, `feature`, `task_class`, `rollout_segment`, `rollout_id` | event + usage/outcome envelope |
| budget owner | rollout/rollback owner и alert routing |
| warning / hard limit | decision gates выше |
| действие при `over_limit` | `<ограничить scope / review / иной согласованный путь>` |
| actual outcome | `<где появится accepted/unresolved или domain outcome>` |

Нельзя объявлять fallback бесплатным: деградировавший request, ручная работа и
неуспешные AI-attempts остаются частью actual cost и outcome-профиля.

## 8. Критерии приёмки

- [ ] Выбрана одна ограниченная точка, а не абстрактное «добавить AI в процесс».
- [ ] Названы следующий потребитель результата и запрещённые side effects.
- [ ] Input/output contracts проверяемы и одинаково применяются к AI и fallback.
- [ ] Fallback приводит к допустимому, явно degraded исходу; его отказ не скрывается.
- [ ] Recoverable errors перечислены, неожиданный defect не маскируется.
- [ ] `request_id`, `rollout_segment`, `rollout_id`, feature flag, permissions и attribution приходят из trusted context.
- [ ] Событие различает `ok`, `degraded`, `failed` и не содержит raw content/errors.
- [ ] Pilot имеет сегмент, outcome gate, rollback trigger, owner и срок реакции.
- [ ] FinOps fields и действие при warning/`over_limit` продолжают review 9.4.
- [ ] Все 14 behavioral checks зелёные, а собственный сценарий прогнан по каждому route.

План готов к передаче, когда инженер может реализовать boundary без догадок, а владелец
процесса — принять решение о rollout по evidence, не читая исходный код.
