# Rollout risk assessment и реестр рисков

Заполняемый артефакт урока 11.3. Он помогает принять операционное решение по одному AI-rollout и подготовить handoff в корпоративную policy 11.4. Это не юридическое заключение и не универсальная декларация безопасности системы.

Не копируй сюда реальные персональные данные, секреты, закрытые документы или чувствительные значения групп, если это не разрешено data-handling record 11.1. Для учебной версии используй синтетические примеры, агрегированные метрики и безопасные ссылки на evidence.

## 1. Scope и связи

| Поле | Значение |
|---|---|
| Feature / процесс | `<...>` |
| Task class | `<...>` |
| Rollout segment | `<...>` |
| Rollout ID | `<...>` |
| Intended purpose | `<какое решение или действие поддерживает AI>` |
| Страны / регионы использования | `<...>` |
| Пользователи системы | `<...>` |
| Affected parties | `<клиенты / кандидаты / сотрудники / авторы / другие>` |
| Роль организации | `<provider — поставщик / deployer — внедряющая сторона / employer — работодатель / publisher — издатель / другое / unknown>` |
| Роль человека | `<что проверяет, может ли остановить действие>` |
| Data-handling record 11.1 | `<путь / ID / версия>` |
| Fact-check control/applicability record 11.2 | `<путь / ID / версия / applicability>` |
| Версия assessment | `<...>` |
| Assessment owner | `<роль>` |
| Дата и следующий review | `<...>` |

### Граница assessment

- **Входит:** `<решения, outputs, источники, affected parties и downstream-actions>`
- **Не входит:** `<явные исключения>`
- **Что изменит scope и потребует нового review:** `<страна, аудитория, модель, источник, уровень автоматизации, другое>`

## 2. Workflow и значимое решение

Опиши путь от входа до эффекта без маркетинговых формулировок:

```text
<input/source> → <AI action> → <human/system decision> → <external effect>
```

- **Единица решения:** `<shortlist / компенсация / публикация / приоритет / другое>`
- **Кто получает выгоду:** `<...>`
- **Кто может получить harm:** `<...>`
- **Насколько действие обратимо:** `<...>`
- **Масштаб:** `<запросов или решений за период>`
- **Канал жалобы и оспаривания (contestability):** `<как affected party может оспорить результат>`

## 3. Применимость линз

`not_applicable` требует обоснования. `unknown` требует owner и срока выяснения.

| Линза | Status (`applicable / not_applicable / unknown`) | Обоснование / evidence | Owner следующего шага | Срок |
|---|---|---|---|---|
| Fairness / discrimination | `<...>` | `<какое решение или content может по-разному затронуть группы>` | `<...>` | `<...>` |
| Content / IP rights | `<...>` | `<есть ли third-party inputs, retrieval corpus или распространяемый output>` | `<...>` | `<...>` |
| Regulated / commercial use | `<...>` | `<intended purpose, jurisdiction, role, значимое решение или обещание>` | `<...>` | `<...>` |

## 4. Evidence inventory

Evidence должно быть проверяемым, а его граница — явной. Не превращай correlation, ссылку или ответ модели в более сильный вывод.

| Evidence ID | Тип | Наблюдение / документ | Версия / период | Безопасное расположение | Что подтверждает | Чего не подтверждает |
|---|---|---|---|---|---|---|
| `<E-1>` | `<trace / aggregate / paired eval / contract / official source / owner decision>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| `<E-2>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

### Неизвестности

