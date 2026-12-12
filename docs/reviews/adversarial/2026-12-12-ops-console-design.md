# 2026-12-12 공용 운영 콘솔 설계·ADR-022·ADR-023 적대적 리뷰

- Review ID: R-2026-12-12-ops-console-design
- 종류: 전문 리뷰어 서브에이전트 2인 독립 적대적 리뷰(문서 FULL, 설계 초안)
- Review candidate commit: c74bab1(PR #112)
- Base/parent commit: f300405(origin/main)
- Post-fix commit: 88718b5(1차 반영), 이 기록과 같은 commit(2차 반영)
- 대상 범위: `docs/architecture/ops-console.md`, `docs/adr/022-ops-live-websocket-protocol-and-fanout.md`, `docs/adr/023-ops-telemetry-commonization-reopens-adr-020.md`
- 범위 밖: 구현 코드(없음), 소비자 저장소 변경, 소유자 열린 질문(§15)의 판정
- 관련 task 또는 사용자 요청: 소유자 요청 "WS 만들자" — 공용 운영 콘솔 설계(구현 전)
- Coordinator: 작성 에이전트(Claude)
- 시작·종료 시각: 2026-12-12 같은 세션 안
- 상태: `POST_FIX_REVIEWED` — 두 reviewer 재검토 PASS-WITH-FIXES, 재검토가 요구한 승인 전 수정(아래 R2)을 2차 반영. 2차 반영분의 재검토는 소유자 판정 전 다음 리뷰 주기에서 한다

## 1. 공통 manifest와 기준선

| 항목 | Reviewer A | Reviewer B |
|---|---|---|
| 전문 영역 | 분산 시스템 정확성·PostgreSQL 의미·WS 프로토콜·n150 성능 | 보안·API 계약·저장소 경계·운영 UX·저장소 규칙 정합 |
| 격리 | 읽기 전용 서브에이전트, 상대 결과 비공개 | 같음 |
| 실제 관찰 | 작업 트리 c74bab1(+ 미commit 3줄, 같은 내용이 c74bab1에 들어감) | 같음 |
| 최초 verdict | FAIL(P0 2·P1 7·P2 6·P3 다수) | PASS-WITH-FIXES(P1 6·P2 11·P3 4) |
| 재검토 verdict(88718b5) | PASS-WITH-FIXES(신규 P1 3·P2 1·P3 3) | PASS-WITH-FIXES(신규 P2 2·P3 4) |

원본 결과 전문은 세션 기록에만 있고 별도 evidence 파일로 보존하지 않았다(설계 초안 리뷰라 요약 보존으로 대신함 — `NOT_RUN(evidence 원문 파일)`).

## 2. 주요 finding과 disposition

| ID | 심각도 | 위치 | 요지 | disposition |
|---|---|---|---|---|
| A-P0-01 | P0 | §5.7·§11 | 시간 기준 삭제·`DEFAULT now()`로 원장 중간 삭제·조용한 누락 | FIXED: seq 기준 삭제, `purged_through`, `clock_timestamp()`; R2에서 watermark 선commit |
| A-P0-02 | P0 | §5.6 | 재전송 → 실시간 handoff 빈틈 | FIXED: 구독 등록 → H 기록 → REPEATABLE READ 재전송 → 버퍼 dedupe(≤) |
| A-P1-01~07 | P1 | §4.2·§5.6·§6.1·§5.7 | 빈 원장 cursor, hb 폭주, Dagster cursor 역전, leader fencing, commit timeout, sequence cache, requeue 비용 | FIXED(88718b5) |
| A-R2-N1 | P1 | §5.7 | 배치 삭제 중 watermark가 낡아 빈틈 | FIXED: watermark 먼저 올려 commit 후 삭제 |
| A-R2-N2 | P1 | §5.3 | `delivered_through`가 큐의 이벤트를 앞지름 | FIXED: hb를 송신 큐로 순서대로, "소켓에 쓴 마지막 seq" 정의, 재전송 중엔 진행 위치 |
| A-R2-N3 | P1 | §5.7 | counter 행 UPDATE가 REPEATABLE READ 생산자를 40001로 실패시킴 | FIXED: advisory xact 잠금 + `CACHE 1` sequence로 되돌림, ADR-022 대안 표에 기록, 통합 시험에 RR 생산자 추가 |
| A-R2-N4 | P2 | §6.1·§8 | 경보 전송 순서 미정 | FIXED: pending 선기록(fenced) → commit → 전송 → 상태, sweeper 재전송(at-least-once) |
| A-R2-N5~N7 | P3 | §5.3·§6.1 | reset 뒤 이벤트 무시, tag-only 재발행, run_log leader 한정 | FIXED |
| B-P1-01 | P1 | §7.1 | 공유 instance에서 `pg_read_all_stats`가 다른 앱 쿼리 노출 | FIXED: `SECURITY DEFINER` 함수; R2에서 `search_path` 고정·외부 선행 명시 |
| B-P1-02·03 | P1 | §4.9 | `request_id` 이름 충돌(M3·S1), S6 미준수, HTTP 대응·멱등 경계 모호 | FIXED: `Idempotency-Key`·`action_id`, 409 code 구별, actor 범위, 재생 같은 상태, recover 재인가; R2에서 in_progress lease, 제출 키에 actor |
| B-P1-04 | P1 | §10 | 가림 공백(부분 문자열·자유 텍스트 URL·PII) | FIXED |
| B-P1-05 | P1 | §3.2 | run별 최대 CPU·RSS 생산자 없음 | FIXED: leader 30초 표본 → `ops_run_summary` |
| B-P1-06 | P1 | ADR-023 | ADR-020 #2·#9와의 경계 미정 | FIXED: `{ops}` 한정 부분 대체, 모델 정본 위치 |
| B-P2-07~17 | P2 | 여러 곳 | scope 표 불일치, ticket = ADR-015 프리미티브, procstat 노출, Valkey 사실, 호스트 주소, ADR 중복, 레지스트리 tone, run 로그 복제, tail 수준, ts, cursor 코덱 | FIXED |
| B-R2-N1·N2 | P2 | §7.1·§4.9 | definer `search_path`, 고아 in_progress | FIXED |
| B-R2-N3~N6 | P3 | §8·§12·§4.9·§10.1 | 경보 스키마 통일, `request_id` 잔재, 제출 키 actor, 메시지 필드 scope | FIXED |

받아들인 위험(ADR-022 "받아들이는 위험"): 원장 잠금 대기 초과 시 도메인 commit 실패, 철회 세션의 lease 동안 수신. 두 reviewer 모두 문서화된 수용으로 판정했다.

## 3. 재검증

- `validate_document_links.py` errors=0, `validate_plan.py` 오류 0, `git diff --check` OK, `check_prod_redaction.py --base origin/main`·`scan_secrets.py --base origin/main` 발견 0.
- 코드·소비자 검증: `NOT_RUN(설계 문서, 구현 없음)`.

## 4. 조정자 최종 리뷰(6f02151 + 전체 설계)

결과 REQUEST_CHANGES. 차단 3건과 비차단 11건을 설계 문서에 반영했다(이 기록과 같은 commit).

| ID | 심각도 | 요지 | disposition |
|---|---|---|---|
| F-B1 | 차단 | 원장 잠금과 Map 458 commit 시점 topic 잠금 사이 순서 규칙 부재 → 40P01 | FIXED: "원장 잠금은 마지막 잠금" 불변, 원장 trigger 2회 미루기, 다른 trigger 최대 1회, Map 458 퇴역(P1), 교착 재현 시험 |
| F-B2 | 차단 | `ON CONFLICT DO NOTHING`이 RR 생산자에서 40001 | FIXED: 행 단위 `unique_violation` 예외 블록, RR + 같은 `dedupe_key` 시험 |
| F-B3 | 차단 | 앱 migration 역할을 모니터 역할 구성원으로 두면 `pg_read_all_stats` 획득 | FIXED: Manager가 DB마다 `ops_monitor` 스키마 함수 생성, 앱 역할 비구성원, 앱 migration은 존재 확인만 |
| F-N1~N11 | 비차단 | 짧은 run 로그 누락, in-flight 호출 전달, `sub_id` 재사용, `ledger_id`, 권한 강제, 원장 자유 텍스트, 인증 전 DoS, timeout 실효 상한·fsync, 경보 재시도, 표식 표 bloat, polling `limit` 이름·meta 등록·ticket padding | FIXED(설계 문서에 구현 세부로 기록) |

Q7(A안)·Q9(Valkey 미사용)는 이후 소유자가 확정해 §15·ADR에 결정으로 기록했다. 델타 리뷰는 조정자가 수행한다.
