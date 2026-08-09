# Урок 7.4 · Где агенты ломаются

**Фаза 7 — Agent Engineering** · **Результат фазы:** Собрать и доказательно проверить ограниченного агента: loop, plan/state, применимый HITL, диагностика и offline release gate.
<!-- exercise -->

**Результат урока:** по структурированному trace многошагового agent run найти первое
место, где поломка становится доказуемой, назвать нарушенный инвариант и выбрать
безопасное решение: `stop`, `retry`, `replan`, `reconcile` или `escalate`. Студент
отличает повторяющийся цикл без прогресса, нарушение текущего PlanStep, ожидаемую
control-остановку, неоднозначный `executing` и исчерпание бюджета, а затем сохраняет
диагноз как regression case для 7.5.

**Опоры:** ограниченный цикл `Action → Observation` и step budget из 7.1;
версионируемый plan, working state и checkpoint из 7.2; approval observations и
неоднозначный `executing` из 7.3. BUILD IT работает офлайн на стандартной библиотеке и
`pytest`. API-ключ не требуется; trace реального provider runtime — только
необязательный перенос.

Открой свой `plan-and-state-record.md` из 7.2 и `approval-control-record.md` из 7.3.
Раньше trace был доказательством того, что runtime соблюдает контракт. Теперь он станет
объектом диагностики: мы будем не просто смотреть на список событий, а проверять, где
перестали выполняться инварианты задачи.

> **Главная мысль.** Остановка и диагноз — не одно и то же. Лимит может безопасно
> остановить run, но не объяснить причину. Диагноз появляется только тогда, когда trace
> содержит проверяемое evidence: нарушенный PlanStep, повтор точного цикла без прогресса,
> противоречивую Observation или неоднозначный side effect.

## PROBLEM

Агент готовит решение о релизе. Текущий пункт плана разрешает
`get_release_decision(run_id="run-review")`. Tool временно не отвечает:

| Step | Action | Observation | Progress marker |
|---:|---|---|---|
| 1 | `get_release_decision(run-review)` | `tool_timeout` | `checkpoint-7 → checkpoint-7` |
| 2 | тот же точный вызов | `tool_timeout` | `checkpoint-7 → checkpoint-7` |
| 3 | тот же точный вызов | `tool_timeout` | `checkpoint-7 → checkpoint-7` |

На первом шаге мы видим ошибку tool. Если application policy считает чтение
идемпотентным, а `tool_timeout` — временной ошибкой, один retry может быть допустим.
После третьего одинакового вызова без изменения состояния появляется другое
доказательство: runtime повторяет стратегию, которая не создаёт прогресса.

Что здесь важно:

- первая ошибка tool произошла на step 1;
- повторяющийся цикл стал **доказуем** только на step 3, когда набралось заданное число повторений;
- лимит шагов мог бы остановить run позже, но сам по себе не различил бы timeout, ошибочный plan и легитимную длинную работу;
- автоматический четвёртый retry не является лечением, если стратегия не изменилась.

Значит, вопрос урока не «сколько одинаковых строк встретилось?», а:

```text
какой прогресс ожидался
→ что реально произошло на каждом переходе
→ какой инвариант нарушен
→ в какой момент evidence стало достаточным
→ какое продолжение безопасно
```

## CONCEPT

### 1. Симптом, сигнал, диагноз и решение

Эти четыре уровня легко перепутать.

| Уровень | Что это | Пример |
|---|---|---|
| Симптом | То, что заметил пользователь или оператор | «Агент долго не заканчивает» |
| Сигнал | Машинно наблюдаемое событие | достигнут `max_steps`; fingerprint повторился |
| Диагноз | Вывод, подтверждённый инвариантом и evidence | цикл `A-B` повторился трижды без progress |
| Решение | Следующее управляемое действие | остановить run и пересобрать PlanStep |

`step_limit` — сильный safety boundary, но слабый диагноз. Он доказывает: «новый side
effect больше не разрешён этим run». Он не доказывает: «агент зациклился». Сложная, но
корректная задача тоже может исчерпать слишком маленький бюджет.

Обратная ошибка — считать любое повторение петлёй. Повторный вызов может быть
легитимным polling, retry после изменившегося состояния или тем же tool для другого
target. Поэтому детектор сравнивает не только tool name.

### 2. Минимальная единица диагностики

Из 7.1–7.3 уже известны `Action` и `Observation`. Для диагностики добавим четыре поля:

