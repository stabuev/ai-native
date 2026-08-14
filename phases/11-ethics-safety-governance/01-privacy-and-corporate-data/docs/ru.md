# Урок 11.1 · Конфиденциальность и корпоративные данные

**Фаза 11 — Этика, безопасность, governance** · **Результат фазы:** для одного
AI-rollout собрать связанный governance/evidence bundle и передать в Capstone честный
статус policy вместе с открытыми ограничениями.

**Результат урока:** для одного rollout из Фазы 10 классифицировать поверхности данных,
проверить свойства конкретного канала и обосновать решение `allow_redacted`, `block` или
`escalate`; затем закрепить решение fail-closed привратником и data-handling record.
<!-- exercise -->

**Requires:** evidence bundle Фазы 10 или его синтетическая копия, Python 3 и `pytest`.
Build It работает без сети и API-ключей. Не переноси реальные персональные данные,
секреты или рабочие payloads в учебную папку: описывай поля и используй синтетические
значения.

## От production evidence к решению о данных

В Фазе 10 ты связал integration plan, monitoring snapshot, usage records и trace одной
feature, task class, rollout segment и rollout ID. Этот bundle показал, **какие данные
система уже передаёт и сохраняет**. Теперь нужно решить, допустимо ли это.

Рассмотрим один rollout: AI-шаг делает краткое резюме обращения клиента. В нём есть как
минимум шесть поверхностей данных:

1. исходное обращение, которое уйдёт модели;
2. ответ модели, который вернётся в рабочий инструмент;
3. safe event integration boundary;
4. monitoring snapshot и alert;
5. usage record и run manifest;
6. spans и attributes, которые экспортирует tracing backend.

Опасно проверять только prompt. Например, email можно убрать из входа, но случайно
сохранить полный ответ модели в trace или текст ошибки в alert. Поэтому единица решения
в этом уроке — не «одна строка», а **один поток данных через конкретный канал и
хранилища**.

Перед чтением дальше сделай два прогноза:

- Если regex не нашёл ничего, означает ли это, что данные публичные?
- Если провайдер не использует business data для обучения, означает ли это, что канал подходит для любых корпоративных данных?

Оба ответа — **нет**. Разберём почему.

## Термины, которые нужны для решения

**Персональные данные** — сведения, по которым человека можно определить прямо или
косвенно. Термин `PII` часто используют для personal identifiable information, но email
и телефон — лишь удобные примеры прямых идентификаторов. Имя, свободный текст обращения,
редкая должность или комбинация косвенных признаков тоже могут идентифицировать человека,
хотя учебный regex их не увидит.

**Секрет** — credential или иное значение, которое даёт доступ: API-ключ, пароль,
session token. Секрет нельзя делать безопасным простой заменой перед внешним вызовом: сам
факт его появления означает нарушение процесса и требует блокировки, а настоящий
скомпрометированный credential — ещё и отзыва.

**Класс данных** — установленный организацией уровень обращения с данными. В уроке
используется учебная шкала:

| Уровень | Интуитивный пример | Базовое правило |
|---|---|---|
| `public` | опубликованный материал | можно передавать в одобренный канал |
| `internal` | внутренний процесс без клиентских данных | только одобренный рабочий канал |
| `confidential` | обращение клиента, прямые идентификаторы | одобренный канал + минимизация и redaction |
| `restricted` | секрет, платёжные данные, особо охраняемая тайна | во внешний модельный канал не отправлять |

Это **учебная**, а не универсальная юридическая шкала. В своей компании возьми классы и
правила из действующей политики. Владелец данных задаёт **declared level** заранее, а
автоматический детектор может только повысить уровень риска — никогда не понизить его.

**Redaction** — удаление или замена распознанных фрагментов до отправки или хранения.
`a@b.com` превращается в `[EMAIL]`. Это не полная анонимизация: контекст может по-прежнему
указывать на человека, а детектор может пропустить сущность.

**Профиль канала** — проверенные свойства конкретного продукта и конфигурации, а не имя
провайдера вообще. Минимально зафиксируй:

- точный продукт и режим, одобрен ли он организацией;
- максимальный допустимый класс данных;
- используется ли содержимое для обучения;
- сколько оно хранится и как удаляется;
- где обрабатывается и хранится;
- кто имеет доступ и где остаётся audit trail.

Три свойства нельзя склеивать:

- **training use** — используется ли содержимое для улучшения моделей;
- **retention** — сколько и при каких условиях содержимое хранится;
- **data residency** — в каких регионах оно обрабатывается или хранится.

«Не используется для обучения» не означает «не хранится». «Хранится в нужном регионе»
не означает «доступ разрешён». `Zero Data Retention` тоже нельзя угадывать по тарифу:
это свойство конкретного договора, endpoint и конфигурации.

