# T-322 운영 콘솔 P0b — 동작 멱등 저장소·로그/요청 로그 표·요청 ID 미들웨어 (2026-12-14, PR #178)

- 상태: DONE
- 우선순위: P1
- Gate: Python 단위·PostgreSQL 18 통합(CI service)·wheel 설치, 2인 리뷰
- 선행: T-320
- 외부 선행: 없음
- 소유 저장소: kor-travel-common
- 병렬: Map·PinVi P1 채택과 병행 가능(추가만)

[T-320](T-320-ops-console-p0-primitives.md)이 범위 밖으로 둔 P0 항목이다. 설계 정본은 [공용 운영 콘솔 설계](../architecture/ops-console.md) §4.9·§9.1·§9.2·§11, 결정 근거는 [ADR-023](../adr/023-ops-telemetry-commonization-reopens-adr-020.md) 결정 1·2·3·6이다.

## 목표

다섯 앱이 같은 모양으로 쓰는 운영 저장 레코드와 그것을 만드는 훅을 common에 둔다.

## 고정 결정

- 로깅 **설정**은 앱 소유다(ADR-023 결정 3). `OpsLogHandler`는 앱이 자기 설정에 더하는 handler 하나다.
- 요청 ID는 openapi M4·M4.1(UUID v4/v7·ULID, 128자 이하, `trust_incoming`)을 따른다. 지표 절반(T-307의 C3)은 공유하지 않는다(ADR-020 #8).
- 기록은 손실 허용이다(메모리 큐, 넘치면 버리고 센다). 업무 요청을 느리게 하거나 실패시키지 않는다.
- 저장 전에 가린다(`ops.redaction`). DDL은 원장과 같은 생성기 방식(앱 migration이 실행, 스키마·역할은 앱 인자)이며 PostgreSQL 18만 대상이다.

## 구현 범위

1. `ops.request_id`: 순수 ASGI `RequestIdMiddleware`(`trust_incoming` — bool 또는 peer 판정 callable), `current_request_id()`, logging `RequestIdLogFilter`.
2. `ops.store`: `ops_action`·`ops_log`·`ops_request_log`·`ops_call_log` DDL 생성기와 권한.
3. `ops.action_store.ActionStore`: `ops_action(actor, action_id)` UNIQUE, `in_progress` lease 60초, 같은 키 동시 요청 409 `IDEMPOTENCY_IN_PROGRESS`, 본문 불일치 409 `IDEMPOTENCY_KEY_MISMATCH`, 같은 상태 재생(`Idempotency-Replayed: true`), lease 만료 → `unknown`, `rejected` 미저장, 다른 actor 키는 보이지 않음, 완료와 원장 `action` 이벤트를 한 transaction으로.
4. `ops.log_handler.OpsLogHandler`(기본 `WARNING`, 비동기 배치 INSERT + 같은 transaction의 `log.tail` 이벤트), `ops.request_log.RequestLogMiddleware`(오류·느린 요청·쓰기 전부, 나머지 GET 표본).
5. ticket(ADR-015 인증 프리미티브) 처분을 [설계 §5.2-7](../architecture/ops-console.md)에 기록하고 [T-312](T-312-auth-core-primitives.md)는 그 링크만 둔다.

## 범위 밖

scheme 없는 상대 경로 query(`/v1/x?key=…`)의 가림 — redaction.json·TS 동등성 변경이라 후속(리뷰 B-8, P3). 앱 채택(P1), 화면, `ops_failure_*`·`ops_run_summary`·`ops_alert_delivery` 표(브리지 콜백 소비자 몫, P1), Telegram 전달기.

## 수용 기준

- [x] PostgreSQL 18 통합 시험: 동작 저장소 동시 같은 키·재생·불일치·lease 만료·rejected 미저장·actor 격리·원장 이벤트 원자성, 로그 handler의 행·`log.tail` 같은 transaction, 요청 로그 표본 규칙.
- [x] 요청 ID 미들웨어 단위 시험(M4.1 형식·trust·응답 헤더·contextvar·로그 필터).
- [x] 2인 적대 리뷰와 disposition.

## 검증 명령

```bash
cd packages/py/kor-travel-common
KT_OPS_PG_DSN=postgresql+asyncpg://... KT_OPS_REQUIRE_PG=1 uv run pytest -q tests/ops
```

## evidence

PR 본문과 [journal](../journal.md).

## rollback·release 차단 조건

- 추가만 하는 변경. `git revert` 1회.

## 1.0.0 전환 확인

[공용 시험과 소비자별 적용 근거](../evidence/releases/ops-console-1.0-verification.md)에서 시험 범위와 독립 검토 결과를 확인한다.
