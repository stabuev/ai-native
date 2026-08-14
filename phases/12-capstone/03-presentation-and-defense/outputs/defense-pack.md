# Defense pack 12.3: claims, evidence и решение

Этот шаблон превращает спецификацию 12.1 и build record 12.2 в проверяемую защиту.
Заполняй его ссылками на фактические records, а не копиями независимо редактируемых
таблиц. Удали примеры и placeholders; неприменимое поле пометь `not_applicable` с причиной.

## 0. Паспорт защиты

| Поле | Значение |
|---|---|
| Capstone / rollout ID | `<...>` |
| Версия и ссылка на спецификацию 12.1 | `<...>` |
| Версия и ссылка на build record 12.2 | `<...>` |
| Environment защиты | `<local fixture / sandbox / approved internal pilot>` |
| Аудитория | `<роли, принимающие решение>` |
| Decision owner | `<роль / имя>` |
| Decision ask | `<continue pilot / revise and remeasure / stop / request production review>` |
| Дата защиты | `<YYYY-MM-DD>` |
| Версия defense pack | `<...>` |

## 1. Входной gate

| Проверка | Evidence | Status | Если не пройдена |
|---|---|---|---|
| Decision 12.1 = `ready` | `<spec section / ID>` | `<pass / fail>` | `<вернуться в 12.1>` |
| Decision 12.2 = `ready_for_measurement` | `<build record / ID>` | `<pass / fail>` | `<revise / blocked>` |
| After-source связан с metric IDs | `<measurement handoff>` | `<complete / collecting / missing>` | `<inconclusive + owner/action>` |
| Baseline и after сопоставимы | `<comparison record>` | `<pass / gap>` | `<remeasure / limit claim>` |
| Demo и measurement разрешены | `<governance IDs / authority>` | `<pass / blocked>` | `<ограничить или остановить>` |
| Evidence безопасен для передачи | `<marker test / review / scanner>` | `<pass / fail>` | `<очистить и повторить>` |

**Gate decision:** `<proceed / rehearse_only / revise / blocked>`.

**Основание:** `<evidence IDs>`.

При `rehearse_only` можно готовить структуру защиты, но claims об эффекте остаются
`inconclusive` до завершения сопоставимого after-sample.

## 2. Decision question и граница

- **Какое решение требуется:** `<один конкретный вопрос>`.
- **Кто принимает решение:** `<authority / owner>`.
- **Пользователь и единица работы:** `<...>`.
- **Точный pilot-scope:** `<...>`.
- **Out of scope:** `<...>`.
- **Что защита может доказать:** `<...>`.
- **Что она не доказывает:** `<production safety / universal effect / causal effect outside scope / другое>`.

## 3. Evidence inventory

| Evidence ID | Source / version | Owner | Что подтверждает | Safe to share | Ограничение |
|---|---|---|---|---|---|
| `<EV-SPEC-1>` | `<capstone-spec.md@...>` | `<...>` | `<scope, metric contract, success rule>` | `<yes / restricted>` | `<...>` |
| `<EV-BUILD-1>` | `<build-record.md@...>` | `<...>` | `<vertical slice, decisions, tests>` | `<...>` | `<...>` |
| `<EV-TRACE-HAPPY>` | `<trace path / ID>` | `<...>` | `<accepted outcome>` | `<...>` | `<...>` |
| `<EV-TRACE-FAIL>` | `<trace path / ID>` | `<...>` | `<fallback / controlled stop>` | `<...>` | `<...>` |
| `<EV-MEASURE-...>` | `<eval / telemetry / timing report>` | `<...>` | `<metric IDs>` | `<...>` | `<...>` |
| `<EV-COST-...>` | `<FinOps / TCO record>` | `<...>` | `<cost boundary>` | `<...>` | `<...>` |
| `<EV-GOV-...>` | `<records 11.1–11.5>` | `<...>` | `<allowed scope / controls / gaps>` | `<...>` | `<...>` |

