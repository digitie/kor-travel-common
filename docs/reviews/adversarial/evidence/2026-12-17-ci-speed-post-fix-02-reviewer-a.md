# 공통 CI 속도 개선 2차 post-fix 재검토 A — 워크플로 의미론

- 실행: Reviewer A(같은 서브에이전트 재개), 2026-12-17T23:01:10+09:00–23:02:30+09:00, 읽기 전용, GitHub API 미호출
- 확인 commit: `6c7aaf8c75f407b9bd976e1c36da92a884e4e6bc`(parent `2e953934f95f…`). `git diff 2e95393 6c7aaf8`·`git show`, worktree HEAD 6c7aaf8·미추적 없음 확인
- 검증: `validate_document_links`(1077, 오류 0). NOT_RUN: 실제 CI, actionlint, 소비자 저장소 guard 호출 관찰
- verdict: `CONDITIONAL`(A-P2-21 정정 시 PASS)

## 지난 finding 재확인

| ID | 결과 |
|---|---|
| A-P2-11 | 해결 — §9가 수동 green 확인과 `packages`만 보는 `prepare_frontend_release.py`, 같은 run의 `tools (windows-2025)` 확인을 사실대로 적는다 |
| A-P3-11 | 해결 — run URL 기록, dispatch는 branch head 검사, fork PR 처리 |
| A-P3-12 | 해결 — ADR 색인 상태 칸과 D-03·D-18 포인터 |

## 새 finding

| ID | 심각도 | 위치·근거 | 실패 형태 | 권고 |
|---|---|---|---|---|
| A-P2-21 | P2 | `workflows-selftest.yml` 25–28행 주석, §9 '동시 실행' 문단. selftest가 호출하는 `versions-check.yml`(33–35행)·`docs-check.yml`(45–47행)·`contrast-check.yml`(45–47행)은 `common-<x>-${{ github.repository }}-${{ github.ref }}-${{ inputs.name }}`, `cancel-in-progress: true`인 자체 concurrency를 가진다. 호출 안에서 `github.ref`는 `refs/heads/main`이라 바깥 group을 sha별로 바꿔도 안쪽 group은 같다 | main 연속 push(.github·tools·tests/fixtures 경로)에서 두 번째 run의 내부 job이 첫 run의 versions·docs·contrast job을 취소해 첫 commit의 selftest가 cancelled로 남는다. release gate와 무관하지만 문서 보장이 거짓이고 main commit별 selftest 증거가 사라질 수 있다 | (a) 주석·§9에서 selftest를 빼고 내부 재사용 워크플로의 per-ref 취소를 명시(권장). (b) 재사용 concurrency에 sha 성분 추가는 소비자 동작 변경이라 범위 밖 |
| A-P3-21 | P3 | 통합 report B-P3-02가 여전히 `FIXED`. `agent-workflow.md` 239행 CI 목록에 `common frontend`(check `frontend`)가 없다 | disposition 과장 | '부분 반영'으로 고치거나 목록에 추가. 최종 판단은 B |

## 조정자 요청 변경의 회귀

1. concurrency: 표현식 `cancel-in-progress`는 지원된다. PR은 `workflow-PR번호-latest`로 같은 PR의 이전 실행만 취소한다. dispatch는 `workflow-refs/heads/<branch>-latest`이고 취소하지 않는다(세 번째 대기 교체는 GitHub 기본 동작). push는 sha별이라 python-package·common frontend의 main 실행끼리 취소하지 않는다(selftest만 A-P2-21 예외). workflow 이름은 서로·재사용 group과 겹치지 않는다.
2. guard `cache: npm`: inputs·outputs 불변. setup-node는 `path: common` checkout 뒤라 `common/package-lock.json`이 있고 `job.workflow_sha == common-ref` 강제로 워크플로와 lock은 같은 commit이다. workflow_sha가 비고 lock 없는 오래된 ref면 setup-node가 hard fail(fail-closed). `npm config get cache`는 workspace 루트에서 돌고 소비자는 `consumer/` 아래라 `~/.npm`을 쓴다. 캐시에는 common lock 패키지와 npm 전역 설치분만 들어가고 소비자 private 패키지는 없다. 캐시는 호출 저장소 범위, PR ref 격리, `npm ci` integrity 검증으로 common 자체 job과 같은 신뢰 모델이다. matrix 동시 저장 충돌은 info 로그(미검증 기억). 경로 미존재 post-save 경고는 이미 실패한 job에서만 생긴다. "소비자가 새 `common-ref`로 올릴 때 적용"은 정확하다.
3. §9 '동시 실행'은 A-P2-21 부분을 빼면 정확하다(docs PR ref 취소, main sha별, `codex/release-*` branch별 최신).

## 잔여 위험

300파일 초과 PR의 실행 누락은 운영 규칙 의존, Windows 전용 `--all` 회귀는 main push에서 드러남, 소비자 저장소 cache 저장 annotation 미실측.
