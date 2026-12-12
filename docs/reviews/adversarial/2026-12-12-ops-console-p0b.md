# 2026-12-12 운영 콘솔 P0b(T-322) 적대적 리뷰

- Review ID: R-2026-12-12-ops-console-p0b
- 종류: 전문 리뷰어 서브에이전트 2인 독립 적대적 리뷰(코드 FULL)
- Review candidate commit: `50c8d45`(PR #116)
- Base/parent commit: `630d94c`(origin/main, #114 병합)
- Post-fix commit: `5171bac`·`3c533f4`(1차), `ea98d3f`·`d3dadfd`(2차)
- 대상 범위: `packages/py/kor-travel-common/src/kortravelcommon/ops/{context,request_id,store,action_store,log_handler,request_log,calllog,live}.py`, `tests/ops/*`, 문서·CHANGELOG·secret-scan 예외
- 관련 task: [T-322](../../tasks/T-322-ops-console-p0b-store-logs-request-id.md)
- 상태: `POST_FIX_REVIEWED` — 두 reviewer 최종 PASS(d057ced), 남은 P3 2건도 반영

## 1. manifest

| 항목 | Reviewer A | Reviewer B |
|---|---|---|
| 전문 영역 | PostgreSQL 정확성·동시성·asyncio/스레드 | 보안·개인정보·계약(§4.9·§9·S6·M4)·저장소 규칙 |
| 최초 verdict | FAIL(P1 2·P2 4·P3 6, A-1·A-2 PG18 재현) | PASS-WITH-FIXES(P2 5·P3 12) |
| 재검토 verdict | PASS-WITH-FIXES(N-1 P2 차단) | PASS-WITH-FIXES(R-1 P2 차단) |
| 최종 verdict(d057ced) | PASS(P3 N-5 권고) | PASS(P3 1건 권고) |

원본 결과 전문은 세션 기록에만 있다(`NOT_RUN(evidence 원문 파일)`).

## 2. 주요 finding과 disposition

| ID | 심각도 | 요지 | disposition |
|---|---|---|---|
| A-1 | P1 | recover 뒤 늦은 옛 시도의 complete가 새 시도 결과를 덮음(이중 실행·효과 유실) | FIXED: 시도 토큰 fencing |
| A-2 | P1 | recover 시도 rejected가 감사 행을 지움 | FIXED: 첫 시도만 삭제, recover 시도는 `unknown` 보존 |
| A-3 | P2 | lease 연장 불가·만료된 실제 결과 버림 | FIXED: `renew`, 같은 시도의 늦은 확정 |
| A-4 | P2 | begin 재귀가 두 번째 연결 점유 | FIXED: 같은 연결 유계 재시도 |
| A-5 | P2 | sink stop·취소 시 기록 유실, start 중복 | FIXED |
| A-6·A-7 | P2·P3 | 시험이 엉뚱한 이유로 통과·순서 비결정 | FIXED |
| A-8~A-12 | P3 | 드라이버 로그 고리, 격리 수준, 권한 과다·CHECK, 재시도 중복, trust 기본값 | FIXED |
| B-1 | P2 | `trust_incoming` 기본 True(타임라인 오염) | FIXED: 기본 False |
| B-2·R-1 | P2 | runtime이 감사 행을 지우거나 attempt를 되돌려 지움 | FIXED: 열 단위 UPDATE + 감사 보호 trigger(시도·토큰 고정, lease 안 첫 시도만 삭제, 완료 행은 정비 역할·소유자만), 시험 |
| B-3·B-4 | P2 | effect 미가림, recover 재전송 정보 없음 | FIXED: effect·params 가림·저장 |
| B-5 | P2 | ticket ADR-015 처분이 문서와 어긋남 | FIXED: 설계 §5.2-7·§13·ADR-022 후속에 예외 기록, T-312는 링크 |
| N-1(A·B) | P2 | 가린 본문 지문 충돌·가린 params 재전송 | FIXED: 앱 키 HMAC(원문), `params_need_operator` |
| B-6~B-17 | P3 | UTF-8 2 KiB, 직렬화 실패 격리, 형식 검사, live 요청 ID, stdlib context, 이벤트 키, 상태 짝, recover 기록 등 | FIXED |
| B-8 | P3 | scheme 없는 상대 경로 query 가림 | DEFERRED: T-322 범위 밖(redaction.json·TS 동등성 변경) |
| B 3차 P3 | P3 | 만료된 첫 시도 lease를 renew로 되살린 뒤 삭제 | FIXED: trigger·`renew`가 만료 lease 연장 거절, 시험 |
| A N-5 | P3 | lease 만료 뒤 첫 시도 rejected가 trigger에 막혀 500 | FIXED: 저장소 DELETE도 lease 조건, `unknown`으로 되돌림, 시험 |
| A N-4 | P3 | lease 만료 뒤 첫 시도 rejected는 `unknown`으로 남음 | ACCEPTED: 실행 여부를 몰라 보수적, recover 전 역할 재확인 — docstring 기록 |

## 3. 재검증

- PostgreSQL 18(WSL Docker): `tests/ops` + `test_http.py` 141 통과. 최종 P3 2건은 같은 PR에서 반영했다.
- `scan_secrets`·`check_prod_redaction --base origin/main` 발견 0(명시적 예외만), `git diff --check` OK.
