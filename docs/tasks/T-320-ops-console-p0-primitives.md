# T-320 운영 콘솔 P0 공용 프리미티브(py `ops` extra·ui `ops` 경로) (2026-12-14, PR #178)

- 상태: DONE
- 우선순위: P1
- Gate: Python 단위·PostgreSQL 통합(CI service)·wheel 설치, UI type-check·vitest·build, 2인 리뷰
- 선행: 없음
- 외부 선행: 없음(ADR-022·ADR-023 accepted 2026-12-12)
- 소유 저장소: kor-travel-common
- 병렬: Map·PinVi P1 채택은 이 task 병합 뒤

설계 정본은 [공용 운영 콘솔 설계](../architecture/ops-console.md)이고 결정 근거는 [ADR-022](../adr/022-ops-live-websocket-protocol-and-fanout.md)·[ADR-023](../adr/023-ops-telemetry-commonization-reopens-adr-020.md)이다. 이 파일은 §13 P0 행의 실행 범위와 수용 기준만 둔다.

## 목표

map·pinvi가 다음 단계(P1)에서 그대로 채택할 수 있도록 설계 §12의 common 몫 중 P0 공용 프리미티브를 구현한다.

## 고정 결정

- Python은 새 extra `ops`(FastAPI·pydantic·httpx·SQLAlchemy asyncio) 안에만 의존을 둔다. core import는 그 의존을 끌어오지 않는다.
- DB 접근은 SQLAlchemy 2 async(`AsyncEngine`)다. 원장 DDL은 앱 alembic이 실행할 SQL 문 목록으로 돌려준다(스키마·역할·advisory 키는 앱 인자).
- PinVi `api_call_logging`은 이식하지 않는다. AGENTS §6-8·[licensing](../standards/licensing.md) LIC-27(B1, T-420 BLOCKED) 때문에 PinVi 파일 추출이 금지돼 있어 호출 로그 훅은 설계 §9.4의 동작 명세로 새로 작성한다. Map 코드도 복사하지 않았다(프로토콜이 달라 새로 작성) — PROVENANCE 행 없음.
- `bounded_request`는 HTTPX hook 금지를 유지하고 `sink` 인자만 더한다(Q7 A안).
- ticket 발급기·검증기(설계 §5.2-7, ADR-015 인증 프리미티브)는 별도 task 대신 이 task에 포함한다 — 조정자 요청 범위(2026-12-12, "ticket issue/claim")에 따른 것이다. 공개 API 계약 시험(Python·TS 공용 벡터), CHANGELOG(Breaking 없음 — 새 extra)·2인 리뷰를 이 PR에서 거친다. T-312(인증 코어, BLOCKED)와의 정렬은 T-312 착수 때 이 형식(`kt1.`)을 입력으로 삼는다.
- secret-scan 예외는 가림 시험 파일 단위다. 검사기는 일반 파일에 `sha256` 고정을 지원하지 않는다(archive member만) — 이 파일들에 실제 값을 넣지 않는 것은 리뷰 규칙으로 지킨다.

## 구현 범위(P0)

Python `kortravelcommon.ops.*`: `models`(envelope·cursor·action·live 메시지·JSON Schema 스냅샷), `cursor`(S3 HMAC·kid 교체), `events`(원장 DDL·`emit_event`·`live_cursor`·seq 기준 삭제), `tailer`, `ticket`, `live`(WS `{ops}/live`·ticket 발급 경로·polling 대체), `dagster_bridge`(leader·epoch fencing·적응 주기·끝난 run 로그 catch-up), `redaction`(+`redaction.json`), `signature`, `actions`(계약 타입·tier 검증·결과 → HTTP·제출 키), `calllog`(`instrument()`·싱크), `purge`, `http.bounded_request(sink=)`.

UI `@kor-travel/ui/ops`: 상태 레지스트리·배지(status·level·http), `KstTime`, `FilterBar`, `CursorPager`, `JsonViewer`·`JsonModal`(가림·복사), `ConfirmAction`(tier 0~3), `ActionButton`(비활성 이유), `useOpsLive`(WS + polling 대체·reset → 다시 읽기·탭 숨김 정지), 계약 타입(스냅샷에서 생성), 가림 규칙 생성 사본, ticket TS 발급기(`@kor-travel/ui/ops-ticket`).

## 범위 밖

화면 부품(`OpsOverview`·`RunDetail` 등 §3 화면), 지표 수집(procstat·Prometheus·`ops_monitor`), Manager 외부 선행, `ops_action` 멱등 저장소·`ops_log`·`ops_request_log`·`ops_call_log` 표 DDL과 `OpsLogHandler`·요청 로그 미들웨어·`RequestIdMiddleware`(T-307 분할분), Telegram 전달기, Map·PinVi 채택(P1).

## 수용 기준

- [x] 단위 시험: 순서·재개·handoff·reset·backpressure·삭제 경계·가림·서명 고정 벡터·cursor 위조·ticket 만료/재사용·Origin 거절(accept 전 403).
- [x] 실제 PostgreSQL 통합 시험: 동시 commit 역전에도 seq 빈틈 없음, 긴 transaction, savepoint rollback, REPEATABLE READ 생산자, RR 생산자 + 같은 `dedupe_key`, 한 번 미루는 deferred 잠금 trigger와의 교착 재현(IMMEDIATE 경로 포함), 삭제 중 재전송, 권한(runtime 역할은 `emit_event`만).
- [x] 실측 기록: 원장 잠금 보유·대기 p99, WAL fsync, 브리지 catch-up 500 이벤트의 subtransaction 수, tail 조회 비용. n150 실측·브리지 GraphQL 비용(공용 webserver)은 `NOT_RUN(사유)`로 남긴다.
- [x] 가림 규칙 Python ↔ TS 동등성 시험, 계약 스냅샷 drift 시험.
- [x] 2인 적대 리뷰와 finding disposition.

## 검증 명령

```bash
cd packages/py/kor-travel-common
uv sync --locked --extra dev --extra ops && uv run pytest -q tests/ops
KT_OPS_PG_DSN=postgresql+asyncpg://... uv run pytest -q tests/ops -m pg
npm run build && npm test --workspace packages/ui
```

## evidence

PR 본문과 [journal](../journal.md)에 실측·시험 출력을 둔다.

## rollback·release 차단 조건

- 추가만 하는 변경(새 extra·새 subpath). `bounded_request`의 `sink`는 기본 `None`이라 기존 호출은 같다. `git revert` 1회.
- 통합 시험의 seq 빈틈·교착 재현이 실패하면 병합하지 않는다.

## 1.0.0 전환 확인

[공용 시험과 소비자별 적용 근거](../evidence/releases/ops-console-1.0-verification.md)에서 시험 범위와 독립 검토 결과를 확인한다.
