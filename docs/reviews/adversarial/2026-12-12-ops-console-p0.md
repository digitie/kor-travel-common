# 2026-12-12 운영 콘솔 P0 공용 프리미티브(T-320) 적대적 리뷰

- Review ID: R-2026-12-12-ops-console-p0
- 종류: 전문 리뷰어 서브에이전트 2인 독립 적대적 리뷰(코드 FULL)
- Review candidate commit: A `5bc58d6`(packages/py), B `360f4ae`(전체)
- Base/parent commit: `origin/main`(merge-base)
- Post-fix commit: A `f409b9c`·`4c6f46d`, B `81b3d6c`·`76e5f2b`·`0f0c1f8`
- 대상 범위: `packages/py/kor-travel-common/src/kortravelcommon/ops/*`, `http.py`, `tests/ops/*`, `packages/ui/src/ops*`, `packages/ui/scripts/gen-ops-*`, `packages/ui/test/ops-*`, CI·문서·버전 변경
- 범위 밖: 소비자 채택(P1), n150 실측
- 관련 task 또는 사용자 요청: [T-320](../../tasks/T-320-ops-console-p0-primitives.md)
- Coordinator: 작성 에이전트(Claude)
- 상태: `POST_FIX_REVIEWED`(A 재검토 PASS-WITH-FIXES → 요구 수정 반영, B 재검토 FAIL(N-1) → 수정 반영)

## 1. 공통 manifest와 기준선

| 항목 | Reviewer A | Reviewer B |
|---|---|---|
| 전문 영역 | 분산 정확성·PostgreSQL 의미·WS 프로토콜·asyncio | 보안·API 계약·UI·저장소 규칙 |
| 격리 | 읽기 전용 서브에이전트, 상대 결과 비공개 | 같음 |
| 최초 verdict | PASS-WITH-FIXES(P1 2·P2 8·P3 6) | FAIL(P1 2·P2 9·P3 12) |

원본 결과 전문은 세션 기록에만 있다(`NOT_RUN(evidence 원문 파일)` — 요약 보존).

## 2. Reviewer A findings와 disposition

| ID | 심각도 | 요지 | disposition |
|---|---|---|---|
| A-1 | P1 | 주기당 쪽 상한에 걸린 끝난 run의 마지막 step 유실 | FIXED: 로그를 다 읽기 전에는 열린 run, overlap ≥ 주기 예산이면 생성 거절, 시험 |
| A-2 | P1 | epoch 갱신 실패 시 잠금만 남아 브리지 영구 정지 | FIXED: `step_down`, 시험 |
| A-3 | P2 | pool 쓰는 leader 엔진은 잠금을 풀지 않음 | FIXED: NullPool 강제·`pg_advisory_unlock_all` |
| A-4 | P2 | 갱신 run 상한 초과 시 옛 run 유실 | FIXED(2차): runId cursor 쪽 넘김(Dagster는 생성 역순), 가짜 Dagster도 생성 역순 |
| A-5 | P2 | 재전송 > 송신 큐 상한이면 항상 reset | FIXED: 재전송은 상한 검사 제외(잔여 P3: 큰 재전송 직후 실시간 이벤트) |
| A-6 | P2 | reset이 `subscribed`를 앞지름 | ACCEPTED: 구독 중 reset은 `subscribed`에서 빠지고 재전송은 reset되지 않음 |
| A-7 | P2 | tailer acquire 취소 시 참조 수 누수 | FIXED |
| A-8 | P2 | 원장 복원 뒤 since > head 무시 | FIXED: 재전송·polling에서 reset |
| A-9 | P2 | runtime 역할이 보존 0으로 원장 삭제 | FIXED: 보존 하한 1시간 + 정비 역할 분리(B-6) |
| A-10 | P2 | 휘발 run_log 무한 증가·중복 | FIXED: 연결별 휘발 상한, 재전송 억제(유계·message 해시) |
| A-11 | P3 | 종료 대기 직렬·종료 뒤 tailer 재시작 | FIXED |
| A-12 | P3 | tailer 시작 실패가 연결을 끊음 | FIXED: `error{UNAVAILABLE}` |
| A-13 | P3 | Seq bigint 초과 | FIXED |
| A-14 | P3 | xid 실측이 전역 카운터 | MITIGATED: 3회 최솟값 |
| A-15 | P3 | claim 정리 DB 시계 | FIXED: 앱 시계 |
| A-16 | P3 | tailer가 삭제 경계보다 뒤처짐 | FIXED: watermark 주기 확인 → reset |

