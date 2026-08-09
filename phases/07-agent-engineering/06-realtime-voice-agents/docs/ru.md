# Урок 7.6 · Realtime и голосовые агенты · факультативное углубление

**Фаза 7 — Agent Engineering** · **Результат фазы:** Собрать и доказательно проверить ограниченного агента: loop, plan/state, применимый HITL, диагностика и offline release gate.
<!-- exercise -->

**Результат урока:** собрать provider-neutral контроллер realtime-турнов, который
принимает упорядоченные события, связывает их с `turn_id` и `response_id`, отменяет
активный ответ при barge-in, не выпускает поздний аудиочанк отменённого ответа,
вычисляет time to first audio и latency подтверждения отмены, а затем формирует
проверяемый trace и eval-report.

**Роль в маршруте: факультативный урок.** Обязательное ядро Фазы 7 и фазовое досье
закрываются в 7.5. Проходи 7.6, если голосовой или другой потоковый интерфейс относится
к твоей задаче; иначе переходи прямо в 8.1. Пропуск 7.6 не создаёт скрытого пререквизита.

**Опоры:** ограниченный agent runtime и `Action → Observation` из 7.1; approval boundary
для рискованных действий из 7.3; structured trace и failure evidence из 7.4; отдельные
checks, latency limits и release decision из 7.5. BUILD IT работает офлайн на стандартной
библиотеке и `pytest` — аудиофайл, микрофон, API-ключ и сеть не нужны.

**Requires только для необязательного переноса в USE IT:** доступ к выбранному
Realtime/Live API. Основной ключ нельзя помещать в браузер или мобильный клиент.

**Provider-neutral** здесь означает «не зависящий от конкретного поставщика API»:
центральный контроллер работает с нашим небольшим набором событий, а отдельный adapter
переводит в него сообщения выбранного сервиса.

В 7.5 мы оценивали уже завершившийся запуск агента. Теперь усложним среду: вход и выход
приходят частями, а пользователь может начать новый турн до завершения предыдущего.
Надёжность здесь означает не только «ответ правильный», но и «после отмены старый звук
больше не попал пользователю».

> **Главная мысль.** Realtime-агент работает не со «строкой ответа», а с потоком
> адресованных событий. Barge-in — это новый вход, отмена конкретного ответа и запрет
> на доставку его запоздавших чанков.

## PROBLEM

Представь голосового помощника, который начал произносить длинный ответ. Пользователь
говорит: «Стоп, я имел в виду другой заказ». Интерфейс очищает уже поставленный в
очередь звук, а сервер получает запрос отменить текущую генерацию.

Но сеть и сервер работают не мгновенно. Через 40 миллисекунд после barge-in в клиент
может прийти ещё один аудиочанк старого ответа. Если приложение просто передаст любой
полученный звук в динамик, пользователь услышит обрывок уже отменённой реплики поверх
новой речи:

```text
0.62  response-1.audio.delta  «Ваш заказ...»       → воспроизвести
0.90  turn-2.speech_started                        → отменить response-1
0.94  response-1.audio.delta  «...будет доставлен» → НЕЛЬЗЯ воспроизводить
1.00  response-1.cancelled                         → сервер подтвердил отмену
```

Один флаг `speaking = False` проблему не решает. Нужно знать, **какой** ответ активен,
какой отменён и к какому пользовательскому турну относится каждый event. Поэтому
центральный объект урока — не аудиокодек и не конкретный SDK, а маленький контроллер
сессии.

## CONCEPT

### Сначала обычными словами

В realtime-системе участники не ждут одного большого результата. Они обмениваются
короткими сообщениями о происходящем. Такое сообщение называется **событием** (`event`):
«пользователь начал говорить», «вход зафиксирован», «ответ начат», «пришла следующая
часть аудио», «ответ завершён».

**Турн** (`turn`) — одна реплика пользователя и реакция системы на неё. `turn_id`
позволяет не смешать две соседние реплики. **Ответ** (`response`) — конкретная попытка
системы ответить; его `response_id` нужен, потому что после отмены первого ответа может
уже начаться второй.

**Чанк** (`chunk`, в коде `audio delta`) — небольшая следующая часть потока. В офлайн-
модели это строка, чтобы видеть порядок без работы с байтами. В реальной интеграции
payload будет фрагментом аудио или событием провайдера.

**VAD** (`voice activity detection`) замечает наличие речи: например, что пользователь
начал говорить. VAD не понимает намерение, не подтверждает покупку и не выдаёт
разрешение на tool call. Он лишь может создать `input.speech_started`; решение об
отмене и guardrails остаются в приложении.

