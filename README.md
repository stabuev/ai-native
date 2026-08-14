# AI Native: From Scratch to Agentic Systems

[![tests](https://github.com/stabuev/ai-native/actions/workflows/tests.yml/badge.svg)](https://github.com/stabuev/ai-native/actions/workflows/tests.yml)

Технический курс по применению ИИ в работе — от понимания LLM до сборки агентов, MCP-серверов и экономной оркестрации моделей. Структурный каркас по образцу [ai-engineering-from-scratch](https://github.com/stabuev/ai-engineering-from-scratch): фазы → уроки → артефакты, цикл **Build It / Use It / Ship It**.

- **Формат:** self-paced, без видео. Материалы текстовые и кодовые.
- **Аудитория:** техническая (нужно уметь хотя бы немного программировать).
- **Объём:** 13 фаз · 59 уроков · ~250 часов.

## Конструктор урока

Build It / Use It / Ship It задаёт возможную логику, а не обязательное оглавление.
Конкретный урок использует только те блоки, практику и проверку, которые нужны его
результату; подробнее — в [`LESSON_CONTRACT.md`](LESSON_CONTRACT.md).

## Структура репозитория

```
phases/<PP>-<phase>/<LL>-<lesson>/
├── docs/ru.md обязательный материал урока
├── code/      опционально: исполняемая практика + тесты
├── outputs/   опционально: переиспользуемый артефакт
└── quiz.json  опционально: диагностический квиз
.claude/skills/lesson-author/   скилл для написания уроков в Claude Code
CLAUDE.md                       инструкции проекта для Claude Code
```

`PP` — двухзначный номер фазы, `LL` — двухзначный порядковый номер урока внутри
фазы. Например, урок 4.3 лежит в `phases/04-…/03-…`.

## Результаты обучения

По завершении программы студент способен:

- Объяснить, как устроены LLM (токены, контекст, inference), и где проходят границы доверия.
- Самостоятельно собрать ключевые механизмы с нуля: токенизатор, ретривер, agent loop, MCP-сервер, роутер моделей.
- Проектировать воспроизводимые промпты и измерять их качество.
- Строить агентов и мульти-агентные системы с памятью, планированием и guardrails.
- Подключать ИИ к данным и инструментам через MCP с контролем доступа.
- Оркестрировать модели по цене и считать стоимость/ROI автоматизации (FinOps).
- Встраивать решения в рабочие инструменты и оценивать риски, приватность и этику.

## Входные требования

- Python на уровне написания скриптов (функции, файлы, пакеты, venv).
- Базовая работа в терминале и Linux (запуск команд, переменные окружения).
- git: базовый локальный цикл `init / status / add / commit`; клонировать курс не требуется.
- Школьная математика; понимание векторов и вероятностей — плюс, но не обязательно.
- Доступ хотя бы к одному поддерживаемому агенту понадобится в Фазе 0; API-ключ опционален и настраивается там же при наличии доступа.
- Не требуется: GPU, опыт ML, знание линейной алгебры на продвинутом уровне.

## Оценивание (self-paced)

- Код-артефакты — самопроверка юнит-тестами и проверочными наборами из урока.
- Понимание — сценарная форма `/check-understanding` после ключевых фаз 1, 4 и 8:
  результат по каждому уроку, сравнение с входной формой и открытая повторная попытка.
- Каждая фаза закрывается рефлексией: сверка с результатом фазы (learning outcome).
- Финал — защита Capstone: демо процесса и метрики «до/после» (время, качество, стоимость).
- Видео в курсе нет: материалы текстовые и кодовые, акцент на самостоятельную сборку и автопроверку.

**Рубрика приёмки артефакта:** Работоспособность артефакта — 50% · Корректность результата — 25% · Чистота и документация — 15% · Самостоятельность / расширения — 10%.

## Как работать с ценами моделей

Цены, model IDs и режимы API меняются, поэтому README не является тарифным справочником.
Для рабочей сметы зафиксируй rate card точной комбинации provider + model ID + mode/tier:
billable meters, валюту, официальный source и дату проверки. Урок 9.1 показывает, как
связать такую карточку с call mix процесса и получить base/upper бюджет без переноса
скидок между провайдерами.

## Дорожная карта

| Фаза | Название | Уроков | Часов | Результат фазы |
|---|---|---|---|---|
| 0 | Setup & Tooling — Настройка и инструменты | 4 | 8 | Настроить окружение, ключи и агента; осознанно выбрать модель под задачу. |
| 1 | Как работают LLM | 4 | 12 | Объяснить токены, контекст и inference; собрать токен-бюджетер; проверять, достаточно ли у ответа доказательств для использования. |
| 2 | Промпт-инжиниринг | 5 | 17 | Писать воспроизводимые промпты и измерять их качество через eval-harness. |
| 3 | Текст и документы | 5 | 20 | Строить пайплайны резюмирования и редактуры; собрать базовый RAG над своим корпусом. |
| 4 | Скиллы, память и проекты (слой персистентности) | 5 | 20 | Упаковывать способности в SKILL.md, хранить контекст в памяти и собирать рабочие проекты. |
| 5 | Данные и аналитика | 5 | 20 | Превращать бизнес-вопрос в проверяемый анализ и NL→SQL, проводить ограниченное BI-расследование и выпускать отчёт по решению quality gate. |
| 6 | Инструменты и протоколы (MCP) | 5 | 19 | Объяснить tool use изнутри и поднять собственный MCP-сервер с контролем доступа. |
| 7 | Agent Engineering | 6 | 39 | Собрать и доказательно проверить ограниченного агента: loop, состояние, применимый HITL, диагностика и offline release gate. |
| 8 | Мульти-агенты и оркестрация | 4 | 18 | Построить мульти-агентный процесс с оркестратором и передачей контекста. |
| 9 | Экономика и оркестрация моделей (FinOps) | 4 | 14 | Спроектировать маршрутизацию моделей и посчитать бюджет «до/после». |
| 10 | Production и интеграция | 4 | 16 | Встроить ИИ в рабочий инструмент с мониторингом токенов и стоимости. |
| 11 | Этика, безопасность, governance | 5 | 17 | Собрать связанный governance/evidence bundle одного AI-rollout и передать в Capstone честный статус policy с открытыми ограничениями. |
| 12 | Capstone — финальный проект | 3 | 30 | Автоматизировать реальный процесс end-to-end и защитить решение с метриками эффекта. |

---

# Программа по фазам

## Фаза 0. Setup & Tooling — Настройка и инструменты

> _Сначала рабочее место, потом работа._

**Цель.** Поднять окружение, ключи и агента; собрать карту инструментов и построить входной профиль по фазам.

**Результат фазы.** Настроить окружение, ключи и агента; осознанно выбрать модель под задачу.

**Объём.** 4 уроков · ~8 часов

**Как начинается работа.** Курс читается на сайте, его репозиторий клонировать не нужно.
В 0.1 студент с нуля создаёт отдельную личную папку `ai-native-work` и локальную историю
git. Дальше он копирует в неё только нужные шаблоны и проверки из блока «Исходники
урока», запускает агента с доступом только к этой папке и хранит собственную практику в
`course-work/`.

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 0.1 | Карта инструментов ИИ: как выбирать под задачу | — | Сравнение двух доступных вариантов на своих примерах | Личная папка с картой выбора, критерием успеха и эскалацией | `phases/00-setup-and-tooling/01-ai-tools-map` |
| 0.2 | API-доступ, ключи и локальное окружение | — | Файлы со страницы урока; ветка из карты 0.1 либо один API как инфраструктура курса | Безопасный `env-starter` в личной папке + локальное окружение | `phases/00-setup-and-tooling/02-accounts-keys-env` |
| 0.3 | Рабочий агент и персональный маршрут | — | Запуск одного агента в `ai-native-work` и курсовых скиллов оценивания | Проверенный личный workspace + роль относительно задачи 0.1 + персональный маршрут | `phases/00-setup-and-tooling/03-agent-and-skillkit` |
| 0.4 | Как проходить практику курса | — | Файлы со страниц уроков, три пути выполнения и рамка AI Fluency 4D | Проверенный рабочий цикл + безопасный коммит личного репозитория | `phases/00-setup-and-tooling/04-course-conventions` |

**Домашнее задание.** С нуля собрать `ai-native-work` без клона курса, пройти
`/find-your-level`, связать результаты Фазы 0 в `course-work/README.md`, исключить
секреты и безопасно закоммитить личный репозиторий перед следующим шагом маршрута.

**Ресурсы.** Anthropic Academy; OpenAI Academy; Google AI (Grow with Google); Microsoft Learn

## Фаза 1. Как работают LLM

> _Нельзя чинить то, чего не понимаешь._

**Цель.** Разобрать токены, контекст, inference и галлюцинации на уровне механизма, а не магии.

**Результат фазы.** Объяснить токены, контекст и inference; собрать токен-бюджетер; проверять, достаточно ли у ответа доказательств для использования.

**Объём.** 4 уроков · ~12 часов

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 1.1 | Токены и токенизация | Мини-токенизатор (BPE) с нуля | Подсчёт токенов через tokenizer провайдера | prompt-token-budgeter | `phases/01-how-llms-work/01-tokens-and-tokenization` |
| 1.2 | Контекстное окно и inference | Авторегрессивный inference-loop на готовых распределениях | Streaming одного выбранного API | Проверяемый бюджет контекста своей задачи | `phases/01-how-llms-work/02-context-window-and-inference` |
| 1.3 | Сэмплирование, температура и границы воспроизводимости | Офлайн-сэмплер одного токена: temperature / top-k / top-p | Контролируемый эксперимент на одном поддерживающем API | Карточка эксперимента и границ воспроизводимости | `phases/01-how-llms-work/03-sampling-temperature` |
| 1.4 | Галлюцинации и границы доверия | — | Проверка ответа по заданному источнику и перенос на безопасный рабочий пример | Реестр утверждений, доказательств и решений | `phases/01-how-llms-work/04-hallucinations-and-trust` |

**Домашнее задание.** Собрать в `course-work/phase-1-review.md` короткое досье завершения
фазы, не переделывая артефакты уроков: дать ссылки на `prompt-token-budgeter`, бюджет
контекста, карточку эксперимента со сэмплированием и реестр проверки ответа. Для 1.1,
1.2 и 1.4 по возможности используй одну безопасную рабочую задачу; эксперимент 1.3 может
остаться полностью офлайн. Рядом сформулируй четыре вывода: насколько точен подсчёт
токенов; почему запрос помещается в окно; что эксперимент показывает и не доказывает;
какие утверждения ответа можно использовать с учётом доказательств и цены ошибки. Работа
принята, если расчёты воспроизводимы, между сериями изменена одна переменная, границы
вывода названы явно, а решение о доверии следует из источника, а не из уверенности
модели.

**Ресурсы.** Anthropic Academy: AI Fluency; документация по моделям Anthropic / OpenAI / Google

## Фаза 2. Промпт-инжиниринг

> _Промпт — это интерфейс к интеллекту._

**Цель.** Научиться писать воспроизводимые промпты и измерять их качество.

**Результат фазы.** Писать воспроизводимые промпты и измерять их качество через eval-harness.

**Объём.** 5 уроков · ~17 часов

**Как развивается одна система решений.** В 2.1 студент превращает расплывчатый запрос
в проверяемый контракт, в 2.2 решает, нужны ли контракту примеры, в 2.3 — нужен ли
внешний многошаговый процесс, а в 2.4 — нужен ли результату машинный контракт. Урок 2.5
не начинает новую тему: он превращает критерии, новые случаи, промежуточные gates и
проверки ответа из предыдущих уроков в воспроизводимый eval и решение о выпуске.

Внутри фазы идут две связанные сюжетные линии. Классификация обращений проходит путь от
ручного проектирования и сравнения промпта в 2.1–2.2 к автоматизированному eval в 2.5.
Работа с протоколом встречи начинается среди примеров 2.2, превращается во внешнюю
цепочку в 2.3 и получает машинно-проверяемую границу в 2.4. Это не предписание всегда
использовать все механизмы: на каждом шаге допустимо обоснованно решить, что примеры,
цепочка или structured output задаче не нужны.

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 2.1 | Анатомия промпта | — | Сравнение расплывчатого запроса и проверяемого контракта в одном инструменте | Карточка проектирования промпта | `phases/02-prompt-engineering/01-prompt-anatomy` |
| 2.2 | Примеры в промпте: few-shot | — | Контролируемое сравнение промпта без примеров и с ними на новых случаях | Карточка набора примеров | `phases/02-prompt-engineering/02-few-shot-and-cot` |
| 2.3 | Внешняя цепочка промптов: шаги и точки проверки | — | Проектирование и прогон проверяемой цепочки в одном чат-инструменте | Карточка внешней цепочки промптов | `phases/02-prompt-engineering/03-decomposition-and-iteration` |
| 2.4 | Машинный контракт ответа: инструкция, схема и проверки | Boundary gate: status, структура, источник и смысл | Structured output одного провайдера с обработкой refusal/incomplete | Карточка машинного контракта ответа | `phases/02-prompt-engineering/04-system-prompts-structured-output` |
| 2.5 | Оценка качества промптов | Eval-harness: случаи, срезы, парные регрессии и release gate | Один prompt-change на одном провайдере при фиксированной конфигурации | Eval-пакет + prompt-eval skill | `phases/02-prompt-engineering/05-prompt-evaluation` |

**Домашнее задание.** Собрать в `course-work/phase-2-review.md` досье одной повторяемой
задачи своей роли. Не переделывай артефакты уроков: дай ссылки на карточку промпта 2.1,
набор примеров 2.2, внешнюю цепочку 2.3, машинный контракт 2.4 и eval-пакет 2.5. Если
уроки выполнялись на разных учебных сценариях, отдельно покажи перенос: какой принцип
из карточки ты применил к итоговой задаче.

Для примеров, цепочки и structured output зафиксируй решение `нужно / не нужно` и
объясни его через наблюдаемый риск или потребителя результата. Не добавляй механизм
только ради полноты досье. Затем подготовь baseline и candidate с одним обоснованным
изменением, собери не менее 10 случаев с обычными, граничными и защищёнными срезами,
заранее отдели контрольные случаи и прогони eval-harness.

Работа принята, если критерий из 2.1 операционализирован в grader или явную рубрику,
решение об использовании примеров, цепочки и машинного контракта объяснимо, eval
воспроизводим при фиксированной конфигурации, а общий и посрезовый результат, парные
регрессии, решение `accept / review / reject` и границы вывода следуют из сохранённых
доказательств.

**Ресурсы.** Anthropic: Prompt Engineering Guide; OpenAI: Prompting docs

## Фаза 3. Текст и документы

> _Большая часть работы — это текст._

**Цель.** Поставить на поток резюмирование, редактуру и работу с длинными документами, включая базовый RAG.

**Результат фазы.** Строить пайплайны резюмирования и редактуры; собрать базовый RAG над своим корпусом.

**Объём.** 5 уроков · ~20 часов

**Как развивается один корпус.** В 3.1 студент учится защищать смысл при преобразовании
короткого текста. В 3.2 тот же контракт переносится на извлечение, трассируемые чанки и
ограниченное сведение длинного документа. В 3.3 эти чанки становятся корпусом для
лексического retrieval, в 3.4 индекс получает совместимое сохраняемое состояние, а в
3.5 несколько retrieval-конфигураций сравниваются на одном eval-наборе до принятия
изменения.

Фаза не предписывает всегда строить RAG. Для полного обзора документа может быть нужен
direct context или иерархическое резюмирование; для повторяющихся точечных вопросов —
retrieval. Студент сначала выбирает маршрут по задаче, а затем добавляет только те
механизмы, для которых может назвать риск и критерий проверки.

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 3.1 | Резюмирование, редактура и тон без потери смысла | — | Выбор необходимых стадий, сравнение с одношаговым baseline и диагностика смыслового сбоя | Карточка редакторского процесса + editor skill | `phases/03-text-and-documents/01-summarization-editing-tone` |
| 3.2 | Длинные документы: от файла к проверяемому резюме | Трассируемое разбиение и ограниченное иерархическое сведение | Выбор direct context / summary / retrieval и проверка извлечения файла | Карточка обработки длинного документа | `phases/03-text-and-documents/02-long-context-and-files` |
| 3.3 | Основы RAG: retrieval | TF-IDF retriever над трассируемыми чанками: поиск, пустая выдача и eval | Диагностика retrieval на размеченных запросах | Mini-RAG с пакетом доказательств | `phases/03-text-and-documents/03-rag-basics-retrieval` |
| 3.4 | Векторные хранилища | Persistent vector store: записи с provenance, manifest совместимости и честная пустая выдача | Перенос контракта records/vectors/metadata в Chroma | Работающий baseline doc-assistant | `phases/03-text-and-documents/04-vector-stores` |
| 3.5 | Гибридный retrieval: RRF и сравнительный eval | RRF над lexical/dense rankings + сравнительный retrieval-eval | Подключение реальных retriever; optional reranker и Ragas | Retrieval decision record + заполненный eval-отчёт | `phases/03-text-and-documents/05-production-rag` |

**Домашнее задание.** Собрать в `course-work/phase-3-review.md` досье одного безопасного
корпуса, не переделывая артефакты уроков. Дай ссылки на карточку редакторского процесса
3.1, карточку обработки длинного документа 3.2, работающий baseline doc-assistant 3.4 и
decision record 3.5. Если отдельная карточка неприменима к выбранной задаче, зафиксируй
решение `не нужна` и объясни его через требуемое действие, а не пропускай молча.

Подготовь не менее шести проверочных запросов: ответимые, no-answer, точное значение,
перефразировку и хотя бы один критический случай. До запуска укажи ожидаемые IDs.
Сравни baseline и одну candidate-конфигурацию на одинаковых запросах; меняй один фактор
за раз. При замене retriever или порога сохраняй одинаковый `top_k`. Если проверяешь
именно `top_k`, не приписывай разницу другому механизму. Candidate может подключать
реальный dense/hybrid retrieval, но при отсутствии dense-модели не называй
`hash_embed` семантическим: офлайн-fixtures 3.5 доказывают работу RRF, но не качество на
своём корпусе.

Если подключена генерация, отдельно проверь, что каждое существенное утверждение ответа
поддержано найденным ID. Ошибку отнеси к retrieval, сборке контекста или generation, а
не объединяй всё в одну «точность ответа». Работа принята, если маршрут соответствует
задаче, records сохраняют стабильные ID и provenance, no-answer не превращается в
случайный top-k, per-case выигрыши и регрессии видны, а решение
`accept / review / reject` следует из сохранённых доказательств.

## Фаза 4. Скиллы, память и проекты (слой персистентности)

> _Машинерия, на которой стоят агенты._

**Цель.** Собрать постоянный слой AI-системы: упаковать повторяемый процесс, управлять памятью, определить границы проекта, спланировать контекст и проверить перенос в среду выполнения.

**Результат фазы.** Для одного собственного процесса связать проверенный skill, memory snapshot, project blueprint, context manifest и воспроизводимый preflight переноса.

**Объём.** 5 уроков · ~21 час

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 4.1 | Skills и SKILL.md | Спроектировать и написать SKILL.md с нуля | Установка и поведенческая проверка в выбранном агенте | Переносимый skill + протокол проверок | `phases/04-skills-memory-projects/01-skills-and-skill-md` |
| 4.2 | Память: короткая и длинная | Файловая память: запись, поиск, замена, срок жизни, удаление и переносимый snapshot | Сравнение контекста, истории чата и памяти платформ | Изолированный модуль памяти + поведенческие проверки | `phases/04-skills-memory-projects/02-memory-short-and-long` |
| 4.3 | Проекты и рабочие пространства | Project blueprint: scope + instructions + реестр knowledge + приёмочные сценарии | Перенос в доступный Project / workspace / настроенного ассистента | Проверенный blueprint проекта + протокол приёмки | `phases/04-skills-memory-projects/03-projects-and-workspaces` |
| 4.4 | Контекст-инжиниринг | Планировщик: обязательные элементы, релевантность, бюджет, source references и manifest | Проверка политики на сценариях проекта 4.3 | Проверенная политика контекста + трассируемый manifest решений | `phases/04-skills-memory-projects/04-context-engineering` |
| 4.5 | От проекта к агентному рантайму | Офлайн-preflight: adapter-контракт артефактов 4.1–4.4, разрешения, data egress и manifest | Перенос в доступный runtime; OpenClaw / Hermes — необязательные маршруты | Отчёт о переносе + досье завершения фазы | `phases/04-skills-memory-projects/05-agent-platforms-openclaw-hermes` |

**Домашнее задание.** Заполнить [`phase-4-dossier.md`](phases/04-skills-memory-projects/05-agent-platforms-openclaw-hermes/outputs/phase-4-dossier.md): связать под один реальный процесс skill, project, memory snapshot и context manifest; выполнить preflight на собственных данных; зафиксировать разрешения, внешние пути и откат; завершить P-01–P-06 с фактическими доказательствами.

**Ресурсы.** Дополнительное чтение находится в каждом уроке и остаётся факультативным. Базовые ветки фазы: спецификация Agent Skills, документация памяти и projects выбранной платформы, context engineering, безопасность агента и документация только выбранного runtime.

## Фаза 5. Данные и аналитика

> _Спросить данные на человеческом языке._

**Цель.** Использовать ИИ как аналитика: от загрузки файлов до NL→SQL, BI-агентов и автоотчётов с валидацией.

**Результат фазы.** Превращать бизнес-вопрос в проверяемый анализ и NL→SQL,
проводить ограниченное BI-расследование и выпускать отчёт по решению quality gate.

**Объём.** 5 уроков · ~20 часов

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 5.1 | ИИ как аналитик | Проверяемый `AnalysisPlan` и детерминированный исполнитель групповой агрегации | Планирование и исполнение анализа CSV в доступном AI-инструменте | Проверяемый аналитический brief | `phases/05-data-and-analytics/01-ai-as-analyst` |
| 5.2 | Code Interpreter | — | Исполнение `AnalysisPlan` в доступном Code Interpreter; офлайн-ревью готового execution trace при недоступном инструменте | Карточка проверки исполнения | `phases/05-data-and-analytics/02-code-interpreter` |
| 5.3 | NL→SQL и семантический слой | Intent→SQL-компилятор из разрешённых метрик, измерений и фильтров + read-only SQLite | Перевод вопроса в intent доступным AI-инструментом и локальная проверка | Минимальный семантический контракт с проверочными случаями | `phases/05-data-and-analytics/03-nl-to-sql-semantic-layer` |
| 5.4 | BI-агенты | Детерминированный планировщик: observation → следующий разрешённый intent или stop + trace | Предложение следующего intent доступным AI-инструментом и локальная проверка | Плейбук расследования с бюджетом, stop conditions и evidence path | `phases/05-data-and-analytics/04-bi-agents` |
| 5.5 | Валидация, аномалии, автоотчёты | Адаптер trace 5.4 → validation packet; quality gate для контракта, полноты, сверок и anomaly signal | Предложение проверок или объяснения доступным AI-инструментом при локальном решении gate | Проверенный report bundle + плейбук `publish / review / block` + досье фазы | `phases/05-data-and-analytics/05-validation-anomalies-reports` |

**Домашнее задание.** Скопировать
[`phase-5-dossier.md`](phases/05-data-and-analytics/05-validation-anomalies-reports/outputs/phase-5-dossier.md)
в `course-work/phase-5/phase-5-dossier.md` и связать результаты 5.1–5.5: вопрос и
AnalysisPlan → execution evidence → semantic contract → BI trace → адаптер → quality
gate → решение `publish / review / block` и проверенный отчёт. Приложить один успешный
запуск, затем воспроизвести один реалистичный FAIL, исправить вход и повторить gate.
Завершить досье рефлексией о ролях модели, детерминированного кода и человека. Реальное
подключение инструментов и БД начинается в Фазе 6.

**Ресурсы.** Дополнительное чтение находится в каждом уроке и остаётся факультативным.

## Фаза 6. Инструменты и протоколы (MCP)

> _Универсальный разъём между ИИ и реальным миром._

**Цель.** Понять tool use изнутри и собрать собственный MCP-сервер с контролем доступа.

**Результат фазы.** Объяснить tool use изнутри и поднять собственный MCP-сервер с контролем доступа.

**Объём.** 5 уроков · ~19 часов

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 6.1 | Tool use / function calling изнутри | Офлайн-runtime: public specs → call ID → валидация и dispatch → result | Сопоставление core envelope с API одного провайдера (опционально) | Контракт собственного инструмента + успешный и отклонённый trace | `phases/06-tools-and-protocols-mcp/01-tool-use-function-calling` |
| 6.2 | Архитектура MCP | Карта user/model/host/client/server, stateless data/transport layers и два уровня correlation ID | `server/discover`, выбор tool/resource/prompt и compatibility preflight без подключения | Граница собственного MCP-server + успешный и отказной trace | `phases/06-tools-and-protocols-mcp/02-mcp-architecture` |
| 6.3 | Свой MCP-сервер на Python SDK | Capability из 6.2 → `MCPServer` 2.x, generated schema и domain handler | In-memory `Client`: descriptor, успешный вызов и безопасный отказ | Проверенный MCP-сервер + build record | `phases/06-tools-and-protocols-mcp/03-build-mcp-server-fastmcp` |
| 6.4 | От server object к Inspector и host | Реальный process/transport: descriptor, success и failure в MCP Inspector | Подключение той же capability к одному host и контролируемая диагностика | Connection and diagnostics record | `phases/06-tools-and-protocols-mcp/04-testing-and-connecting` |
| 6.5 | Контроль доступа для своего MCP-сервера | Trusted context + capability-specific action/object policy до domain adapter | Allow/deny через личный transport; безопасная capability передана в 7.1, dangerous actions — в 7.3 | Access-control record + досье фазы | `phases/06-tools-and-protocols-mcp/05-security-and-access` |

**Домашнее задание.** Скопировать
[`phase-6-dossier.md`](phases/06-tools-and-protocols-mcp/05-security-and-access/outputs/phase-6-dossier.md)
в `course-work/phase-6/phase-6-dossier.md` и связать одну собственную capability через
всю фазу: public tool contract и два trace 6.1 → MCP boundary и primitive 6.2 →
проверенный server 6.3 → Inspector, один host и восстановленный controlled failure 6.4 →
trusted context, action/object policy, allow/deny evidence и residual risks 6.5.
Завершить досье передачей безопасной capability в agent loop 7.1 и только действительно
высокорискового действия — в human approval 7.3. Реальные БД, рабочие файлы и secrets
для завершения фазы не требуются.

**Ресурсы.** Дополнительное чтение находится в каждом уроке и остаётся факультативным.

## Фаза 7. Agent Engineering

> _Когда ИИ начинает действовать сам._

**Цель.** Собрать и доказательно проверить ограниченного агента: управляемый цикл,
сохраняемое состояние, применимый human-in-the-loop, диагностика провалов и offline
release gate.

**Результат фазы.** На одной многошаговой задаче связать agent loop, версионируемый
plan/state, checkpoint/resume и применимую approval boundary; превратить один провал в
regression case и принять доказательное решение `accept / review / reject` по
baseline/candidate.

**Объём.** 5 обязательных уроков · ~33 часа + факультативный 7.6 · ~6 часов

**Как развивается один агент.** В 7.1 студент строит ограниченный runtime, который
выбирает следующий Action после Observation. В 7.2 над ним появляется сохраняемое
состояние задачи и изменяемый план. В 7.3 только действительно рискованный Action
получает durable pause/approve/reject/resume. В 7.4 trace становится объектом
доказательной диагностики, а в 7.5 воспроизведённый провал входит в фиксированный eval
и release gate. Reference-модули остаются автономными, чтобы запускаться со страницы
урока; их согласованность в личной реализации доказывает итоговое досье. Урок 7.6
факультативно переносит trace, safety-checks и latency gate в realtime/voice-среду.

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 7.1 | Цикл reason → act → observe | Ограниченный agent runtime: branching, structured observations, budget | Model-backed policy + защищённая MCP capability через adapters | Контракт и доказательство agent loop | `phases/07-agent-engineering/01-reason-act-observe-loop` |
| 7.2 | Память и планирование агента | Версионируемый план + working state + checkpoint/resume | Model planner и реальная capability без подмены task state историей чата | Plan-and-state record | `phases/07-agent-engineering/02-agent-memory-and-planning` |
| 7.3 | Human-in-the-loop и guardrails | Durable approval boundary: validate → pause/checkpoint → approve/reject → resume | Provider HITL без подмены MCP authorization | Approval-control record | `phases/07-agent-engineering/03-human-in-the-loop-guardrails` |
| 7.4 | Где агенты ломаются | Structured trace → evidence-backed diagnosis: cycle, plan violation, controlled stop, ambiguous execution и budget boundary | Перенос собственного/provider trace без подмены application evidence рассуждением модели | Failure diagnosis record + regression case для 7.5 | `phases/07-agent-engineering/04-where-agents-break` |
| 7.5 | Evals агентов | Парный offline eval: outcome, trajectory, safety, repeated trials и release gate | Adapter реального runtime без смешения runner failure и качества; граница с online evals | Переносимый agent-eval skill + release report | `phases/07-agent-engineering/05-agent-evals` |
| 7.6 · факультативно | Realtime и голосовые агенты | Event-driven turn controller: IDs, barge-in, late-chunk suppression, TTFA и cancel latency | Speech-to-speech vs chained; adapters OpenAI/Gemini, WebRTC/WebSocket и client secret | Provider-neutral realtime turn controller + eval-report | `phases/07-agent-engineering/06-realtime-voice-agents` |

**Домашнее задание.** Скопировать
[`phase-7-dossier.md`](phases/07-agent-engineering/05-agent-evals/outputs/phase-7-dossier.md)
в `course-work/phase-7/phase-7-dossier.md` и связать одну собственную задачу через
обязательное ядро: agent loop и budget 7.1 → plan, working facts и restart 7.2 →
применимый approval либо честное `неприменимо` для личной capability 7.3 → один
evidence-backed диагноз 7.4 → baseline/candidate, regression cases и release gate 7.5.

Работа принята, если устойчивые IDs связывают PlanStep, Action, Observation, approval
и eval case; completed step не повторяется после restart; неоднозначный `in_progress`
не replay-ится; approval не придуман ради галочки и не отменяет server authorization;
а решение `accept / review / reject` следует из case-level evidence. Реальный опасный
side effect для завершения фазы не нужен: механику HITL можно доказать безопасной
локальной fixture. Раздел 7.6 заполняется только при релевантном realtime/voice-кейсе.

**Ресурсы.** Дополнительное чтение находится в каждом уроке и остаётся факультативным.

## Фаза 8. Мульти-агенты и оркестрация

> _Координация важнее силы одиночки._

**Цель.** Собрать систему из оркестратора и субагентов с передачей контекста.

**Результат фазы.** Построить мульти-агентный процесс с оркестратором и передачей контекста.

**Объём.** 4 уроков · ~18 часов

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 8.1 | Оркестратор и субагенты | Контрактный fan-out/fan-in с проверкой результатов и контролируемым отказом | Две независимые ветви и одна сборка в доступной среде субагентов | Проект мульти-агентного сценария | `phases/08-multi-agent-orchestration/01-orchestrator-and-subagents` |
| 8.2 | A2A: Agent Cards и удалённая передача задач | Офлайн-адаптер: совместимость Agent Card и приёмка Task/Artifact | Один handoff через официальный A2A SDK | Спецификация удалённого A2A-handoff | `phases/08-multi-agent-orchestration/02-a2a-and-server-cards` |
| 8.3 | Координация и контекст | Task-slots, ограниченные context packets, идемпотентная публикация и conflict gate | Разнести принятый A2A-результат между working state и audit trail | Рабочий процесс с явным разрешением конфликта | `phases/08-multi-agent-orchestration/03-coordination-and-context` |
| 8.4 | Выбор движка оркестрации | Must-have гарантии и карта ответственности компонентов | Evidence + proof spike критичного failure mode | Decision record `go / conditional / no-go` + handoff в FinOps | `phases/08-multi-agent-orchestration/04-frameworks-vs-nocode` |

**Домашнее задание.** Собрать процесс из 2–3 агентов под реальную задачу: обосновать
необходимость команды, задать task/result contracts и зависимости, показать успешный
fan-out/fan-in и контролируемую блокировку после отказа обязательной ветви. Затем выбрать
архитектуру исполнения по must-have гарантиям, приложить evidence и проверить критичный
failure mode либо честно оставить решение условным.

**Ресурсы.** A2A v1.0 Specification; MCP Architecture; Multi-Agent Collaboration Mechanisms

## Фаза 9. Экономика и оркестрация моделей (FinOps)

> _Правильная модель под задачу, а не одна на всё._

**Цель.** Научиться снижать расходы через доказательную маршрутизацию, каскады, кэш и batch, не ослабляя заранее заданные требования качества.

**Результат фазы.** Спроектировать доказательную маршрутизацию моделей, проверить её
runtime-экономику на неизменном workload и сверить actual с бюджетом, не скрывая
`unresolved` outcomes.

**Объём.** 4 уроков · ~14 часов

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 9.1 | От токенов к бюджету процесса | Калькулятор rate cards и call mix с проверкой входных контрактов | Base/upper смета процесса из handoff 8.4 | Проверяемый бюджетный baseline для 9.2 | `phases/09-model-economics-finops/01-pricing-2026` |
| 9.2 | Какую модель под какую задачу | Селектор cheapest passing candidate и бюджет policy | Сопоставимый offline eval по task classes | Доказательная routing matrix с бюджетом «до/после» | `phases/09-model-economics-finops/02-model-per-task` |
| 9.3 | Runtime-каскад и паттерны экономии | Каскад с безопасным `unresolved`, trace, scorer cost и cost per accepted | Решение о применимости prompt caching и batch | Проверяемый cost-aware router skill для handoff в FinOps | `phases/09-model-economics-finops/03-cost-saving-patterns` |
| 9.4 | FinOps: от trace к бюджету и cost per outcome | Проверка trace, actual vs plan и outcome-aware unit economics | Provider usage/billing по тому же контракту | FinOps-review с бюджетным решением и handoff в production | `phases/09-model-economics-finops/04-finops-for-ai` |

**Как связаны учебные числа.** Mandatory fixtures локальны для механизма каждого урока:
`$423–657` в 9.1, `$124→46` в 9.2 и `$49→21.50→25.75` в 9.3–9.4 не являются одной
финансовой историей. Сквозной линией служит собственный процесс студента: каждый новый
артефакт продолжает его предыдущий workload, rate cards, gates и evidence.

**Домашнее задание.** Собрать в `course-work/phase-9-review.md` доказательное досье одного
процесса, не переделывая артефакты уроков. Дай ссылки на baseline и rate cards 9.1,
routing matrix 9.2 и FinOps-review 9.4. Зафиксируй, каким task classes достаточно
статической policy, а где runtime-каскад 9.3 действительно нужен. Если каскад не нужен ни
одному классу, сохрани это решение с evidence вместо искусственного trace; иначе приложи
trace 9.3 с полной стоимостью попыток и `accepted/unresolved`.

Досье принято, если сравнения используют один workload, период, валюту и outcome-contract;
actual сверяется с plan; unresolved spend входит в cost per accepted; дельта называется
savings только при сопоставимых outcomes; итоговое действие имеет evidence, владельца,
срок и критерий повторной проверки.

**Ресурсы.** LLM API Pricing 2026 (CloudZero); Cutting LLM costs: caching/batching/routing (GMI Cloud)

## Фаза 10. Production и интеграция

> _ИИ полезен, когда встроен в работу._

**Цель.** Встроить ИИ в рабочие инструменты и поставить мониторинг.

**Результат фазы.** Встроить ИИ в рабочий инструмент и доказательно управлять rollout, расходом и диагностикой отдельного запроса.

**Объём.** 4 уроков · ~16 часов

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 10.1 | Безопасное встраивание AI-шага: контракт, fallback и rollout | Валидируемая integration boundary с request-level flag, rollout scope, fallback и safe event | Перенос в свой процесс или одобренный рабочий пакет | План rollout/rollback с failure policy и handoff в мониторинг | `phases/10-production-and-integration/01-integration-into-workspaces` |
| 10.2 | Мониторинг rollout: события, сигналы и rollback | Scope-aware health-monitor + hard/statistical decision policy | Подключение safe events к существующему observability-контуру | Мониторинг-план с owner, evidence и rollback action | `phases/10-production-and-integration/02-deploy-and-monitoring` |
| 10.3 | Usage-телеметрия и сравнимость прогонов | Auditable usage ledger + проверка comparison context | Provider usage/billing adapter, multi-call line items и reconciliation | Telemetry plan с источниками, rate card, manifest и owners | `phases/10-production-and-integration/03-telemetry-and-reproducibility` |
| 10.4 | Трейс AI-запроса: причинный путь и безопасная диагностика | Correlation-aware tracer: уникальные IDs, root/child status, safe attributes и exclusive time | Перенос tracing-контракта в выбранный backend | Tracing plan и связанный evidence bundle Фазы 10 | `phases/10-production-and-integration/04-observability-tracing` |

**Домашнее задание.** Провести ограниченный rollout одного процесса в рабочем инструменте команды и собрать связанный evidence bundle для одной feature, task class, rollout segment и rollout ID: safe events, health-monitoring, usage/cost records или line items, trace одного запроса и проверяемое выполненное решение `continue`, `hold` или `rollback`. Bundle принят, если один `request_id` находится во всех нужных слоях, статусы не смешаны, а единый data inventory передан в 11.1.

**Ресурсы.** Microsoft Learn; Google Workspace AI docs; LLMOps Guide 2026

## Фаза 11. Этика, безопасность, governance

> _Строить ИИ, который помогает, — не опция._

**Цель.** Научиться доказательно решать, какие данные, утверждения и действия AI-rollout допустимы, кто вправе разрешать исключения и какое evidence требуется до расширения.

**Результат фазы.** Для одного AI-rollout собрать связанный governance/evidence bundle: решения по данным и claims, risk assessment, проверяемую policy и adversarial evidence для технических controls; передать в Capstone честный статус `draft v1.0`, `approved v1.0` или `revise` и открытые ограничения.

**Объём.** 5 уроков · ~17 часов

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 11.1 | Конфиденциальность и корпоративные данные | Fail-closed data gate: declared class + detector signals + channel profile | Решения по всем поверхностям evidence bundle Фазы 10 | Data-handling record одного rollout | `phases/11-ethics-safety-governance/01-privacy-and-corporate-data` |
| 11.2 | Фактчекинг и борьба с галлюцинациями | Auditable claim–evidence gate: provenance, три статуса и release policy | Проверка одного безопасного ответа по разрешённым источникам или обоснование `not_applicable` | Fact-check control/applicability record одного rollout | `phases/11-ethics-safety-governance/02-fact-checking-hallucinations` |
| 11.3 | Предвзятость и юридические риски | Scenario-based assessment: affected parties, harm, evidence и применимость трёх risk-линз | Аудит одного rollout с inherent/residual risk и решениями `allow / allow_with_controls / escalate / block` | Rollout risk assessment и handoff controls в 11.4 | `phases/11-ethics-safety-governance/03-bias-and-legal-risks` |
| 11.4 | Корпоративные политики ИИ | Policy compiler: source decision → scope, trigger, rule, authority, evidence, exception и review | Сценарная проверка clauses одного rollout и исправление неоднозначности | Командная AI usage policy `v0.1` с security-handoff в 11.5 | `phases/11-ethics-safety-governance/04-ai-usage-policy` |
| 11.5 | Prompt injection и безопасность агентов | Provenance-aware effect gate: model proposal → action/object/data/destination policy → bound approval или no side effect | Threat model и adversarial cases одного rollout с переиспользованием controls 11.1, 6.5, 7.3 и 7.5 | Security control/evidence record и проверяемое обновление AI policy до `v1.0` | `phases/11-ethics-safety-governance/05-prompt-injection-agent-security` |

**Домашнее задание.** Для одного и того же rollout собрать связанный пакет: data-handling record 11.1, fact-check control/applicability record 11.2, risk assessment 11.3, policy `v0.1` 11.4 и security control/evidence record 11.5. Во всех записях должны совпадать rollout ID, версии, owners и открытые gaps; policy получает статус `draft v1.0`, `approved v1.0` или `revise`. `Approved` допустим только после решения названной authority. Пакет передаёт в 12.1 разрешённые sources, data classes, capabilities, destinations, bound approvals, обязательные regression cases и blockers.

**Ресурсы.** FinOps for AI (governance); материалы по AI safety и приватности провайдеров

## Фаза 12. Capstone — финальный проект

> _Докажи, что умеешь, на реальном процессе._

**Цель.** Автоматизировать реальный рабочий процесс end-to-end и защитить решение.

**Результат фазы.** Автоматизировать реальный процесс end-to-end и защитить решение с метриками эффекта.

**Объём.** 3 уроков · ~30 часов

| # | Урок | Build It | Use It | Ship It | Папка |
|---|---|---|---|---|---|
| 12.1 | Выбор процесса и спецификация | — | Сравнение кандидатов из артефактов курса, measurement contract и adversarial review | Decision-ready спецификация с `ready / revise / blocked` и handoff в 12.2 | `phases/12-capstone/01-process-selection-and-spec` |
| 12.2 | Сборка решения | Walking skeleton по build contract 12.1 + acceptance/failure tests | Только необходимые adapters, gates, fallback и safe measurement events | Работающий vertical slice + build record и traces для 12.3 | `phases/12-capstone/02-building-the-solution` |
| 12.3 | Презентация и защита | Claim–evidence review: сопоставимость baseline/after, outcome + guardrails, TCO и ROI | Безопасное демо и adversarial rehearsal по evidence IDs | Defense pack: claims, границы вывода, карта компетенций и рекомендация без подмены production approval | `phases/12-capstone/03-presentation-and-defense` |

**Домашнее задание.** Защитить capstone: рабочий процесс, метрики эффекта и расчёт ROI.

**Ресурсы.** Все материалы курса; спецификации end-to-end продуктов 2026

---

## Бесплатные академии

- Anthropic Academy — https://www.anthropic.com/learn
- OpenAI Academy — https://academy.openai.com
- Google AI (Grow with Google) — https://grow.google/ai
- Microsoft Learn (AI) — https://learn.microsoft.com/training/ai
- Model Context Protocol — https://modelcontextprotocol.io

---

## Документы проекта

- [ROADMAP.md](ROADMAP.md) — дорожная карта (13 фаз · 59 уроков).
- [LESSON_CONTRACT.md](LESSON_CONTRACT.md) — педагогический контракт и Definition of Done урока.
- [CONTRIBUTING.md](CONTRIBUTING.md) — как добавлять уроки + Definition of Done.
- [LESSON_TEMPLATE.md](LESSON_TEMPLATE.md) — конструктор целесообразной структуры урока.
- [glossary/terms.md](glossary/terms.md) — глоссарий терминов.
- [site/](site/) — статичный сайт курса (`node site/build.js`).
- [LICENSE](LICENSE) — MIT.
