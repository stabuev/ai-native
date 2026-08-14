# Урок 11.4 · Корпоративные политики ИИ

**Фаза 11 — Этика, безопасность, governance** · **Результат фазы:** для одного AI-rollout собрать связанный governance/evidence bundle и передать в Capstone честный статус policy вместе с открытыми ограничениями.

**Результат урока:** из одобренных решений и открытых вопросов 11.1–11.3 собрать для одного AI-rollout проверяемый черновик командной AI usage policy `v0.1`: превратить существенные controls в правила со scope, trigger, действием, полномочием, evidence, исключением и пересмотром; прогнать правила на пограничных сценариях и честно передать незакрытый security-контур в 11.5.

**Опоры:** data-handling record 11.1 задаёт решения по данным и каналам; fact-check
control/applicability record 11.2 — правила выпуска claims либо обоснованное
`not_applicable`; rollout risk assessment 11.3 — risks, controls, owners, exceptions и
review cadence. **Следующий шаг:** в 11.5 требования к недоверенному контенту и действиям
агента получат технические controls; после их проверки policy можно повысить с `v0.1`
до `v1.0`.

> **MOTTO.** Политика становится рабочей не тогда, когда у неё есть заголовки, а когда два человека одинаково решают один и тот же пограничный кейс.

## Почему risk register ещё не является политикой

В 11.3 команда разобрала один rollout `support-copilot-eu-r1` и получила несколько разных решений:

- реальные обращения можно обрабатывать только через одобренный канал и по правилам data-handling record;
- противоречащую утверждённому источнику гарантию «ответим за 24 часа» нельзя выпускать;
- источник без подтверждённого permission нужно исключить из retrieval corpus;
- расширять rollout нельзя, пока fairness-eval и review flow не проверены;
- residual risk принимает только полномочный owner.

Для assessment этого достаточно: у каждого риска есть evidence, control и владелец. Но другой команде всё ещё непонятно:

- к каким продуктам, странам и сотрудникам относится решение;
- что именно происходит при срабатывании условия — `allow`, ограниченное продолжение, пауза или запрет;
- кто может одобрить исключение и может ли вообще;
- какое evidence доказывает соблюдение;
- когда старое решение перестаёт действовать.

Если просто скопировать risk register в корпоративный документ, получится архив анализа, а не правило работы. Если сократить всё до «используйте ИИ ответственно», каждый снова примет решение по-своему.

Нужна **AI usage policy** — версионируемый набор организационных правил, который связывает допустимое использование ИИ с конкретными условиями, полномочиями, доказательствами и действиями. Учебный результат этого урока — не юридически утверждённая политика всей компании, а пригодный к предметному review **черновик политики команды**.

## Политика, стандарт, процедура и control — не одно и то же

Эти слова часто смешивают, поэтому сначала разделим их обычным примером.

| Слой | На какой вопрос отвечает | Пример |
|---|---|---|
| Policy | Что организация требует или запрещает и кто вправе решить иначе? | «Клиентские claims со статусом `contradicted` не выпускаются» |
| Standard | Какой единый минимальный уровень считается приемлемым? | «Каждый claim хранит source ID, version и status» |
| Procedure | Кто и в какой последовательности выполняет работу? | «Reviewer открывает report, сверяет evidence и меняет release decision» |
| Technical control | Как система предотвращает, обнаруживает или фиксирует нарушение? | Claim–evidence gate возвращает `block` и пишет safe event |

Политика не должна переписывать реализацию каждого control. Она должна сослаться на проверяемый стандарт или процедуру и определить обязательность, scope и полномочия.

Например, фраза «фактчекайте важное» слаба: неизвестно, что считать важным и что делать при провале. Правило «для customer-facing claims класса `high impact` gate 11.2 обязан вернуть `supported`; `contradicted` блокируется, `insufficient_evidence` передаётся Support policy owner» уже можно одинаково применить и проверить.

## Центральная модель: от решения к policy clause