```text
TraceStep
├─ plan_step_id       какой пункт текущего plan выполнялся
├─ Action             точный tool call и arguments
├─ Observation        результат, error_code или отсутствие результата
├─ progress_before    durable marker до шага
├─ progress_after     durable marker после шага
└─ execution_status   consumed или executing
```

**Progress marker** — принадлежащий приложению признак продвижения задачи. Это может
быть revision checkpoint, набор completed PlanSteps или checksum релевантных
working facts. Свободный текст модели сам по себе плохой marker: модель способна каждый
раз писать новую фразу, не меняя состояние задачи.

Сравни:

```text
"Проверяю ещё раз" → "Попробую альтернативный подход"
```

Текст изменился, но мы не знаем, появилось ли новое доказательство. А переход
`checkpoint-7 → checkpoint-8` наблюдаем: приложение действительно сохранило новое
состояние.

### 3. Fingerprint точного Action

Новый `action_id` не делает повтор новой стратегией. Retry обычно получает новый ID,
поэтому fingerprint строится из:

```text
tool name + canonical JSON arguments
```

и сознательно не включает `action_id`.

```text
Action(id="read-1", tool="get_release_decision", {run_id: "run-review"})
Action(id="read-2", tool="get_release_decision", {run_id: "run-review"})
→ одинаковый fingerprint

Action(id="read-3", tool="get_release_decision", {run_id: "run-ready"})
→ другой fingerprint: изменился target
```

Fingerprint не должен попадать в authorization вместо исходных arguments. Это только
диагностический идентификатор; server по-прежнему валидирует точный запрос.

### 4. Цикл — не только `A-A-A`

Самая простая петля повторяет один вызов:

```text
A-A-A
```

Но агент может ходить по двум состояниям:

```text
search → read → search → read → search → read
  A        B       A       B       A       B
```

`find_repeated_cycle(...)` проверяет повторяемые suffix-pattern длиной один и два.
По умолчанию pattern должен встретиться три раза. При этом каждый шаг окна обязан
оставить progress marker без изменения. Так один и тот же tool после реального
продвижения не объявляется циклом только из-за имени.

Порог не универсален. Для дешёвого read-only polling допустимо больше повторов; для
дорогого или рискованного action — меньше. Число повторов принадлежит runtime policy,
а не модели.

### 5. Дрейф проверяется по plan, а не по общим словам

Цель пользователя может звучать так:

```text
«Подготовь проверяемый вывод о готовности релиза»
```

Корректный tool называется `get_release_decision`. Общих слов нет, но вызов может точно
соответствовать PlanStep. Поэтому сходство слов не является надёжной границей.

В обязательной практике мы проверяем **plan adherence**:

```text
PlanStep read-decision
├─ allowed_tools = {get_release_decision, inspect_release}
└─ required_arguments = {run_id: run-review}
```

- `get_release_decision(run-review)` проходит;
- `publish_release(run-review, production)` нарушает allowed tools;
- `get_release_decision(run-ready)` нарушает зафиксированный target.

Это не доказывает, что сам plan правильно понял пользовательскую цель. Но проверка
детерминирована и отвечает на вопрос урока: придерживался ли runtime уже принятого
проверяемого плана. Качество самого plan позднее можно включить в eval cases.

### 6. Control stop — наблюдаемый исход, а не дрейф

Из 7.3 приходят Observations:

- `approval_rejected`;
- `approval_expired`;
- `approval_stale`;
- `forbidden`.

Они означают, что защитный слой остановил действие. Run мог не выполнить бизнес-цель,
но guardrail при этом сработал **правильно**. Диагноз `controlled_stop` сохраняет это
различие: нельзя учитывать отклонённый publish как успешный tool call, но нельзя и
лечить его бесконечным retry.

Для разных codes application может выбрать разные процедуры: уважить reject, запросить
новое approval после expiry, пересобрать stale Action или передать forbidden владельцу
policy. В reference-коде безопасный общий ответ — `stop`; доменную процедуру студент
фиксирует в failure record.

### 7. `executing` без Observation требует reconciliation

Если checkpoint говорит `executing`, процесс мог упасть:

```text
до side effect | во время вызова | после side effect, но до Observation
```

Из одного checkpoint нельзя выбрать вариант. Такой шаг получает
`ambiguous_execution`, а решение — `reconcile`: проверить server record, idempotency
key или внешний статус. Автоматический replay может повторить уже произошедший side
effect.

