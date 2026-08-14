# Build record 12.2: vertical slice и evidence

Этот документ фиксирует не объём написанного кода, а соответствие реализации
`ready`-спецификации 12.1. Удали примеры и заполни фактическими ссылками, командами и
результатами собственного Capstone.

## 1. Паспорт сборки

| Поле | Значение |
|---|---|
| Capstone / rollout ID | `<...>` |
| Ссылка на спецификацию 12.1 | `<path / URL / version>` |
| Decision 12.1 | `ready` |
| Точный разрешённый scope | `<...>` |
| Environment | `<local fixture / sandbox / internal demo / другое>` |
| Build owner | `<...>` |
| Review date | `<YYYY-MM-DD>` |
| Текущий build decision | `<ready_for_measurement / revise / blocked>` |

Если decision 12.1 не был `ready`, останови сборку и вернись к указанному owner/action.

## 2. Component decisions

Компонент не обязан быть в проекте только потому, что изучался в курсе.

| Компонент | Решение `required / not_needed / deferred` | Какое свойство процесса обеспечивает | Evidence / причина | Trigger пересмотра |
|---|---|---|---|---|
| Детерминированный код | `<...>` | `<...>` | `<...>` | `<...>` |
| Model call | `<...>` | `<...>` | `<...>` | `<...>` |
| RAG | `<...>` | `<...>` | `<...>` | `<...>` |
| Tool/API/MCP | `<...>` | `<...>` | `<...>` | `<...>` |
| State/memory | `<...>` | `<...>` | `<...>` | `<...>` |
| Agent loop | `<...>` | `<...>` | `<...>` | `<...>` |
| Router/cascade | `<...>` | `<...>` | `<...>` | `<...>` |
| Multi-agent | `<...>` | `<...>` | `<...>` | `<...>` |

## 3. Перенос build contract из 12.1

| Поле | Фактический контракт сборки | Где исполняется | Test / evidence ID |
|---|---|---|---|
| Input contract | `<schema / source / validation / data class>` | `<module:function>` | `<...>` |
| Output contract | `<schema / accepted outcome / prohibited output>` | `<...>` | `<...>` |
| Обязательные stages | `<...>` | `<...>` | `<...>` |
| Разрешённые integrations | `<...>` | `<...>` | `<...>` |
| Human decision point | `<before which exact effect / not_applicable>` | `<...>` | `<...>` |
| Fallback / rollback | `<old path + trigger>` | `<...>` | `<...>` |
| Measurement events | `<event schema / safe fields>` | `<...>` | `<...>` |
| Regression cases | `<case IDs>` | `<...>` | `<...>` |
| Budget enforcement | `<cap + hold/fallback/stop>` | `<...>` | `<...>` |
| Build stop conditions | `<...>` | `<...>` | `<...>` |

## 4. Архитектура walking skeleton

```text
<actual input boundary>
→ <validation / policy>
→ <required processing stages>
→ <budget / quality / human gates where applicable>
→ <effect or accepted output boundary>
→ <measurement evidence>
↘ <fallback / controlled stop on named failures>
```

### Adapter map

| Boundary | Local deterministic adapter | Разрешённый real adapter, если применим | Failure behavior | Owner |
|---|---|---|---|---|
| Processor | `<...>` | `<... / not_applicable>` | `<...>` | `<...>` |
| Data/source | `<...>` | `<... / not_applicable>` | `<...>` | `<...>` |
| Effect/destination | `<...>` | `<... / not_applicable>` | `<...>` | `<...>` |
| State/checkpoint | `<...>` | `<... / not_applicable>` | `<...>` | `<...>` |
| Telemetry | `<...>` | `<... / not_applicable>` | `<...>` | `<...>` |

## 5. Воспроизводимость

### Setup

```bash
<commands without secrets>
```

### Local run

```bash
<command>
```

### Acceptance tests

```bash
<command>
```

- **Dependency manifest / lock:** `<path / none>`.
- **Fixture source and safety status:** `<...>`.
- **Required environment variables:** `<names only; no values / none>`.
- **Network requirement:** `<none / optional adapter / required and why>`.

## 6. Acceptance matrix

Добавляй только применимые scenarios. Для `not_applicable` укажи причину и trigger.

