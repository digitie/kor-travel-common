# ADR-022: 운영 실시간 채널은 앱 DB 이벤트 원장 위의 WebSocket이다

- 상태: proposed — 소유자 승인 대기(설계 문서 §15 열린 질문 포함)
- 날짜: 2026-12-12
- 결정자: 소유자 방향 "WS 만들자"(2026-12-12), 세부는 이 ADR 승인으로 확정
- 근거 문서: [공용 운영 콘솔 설계](../architecture/ops-console.md) §1·§5·§6·§14, Map `alembic/versions/458_live_topic_commit_bump.py`(#1548), Map `packages/kor-travel-map-api/src/kortravelmap/api/routers/ops_live.py`, PinVi `docs/architecture/websocket-broker.md`(ADR-035)

## 컨텍스트

다섯 앱(geo·map·transport·weather·pinvi)의 운영 화면은 실시간 갱신을 각자 다르게 한다. Map만 WebSocket(`/v1/ops/live`)이 있고, 그것은 연결마다 DB 세션을 쥐고 2초마다 topic별 스냅샷을 읽어 비교하는 방식이다(비용 O(연결 × topic), 재개 없음, 60초마다 재연결, Dagster를 조회하지 않아 순수 Dagster 실패가 오지 않음). Geo는 작업 진행에만 SSE(DB 2초 polling)를 쓰고, Transport·Weather·PinVi는 5~30초 polling이다. 모든 API가 uvicorn 단일 프로세스이고 LISTEN/NOTIFY 사용처가 없다. 공유 Valkey는 없다(Map·Weather가 각자 자기 캐시용으로만 쓴다). 운영 호스트 n150은 4코어 저자원 장비다.

Map은 이미 한 번 "topic 상태 행을 transaction 안에서 갱신"하는 방식으로 사고를 냈다. 수십 분짜리 적재 transaction이 topic 행 잠금을 commit까지 쥐어 PinVi 쓰기·다른 큐 요청이 lock timeout으로 실패했고, 표식만 남기고 commit 직전 deferred constraint trigger로 반영하는 구조로 고쳤다(#1548, migration 458).

소유자는 공용 운영 콘솔의 실시간 채널을 WebSocket으로 만들기로 했다. 남은 결정은 (1) 프로토콜 계약, (2) 이벤트를 어디서 만들고 여러 프로세스에 어떻게 나누는가, (3) Dagster 변화를 어떻게 이벤트로 바꾸는가이다. 셋 다 다섯 앱의 migration·클라이언트·배포에 박히므로 되돌리기 어렵다.

## 결정

1. **프로토콜**: 앱 API(FastAPI)가 `WS {ops}/live`(하위 프로토콜 `kt-ops-live.v1`, JSON text frame)를 제공한다. 설계 문서 §5의 메시지(`hello`·`subscribe`·`subscribed`·`event`·`reset`·`hb`·`error`·`bye`), 이벤트 envelope `{type, topic, key, seq, ts, kind, v, data, data_ref}`, topic 이름 규칙(`<domain>.<entity>`, 앱 확장 `x.<app>.<name>`), close code(4000·4401·4403·4408·4429·1001·1009·1013), 크기·속도 상한을 계약으로 한다. 브라우저는 자기 앱에만 붙는다.
2. **인증**: 관리자 세션을 가진 쪽(BFF 또는 API)이 30초 1회용 HMAC ticket(`kt1.<payload>.<sig>`, `aud`·`origin`·`scopes` 결박)을 발급하고, 브라우저는 `Sec-WebSocket-Protocol`로 보낸다. 서버는 accept 전에 `Origin` 허용 목록·서명·nonce 1회 사용(DB claim)을 확인하고, 응답에는 ticket이 아닌 `kt-ops-live.v1`만 되돌린다. 연결 수명은 최대 15분이며 재연결은 재개로 이어진다. Map의 ticket 모델(HMAC·`Sec-WebSocket-Protocol`·DB nonce claim)을 이어받는다.
3. **이벤트 원천 = 앱 DB의 이벤트 원장(transactional outbox)**. 원장 topic의 이벤트는 앱 DB `ops_event`에 commit된 행만이다. 앱은 도메인 변경과 같은 transaction에서 잠금 없는 표식(`ops_event_pending`)만 남기고, `DEFERRABLE INITIALLY DEFERRED` constraint trigger가 commit 직전에 원장 잠금(`pg_advisory_xact_lock`)을 잡고 `seq`를 매겨 옮긴다. 그래서 **`seq` 순서 = commit 순서**이고, rollback된 변경은 이벤트가 없다. WS 실시간·재개(`since`)·polling 대체(`GET {ops}/live/events`)는 모두 이 원장 하나를 읽는다.
4. **fan-out = 프로세스별 tail polling**. API 프로세스마다 tailer 하나가 그 프로세스에 원장 topic 구독자가 있을 때만 1초마다 `seq > high_water`를 읽어 프로세스 안 구독 색인으로 나눈다. 조회 수는 프로세스 수에 비례하고 연결·topic 수와 무관하다. LISTEN/NOTIFY와 Valkey pub/sub는 쓰지 않는다.
5. **재개와 빈틈**: 클라이언트는 REST 스냅샷의 `meta.live_cursor`(같은 DB snapshot의 원장 high-water) 또는 topic별 마지막 `seq`를 `since`로 구독한다. 서버는 원장 보존(기본 24시간)·재전송 상한(1,000) 안이면 재전송하고, 아니면 `reset`을 보낸다. 서버가 보내지 못한 이벤트(송신 큐 초과)는 반드시 `reset`으로 알린다. 클라이언트는 `seq` 연속성을 검사하지 않는다.
6. **휘발 topic**: 호스트·컨테이너·run 실시간 지표는 원장을 거치지 않는 휘발 topic(`seq: null`, 재개·polling 대체 없음, 최신 값만)이다. 구독자가 있을 때만 표본을 만든다.
7. **Dagster 이벤트 = 앱별 leader 브리지의 GraphQL polling**. 앱 API 프로세스 중 하나가 advisory lock으로 leader가 되어, 진행 중 run이 있으면 2초·없으면 15초마다 앱 코드 위치로 범위를 좁힌 명명 GraphQL operation(`runsOrError(updatedAfter)`·`logsForRun(afterCursor)`)으로 변화를 읽어 원장에 쓴다. 상태는 DB(`ops_bridge_state`)에 두고 `dedupe_key`로 leader 교체 때 중복을 막는다.
8. **common 몫**: 프로토콜 구현(WS 라우터 생성기·구독 색인·송신 큐·heartbeat), ticket 발급기(TS·Python)·검증기, 원장 DDL 생성기·tailer·leader 선출, 브리지 골격, `useOpsLive` 클라이언트를 common이 제공한다. 원장 표의 migration·무엇을 이벤트로 낼지·인증·비밀은 앱이 소유한다.

## 대안 검토

| 대안 | 판정 | 이유 |
|---|---|---|
| Map 현행 유지(연결별 스냅샷 비교) | 기각 | 비용이 연결 × topic에 비례하고, 재개가 없어 1분마다 전체 재조회, Dagster 변화를 못 본다. "무엇이 바뀌었나"가 아니라 "지금 상태"만 알아 로그 tail·단계 전이를 표현하지 못한다 |
| Postgres LISTEN/NOTIFY로 이벤트 본문 전달 | 기각 | 내구성이 없어 끊긴 동안의 이벤트를 잃는다(재개를 따로 만들어야 한다). payload 8000바이트 상한, 프로세스마다 전용 연결과 재연결 처리, pgbouncer transaction 모드 비호환, NOTIFY가 있는 commit은 전역 잠금으로 직렬화된다. **원장 위의 "깨우기 신호"로만은 나중에 더할 수 있다**(지연 목표가 1초 polling보다 엄격해지면) |
| Valkey pub/sub·Streams | 기각 | 공유 Valkey가 없어 새 상주 서비스가 n150에 생긴다. DB 변경과 이벤트 발행이 한 transaction이 아니어서(이중 쓰기) commit되지 않은 변경의 이벤트·이벤트 없는 변경이 생긴다. pub/sub는 재개가 없고 Streams는 원장을 하나 더 두는 셈이다 |
| 원장에 잠금 없이 sequence만 사용 | 기각 | sequence는 할당 순서다. 늦게 commit한 작은 번호를 `seq > hw` reader가 건너뛰어 영구 누락한다. xid8 horizon 방식도 "작은 seq·큰 xid"의 역전으로 같은 누락이 생긴다 |
| 표식 없이 `emit` 시점에 원장 잠금 | 기각 | 긴 적재 transaction이 원장 잠금을 수십 분 쥔다 — Map #1548과 같은 사고다 |
| Dagster run status sensor로 이벤트 생산 | 기각 | n150 daemon·code server gRPC 부하를 늘리고(common `daemon_pool`의 존재 이유), tick 간격이 거칠며 step·로그를 못 본다 |
| Dagster storage DB의 내부 NOTIFY(`run_events`) 구독 | 기각 | 공개 API가 아니어서 Dagster 버전마다 깨질 수 있고, 공용 instance에서 앱 범위를 좁히는 수단이 없다 |
| SSE(Geo 방식) | 기각 | 소유자가 WS로 결정했다. 구독 변경을 같은 연결에서 할 수 없어 화면 전환마다 재연결이 필요하다. 다만 polling 대체는 같은 envelope의 REST로 둔다 |
| 한 브라우저가 다섯 앱 WS에 모두 붙는 통합 콘솔 | 기각 | 교차 origin ticket·비밀 공유가 생긴다. 앱 간 화면(요청 타임라인)은 서버 간 REST로 합친다 |

## 결과

- 실시간 정확성이 DB commit 의미에 묶인다. 화면이 보는 이벤트는 commit된 사실이고, 순서는 commit 순서다. 스냅샷 + `since` 구독으로 빈틈 없이 이어진다.
- 이벤트를 내는 transaction은 commit 꼬리에서 원장 잠금으로 직렬화된다. 운영 이벤트 규모(초당 수 건 추정)에서는 무시할 수준으로 보지만 **측정 전이다**. P0 수용 기준에 원장 잠금 대기·tail 조회·브리지 GraphQL 비용 실측을 둔다. 측정이 기준을 넘으면 이 ADR을 다시 연다.
- 각 앱 DB에 원장·표식·ticket claim·브리지 상태 표가 생긴다(앱 migration). 원장은 24시간 보존이다.
- Map은 `/v1/ops/live`의 서버(연결별 폴링 → 원장 tail)와 클라이언트(재개·lease)를 바꾸고, `record_dagster_run_failure` sensor를 브리지로 대체한다. 공개 전이라 호환 계층을 두지 않는다.
- 지금은 모든 API가 단일 프로세스라 tailer는 앱당 하나다. 프로세스를 늘려도 설계는 그대로다(조회는 프로세스 수에 비례).

## 후속·적용 위치

- [공용 운영 콘솔 설계](../architecture/ops-console.md) §5·§6·§13(P0 수용 기준).
- 구현 task는 이 ADR 승인 뒤 연다(common P0, Map·PinVi P1, 나머지 P2).
- 승인 전에는 어느 저장소도 이 프로토콜을 구현하지 않는다.
