# 2026-12-12 운영 콘솔 화면 — 로그·API 호출·요청 타임라인(T-324) 적대적 리뷰

- Review ID: R-2026-12-12-ops-console-logs-calls-timeline
- 종류: 전문 리뷰어 서브에이전트 2인 독립 적대적 리뷰(코드 FULL)
- Review candidate commit: `0137358`(PR #120)
- Base/parent commit: `02d08af`(origin/main, #119 병합)
- Post-fix commit: `13fcac0`(1차), 2차는 [post-fix report](2026-12-12-ops-console-logs-calls-timeline-post-fix.md)
- 대상 범위: `packages/ui/src/ops-{explorer-parts,log-viewer,call-tables,dependency-health,request-explorer,request-timeline}.tsx`, `ops.ts`, `packages/py/kor-travel-common/src/kortravelcommon/ops/models.py`, 생성 계약, 시험, 문서
- 관련 task: [T-324](../../tasks/T-324-ops-console-logs-calls-timeline-screens.md)
- 상태: `COMPLETE` → post-fix 재검토는 [별도 report](2026-12-12-ops-console-logs-calls-timeline-post-fix.md)

## 1. manifest

| 항목 | Reviewer A | Reviewer B |
|---|---|---|
| 전문 영역 | 소비자 계약·프런트(계약 충실도·레지스트리·접근성·마크업·보안) | React 상태·실시간 tail 정확성·성능·소비자 API |
| 격리 | commit object + 같은 HEAD worktree 읽기, 시작·끝 clean 확인 | 같음, 재현 probe는 저장소 밖 scratch |
| 원본 | [evidence A](evidence/2026-12-12-ops-console-logs-calls-timeline-reviewer-a.md) | [evidence B](evidence/2026-12-12-ops-console-logs-calls-timeline-reviewer-b.md) |
| 최초 verdict | CONDITIONAL(P2 3·P3 8) | BLOCK(P1 1·P2 4·P3 6) |

두 원본은 교차 비교 전에 보존했다. 원 transcript 파일은 남지 않아 최종 보고를 전사했다(evidence 머리말 참조).

## 2. finding과 disposition

| ID | 심각도 | 요지 | disposition |
|---|---|---|---|
| B-P1-01 · A-P2-02 | P1 | 스냅샷을 다시 읽는 중에 온 `log.tail` 줄이 버려지고, 클라이언트 seq 중복 제거 때문에 영구 유실 | FIXED: 읽는 중에 온 줄을 모았다가 응답 콜백(`onLoaded`)에서 합친다. `seq ≤ liveCursor`는 버리고 seq가 없으면 `log_id`로 거른다. `createOpsLogTailFeed`가 envelope `seq`를 넘긴다. 시험 "스냅샷을 읽는 중에 온 줄은 모았다가 합친다" |
| B-P2-04 · A-P2-02 | P2 | 스냅샷 `live_cursor`·`ledger_id`를 앱에 넘길 길이 없다 | FIXED: `OpsPage.liveCursor`·`ledgerId`, `LogExplorer.onSnapshot({filters, liveCursor, ledgerId})`, 목록 상태 `liveCursor`·`ledgerId` |
| B-P2-01 | P2 | 필터 A→B→A에서 옛 2쪽 cursor가 되살아남 | FIXED: 필터가 바뀌면 저장한 cursor를 렌더 중에 버린다. 시험 A→B→A |
| A-P2-01 · B-P2-02 | P2 | 필터를 바꿔 읽는 중·오류 뒤에 옛 필터의 행과 `nextCursor`가 남아 422 `CURSOR_TAMPERED` | FIXED: 응답을 (필터·cursor·쪽 크기) 키로 묶어 다른 키면 비운다. `nextCursor`는 `ready`일 때만. 시험(읽는 중 "다음" 비활성·빈 목록, 늦은 옛 응답 버림) |
| A-P2-03 · B-P2-03 | P2 | 보존 상한을 넘은 실시간 줄이 알림 없이 사라져 스냅샷과 사이가 빔 | FIXED: 모든 모드에서 생략 수를 세고 "N건을 생략 … 처음부터 다시 읽기"를 보인다(다시 읽으면 사라짐). 시험(스냅샷이 있는 상한 초과·일시정지 재개) |
| A-P3-04 | P3 | 로그 탭에 tabpanel이 없음 | FIXED: 현재 원천 `TabsContent`가 표를 감싼다 |
| A-P3-05 | P3 | `OpsRefLink` 주석 오류·"상세" 링크 이름 중복·안전하지 않은 주소에 눌리지 않는 "상세" | FIXED: `ariaLabel`(호출 ID 포함), label이 있는데 링크가 아니면 그리지 않음, 주석 정정 |
| A-P3-06 | P3 | quota meter 이름이 모두 같음 | FIXED: `label`(`<target> quota 사용량`) |
| A-P3-07 | P3 | 일시정지 중 줄마다 live region 재낭독 | FIXED: live region은 상태 전환만, 대기 건수는 밖 |
| A-P3-08 | P3 | "응답 없음"·"한도 임박"·원문 사유 코드가 레지스트리 밖 | DEFERRED(열린 위험): owner common 유지자 / [T-324](../../tasks/T-324-ops-console-logs-calls-timeline-screens.md) 후속 F-1 / gate: 앱 채택 P1 첫 PR 전 / 레지스트리(`ops-status.ts`)는 병행 중인 파이프라인 화면 작업과 같은 파일이라 그 PR 병합 뒤 `call`·사유 코드 표를 한 번에 더한다 |
| A-P3-09 · B-P3-05 | P3 | 타임라인 오류에 `onRetry`가 없으면 아무것도 안 보임 | FIXED: 오류는 늘 보이고 버튼만 `onRetry`가 있을 때 |
| A-P3-10 | P3 | 생산자 `re.match` + `$`가 끝 줄바꿈을 받아 모델과 판정이 다름(요청 ID도) | FIXED: `request_log`·`request_id`를 `fullmatch`로, 시험 |
| A-P3-11 | P3 | `DependencyStatus`가 `SourceStatus` 복제 | FIXED: 상속 |
| B-P3-01 | P3 | 순수 함수가 `"use client"` 모듈에 있어 서버에서 못 씀 | FIXED: `ops-explorer-model.ts`(지시문 없음)로 옮김 |
| B-P3-02 | P3 | 실시간 이벤트마다 전체 재렌더·선형 탐색 | 부분 FIXED(스냅샷 id `Set`) / 나머지 DEFERRED(열린 위험): owner common 유지자 / T-324 후속 F-2 / gate: 앱 채택 P1에서 초당 수십 줄 관측 시 프레임 단위 묶음 / 상한 500으로 비용은 유계 |
| B-P3-03 | P3 | 초기화가 두 번 읽음 | FIXED: 검색어를 지우면 debounce 없이 바로. debounce 시험(fake timer) 추가 |
| B-P3-04 | P3 | `CallExplorer` 탭 전환마다 상태 유실·`call.outbound`마다 재조회 | FIXED: 한 번 연 탭은 `forceMount`로 유지, 열지 않은 탭은 읽지 않음. `refreshKey`는 앱이 묶어 바꾸라고 문서화 |
| B-P3-05 | P3 | `mergeDependencyStatus` 새 배열·`pageSize` prop 무시·`fetchPage` 교체 무시·도착순 정렬 | FIXED: 변화 없으면 같은 배열, `pageSize` prop 동기화, `fetchPage` 교체는 `refreshKey`로(문서화), 도착순은 의도(주석) |
| B-P3-06 | P3 | 위험 경로 시험 부족 | FIXED: 읽는 중 이벤트·A→B→A·늦은 응답·제어형 필터·debounce·상한 초과(스냅샷 있음)·탭 유지 시험 |

## 3. 재검증

- `npm run check`(tsc) 통과, eslint 대상 파일 clean, react-doctor 경고(`role="meter"` → `<meter>`, 복잡도 분해, effect로 부모에 넘기기 → 응답 콜백, 배열 index key → 안정 key) 반영.
- vitest·pytest 결과와 CI는 PR #120과 [journal](../../journal.md)에 남긴다.
