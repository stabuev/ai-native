# Доказательная матрица маршрутизации моделей

> Заполни документ для call mix и бюджетного baseline из 9.1. Матрица фиксирует
> статическую политику: какую уже проверенную модель вызывать для каждого класса задач.
> Она не заменяет runtime-каскад и проверку ответа из 9.3.

## 1. Граница решения

- **Процесс и версия:** `<...>`
- **Период:** `<тот же период, что в 9.1>`
- **Источник workload:** `<call mix 9.1 / trace / измерение / допущение>`
- **Baseline policy:** `<какая модель или правило используется сейчас>`
- **Автор и дата решения:** `<...>`
- **Дата следующего пересмотра:** `<после какого изменения или в какую дату>`

Что остаётся неизменным при сравнении:

- `<один prompt / system instruction / tool contract>`
- `<один eval-набор, grader и protected slices>`
- `<один workload и период>`
- `<один способ считать latency и cost per run>`

## 2. Классы задач и требования

**Класс задач** — повторяющаяся группа вызовов с одним назначением, входным контрактом и
критерием приёмки. Не называй класс просто «простым» или «сложным».

| Task class | Назначение и вход | Runs/period | Required capabilities / data policy | Min quality | Min critical pass rate | Max p95 latency | Eval ID |
|---|---|---:|---|---:|---:|---:|---|
| `<ticket_labeling>` | `<одна метка по тексту обращения>` | `<10000>` | `<structured output; регион...>` | `<0.90>` | `<1.00>` | `<1200 ms>` | `<support-label-v3>` |

Объясни требования, которые действительно меняют решение:

- **Почему этот quality gate:** `<какую цену ошибки или SLA он защищает>`
- **Какой critical slice нельзя ухудшить:** `<...>`
- **Почему latency измеряется именно так:** `<TTFT / полный ответ; p95; среда>`

## 3. Кандидаты и сопоставимые evidence

Каждая строка — точный provider/model/mode. Значения quality и latency сравнимы только
внутри одного `Eval ID`; стоимость должна следовать из rate card и usage этой модели.

| Task class | Provider / exact model ID | Mode | Rate card ID / checked_at | Eval ID | Capabilities pass | Quality | Critical pass rate | p95 latency | Cost/run | Evidence status |
|---|---|---|---|---|---|---:|---:|---:|---:|---|
| `<ticket_labeling>` | `<provider/model-id>` | `<standard>` | `<card-id / YYYY-MM-DD>` | `<support-label-v3>` | `<yes/no + причина>` | `<0.95>` | `<1.00>` | `<700 ms>` | `<$0.001>` | `<observed / recorded fixture / assumption>` |

Сохрани источник каждого типа evidence:

- **Rate card:** `<точная официальная ссылка из 9.1>`
- **Usage и cost/run:** `<trace / token count / оценка>`
- **Quality:** `<eval report из 2.5 или совместимый прогон>`
- **Latency:** `<trace и условия измерения>`

## 4. Решение cheapest model that passes

Сначала исключи кандидатов, не проходящих capabilities, data policy, `Eval ID`, quality,
critical slice или latency. Только среди оставшихся сравнивай стоимость.

| Task class | Candidate | Pass / fail | Причина | Выбран |
|---|---|---|---|---|
| `<ticket_labeling>` | `<provider/model-id>` | `<pass>` | `<все gates пройдены; минимальный cost/run>` | `<yes>` |
| `<ticket_labeling>` | `<provider/cheaper-id>` | `<fail>` | `<quality 0.88 < 0.90>` | `<no>` |

Если никто не прошёл, запиши `review`. Не назначай молча самую мощную или самую дешёвую
модель: измени кандидатов, требования или eval только отдельным обоснованным решением.

## 5. Статическая routing policy

| Task class | Selected exact model ID | Mode | Почему допустим | Условие пересмотра |
|---|---|---|---|---|
| `<ticket_labeling>` | `<provider/model-id>` | `<standard>` | `<прошёл gates и дешевле остальных допустимых>` | `<смена prompt/model/rate card или drift качества>` |

Для неизвестного task class:

- **Действие:** `<review / текущий доказанный baseline>`
- **Почему:** `<какой риск создаёт автоматический low/top default>`
- **Какие evidence нужны для нового маршрута:** `<...>`

## 6. Бюджет до и после

Используй тот же workload, что и в baseline 9.1:

```text
baseline_period = Σ runs(task) × baseline_cost_per_run(task)
routed_period   = Σ runs(task) × selected_cost_per_run(task)
savings         = baseline_period − routed_period
savings_pct     = savings / baseline_period × 100%
```

| Task class | Runs/period | Baseline model | Baseline cost/run | Selected model | Selected cost/run | Baseline period | Routed period |
|---|---:|---|---:|---|---:|---:|---:|
| `<ticket_labeling>` | `<10000>` | `<...>` | `<$0.006>` | `<...>` | `<$0.001>` | `<$60>` | `<$10>` |
| **Итого** |  |  |  |  |  | `<...>` | `<...>` |

- **Экономия в этом сценарии:** `<сумма и процент>`
- **Почему это не универсальная гарантия:** `<какой workload, gate или rate card изменит результат>`
- **Есть ли класс без экономии:** `<почему сохранена baseline/top model>`

Не публикуй итоговую экономию, пока хотя бы один обязательный task class имеет статус
`review`.

## 7. Handoff в 9.3

- **Статические маршруты с сильным evidence:** `<...>`
- **Неопределённые или пограничные классы:** `<кандидаты для runtime-каскада>`
- **Порядок кандидатов для каскада:** `<дешёвый → более сильный>`
- **Quality signal, который можно проверить после ответа:** `<...>`
- **Максимально допустимые попытки и стоимость:** `<...>`

## 8. 4D и ответственность

| Измерение | Решение |
|---|---|
| Delegation | `<что ИИ собрал или пересчитал>` |
| Description | `<какие task classes, gates, candidates и evidence были переданы>` |
| Discernment | `<как проверены exact model IDs, ставки, сравнимость eval и расчёт>` |
| Diligence | `<что сохранено для аудита и когда policy пересматривается>` |

## Критерии приёмки

- [ ] Task classes следуют из реального call mix, а не из ярлыков «простое/сложное».
- [ ] Для каждого класса до выбора заданы capabilities, quality, critical и latency gates.
- [ ] У кандидатов указаны exact model ID, mode, rate card и checked_at.
- [ ] Кандидаты внутри класса сравнивались на одном Eval ID и неизменных условиях.
- [ ] Среднее качество не скрывает провал critical slice.
- [ ] Выбрана самая дешёвая модель среди прошедших все обязательные gates.
- [ ] Отсутствие допустимого кандидата приводит к `review`, а не к молчаливому default.
- [ ] Бюджет до/после посчитан на одном workload без преждевременного округления.
- [ ] Экономия описана как результат конкретного сценария, а не универсальный процент.
- [ ] Для 9.3 выделены только действительно неопределённые или пограничные классы.
- [ ] Источники evidence, дата решения и условие пересмотра сохранены.
