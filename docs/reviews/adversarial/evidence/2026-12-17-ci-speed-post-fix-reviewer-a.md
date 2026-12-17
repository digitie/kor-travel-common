# 공통 CI 속도 개선 post-fix 재검토 A — 워크플로 의미론

- 실행: Reviewer A(같은 서브에이전트 재개), 2026-12-17T21:29:34+09:00–21:30:36+09:00, 읽기 전용
- 확인 commit: `2e953934f95f8c5c74bfba1605711512b432a36e`(parent `edbc1d5bc16e…`). commit object-only, 가벼운 검사는 HEAD 2e95393·미추적 파일 없음 확인 뒤 실행
- 검증: `validate_document_links`(1075, 오류 0), `validate_plan`(157, 오류 0), `git diff --check edbc1d5 2e95393` 통과. NOT_RUN: 실제 CI 결과, YAML 기계 파싱, `workflow_dispatch` 실행 관찰
- verdict: `CONDITIONAL`(A-P2-11 정정 시 PASS)

## 기존 finding 재확인

| ID | 결과 | 비고 |
|---|---|---|
| A-P1-01 | 해결 | ADR-003 개정 노트와 6개 문서 정정. design-brief 원문은 ADR 우선순위로 수용, 잔여는 A-P3-12 |
| A-P2-01 | 해결(운영 규칙) | `workflow_dispatch`와 §9 규칙. 기계 강제는 아니므로 잔여 위험 |
| A-P2-02 | 해결(주석) | `policy()`가 allowlist의 outer archive 3개를 한 번씩 해제하고 `--all`은 본 검사에서 한 번 더 해제한다는 주석이 사실과 맞다. Windows 단축 시간은 NOT_RUN |
| A-P2-03 | 해결 | 표가 push `main`과 release `NOT_RUN(트리거 없음)`을 명시 |
| A-P3-01 | 해결 | `::notice::` 병행, 이스케이프 불필요 |
| A-P3-02 | 해결 | check 이름이 `gh pr checks` 출력과 일치 |
| A-P3-03 | 해결 | manifest base 정정 |

## 새 finding

| ID | 심각도 | 위치·근거 | 영향 | 권고 |
|---|---|---|---|---|
| A-P2-11 | P2 | §9 "Windows 비밀·운영 정보 검사 범위" 마지막 문장 "그 run의 실패가 release를 막는다". `prepare_frontend_release.py` `download()`는 main push docs.yml run의 `packages` job conclusion만 본다. `packages`는 tools에 의존하지 않는다. 막는 것은 `release.md:82`의 수동 확인뿐이고 `frontend-artifact-update.md`에는 그런 확인이 없다. | 존재하지 않는 기계 gate를 잔여 위험 완화 근거로 내세운다(감사성). | (a) 문장을 수동 확인 기준으로 고치거나 (b) frontend artifact 절차에 같은 run의 `tools (windows-2025)` success 확인을 추가한다. |
| A-P3-11 | P3 | §9 300파일 규칙과 두 워크플로 주석 "PR branch에서 수동 실행". fork PR branch는 base 저장소에 없어 dispatch할 수 없고, dispatch는 merge commit이 아니라 branch head를 checkout한다. | 운영 혼선. | dispatch run URL을 PR 본문 검증 칸에 적고, fork PR은 유지자가 base 저장소 branch로 옮겨 실행한다고 적는다. |
| A-P3-12 | P3 | `docs/adr/README.md:23` ADR-003 상태 칸에 개정 미반영. design-brief D-03·D-18은 여전히 tools ubuntu+windows. | 색인·근거 문서 불일치. | 색인 상태에 "결정 2 CI 배치 개정(2026-12-17)", D-03·D-18 끝에 ADR-003 개정 노트 포인터(원문 보존). |

## disposition 정확성 지적

- B-P3-02는 `FIXED`이지만 agent-workflow CI 목록에 `common frontend`(check `frontend`) 추가는 반영되지 않았다(부분 반영). 최종 판단은 B가 한다.
- A-P2-02의 재검증 "CI"는 PR 본문 측정 전까지 NOT_RUN이다.

## 전체 delta 회귀

`workflow_dispatch`는 `contents: read`·secret 없음이고 concurrency group이 branch ref라 PR run과 상호 취소가 없다. push·pull_request 경로 동작은 그대로이며 docs.yml에는 dispatch가 없고 tools 분기 조건도 같다. docs.yml은 주석·notice만 바뀌었다. packages needs·artifact 계약, push 경로, 경로 필터 재포함은 유지된다. journal·index·ADR 상태 줄의 링크 오류는 0이다.

## 잔여 위험

300파일 초과 PR의 실행 누락은 운영 규칙에만 의존한다. Windows 전용 `--all` 회귀는 merge 뒤 main push에서 드러나고 프런트 제작본 경로는 사람이 tools 결과를 확인해야 한다. 실제 CI 시간과 경로 필터 skip은 관찰하지 못했다.