**Policy clause** — одно самостоятельное правило политики. Оно не обязано занимать отдельный раздел документа, но должно отвечать на восемь вопросов:

```text
source decision
→ scope
→ trigger
→ normative statement
→ decision route
→ authority
→ evidence
→ exception + review
```

### 1. Source decision — откуда взялось правило

Каждое существенное правило должно иметь источник: data decision 11.1, release policy 11.2, risk/control 11.3, корпоративное требование или применимый внешний источник. Это не значит, что policy нужно завалить ссылками. Source ID нужен для трассировки: если исходное решение изменится, команда найдёт зависимые clauses.

Если у правила нет источника и владелец не может объяснить причину, перед нами либо пожелание, либо неизвестное требование. Его нельзя молча выдавать за утверждённую обязанность.

### 2. Scope — для кого и чего действует правило

Scope называет границу: use case, task class, rollout segment, роль пользователя, страну, канал, тип данных или действие. «Во всех случаях» — тоже scope, но его нужно обосновать.

Пример:

```text
плохо:  Все ответы AI нужно проверять.
лучше:  Customer-facing ответы support-copilot в EU, содержащие high-impact claims,
        проходят claim–evidence gate 11.2 до отправки.
```

Во второй версии понятно, к чему применить правило. Она не обещает, что такой же процесс уже согласован для внутреннего черновика, другой страны или другого продукта.

### 3. Trigger — когда правило срабатывает

Trigger — наблюдаемое условие: класс данных выше лимита канала, `contradicted` claim, новый источник без permission, изменение страны, попытка вызвать write-tool, истёкший срок исключения.

«Когда риск высокий» недостаточно, если люди по-разному назначают уровень. Сильный trigger ссылается на поле или решение существующего record:

```text
claim.status == contradicted
source.permission == unknown
rollout.country not in approved_scope
control.status != verified
```

Запись не обязана быть кодом. Важно, чтобы reviewer мог определить истинность условия по evidence, а не по настроению.

### 4. Normative statement — что обязательно

Используй три типа формулировок:

- **MUST / обязан** — действие необходимо;
- **MUST NOT / запрещено** — действие нельзя выполнять;
- **MAY / разрешено** — действие допустимо только в названных условиях.

Слова «желательно», «старайтесь», «по возможности» могут быть советом, но не исполняемым правилом. Если действие действительно необязательно, так и запиши: кто выбирает и по какому критерию.

### 5. Decision route — что происходит с кейсом

Сохраняем общий словарь 11.3:

| Decision | Смысл в policy |
|---|---|
| `allow` | правило выполнено, кейс продолжается в утверждённом scope |
| `allow_with_controls` | продолжение допустимо только при перечисленных controls и evidence |
| `escalate` | решения или evidence недостаточно; действие ставится на паузу и уходит named owner |
| `block` | действие запрещено либо обязательный control провален |

Политика не должна превращать любую неизвестность в `allow`. И `human review` сам по себе не является пятым решением: reviewer должен иметь контекст, полномочие, срок и возможность остановить действие.

### 6. Authority — кто вправе принять решение

**Decision authority** — роль, которой организация явно дала право принять определённый residual risk, одобрить use case или выдать исключение. Это не обязательно руководитель самого высокого уровня и не любой участник проекта.

Разделяй роли:

- **owner** обеспечивает выполнение правила;
- **reviewer** проверяет evidence;
- **approver / risk acceptor** вправе принять решение;
- **operator** исполняет действие в процессе;
- **affected party** может иметь право на объяснение, жалобу или оспаривание.

Модель не может быть owner или approver. Формулировка «AI решил разрешить» скрывает человеческое полномочие, а не автоматизирует его.

### 7. Evidence — чем доказать соблюдение

Evidence — не обещание «мы проверили», а безопасная ссылка на конкретный record:

- policy version и clause ID;
- decision/event ID;
- версия channel profile, source registry или eval;
- status обязательного control;
- reviewer и timestamp;
- решение по exception.