Не включай raw sensitive data, secrets, private chain-of-thought и запрещённые identifiers.

## 4. Что изменилось в процессе

### До

```text
<input → stages → output/effect → measurement>
```

### В Capstone-scope

```text
<input → validation/policy → required stages → human/quality/budget gates
 → output/effect → safe measurement event
 ↘ fallback / controlled stop>
```

### Component decisions

| Component | `required / not_needed / deferred` | Какое свойство обеспечивает | Evidence / причина |
|---|---|---|---|
| Deterministic code | `<...>` | `<...>` | `<...>` |
| Model call | `<...>` | `<...>` | `<...>` |
| RAG | `<...>` | `<...>` | `<...>` |
| Tool/API/MCP | `<...>` | `<...>` | `<...>` |
| State/memory | `<...>` | `<...>` | `<...>` |
| Agent loop | `<...>` | `<...>` | `<...>` |
| Router/cascade | `<...>` | `<...>` | `<...>` |
| Multi-agent | `<...>` | `<...>` | `<...>` |

Отсутствие компонента не является дефицитом, если спецификация не требует его свойства.

## 5. Проверка сопоставимости

| Поле | Baseline | After | Match / gap | Evidence / действие |
|---|---|---|---|---|
| Единица наблюдения | `<...>` | `<...>` | `<...>` | `<...>` |
| Formula и filters | `<...>` | `<...>` | `<...>` | `<...>` |
| Workload / eval set ID | `<...>` | `<...>` | `<...>` | `<...>` |
| Task mix / slices | `<...>` | `<...>` | `<...>` | `<...>` |
| N и период | `<...>` | `<...>` | `<...>` | `<...>` |
| Aggregation | `<mean / median / p95 / rate>` | `<...>` | `<...>` | `<...>` |
| Grader / rubric / timer | `<...>` | `<...>` | `<...>` | `<...>` |
| Configuration fingerprint | `<not_applicable / ...>` | `<...>` | `<...>` | `<...>` |

**Comparison decision:** `<comparable / comparable_with_limits / not_comparable>`.

**Какие claims ограничивает gap:** `<claim IDs>`.

## 6. Результаты по metric contracts

Покажи исходные значения до производных процентов. Для долей различай процентные пункты
и относительное изменение. При baseline `0` относительную дельту пометь `undefined`.

| Metric ID / role | Unit / aggregation | Baseline (N/window) | After (N/window) | Absolute change | Relative change / pp | Target/limit | Result | Evidence |
|---|---|---|---|---|---|---|---|---|
| `<M-OUT-1 / outcome>` | `<...>` | `<...>` | `<...>` | `<...>` | `<... / undefined>` | `<...>` | `<pass / fail / inconclusive>` | `<...>` |
| `<M-GR-1 / guardrail>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| `<M-OPS-1 / operational>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

### Success rule из 12.1

```text
<вставь ссылку и точную версию правила, не переписывая его после результата>
```

**Rule result:** `<pass / fail / inconclusive / blocked>`.

**Почему:** `<metric + blocker evidence IDs>`.

## 7. Claim–evidence matrix

