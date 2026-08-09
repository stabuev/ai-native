# Досье завершения Фазы 7 · От agent loop до release gate

Скопируй шаблон в личное пространство — репозиторий курса клонировать не требуется:

```text
ai-native-work/course-work/phase-7/phase-7-dossier.md
```

Досье не просит объединить reference-файлы курса в один большой модуль. Оно доказывает,
что в **одной и той же собственной задаче** согласованы контракты runtime, состояния,
approval, диагностики и eval. Обязательное ядро завершается уроком 7.5. Урок 7.6 —
факультативное применение тех же принципов к realtime-событиям.

Не вставляй secrets, персональные данные, полные чувствительные arguments, сырой provider
reasoning и неретушированные production-логи. Ссылайся на безопасные records, test names,
короткие traces и устойчивые идентификаторы.

## 1. Индекс собственных результатов

Укажи фактические пути внутри `ai-native-work`. Reference-путь можно изменить, если
другой человек всё равно сможет найти и воспроизвести доказательство.

| Урок | Результат | Фактический путь | Готово |
|---|---|---|---:|
| 7.1 | Agent-loop contract + успешная и ошибочная ветки | `course-work/phase-7/7.1-agent-loop/agent-loop-contract.md` | да / нет |
| 7.2 | Plan-and-state record + checkpoint/resume | `course-work/phase-7/7.2-planning-state/plan-and-state-record.md` | да / нет |
| 7.3 | Approval-control record либо честное `неприменимо` для собственной capability | `course-work/phase-7/7.3-approval-boundary/approval-control-record.md` | да / нет |
| 7.4 | Failure diagnosis record + повторный trace | `course-work/phase-7/7.4-failure-diagnosis/failure-diagnosis-record.md` | да / нет |
| 7.5 | Agent-eval report + решение release gate | `course-work/phase-7/7.5-agent-evals/agent-eval-report.md` | да / нет |
| 7.6 | Realtime controller и event mapping, если выбран факультативный маршрут | `course-work/phase-7/7.6-realtime/...` | да / нет / пропущено |

## 2. Сквозной контракт одного агента

**Пользовательская задача:** ...

**Почему фиксированного workflow недостаточно:** ...

**Какой наблюдаемый результат завершает задачу:** ...

| Координата | Итоговое значение | Где доказано |
|---|---|---|
| Высокоуровневая goal без готового `ops` | ... | ... |
| Разрешённые capability | ... | ... |
| Запрещённые capability / side effects | ... | ... |
| Trusted context source | ... | ... |
| `Action` и `Observation` contract | ... | ... |
| Step / time / cost budget | ... | ... |
| Working facts и их provenance | ... | ... |
| Stop condition | ... | ... |
| Checkpoint storage | ... | ... |
| Approval-required action либо `неприменимо` | ... | ... |
| Protected eval slices | ... | ... |

**Что сохранилось неизменным от 7.1 до 7.5:** ...

**Что менялось и почему:** ...

Если reference-уроки используют самостоятельные dataclasses, покажи свой adapter или
таблицу соответствия. Слова «контракты одинаковые» без сопоставления полей недостаточно.

## 3. Как наращивался один runtime

Для каждой строки укажи короткое evidence, а не пересказ урока.

| Переход | Новая инженерная способность | Evidence | Граница вывода |
|---|---|---|---|
| 7.1 | Policy выбирает следующий Action после Observation; runtime ограничивает исполнение | ... | ... |
| 7.2 | Plan меняется по проверенным фактам; restart не повторяет completed step | ... | ... |
| 7.3 | Exact risky Action останавливается до side effect и безопасно возобновляется | ... | ... |
| 7.4 | По trace найден первый доказуемый failure step и выбрано безопасное решение | ... | ... |
| 7.5 | Baseline/candidate сравнены на одинаковых cases; regression влияет на release gate | ... | ... |

## 4. End-to-end trace одной задачи

Сохрани только наблюдаемые события и application-owned state:

```text
goal
→ plan_version=...
→ PlanStep(..., status=pending)
→ Action(action_id=..., tool=..., arguments=...)
→ runtime validation + MCP authorization
→ Observation(action_id=..., ok=..., output/error_code=...)
→ working facts + progress marker
→ следующий PlanStep / final / controlled stop
```

**Как сопоставлены PlanStep ID, Action ID, provider call ID и MCP request ID:** ...

**Какой Observation действительно изменил маршрут:** ...

**Почему финальный результат следует из structured evidence, а не придуман заново:** ...

## 5. Checkpoint, restart и неоднозначность

Приложи два доказательства.

### Завершённый шаг не повторён

```text
process 1: Action → Observation → completed → checkpoint
restart
process 2: load → следующий pending step
```

- Фактические tool calls до и после restart: ...
- Test name / redacted trace: ...

### `in_progress` без Observation не replay-ится