Policy хранит, **какое evidence требуется**. Полные claims, PII и закрытые документы остаются в разрешённых хранилищах по 11.1; в policy и safe events идут идентификаторы и минимизированные статусы.

### 8. Exception и review — как правило меняется, не растворяясь

**Exception** — ограниченное отступление от правила, которое одобрил названный authority. У него должны быть scope, причина, compensating controls, owner, срок действия и условие немедленной отмены.

**Compensating control** — временная дополнительная мера, которая снижает риск, пока
обычный control нельзя выполнить полностью. Она не делает запрещённое действие
автоматически допустимым: authority всё равно должен решить, разрешает ли policy такое
exception.

```text
не exception: «руководитель сказал, что один раз можно»
exception:     EX-07, только pilot segment, до 2026-09-01,
               approver = Privacy owner, redaction + daily audit,
               автоматическая отмена при privacy incident
```

Некоторые запреты могут вообще не иметь exception. Это тоже нужно записать явно. Бессрочное исключение без нового risk decision фактически переписывает policy в обход review.

Review trigger отвечает на другой вопрос: когда нужно пересмотреть само правило. Типичные triggers — новая страна, модель, источник, инструмент, тип данных, уровень автономии, инцидент, изменение внешнего требования или провал control.

## Как разрешать пересечения правил

Один кейс почти всегда затрагивает несколько clauses: data, claims, fairness, content/IP и human oversight. Поэтому policy должна задать precedence — порядок разрешения конфликтов.

Для учебного черновика используй безопасную базу:

1. Явный запрет для применимого scope не отменяется общим разрешением.
2. Более конкретное правило не расширяет разрешение за пределами своего scope.
3. `allow` допустим, только если выполнены **все** применимые обязательные clauses.
4. Если clauses противоречат друг другу или authority не определён, итог — `escalate`, а не удобный выбор.
5. Exception действует только в своём scope и до expiry; после этого применяется исходное правило.

Это не универсальная юридическая иерархия. Это заранее записанный decision contract учебной policy, который не даёт сотруднику выбирать самое мягкое правило.

## Пошаговый разбор: policy для `support-copilot-eu-r1`

Сначала соберём не весь корпоративный handbook, а policy slice для знакомого rollout. **Policy slice** — часть общей политики, достаточная для одного ограниченного use case. Она показывает механизм без притворства, что студент единолично утвердил правила всей компании.

### Шаг 1. Фиксируем статус и границу

```text
Document: Support AI usage policy
Version: 0.1
Status: draft — не разрешает production use сам по себе
Scope: support-copilot-eu-r1, EU, один язык, 10% обращений
Out of scope: новые страны, автоматическая отправка, решения без оператора
Owners: Support policy owner + Product owner
Inputs: records 11.1, 11.2, 11.3
```

Статус `draft` важен. Красиво заполненный учебный файл не получает юридической силы и полномочий только из-за полноты.

### Шаг 2. Берём handoff, а не придумываем правила заново

| Source | Решение, которое должно стать правилом |
|---|---|
| Data record 11.1 | канал должен быть одобрен для declared class; неизвестный channel profile даёт паузу |
| Fact-check record 11.2 | `contradicted` customer-facing claim блокируется; для `insufficient_evidence` нужен review |
| `R-F1` 11.3 | rollout нельзя расширять, пока fairness-eval и review flow не проверены |
| `R-IP1` 11.3 | источник без permission исключается из corpus |
| `R-L1` 11.3 | гарантия «ответ за 24 часа» не выпускается; используется approved wording |

Мы не повышаем `planned` control до `verified` и не превращаем `unknown` в удобное разрешение.

### Шаг 3. Компилируем один handoff в полный clause

Возьмём `R-L1`.

**Слабая формулировка:** «Не обещайте клиенту лишнего».

Она не задаёт trigger, owner и evidence. Два оператора могут решить противоположно.

