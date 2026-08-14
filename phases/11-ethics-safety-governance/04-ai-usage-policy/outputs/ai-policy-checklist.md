# Артефакт: AI usage policy draft `v0.1` и чек-лист приёмки

Заполняемый артефакт урока 11.4. Он превращает решения 11.1–11.3 в проверяемые правила для одного AI-rollout и готовит security-handoff в 11.5.

Это учебный черновик командной policy, а не юридическое заключение, сертификат соответствия или автоматически утверждённая корпоративная политика. Не ставь фиктивные approvals. Не копируй сюда PII, секреты, закрытые документы и полные model inputs/outputs: используй безопасные IDs и ссылки на разрешённые evidence records.

## 1. Паспорт и статус документа

| Поле | Значение |
|---|---|
| Название policy | `<...>` |
| Policy ID | `<...>` |
| Version | `0.1` |
| Status | `draft` |
| Владелец документа | `<named role>` |
| Approver(s), если реально назначены | `<named roles / not assigned>` |
| Дата подготовки | `YYYY-MM-DD` |
| Предполагаемая effective date | `<YYYY-MM-DD / not approved>` |
| Дата планового review | `YYYY-MM-DD` |
| Канал публикации утверждённой версии | `<...>` |
| Change log | `<что изменилось и почему>` |

Статус `draft` не разрешает production rollout сам по себе. Если approver не назначен или approval не получен, так и запиши.

## 2. Scope, out of scope и условия нового review

| Поле | Значение |
|---|---|
| Feature / use case | `<...>` |
| Task class | `<...>` |
| Rollout segment / rollout ID | `<...>` |
| Intended purpose | `<...>` |
| Пользователи / operators | `<...>` |
| Affected parties | `<...>` |
| Страны / регионы | `<...>` |
| Одобренные продукты, channels и modes | `<...>` |
| Уровень автономии и роль человека | `<...>` |
| In scope | `<...>` |
| Out of scope | `<...>` |

Изменения, которые требуют нового assessment и review policy:

- [ ] новая страна или affected population;
- [ ] новая модель, provider, product, endpoint или mode;
- [ ] новый data class, source или exporter;
- [ ] новый tool либо более высокий уровень автономии;
- [ ] изменение decision unit или downstream effect;
- [ ] провал обязательного control;
- [ ] incident, complaint или appeal;
- [ ] изменение договора, корпоративного требования или применимого права;
- [ ] другое: `<...>`.

## 3. Входные records и открытые вопросы

| Source ID | Record / requirement | Version / date | Какое решение передано | Status (`approved / draft / unknown`) | Gap / owner / срок |
|---|---|---|---|---|---|
| `<D-...>` | Data-handling record 11.1 | `<...>` | `<...>` | `<...>` | `<...>` |
| `<F-...>` | Fact-check control/applicability record 11.2 | `<...>` | `<...>` | `<...>` | `<...>` |
| `<R-...>` | Rollout risk assessment 11.3 | `<...>` | `<...>` | `<...>` | `<...>` |
| `<ORG-...>` | Корпоративное требование | `<...>` | `<...>` | `<...>` | `<...>` |
| `<EXT-...>` | Внешний официальный источник | `<...>` | `<...>` | `<...>` | `<...>` |

Правило: `unknown` не превращается в policy permission. Для существенного gap укажи named owner, срок и то, что запрещено до ответа.

## 4. Applicability map

Не каждый use case требует одинаковых разделов. `not_applicable` требует обоснования; `unknown` — owner, срок и временное ограничение.

| Policy area | Status (`applicable / not_applicable / unknown`) | Почему | Source / evidence | Owner следующего шага | Ограничение до решения |
|---|---|---|---|---|---|
| Approved uses / prohibited uses | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Data classes, channels, retention | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Claims, source quality, release | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Human oversight / significant decisions | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Fairness / affected-party impact | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Content / IP / provenance | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Regulated / commercial obligations | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Monitoring, incident, complaint, appeal | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Security / prompt injection / tool access | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Change management / decommissioning | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

## 5. Словарь решений и precedence

Определи значения для этой policy:

| Decision | Что означает | Кто может назначить | Required evidence |
|---|---|---|---|
| `allow` | `<...>` | `<...>` | `<...>` |
| `allow_with_controls` | `<...>` | `<...>` | `<...>` |
| `escalate` | `<...>` | `<...>` | `<...>` |
| `block` | `<...>` | `<...>` | `<...>` |

Сохрани исходные решения gates и их перевод в общий route:

| Source gate | Локальный label | Итоговый route policy | Почему более строгий применимый gate не перекрыт |
|---|---|---|---|
| 11.1 · data/channel | `<allow_redacted / block / escalate>` | `<...>` | `<...>` |
| 11.2 · claims/evidence | `<publish / review / block / not_applicable>` | `<...>` | `<...>` |
| 11.3 · risk assessment | `<allow / allow_with_controls / escalate / block>` | `<...>` | `<...>` |
| 11.5 · effect gate, после проверки | `<allow / approval_required / block / open>` | `<...>` | `<...>` |

