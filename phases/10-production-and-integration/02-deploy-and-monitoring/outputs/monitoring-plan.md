# Артефакт: мониторинг-план rollout

Этот шаблон превращает события integration boundary 10.1 в проверяемое решение
`continue`, `hold` или `rollback`. Заполняй его для **одной feature и одного rollout
segment**. Числа в угловых скобках — не готовые рекомендации: замени их evidence своего
процесса.

Код учебного монитора: [`code/monitoring.py`](../code/monitoring.py).

## 1. Наблюдаемый rollout

| Поле | Решение |
|---|---|
| Feature | `<точное имя feature из плана 10.1>` |
| Task class | `<тип задачи>` |
| Rollout segment / cohort | `<кто получает AI-шаг и как сегмент определяется>` |
| Версия изменения | `<release/config/prompt version, если уже доступна>` |
| Владелец rollout | `<роль или команда>` |
| Следующее расширение | `<какой scope откроется после continue>` |
| Rollback action | `<как выключить feature именно для этого scope>` |

**Почему этот сегмент ограничивает масштаб возможных последствий:** `<объяснение>`.

## 2. Единица наблюдения и безопасное событие

**Один request — это:** `<какое завершённое действие процесса считается одной записью>`.

**Источник события:** `<event sink integration boundary 10.1 / другой точный источник>`.

Минимальная схема:

```json
{
  "request_id": "req-001",
  "feature": "ticket_summary",
  "task_class": "support_ticket",
  "status": "ok | degraded | failed",
  "route": "ai | fallback | none",
  "trigger": "feature_disabled | recoverable_ai_error | invalid_ai_output | null",
  "failure": "unexpected_ai_error | ai_validation_error | fallback_error | fallback_validation_error | invalid_fallback_output | null",
  "error_type": "TimeoutError | null",
  "observed_at": 1750000000.0,
  "latency_ms": 420.0
}
```

### Происхождение полей

| Поле | Кто создаёт | Почему источнику можно доверять |
|---|---|---|
| `request_id`, `feature`, `task_class` | `<trusted application boundary>` | `<проверка>` |
| `status`, `route`, `trigger`, `failure` | `<валидатор и control flow 10.1>` | `<проверка>` |
| `observed_at` | `<event sink / clock>` | `<проверка>` |
| `latency_ms` | `<таймер вокруг boundary>` | `<проверка>` |

### Данные, которые намеренно не записываются

- raw prompt;
- raw response/output;
- рабочий input/content;
- текст исключения или stack trace в пользовательском событии;
- секреты, токены доступа и не нужные для решения идентификаторы человека.

Если для отдельного защищённого диагностического контура нужен контент, зафиксируй
здесь цель, доступ, маскирование (redaction) и срок хранения (retention). Отсутствие такого решения означает **не
логировать контент**.

## 3. Определения сигналов

Каждый сигнал должен иметь единицу, числитель, знаменатель, фильтр и окно. Иначе две
команды могут нарисовать одинаково названные, но разные графики.

| Сигнал | Определение | Сегмент | Окно |
|---|---|---|---|
| `ok_rate` | `count(status=ok) / count(all completed requests)` | `<feature/cohort>` | `<...>` |
| `degraded_rate` | `count(status=degraded) / count(all completed requests)` | `<feature/cohort>` | `<...>` |
| `failed_rate` | `count(status=failed) / count(all completed requests)` | `<feature/cohort>` | `<...>` |
| `served_p95_latency_ms` | nearest-rank p95 по `latency_ms` только для `ok + degraded` | `<feature/cohort>` | `<...>` |

**Почему failed latency не входит в served p95:** `<как быстрые failures могли бы
исказить показатель полученного результата>`.

**Дополнительный breakdown для диагностики:** `<trigger / failure / task_class; только
тот разрез, по которому будет принято действие>`.

## 4. Decision policy

Не копируй примерные значения из урока. Сначала получи baseline — здоровый исходный
уровень — или зафиксируй пользовательское/SLO-ограничение, затем укажи знак сравнения точно.

