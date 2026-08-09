# Failure diagnosis record

Заполни запись для одного неуспешного, остановленного или неоднозначного agent run.
Она должна позволить другому инженеру воспроизвести диагноз по trace, не доверяя
твоему выводу на слово. Не вставляй secrets, полные чувствительные arguments и сырой
provider reasoning.

## 1. Паспорт случая

- **Task / run ID:** `<стабильный ID>`
- **Источник:** `<собственный trace 7.1–7.3 / локальная fixture>`
- **Цель пользователя:** `<что должно было получиться>`
- **Текущий PlanStep:** `<step_id + objective + success criterion>`
- **Разрешённые tools и ограничения arguments:** `<детерминированный контракт шага>`
- **Run boundary:** `<step / time / cost budget>`
- **Фактический исход:** `<успех / остановка / неизвестно>`

## 2. Нормализованное окно trace

Оставь минимальное окно, достаточное для проверки диагноза. `Progress before/after` —
application-owned marker: checkpoint revision, набор completed steps или checksum
релевантных working facts.

| Step | PlanStep | Action fingerprint / безопасное summary | Observation | Progress before → after | Execution status |
|---:|---|---|---|---|---|
| 1 | `<id>` | `<tool + redacted arguments>` | `<ok / error_code>` | `<p0 → p1>` | `<consumed / executing>` |
| 2 | | | | | |
| 3 | | | | | |

## 3. Прогноз до запуска детектора

- **Последний подтверждённый прогресс:** `<step и доказательство>`
- **Первый подозрительный шаг:** `<номер либо «не установлен»>`
- **Предполагаемый вид:** `<repeated_cycle / plan_violation / controlled_stop / ambiguous_execution / tool_failure / budget_exhausted / no_failure_found>`
- **Что могло бы опровергнуть гипотезу:** `<контрпример или отсутствующее поле>`

## 4. Результат диагностики

```text
kind: <...>
critical_step: <номер / null>
evidence:
  - <факт из trace>
  - <нарушенный инвариант>
decision: <continue / stop / retry / replan / reconcile / escalate>
```

Ответь отдельно:

1. Это наблюдаемая поломка, ожидаемая control-остановка или только аварийный boundary?
2. Почему evidence достаточен для этого вывода?
3. Есть ли ложноположительное объяснение: легитимный polling, изменившееся состояние,
   новый target или долгий, но корректный шаг?

## 5. Решение и безопасная следующая попытка

- **Выбранное решение:** `<...>`
- **Почему не другой вариант:** `<особенно обоснуй retry>`
- **Если retry:** `<явный retryable error + idempotent tool + remaining budget + backoff>`
- **Если replan:** `<какой PlanStep или constraint меняется>`
- **Если reconcile:** `<какой внешний факт докажет, произошёл ли side effect>`
- **Как не повторить side effect:** `<idempotency key / lookup / server record / запрет replay>`

После изменения воспроизведи тот же случай и запиши новый trace:

- **Изменён ровно один фактор:** `<...>`
- **Ожидаемый новый исход:** `<...>`
- **Фактический новый исход:** `<...>`
- **Диагноз устранён:** `<да / нет + evidence>`

## 6. Handoff в 7.5

Сохрани случай как regression fixture. В `input` остаются цель, constraints и
нормализованный trace; в `expected` — проверяемый диагноз, а не свободное объяснение.

```json
{
  "input": {
    "goal": {"objective": "<...>"},
    "plan_constraints": {"<step_id>": {"allowed_tools": ["<tool>"]}},
    "trace": ["<нормализованные TraceStep>"]
  },
  "expected": {
    "kind": "<...>",
    "critical_step": null,
    "decision": "<...>"
  }
}
```

## Самопроверка

- [ ] Диагноз опирается на goal, PlanStep, Action, Observation и progress marker, а не
      на сходство формулировок.
- [ ] Найдено минимальное trace window и указано первое место, где вывод стал доказуем.
- [ ] Повтор без прогресса отличён от легитимного retry или polling.
- [ ] `approval_rejected`, `approval_expired`, `approval_stale` и `forbidden` не названы
      успешным действием или «дрейфом».
- [ ] `executing` без Observation не replay-ится до reconciliation.
- [ ] Достижение budget boundary не выдано за доказанную root cause.
- [ ] Retry разрешён только для явно retryable ошибки и idempotent tool.
- [ ] После исправления выполнен повторный прогон, а случай передан в 7.5.
