# Урок 12.3 · Презентация и защита

**Фаза 12 — Capstone** · **Результат фазы:** автоматизировать реальный процесс end-to-end
и защитить решение с метриками эффекта.
<!-- exercise -->

**Результат урока:** после урока ты сможешь собрать из спецификации 12.1, build record
12.2 и результатов governance-проверок Фазы 11 проверяемую защиту Capstone: связать
каждое существенное утверждение (`claim`) с проверяемым подтверждением (`evidence`),
проверить сопоставимость исходного и последующего замеров (`baseline` и `after`), честно
посчитать эффект и окупаемость (`ROI`) в одной границе, показать безопасное демо,
выдержать критическую проверку (`adversarial review`) и предложить следующий шаг без
подмены данных пилота разрешением на production.

**Опоры:** в 12.1 ты зафиксировал metric IDs, baseline, target/limit, success rule и
границу вывода; в 12.2 собрал vertical slice, safe measurement events, happy/failure
traces и решение `ready_for_measurement / revise / blocked`. Метрики качества опираются
на eval-контракты Фаз 2, 5 и 7, стоимость — на FinOps-записи Фазы 9 и telemetry Фазы 10,
а разрешённый scope — на records Фазы 11.

**Переносимый результат:** личный `defense-pack.md`, по которому другой reviewer может
проверить claims, повторить ключевые расчёты, провести демо и понять рекомендацию без
доступа к истории чата.

> **MOTTO.** Сильная защита не прячет неопределённость: она показывает, что доказано,
> где это доказано и какое решение из этого следует.

## Финал начинается не со слайдов

Работающее решение доказывает, что выбранный путь можно исполнить. Оно ещё не доказывает,
что реальный процесс стал лучше. Красивый процент тоже не является доказательством сам
по себе: неизвестно, на каких случаях его получили, совпадает ли знаменатель с baseline,
не ухудшился ли критичный guardrail и включены ли в стоимость human review, поддержка и
инфраструктура.

Защита отвечает не на вопрос «что я построил?», а на вопрос, который требует решения:

```text
Стоит ли продолжать pilot в заявленном scope,
что нужно исправить или измерить ещё
и можно ли запрашивать отдельный production review?
```

Слайды — только интерфейс к evidence. Если evidence не выдерживает проверку, презентация
не должна делать claim увереннее.

## Шаг 0. Пройди входной gate

До расчётов и репетиции проверь входы. Статус нельзя улучшить оформлением.

| Вход | Можно продолжать, когда | Если условие не выполнено |
|---|---|---|
| Спецификация 12.1 | decision = `ready`, известны version и scope | вернуться в 12.1: `revise / blocked` |
| Build record 12.2 | decision = `ready_for_measurement` | исправить сборку или закрыть blocker |
| Measurement handoff | after-source связан с metric IDs, окно/выборка имеют явный статус | продолжить сбор данных; claim = `inconclusive` |
| Сопоставимость | та же единица работы, task mix, grader и правила периода | не называть разницу эффектом |
| Governance | demo и measurement разрешены в точном environment | ограничить demo или остановиться |
| Безопасность evidence | нет secrets, raw sensitive data и запрещённых identifiers | очистить/пересобрать evidence до передачи |

`ready_for_measurement` не означает «решение успешно». Оно означает только, что разрешено
собрать after-выборку по контракту. Если sample ещё `collecting`, можно подготовить
структуру защиты и провести репетицию, но нельзя заменять недостающие наблюдения
синтетическим улучшением.

## Центральная модель: claim → evidence → boundary → decision

**Claim** — точное утверждение, которое ты предлагаешь аудитории принять. Например:
«В pilot-scope медианное время подготовки принятого ответа снизилось относительно
baseline». Фраза «решение быстрее» — ещё не claim: в ней нет scope, единицы работы и
критерия.

**Evidence** — воспроизводимый источник, который поддерживает или опровергает claim:
metric record, eval report, trace, cost review, governance record, команда и сохранённый
результат.

**Boundary**, или граница вывода, — где claim перестаёт быть доказанным. Измерение на
одной версии eval set в internal pilot не доказывает тот же эффект на новом task class,
в production traffic или после смены модели.