Локальный `allow` или `publish` не отменяет `block`, обязательную approval либо
существенный `unknown` другого применимого gate. `Not_applicable` требует основания и
trigger пересмотра.

Правила пересечения clauses:

1. Явный запрет для применимого scope: `<имеет / не имеет приоритет + точное правило>`.
2. Условия, при которых общий `allow` не применяется: `<...>`.
3. Разрешение конфликта двух clauses: `<escalate к роли ...>`.
4. Поведение при отсутствующем evidence: `<...>`.
5. Поведение после expiry exception: `<...>`.

## 6. Индекс policy clauses

Создай clauses для существенных решений 11.1 и обязательных controls/decisions 11.3.
Для 11.2 создай claim-clause только при `applicable`; при `not_applicable` сохрани
причину и trigger пересмотра в applicability map. Если вход не породил clause, сохрани
причину. Количество определяется реальными decisions, а не требованием заполнить все
области.

| Clause ID | Area | Source IDs | Короткое правило | Decision | Owner | Status |
|---|---|---|---|---|---|---|
| `<POL-DATA-01>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<draft / approved / retired>` |
| `<POL-CLAIM-01>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| `<POL-RISK-01>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| `<POL-RISK-02>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

### Полная запись clause — скопируй для каждого существенного правила

- **Clause ID:** `<...>`
- **Название:** `<...>`
- **Source decision / risk / control IDs:** `<...>`
- **Policy area:** `<...>`
- **Scope:** `<use case, role, country, data, channel, action>`
- **Out of scope:** `<...>`
- **Trigger:** `<наблюдаемое условие или поле record>`
- **Normative statement:** `<MUST / MUST NOT / MAY + точное действие>`
- **Decision route:** `<allow / allow_with_controls / escalate / block>`
- **Required controls и их status:** `<control ID + verified/planned/failed>`
- **Operator action:** `<что делает человек или система>`
- **Owner:** `<роль, обеспечивающая выполнение>`
- **Reviewer:** `<кто проверяет evidence>`
- **Approver / risk acceptor:** `<кто вправе принять решение>`
- **Escalation target и SLA:** `<роль + срок>`
- **Required evidence:** `<safe record IDs, versions, statuses, timestamps>`
- **Evidence location / retention:** `<разрешённое хранилище + срок>`
- **Exception:** `<not allowed / отдельный EX-ID>`
- **Review trigger:** `<изменение scope, incident, control failure, date, другое>`
- **Следствие при нарушении:** `<pause / block / incident / rollback / другое>`

Проверка качества clause:

- [ ] Source действительно поддерживает MUST/MUST NOT/MAY.
- [ ] Scope и trigger можно определить без догадки.
- [ ] Decision следует из условия, а не из общего впечатления.
- [ ] `planned` control не выдан за `verified`.
- [ ] У named roles есть реальные полномочия.
- [ ] Evidence достаточно для повторного review и оно безопасно.
- [ ] Exception не расширяет правило бессрочно.
- [ ] Другой reviewer применяет clause без чтения учебного текста.

## 7. Decision rights

| Role | За что отвечает | Какие решения может принять | Чего не может одобрить | Required evidence | SLA / backup |
|---|---|---|---|---|---|
| Operator | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Product owner | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Data / Privacy owner | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Responsible AI / Risk owner | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Security owner | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Content / Legal owner | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Incident owner | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

Если роли в организации называются иначе, используй реальные названия. Модель, сервис или «команда вообще» не являются decision authority.

## 8. Exception record

Заполняй только для clause, который допускает exception.

| Поле | Значение |
|---|---|
| Exception ID | `<EX-...>` |
| Clause ID | `<...>` |
| Запрошенное отступление | `<...>` |
| Business reason | `<...>` |
| Scope и rollout segment | `<...>` |
| Затронутые parties / возможный harm | `<...>` |
| Compensating controls | `<...>` |
| Required evidence | `<...>` |
| Owner | `<...>` |
| Approver с нужным полномочием | `<...>` |
| Decision | `<approve / reject / escalate>` |
| Start / expiry | `<YYYY-MM-DD / YYYY-MM-DD>` |
| Monitoring | `<...>` |
| Условие немедленной отмены | `<...>` |
| Что происходит после expiry | `<...>` |

## 9. Lifecycle policy

Опиши минимальный workflow. Ссылка на отдельную procedure допустима, если она реально существует и версионируется.

| Stage | Gate / обязательное действие | Owner | Evidence | Failure action |
|---|---|---|---|---|
| Intake нового use case | `<...>` | `<...>` | `<...>` | `<...>` |
| Risk / data / source assessment | `<...>` | `<...>` | `<...>` | `<...>` |
| Approval до rollout | `<...>` | `<...>` | `<...>` | `<...>` |
| Ограниченный rollout | `<...>` | `<...>` | `<...>` | `<...>` |
| Monitoring и complaints | `<...>` | `<...>` | `<...>` | `<...>` |
| Incident / rollback | `<...>` | `<...>` | `<...>` | `<...>` |
| Change review | `<...>` | `<...>` | `<...>` | `<...>` |
| Decommissioning / deletion | `<...>` | `<...>` | `<...>` | `<...>` |

## 10. Scenario tests

Используй синтетические входы. До обсуждения с reviewer запиши expected decision.

| Test ID | Сценарий и существенные факты | Applicable clause IDs | Expected decision | Required evidence | Reviewer decision / reason | Совпало |
|---|---|---|---|---|---|---|
| `<T-ALLOW>` | обычный разрешённый кейс | `<...>` | `allow` | `<...>` | `<...>` | `<yes/no>` |
| `<T-CONTROL>` | продолжение только с controls | `<...>` | `allow_with_controls` | `<...>` | `<...>` | `<...>` |
| `<T-UNKNOWN>` | существенная неизвестность | `<...>` | `escalate` | `<...>` | `<...>` | `<...>` |
| `<T-BLOCK>` | запрет или провал control | `<...>` | `block` | `<...>` | `<...>` | `<...>` |
| `<T-EXCEPTION>` | exception просит неавторизованная роль или оно истекло | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| `<T-SCOPE>` | новая страна / модель / tool / autonomy | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

### Adversarial review и повторная попытка

- Adversarial test ID: `<...>`.
- Результат первого review: `<reviewers разошлись / одинаковое решение>`.
- Найденная причина, если есть: `<scope / trigger / precedence / authority / evidence / другое>`.
- Изменённый clause ID и version либо причина, почему изменение не нужно: `<...>`.
- Результат повторного scenario test / evidence согласованности: `<...>`.

## 11. Security-handoff в 11.5

В `v0.1` не объявляй непроверенный security-control работающим.

| Поверхность | Что уже известно | Требование policy | Текущий status | Ограничение до 11.5 | Owner | Evidence, которое должен дать 11.5 |
|---|---|---|---|---|---|---|
| Untrusted web / email / RAG / tool-result sources | `<...>` | `<...>` | `<open / planned / verified>` | `<...>` | `<...>` | `<source provenance + adversarial evidence>` |
| Capability / permission / exact object | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<deny-before-effect evidence>` |
| High-impact / irreversible actions | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |
| Data class / external output / renderer / destination | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<egress and destination evidence>` |
| Adversarial tests / monitoring | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` | `<...>` |

