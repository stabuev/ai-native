# Артефакт 10.4: tracing plan одного AI-процесса

Этот план описывает production-перенос контракта урока. Он не требует конкретного
backend и не разрешает автоматически собирать рабочее содержимое. Заполни его для одной
feature из integration plan 10.1 и передай владельцу процесса и observability-контура.

## 1. Паспорт решения

| Поле | Решение |
|---|---|
| Feature | `<например, ticket_triage>` |
| Task class | `<например, support_ticket>` |
| Диагностический вопрос | `<какое решение нельзя принять по агрегатам>` |
| Root operation | `<invoke_agent / invoke_workflow>` |
| Instrumented boundary | `<точная функция или сервис>` |
| Backend и SDK | `<продукт, язык, версия>` |
| Mapping semantic conventions | `<версия или commit>` |
| Владелец instrumentation | `<роль / команда>` |
| Владелец диагностики | `<роль / on-call>` |
| Дата пересмотра | `<YYYY-MM-DD>` |

План не принят, если диагностический вопрос сформулирован как «собрать всё на всякий
случай». Назови наблюдаемое решение: например, отличить provider latency от медленного
retrieval или найти tool, который породил handled failure.

## 2. Сквозная correlation

| Поле | Источник истины | Где сохраняется | Что связывает |
|---|---|---|---|
| `request_id` | boundary 10.1 | safe event, health observation, usage record, trace lookup | один обслуживаемый запрос во всех сигналах |
| `trace_id` | tracing SDK при создании root | каждый span и backend index | одно причинное дерево spans |
| `span_id` | tracing SDK при создании span | соответствующий span | уникальную операцию, включая retry с тем же именем |
| `parent_span_id` | текущий execution context | дочерний span | непосредственную причинную вложенность |
| `manifest_fingerprint` | manifest 10.3 | root span или trace-level metadata | trace с полными условиями запуска |
| `feature` | boundary 10.1 | root span и operational signals | trace с rollout segment и owner |

Правила:

- `trace_id` не заменяет `request_id` и conversation ID;
- fingerprint не заменяет полный manifest и не содержит raw prompt;
- повторное имя operation не означает повторный span: идентичность задаёт `span_id`;
- если запрос пересекает сервисную границу, trace context передаётся штатным механизмом propagation выбранного SDK, а не копированием произвольных headers вручную.

## 3. Карта spans

Оставь только операции, которые меняют диагностическое решение. Большое число мелких
spans увеличивает стоимость хранения и затрудняет чтение trace.

| Operation | Когда начинается и заканчивается | Parent | Разрешённые attributes | Какой диагноз поддерживает |
|---|---|---|---|---|
| `invoke_agent` | `<граница полного run>` | root | `gen_ai.agent.name`, `gen_ai.agent.version`, feature, manifest fingerprint | полная latency и статус run |
| `plan` | `<если planning надёжно отделим>` | `invoke_agent` | `gen_ai.agent.name` | задержка или ошибка planning |
| `retrieval` | `<граница запроса к источнику>` | `<...>` | `retrieval.top_k`, стабильный data source ID | медленный или пустой retrieval |
| `chat` | `<от отправки до полного ответа/ошибки>` | `<...>` | provider, точный requested model, безопасный usage status | provider latency, retry, model mapping |
| `execute_tool` | `<один фактический tool execution>` | `<...>` | стабильные tool name/type, retry count | failed или медленный tool |

Для каждой строки проверь:

- operation имеет низкую cardinality и не включает user/request ID в имени;
- два retries получают разные `span_id`;
- внутренний шаг действительно является ребёнком указанной операции;
- parallel tools — siblings, а не случайные parent/child;
- span завершается при success, error и cancellation.

## 4. Статус и безопасная ошибка

| Сценарий | Span status | `error_type` | Что запрещено |
|---|---|---|---|
| Успех | `ok` / backend default по принятому mapping | отсутствует | выдуманный error |
| Provider timeout | `error` | стабильный класс `TimeoutError` или документированный code | URL, response body, exception message |
| Invalid tool result | `error` | `ValidationError` или другой низкокардинальный класс | сырой result |
| Ошибка обработана родителем | child=`error`; parent зависит от итогового результата | сохраняется на child | переписывать child в success |
| Exporter недоступен | бизнес-процесс следует отдельной failure policy | operational signal exporter | делать AI-функцию недоступной без явного решения |

Опиши локальную taxonomy `error_type` и владельца её изменений:

```text
<список стабильных error types и mapping provider codes>
```

## 5. Data policy: metadata по умолчанию

### Разрешённые поля

