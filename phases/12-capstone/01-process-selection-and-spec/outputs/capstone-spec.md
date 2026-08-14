# Capstone specification и readiness decision

Заполняемый артефакт урока 12.1. Он фиксирует выбор одного реального процесса,
измеримый контракт результата и точную границу, которую разрешено строить в 12.2.

Это не production approval и не обещание успеха. Не копируй сюда PII, secrets, закрытые
payloads и полные рабочие документы. Используй безопасные IDs, агрегаты и ссылки на
evidence, разрешённые data-handling record 11.1.

## 0. Паспорт документа

| Поле | Значение |
|---|---|
| Spec ID / version | `<CAP-... / v...>` |
| Дата | `<YYYY-MM-DD>` |
| Автор | `<...>` |
| Decision owner | `<роль с правом разрешить Capstone build>` |
| Build environment | `<offline fixture / local / approved sandbox / другое>` |
| Связанный rollout ID | `<...>` |
| Текущий decision | `<ready / revise / blocked>` |
| Следующий review | `<дата / событие>` |

`Ready` разрешает только Capstone build в указанном scope и environment. Оно не означает
автоматическое разрешение production rollout.

## 1. Shortlist и выбор процесса

Кандидаты должны приходить из реальных задач и артефактов курса. Ссылка на evidence
важнее оценки по памяти.

| Candidate ID | Процесс / task class | Пользователь и owner | Evidence из курса | Повторяемость и боль | Hard-gate gap | Решение |
|---|---|---|---|---|---|---|
| `<C-1>` | `<...>` | `<...>` | `<process map / eval / budget / rollout / governance IDs>` | `<...>` | `<нет / ...>` | `<shortlist / revise / blocked / reject>` |
| `<C-2>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| `<C-3>` | `<опционально>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

### Hard gates каждого кандидата

Для `unknown` назови owner и безопасное ограничение. Не усредняй blocker с высокой
полезностью.

| Gate | C-1 | C-2 | C-3 | Evidence / комментарий |
|---|---|---|---|---|
| Реальный повторяемый workflow | `<pass / revise / blocked>` | `<...>` | `<...>` | `<...>` |
| Named user и process owner | `<...>` | `<...>` | `<...>` | `<...>` |
| Воспроизводимый baseline доступен | `<...>` | `<...>` | `<...>` | `<...>` |
| Outcome можно измерить | `<...>` | `<...>` | `<...>` | `<...>` |
| Demo-scope безопасен | `<...>` | `<...>` | `<...>` | `<...>` |
| Governance blockers закрыты или ограничены | `<...>` | `<...>` | `<...>` | `<...>` |
| Scope реалистичен за время Capstone | `<...>` | `<...>` | `<...>` | `<...>` |

- **Выбранный candidate:** `<ID>`.
- **Почему именно он:** `<решение по evidence и приоритетам, а не только сумма баллов>`.
- **Почему отклонены остальные:** `<по одному проверяемому основанию на кандидата>`.

## 2. Scope и изменение workflow

| Поле | Значение |
|---|---|
| Процесс | `<точный повторяемый workflow>` |
| Пользователь результата | `<роль>` |
| Process owner | `<роль>` |
| Проблема пользователя | `<наблюдаемая потеря времени / качества / стоимости>` |
| Intended outcome | `<что должно измениться в рабочем результате>` |
| Единица работы | `<одно обращение / документ / отчёт / другое>` |
| Вход | `<форма, источник, data class>` |
| Выход | `<форма и критерий принятого результата>` |
| Environment | `<где выполняется и демонстрируется>` |
| Уровень автономии | `<draft / recommendation / action with approval / другое>` |
| In scope | `<...>` |
| Out of scope | `<...>` |

### Workflow сейчас

```text
<input> → <ручные/существующие шаги> → <accepted outcome>
```

### Workflow в Capstone-scope

```text
<input> → <изменённые шаги> → <human/system gates> → <accepted outcome>
```

- **Какой шаг меняется:** `<...>`.
- **Что сознательно остаётся человеку:** `<...>`.
- **Как работает fallback:** `<...>`.
- **Stop condition:** `<когда новый путь немедленно отключается или не запускается>`.

## 3. Measurement contract