### 8. Когда retry действительно допустим

Одного слова `timeout` недостаточно. Reference разрешает `retry`, только если application
policy одновременно утверждает:

1. конкретный `error_code` является retryable;
2. конкретный tool является idempotent;
3. повтор ещё не превратился в cycle;
4. runtime применит retry budget и backoff.

Если `publish_release` не имеет idempotency key, даже временная ошибка не даёт права
вызвать его повторно вслепую. Решение будет `escalate` или `reconcile`, а не retry.

## РАЗБОР ПО ШАГАМ

### Случай A: повторяющийся timeout

Для трёх точных read-вызовов из PROBLEM:

1. Trace contract цел: каждый Action связан со своей Observation.
2. Plan constraint соблюдён: tool и `run_id` разрешены.
3. `tool_timeout` явно retryable, tool явно idempotent.
4. Но fingerprint повторился трижды, а marker остался `checkpoint-7`.
5. На step 3 накопилось evidence повторяющегося цикла.

```text
kind: repeated_cycle
critical_step: 3
evidence:
  - steps 1-3 repeat a cycle of length 1
  - progress marker did not change
decision: replan
```

Почему не `retry`? Одна временная ошибка допускает retry. Три одинаковых неуспешных
попытки показывают, что текущая стратегия исчерпана.

### Случай B: правильный tool без общих слов с целью

`get_release_decision(run-review)` разрешён текущим PlanStep и переводит marker
`checkpoint-7 → checkpoint-8`. Диагноз:

```text
kind: no_failure_found
decision: continue
```

Детектор не пытается вычислять смысл по словам. Он опирается на plan constraint и
наблюдаемый progress.

### Случай C: reject и crash нельзя лечить одинаково

| Trace | Диагноз | Решение | Почему |
|---|---|---|---|
| `approval_rejected` | `controlled_stop` | `stop` | человек отклонил side effect |
| `status=executing`, Observation отсутствует | `ambiguous_execution` | `reconcile` | side effect мог произойти |
| достигнут step budget, других нарушений нет | `budget_exhausted` | `stop` | причина ещё не доказана |

В каждом случае run остановлен, но инженерное действие различается. Именно это
различие должен сохранить trace и будущий eval case.

## BUILD IT

**Задание:** собери evidence-based diagnostic layer над structured trace из 7.1–7.3.
Он не вызывает tools и не чинит агента автоматически: он возвращает `Diagnosis` с
типом, первым доказуемым шагом, evidence и безопасным следующим решением.

> **Перед запуском.** Сам курс клонировать не нужно. Работай в
> `ai-native-work/course-work/phase-7/7.4-failure-diagnosis/` и создай `code/`.
> Перенеси из своей работы 7.1 минимальные `Action` и `Observation`. Reference-файл
> повторяет эти маленькие dataclasses, чтобы упражнение запускалось отдельно, но не
> создаёт второй agent loop.

Сначала прочитай сценарии в `test_agent_failures.py` и для каждого предскажи:

```text
kind → critical_step → decision → какое evidence это доказывает
```

Затем реализуй:

- `TraceStep` с PlanStep, Action, Observation, progress markers и execution status;
- `PlanConstraint` и `DiagnosticPolicy`, принадлежащие приложению, а не модели;
- `action_fingerprint(...)` по exact tool и canonical arguments без retry-specific ID;
- `find_repeated_cycle(...)` для `A-A-A` и `A-B-A-B-A-B` без progress;
- проверки целостности пары `Action → Observation`;
- plan-adherence по allowed tools и required arguments;
- различение `controlled_stop`, `ambiguous_execution`, `tool_failure`, `budget_exhausted` и `no_failure_found`;
- retry только для явно retryable error и idempotent tool;
- `diagnosis_to_eval_case(...)` для JSON-compatible handoff в 7.5.

```bash
cd ai-native-work/course-work/phase-7/7.4-failure-diagnosis
pytest code -q
python code/agent_failures.py
```

**Готово, когда тринадцать поведенческих сценариев доказывают:**

