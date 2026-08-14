# Data-handling record одного AI-rollout

Это заполняемый артефакт урока 11.1. Он фиксирует решение для одного production flow,
но не заменяет корпоративную AI policy, privacy/legal review или incident procedure.
Используй только названия полей и синтетические значения — не копируй сюда рабочие
payloads, персональные данные или секреты.

## 1. Паспорт решения

| Поле | Значение |
|---|---|
| Feature | `<...>` |
| Task class | `<...>` |
| Rollout segment | `<...>` |
| Rollout ID | `<...>` |
| Evidence bundle Фазы 10 | integration `<...>` · monitoring `<...>` · usage `<...>` · trace `<...>` |
| Корпоративная политика классификации | `<название / версия / owner>` |
| Автор record | `<...>` |
| Decision owner | `<...>` |
| Privacy/security/legal reviewers, если нужны | `<... / not applicable + почему>` |
| Дата решения | `YYYY-MM-DD` |
| Дата следующего пересмотра | `YYYY-MM-DD` |

## 2. Профиль конкретного канала

Не пиши только имя провайдера. Укажи продукт, режим, endpoint и фактическую конфигурацию.

| Свойство | Проверенное значение | Источник и дата | Неизвестность / действие |
|---|---|---|---|
| Product / workspace / API endpoint | `<...>` | `<официальный источник, YYYY-MM-DD>` | `<...>` |
| Одобрен организацией | `<yes / no>` | `<policy / owner>` | `<...>` |
| Максимальный класс данных | `<...>` | `<policy / contract>` | `<...>` |
| Training use | `<disabled / enabled / unknown>` | `<...>` | `<...>` |
| Retention и исключения | `<...>` | `<...>` | `<...>` |
| Region хранения и обработки | `<...>` | `<...>` | `<...>` |
| Роли доступа и audit trail | `<...>` | `<...>` | `<...>` |
| Deletion procedure | `<...>` | `<...>` | `<...>` |
| Подключённые apps/tools/exporters | `<...>` | `<...>` | `<...>` |

Правило: неизвестное существенное свойство для непубличных данных даёт `escalate`, а не
молчаливое разрешение.

## 3. Инвентаризация поверхностей данных

Заполни минимум по одному решению для каждого слоя evidence bundle. Поле без доказанной
цели сначала удаляется, а не получает класс и долгий retention.

| Слой / поле | Цель | Источник → получатель / storage | Declared class | Минимизация / redaction | Решение и reason | Retention / доступ / owner |
|---|---|---|---|---|---|---|
| Model input `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<allow_redacted / block / escalate>` | `<...>` |
| Model output `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Integration safe event `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Monitoring snapshot / alert `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Usage record / line item / manifest `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Trace span / attribute `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

Проверь отдельно prompts, outputs, tool arguments/results и exception messages. Поле,
отключённое в плане, но реально экспортируемое SDK, остаётся нарушением.

## 4. Исполняемый decision contract

### Declared class

- Источник declared class: `<data owner / schema / upstream policy>`.
- Автоматический detector может: `<только повысить класс>`.
- Detector не может: `<понизить класс или объявить данные публичными>`.

### Решения

| Action | Когда | Payload | Safe evidence |
|---|---|---|---|
| `allow` | политика выполнена, redaction не требуется | минимизированный payload | class + channel + reason |
| `allow_redacted` | класс разрешён, распознанные значения удалены | только redacted payload | типы находок без raw values |
| `block` | класс выше лимита, канал не одобрен, training не отключён или policy некорректна | `None` | безопасный reason code |
| `escalate` | retention, region или другое обязательное свойство неизвестно / требует решения владельца | `None` | безопасный reason code + owner |

Fail-closed инвариант:

```text
action in {block, escalate} -> payload is None
```

Точка enforcement в production flow: `<до какого adapter / network boundary>`.

## 5. Три приёмочных сценария

Используй синтетические значения и зафиксируй фактический результат gate.

| Сценарий | Declared class + signal | Ожидаемое решение | Фактическое evidence | Пройдено |
|---|---|---|---|---|
| Разрешено после redaction | `<...>` | `allow_redacted` | `<safe event ID / output без raw value>` | `<yes/no>` |
| Обязательный запрет | `<...>` | `block`, payload `None` | `<safe event ID>` | `<yes/no>` |
| Неизвестность | `<...>` | `escalate`, payload `None` | `<safe event ID + owner>` | `<yes/no>` |

## 6. Удаление, инцидент и остаточный риск

- Как удалить данные из provider/backend/exporters/backups: `<...>`.
- Кто выполняет и подтверждает удаление: `<...>`.
- Что делать при найденном настоящем секрете: `<block + revoke/rotate + incident owner>`.
- Куда сообщать о privacy incident: `<...>`.
- Известные false negatives/false positives detector: `<...>`.
- Остаточные риски после controls: `<...>`.
- Условие немедленного пересмотра: `<смена продукта/endpoint/terms/region/schema/exporter>`.

## 7. Handoff

- В 11.2 передать разрешённые источники для фактчекинга и правила хранения claims/evidence: `<...>`.
- В 11.4 передать этот record как вход общей AI policy: `<...>`.
- Нерешённые privacy/security/legal вопросы и owners: `<...>`.

## Рубрика приёмки

- [ ] Все шесть поверхностей evidence bundle рассмотрены, а не только model input.
- [ ] У каждого поля есть цель, declared class и решение.
- [ ] Профиль относится к конкретному продукту/режиму и имеет источники с датой.
- [ ] Training, retention и residency заполнены раздельно.
- [ ] `block` и `escalate` не возвращают payload.
- [ ] Safe evidence не содержит input, output или raw findings.
- [ ] Три сценария воспроизведены, а не только описаны.
- [ ] Назначены decision, deletion и incident owners.
- [ ] Остаточные риски и условия пересмотра сформулированы содержательно.
- [ ] Артефакт не выдаётся за юридическое заключение или полную корпоративную политику.
