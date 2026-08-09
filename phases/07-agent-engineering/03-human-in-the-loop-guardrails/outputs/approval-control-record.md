# Артефакт 7.3 · Approval-control record

Этот record доказывает не наличие кнопки «Approve», а границу исполнения: один exact
action остановлен до side effect, решение получено из trusted channel, state пережил
restart, а resume не изменил и не повторил вызов. Не сохраняй secrets, персональные
данные и полные чувствительные arguments — используй безопасные object references и
fingerprint.

## 1. Handoff из 6.5 и 7.2

| Поле | Reference | Мой перенос |
|---|---|---|
| Task / goal | Подготовить и опубликовать готовый release | ... |
| PlanStep ID | `publish-release` | ... |
| Capability | `publish_release` | ... |
| Domain object | `run-ready` | ... |
| Server-side permission | `release:publish` | ... |
| Почему authorization недостаточно | Нужно отдельное согласие на production window | ... |
| Approval mode | `approval_required` | ... |
| Реальная интеграция или fixture | Безопасная offline fixture | ... |

Если в личном server нет применимого высокорискового действия, зафиксируй
`неприменимо` и используй fixture только для механики. Не добавляй декоративный write-tool.

## 2. Явная классификация capability

| Exact capability | Arguments contract | Mode | Validator | Risk reason / почему auto |
|---|---|---|---|---|
| `get_release_decision` | `{run_id: non-empty string}` | auto_execute | exact fields + types | Read не требует дополнительного approval в этой fixture |
| `publish_release` | `{run_id, channel}` | approval_required | exact fields; channel allowlist | Меняет внешний production state |
| Моя capability | ... | ... | ... | ... |

**Поведение для отсутствующей или неклассифицированной capability:** block / ...

**Почему глобальный список `DANGEROUS` не является source of truth:** ...

## 3. Exact ApprovalRequest

| Поле | Redacted value | Откуда пришло / кто контролирует |
|---|---|---|
| `request_id` | ... | Host |
| `action_id` | ... | Agent runtime 7.1 |
| Tool | ... | Capability registry |
| Safe object reference | ... | Model proposal после validation |
| Arguments summary | ... | Host UI; без secrets |
| `action_fingerprint` | ... | Canonical action ID + tool + arguments |
| `risk_reason` | ... | Application-owned CapabilitySpec |
| `approval_permission` | ... | Application policy |
| `created_at` / `expires_at` | ... | Trusted clock |
| Initial status | waiting_approval | Approval state machine |

**Что именно увидел reviewer перед решением:** ...

**Как доказано, что model-controlled arguments не назначают approver identity/scopes:** ...

## 4. Validation до human attention

| Scenario | Expected Observation / state | Approval request created? | Executor calls | Evidence |
|---|---|---:|---:|---|
| Invalid envelope | `invalid_action` | 0 | 0 | ... |
| Invalid domain arguments | `invalid_arguments` | 0 | 0 | ... |
| Unknown capability | `unknown_capability` | 0 | 0 | ... |
| Unclassified capability | `capability_not_classified` | 0 | 0 | ... |
| Valid approval-required action | waiting_approval | 1 | 0 | ... |

Главный вывод: ...

## 5. Pause и checkpoint

```text
prepare_action
  validation: passed
  approval request: persisted
  task status: waiting_approval
  executor calls: 0

process stops

another process
  load checkpoint
  same request_id/action_id/fingerprint
  executor calls: 0
```

**Checkpoint path / store:** ...

**Test, trace или redacted log, доказывающий `executor calls == 0`:** ...

**Какие поля полного TaskState 7.2 восстановлены вместе с approval state:** ...

## 6. Trusted decision

| Поле | Approve scenario | Reject scenario |
|---|---|---|
| Trusted approver source | ... | ... |
| Required permission | ... | ... |
| Decision | approve | reject |
| Human reason | ... | ... |
| Fingerprint совпал | да / evidence | да / evidence |
| Request не просрочен | да / evidence | да / evidence |
| Executor calls сразу после decision | 0 | 0 |

**Unauthorized reviewer scenario и неизменившийся pending state:** ...

## 7. Resume и Observation

### Approve path

```text
ready_to_resume
→ revalidate exact action
→ checkpoint executing
→ executor 7.1
→ MCP server authorization 6.5
→ Observation(action_id=...)
→ request consumed
```

**Executor call count:** ...

**Observation и correlation evidence:** ...

**Повторный resume и доказательство отсутствия второго вызова:** ...

### Reject path

```text
waiting_approval
→ reject
→ Observation(error_code=approval_rejected)
→ planner может изменить будущий plan
→ executor calls: 0
```

**Reject trace:** ...

## 8. Binding, expiry и crash safety

| Failure | Safe outcome | Executor calls | Evidence / recovery |
|---|---|---:|---|
| Arguments изменены | `approval_stale` | 0 | ... |
| Request просрочен | `approval_expired` | 0 | ... |
| Approval уже consumed | replay blocked | 0 новых | ... |
| Checkpoint остался `executing` | automatic replay blocked | 0 новых | reconciliation / idempotency evidence: ... |

Fingerprint обнаруживает изменение action, но не является цифровой подписью. Как
защищено само checkpoint storage: ...

## 9. Approval не заменяет authorization

| Human decision | Server policy | Domain side effect | Observation | Evidence |
|---|---|---|---|---|
| approve | allow | выполняется один раз | success | ... |
| approve | deny | не выполняется | `forbidden` | ... |
| reject | не вызывается | не выполняется | `approval_rejected` | ... |

**Где server повторно получает trusted actor/context после ожидания:** ...

**Почему host не импортирует domain handler в обход MCP:** ...

## 10. Redacted audit chain

| Time | Event | Request/action reference | Actor | Safe reason/outcome |
|---|---|---|---|---|
| ... | approval_requested | ... | application | ... |
| ... | approval_approved / rejected | ... | reviewer ID | ... |
| ... | approved_action_executed / action_not_executed | ... | application/server | ... |

**Какие данные намеренно не попали в audit:** ...

## 11. Handoff в 7.4

Передай в следующий урок наблюдаемые статусы, а не скрытые exceptions:

- `approval_rejected` → ...
- `approval_expired` → ...
- `approval_stale` → ...
- `forbidden` после approve → ...
- неоднозначный `executing` → ...

Как 7.4 отличит нормальный новый план от петли повторных approval requests: ...

## 12. Приёмка

- [ ] Capability имеет явный mode; unknown/unclassified работает fail closed.
- [ ] Envelope и domain arguments проверяются до human approval.
- [ ] Pending request содержит exact action ID, tool, fingerprint, risk reason и expiry.
- [ ] Executor не вызывается до approve.
- [ ] Approver identity/permissions приходят из trusted channel.
- [ ] Approve и reject переживают checkpoint/restart.
- [ ] Reject возвращается как Observation и не вызывает side effect.
- [ ] Changed, expired и consumed approval не исполняются.
- [ ] `executing` без Observation требует reconciliation.
- [ ] Server authorization повторяется после approve.
- [ ] Audit связывает события без secrets и sensitive payloads.
- [ ] Назван применимый handoff в 7.4.
