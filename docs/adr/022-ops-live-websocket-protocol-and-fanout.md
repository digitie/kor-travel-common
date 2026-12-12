# ADR-022: 운영 실시간 채널은 앱 DB 이벤트 원장 위의 WebSocket이다

- 상태: accepted(소유자 2026-12-12) — 설계 §15 질문 판정(Q1 API origin 직접 연결, Q3 Prometheus, Q4 공용 Telegram, Q9 Valkey 미사용, 나머지 설계대로), 적대 리뷰 승인(지적 반영 후)
- 날짜: 2026-12-12
- 결정자: 소유자(2026-12-12, 방향 "WS 만들자"와 설계 §15 판정)
- 근거 문서: [공용 운영 콘솔 설계](../architecture/ops-console.md) §1·§5·§6·§14, Map `alembic/versions/458_live_topic_commit_bump.py`(#1548), Map `packages/kor-travel-map-api/src/kortravelmap/api/routers/ops_live.py`, PinVi `docs/architecture/websocket-broker.md`(ADR-035)

## 컨텍스트

다섯 앱(geo·map·transport·weather·pinvi)의 운영 화면은 실시간 갱신을 각자 다르게 한다. Map만 WebSocket(`/v1/ops/live`)이 있고, 그것은 연결마다 DB 세션을 쥐고 2초마다 topic별 스냅샷을 읽어 비교하는 방식이다(비용 O(연결 × topic), 재개 없음, 60초마다 재연결, Dagster를 조회하지 않아 순수 Dagster 실패가 오지 않음). Geo는 작업 진행에만 SSE(DB 2초 polling)를 쓰고, Transport·Weather·PinVi는 5~30초 polling이다. 모든 API가 uvicorn 단일 프로세스이고 LISTEN/NOTIFY 사용처가 없다. 공유 Valkey는 없다(Map·Weather가 각자 자기 캐시용으로만 쓴다). 운영 호스트 n150은 4코어 저자원 장비다.

Map은 이미 한 번 "topic 상태 행을 transaction 안에서 갱신"하는 방식으로 사고를 냈다. 수십 분짜리 적재 transaction이 topic 행 잠금을 commit까지 쥐어 PinVi 쓰기·다른 큐 요청이 lock timeout으로 실패했고, 표식만 남기고 commit 직전 deferred constraint trigger로 반영하는 구조로 고쳤다(#1548, migration 458).

소유자는 공용 운영 콘솔의 실시간 채널을 WebSocket으로 만들기로 했다. 남은 결정은 (1) 프로토콜 계약, (2) 이벤트를 어디서 만들고 여러 프로세스에 어떻게 나누는가, (3) Dagster 변화를 어떻게 이벤트로 바꾸는가이다. 셋 다 다섯 앱의 migration·클라이언트·배포에 박히므로 되돌리기 어렵다.

## 결정

계약의 상세(메시지·envelope·close code·상한·DDL)는 [설계 문서](../architecture/ops-console.md) §5·§6이 정본이고, 이 ADR은 되돌리기 어려운 선택만 고정한다.

1. **프로토콜**: 앱 API(FastAPI)가 `WS {ops}/live`(하위 프로토콜 `kt-ops-live.v1`, JSON text frame)를 제공하고, 원장 topic과 휘발 topic을 구별하는 구독형 프로토콜을 쓴다. 같은 envelope의 REST polling 대체를 함께 둔다. 브라우저는 자기 앱 API origin의 `{ops}/live`에 직접 붙고(BFF 중계 없음, 소유자 결정 Q1) 다른 앱 WS에는 붙지 않는다.
2. **인증**: 관리자 세션을 가진 쪽(BFF 또는 API)이 짧은 1회용 HMAC ticket을 발급하고 브라우저는 `Sec-WebSocket-Protocol`로 보낸다. 서버는 accept 전에 `Origin`·서명·nonce 1회 사용(DB claim)을 확인하고 ticket을 응답에 되싣지 않는다. 연결 수명은 lease(15분)로 제한하고 재연결은 재개로 잇는다. Map의 ticket 모델을 이어받는다. ticket 발급기·검증기는 ADR-015의 인증 프리미티브로 별도 task에서 계약 시험과 함께 만든다.
3. **이벤트 원천 = 앱 DB의 이벤트 원장(transactional outbox)**. 원장 topic의 이벤트는 앱 DB `ops_event`에 commit된 행만이다. 앱은 도메인 변경과 같은 transaction에서 공유 잠금 없는 pending 행과 transaction당 1행의 표식만 남기고, 표식의 `DEFERRABLE INITIALLY DEFERRED` constraint trigger가 commit 직전에 **원장 advisory 잠금을 잡고 `CACHE 1` sequence로** 번호를 매겨 옮긴다. 번호 할당부터 commit까지가 그 잠금으로 직렬화되므로 **`seq` 순서 = commit 순서**이고, rollback된 변경은 이벤트가 없다. 공유 행 UPDATE(counter) 방식은 REPEATABLE READ 생산자를 40001로 실패시키므로 쓰지 않는다. **원장 잠금은 transaction이 마지막으로 잡는 잠금이다**(교착 방지): 원장 trigger는 두 번 미뤄 한 번만 미루는 다른 deferred trigger(Map 458 등) 뒤에 돌고, 반영 함수는 원장 잠금 뒤 다른 행을 잠그지 않는다. 중복 제거는 READ COMMITTED면 한 문장 `ON CONFLICT DO NOTHING`, REPEATABLE READ 이상이면 `NOT EXISTS` 한 문장 뒤 23505일 때만 행 단위 예외 블록으로 한다(행마다 subtransaction을 만들면 공유 instance 전체가 suboverflow 절벽을 맞는다). 원장 우회는 권한으로 막는다(runtime 역할은 `SECURITY DEFINER` `emit_event` EXECUTE만). WS·재개·polling 대체가 모두 이 원장 하나를 읽는다.
4. **fan-out = 프로세스별 tail polling**. API 프로세스마다 tailer 하나가 원장 topic 구독자가 있을 때만 1초마다 `seq > high_water`를 읽어 프로세스 안 구독 색인으로 나눈다. 조회 수는 프로세스 수에 비례하고 연결·topic 수와 무관하다. LISTEN/NOTIFY와 Valkey pub/sub는 쓰지 않는다(Valkey는 소유자 결정 Q9: 다중 프로세스 부하나 1초 미만 지연이 필요해질 때만 다시 보고, 그때도 깨우기 신호로만 쓰며 원장이 정본).
5. **재개와 빈틈**: 클라이언트는 REST 스냅샷의 `live_cursor`(같은 DB snapshot에서 읽은 원장 high-water, 외부 원천 스냅샷이면 외부 원천보다 **먼저** 읽은 값) 또는 구독별 `delivered_through`를 `since`로 구독한다. 서버는 구독을 먼저 등록한 뒤 재전송하고(handoff 빈틈 없음), 삭제 경계 `purged_through`(seq 기준, 단조, 삭제보다 먼저 올림)보다 오래된 `since`나 재전송 상한 초과에는 `reset`을 보낸다. 서버가 보내지 못한 이벤트는 반드시 `reset`으로 알린다. 클라이언트는 `seq` 연속성을 검사하지 않는다.
6. **휘발 topic**: 호스트·컨테이너·run 실시간 지표와 Dagster run 로그 tail은 원장을 거치지 않는다(재개 없음, 최신 값만). 구독자가 있을 때만 만든다.
7. **Dagster 이벤트 = 앱별 leader 브리지의 GraphQL polling**. 앱 API 프로세스 중 하나가 pooler를 거치지 않는 세션의 advisory lock으로 leader가 되고, 앱 코드 위치로 범위를 좁힌 명명 GraphQL operation으로 변화를 읽는다. Dagster의 cursor도 commit 순서가 아니므로 겹쳐 읽고 `dedupe_key`로 흡수한다. leader의 모든 쓰기는 epoch 검사와 한 transaction으로 묶어(fencing) 잠금을 잃은 옛 leader가 쓰지 못하게 한다.
8. **common 몫**: 프로토콜 구현, ticket 발급기·검증기, 원장 DDL 생성기·tailer·leader 선출, 브리지 골격, `useOpsLive` 클라이언트를 common이 제공한다. 원장 표의 migration·무엇을 이벤트로 낼지·인증·비밀은 앱이 소유한다.

**받아들이는 위험**: ① 원장 잠금 대기가 min(앱 `statement_timeout`, 반영 단계 `lock_timeout` 기본 30초)를 넘으면 그 도메인 commit이 실패한다(원자성 우선, 소유자 Q13). ② 철회된 세션이 lease(최대 15분) 동안 열린 연결로 가린 이벤트를 더 받을 수 있다.

## 대안 검토

| 대안 | 판정 | 이유 |
|---|---|---|
| Map 현행 유지(연결별 스냅샷 비교) | 기각 | 비용이 연결 × topic에 비례하고, 재개가 없어 1분마다 전체 재조회, Dagster 변화를 못 본다. "지금 상태"만 알아 단계 전이·로그 tail을 표현하지 못한다 |
| Postgres LISTEN/NOTIFY로 이벤트 본문 전달 | 기각 | 내구성이 없어 끊긴 동안의 이벤트를 잃으므로 재개용 원장이 어차피 필요하다. 그 위에서 NOTIFY가 더하는 것은 지연 1초 단축뿐인데 프로세스마다 전용 연결·재연결 처리, payload 8000바이트 상한, NOTIFY commit의 instance 전역 직렬화가 따라온다(이 설계의 원장 잠금은 앱 DB 하나·이벤트를 내는 transaction에만 걸린다). 지연 목표가 엄격해지면 원장 위의 "깨우기 신호"로만 더한다 |
| Valkey pub/sub·Streams | 기각 | 공유 Valkey가 없어 새 상주 서비스가 n150에 생긴다. DB 변경과 발행이 한 transaction이 아니어서(이중 쓰기) commit되지 않은 변경의 이벤트·이벤트 없는 변경이 생긴다. pub/sub는 재개가 없고 Streams는 원장을 하나 더 두는 셈이다 |
| 잠금 없는 sequence 원장 | 기각 | sequence는 할당 순서다(`CACHE`가 크면 더 어긋남). 늦게 commit한 작은 번호를 `seq > hw` reader가 건너뛰어 영구 누락한다 |
| counter 행 UPDATE로 번호·잠금 | 기각 | 순서는 맞지만 공유 행 갱신이라 REPEATABLE READ·SERIALIZABLE 생산 transaction이 다른 생산자 commit 뒤 COMMIT에서 serialization failure(40001)로 실패한다 |
| xid8 snapshot horizon(`pg_snapshot_xmin`) reader | 기각 | 올바르게 구현하면 누락은 없지만, 열린 transaction 하나가 그 뒤 모든 이벤트의 전달을 막는다 — 수십 분짜리 적재 transaction이 있는 이 제품군에서는 실시간 채널이 그동안 멈춘다. reader 구현도 더 어렵다 |
| 표식 없이 `emit` 시점에 원장 잠금 | 기각 | 긴 적재 transaction이 원장 잠금을 수십 분 쥔다 — Map #1548과 같은 사고다 |
| Dagster run status sensor로 이벤트 생산 | 기각 | n150 daemon·code server gRPC 부하를 늘리고(common `daemon_pool`의 존재 이유), tick 간격이 거칠며 step을 못 본다 |
| Dagster storage DB의 내부 NOTIFY(`run_events`) 구독 | 기각 | 공개 API가 아니어서 Dagster 버전마다 깨질 수 있고, 공용 instance에서 앱 범위를 좁히는 수단이 없다 |
| SSE(Geo 방식) | 기각 | 소유자가 WS로 결정했다. 구독 변경을 같은 연결에서 할 수 없어 화면 전환마다 재연결이 필요하다. polling 대체는 같은 envelope의 REST로 둔다 |
| 한 브라우저가 다섯 앱 WS에 모두 붙는 통합 콘솔 | 기각 | 교차 origin ticket·비밀 공유가 생긴다. 앱 간 화면(요청 타임라인)은 서버 간 REST로 합친다 |

## 결과

- 실시간 정확성이 DB commit 의미에 묶인다. 화면이 보는 이벤트는 commit된 사실이고, 순서는 commit 순서다. 스냅샷 + `since` 구독으로 빈틈 없이 이어진다.
- 이벤트를 내는 transaction은 commit 꼬리에서 원장 advisory 잠금으로 직렬화된다. 운영 이벤트 규모(초당 수 건 추정)에서는 무시할 수준으로 보지만 **측정 전이다**. P0 수용 기준에 잠금 보유·대기 p99·tail 조회·브리지 GraphQL 비용 실측과, 동시 commit 역전·긴 transaction·savepoint·REPEATABLE READ 생산자·RR 생산자 + 같은 `dedupe_key`·458형 deferred 잠금과의 교착·삭제 중 재전송을 실제 PostgreSQL로 재현하는 통합 시험과 WAL fsync p99 측정(Map 긴 적재 transaction 포함)을 둔다. 측정이 기준을 넘으면 이 ADR을 다시 연다.
- 원장 trigger를 `IMMEDIATE`로 바꾸는 `SET CONSTRAINTS ALL IMMEDIATE`와 원장을 쓰는 transaction의 2PC는 금지된다.
- 각 앱 DB에 원장·표식·ticket claim·브리지 상태 표가 생긴다(앱 migration). 원장은 24시간 보존이다.
- Map은 `/v1/ops/live`의 서버(연결별 폴링 → 원장 tail)와 클라이언트(재개·lease)를 바꾸고, `record_dagster_run_failure` sensor를 브리지로 대체한다. 공개 전이라 호환 계층을 두지 않는다.
- 지금은 모든 API가 단일 프로세스라 tailer는 앱당 하나다. 프로세스를 늘려도 설계는 그대로다(조회는 프로세스 수에 비례).

## 후속·적용 위치

- [공용 운영 콘솔 설계](../architecture/ops-console.md) §5·§6·§13(P0 수용 기준).
- 구현 task는 이 ADR 승인 뒤 연다(common P0, Map·PinVi P1, 나머지 P2).
- 승인 전에는 어느 저장소도 이 프로토콜을 구현하지 않는다.
- 2026-12-12: common P0는 [T-320](../tasks/T-320-ops-console-p0-primitives.md)(PR #114)로 구현됐다. 결정 2의 "ticket은 별도 task"는 조정자 범위 결정으로 T-320에 포함했다(처분: 설계 §5.2-7).