## 3. Reviewer B findings와 disposition

| ID | 심각도 | 요지 | disposition |
|---|---|---|---|
| B-1 | P1 | 호출 기록 URL의 userinfo·bot token 경로 미가림 | FIXED: `redact_text`, 시험 |
| B-2 | P1 | 따옴표 키·접두/접미 키·빈 사용자 userinfo 가림 공백 | FIXED: 규칙 수정, 공용 벡터 추가 |
| B-3 | P2 | 클래스 인스턴스가 JSON 창 가림 우회 | FIXED: JSON 왕복 뒤 가림 |
| B-4 | P2 | 클라이언트가 error 프레임 무시, 원장 구독을 휘발로 | FIXED |
| B-5 | P2 | REST·poll에 `ledger_id` 없음 | FIXED: `OpsMeta.ledger_id`·`LivePollData.ledger_id`, 클라이언트 비교 |
| B-6 | P2 | runtime 역할에 삭제 권한 | FIXED: `maintenance_roles`, 설계·CHANGELOG 정정 |
| B-7 | P2 | dry_run이 모든 tier 우회 | FIXED: 지원 동작만, 아니면 `DRY_RUN_UNSUPPORTED` |
| B-8 | P2 | live 라우트 OpenAPI 미문서화 | FIXED: `LiveTicket`, response_model·problem 응답 |
| B-9 | P2 | ticket = ADR-015 프리미티브 별도 task 요구 | DISPOSED: 조정자 요청 범위로 포함, task에 기록 |
| B-10 | P2 | 상대 시각이 늙지 않음 | FIXED: 30초 공용 시계 |
| B-11 | P2 | secret-scan 예외가 파일 단위·미고정 | DISPOSED: 검사기가 일반 파일 sha256 미지원, task에 기록 |
| N-1(재검토) | P1 | `secret_assignment` 접두 무한 반복 → 64 KiB 입력에서 수 분(ReDoS), URL scheme·email도 이차 | FIXED: 접두 제거·반복 상한(`{0,40}`·`{0,31}`·email `{1,64}`), `requires` 사전 검사(Python·TS 같은 규칙), 64 KiB 11종 시험(실측 5~70 ms) |
| N-3(재검토 2) | P1 | `jwt` 패턴이 "eyJ" 반복에서 이차(64 KiB 1.5초, 256 KiB 23초) | FIXED: `(?<![A-Za-z0-9_-])` 시작 제한·구간 `{1,8192}`, 64 KiB 시험에 "eyJ"×21845 추가 |
| N-2(재검토) | P3 | 값 분기가 `}`·`]`를 삼킴, 이미 가린 값 재가림(`[REDACTED]]`) | FIXED: 값 분기에서 `}])` 제외, `(?!\[REDACTED)` |
| B-8 잔여 | P3 | `max_events` 형식 오류가 problem+json 아님 | FIXED: `BAD_MAX_EVENTS` |
| B-12~B-23 | P3 | cursor·ticket 비 ASCII, 4403, same-site, request id 형식, ı/İ·code point, unknown 고착, JsonViewer, offset 없는 시각, 덮어쓰기 tone, TS nonce | FIXED(B-15는 문서화로 유지) |

## 4. 재검증

- Python: `pytest tests/ops tests/test_http.py` 104 passed(PG 18, WSL Docker), PG 18 CI job `ops-postgres`(PostgreSQL 18만 지원).
- UI: frontend CI 순서 전부 0, vitest 28 files / 283 tests.
- `scan_secrets`·`check_prod_redaction --base origin/main` 발견 0(명시적 예외만), `git diff --check` OK.
- Reviewer B 재검토(360f4ae..0f0c1f8): 원 finding 전부 FIXED·처분 수용, 새 N-1(P1)·N-2(P3) 지적 → 위 표대로 수정. N-1 수정분 재검토(0f0c1f8..8753e78): N-1·N-2·B-8 잔여 FIXED, 남은 이차 패턴 `jwt`(N-3) 지적 → 수정 조건부 PASS. N-3 수정 뒤 Python·TS 64 KiB 시험 통과(조정자 확인).
