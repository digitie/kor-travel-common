# 2026-12-17 공통 CI 속도 개선 post-fix 재검토

- Review ID: 2026-12-17-ci-speed-post-fix
- 최초 리뷰: [공통 CI 속도 개선](2026-12-17-ci-speed.md)
- 1차 post-fix commit: `2e953934f95f8c5c74bfba1605711512b432a36e`
- 2차 post-fix commit: `6c7aaf8c75f407b9bd976e1c36da92a884e4e6bc`(조정 요청: PR 전용 취소, 재사용 guard npm 캐시)
- 3차 post-fix commit: `c2841181caf0bf6f7867b47d0e663f5b8df60b53`(2차 재검토 finding 반영), 두 reviewer 확인은 §4
- closure: verdict·index만 기록한 다음 commit(review closure artifact)
- 상태: `COMPLETE`

## 1. 재검토 원본

| 회차 | Reviewer A | Reviewer B |
|---|---|---|
| 1차(2e95393) | [A](evidence/2026-12-17-ci-speed-post-fix-reviewer-a.md) `CONDITIONAL` | [B](evidence/2026-12-17-ci-speed-post-fix-reviewer-b.md) `PASS` |
| 2차(6c7aaf8) | [A](evidence/2026-12-17-ci-speed-post-fix-02-reviewer-a.md) `CONDITIONAL` | [B](evidence/2026-12-17-ci-speed-post-fix-02-reviewer-b.md) `PASS` |

두 reviewer는 1차 원본 확정 뒤에만 상대 원본을 읽었다. 최초 finding은 모두 1차에서 해결로 재확인됐다(A-P2-02는 주석, B-P2-01은 트리거 범위).

## 2. 재검토 finding 반영

| Finding | 상태 | 변경 | 반영 commit |
|---|---|---|---|
| A-P2-11 | `FIXED` | §9 Windows 잔여 위험을 실제 gate(release 수동 확인, `prepare_frontend_release.py`는 `packages`만 확인)로 정정 | 6c7aaf8, A 2차 재확인 |
| A-P3-11 | `FIXED` | dispatch run URL 기록, branch head 검사, fork PR 처리 | 6c7aaf8, A 재확인 |
| A-P3-12 | `FIXED` | ADR 색인 상태 칸, design-brief D-03·D-18 포인터(원문 보존) | 6c7aaf8, A·B 재확인 |
| B-P3-11 | `FIXED` | python-package 설명을 실제 job으로 정정(§9·packages.md·dev-environment) | 6c7aaf8, B 재확인 |
| B-P3-12 | `FIXED` | 통합 report hash·수치·한정 표기, Windows 실측은 §3 | 6c7aaf8 + 3차 |
| B-P3-13 | `FIXED` | manifest 정정 표기, B 원본 7행 정정 주석 | 6c7aaf8, B 재확인 |
| B-P3-14 | `FIXED` | §9 트리거 칸 `workflow_dispatch` | 6c7aaf8, B 재확인 |
| A-P2-21 | `FIXED` | selftest 주석과 §9에서 push 비취소 보장을 빼고 재사용 워크플로의 ref별 취소를 명시(재사용 동작은 소비자 영향으로 불변) | 3차 |
| A-P3-21 | `FIXED` | agent workflow CI 목록에 `common frontend` 추가 | 3차 |
| B-P3-21 | `FIXED` | 이 report, §3 실측(3차), index 결과·§4 verdict(closure) | 3차 + closure, B 3차 재확인 |
| B-P3-31 | `FIXED` | closure에서 §4 verdict, 통합 report 최종 verdict, index 결과 기록 | closure |
| B-P3-22 | `FIXED` | docs.yml group을 모든 push commit별로(`codex/release-*` 포함) 변경, §9 정정 | 3차 |
| B-P3-23 | `FIXED` | CHANGELOG에 guard npm 캐시 항목, §9의 재사용 guard 문장 제거 | 3차 |
| B-P3-24 | `FIXED` | `docs/evidence/releases/frontend-artifact-update.md`에 같은 run의 `tools (windows-2025)` 확인 한 줄 | 3차 |

## 3. CI 실측(1차 post-fix commit 2e95393, PR #247)

docs·python-package·common frontend·workflows selftest 모두 success. job 실행 시간(queue 제외): `tools (windows-2025)` 419초, 그중 비밀·운영 정보 `--base` step 53초(이전 `--all` 포함 정적 정책 step 191–283초), npm 설치 94초(PR 첫 실행이라 cache 미적중), 도구 검증 236초. `docs` 258초, `packages` 349초, `secret-scan` 64초, `check-versions` 7초, `frontend` 173초, `recovery` 191·210초, `ops-postgres` 68초. 같은 시각 queue는 1,600–3,900초였다(계정 러너 포화). 경로 필터로 skip되는 PR은 이 PR이 `.github/**`를 바꿔 관찰하지 못했다(`NOT_RUN(대상 PR 없음)`).

## 4. 3차 확인

| Reviewer | 확인 commit | 범위 | verdict | 잔여 위험 |
|---|---|---|---|---|
| A | `c2841181caf0` | A-P2-21·A-P3-21과 3차 delta 회귀(링크 1079 오류 0, `git diff --check`) | `PASS`, 새 finding 없음 | 300파일 초과 PR 운영 규칙 의존, Windows 전용 `--all` 회귀는 main push에서 드러남 |
| B | `c2841181caf0` | B-P3-21~24와 3차 delta 회귀(링크 1079·plan 157 오류 0, `--base` 비밀·운영 정보 9개 파일 발견 0) | `PASS`, B-P3-31(closure 기록)만 | python-package release push `NOT_RUN`(기존) |