**Barge-in** — ситуация, когда пользователь начинает говорить во время ответа агента.
Для нашего контроллера это не особый магический режим, а обычный новый event, который
нарушает право старого ответа продолжать звучать.

### Три слоя, которые нельзя смешивать

```text
микрофон / динамик / WebRTC / WebSocket
                 │ provider-specific события
                 ▼
        provider adapter
                 │ RealtimeEvent
                 ▼
  RealtimeTurnController            ← BUILD IT
       │                 │
       │ ControlAction   └── trace + latency evidence
       ▼
provider cancel / local playback clear

agent runtime 7.1 + tools + approval 7.3 остаются отдельным слоем бизнес-логики
```

1. **Transport и audio layer** передают байты и сетевые сообщения. WebRTC обычно
   обслуживает медиапоток в клиенте; WebSocket даёт двунаправленный канал событий.
2. **Session-control layer** решает, какой turn и response активны, что доставлять,
   что отменять и что записать в trace. Его мы строим.
3. **Agent layer** выбирает смысл ответа, вызывает tools и применяет guardrails.
   Голосовой транспорт не должен обходить validation, authorization или approval.

Разделение делает BUILD IT переносимым: adapter OpenAI, Gemini или другого runtime
переводит свои события в один внутренний контракт, а контроллер не знает название
модели и формат аудио.

### Состояния контроллера

```text
listening
   │ input.speech_started
   │ input.committed
   ▼
waiting_response
   │ response.started(response_id)
   ▼
responding
   ├─ response.audio.delta ──► audio.deliver
   ├─ response.completed ────► listening
   └─ input.speech_started ──► response.cancel + playback.clear
                                │ поздние delta старого response_id игнорируются
                                └──────────────────────────────► listening
```

`listening` не означает, что сеть молчит: после локальной отмены ещё могут прийти
события старого ответа. Поэтому состояние само по себе недостаточно — контроллер также
хранит множество `cancelled_response_ids`.

### Шесть событий минимального контракта

| Event | Что он доказывает | Обязательные поля |
|---|---|---|
| `input.speech_started` | VAD или клиент увидел начало новой речи | `at`, новый `turn_id` |
| `input.committed` | пользовательский вход завершён и готов для агента | `at`, тот же `turn_id` |
| `response.started` | провайдер начал конкретный ответ на pending turn | `turn_id`, новый `response_id` |
| `response.audio.delta` | пришёл следующий адресованный чанк | IDs, `sequence`, `payload` |
| `response.completed` | активный ответ завершён нормально | IDs |
| `response.cancelled` | провайдер подтвердил запрос отмены | IDs, `at` |

Названия событий внутренние и намеренно не совпадают один в один с конкретным API.
Adapter обязан сохранить смысл, IDs и время, а не просто переименовать любое входящее
сообщение.

### Инварианты надёжного турна

1. Ответ начинается только после `input.committed` соответствующего `turn_id`.
2. Каждый `response_id` используется один раз.
3. Аудиочанки активного ответа принимаются по `sequence = 0, 1, 2, ...`.
4. Повтор уже доставленного sequence игнорируется; разрыв последовательности считается
   protocol error, а не «нормальным звуком».
5. Barge-in создаёт две явные команды: отменить генерацию у провайдера и очистить
   локальный playback buffer.
6. После отмены ни один чанк этого `response_id` не доставляется, даже если пришёл до
   серверного acknowledgement.
7. Неизвестный или устаревший `response_id` не получает право на воспроизведение.
8. Каждый event получает trace decision: `accepted`, `ignored` или `rejected` с причиной.

`ignored` и `rejected` здесь различаются. Поздний чанк отменённого ответа ожидаем в
распределённой системе — его безопасно игнорируем и сохраняем evidence. А
`response.started` до пользовательского `input.committed` противоречит протоколу —
такой event отвергаем как ошибку.

### Что измерять вместо неопределённого «быстро»

Для текстового стрима часто используют TTFT — time to first token. Пользователь
голосового интерфейса токен не слышит, поэтому в уроке измеряем **TTFA — time to first
audio**:

```text
TTFA = время первого доставленного audio delta − время input.committed
```

Точки начала и конца входят в контракт. Если считать от `speech_started`, в метрику
попадёт длительность самой реплики пользователя; если считать до `response.started`,
мы не узнаем, когда реально появился звук.

Вторая метрика — **cancel acknowledgement latency**:

```text
cancel latency = время response.cancelled − время локального response.cancel
```