| Поле | Цель | Cardinality | Доступ | Retention |
|---|---|---|---|---|
| `<например, gen_ai.request.model>` | `<сравнить latency моделей>` | `<низкая>` | `<роль>` | `<срок>` |
| `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

### Запрещено по умолчанию

- raw prompt, system instructions и prompt variables;
- raw model response и hidden reasoning;
- tool arguments, tool result и retrieved documents;
- exception message, stack dump с payload и URL с токенами;
- PII, secrets и пользовательские идентификаторы без отдельного основания;
- произвольные dynamic keys, превращающие payload в неуправляемый лог.

Если содержимое действительно необходимо для отдельного диагноза, создай новое решение
с целью, минимизацией, redaction, consent/legal basis, encryption, ролевым доступом
(RBAC), audit trail и коротким retention. Не добавляй его незаметно в эту allowlist.

## 6. Время и bottleneck

Зафиксируй единицу времени backend и способ проверки:

```text
inclusive duration = end - start
exclusive duration = inclusive - union(intervals of direct children)
```

| Проверка | Ожидаемый результат |
|---|---|
| Root содержит медленный child | root не объявляется причиной только из-за inclusive time |
| Два последовательных child | их интервалы вычитаются из parent |
| Два параллельных child | пересечение интервалов не вычитается дважды |
| Child сам содержит операции | сравнивается его exclusive, а не сумма вложенного времени |

Если backend показывает только inclusive duration, опиши другой запрос для critical path
или exclusive/self time. Не называй сортировку по общей длительности доказанным
bottleneck.

## 7. Sampling, retention и доступ

**Head sampling** принимает решение о сохранении trace в его начале, когда итоговая
ошибка ещё неизвестна. Если backend поддерживает сохранение по результату выполнения,
отдельно опиши правило для failed и slow traces.

| Решение | Значение | Обоснование |
|---|---|---|
| Head sampling для обычных запросов | `<доля / правило>` | `<стоимость и достаточность>` |
| Сохранение failed/slow traces | `<правило>` | `<как не потерять редкие случаи>` |
| Порог slow request | `<значение и segment>` | `<связь с monitoring policy 10.2>` |
| Retention обычных traces | `<срок>` | `<цель>` |
| Retention traces с ошибками | `<срок>` | `<цель и риск>` |
| Доступ к metadata | `<роли>` | `<least privilege>` |
| Audit доступа | `<где и кем>` | `<проверка>` |
| Действие при переполнении/отказе exporter | `<drop/buffer/alert>` | `<failure policy>` |

Sampling меняет полноту доказательства. Если trace отсутствует из-за sampling, это не
доказательство отсутствия ошибки. Rollout rates продолжай считать по полному безопасному
потоку 10.2 либо явно учитывай вероятность попадания запроса в выборку.

## 8. Backend mapping

| Учебный контракт | Поле выбранного SDK/backend | Авто или вручную | Проверка фактического export |
|---|---|---|---|
| `trace_id` / `span_id` / parent | `<...>` | `<...>` | `<...>` |
| `request_id` correlation | `<...>` | `<...>` | `<...>` |
| `manifest_fingerprint` | `<...>` | `<...>` | `<...>` |
| operation/name | `<...>` | `<...>` | `<...>` |
| error status/type | `<...>` | `<...>` | `<...>` |
| safe allowlist | `<processor/hook/config>` | `<...>` | `<capture sample>` |

Перед production включением перехвати один экспортируемый payload в тестовом окружении.
Проверь не только UI: backend или SDK может отправлять opt-in content, которое текущий
экран не показывает.

## 9. Диагностические маршруты

### Один медленный request

```text
request_id из обращения
→ trace lookup
→ root duration и segment
→ internal spans по exclusive/self time
→ manifest и provider usage по correlation
→ диагноз / недостаточно evidence
→ owner и действие
```

### Один handled failure

```text
failed child span
→ error_type и retry/recovery sibling
→ итоговый safe status 10.1
→ частота класса в окне 10.2
→ continue / fix / hold / rollback по существующей policy
```

Trace локализует evidence, но не отменяет rollout policy. Один неприятный trace не
задаёт частоту, а хороший trace не доказывает здоровье всего segment.

## 10. Приёмочные сценарии

### A. Success

- [ ] trace находится по `request_id`;
- [ ] ровно один root, все children связаны IDs;
- [ ] report и backend согласны по root duration;
- [ ] raw content отсутствует в фактическом export.

### B. Handled failure

- [ ] failed child имеет `status=error` и безопасный `error_type`;
- [ ] exception message и payload отсутствуют;
- [ ] recovery/retry получает новый `span_id`;
- [ ] итоговый статус request согласован с safe event 10.1.

### C. Concurrent branches

- [ ] два параллельных tools являются siblings одного parent;
- [ ] одна ветка не становится родителем другой;
- [ ] пересечение duration не считается дважды;
- [ ] trace context не теряется на поддерживаемой границе.

## 11. Owners и действия

| Сигнал | Owner | SLA реакции | Действие | Evidence завершения |
|---|---|---|---|---|
| Потерян trace context | `<...>` | `<...>` | `<...>` | `<...>` |
| Неизвестный/сырой attribute | `<...>` | `<...>` | block export / удалить / расследовать | `<...>` |
| Рост `error_type` | `<...>` | `<...>` | сверить window и trace samples | `<...>` |
| Provider latency bottleneck | `<...>` | `<...>` | routing/cascade review | `<...>` |
| Retrieval/tool bottleneck | `<...>` | `<...>` | owner соответствующего сервиса | `<...>` |
| Exporter failure | `<...>` | `<...>` | failure policy + alert | `<...>` |

## 12. Handoff в Фазу 11

Передай в 11.1:

- фактический список экспортируемых полей и примеры значений;
- запрещённые content fields и точки redaction;
- backend, регион хранения, retention, роли доступа и audit trail;
- sampling rules и последствия для расследований;
- owners обработки утечки и удаления данных.

План считается завершённым только после проверки фактического payload и трёх сценариев,
а не после создания dashboard или подключения SDK.