**Decision ask** — конкретное решение, которое должна принять аудитория: продолжить
pilot, исправить и перемерить, остановить работу или начать отдельный production review.

```text
точный claim
    ↓
metric IDs и evidence IDs
    ↓
сопоставимость baseline ↔ after
    ↓
outcome + guardrails + operational metrics
    ↓
экономика в одном горизонте
    ↓
governance, ограничения и открытые gaps
    ↓
status claim → decision ask → owner и следующий review
```

Для каждого существенного утверждения выбери один статус:

- **`supported_in_scope`** — evidence достаточен для точного claim внутри названной границы;
- **`inconclusive`** — направление может быть полезным, но sample, сопоставимость или evidence недостаточны;
- **`not_supported`** — данные не подтверждают claim или success rule не пройден;
- **`blocked`** — claim нельзя проверять или использовать до решения named authority либо закрытия существенного gap.

Это статусы утверждений, а не production approval.

## Шаг 1. Проверь, что baseline и after отвечают одному вопросу

Сравнивать можно только наблюдения с одинаковым смыслом. `N` ниже означает размер
выборки, а **aggregation** — заранее выбранный способ свести наблюдения в показатель,
например median, p95 или rate. Для каждого metric ID перенеси из 12.1 и 12.2:

| Поле | Что сверить |
|---|---|
| Роль | outcome / guardrail / operational |
| Единица наблюдения | один request, документ, accepted outcome, рабочий час |
| Формула | числитель, знаменатель, фильтры, обработка `unresolved` |
| Aggregation | mean, median, p95, rate или другое заранее выбранное правило |
| Cases | eval/workload ID, версия, сегменты и исключения |
| Период и N | одинаковый горизонт или обоснованное приведение |
| Метод | тот же grader, rubric, timer, telemetry contract |
| Direction | `lower`, `higher` или limit, который нельзя нарушить |
| Owner | кто подтверждает источник и интерпретацию |

### Три класса метрик должны читаться вместе

- **Outcome metric** показывает главную полезность: например, median handling time на accepted outcome.
- **Guardrail metric** не даёт купить полезность дорогой ошибкой: critical error rate, privacy incidents, доля неверных отправок или другой применимый предел.
- **Operational metric** объясняет работу контура: latency, fallback rate, human review time, cost per accepted outcome.

Если outcome улучшился, а guardrail нарушен, общий результат определяется success rule
12.1, а не средним настроением слайдов. Обычно claim об успехе становится
`not_supported`, а рекомендация — `revise` или `blocked` по заранее заданному условию.

### Что делать с разным составом случаев

Допустим, baseline содержит обычные и сложные обращения, а after — только обычные.
Медиана after может быть ниже даже без полезного изменения процесса. В этом случае:

1. не называй сырую дельту эффектом;
2. восстанови сопоставимый slice или повтори замер на зафиксированном workload;
3. покажи исключённые случаи и их долю;
4. до исправления поставь claim `inconclusive`.

Без экспериментального дизайна не заявляй причинность шире наблюдения. Формулировка
«на сопоставимом pilot-наборе наблюдалось снижение» честнее, чем «AI вызвал рост
продуктивности всей команды».

## Шаг 2. Посчитай изменение без подмены смысла

Сначала показывай исходные значения и абсолютную дельту. Относительный процент — второй
слой, а не замена числам.

### Абсолютная и относительная дельта

Для метрики, где больше — лучше:

```text
absolute_change = after − baseline
relative_improvement% = (after − baseline) / baseline × 100
```

Для метрики, где меньше — лучше:

```text
absolute_change = after − baseline
relative_improvement% = (baseline − after) / baseline × 100
```

Время `10 → 3 минуты`:

- абсолютная дельта: `−7 минут`;
- относительное улучшение: `+70%`;
- естественная фраза: «время снизилось на 70%».

Если baseline равен нулю, относительное изменение **не определено**. Не возвращай `0%`
и не показывай бесконечность как бизнес-результат. Сообщи абсолютную дельту и объясни,
почему относительный знаменатель неприменим.

### Проценты и процентные пункты

Качество `70% → 88%` означает:

- `+18 процентных пунктов` — абсолютная разница двух долей;
- `+25,7% относительно baseline` — `(88 − 70) / 70 × 100`.

Обе величины корректны, но отвечают на разные вопросы. На слайде подпиши единицу явно.
Запись `качество +25,7%` без пояснения создаёт ненужную двусмысленность.

### Не меняй агрегацию после результата

Если контракт 12.1 требует median и critical slice, не переключайся на mean только
потому, что он выглядит лучше. Не исключай `unresolved` из стоимости и success rate.
Не усредняй проценты сегментов без их весов. Покажи `N`, период, aggregation и evidence ID
рядом с результатом.

## Шаг 3. Отдели unit economics от полного ROI

**Unit economics**, или экономика одной определённой единицы, связывает стоимость с
request, accepted outcome или другой единицей работы. Она полезна для эксплуатации, но
сама по себе не является **ROI** (`return on investment`) — отношением чистой выгоды к
затратам на решение. **TCO** (`total cost of ownership`), или полная стоимость владения
решением, включает не только API usage, но и создание, human work и поддержку. Для ROI
сначала задай общий **горизонт**: например, один pilot-месяц или квартал при сопоставимом
объёме работы.

Внутри этого горизонта зафиксируй:

`avoided_process_cost` — не автоматически весь baseline, а только та стоимость прежнего
процесса, которую понесли бы без нового решения и от которой действительно отказываются
в выбранном сценарии. Любая сохранившаяся ручная работа или legacy-инфраструктура должна остаться в
`solution_TCO` либо быть явно вычтена из avoided cost; одну и ту же экономию нельзя
посчитать дважды.

```text
avoided_process_cost = действительно избегаемая стоимость прежнего процесса
incremental_benefit = дополнительная монетизированная выгода с evidence

solution_TCO = внедрение и настройка
             + модели/API/compute/storage
             + human review и обработка ошибок
             + monitoring, support и maintenance

gross_financial_benefit = avoided_process_cost + incremental_benefit
net_benefit = gross_financial_benefit − solution_TCO
ROI% = net_benefit / solution_TCO × 100
```

Пример только для проверки формулы:

```text
действительно избегаемая стоимость прежнего процесса за квартал = 1000
обоснованная дополнительная выгода = 300
полный solution TCO за тот же квартал = 200

gross financial benefit = 1300
net benefit = 1100
ROI = 1100 / 200 × 100 = 550%
```

`550%` здесь означает net return `5,5` на единицу TCO. Gross benefit-to-cost ratio равен
`1300 / 200 = 6,5`. В примере прежний процесс полностью заменён, а вся оставшаяся ручная
работа уже включена в TCO. При частичной автоматизации так бывает не всегда. Не называй
одну величину другой.

Если `200` содержит только API usage, результат является частичной unit economics, а не
полным ROI. Если выгоду нельзя честно монетизировать, не назначай ей удобную сумму:
покажи финансовый ROI по подтверждённой части, а качество, риск или время — отдельными
метриками.

Для существенных assumptions добавь хотя бы два сценария:

- **conservative:** меньший объём, меньшая выгода, больший TCO;
- **base:** наиболее обоснованные значения.

Если знак рекомендации меняется от небольшого изменения assumption, вывод должен
говорить о чувствительности, а не о «доказанной окупаемости».

## Шаг 4. Собери claim–evidence matrix

Матрица является сердцем защиты. Она не даёт потерять источник между расчётом и слайдом.

| Claim ID | Точный claim | Metric / evidence IDs | Baseline → after | Сопоставимость | Status | Граница вывода |
|---|---|---|---|---|---|---|
| `<CL-1>` | `<что наблюдалось, для кого и где>` | `<M-OUT-1, EV-...>` | `<...>` | `<pass / gap>` | `<supported_in_scope / ...>` | `<что не доказано>` |

Для каждого числа на основном слайде должен существовать путь:

```text
число на слайде → claim ID → metric ID → source/evidence ID → формула
```

Если путь обрывается, число убирают или помечают как assumption. Нельзя подменять
evidence ссылкой на собственную формулировку в презентации.

## Шаг 5. Подготовь безопасное демо