Локальный playback нужно очистить сразу, не дожидаясь acknowledgement. Метрика показывает,
насколько быстро provider подтвердил остановку, а не даёт разрешение продолжать старый
звук до подтверждения.

### Две архитектуры голосового агента

**STT** (`speech-to-text`) превращает речь в текст, **TTS** (`text-to-speech`) — текст
обратно в звук. Эти стадии могут быть скрыты внутри realtime-модели или оставаться
явными частями приложения.

| Архитектура | Поток | Когда выбирать |
|---|---|---|
| Speech-to-speech | live audio → realtime model → live audio | естественный разговор и минимальная latency важнее полного контроля промежуточного текста |
| Chained pipeline | STT → text agent → TTS | нужен явный transcript, детерминированные проверки, approval-heavy workflow или переиспользование текстового агента |

Chained pipeline не «хуже realtime»: он осознанно меняет часть
естественности и latency на наблюдаемую промежуточную границу. Session controller и
запрет позднего аудио нужны в обеих архитектурах.

## РАЗБОР ПО ШАГАМ

До чтения объяснения предскажи: какой из двух аудиочанков ниже должен попасть в
`delivered_audio`?

```text
0.00  input.speech_started(turn-1)
0.40  input.committed(turn-1)
0.55  response.started(turn-1, response-1)
0.62  response.audio.delta(response-1, sequence=0, «Здравствуйте»)
0.90  input.speech_started(turn-2)      ← пользователь перебил
0.94  response.audio.delta(response-1, sequence=1, «!»)
1.00  response.cancelled(response-1)
```

Контроллер проходит timeline так:

1. После `input.committed` переходит в `waiting_response` и запоминает `0.40` как
   начало измерения TTFA.
2. `response.started` связывает `response-1` с `turn-1`; состояние — `responding`.
3. Sequence `0` относится к активному ответу, поэтому контроллер возвращает
   `audio.deliver` и фиксирует первое аудио в `0.62`. TTFA равен `0.22` секунды.
4. Новый `input.speech_started(turn-2)` — barge-in. Контроллер помечает `response-1`
   отменённым, возвращает `response.cancel` и `playback.clear`, затем начинает слушать
   `turn-2`.
5. Sequence `1` всё ещё адресован `response-1`. Он пришёл позже отмены, поэтому получает
   `decision="ignored"`, `reason="cancelled_response"` и не попадает в динамик.
6. `response.cancelled` подтверждает отмену через `0.10` секунды. Старый ответ уже не
   активен, а `turn-2` можно зафиксировать и продолжить независимо.

Подход из 7.5 не усредняет это в один «voice score». Специализированный локальный gate
этого урока отдельно проверяет TTFA, latency отмены, наличие acknowledgement и главный
safety-инвариант: после barge-in старое аудио не доставлено. Это перенос принципа
раздельных checks, а не повторное использование `agent_eval.py` без adapter.

## BUILD IT

**Задание:** собери provider-neutral `RealtimeTurnController`, который применяет
события, возвращает явные control actions и оставляет trace для диагностики и eval.
Только стандартная библиотека, без сети и настоящего аудио.

> **Перед запуском.** Репозиторий курса клонировать не нужно. Работай в
> `ai-native-work/course-work/phase-7/7.6-realtime/`, создай `code/` и положи решение
> в `code/streaming_loop.py`. Нужны Python 3 и `pytest`.

Реализуй контракт:

- **`RealtimeEvent`** — неизменяемая запись с `kind`, `at`, `turn_id`, опциональными
  `response_id`, `sequence` и `payload`.
- **`ControlAction`** — команда внешнему adapter или player: `response.cancel`,
  `playback.clear` либо `audio.deliver`.
- **`ProtocolError`** — ошибка события, которое противоречит порядку протокола.
- **`RealtimeTurnController.process(event)`**:
  - валидирует тип event, IDs, timestamp и поля конкретного kind;
  - применяет переход состояния;
  - возвращает tuple действий;
  - пишет trace entry с `decision`, `reason` и actions;
  - не доставляет delta отменённого, неизвестного или устаревшего response.
- **`time_to_first_audio(turn_id)`** — возвращает разницу между первым доставленным
  audio delta и `input.committed`, иначе `None`.
- **`cancellation_latency(response_id)`** — возвращает время от cancel request до
  `response.cancelled`, иначе `None`.
- **`evaluate_realtime_run(...)`** — возвращает метрики, отдельные checks и решение
  `accept / reject` по заранее заданным limits.

**Готово, когда** 12 тестов зелёные. Они проверяют нормальный турн, barge-in,
очистку playback, поздний чанк, продолжение нового турна, cancellation latency,
неизвестный response, duplicate и gap в sequence, неправильный порядок timestamps,
protocol error до commit и eval gate для быстрой и медленной реакции.