| Gate | Условие | Evidence порога | Решение | Владелец и действие |
|---|---|---|---|---|
| Достаточность выборки | `total < <min_requests>` | `<ожидаемый traffic / размер pilot>` | `hold` | `<кто ждёт и когда пересматривает>` |
| Деградация | `degraded_rate > <...>` | `<baseline / допустимая потеря capability>` | `rollback` | `<scope feature-off>` |
| Полный отказ | `failed_rate > <...>` | `<SLO / допустимый риск>` | `rollback` | `<scope feature-off + escalation>` |
| Latency обслуженных | `served_p95_latency_ms > <...>` | `<baseline / user expectation>` | `rollback` | `<scope feature-off / capacity action>` |
| Все gates пройдены | выборки достаточно, нарушений нет | snapshot текущего окна | `continue` | `<какой scope открыть дальше>` |

**Порядок при конфликте:** `rollback` важнее `continue`; `hold` используется только до
достаточной выборки. `<Если процесс требует другой порядок — обоснуй>`.

## 5. Контракт алерта и runbook

`Runbook` здесь — короткая пошаговая инструкция, по которой дежурный выполняет rollback
без догадок и поиска автора системы.

| Поле | Решение |
|---|---|
| Куда приходит alert | `<существующий канал / incident system>` |
| Кто обязан подтвердить получение | `<роль / on-call>` |
| Максимальное время реакции | `<...>` |
| Какая evidence прикладывается | `snapshot, reasons, feature, window, recent request_ids` |
| Ссылка на rollback procedure | `<команда / флаг / runbook>` |
| Что происходит с новыми requests после rollback | `<fallback / manual queue / stop>` |
| Когда возможен повторный rollout | `<какой тест и сколько здорового traffic>` |

Alert считается рабочим только после тестовой доставки и учебного rollback. Скриншот
дашборда без проверенного маршрута уведомления не является доказательством готовности.

## 6. Dashboard и диагностика

Минимальный экран для выбранной feature:

- объём requests в текущем окне и `min_requests`;
- `ok_rate`, `degraded_rate`, `failed_rate` рядом, а не одним success rate;
- served p50/p95 и размер обслуженной выборки;
- breakdown по `trigger` и `failure`;
- последние безопасные `request_id` для деградаций и отказов;
- текущий rollout scope и действующая policy/version.

В 10.3 рядом появятся usage/cost, rate-card ID и полный run manifest с fingerprint. В 10.4 отдельный request
получит trace со spans. Не подменяй эти будущие слои raw prompt/response в текущем логе.

## 7. Проверочный прогон

| Сценарий | Ожидаемое решение | Полученное решение | Evidence сохранена | Итог |
|---|---|---|---|---|
| Healthy window, выборки достаточно | `continue` | `<...>` | `<путь/ссылка>` | `<pass/fail>` |
| Healthy, но выборки мало | `hold` | `<...>` | `<путь/ссылка>` | `<pass/fail>` |
| Слишком много `degraded` | `rollback` | `<...>` | `<путь/ссылка>` | `<pass/fail>` |
| Есть breach `failed_rate` | `rollback` | `<...>` | `<путь/ссылка>` | `<pass/fail>` |
| Есть breach served p95 | `rollback` | `<...>` | `<путь/ссылка>` | `<pass/fail>` |
| Событие содержит raw content | rejected before storage | `<...>` | `<test>` | `<pass/fail>` |

## 8. Решение по текущему rollout

- **Decision:** `<continue | hold | rollback>`.
- **Окно и segment:** `<...>`.
- **Snapshot:** `<total, rates, served p95, top triggers>`.
- **Причины:** `<список нарушенных gates или insufficient_sample>`.
- **Owner и время решения:** `<...>`.
- **Выполненное действие:** `<расширение / ожидание / rollback>`.
- **Следующая проверка:** `<когда и по какому evidence>`.

## Критерии приёмки

- [ ] План относится к одной feature и управляемому rollout segment.
- [ ] Единица request и происхождение каждого обязательного поля определены.
- [ ] `ok`, `degraded`, `failed` не сведены к boolean.
- [ ] Для каждого сигнала записаны denominator, окно и фильтр.
- [ ] `min_requests` не позволяет расширять rollout по случайно малой выборке.
- [ ] Каждый порог имеет evidence, знак сравнения и действие.
- [ ] Alert имеет owner, маршрут, время реакции и проверенный rollback procedure.
- [ ] Raw content и тексты исключений не попадают в событие по умолчанию.
- [ ] Все decision routes воспроизведены, а snapshots сохранены.
- [ ] Итоговое решение можно проверить без чтения исходного кода.

Артефакт готов к передаче, когда владелец процесса понимает, почему rollout продолжается
или останавливается, а дежурный инженер может выполнить действие по приложенной evidence без
догадок.