## Центральная модель: два паспорта, одно решение

```
data inventory
    │
    ├─ паспорт данных: declared level + detector signals
    │
    └─ паспорт канала: approval + max level + training + retention + region
                         │
                  decision gate
                         │
             allow_redacted / block / escalate
```

Решение принимается в таком порядке:

1. **Инвентаризировать.** Назвать данные на каждой поверхности: input, output, event, monitoring, usage и trace.
2. **Классифицировать.** Взять declared level владельца и только повысить его по найденным сигналам.
3. **Проверить канал.** Использовать фактические условия продукта и конфигурации, подтверждённые источником и датой.
4. **Минимизировать.** Не отправлять и не хранить поле, которое не нужно цели.
5. **Применить redaction.** Маскировать распознанные значения только после решения, что этот класс в принципе разрешён каналу.
6. **Решить.** `allow_redacted`, `block` или `escalate`. При неизвестном свойстве нет разрешения по умолчанию.
7. **Оставить безопасное evidence.** Записать class, action и низкокардинальный reason code, но не исходный текст и не найденные значения.

`Escalate` не является мягким `allow`: payload остаётся внутри границы, пока владелец
данных, security, privacy или legal не закроют неизвестность.

## Разбор одного rollout

Допустим, владелец процесса объявил обращения клиентов `confidential`. Учебный
`approved-eu-api` имеет подтверждённый профиль:

```text
approved=True
max_level=confidential
training_disabled=True
retention_days=30
region=EU
```

Разберём три входа.

### Сценарий A: распознанный email

```text
declared level: confidential
detector: email
effective level: confidential
channel: допускает confidential; training disabled; retention и region известны
decision: allow_redacted
payload: «Обращение C-42, контакт [EMAIL]»
safe event: class + detected type + reason, без исходного email
```

### Сценарий B: секрет внутри внутреннего текста

```text
declared level: internal
detector: secret
effective level: restricted
channel max level: confidential
decision: block
payload: отсутствует
```

Redaction секрета не превращает решение в `allow`: он уже пересёк неправильную границу
внутреннего процесса и требует отдельного incident workflow.

### Сценарий C: regex ничего не нашёл

Текст «Клиент Иван просит проверить договор» не совпадает с четырьмя учебными
паттернами. Но владелец уже объявил записи клиентов `confidential`, поэтому эффективный
уровень остаётся `confidential`. Детектор не получил права сделать его `public`.

Если у такого текста неизвестен retention или регион канала, решение — `escalate`, а
payload равен `None`. Это и есть **fail-closed**: неполная конфигурация не открывает
границу случайно.

## BUILD IT: fail-closed data gate

