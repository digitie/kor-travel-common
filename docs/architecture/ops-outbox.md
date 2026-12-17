# 범용 메시지 outbox와 전송 한도

- 정본 지위: 설계 정본(초안). 구현 task: 공용화 B18. 마지막 갱신: 2026-12-17.
- 근거(조사 기준 PinVi origin/main `d64c3fe1`): `apps/api/app/models/telegram_outbox.py`, `services/telegram_outbox.py`, `services/telegram_notifications.py`(`fair_batch`·`process_one` lease·`purge_expired_bodies`), migration `20261106_0106_telegram_bounded_delivery.py`. Common `ops.alert_delivery`(운영 경보 lease·`telegram_request`).
- 코드: `kortravelcommon.ops.outbox`(extra `ops`).

## 1. 문제

PinVi는 Telegram 알림을 두 표(`telegram_system_notification_outbox`, `telegram_notification_deliveries`)로 보낸다. 적재는 요청 transaction 안, 전송은 lifespan worker가 하고, 실패는 30초~4시간 간격으로 다시 시도한다. 0106은 전송 중 lease(`claim_token`), 사용자별 순번(`fair_batch`), 본문 보존 기한을 더했다. 같은 봇으로 운영 경보(`ops_alert_delivery`)도 나가지만 두 경로는 서로의 전송량을 모른다. Map·Concierge 등 다른 앱이 사용자 알림을 붙이려면 같은 구조를 다시 만들어야 한다.

## 2. 계약

표 하나 `ops.ops_outbox`(스키마는 `LedgerConfig.schema`):

| 열 | 의미 |
|---|---|
| `channel` | `telegram` 등 전송 경로. 한도와 예약은 채널 단위 |
| `recipient` | 한도·공정성의 단위인 앱 정의 키(예 `chat:-100…`, `user:<uuid>`). 실제 대상은 전송 시점에 앱이 해석한다 |
| `category`·`payload` | 앱 분류와 JSON 객체(64 KiB 이하) |
| `dedupe_key` | 채널 안에서 유일. 같은 키의 두 번째 적재는 무시 |
| `status` | `pending` → `sent`·`skipped`·`failed`·`expired` |
| `scheduled_at`·`expires_at` | 다음 시도 가능 시각, 만료 시각 |
| `claim_token`·`attempts` | 전송 중 lease와 시도 수 |
| `error_code` | `^[A-Z][A-Z0-9_]{0,63}$`만. 응답 본문·예외 문장은 저장하지 않는다 |

흐름:

1. `enqueue(conn, cfg, OutboxMessage)` — 호출자 transaction의 한 문장. commit은 호출자.
2. `claim_messages(conn, cfg, limits, channel=)` — 채널별 advisory xact 잠금(`namespace_key`, `limits.lock_key`) 아래에서 만료·시도 소진 행을 닫고, 한도 안의 행에 lease를 건다. 수신자별 순번(row_number)을 먼저 정렬한다.
3. 예약 commit 뒤 transaction 밖에서 전송.
4. `finish_message(...)` — 같은 `claim_token`일 때만 결과를 기록한다. 재시도 간격은 `max(정책 간격, 공급자 retry_after)`.
5. `process_outbox(engine, cfg, limits, channel=, send=)`가 2~4를 한 바퀴로 묶는다.
6. `purge_outbox(engine, cfg, payload_keep=, row_keep=)` — 정비 역할로 끝난 행의 payload를 먼저 비우고(중복 방지 키·상태 유지) 더 오래된 행을 지운다.

## 3. 전송 한도

`SendLimits(per_recipient=RateLimit(18, 1분), per_channel=RateLimit(25, 1초), batch=20, lease=60초, retry_delays=(30, 300, 1800, 3600, 14400), max_attempts=5)`이 기본이다. Telegram Bot API 안내(채팅당 분당 20건, 봇 전체 초당 30건)보다 낮다.

- 창 안의 건수 = 창 안에 `sent`된 행 + 아직 lease가 살아 있는 행. 예약이 잠금으로 직렬화되므로 동시 worker가 한도를 넘지 않는다.
- **운영 경보와의 합성**: `share_alert_budget=True`이면 같은 창 안에 `ops_alert_delivery`에서 `sent`된 경보도 채널 한도에 넣는다. 경보 경로(`alert_delivery.claim_alerts`)는 이 한도로 막지 않는다. 경보가 우선이고 outbox는 남은 예산만 쓴다. 같은 봇·같은 스키마의 두 경로를 쓰는 앱만 켠다(같은 스키마에 `failure_store_upgrade_sql`이 적용돼 있어야 한다).
- 공급자 429의 `retry_after`는 그 행의 다음 시도 시각에만 반영한다. 채널 전체 정지는 v1 범위가 아니다.

## 4. 실패 의미

| 결과 | 상태 |
|---|---|
| `SendOutcome()` | `sent` |
| `SendOutcome(skipped=True)` | `skipped`(대상·동의·토큰 없음, 재시도 무의미) |
| `error_code`, 재시도 가능, 시도 < `max_attempts` | `pending` + 다음 시각 |
| `permanent=True` 또는 시도 소진 | `failed` |
| 전송 함수 예외 | `failed`, `SEND_ERROR` |
| lease 만료 뒤 시도 소진 | `failed`, `DELIVERY_LEASE_EXPIRED` |
| `expires_at` 경과(lease 없음) | `expired`, `EXPIRED` |

worker가 결과를 남기지 못하고 죽으면 lease가 지난 뒤 다시 보낸다. 공급자가 수락한 뒤 응답을 잃은 경우와 같은 중복 가능성이며 새로 생기지 않는다.

`TelegramOutboxSender(client, resolve)`는 `resolve(message)`가 돌려준 `TelegramDestination(token, chat_id, text, thread_id)`로 `sendMessage`를 한 번 보낸다. `alert_delivery.telegram_request`와 같은 경계(hook 없는 client, redirect 거부, 응답 상한, 봇 경로 로그 가림)를 쓰고, 429는 `TELEGRAM_RATE_LIMITED`+`retry_after`, 400·401·403·404와 `ok=false`는 영구 실패, 그 밖의 HTTP·네트워크 오류는 재시도다.

## 5. 범위 밖

- PinVi의 일정 알림 정책 검사(`_guard`: 동의 세대·여행 버전·대상 세대)와 chunk 분할은 앱 도메인이다. 앱은 `resolve`에서 검사하고 대상이 바뀌었으면 `None`(건너뜀)을 돌려준다.
- 표 하나에 여러 수신자로 나뉘는 알림(PinVi `notification` + `deliveries`)은 수신자마다 한 행을 적재하고 `dedupe_key`를 `<알림 키>:<대상>`으로 둔다.

## 6. 채택(PinVi)

1. migration에서 `outbox_upgrade_sql(cfg)`를 실행한다(`cfg`는 운영 콘솔 `LedgerConfig`, `lock_key`는 원장·브리지 키와 다르게).
2. `enqueue_user_notification`·`enqueue_admin_notification`을 `enqueue`로 바꾸고 `recipient`를 `user:<id>`·`admin`으로 둔다.
3. `_drain_loop`의 `process_pending_telegram_batch`를 `process_outbox(..., send=TelegramOutboxSender(client, resolve))`로 바꾼다.
4. `run_body_retention`을 `purge_outbox`로 바꾼다(정비 역할).
5. 옛 `telegram_system_notification_outbox`의 `pending` 행은 한 번 옮기거나 다 빠질 때까지 옛 worker를 함께 돌린 뒤 표를 지운다.
6. 운영 경보와 같은 봇이면 `share_alert_budget=True`.