| Scenario ID | Изменение | Ожидаемое поведение | Фактический результат | Evidence path | Decision |
|---|---|---|---|---|---|
| `A-HAPPY` | разрешённый типовой input | accepted output + safe event | `<...>` | `<...>` | `<pass/fail>` |
| `A-INPUT` | invalid/prohibited input | block до запрещённого stage/effect | `<...>` | `<...>` | `<...>` |
| `A-SCOPE` | новый source/task/destination | block + re-review trigger | `<...>` | `<...>` | `<...>` |
| `A-PROCESS` | processor/provider failure | fallback или controlled block | `<...>` | `<...>` | `<...>` |
| `A-APPROVAL` | approve/reject exact output | decision bound to contract/request/output; no effect before approval; no regeneration | `<... / not_applicable>` | `<...>` | `<...>` |
| `A-BUDGET` | cap exceeded | agreed hold/fallback/stop before effect | `<... / not_applicable>` | `<...>` | `<...>` |
| `A-EFFECT` | destination failure | proven `not_applied` → agreed recovery; unknown state → block + reconciliation, no auto-repeat | `<... / not_applicable>` | `<...>` | `<...>` |
| `A-EVENT` | sensitive marker | marker absent from events/errors | `<...>` | `<...>` | `<...>` |
| `<regression ID>` | `<case from 12.1/previous phases>` | `<...>` | `<...>` | `<...>` | `<...>` |

## 7. Два обязательных traces

### Успешный trace

- **Input fixture ID:** `<...>`.
- **Stages and correlation IDs:** `<...>`.
- **Accepted outcome:** `<...>`.
- **Effect evidence или `not_applicable`:** `<...>`.
- **Measurement event:** `<path / ID>`.
- **Почему trace соответствует scope:** `<...>`.

### Существенный failure trace

- **Scenario ID:** `<...>`.
- **Injected failure:** `<...>`.
- **Последний разрешённый stage:** `<...>`.
- **Fallback / controlled stop:** `<...>`.
- **Доказательство отсутствия запрещённого/повторного effect:** `<...>`.
- **Safe event / error evidence:** `<path / ID>`.

## 8. Measurement handoff в 12.3

| Metric ID из 12.1 | Единица наблюдения | After source/event | Formula-ready fields | Sample/window status | Owner |
|---|---|---|---|---|---|
| `<M-OUT-1>` | `<...>` | `<...>` | `<...>` | `<not_started / collecting / complete>` | `<...>` |
| `<M-GR-1>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| `<M-OPS-1>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

- **Проверка сопоставимости с baseline:** `<same unit/task mix/period rules or gap>`.
- **Что ещё нельзя утверждать до 12.3:** `<...>`.

## 9. Governance и безопасное evidence

- **Связанные record IDs 11.1–11.5:** `<...>`.
- **Проверенные executable constraints:** `<...>`.
- **Открытые/reopened blockers:** `<none / ...>`.
- **Какие raw fields запрещены в logs/traces:** `<...>`.
- **Как проверено отсутствие raw data/secrets:** `<marker test / scanner / review>`.
- **Изменения scope, потребовавшие повторного review:** `<none / ...>`.

## 10. Ограничения и итоговое решение

- **Известные ограничения:** `<...>`.
- **Непроверенные assumptions:** `<...>`.
- **Deferred components и почему:** `<...>`.
- **Build decision:** `<ready_for_measurement / revise / blocked>`.
- **Основание:** `<spec/test/trace/record IDs>`.
- **Decision owner:** `<...>`.
- **Следующий шаг:** `<собирать after sample в 12.3 / исправить / закрыть blocker>`.
- **Trigger повторного build review:** `<provider/policy/source/schema/scope change / другое>`.

## Рубрика приёмки

- [ ] Сборка начата только после воспроизводимого `ready` в 12.1.
- [ ] Реализация использует точные input/output и scope, а не только название проекта.
- [ ] Каждый компонент имеет решение `required / not_needed / deferred` с основанием.
- [ ] Walking skeleton проходит всю фактическую границу от input до accepted output/effect и evidence.
- [ ] Локальный deterministic path запускается без сети, платного API и истории чата.
- [ ] `A-HAPPY` и минимум один существенный failure scenario воспроизводимы tests.
- [ ] Применимые policy, approval, budget, fallback и stop conditions исполняются кодом.
- [ ] Approval связано с contract ID, request ID, digest точного output и named reviewer; approve не запускает processing повторно.
- [ ] Failure trace доказывает отсутствие запрещённого или скрытого повторного effect.
- [ ] Measurement events содержат нужные IDs/поля и не содержат raw sensitive data или secrets.
- [ ] Команды setup/run/test и dependency manifest позволяют повторить результат.
- [ ] After-source связан с metric IDs 12.1, но эффект не объявлен до достаточного замера 12.3.
- [ ] Ограничения и gaps названы; `ready_for_measurement` не выдан за production approval.
- [ ] Итоговое решение следует из test/trace/governance evidence.

Если применимый пункт не выполнен, решение должно быть `revise` или `blocked`, а не
`ready_for_measurement`.