Работай в своей папке, курс клонировать не нужно. Создай
`ai-native-work/course-work/phase-11/11.1-data-handling/code/`, скопируй туда
`test_data_classifier.py` из блока [«Исходники урока»](#lesson-files), а рядом создай
`data_classifier.py`. Команды ниже запускай из каталога `11.1-data-handling`.

Собери учебный привратник в `code/data_classifier.py`. Он не является production DLP:
его задача — сделать порядок решения наблюдаемым и проверяемым.

Реализуй:

- `ChannelPolicy` — профиль одного конкретного канала: `name`, `approved`, `max_level`, `training_disabled`, `retention_days`, `region`;
- `detect_sensitive_types(text)` — вернуть только категории `email`, `phone`, `card`, `secret`, но не сырые значения;
- `classify_sensitivity(text, declared_level)` — сохранить declared level или повысить его по маркерам;
- `redact(text)` — заменить поддержанные форматы плейсхолдерами;
- `decide_send(...)` — вернуть `SendDecision` с action, class, reason code и payload;
- `SendDecision.safe_event()` — безопасное evidence без input и payload.

Критический инвариант:

```text
action in {block, escalate}  →  payload is None
```

Не добавляй в event совпавший email, телефон, номер карты, секрет или исходный текст.
Детектор возвращает тип находки — этого достаточно для учебного решения и мониторинга.

Запусти:

```bash
pytest code -q
python code/data_classifier.py
```

Двенадцать behavioral checks доказывают:

- detector не возвращает raw values;
- declared class нельзя понизить отсутствием regex-находки;
- наивысший сигнал задаёт effective class;
- redaction покрывает четыре поддержанных формата;
- разрешённый confidential-текст уходит только в замаскированном виде;
- restricted, unapproved channel и training-enabled channel блокируются;
- неизвестные retention/region и несовпадающий регион требуют эскалации;
- некорректный класс или профиль канала fail closed;
- safe event не содержит source text или payload.

### Граница учебного кода

Regex не распознаёт все имена, адреса, документы, свободные описания, косвенные
идентификаторы и новые форматы секретов. Даже более сильный DLP-детектор имеет false
negatives и false positives. Поэтому production-решение сочетает declared class,
минимизацию, DLP, channel policy, доступы, audit и incident response. Оно не делегирует
всю ответственность одному regex или одной модели-классификатору.

## USE IT: проверь свой evidence bundle

Работай только с названиями полей и синтетическими примерами.

1. Открой четыре артефакта Фазы 10 и выпиши фактически передаваемые и сохраняемые поля.
2. Для каждого поля укажи цель. Поле без цели сначала удаляется из inventory, а не получает длинный retention.
3. Назначь declared class по действующей политике организации. Если её нет — пометь решение `escalate`, не изобретай юридический класс самостоятельно.
4. Заполни профиль **одного реального продукта и режима**. Не пиши просто `OpenAI`, `Claude`, `Gemini` или `self-host`: укажи workspace/API, конфигурацию, регион и договорные условия.
5. Зафиксируй источник и дату проверки training use, retention, residency и удаления.
6. Прогони хотя бы три сценария: разрешённый после redaction, обязательный block и неизвестность, требующую escalation.
7. Проверь фактический exporter или storage: обещанная allowlist важнее названий полей в плане.

### Как читать условия провайдера

Условия ниже актуальны на дату проверки урока и не заменяют договор твоей организации.

- **Anthropic.** Для commercial products inputs/outputs по умолчанию не используются для обучения. Для Anthropic API стандартное удаление backend input/output происходит в пределах 30 дней, но есть исключения для отдельных сервисов, договоров, enforcement и закона; ZDR оформляется отдельным соглашением. У consumer-продуктов разрешение на model improvement может вести к хранению de-identified training data до пяти лет, но выключенный opt-in сам по себе не удаляет историю: 30-дневный срок относится к backend-удалению после удаления разговора пользователем. Проверяй [commercial training](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training), [commercial retention](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data) и [consumer retention](https://privacy.claude.com/en/articles/10023548-how-long-do-you-store-my-data).
- **OpenAI.** Business data по умолчанию не используется для обучения. Для API inputs и outputs могут храниться до 30 дней, а ZDR доступен для eligible endpoints при qualifying use case. Фиксируй точный продукт и endpoint по [Enterprise Privacy](https://openai.com/enterprise-privacy/) и data controls своего API-проекта.
- **Google Workspace with Gemini.** Workspace data не используется для обучения моделей вне домена без разрешения; для поддерживаемых конфигураций есть административные и региональные controls. Не переноси это обещание на любой consumer-продукт Google: проверяй конкретный Workspace plan и настройки в [Generative AI Privacy & Security](https://workspace.google.com/security/ai-privacy/).
- **Hosted DeepSeek service.** В действующей privacy policy указана обработка и хранение персональных данных в КНР. Это свойство hosted service, а не скачанных весов. Запиши его в профиль канала по [DeepSeek Privacy Policy](https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html), а решение о регулируемых данных передай privacy/legal: международная передача может зависеть от применимого закона, договора и safeguards, а не только от названия страны.
- **Self-host.** Локальные веса уменьшают передачу модельному провайдеру, только если весь путь — runtime, retrieval, tools, telemetry, backups и доступы — действительно остаётся в одобренном контуре. Self-host не является автоматическим разрешением.

## SHIP IT: data-handling record одного rollout

**Артефакт:** [`outputs/data-policy.md`](../outputs/data-policy.md)

Скопируй шаблон в
`ai-native-work/course-work/phase-11/11.1-data-handling/data-handling-record.md` и
заполняй личную копию, а не файл внутри курса.

Название файла сохранено для совместимости курса, но его граница теперь уже: это не
готовая корпоративная политика, а проверяемая запись решений для одной feature, task
class, rollout segment и rollout ID.

Артефакт принят, когда другой человек может:

- сопоставить все поверхности evidence bundle с целью и declared class;
- проверить профиль канала по источнику и дате;
- понять, какие поля удаляются, redacted, блокируются или эскалируются;
- увидеть, что `block` и `escalate` не создают outbound payload;
- назвать retention, region, роли доступа, deletion и incident owner;
- воспроизвести три сценария и найти safe decision event;
- отличить узкое решение 11.1 от будущей корпоративной AI policy 11.4.

В 11.2 используй только разрешённые источники и безопасно сохраняй claims/evidence. В
11.4 этот record станет одним из входов общей политики, но не заменит согласование с
security, privacy и legal.

## 4D и ответственность

- **Delegation:** ИИ может предложить inventory и кандидатов на классы, но владелец данных подтверждает declared class, а профильные функции закрывают регулируемые случаи.
- **Description:** передай модели только синтетическую схему потока, корпоративную шкалу, профиль канала и критерии `allow/block/escalate`, не реальные payloads.
- **Discernment:** проверь, не названо ли отсутствие regex-находки доказательством безопасности и не смешаны ли training, retention и residency.
- **Diligence:** проверь фактическую конфигурацию, источник и дату; воспроизведи решения; сохрани safe evidence и назначь владельца пересмотра условий.

## Частые ошибки

- **Считать detector классификатором истины.** Отсутствие совпадения не понижает declared class; regex не знает бизнес-контекст.
- **Сначала redaction, потом разрешение.** Маскирование нескольких значений не делает restricted-документ допустимым для внешнего канала.
- **Вернуть payload вместе с block.** Даже если caller «обещает не отправлять», опасное содержимое уже пересекло интерфейс gate.
- **Логировать найденное значение.** Для telemetry нужен тип и reason code, а не email, номер карты или секрет.
- **Одобрить провайдера целиком.** Consumer chat, enterprise workspace, API endpoints и подключённые apps могут иметь разные условия.
- **Смешать training, retention и residency.** Ответ «не обучаем» закрывает только один столбец профиля канала.
- **Считать self-host синонимом private.** Данные могут уйти через облачную модель, tool, telemetry, backup или ошибочно открытый storage.
- **Самостоятельно вынести юридический вердикт.** Урок учит собрать evidence и эскалировать неизвестность, а не заменяет privacy/legal review.

## ПРОВЕРЬ СЕБЯ

Сценарии проверяют решение по данным и каналу, а не запоминание названий провайдеров.

{{quiz}}

## Дополнительное чтение

Все материалы ниже факультативны: читать весь список не нужно. Выберите ветку под свою задачу; если вы проходите урок без реального внешнего канала, этот раздел можно полностью пропустить. Условия сервисов меняются, поэтому перед rollout сверяйтесь с актуальной документацией выбранного продукта.

### Если проверяете конкретный канал

- [Anthropic — model training for commercial products](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training) и [retention коммерческих данных](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data) — проверьте отдельно обучение, сроки хранения, исключения и наличие согласованного Zero Data Retention для вашего продукта.
- [Anthropic — retention потребительских данных](https://privacy.claude.com/en/articles/10023548-how-long-do-you-store-my-data) — нужен только для consumer-аккаунта; не переносите его условия на API или корпоративный Claude.
- [OpenAI — Enterprise privacy](https://openai.com/enterprise-privacy/) — откройте разделы про обучение, product-specific retention, API abuse monitoring и Zero Data Retention и перенесите в профиль только условия своего продукта и договора.
- [Google Workspace — Generative AI privacy & security](https://workspace.google.com/security/ai-privacy/) — сравните обещания о конфиденциальности с доступными именно вам DLP, access controls, audit logs и data-region controls.
- [DeepSeek — Privacy Policy](https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html) — разберите разделы об использовании данных и месте их хранения как пример hosted-сервиса; не переносите эти условия на самостоятельно размещённые веса.

### Если усиливаете gate

- [Microsoft Presidio — Analyzer](https://microsoft.github.io/presidio/analyzer/) — устройство recognizers, confidence score и расширение детектора собственными сущностями; помните, что автоматический поиск не гарантирует обнаружение всех чувствительных данных.
- [Microsoft Presidio — Text anonymization](https://microsoft.github.io/presidio/text_anonymization/) — операции replace, redact, mask, hash и encrypt; сопоставьте их с declared handling каждой категории, а не выбирайте одну операцию для всех данных.
- [OWASP — Top 10 for LLM Applications 2026](https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/) — откройте `LLM02:2026 Sensitive Information Disclosure` и свяжите input/output leakage, sanitization, least privilege, ограничения источников и прозрачность retention с поверхностями данных из инвентаризации урока.

### Если строите governance и правовую проверку

- [NIST — Privacy Framework](https://www.nist.gov/privacy-framework) — используйте Privacy Framework 1.1 Initial Public Draft как черновую карту функций и рисков, а не как финальный стандарт или готовый юридический ответ.
- [European Commission — international data transfers](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/obligations/what-rules-apply-if-my-organisation-transfers-data-outside-eu_en) — разберите adequacy decisions, safeguards и derogations: страна хранения сама по себе не даёт автоматического `allow` или `block`, поэтому спорный случай передавайте legal/privacy owner.

---
**Часы:** ~3 · **DoD:** 12 behavioral checks зелёные; один rollout-scoped data inventory
сопоставлен с проверенным профилем канала; `block`/`escalate` не возвращают payload; safe
event не содержит raw values; data-handling record фиксирует минимизацию, решения,
retention, region, доступы, owners и три воспроизводимых сценария. ✅ **Урок готов**
