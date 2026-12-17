# 범용 메시지 outbox와 전송 한도

- 정본 지위: 설계 정본(초안). 구현 근거: 2026-12-17 소유자 지시 공용화 프로그램 B18(PinVi 고유 기능 승격). 마지막 갱신: 2026-12-17.
- 승격 근거: 소비자는 현재 PinVi 하나다. 공용으로 두는 이유는 같은 봇을 쓰는 운영 경보(`ops.alert_delivery`, Map·PinVi·Concierge 공통)와 전송 예산을 한 계약으로 나누는 저장소 간 계약 비용이다(AGENTS §1).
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
| `category`·`payload` | 앱 분류와 JSON 객체(64 KiB 이하, NaN 불가). 토큰·비밀값·chat id는 넣지 않고 전송 시점에 해석한다. runtime 역할은 payload를 읽을 수 있다 |
| `seq` | 적재 순서. 같은 수신자 안의 예약 순서 |
| `dedupe_key` | 채널 안에서 유일. 같은 키의 두 번째 적재는 무시. 행이 지워지면(`row_keep`) 중복 방지도 끝난다 |
| `status` | `pending` → `sent`·`skipped`·`failed`·`expired` |
| `scheduled_at`·`expires_at` | 다음 시도 가능 시각, 만료 시각 |
| `claim_token`·`attempts` | 전송 중 lease와 시도 수 |
| `error_code` | `^[A-Z][A-Z0-9_]{0,63}$`만. 응답 본문·예외 문장은 저장하지 않는다 |

흐름:

1. `enqueue(conn, cfg, OutboxMessage)` — 호출자 transaction의 한 문장. commit은 호출자.
2. `claim_messages(conn, cfg, limits, channel=)` — outbox 예약 잠금 하나(`namespace_key`, `limits.lock_key`, 채널 공통) 아래에서 만료·시도 소진 행을 닫고, 한도 안의 행에 lease를 건다. 수신자별 순번을 먼저 정렬한다. 시각은 잠금 대기 뒤의 `clock_timestamp()`다.
3. 예약 commit 뒤 건마다 `renew_lease`로 lease를 다시 걸고(실패하면 보내지 않는다) transaction 밖에서 전송한다. 묶음을 차례로 보내는 동안 뒤 건의 lease가 지나 다른 worker가 같은 건을 보내는 일을 막는다.
4. `finish_message(...)` — 같은 `claim_token`일 때만 결과를 기록한다. 재시도 간격은 `max(정책 간격, 공급자 retry_after)`.
5. `process_outbox(engine, cfg, limits, channel=, send=, on_result=, stopping=)`가 2~4를 한 바퀴로 묶는다. `on_result(conn, message, outcome, status)`는 결과를 기록한 같은 transaction의 savepoint에서 돈다(실패하면 후처리만 되돌리고 기록은 commit — 이미 보낸 건을 다시 보내지 않는다)(대상 비활성화·최근 전송 상태 기록 등 앱 후처리). 멈춤 요청·취소 때 시작하지 않은 예약은 `release_claims`로 시도 수를 되돌려 준다(배포·재시작이 시도를 태우지 않는다). 한 건의 결과 기록 실패는 그 건만 건너뛴다.
6. `purge_outbox(engine, cfg, payload_keep=, row_keep=)` — **정비 역할**(runtime 역할과 다른 역할)로 끝난 행의 payload를 먼저 비우고(중복 방지 키·상태 유지) 더 오래된 행을 지운다.

## 3. 전송 한도

`SendLimits(per_recipient=(RateLimit(1, 1초), RateLimit(18, 1분)), per_channel=(RateLimit(25, 1초),), batch=20, lease=60초, retry_delays=(30, 300, 1800, 3600, 14400), max_attempts=5)`이 기본이다. Telegram Bot API 안내(같은 채팅 초당 약 1건, 그룹 분당 20건, 봇 전체 초당 30건)보다 낮다. 창은 4개까지 함께 줄 수 있고 모두 만족해야 한다.

- 창 안의 건수 = 창 안에 `sent`된 행 + 아직 lease가 살아 있는 행. 예약이 잠금으로 직렬화되므로 동시 worker가 한도를 넘지 않는다.
- **운영 경보와의 합성**: `share_alert_budget=True`이면 같은 창 안에 `ops_alert_delivery`에서 같은 채널로 `sent`된 경보도 채널 한도에 넣는다. 경보 경로(`alert_delivery.claim_alerts`)는 이 한도로 막지 않는다. 경보가 우선이고 outbox는 남은 예산만 쓴다. 조건: 경보와 outbox가 **같은 봇**을 쓰고 같은 스키마에 `failure_store_upgrade_sql`이 적용돼 있을 것. 전송 중인 경보와 수신자 단위 경보는 세지 않는다(경보는 운영 채팅 하나로 가므로, 운영 채팅과 같은 수신자로 outbox를 보내는 앱은 그 수신자 창을 낮게 둔다). 매 예약마다 경보 표를 세므로 `alert_budget_index_sql(cfg)`의 index를 함께 만든다.
- 공급자 429의 `retry_after`는 그 행의 다음 시도 시각에만 반영한다. 채널 전체 정지는 v1 범위가 아니다.