Демо подтверждает исполнимость и делает изменение процесса наблюдаемым. Оно не заменяет
measurement sample.

Хорошее демо за несколько минут показывает:

1. разрешённую fixture и точную input boundary;
2. только обязательные stages и component decisions 12.2;
3. accepted output или разрешённый effect;
4. один существенный failure path, fallback либо controlled stop;
5. safe event или trace, связывающий запуск с evidence.

Не используй реальные чувствительные данные ради убедительности. Не показывай секреты,
raw prompts, private chain-of-thought или запрещённые identifiers. Если внешний provider
может быть недоступен, сохрани воспроизводимый local path и проверенный trace. Защита
надёжнее, когда её смысл не зависит от идеального Wi-Fi.

В **demo runbook**, то есть воспроизводимом сценарии показа, запиши точные команды,
fixture ID, ожидаемые checkpoints, stop condition и запасной путь. Случайный успешный
запуск без сценария трудно повторить и невозможно аудировать.

## Шаг 6. Построй рассказ вокруг решения, а не вокруг технологий

Точное число слайдов не является критерием качества. Обычно достаточно 6–9 смысловых
экранов:

1. **Decision question и scope** — кто принимает какое решение и для какого rollout ID.
2. **Процесс до изменения** — единица работы, пользователь, боль и измеренный baseline.
3. **Что изменилось** — workflow после и только необходимые components.
4. **Демо** — happy path и существенная безопасная реакция на failure.
5. **Evidence** — outcome, guardrails, operational metrics, N и claim statuses.
6. **Экономика** — горизонт, avoided cost, TCO, assumptions, ROI или честная граница расчёта.
7. **Governance и ограничения** — разрешённый scope, verified controls, residual risks, gaps.
8. **Рекомендация** — продолжить pilot, исправить и перемерить, остановить или запросить отдельный production review.

Не перечисляй agent, MCP, RAG, memory или multi-agent ради демонстрации курса. Покажи
component decisions `required / not_needed / deferred` из 12.2. Простое решение с сильным
evidence лучше сложной витрины технологий.

## Шаг 7. Отрепетируй adversarial review

Защита — сценарная практика. Попроси reviewer искать не красоту, а разрыв claim и
evidence. Минимальный набор возражений:

- Почему baseline и after сопоставимы?
- Что изменилось кроме AI-системы?
- Что происходит на сложном или critical slice?
- Outcome улучшился, но не ухудшился ли guardrail?
- Где учтены human review, ошибки, внедрение и поддержка?
- Как обоснован `incremental_benefit`?
- Что произойдёт при недоступности provider или неизвестном effect state?
- Какие данные разрешены в demo и evidence?
- Что измерение не доказывает?
- Почему рекомендация не равна production approval?

Отвечай коротким контрактом:

```text
Ответ → evidence ID → граница вывода → следующий шаг при gap
```

«Не знаю по текущему evidence» — допустимый ответ, если за ним следуют status
`inconclusive`, owner и способ проверки. Выдуманная уверенность — провал защиты.

После review исправь не только слайды, но и источник: claim matrix, расчёт, ссылку,
ограничение или итоговую рекомендацию. Сохрани замечание и повторную попытку.

## Практика: собери и защити личный evidence pack

Курс клонировать не нужно. Продолжай работу в личном репозитории:

```text
ai-native-work/course-work/phase-12/12.3-defense/
├── defense-pack.md
├── deck.md
├── demo-runbook.md
└── rehearsal-notes.md
```

Не копируй evidence 12.1 и 12.2 в новые независимо редактируемые таблицы. Ссылайся на
версии `capstone-spec.md`, `build-record.md`, traces, eval/cost reports и governance
records.

