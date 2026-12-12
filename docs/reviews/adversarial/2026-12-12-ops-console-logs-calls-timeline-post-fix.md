# 2026-12-12 운영 콘솔 화면 — 로그·API 호출·요청 타임라인(T-324) post-fix 재검토

- Review ID: R-2026-12-12-ops-console-logs-calls-timeline-post-fix
- 종류: 같은 두 reviewer의 post-fix 재검토([최초 report](2026-12-12-ops-console-logs-calls-timeline.md))
- 1차 post-fix commit: `13fcac0`(브랜치 head `963c818`, docs만 merge)
- 2차 post-fix commit: 이 report를 담은 commit
- 상태: `POST_FIX_REVIEWED` — 2차 수정(a9d1026)에 두 reviewer 모두 PASS, 남은 P3 4건도 반영

## 1. 1차 재검토 verdict

| Reviewer | verdict | 원본 |
|---|---|---|
| A 계약·접근성·보안 | CONDITIONAL(원래 finding 모두 FIXED, P2 이상 회귀 없음, P3 3) | [evidence](evidence/2026-12-12-ops-console-logs-calls-timeline-post-fix-reviewer-a.md) |
| B React 상태·실시간·소비자 API | BLOCK(P1 1·P2 1·P3 2) | [evidence](evidence/2026-12-12-ops-console-logs-calls-timeline-post-fix-reviewer-b.md) |

## 2. post-fix finding과 disposition

| ID | 심각도 | 요지 | disposition |
|---|---|---|---|
| B-PF-P1-01 | P1 | 스냅샷 응답 뒤 커밋 전(또는 새 요청 시작 뒤 커밋 전)에 온 줄이 커밋된 `list.status`로 판정돼 영구 유실 | FIXED: 스냅샷 경계(`phase`·`liveCursor`·`ids`)를 tail 상태에 두고 응답 콜백(`onLoaded`)이 updater 안에서 세운다. `accept`는 updater 안에서 그 상태로 판정한다. 진행 중 요청(generation·cursor·filters)은 hook의 `currentRequest()`(effect에서 fetch 전에 쓰는 ref)로 렌더와 무관하게 읽는다. 시험 "스냅샷 응답 뒤 커밋 전에 온 줄도 잃지 않는다" |
| B-PF-P2-01 | P2 | 일시정지 중 상한 초과가 보던 줄을 지움 | FIXED: 일시정지 중에는 `rows`를 건드리지 않고 대기 줄만 상한까지 남긴다(오래된 대기 줄부터 버리고 셈). 재개 때 합을 상한으로 맞춘다. 시험이 일시정지 화면을 확인 |
| B-PF-P3-01 | P3 | 검색어를 지우고 다시 입력하면 옛 검색어로 다시 읽음 | FIXED: 지운 값이면 저장값도 렌더 중에 비운다. 시험 "지우고 다시 입력" (`[null, "alpha", null, "b"]`) |
| B-PF-P3-02 · A-PF-P3-02 | P3 | 읽는 중 상한 초과로 버린 줄이 스냅샷에 들어 있어도 생략으로 셈 | FIXED: 버린 줄의 seq·id를 두고 스냅샷이 오면 스냅샷에 없는 줄만 생략으로 센다. 시험 |
| A-PF-P3-01 | P3 | A-P3-08 연기의 후속 task가 없고 T-324 고정 결정과 코드가 어긋남 | FIXED: T-324 "후속(열린 위험)" F-1(레지스트리 `call`·임박·사유 코드 표, owner, gate 앱 채택 P1 첫 PR 전)·F-2(B-P3-02), 고정 결정에 F-1 전까지의 예외 명시. 최초 report의 연기 행이 F-1·F-2를 가리킨다 |
| A-PF-P3-03 | P3 | QuotaBar 사용량을 화면 낭독기가 두 번 읽음 | FIXED: 보이는 사용량 글자 `aria-hidden`(meter `aria-valuetext`가 낭독) |

## 3. 재검증과 최종 확인

- tsc·eslint 대상 파일 clean, react-doctor 통과, vitest `ops-log-viewer`·`ops-explorer` 37건 통과(`--maxWorkers=1`).
## 4. 2차 확인(a9d1026)

| Reviewer | verdict | 원본 |
|---|---|---|
| A | PASS(P3 2) | [evidence](evidence/2026-12-12-ops-console-logs-calls-timeline-post-fix2.md) |
| B | PASS(P3 2) | 같은 파일 |

| ID | 심각도 | 요지 | disposition |
|---|---|---|---|
| A-PF2-P3-01 · B-PF2-P3-01 | P3 | 조회 오류가 이어지는 동안 읽는 중 버린 줄 목록이 무한히 자람 | FIXED: 목록을 보존 상한까지만 두고 넘는 수는 세기만 한다(다음 성공 때 생략으로 셈). 시험 "조회 오류가 이어지는 동안" |
| B-PF2-P3-02 | P3 | `maxLiveRows` 설명이 일시정지 동작과 다름 | FIXED: 일시정지 중에는 보던 줄과 별도로 대기 줄도 상한만큼 둔다고 설명 |
| A-PF2-P3-02 | P3 | 생략 알림이 빠진 위치를 틀리게 말함 | FIXED: "보이는 줄 사이에 빠진 줄이 있습니다"(위치 중립) |

마지막 수정은 두 reviewer가 권고한 그대로의 기계적 반영이라 다시 리뷰하지 않았다(재검증: tsc·eslint·react-doctor 통과, vitest 38건 통과).
