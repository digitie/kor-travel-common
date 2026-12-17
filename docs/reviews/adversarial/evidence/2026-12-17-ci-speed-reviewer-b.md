# 공통 CI 속도 개선 검토 B — gate 정합

- 실행: 서브에이전트 Reviewer B, 2026-12-17T21:20:10+09:00–21:25:36+09:00, 읽기 전용
- 전달 입력: [검토 기준](2026-12-17-ci-speed-manifest.md)과 같은 내용(작성 당시 base hash 오기 `f3342f8bf` 포함)
- 관측 commit: `edbc1d5bc16e41f2256a5f658a3efe3d6a4e4911`(worktree HEAD·PR #247 headRefOid 일치), 실제 base `f3342f84d6a68a74c3b7f043539b74d2a221caf6`
- 격리: commit object-only. 미추적 manifest는 손대지 않았다.
- 최초 verdict: `CONDITIONAL`

## 실행·확인한 검증

- 오류 0: `validate_document_links.py`(1071), `validate_plan.py`(157), `check_versions.py --self-check`, `scan_secrets.py --base`·`check_prod_redaction.py --base`(7개 파일, 발견 0), `git diff --check`.
- rulesets `[]`, `main` protection 404. PR #247 check는 pending이며 `tools (ubuntu-24.04)`는 생성되지 않는다.
- NOT_RUN: 실제 CI 결과, 실측 시간 수치 재검증, actionlint·PyYAML 기계 파싱, 실제 GitHub 경로 필터 평가, full-tree scan과 npm·uv.

## Findings

| ID | 심각도 | 위치·근거 | 실패 형태 | 권고 |
|---|---|---|---|---|
| B-P1-01 | P1 | ADR-003 결정 2(14행), `dev-environment.md` 8·78행(같은 파일 7행만 수정), `ci-deploy.md` 120행 CI-10, `architecture/packages.md` 156행, `standards/licensing.md` 137·217행, `standards/ux-guide.md` 208행, design-brief D-03·D-18. AGENTS §4 우선순위상 accepted ADR이 standards보다 위인데 개정되지 않았다. §6-5·§3 위반. | 정본 순서대로 읽는 agent가 Ubuntu 매트릭스를 되돌리거나 PR을 ADR 위반으로 판정한다. 같은 파일 7행과 8행이 반대로 말한다(원문의 "4행"은 hunk 위치 오독으로 post-fix 재검토에서 B가 7행으로 정정). | ADR-003 결정 2에 2026-12-17 개정 노트를 달고 나열한 줄을 정정·링크한다. |
| B-P2-01 | P2 | §9 `python-package` 행 "push `main`·`codex/release-*`", 내용 "starlette 0.4x/1.6 매트릭스". 실제 push는 `main`뿐이고 job은 `recovery`(3.11/3.13)·`ops-postgres`다. 트리거 불일치는 base부터 있었고 이번 commit이 다시 적었다. ADR-014 문단은 release push 실행을 요구한다. | release 담당자가 release merge SHA의 python-package green을 찾지만 run이 없다. | 표를 실제로 고치고 ADR-014 미충족을 `NOT_RUN`으로 명시하거나 별도 task로 링크한다. |
| B-P2-02 | P2 | 계약(§9)과 필수 check 목록 변경에 task·journal·evidence가 없다. branch-protection 절차 1단계(변경 전 조회)·5단계(task evidence, 미실행 시 `NOT_RUN(문서만 작성)`)가 빠졌다. `bd308c4`의 조기 실패 순서를 되돌린 결정도 기록이 없다. | 감사자가 필수 목록 변경 이유와 근거를 추적하지 못한다. | journal 항목과 evidence에 측정 run 링크, `rulesets=[]`, `NOT_RUN(ruleset 없음, 문서만 갱신)`, bd308c4 되돌림 사유를 남긴다. |
| B-P3-01 | P3 | `branch-protection.md` 18행이 python-package를 "존재"와 "아직 없음"으로 동시에 다룬다. 워크플로 이름과 실제 check 이름(`recovery (3.11)`·`recovery (3.13)`·`ops-postgres`·`frontend`)을 혼동한다. | 잘못된 check 이름 등록. | 옛 문장을 정리하고 실제 check 이름으로 적는다. |
| B-P3-02 | P3 | agent-workflow §7에 `common frontend`가 없고, 경로 필터로 check가 없을 때 `NOT_RUN`을 어디에 기록하고 merge 가능한지 정해지지 않았다. | 운영 혼선. | "PR 본문 검증 칸에 `NOT_RUN(경로 무관: <workflow>)` 기록, merge 차단 아님, 근거 §9"를 추가한다. |
| B-P3-03 | P3 | Windows에서 실제 트리 `--all`(symlink·junction, 미추적 파일, vendor tgz 재귀)은 main·release push에서만 돈다. 삭제만 있는 PR은 summary에만 NOT_RUN이 남는다. Linux 전체 트리 검사와 Windows unittest가 완화한다. | Windows 전용 `--all` 회귀가 merge 뒤 main push에서야 드러난다(복구 가능). | 수용하되 §9나 evidence에 잔여 위험을 적는다. |

## 공격했으나 finding이 없는 시나리오

- base `tools (ubuntu-24.04)`의 모든 검사가 다른 Linux job에서 돈다(aliases·SPDX·npm 도구·validator·unittest·redaction → docs, versions self-check → check-versions, `scan_secrets --all` → secret-scan).
- release 경로: `packages`는 `needs: [secret-scan, check-versions]`를 유지하고 `prepare_frontend_release.py` 계약은 그대로다. docs.yml에는 경로 필터가 없고 push의 Windows는 `--all`이다.
- needs 제거의 보안 영향: `pull_request`에는 secret이 없고 `persist-credentials: false`, `npm ci --ignore-scripts`다. secret-scan 선행은 보안 경계가 아니었고 잃는 것은 조기 실패로 아끼던 runner 비용뿐이다.
- 스크립트는 `BASE_SHA`가 비거나 `git diff`가 128이면 fail-closed다.
- 경로 필터 교차 입력은 모두 재포함됐다. check 이름을 참조하는 워크플로·도구·ruleset이 없다. npm cache는 PR ref 범위로 격리된다. §9 표의 step 순서는 워크플로와 일치한다.