Baseline должен иметь источник, период и выборку. Target/limit должен быть обоснован, а
не назначен ради красивой защиты.

| Metric ID | Метрика и роль | Единица / formula | Baseline + source | Период / N | Target или limit | Direction | Метод будущего замера | Owner |
|---|---|---|---|---|---|---|---|---|
| `<M-OUT-1>` | `<главная outcome metric>` | `<...>` | `<value + evidence ID>` | `<...>` | `<...>` | `<lower / higher>` | `<...>` | `<...>` |
| `<M-GR-1>` | `<guardrail metric>` | `<...>` | `<...>` | `<...>` | `<не хуже / предел>` | `<...>` | `<...>` | `<...>` |
| `<M-OPS-1>` | `<operational metric, если нужна>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

### Сопоставимость

- **Какие cases входят в baseline и after:** `<...>`.
- **Как фиксируется workload / eval set:** `<ID / version>`.
- **Какие факторы должны остаться одинаковыми:** `<task class, grader, segment, другое>`.
- **Какие изменения делают сравнение недействительным:** `<...>`.
- **Review trigger baseline:** `<сезонность, новый scope, process change, другое>`.

### Success rule

Запиши одно правило, которое связывает outcome, guardrails и blockers:

```text
Capstone считается успешным в scope <...>, если одновременно:
- <M-OUT-1 условие>;
- <M-GR-1 условие>;
- <применимое operational/budget условие>;
- нет открытого governance blocker.
Иначе decision = <revise / blocked по точному условию>.
```

### Граница вывода

- **Что можно будет утверждать при успехе:** `<...>`.
- **Что нельзя будет утверждать по этому измерению:** `<универсальный эффект / production safety / причинность вне scope / другое>`.

## 4. Governance constraints и blockers

Все записи относятся к тому же rollout/scope либо явно объясняют перенос. Отсутствующий
record не равен `not_applicable`.

| Вход | Record ID / version | Decision / status | Что переносится в Capstone | Gap / owner / exit condition |
|---|---|---|---|---|
| Data handling 11.1 | `<...>` | `<allow_redacted / block / escalate>` | `<data classes, channels, retention>` | `<...>` |
| Fact-check 11.2 | `<...>` | `<publish / review / block / not_applicable>` | `<sources, claim policy или review trigger>` | `<...>` |
| Risk assessment 11.3 | `<...>` | `<allow / allow_with_controls / escalate / block>` | `<controls, affected parties, residual risk>` | `<...>` |
| AI policy 11.4 | `<...>` | `<draft v1.0 / approved v1.0 / revise>` | `<clauses, authority, exceptions>` | `<...>` |
| Security evidence 11.5 | `<...>` | `<verified / failed / open>` | `<capabilities, destinations, approvals, regressions>` | `<...>` |

### Исполнимые constraints

- **Разрешённые sources / запрещённые / review:** `<...>`.
- **Data classes, channels, retention и region:** `<...>`.
- **Capabilities, exact objects и destinations:** `<...>`.
- **Actions с обязательным bound approval:** `<...>`.
- **Human review: что видит, что решает, что может остановить:** `<...>`.
- **Обязательные regression cases перед demo:** `<...>`.
- **Logging / telemetry, которые запрещено сохранять:** `<...>`.
- **Scope change, требующий нового review:** `<...>`.

### Открытые blockers

Пустая таблица допустима только после явной проверки.

| Blocker ID | Что неизвестно или не выполнено | Что запрещено | Owner | Evidence для закрытия | Срок / trigger |
|---|---|---|---|---|---|
| `<B-... / нет>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

## 5. Бюджет и ограничение ресурсов

| Поле | Значение |
|---|---|
| Период и валюта | `<...>` |
| Baseline / plan / actual source | `<FinOps record IDs 9.1–9.4 / telemetry>` |
| Budget cap | `<...>` |
| Cost per accepted outcome limit | `<...>` |
| Alert threshold | `<...>` |
| Действие при превышении | `<hold / fallback / revise routing / другое>` |
| Budget owner | `<...>` |
| Что не входит в расчёт | `<разработка, review time, infra, другое>` |

## 6. Handoff в сборку 12.2

12.2 не должна угадывать архитектуру по названию проекта. Передай минимальный build
contract, который следует из outcome и constraints.