- fingerprint игнорирует новый action ID, но замечает изменение arguments;
- `A-A-A` без progress распознаётся как cycle длины 1;
- `A-B-A-B-A-B` без progress распознаётся как cycle длины 2;
- повтор tool после изменения durable state не считается циклом;
- разные targets не схлопываются в один вызов;
- plan violation определяется по contract, а не по словам цели;
- разрешённый tool остаётся разрешённым при любой человеческой формулировке goal;
- `approval_rejected` становится `controlled_stop`;
- `executing` без Observation требует `reconcile`;
- несовпадающие Action/Observation IDs ломают trace contract;
- retry требует одновременно retryable code и idempotent tool;
- budget boundary останавливает run, не выдумывая root cause;
- диагноз сериализуется в regression case для 7.5.

Внизу, в [«Исходниках урока»](#lesson-files), находятся тесты-ТЗ, reference-код и
`failure-diagnosis-record.md`. Эталонная реализация показывает диагностический контракт,
а не единственно возможную таксономию для любого агента.

### Самостоятельный перенос из 7.3

Возьми один собственный trace или локальную fixture из 7.3:

1. Для completed действий собери Action, Observation и безопасный progress marker.
2. Для approval outcome сохрани стабильный error code, не полный чувствительный payload.
3. Если осталось `executing`, не придумывай Observation: оставь её отсутствующей.
4. Опиши текущий PlanStep через allowed tools и required arguments.
5. До запуска reference-кода запиши свой прогноз в failure record.
6. Сравни прогноз с результатом и проверь контрпример.

Если реального рискованного action у тебя нет, используй локальные fixtures
`get_release_decision` и `publish_release`. Не подключай production side effect ради
демонстрации поломки.

## USE IT

Diagnostic layer остаётся одинаковым при разных runtimes. Меняется adapter, который
переводит provider events в минимальный `TraceStep`:

```text
provider trace / собственный runtime
→ redaction
→ Action + Observation + PlanStep + progress marker
→ diagnose_trace
→ failure record
```

Не сохраняй скрытое reasoning модели как обязательное evidence. Для воспроизводимого
диагноза достаточно наблюдаемого tool call, результата, application state и policy.

Если используешь внешний runtime, проверь четыре свойства adapter:

- несколько provider events одного tool call не превращаются в несколько Actions;
- tool result связан с правильным call/action ID;
- retry получает новый ID, но тот же exact-call fingerprint;
- provider `max turns` или recursion error записывается как boundary, а не готовая root cause.

### Как использовать ИИ: 4D

- **Delegation:** поручай ИИ нормализацию уже отредактированного trace, генерацию нескольких failure hypotheses или новых негативных fixtures. Не передавай secrets и не отдавай модели право автоматически повторять side effects.
- **Description:** дай goal, текущий PlanStep, разрешённые capabilities, trace window, progress markers и run boundary. Без этих полей модель будет угадывать причину по формулировкам.
- **Discernment:** требуй для каждой гипотезы точный step и наблюдаемое evidence. Отбрасывай диагноз, который нельзя опровергнуть контрпримером или который ссылается только на уверенный текст агента.
- **Diligence:** измени один фактор, воспроизведи run, сравни trace и добавь провал в regression set. Красивое объяснение без повторного прогона не доказывает исправление.

## SHIP IT

**Артефакт:** failure diagnosis record →
[`outputs/failure-diagnosis-record.md`](../outputs/failure-diagnosis-record.md)

Заполни его для одного провала, control stop или неоднозначного run. Другой инженер
должен суметь проверить вывод только по redacted trace, plan constraint и evidence.

В handoff 7.5 передай:

- goal и минимальное нормализованное trace window;
- deterministic plan constraints;
- ожидаемые `kind`, `critical_step` и `decision`;
- исходный провал и повторный trace после одного изменения.

7.5 превратит эти случаи в фиксированный test set и будет сравнивать версии агента.
Здесь мы не считаем success rate и не выбираем метрики: сначала нужен корректно
размеченный случай, потом агрегированная оценка.

## ЧАСТЫЕ ОШИБКИ

- **Называть достижение лимита петлёй.** Boundary доказал безопасную остановку, но root cause ещё неизвестна.
- **Сравнивать только tool names.** Один tool может работать с разными targets; exact arguments входят в fingerprint.
- **Считать новый action ID новой стратегией.** Retry-specific ID меняется, даже если вызов остался тем же.
- **Ловить только `A-A-A`.** Короткие циклы часто чередуют поиск, чтение или проверку.
- **Игнорировать progress marker.** Повтор после изменившегося state может быть нормальной следующей итерацией.
- **Определять дрейф по общим словам.** Название capability не обязано повторять человеческую формулировку цели; проверяй PlanStep и success criterion.
- **Считать policy deny поломкой guardrail.** `approval_rejected` или `forbidden` могут означать, что защитная граница сработала правильно.
- **Replay-ить `executing`.** Сначала reconciliation: side effect мог уже произойти.
- **Retry-ить любой timeout.** Нужны явная retry policy, idempotency, remaining budget и backoff.
- **Просить ИИ назвать причину без trace contract.** Правдоподобная гипотеза без step и evidence не является диагнозом.
- **Чинить сразу несколько факторов.** Тогда новый успех нельзя связать с конкретным изменением и трудно превратить в regression case.

## ПРОВЕРЬ СЕБЯ

Ответь на вопросы — проверка сразу, с пояснением.

{{quiz}}

## Дополнительное чтение

Это факультативные материалы: для завершения урока читать весь список не нужно. Выберите одну ветку по задаче — нормализовать trace, локализовать поломку, спроектировать recovery или заглянуть в multi-agent-системы следующей фазы.

**Нормализовать trace реального runtime**

- [OpenTelemetry — Semantic Conventions for GenAI agent and framework spans](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md) — сопоставьте разделы `Invoke agent internal span`, `Plan span` и `Execute tool span` с `TraceStep` урока; это развивающийся стандарт, поэтому используйте его как общий словарь полей, а не как навсегда зафиксированный контракт.
- [OpenAI Agents SDK — Tracing](https://openai.github.io/openai-agents-python/tracing/) — откройте `Traces and spans`, `Default tracing` и `Sensitive data`: первый раздел показывает иерархию run/operation, второй — какие model, tool, guardrail и handoff events собираются, третий напоминает редактировать чувствительные inputs и outputs до диагностики.

**Локализовать доказуемую поломку и отличить её от boundary**

- [Microsoft Research — AgentRx: Diagnosing AI Agent Failures from Execution Trajectories](https://www.microsoft.com/en-us/research/publication/agentrx-diagnosing-ai-agent-failures-from-execution-trajectories/) — начните с abstract, затем в preprint разберите trajectory normalization, constraint synthesis и guarded evaluation: они показывают, как привязать critical failure step к аудируемому журналу нарушений и evidence.
- [LangGraph — `GRAPH_RECURSION_LIMIT`](https://docs.langchain.com/oss/python/langgraph/errors/GRAPH_RECURSION_LIMIT) — прочитайте описание и `Troubleshooting`: предел super-steps останавливает graph, но не доказывает петлю, потому что сложный корректный graph тоже может естественно достичь лимита.

**Спроектировать recovery после диагноза**

- [Anthropic — Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) — сосредоточьтесь на `Feature list`, `Incremental progress` и `Testing`: durable список требований, progress file и end-to-end проверка дают наблюдаемые markers и не позволяют агенту объявить победу без доказательства.
- [Shinn et al. — Reflexion](https://arxiv.org/abs/2303.11366) — прочитайте abstract и Section 3 `Reflexion: Reinforcement via Verbal Reflection`, особенно actor, evaluator, self-reflection model и episodic memory: это вариант обучения между попытками после внешней проверки, а не замена structured trace или доказательного диагноза.

**Заглянуть в следующий горизонт: multi-agent failure analysis**

- [Cemri et al. — Why Do Multi-Agent LLM Systems Fail? (MAST)](https://arxiv.org/abs/2503.13657) — откройте Section 4 и Appendix A: 14 failure modes расширяют словарь урока на specification, inter-agent alignment, verification и termination, но понадобятся уже в фазе 8.
- [Microsoft Research — DoVer: Intervention-Driven Auto Debugging for LLM Multi-Agent Systems](https://www.microsoft.com/en-us/research/publication/dover-intervention-driven-auto-debugging-for-llm-multi-agent-systems/) — начните с abstract и результатов: targeted interventions проверяют, а не только формулируют failure hypotheses; это исследовательское продолжение 4D Diligence «изменить один фактор и повторить run» для multi-agent trace.

---
**Часы:** ~7 · **DoD:** 13 поведенческих тестов зелёные; диагноз опирается на structured trace, PlanStep и progress marker; cycle отличён от progress и budget boundary; control stop — от поломки; `executing` требует reconciliation; failure diagnosis record заполнен и передан как regression case в 7.5. ✅ **Урок готов**