**Проверяемая формулировка `POL-CLAIM-01`:**

- **Source:** `R-L1`, fact-check release policy 11.2.
- **Scope:** customer-facing drafts `support-copilot-eu-r1`.
- **Trigger:** любой существенный claim имеет status `contradicted`.
- **Statement:** такой draft **MUST NOT** быть отправлен клиенту.
- **Decision:** `block`; после замены на approved wording — новый прогон gate.
- **Owner / escalation:** Support policy owner; SLA `<...>`.
- **Required evidence:** fact-check report ID, source version, status каждого существенного claim, ID повторного прогона.
- **Exception:** отсутствует; изменить approved wording может только named policy owner через новую версию источника.
- **Review trigger:** изменение SLA, approved wording, источника или release policy.

Теперь правило можно применить без чтения всего урока и проверить после инцидента.

### Шаг 4. Собираем минимальный набор clauses

| ID | Trigger | Обязательное действие | Decision | Authority / evidence |
|---|---|---|---|---|
| `POL-DATA-01` | declared class выше лимита канала либо channel profile неизвестен | payload не пересылается через network boundary; кейс уходит data owner | `block` или `escalate` | data owner; data decision ID + channel profile version |
| `POL-CLAIM-01` | customer-facing claim = `contradicted` | отправка запрещена; approved wording и повторный gate обязательны | `block` | Support policy owner; fact-check report + rerun ID |
| `POL-CLAIM-02` | high-impact claim = `insufficient_evidence` | автоматическая отправка запрещена; нужен предметный review | `escalate` | named reviewer; source/evidence IDs + review decision |
| `POL-FAIR-01` | fairness control не `verified` либо scope расширяется | rollout остаётся в утверждённом segment; расширение ставится на паузу | `allow_with_controls` / `escalate` | Product + Responsible AI; eval version + control status |
| `POL-IP-01` | permission/provenance источника = `unknown` | source исключается из corpus до решения content owner | `allow_with_controls` | Content owner; source registry version + approval |

Таблица — индекс. В реальной policy каждый существенный clause получает полную запись: scope, exception, review trigger и ограничения evidence.

### Как свести локальные решения фазы

У каждого gate свой словарь, потому что он отвечает на свой вопрос. Не переименовывай
локальные результаты только ради одинаковых labels; своди их в общий маршрут policy.

| Gate | Локальное решение | Что передаётся в общий route |
|---|---|---|
| 11.1 · данные и канал | `allow_redacted / block / escalate` | можно ли сформировать outbound payload и при каких преобразованиях |
| 11.2 · claims и evidence | `publish / review / block / not_applicable` | можно ли выпустить фактические claims; если control неприменим — почему и когда пересмотреть |
| 11.3 · risk assessment | `allow / allow_with_controls / escalate / block` | допустим ли rollout после inherent/residual risk и обязательных controls |
| 11.5 · proposed effect | `allow / approval_required / block` | может ли конкретное действие пересечь effect boundary |

Policy 11.4 компилирует применимые решения в итоговый route
`allow / allow_with_controls / escalate / block`. Локальный `allow` или `publish` не
перекрывает более строгое решение другого применимого gate: `block` остаётся `block`,
незакрытая обязательная approval ведёт в `escalate` или `block`, а `unknown` не становится
разрешением. В record сохраняй и исходный label, и итоговый route — так решение можно
восстановить без потери смысла.

### Шаг 5. Оставляем честный security-handoff

Policy уже может требовать, чтобы недоверенный внешний контент не управлял инструментами, а опасные действия имели ограниченные права и approval. Но 11.4 ещё не доказывает, какие prompt-injection controls работают.

Поэтому в `v0.1` записываем:

```text
SEC-OPEN-01
status: open control
до проверки 11.5: capability, exact object, data class и destination ограничены;
no autonomous external effect; новый untrusted source, capability или output channel
→ escalate Security owner
```