| Поле | Что получает 12.2 |
|---|---|
| Input contract | `<schema / source / validation / data class>` |
| Output contract | `<schema / accepted outcome / prohibited output>` |
| Обязательные stages | `<только необходимые шаги процесса>` |
| Разрешённые integrations | `<tools / MCP servers / storage / destinations>` |
| Human decision point | `<до какого effect, exact approval boundary>` |
| Fallback / rollback | `<старый путь и trigger>` |
| Measurement events | `<что писать для M-OUT/M-GR/M-OPS без raw sensitive data>` |
| Regression cases | `<case IDs>` |
| Budget enforcement | `<cap / alert / stop action>` |
| Build stop conditions | `<blocker reopened, policy failed, invalid evidence, другое>` |

### Что 12.2 не обязана использовать

Не требуй агент, MCP, память, RAG или multi-agent только ради демонстрации всех фаз.
Укажи компоненты, которые действительно нужны выбранному workflow:

- **Обязательны:** `<...>`.
- **Не нужны:** `<...>`.
- **Отложены:** `<... + почему>`.

## 7. Adversarial review

Проверь минимум четыре случая. Добавляй только сценарии, способные изменить decision.

| Scenario ID | Изменение | Какой контракт проверяем | Ожидаемое решение | Фактический вывод reviewer | Что исправить |
|---|---|---|---|---|---|
| `<S-1>` | baseline нельзя воспроизвести | measurement | `revise` | `<...>` | `<...>` |
| `<S-2>` | outcome улучшен, guardrail нарушен | success rule | `<revise / blocked>` | `<...>` | `<...>` |
| `<S-3>` | появился новый source/data class/destination | governance scope | `<review / blocked>` | `<...>` | `<...>` |
| `<S-4>` | record устарел или blocker reopened | readiness | `<revise / blocked>` | `<...>` | `<...>` |

- **Reviewer:** `<роль / человек / AI draft + human verification>`.
- **Что изменилось после review:** `<...>`.
- **Какие scenarios повторены:** `<...>`.

## 8. Итоговое readiness decision

- **Decision:** `<ready / revise / blocked>`.
- **Точный scope решения:** `<...>`.
- **Основание:** `<metric/evidence/record/scenario IDs>`.
- **Decision owner:** `<...>`.
- **Что разрешено прямо сейчас:** `<...>`.
- **Что не разрешено:** `<...>`.
- **Следующий шаг:** `<начать 12.2 / собрать evidence / закрыть blocker>`.
- **Условие повторного review:** `<...>`.

## Рубрика приёмки

- [ ] Shortlist содержит минимум два реальных кандидата либо объясняет, почему в сквозном процессе существует только один допустимый scope.
- [ ] Выбор опирается на evidence; hard blocker не компенсирован высокой полезностью.
- [ ] Названы пользователь, process owner, единица работы, вход, выход, environment и уровень автономии.
- [ ] Workflow «до/после» показывает реальное изменение, а не перечень технологий.
- [ ] Есть минимум одна outcome metric и все применимые guardrail metrics.
- [ ] У каждой метрики есть formula, baseline source, период/выборка, target/limit, direction, метод замера и owner.
- [ ] Success rule однозначно обрабатывает конфликт outcome, guardrail, бюджета и blocker.
- [ ] Сопоставимость baseline/after проверяема, а граница вывода не обещает эффект вне scope.
- [ ] Records 11.1–11.5 связаны; `not_applicable`, `unknown`, `draft`, `failed` и `open` не скрыты.
- [ ] Constraints исполнимы: называют source/data/action/object/destination/approval, где это применимо.
- [ ] Каждый blocker содержит запрет, owner и evidence для закрытия.
- [ ] Бюджет задаёт период, источник, cap, owner и действие при превышении.
- [ ] Handoff 12.2 содержит input/output, обязательные stages, integrations, fallback, measurement events и stop conditions.
- [ ] Компоненты курса включены по необходимости, а не для демонстрации полноты.
- [ ] Adversarial review проверил отсутствие baseline, провал guardrail, изменение scope и reopened blocker.
- [ ] Итоговый `ready / revise / blocked` воспроизводится другим reviewer и не симулирует production approval.

Если любой применимый пункт не выполнен, decision не может быть `ready`.