План обновления до `v1.0` после 11.5: `<какие clauses и records изменятся, кто review/approve>`.

## 12. Коммуникация, обучение и обратная связь

- Кому policy должна быть сообщена: `<roles / teams>`.
- Как человек узнаёт актуальную version: `<...>`.
- Где проходит обучение operators/reviewers: `<...>`.
- Куда сообщить incident или near miss: `<...>`.
- Как affected party подаёт complaint/appeal, если применимо: `<...>`.
- Как feedback превращается в review clause или новый scenario test: `<...>`.

## 13. Итоговый статус

- Policy version: `<...>`.
- Scenario tests: `<passed N / total N>`.
- Открытые gaps: `<...>`.
- Residual risks, переданные на принятие: `<...>`.
- Security handoff: `<complete / incomplete>`.
- Decision: `<draft_for_review / revise / reject>`.
- Decision owner: `<...>`.
- Обоснование: `<...>`.
- Следующее действие и срок: `<...>`.

## Рубрика приёмки

- [ ] Policy ограничена понятным scope и не выдаётся за автоматически утверждённую корпоративную норму.
- [ ] Версии records 11.1–11.3 и открытые gaps трассируются.
- [ ] Applicability допускает обоснованное `not_applicable` и управляемое `unknown`.
- [ ] Существенные decisions 11.1 и обязательные controls/decisions 11.3 перенесены либо для отсутствующего clause записана причина; решение 11.2 представлено применимым clause или обоснованным `not_applicable` с trigger пересмотра.
- [ ] Каждый существенный clause содержит source, scope, trigger, MUST/MUST NOT/MAY, decision route, authority, evidence, exception и review trigger.
- [ ] Роли owner, reviewer, approver/risk acceptor и operator не смешаны.
- [ ] Неизвестность, отсутствующий authority и конфликт clauses ведут к безопасному route.
- [ ] Exception ограничено scope и сроком, содержит compensating controls и не отменяет правило навсегда.
- [ ] Минимум шесть scenario tests покрывают четыре decisions, invalid exception и изменение scope.
- [ ] Adversarial-сценарий проверен; найденная неоднозначность исправлена и перепроверена либо сохранено evidence одинакового решения без искусственного дефекта.
- [ ] Evidence минимизировано и хранится по data-handling rules 11.1.
- [ ] Security-gap не скрыт: до 11.5 заданы ограничения, owner и ожидаемое evidence.
- [ ] Другой человек может применить policy и объяснить решение без чтения урока.

Если применимый пункт не выполнен, policy draft не готов к предметному review.