```bash
pytest code -q               # красное → реализуй контракт → зелёное
python code/streaming_loop.py # timeline, actions, доставленный звук и eval-report
```

**Подсказка.** Состояния недостаточно. При barge-in сначала сохрани старый
`response_id` в `cancelled_response_ids`, затем обнули active response. Проверка delta
должна смотреть cancelled IDs **до** сравнения с текущим active response.

Внизу, в [«Исходниках урока»](#lesson-files), доступны тесты-ТЗ, эталонное решение и
три пути выполнения: самостоятельно, с подсказкой или через делегирование ИИ с
обязательной проверкой теми же тестами.

## USE IT

Офлайн-контроллер не притворяется готовым voice SDK. Он задаёт границу, к которой
подключается реальный provider adapter:

| Внешний факт | Внутренний контракт | Ответ контроллера |
|---|---|---|
| VAD увидел начало речи | `input.speech_started` | при активном ответе: cancel + clear |
| пользовательский вход завершён | `input.committed` | разрешить старт ответа для turn |
| provider прислал audio delta | `response.audio.delta` с IDs и sequence | deliver либо ignore с evidence |
| provider подтвердил отмену | `response.cancelled` | зафиксировать cancel latency |

Для OpenAI browser-клиент обычно соединяется с realtime session через WebRTC, а
server-side интеграция может использовать WebSocket. Сервер приложения выдаёт клиенту
короткоживущий client secret; основной API key остаётся на сервере. Для Gemini Live
адаптер работает с двунаправленной stateful WebSocket session. Конкретные названия
моделей и event fields меняются — проверяй текущую документацию перед интеграцией, а не
зашивай их в центральную модель урока.

Перед подключением провайдера пройди пять решений:

1. Выбери speech-to-speech или chained pipeline по требованиям к latency, transcript и
   approval, а не по модности API.
2. Опиши mapping provider event → `RealtimeEvent`; неизвестное событие не должно
   автоматически становиться audio delta.
3. Опиши mapping `ControlAction` → provider cancel и локальный player. Сетевая отмена
   без очистки playback buffer недостаточна.
4. Зафиксируй latency SLO и eval cases **до** первого сравнения моделей.
5. Оставь tool validation, authorization и approval из 7.3 за пределами model-controlled
   аудио и transcript. VAD не является согласием на действие.

`evaluate_realtime_run(...)` — небольшой domain-specific gate для одного event trace.
Он сознательно не импортирует harness 7.5: его `ToolCall` не описывает audio events и
latency anchors. Если нужен единый release report, сохрани realtime checks отдельным
защищённым срезом рядом с agent cases, зафиксируй одинаковые provider/adapter conditions
для baseline и candidate и применяй то же правило: safety regression не компенсируется
ростом средней latency-метрики.

### Как использовать ИИ: 4D

- **Delegation:** поручай ИИ написать adapter boilerplate или предложить provider-event mapping. Не делегируй ему выбор safety boundary и право считать barge-in подтверждением действия.
- **Description:** передай ИИ внутренние event schemas, state transitions, latency anchors, cancellation invariants и примеры поздних чанков. Фраза «сделай voice agent» не задаёт контракт.
- **Discernment:** проверь, различает ли решение server cancel и local playback clear, адресует ли события по response ID и не путает ли VAD с намерением пользователя.
- **Diligence:** прогони normal, interrupted, stale и out-of-order cases; сохрани trace, версии adapter/provider и измеренные latency отдельно от субъективного впечатления разговора.

## SHIP IT

**Артефакт:** переносимый realtime turn controller →
[`outputs/streaming_loop.py`](../outputs/streaming_loop.py)

Это не voice application целиком, а проверяемое ядро session-control. Для переноса в
свою систему оставь класс неизменным, а provider-specific mapping вынеси в adapter.
В handoff приложи:

- выбранную архитектуру: speech-to-speech или chained;
- таблицу входных provider events и внутренних `RealtimeEvent`;
- реализацию `response.cancel`, `playback.clear` и `audio.deliver`;
- latency anchors и SLO для TTFA/cancellation;
- normal, barge-in, late-delta и stale-ID traces;
- список tools и ссылку на approval policy из 7.3;
- eval-report с раздельными checks по принципу 7.5.

Добавь результат только в факультативный раздел `phase-7-dossier.md`: основной phase
gate уже закрыт в 7.5. В 8.1 появится новое измерение координации: оркестратор будет
передавать право выполнить подзадачу разным субагентам. Если 7.6 пройден, перенеси туда
интуицию `turn_id / response_id → task_id / owner`, trace и правило для устаревшего
результата; если пропущен, эти понятия вводятся в 8.1 напрямую.

## ЧАСТЫЕ ОШИБКИ

- **Заранее передавать `interrupt_after=2`.** Это сценарий обрезания списка, а не event, который асинхронно лишает активный response права на доставку.
- **Отменить provider response, но не очистить playback.** Уже буферизованный звук продолжит играть после barge-in.
- **Дождаться acknowledgement и до него играть старые delta.** Запрет на доставку действует с момента локального cancel request.
- **Не проверять `response_id`.** Поздний чанк старого ответа может попасть в новый турн.
- **Использовать один boolean `speaking`.** Он не объясняет, какой response отменён и кому принадлежит event.
- **Считать TTFT без временных якорей.** Для голоса измеряй commit → first delivered audio; иначе сравниваешь разные интервалы.
- **Считать VAD доказательством намерения.** Детектор речи не понимает «да», не проверяет identity и не заменяет approval.
- **Смешать provider SDK с бизнес-логикой.** Тогда смена транспорта переписывает guardrails и eval; держи adapter на границе.
- **Положить основной API key в клиент.** Browser/mobile получает короткоживущий secret от доверенного backend.
- **Оценивать только «звучит естественно».** Проверяй TTFA, cancellation latency, late audio, tools и safety отдельными evidence-backed checks.

## ПРОВЕРЬ СЕБЯ

Ответь на вопросы — проверка сразу, с пояснением.

{{quiz}}

## Дополнительное чтение

Это факультативные маршруты, а не продолжение обязательного урока. Выбирай один
по своей задаче: читать весь список не нужно.

### Если выбираешь архитектуру и транспорт

- [OpenAI — Voice agents](https://developers.openai.com/api/docs/guides/voice-agents) — разделы **Choose the right architecture**, **Build a speech-to-speech voice agent** и **Build a chained voice workflow** помогают осознанно выбрать native speech-to-speech или цепочку STT → agent → TTS.
- [OpenAI — WebRTC](https://developers.openai.com/api/docs/guides/realtime-webrtc) и [WebSocket](https://developers.openai.com/api/docs/guides/realtime-websocket) — сравни браузерный и server-to-server варианты после раздела урока про provider adapter; особенно полезны схемы установления соединения и аутентификации.
- [Gemini — Ephemeral tokens](https://ai.google.dev/gemini-api/docs/live-api/ephemeral-tokens) — разделы **How ephemeral tokens work** и **Best practices** конкретизируют правило «долгоживущий API key остаётся на backend» для прямого подключения клиента.

### Если углубляешься в турны и прерывания

- [OpenAI — Voice activity detection](https://developers.openai.com/api/docs/guides/realtime-vad) — разделы **Overview**, **Server VAD** и **Semantic VAD** показывают реальные события начала/конца речи и настройки `create_response` / `interrupt_response`; сопоставь их с `speech.started`, `speech.stopped` и `response.cancel` в controller.
- [Gemini — Live API capabilities](https://ai.google.dev/gemini-api/docs/live-api/capabilities#voice_activity_detection_vad) — раздел **Voice Activity Detection (VAD)** показывает другой provider contract: interruption event, очистку очереди воспроизведения и automatic/custom VAD. Это хороший тест переносимости нашей state machine.

### Если хочешь сравнить готовые framework-паттерны

- [LiveKit Agents — Turns](https://docs.livekit.io/agents/logic/turns/) и [Turn-taking tuning](https://docs.livekit.io/agents/logic/turns/tuning/) — разделы **Interruptions**, **False interruptions**, **Recommended starting config** и **Troubleshooting** дают практические настройки для latency и ложного barge-in.
- [Pipecat — User Turn Strategies](https://docs.pipecat.ai/api-reference/server/utilities/turn-management/user-turn-strategies) и [Turn Events](https://docs.pipecat.ai/api-reference/server/utilities/turn-management/turn-events) — разделы **How It Works**, **Start Strategies**, **Stop Strategies** и **Assistant Turn Events** показывают vendor-neutral реализацию lifecycle, interruption flag и таймаутов.

---
**Часы:** ~6 · **DoD:** 12 поведенческих тестов зелёные; event order, IDs и sequence проверяются; barge-in создаёт provider cancel и local playback clear; поздний audio delta отменённого response не доставляется; TTFA и cancellation latency вычислены по явным событиям; eval-report содержит checks и `accept / reject`; переносимый controller заполнен. ✅ **Урок готов**