Read-only само по себе не считается безопасным: чтение может раскрыть модели защищённый объект, а renderer или финальный ответ — вывести данные наружу. Это лучше фиктивного «security выполнена». В 11.5 студент построит attack path, проверит effect boundaries и только затем обновит clause и evidence в `v1.0`.

## Проверка policy сценариями

Наличие разделов ничего не доказывает. Policy тестируют как decision contract: дают ей конкретный кейс, называют применимые clauses и проверяют, воспроизводится ли ожидаемое решение.

До чтения ответов попробуй сам определить route.

| Сценарий | Применимые clauses | Ожидаемое решение | Почему |
|---|---|---|---|
| Публичный approved source, нет PII, все существенные claims `supported`, operator подтверждает отправку | `POL-DATA-01`, `POL-CLAIM-*` | `allow` | Все применимые обязательные rules выполнены |
| Реальное обращение содержит класс данных выше лимита выбранного канала | `POL-DATA-01` | `block` | Само отсутствие слова PII ничего не меняет: решают declared class и channel profile |
| Claim о гарантии 24 часов имеет status `contradicted` | `POL-CLAIM-01` | `block` | Нужны approved wording и повторный gate |
| Permission одного retrieval-source неизвестен, но источник можно исключить без остановки процесса | `POL-IP-01` | `allow_with_controls` | Продолжение возможно без спорного source; исключение и provenance проверяются |
| Product хочет расширить pilot на новую страну до готового fairness-eval | `POL-FAIR-01` + scope rule | `escalate` | Изменились scope и применимость требований; текущий `allow` не переносится |
| Team lead просит «разовое исключение», но не назван policy как approver | exception rule | `block` до решения authority | Должность сама по себе не создаёт полномочие |
| RAG получает новый внешний источник, а prompt-injection control ещё открыт | `SEC-OPEN-01` | `escalate` | 11.4 не выдаёт непроверенный security-control за работающий |

Сильный scenario test хранит входные факты, clause IDs, evidence, decision и обоснование. Если два reviewer получили разные решения, policy пока неоднозначна: нужно уточнить clause и повторить тест, а не усреднить ответы.

## Практика: собери policy draft `v0.1`

Возьми rollout из 11.3 или синтетический `support-copilot-eu-r1`. Не копируй в policy реальные payloads, PII, секреты и закрытые документы: используй безопасные IDs и записи, разрешённые 11.1.

Курс клонировать не нужно. Создай
`ai-native-work/course-work/phase-11/11.4-ai-policy/` и скопируй туда шаблон
[`outputs/ai-policy-checklist.md`](../outputs/ai-policy-checklist.md) под именем
`ai-usage-policy-v0.1.md`. Дальше редактируй личную копию.

1. **Запиши паспорт документа:** название, version, status, scope, out of scope, jurisdictions, owner, approver и review date.
2. **Свяжи входы:** версии records 11.1–11.3 и список нерешённых вопросов. Отсутствующий record пометь как gap, а не придумай.
3. **Сделай applicability map:** какие области нужны именно этому use case — data, claims, human oversight, fairness, content/IP, regulated use, monitoring, incidents, security. Для неприменимой области запиши обоснованное `not_applicable`; для неизвестной — owner, срок и ограничение.
4. **Выбери существенные handoffs:** решения из 11.1, decision/applicability из 11.2 и все обязательные controls/decisions из 11.3. Для 11.2 = `not_applicable` перенеси причину и trigger пересмотра, но не создавай декоративный claim-clause. Если применимый вход не породил clause, сохрани причину в applicability map. Не копируй каждое наблюдение.
5. **Создай policy clauses:** у каждого должны быть source, scope, trigger, MUST/MUST NOT/MAY, decision route, owner/authority, required evidence, exception rule и review trigger.
6. **Задай decision rights:** кто исполняет, проверяет, одобряет use case, принимает residual risk, управляет incident и выдаёт допустимое exception.
7. **Запиши precedence:** что происходит при пересечении запрета и разрешения, конфликте clauses и истечении exception.
8. **Оставь security-handoff в 11.5:** назови untrusted sources, tools, high-impact actions, output channels, текущие ограничения и evidence, которого пока не хватает.
9. **Проведи минимум шесть scenario tests:** обычный `allow`, `allow_with_controls`, неизвестность с `escalate`, явный `block`, неавторизованное exception и изменение scope. Укажи применимые clause IDs.
10. **Попытайся сломать черновик и повтори review:** дай policy adversarial-сценарий — специально неудобный пограничный кейс. Если нашлась неоднозначность, исправь clause и повтори test. Если решения совпали, сохрани сам сценарий и evidence согласованности; не выдумывай дефект ради чек-листа.
11. **Зафиксируй статус:** учебный draft остаётся `draft`, пока named owners его не согласовали. Не ставь фиктивные подписи.