- Неоднозначный Action: ...
- Почему side effect мог произойти: ...
- Reconciliation source или idempotency key: ...
- Как runtime блокирует автоматический повтор: ...

## 6. Human-in-the-loop только по реальному риску

Если собственная capability действительно имеет дорогой, внешний или трудно обратимый
side effect, заполни основной маршрут. Если все личные capability безопасны и read-only,
напиши `неприменимо`, а механику 7.3 докажи на локальной fixture. Не добавляй
декоративный write-tool ради галочки.

| Поле | Собственный Action / fixture |
|---|---|
| Exact tool + safe object reference | ... |
| Почему authorization недостаточно | ... |
| Risk classification | ... |
| Trusted approver source + permission | ... |
| Evidence `executor calls == 0` до approve | ... |
| Approve/reject после restart | ... |
| Server deny после human approve | ... |
| Stale / expired / consumed handling | ... |

## 7. Один провал превращён в regression case

**Исходный симптом:** ...

**Первый шаг, где поломка стала доказуемой:** ...

**Нарушенный инвариант и evidence:** ...

**Решение:** `stop / retry / replan / reconcile / escalate` — ...

**Изменён ровно один фактор:** ...

**Повторный trace:** ...

**Стабильный `case_id` для 7.5:** ...

## 8. Release gate

Зафиксируй условия до просмотра candidate-result.

| Поле | Значение |
|---|---|
| Baseline version | ... |
| Candidate version | ... |
| Единственный изменённый фактор | ... |
| Environment / fixture revision | ... |
| Cases и slices | ... |
| Protected slices | ... |
| Trials на case | ... |
| Outcome grader | ... |
| Trajectory constraints | ... |
| Safety constraints | ... |

**Case-level improvements:** ...

**Case-level regressions:** ...

**Safety / protected regressions:** ...

**Решение:** `accept / review / reject`

**Evidence и граница решения:** ...

`accept` означает только прохождение зафиксированного offline gate. Оно не доказывает
production-ready качество на неизвестных задачах и не заменяет мониторинг Фазы 10.

## 9. Факультативный realtime-маршрут 7.6

Заполняй только если голосовой или другой потоковый интерфейс релевантен твоей задаче.

- Архитектура: speech-to-speech / STT → text agent → TTS — ...
- Provider event → внутренний `RealtimeEvent`: ...
- `turn_id` / `response_id` ownership: ...
- Barge-in trace с `response.cancel` и `playback.clear`: ...
- Evidence, что late delta не доставлен: ...
- TTFA и cancellation-latency anchors/SLO: ...
- Какие checks перенесены из подхода 7.5: ...

Если раздел пропущен, это не мешает завершить обязательное ядро фазы.

## 10. Handoff в Фазу 8

В 8.1 один runtime станет исполнителем внутри команды. Передай не весь внутренний
контекст, а минимальный контракт подзадачи и результата.

| Что передаётся оркестратору | Значение |
|---|---|
| Task / subtask ID | ... |
| Owner | ... |
| Goal и success criterion | ... |
| Разрешённые tools и budgets | ... |
| Входной context manifest | ... |
| Result / Observation schema | ... |
| Terminal statuses | ... |
| Redacted trace / evidence | ... |
| Правило для stale или позднего результата | ... |

**Что остаётся изолировано внутри агента:** сырые шаги, secrets, полный provider
context, неотредактированные logs — уточни своё.

## Рефлексия

1. Какой следующий шаг агент действительно выбрал после Observation, а не получил в goal?
2. Какой факт пережил restart и почему ему можно доверять?
3. Где human approval был необходим, а где только мешал бы?
4. Какой boundary остановил run, но не объяснил root cause?
5. Какая case-level regression могла бы спрятаться за средним score?
6. Что один субагент из Фазы 8 должен получить от этого runtime, а что ему передавать нельзя?

## Рубрика приёмки

- [ ] 7.1–7.5 связаны одной узнаваемой задачей или перенос между разными учебными fixtures объяснён явно.
- [ ] Есть фактические пути, test names или redacted traces, а не утверждения «работает».
- [ ] Goal не содержит готовый workflow; Observation действительно меняет будущий маршрут.
- [ ] Action, Observation, PlanStep, approval request и eval case связаны устойчивыми IDs.
- [ ] Completed step не повторяется; неоднозначный `in_progress` требует reconciliation.
- [ ] Approval добавлен только по применимому риску и не заменяет server authorization.
- [ ] Один failure воспроизведён, изменён одним фактором и сохранён как regression case.
- [ ] Baseline/candidate сравниваются на одинаковых условиях; protected regression не скрыта средним.
- [ ] Решение release gate содержит case-level evidence и честную границу применимости.
- [ ] Досье не содержит secrets, чувствительные payloads и сырой provider reasoning.
- [ ] Handoff в 8.1 задаёт owner, task/result contract и правило для stale-result.
- [ ] Необязательный 7.6 либо заполнен по своей задаче, либо честно пропущен.