1. **Зафиксируй аудиторию и decision ask.** Кто принимает решение и какое именно.
2. **Пройди gate.** Запиши versions/status 12.1 и 12.2, sample status и governance boundary.
3. **Собери evidence inventory.** Для каждого источника укажи ID, версию, owner и назначение.
4. **Проверь сопоставимость.** Сверь unit, formula, cases, N/window, aggregation и grader.
5. **Посчитай outcome, guardrails и operational metrics.** Покажи исходные значения, абсолютную дельту и только применимый относительный показатель.
6. **Примени success rule 12.1.** Не переопределяй правило после просмотра after.
7. **Заполни claim–evidence matrix.** Поставь каждому claim status и boundary.
8. **Посчитай экономику.** Назови горизонт, полный или частичный cost boundary, assumptions и минимум conservative/base scenario. Не заявляй ROI при неполном TCO.
9. **Подготовь demo runbook.** Используй безопасную fixture, happy/failure checkpoints, stop condition и запасной local path.
10. **Собери deck.** Каждое существенное число должно вести к claim и evidence ID.
11. **Проведи adversarial review.** Сохрани вопросы, ответы, найденные gaps и исправления.
12. **Выпусти рекомендацию.** Укажи claim statuses, решение, owner, следующий evidence и review date.

Используй [`outputs/defense-pack.md`](../outputs/defense-pack.md) как структуру, а не как
готовый ответ. Замени placeholders своими источниками и удали неприменимые строки с
обоснованием.

### Как проверить результат

Другой reviewer без истории чата должен суметь:

- понять точный scope, decision question и заявленные claims;
- пройти от каждого числа к metric/source/evidence ID;
- повторить расчёт по названной формуле и горизонту;
- подтвердить сопоставимость либо увидеть честный `inconclusive`;
- увидеть outcome вместе с guardrails и operational costs;
- отличить unit economics от полного ROI;
- провести demo по runbook без secrets и запрещённых данных;
- найти ограничения, residual risks и открытые gaps;
- получить ту же рекомендацию по заранее заданному success rule.

## Как использовать ИИ: 4D

- **Delegation:** поручай ИИ проверять арифметику, искать расхождения между claim matrix и источниками, предлагать структуру рассказа и играть роль критичного reviewer. Не делегируй ему подтверждение baseline, назначение денежной выгоды, снятие blocker или production authority.
- **Description:** передай безопасные summaries, metric contracts, success rule, cost boundary, claim IDs и точные вопросы аудитории. Укажи, какие данные нельзя раскрывать и какие утверждения запрещено расширять за pilot-scope.
- **Discernment:** проверяй, не сменил ли ИИ знаменатель, aggregation или период, не перепутал ли проценты с процентными пунктами, не исключил ли failures из стоимости, не превратил ли корреляцию в причинность и не назвал ли частичный API spend полным TCO.
- **Diligence:** самостоятельно открой evidence IDs, повтори ключевые расчёты, прогони demo runbook, сверь governance status с owner и сохрани замечания rehearsal вместе с исправлениями и новой версией pack.

Пример запроса для adversarial review:

```text
Проверь приложенный defense pack как критичный reviewer.
Для каждого claim найди точный metric ID, evidence ID, unit, formula, N/window и boundary.
Отдельно проверь outcome guardrails, cost horizon, состав TCO и смысл ROI.
Не предлагай новых чисел и не считай отсутствие evidence нулём.
Верни таблицу: claim → supported / inconclusive / not_supported / blocked → причина.
Затем задай мне пять вопросов, способных изменить итоговую рекомендацию.
Не называй pilot evidence production approval.
```

## Правдоподобные ошибки

- **Начать со слайдов при `revise / blocked`.** Оформление не закрывает отсутствующий baseline, небезопасный build или запрет authority.
- **Выдать demo за эффект.** Один прогон доказывает исполнимость сценария, но не устойчивое улучшение процесса.
- **Сравнить разные workload.** Более лёгкий after-набор создаёт ложное улучшение без изменения решения.
- **Смешать проценты и процентные пункты.** `70% → 88%` — это `+18 п.п.`, а не только безымянные `+25,7%`.
- **Вернуть `0%` при нулевом baseline.** Относительная дельта не определена; покажи абсолютное изменение.
- **Поменять mean на median после замера.** Aggregation является частью контракта, а не настройкой дизайна слайда.
- **Спрятать guardrail за outcome.** Ускорение при росте critical errors не проходит заранее заданный success rule.
- **Назвать API spend полным ROI.** Без внедрения, human review, monitoring и support это частичная unit economics.
- **Монетизировать желание.** `value_gained` без метода, owner и evidence раздувает ROI.
- **Показать все технологии курса.** Необязательный MCP или agent увеличивает failure surface и не усиливает claim.
- **Отметить компетенции галочками.** Компетенция подтверждается artifact/trace/eval ID, а не самооценкой `True`.
- **Расширить pilot claim до production.** Защита может рекомендовать formal review, но не подменяет authority и rollout controls.
- **Скрыть неопределённость.** `Inconclusive` с планом проверки полезнее ложной уверенности.