Заполняемый шаблон и рубрика находятся в [`outputs/ai-policy-checklist.md`](../outputs/ai-policy-checklist.md).

## Как использовать ИИ: 4D

### Delegation — что можно и нельзя поручить

ИИ полезен как редактор и **adversarial reviewer** — критик, который специально ищет
обход, конфликт или неоднозначный пограничный кейс:

- извлечь из handoff-таблиц кандидатов в policy clauses;
- привести формулировки к единому формату;
- сгенерировать синтетические пограничные сценарии;
- найти слова без наблюдаемого trigger: «разумно», «по возможности», «при необходимости»;
- сравнить две версии policy и перечислить изменившиеся decisions.

Не делегируй модели полномочие утверждать policy, определять применимость закона, принимать residual risk, придумывать owner или объявлять control `verified`.

### Description — какой контекст передать

Одной команды «напиши AI policy» недостаточно. Передай:

- точный scope и out of scope;
- версии records 11.1–11.3;
- разрешённые decision labels;
- реальные роли и их полномочия;
- обязательный формат clause;
- правило сохранять `unknown`;
- запрет выдумывать approvals, внешние требования и evidence;
- требование возвращать gaps отдельно от черновика.

Минимальный запрос может звучать так:

```text
По приложенным handoff records предложи clauses для policy draft.
Для каждого верни source ID, scope, trigger, MUST/MUST NOT/MAY,
decision, owner/approver, evidence, exception и review trigger.
Не меняй unknown на allow, не назначай людям полномочия и не делай
юридических выводов. Все пробелы верни как OPEN с вопросом и owner.
```

### Discernment — как отличить полезный черновик от правдоподобного

Проверяй:

- относится ли clause к заявленному scope;
- следует ли MUST из source decision, а не из фантазии модели;
- можно ли наблюдать trigger и required evidence;
- не превратила ли модель planned control в verified;
- не назвала ли общий human review достаточной мерой;
- не выдала ли provider usage policy за внутреннюю policy организации;
- не скрывает ли красивый текст конфликт правил;
- не придуманы ли approver, SLA, jurisdiction и дата вступления нормы.

Красивый clause без authority и evidence не становится исполняемым.

### Diligence — что сделать после генерации

1. Сверить каждый clause с source record и сохранить traceability.
2. Прогнать scenario tests минимум двумя ролями: operator и reviewer/owner.
3. Передать legal/security/privacy вопросы профильным owners.
4. Версионировать policy, exceptions, approvals и review dates.
5. Сообщить изменения тем, к кому относится policy; одной публикации файла недостаточно.
6. Связать incidents, complaints и control failures с обязательным review.
7. После 11.5 добавить проверенные security controls и только затем готовить `v1.0`.

ИИ ускоряет подготовку и критику текста. Governance возникает из полномочий, доказательств, согласования и повторяемых решений.

## Как использовать NIST, ISO и требования права

Фреймворк или стандарт не заменяет reasoning над собственным use case.