| Claim ID | Точный claim | Metric / evidence IDs | Сопоставимость | Status | Граница вывода | Что нужно при gap |
|---|---|---|---|---|---|---|
| `<CL-1>` | `<наблюдение + scope + unit>` | `<...>` | `<pass / gap>` | `<supported_in_scope / inconclusive / not_supported / blocked>` | `<...>` | `<owner/action/evidence>` |
| `<CL-2>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

Каждое существенное число в deck должно вести к claim ID, а из него — к source/evidence ID.

## 8. Экономика и ROI

### Граница

| Поле | Значение | Evidence / assumption |
|---|---|---|
| Горизонт | `<pilot month / quarter / другое>` | `<...>` |
| Валюта и дата rates | `<...>` | `<...>` |
| Сопоставимый workload | `<volume / accepted outcomes>` | `<...>` |
| Baseline process cost | `<...>` | `<counterfactual source>` |
| Residual legacy / manual cost | `<0 / ...>` | `<в TCO или вычтен из avoided cost>` |
| Avoided process cost | `<...>` | `<что действительно перестаём нести>` |
| Incremental monetized benefit | `<0 / ...>` | `<method + owner + evidence>` |
| Implementation / setup | `<...>` | `<...>` |
| Model/API/compute/storage | `<...>` | `<...>` |
| Human review / error handling | `<...>` | `<...>` |
| Monitoring / support / maintenance | `<...>` | `<...>` |
| Excluded cost | `<...>` | `<почему и как ограничивает claim>` |

```text
gross_financial_benefit = avoided_process_cost + incremental_benefit
solution_TCO = сумма всех включённых cost categories
net_benefit = gross_financial_benefit − solution_TCO
ROI% = net_benefit / solution_TCO × 100
```

Если TCO неполон, назови расчёт `partial unit economics`, а ROI status — `inconclusive`.
Не переноси весь baseline в avoided cost автоматически: остаточные legacy- и ручные
затраты должны учитываться ровно один раз, а не исчезать из обеих сторон расчёта.

### Sensitivity

| Scenario | Workload / benefit assumption | TCO assumption | Net benefit | ROI | Меняет рекомендацию? |
|---|---|---|---|---|---|
| Conservative | `<...>` | `<...>` | `<...>` | `<...>` | `<yes / no>` |
| Base | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

**Economics claim status:** `<supported_in_scope / inconclusive / not_supported>`.

## 9. Demo runbook

- **Цель demo:** `<что оно делает наблюдаемым>`.
- **Разрешённая fixture ID:** `<...>`.
- **Environment:** `<...>`.
- **Setup command:** `<...>`.
- **Happy-path command:** `<...>`.
- **Ожидаемые checkpoints:** `<...>`.
- **Accepted output/effect evidence:** `<...>`.
- **Failure scenario и команда:** `<...>`.
- **Ожидаемый fallback / controlled stop:** `<...>`.
- **Safe event / trace:** `<...>`.
- **Stop condition:** `<...>`.
- **Запасной local path / сохранённый trace:** `<...>`.
- **Что нельзя показывать:** `<raw data / secret / field names>`.

Демо подтверждает исполнимость сценария, но не заменяет after-sample.

## 10. Структура deck

| Экран | Decision value | Claims / evidence | Что не утверждаем |
|---|---|---|---|
| 1. Decision question и scope | `<...>` | `<rollout/spec IDs>` | `<...>` |
| 2. Baseline и проблема | `<...>` | `<metric/source IDs>` | `<...>` |
| 3. Изменение workflow | `<...>` | `<build/component IDs>` | `<...>` |
| 4. Demo | `<...>` | `<trace IDs>` | `<эффект по одному прогону>` |
| 5. Outcome + guardrails | `<...>` | `<claim IDs>` | `<...>` |
| 6. Economics | `<...>` | `<cost/ROI IDs>` | `<...>` |
| 7. Governance и gaps | `<...>` | `<record IDs>` | `<production approval>` |
| 8. Recommendation | `<...>` | `<success rule + statuses>` | `<...>` |

Измени количество экранов под аудиторию; не добавляй раздел ради симметрии.

## 11. Governance, риски и ограничения

- **Применимые record IDs 11.1–11.5:** `<...>`.
- **Policy status и authority:** `<...>`.
- **Verified executable controls:** `<...>`.
- **Residual risks:** `<...>`.
- **Open / reopened gaps:** `<...>`.
- **Scope changes после review:** `<none / ...>`.
- **Какие claims ограничены governance status:** `<...>`.
- **Production review всё ещё требуется для:** `<...>`.

## 12. Карта компетенций с evidence

Capstone не обязан содержать все технологии курса. Подтверди способность ссылкой на
релевантный artifact, trace, eval или решение; `not_needed` в архитектуре 12.2 не значит,
что компетенция не освоена.

| Результат курса / фаза | Evidence ID / ссылка | Что именно демонстрирует | Gap / next practice |
|---|---|---|---|
| LLM: токены, контекст, inference, доверие | `<...>` | `<...>` | `<...>` |
| Воспроизводимые prompts и eval | `<...>` | `<...>` | `<...>` |
| Текст / документы / RAG | `<...>` | `<...>` | `<...>` |
| Skills, memory, projects, context | `<...>` | `<...>` | `<...>` |
| Data / analytics / validation | `<...>` | `<...>` | `<...>` |
| Tool use / MCP / access control | `<...>` | `<...>` | `<...>` |
| Agent engineering и release gate | `<...>` | `<...>` | `<...>` |
| Multi-agent coordination | `<...>` | `<...>` | `<...>` |
| Model economics / FinOps | `<...>` | `<...>` | `<...>` |
| Integration / telemetry / operations | `<...>` | `<...>` | `<...>` |
| Governance / safety / policy | `<...>` | `<...>` | `<...>` |
| Capstone: spec → build → defense | `<...>` | `<...>` | `<...>` |

Не отмечай компетенцию освоенной одной галочкой без evidence.

## 13. Adversarial rehearsal

| Review attempt | Вопрос / objection | Ответ и evidence ID | Найденный gap | Исправление источника | Re-review result |
|---|---|---|---|---|---|
| `1` | `<...>` | `<...>` | `<...>` | `<claim / calculation / deck / runbook>` | `<pass / repeat>` |

Минимально проверь сопоставимость, critical slice, guardrails, полный cost boundary,
обоснование выгоды, failure behavior, data boundary и предел production claims.

## 14. Итоговая рекомендация

- **Claim statuses:** `<CL-... = supported_in_scope / inconclusive / not_supported / blocked>`.
- **Success rule result:** `<pass / fail / inconclusive / blocked>`.
- **Recommendation:** `<continue pilot / revise and remeasure / stop / request production review>`.
- **Почему:** `<claim, metric, cost, governance evidence IDs>`.
- **Что нельзя утверждать:** `<...>`.
- **Следующий evidence:** `<...>`.
- **Owner:** `<...>`.
- **Review date / trigger:** `<...>`.
- **Кто имеет право на следующее решение:** `<...>`.

`request production review` означает запрос отдельного процесса проверки, а не разрешение
на rollout.

## Рубрика приёмки

- [ ] У защиты есть конкретные audience, decision owner и decision ask.
- [ ] Gate использует точные statuses и versions 12.1/12.2; `revise / blocked` не скрыты.
- [ ] Evidence inventory содержит owners, versions, назначение и safe-sharing boundary.
- [ ] Baseline и after сопоставлены по unit, formula, workload, N/window, aggregation и grader.
- [ ] Outcome рассмотрен вместе с guardrails и применимыми operational metrics.
- [ ] Для долей различаются процентные пункты и относительное изменение; baseline `0` не превращён в `0%`.
- [ ] Success rule взят из 12.1 до просмотра результата и применён без переписывания.
- [ ] Каждый существенный claim имеет evidence IDs, status и границу вывода.
- [ ] Горизонт, workload и все включённые/excluded cost categories названы; partial cost не выдан за полный ROI.
- [ ] Значимая неопределённость проверена conservative/base scenario.
- [ ] Demo использует разрешённую fixture, показывает happy и failure behavior и имеет запасной path.
- [ ] Governance status, verified controls, residual risks и open gaps показаны точно.
- [ ] Компетенции подтверждены artifacts/evidence, а не самооценочными галочками.
- [ ] Adversarial rehearsal привела к проверяемым исправлениям и повторной попытке.
- [ ] Рекомендация следует из success rule и evidence, содержит owner/next review и не является production approval.

Если reviewer не может воспроизвести ключевое решение без истории чата, defense pack не
готов к защите.