## 4. 실패 의미

| 결과 | 상태 |
|---|---|
| `SendOutcome()` | `sent` |
| `SendOutcome(skipped=True)` | `skipped`(대상·동의·토큰 없음, 재시도 무의미) |
| `error_code`, 재시도 가능, 시도 < `max_attempts` | `pending` + 다음 시각 |
| `permanent=True` 또는 시도 소진 | `failed` |
| 전송 함수 예외(예 `resolve`의 일시 DB 오류) | 재시도, `SEND_ERROR`(시도 상한까지). 로그는 예외 이름만 |
| `SendOutcome`이 아닌 반환 | `failed`, `SEND_CONTRACT` |
| 전송 중 취소 | 시도를 쓴 채 lease 만료 뒤 재시도(보냈는지 알 수 없다) |
| lease 만료 뒤 시도 소진 | `failed`, `DELIVERY_LEASE_EXPIRED` |
| lease 없이 시도 소진(정책의 `max_attempts`를 낮춘 경우) | `failed`, `ATTEMPTS_EXHAUSTED` |
| `expires_at` 경과(lease 없음) | `expired`, `EXPIRED` |

worker가 결과를 남기지 못하고 죽으면 lease가 지난 뒤 다시 보낸다. 공급자가 수락한 뒤 응답을 잃은 경우와 같은 중복 가능성이며 새로 생기지 않는다.

`TelegramOutboxSender(client, resolve)`는 `resolve(message)`가 돌려준 `TelegramDestination(token, chat_id, text, thread_id)`로 `sendMessage`를 한 번 보낸다. `resolve`가 `SendOutcome`을 돌려주면 보내지 않고 그 결과로 기록한다(예 `SendOutcome(skipped=True, error_code="SCHEDULE_EXPIRED")`, `SendOutcome(error_code="BOT_NOT_CONFIGURED", permanent=True)`), None이면 `NO_DESTINATION`으로 건너뛴다. `TelegramDestination`은 봇 키 형식과 본문 길이(1~4096자)를 검사하고 repr에 토큰을 넣지 않는다. `alert_delivery.telegram_request`와 같은 경계(hook 없는 client, redirect 거부, 응답 상한, 봇 경로 로그 가림)를 쓰고, 429는 `TELEGRAM_RATE_LIMITED`+`retry_after`, 400·401·403·404와 `ok=false`는 영구 실패, 그 밖의 HTTP·네트워크 오류는 재시도다.

## 5. 범위 밖

- PinVi의 일정 알림 정책 검사(`_guard`: 동의 세대·여행 버전·대상 세대)와 chunk 분할은 앱 도메인이다. 앱은 `resolve`에서 검사하고 대상이 바뀌었으면 `None`(건너뜀)을 돌려준다.
- 표 하나에 여러 수신자로 나뉘는 알림(PinVi `notification` + `deliveries`)은 수신자마다 한 행을 적재하고 `dedupe_key`를 `<알림 키>:<대상>`으로 둔다.
- 순서가 꼭 필요한 여러 조각 메시지는 v1에서 보장하지 않는다. 예약은 수신자 안에서 `seq` 순이지만 앞 조각이 재시도로 밀리면 뒤 조각이 먼저 나갈 수 있다. 조각을 한 행의 payload에 담고 `send`가 차례로 보내거나(부분 실패는 앱이 진행 위치를 기록), PinVi의 chunk 진행 표를 유지한다.

## 6. 채택(PinVi)

1. migration에서 `outbox_upgrade_sql(cfg)`(+ 경보와 예산을 나누면 `alert_budget_index_sql(cfg)`)를 실행한다(`cfg`는 운영 콘솔 `LedgerConfig`, `lock_key`는 원장·브리지 키와 다르게).
2. `enqueue_user_notification`·`enqueue_admin_notification`을 `enqueue`로 바꾸고 `recipient`를 `user:<id>`·`admin`으로 둔다.
3. 같은 migration에서 옛 대기 행을 옮긴다. 두 worker를 함께 돌리면 같은 봇에 예산이 둘이 되므로 함께 돌리지 않는다.

        INSERT INTO ops.ops_outbox (channel, recipient, category, payload, attempts, scheduled_at, created_at)
        SELECT 'telegram',
               CASE WHEN payload->>'audience' = 'admin' THEN 'admin' ELSE 'user:' || (payload->>'user_id') END,
               category, payload, attempts, scheduled_at, created_at
        FROM app.telegram_system_notification_outbox
        WHERE status = 'pending' AND (payload->>'audience' = 'admin' OR payload ? 'user_id')
        ORDER BY created_at, id;

4. `_drain_loop`의 `process_pending_telegram_batch`를 `process_outbox(..., send=TelegramOutboxSender(client, resolve), on_result=...)`로 바꾼다. `bot_forbidden` 때 대상 비활성화·세대 변경, `last_send_status` 기록은 `on_result`에서 한다. `resolve`는 기존 정책 검사 결과를 `SendOutcome`으로 돌려준다.
5. `run_body_retention`을 `purge_outbox`로 바꾼다. 정비 역할 engine을 따로 두거나 Dagster 정비 작업으로 옮긴다.
6. 운영 경보와 같은 봇이면 `share_alert_budget=True`.