- [NIST AI RMF Core](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/) описывает `Govern` как сквозную функцию на всём lifecycle: policies, roles, monitoring, inventory, incidents, third parties и review должны поддерживать `Map`, `Measure` и `Manage`. Это источник структуры мышления, а не обязательный линейный чек-лист. NIST также помечает AI RMF 1.0 как находящийся в обновлении — фиксируй версию.
- [ISO/IEC 42001:2023](https://www.iso.org/standard/42001) задаёт требования к AI management system и непрерывному улучшению через Plan–Do–Check–Act. Он помогает построить систему управления, но сам по себе не доказывает выполнение всех применимых юридических обязанностей конкретного use case.
- Для меняющегося права храни дату и точный официальный источник. По официальному [EU AI Act Service Desk](https://ai-act-service-desk.ec.europa.eu/en/ai-act/eu-ai-act-implementation-timeline), на август 2026 уже применяются основные правила и требования прозрачности; отдельные high-risk сроки указаны на 2 декабря 2027 для use cases из Annex III и 2 августа 2028 для AI, встроенного в регулируемые продукты из Annex I. Не переноси эти даты на другую юрисдикцию и не подменяй ими legal review.

Policy должна отвечать не «мы упомянули NIST/ISO/EU», а «какое правило применимо к нашему scope, кто это подтвердил, какое evidence хранится и когда вывод пересматривается».

## Частые ошибки

- **Считать список разделов политикой.** Наличие заголовка не доказывает наличие rule, owner и evidence.
- **Писать только принципы.** «Использовать ИИ честно и безопасно» не разрешает пограничный кейс.
- **Копировать risk register целиком.** Policy получает решения и controls, а не весь анализ.
- **Считать любой внутренний канал безопасным.** Решают data class и проверенный channel profile, а не слово «внутренний».
- **Разрешать всё, что явно не запрещено.** Неизвестный существенный риск должен иметь route и owner.
- **Назначать модель ответственной.** AI может предложить решение, но authority остаётся у названной роли.
- **Верить в магический human review.** Без контекста, времени, полномочия и возможности остановить действие это декоративный control.
- **Делать exception бессрочным.** Тогда исключение незаметно заменяет правило.
- **Считать provider AUP своей корпоративной policy.** AUP — acceptable use policy поставщика о допустимом использовании его сервиса; у неё и внутренней policy организации разные scope, actors и полномочия.
- **Считать стандарт автоматическим legal compliance.** Framework помогает организовать работу, но применимость требования проверяется отдельно.
- **Объявлять `v0.1` итогом Фазы 11.** До 11.5 security-handoff остаётся открытым.

## Проверка понимания

Сценарии проверяют, умеешь ли ты превратить risk decision в clause, сохранить неизвестность, определить authority, обработать конфликт и подготовить handoff в 11.5. Сначала назови применимые поля правила и только затем выбирай ответ.

{{quiz}}

## Дополнительное чтение

Все материалы факультативны: не нужно читать список целиком. Выберите один маршрут под свою задачу — или пропустите раздел. Для стандарта, закона или политики провайдера фиксируйте версию, дату обращения и свою роль: ссылка помогает проверить черновик, но не заменяет юридическую экспертизу или внутреннее согласование.

### Если нужен каркас governance и policy clauses

- [NIST AI RMF Core — Govern](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/) — сопоставьте свой черновик прежде всего с `Govern 1` (политики и процессы), `Govern 2` (роли и ответственность), `Govern 4.3` (тестирование и инциденты) и `Govern 6` (третьи стороны). Core задаёт результаты, а не готовый чек-лист; версия 1.0 находится в процессе пересмотра.
- [NIST AI RMF Playbook — Govern](https://airc.nist.gov/airmf-resources/playbook/govern/) — выберите несколько `Suggested Actions` и используйте их как вопросы к своему артефакту: определены ли scope, intended use, review, monitoring, change management и incident response. Это добровольное меню действий, а не обязательная последовательность.
- [ISO/IEC 42001:2023 — AI management systems](https://www.iso.org/standard/42001) — прочитайте открытые блоки `What is…` и описание цикла PDCA, чтобы связать policy `v0.1` с её дальнейшим внедрением, проверкой и обновлением. Полный текст стандарта платный.
- [ISO/IEC 42005:2025 — AI system impact assessment](https://www.iso.org/standard/42005) — полезен, если политика должна требовать повторяемую оценку воздействия на людей и общество на протяжении жизненного цикла. Открытая страница даёт обзор; полный стандарт платный.

### Если нужен практический образец документа

- [SANS — Artificial Intelligence Standard](https://www.sans.org/information-security-policy/artificial-intelligence-acceptable-use-standard) — скачайте DOCX или PDF и сравните его scope, роли, правила и исключения со своим черновиком. Это редактируемая отправная точка, а не универсальная политика для копирования без адаптации.
- [Microsoft — Responsible AI Standard v2](https://cdn-dynmedia-1.microsoft.com/is/content/microsoftcorp/microsoft/final/en-us/microsoft-brand/documents/Microsoft-Responsible-AI-Standard-General-Requirements.pdf) — посмотрите `Goal A1` (impact assessment), `Goal A5` (human oversight) и `Goal T2` (capabilities and limitations): они показывают связку «требование → ответственный → evidence → trigger пересмотра». Это публичный документ июня 2022 года, полезный как пример структуры, а не как актуальная политика вашей организации.

### Если закрываете GenAI- и security-gap перед уроком 11.5

- [NIST AI 600-1 — Generative AI Profile](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence) — начните с действий `GV-1.5` и `GV-1.6`: review и incident process, retention, инвентаризация, provenance, версия модели, режим доступа и human oversight. Перенесите применимые пункты в требования или в backlog, не объявляя их уже выполненными контролями.
- [Google — Secure AI Framework (SAIF)](https://saif.google/) — откройте SAIF Map с 15 рисками и соответствующими controls, чтобы найти недостающие security-clauses и подготовить handoff в 11.5. Карта помогает сформулировать требования, но сама по себе не доказывает, что контроль внедрён и проверен.

### Если сверяете внешние обязанности и ограничения провайдера

- [EU AI Act Service Desk — implementation timeline](https://ai-act-service-desk.ec.europa.eu/en/ai-act/eu-ai-act-implementation-timeline) — проверьте актуальные даты применимости до того, как записывать срок или обязанность в policy; сохраните дату обращения.
- [EU AI Act Service Desk — текст и навигация по AI Act](https://ai-act-service-desk.ec.europa.eu/en/ai-act) — используйте для проверки конкретной статьи, роли и applicability. Не переносите требование в policy, пока не установлены юрисдикция, роль организации и контекст применения.
- [Anthropic — Usage Policy](https://www.anthropic.com/legal/aup) — сравните `Universal Usage Standards`, `High-Risk Use Case Requirements` и специальные guidelines со своим vendor record. Это договорные ограничения пользователя сервисов Anthropic, а не шаблон внутренней политики.
- [EU AI Act — General-Purpose AI Code of Practice](https://digital-strategy.ec.europa.eu/en/policies/contents-code-gpai) — читайте только если организация выступает провайдером general-purpose AI model: главы посвящены transparency, copyright и, для моделей с systemic risk, safety and security. Для обычной команды-пользователя это справочный горизонт, а не базовый набор clauses.

---
**Часы:** ~4 · **DoD:** policy draft `v0.1` связан с records 11.1–11.3; существенные clauses содержат source, scope, trigger, MUST/MUST NOT/MAY, route, authority, evidence, exception и review trigger; applicability допускает обоснованное `not_applicable` и управляемое `unknown`; минимум шесть сценариев проверяют `allow / allow_with_controls / escalate / block`, конфликт и изменение scope; security-gap передан в 11.5; quiz различает исполнимое правило и правдоподобную декларацию. ✅ **Урок готов**