| Unknown ID | Что неизвестно | Почему важно | Как выяснить | Owner | Срок | Что запрещено до ответа |
|---|---|---|---|---|---|---|
| `<U-1>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

## 5. Risk records

Перенеси inherited record из 11.1/11.2, только если риск действительно существует.
Обоснованное `not_applicable` или уже закрытый control не требуют выдумывать risk.
Создай records для всех найденных существенных рисков применимых линз. Если их меньше
двух, используй синтетический сценарий из урока для недостающей учебной практики
отдельно и не приписывай его rollout.

### Краткий реестр

| Risk ID | Линза | Affected party | Inherent | Residual | Decision | Owner | Review date |
|---|---|---|---|---|---|---|---|
| `<R-1>` | `<privacy / accuracy / fairness / content-IP / regulated-commercial>` | `<...>` | `<low / medium / high / unknown>` | `<...>` | `<allow / allow_with_controls / escalate / block>` | `<...>` | `<...>` |

### Полная запись риска — скопируй для каждого Risk ID

- **Risk ID:** `<...>`
- **Линза:** `<...>`
- **Источник:** `<inherited 11.1 / inherited 11.2 / assessment 11.3>`
- **Affected party:** `<...>`
- **Risk statement:** поскольку `<cause/condition>`, может произойти `<event>`, из-за чего `<affected party>` получит `<harm>`.
- **Evidence IDs:** `<...>`
- **Unknown IDs:** `<...>`
- **Jurisdiction / применимый договор или policy:** `<source ID / unknown>`

**Inherent risk до специальных controls**

- Likelihood: `<low / medium / high / unknown>`; основание: `<...>`
- Impact: `<low / medium / high / unknown>`; основание: `<права, деньги, безопасность, масштаб, обратимость>`
- Inherent level: `<low / medium / high / unknown>`; правило вывода: `<...>`

**Controls**

| Control | Тип (`предотвращает / обнаруживает / реагирует`) | Owner | Status (`planned / implemented / verified / failed`) | Как проверяется | Evidence ID |
|---|---|---|---|---|---|
| `<...>` | `<...>` | `<...>` | `<...>` | `<test / audit / trace / approval / monitoring>` | `<...>` |

**Residual risk и решение**

- Residual likelihood: `<...>`; основание: `<только verified controls>`
- Residual impact: `<...>`; основание: `<...>`
- Residual level: `<...>`
- Decision: `<allow / allow_with_controls / escalate / block>`
- Decision owner и полномочие: `<...>`
- Условия решения / ограничение scope: `<...>`
- Что должно измениться для нового decision: `<...>`
- Due date / review date: `<...>`

## 6. Fairness check — только если applicable

- **Decision unit / output:** `<...>`
- **Проверяемый harm:** `<неравный доступ / false rejection / различие качества / другое>`
- **Группы или paired attributes и основание выбора:** `<...>`
- **Допустимость данных для eval по record 11.1:** `<...>`
- **Метрика и почему она соответствует harm:** `<selection rate / FPR / FNR / paired outcome / другое>`
- **Размер, период и состав eval set:** `<...>`
- **Baseline / reference group:** `<...>`
- **Результат и uncertainty:** `<агрегаты, интервалы или ограничение выборки>`
- **Проверенные proxy-признаки / мешающие факторы:** `<...>`
- **Кто интерпретирует finding:** `<Product / Responsible AI / Legal / другое>`

Не объявляй disparity дискриминацией только по одной цифре. Зафиксируй finding, границы теста и следующий проверяемый вопрос.

## 7. Content / IP check — только если applicable

| Source / output ID | Owner / author | Provenance | License / permission | Purpose и канал использования | Статус | Legal/content question |
|---|---|---|---|---|---|---|
| `<...>` | `<...>` | `<...>` | `<known / unknown>` | `<...>` | `<allow / exclude / escalate>` | `<конкретный вопрос>` |

- **Как источник исключается до решения:** `<...>`
- **Как обнаруживается неподтверждённое копирование:** `<...>`
- **Почему выбранный тест является только signal или достаточным control:** `<...>`
- **Content/legal owner и срок:** `<...>`

Не используй универсальный word-count как юридический вердикт.

## 8. Regulated / commercial check — только если applicable

- **Intended purpose и фактическое использование:** `<...>`
- **Affected decision / right / obligation:** `<...>`
- **Jurisdiction:** `<...>`
- **Роль организации:** `<...>`
- **Уровень автоматизации и реальный human oversight:** `<...>`
- **Официальный источник / policy / contract ID:** `<...>`
- **Конкретный вопрос применимости:** `<кто, что, где, для кого и при каком условии>`
- **Что уже подтверждено:** `<...>`
- **Что остаётся legal/compliance decision:** `<...>`
- **Owner, срок и ограничение до ответа:** `<...>`

## 9. Decision policy и итог rollout

Заполни правило до выбора удобного финального решения.

| Условие | Rollout decision |
|---|---|
| Есть `block` record или обязательный control `failed` | `block` |
| Высокий потенциальный impact и ключевая применимость/evidence `unknown` | `escalate` и не расширять scope |
| Все обязательные controls `verified`, но rollout допустим только в ограниченном scope | `allow_with_controls` |
| Evidence достаточно, controls verified, residual risks приняты полномочными owners | `allow` |

- **Итоговый decision:** `<...>`
- **Decision owner:** `<...>`
- **Разрешённый scope:** `<...>`
- **Запрещённое расширение:** `<...>`
- **Monitoring signals и thresholds:** `<...>`
- **Complaint / incident path:** `<...>`
- **Следующий review:** `<...>`

### Safe event

В общей telemetry не нужны raw prompts, имена, тексты жалоб и фрагменты источников.

```json
{
  "rollout_id": "<...>",
  "assessment_version": "<...>",
  "decision": "<allow|allow_with_controls|escalate|block>",
  "risk_counts": {"high": 0, "medium": 0, "low": 0, "unknown": 0},
  "reason_codes": ["<...>"],
  "review_due": "<...>"
}
```

## 10. Handoff в AI policy 11.4

| Risk / finding | Какое правило нужно в policy | Кому применяется | Required control / approval | Exception process | Review cadence | Owner |
|---|---|---|---|---|---|---|
| `<R-...>` | `<запрет / обязательная проверка / disclosure / monitoring / другое>` | `<scope>` | `<...>` | `<...>` | `<...>` | `<...>` |

- **Нерешённые legal/compliance вопросы:** `<...>`
- **Обязательные evidence records:** `<...>`
- **Условия повторного assessment:** `<...>`

## Рубрика приёмки

- [ ] Scope описывает один rollout и совпадает с IDs 11.1–11.2.
- [ ] Affected parties, intended purpose, decision unit и downstream-effect названы явно.
- [ ] У каждой из трёх линз есть `applicable`, обоснованное `not_applicable` или управляемое `unknown`.
- [ ] Evidence проверяемо, безопасно хранится и не обещает больше, чем показывает.
- [ ] Есть минимум один inherited risk и два новых содержательных risk records.
- [ ] Каждый risk statement содержит cause → event → harm и affected party.
- [ ] Likelihood, impact и uncertainty обоснованы отдельно; category не назначает severity автоматически.
- [ ] Residual risk снижен только verified controls.
- [ ] У каждого `escalate` есть конкретный вопрос, owner, срок и ограничение до ответа.
- [ ] Итоговый decision следует из заранее записанной policy.
- [ ] Handoff в 11.4 превращает решения в обязательные правила, approvals и review cadence.
- [ ] Другой человек может повторить assessment без чтения учебного текста или кода.