## Проверка понимания

Сценарии проверяют readiness gate, сопоставимость, проценты и процентные пункты, ROI,
guardrails, claim boundaries и evidence компетенций. Сначала сформулируй правило своими
словами, затем выбирай ответ.

{{quiz}}

## Дополнительное чтение

Все материалы ниже факультативны и не входят в DoD урока. Читать весь список не нужно:
выбери одну ветку под свой пробел — замеры и границы, экономика, подача результата или
критический взгляд на AI-проекты.

### Замеры и границы вывода

- [Anthropic — Define success criteria and build evaluations](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests) — открой разделы **Define your success criteria** и **Eval design principles**: они показывают, как сделать критерии конкретными и измеримыми, приблизить eval к реальному task distribution и не забыть edge cases.
- [NIST AI RMF Core — Measure](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/) — читай функцию **Measure**: сравнение с benchmarks, фиксация неопределённости, независимый review и формальная отчётность помогают проверить guardrails и не расширять claim за границу evidence.

### Экономика решения

- [FinOps Foundation — Unit Economics](https://www.finops.org/framework/capabilities/unit-economics/) — разделы **Definition**, **Maturity Assessment** и **Measures of Success & KPIs** различают resource- и business-unit metrics, показывают переход к fully loaded costs и дают формулу ROI для AI initiatives.
- [FinOps Foundation — FinOps for AI Overview](https://www.finops.org/wg/finops-for-ai-overview/) — открой **Measuring AI’s Business Impact** и пункты **Baseline Costs / Baseline AI functionality**: здесь AI-специфичные cost drivers связываются с качеством, workload и бизнес-результатом.
- [PMI — Measuring Project Management ROI](https://www.pmi.org/learning/library/measuring-project-management-roi-3562) — в **ROI Worked Example** и **ROI Calculations** на одном наборе чисел разведены benefit-cost ratio и ROI, а также перечислены затраты, которые легко забыть. Пример не про AI, зато полезен для проверки финансовой логики защиты.

### Подача результата

- [Storytelling with Data — What your audience really wants](https://www.storytellingwithdata.com/blog/what-your-audience-really-wants) — практический before/after-разбор: как убрать визуальный шум, сформулировать takeaway и по-разному готовить живую презентацию и самостоятельный readout.

### Критический контекст

- [RAND — The Root Causes of Failure for Artificial Intelligence Projects](https://www.rand.org/pubs/research_reports/RRA2680-1.html) — начни с **Summary / Takeaways**, затем прочитай **Optimizing for the Wrong Business Problem** и **Bottom-Up–Driven Failures**: это независимая проверка соблазна оптимизировать не ту метрику или показывать технологию вместо решённой проблемы.
- [McKinsey — The State of AI: Global Survey 2025](https://www.mckinsey.com/capabilities/quantumblack/our-insights/the-state-of-ai) — разделы **AI use continues to broaden but remains primarily in pilot phases**, **AI as a catalyst for innovation** и блок о рисках дают широкий контекст перехода от pilot к масштабу. Используй survey как фон и источник вопросов, а не как evidence успеха собственного Capstone.

---
**Часы:** ~10 · **DoD:** входы 12.1/12.2 имеют допустимый статус; baseline и after
связаны с metric/evidence IDs и проверены на сопоставимость; outcome рассмотрен вместе с
guardrails; проценты, процентные пункты и cost boundary названы точно; ROI заявлен только
при явном горизонте и TCO; demo использует безопасную fixture и воспроизводимый runbook;
claim matrix прошла adversarial review; рекомендация содержит boundary, owner, следующий
evidence и не выдана за production approval. ✅ **Урок готов**
