# 공통 CI 속도 개선 검토 A — 워크플로 의미론

- 실행: 서브에이전트 Reviewer A, 2026-12-17T21:19:58+09:00–21:25:42+09:00, 읽기 전용
- 전달 입력: [검토 기준](2026-12-17-ci-speed-manifest.md)과 같은 내용(작성 당시 base hash 오기 `f3342f8bf` 포함)
- 관측 commit: `edbc1d5bc16e41f2256a5f658a3efe3d6a4e4911`, 실제 base `f3342f84d6a68a74c3b7f043539b74d2a221caf6`(`edbc1d5~1`)
- 격리: commit object-only. 측정 1건만 worktree(HEAD = edbc1d5)에서 실행했고 전후 상태는 미추적 manifest 1개로 같았다.
- 최초 verdict: `CONDITIONAL`

## 실행·확인한 검증

- `tools/scan_secrets.py --base f3342f84…`: 7개 파일, exit 0, 36.3초. `check_prod_redaction.py --base …`: exit 0, 44.0초. `_scan.policy()` 단독 34.5초.
- `gh pr checks 247`: 모두 pending. `rules/branches/main` → `[]`, `branches/main/protection` → 404.
- 교차 입력은 `git grep`으로 조사했다.
- NOT_RUN: 실제 GitHub 경로 필터 평가, `'**'`의 dotfile 매칭(루트 dotfile·`.github/**`는 명시 재포함), `--all` 시간, docs job의 10분 timeout 여유.

## Findings

| ID | 심각도 | 위치·근거 | 실패 형태 | 권고 |
|---|---|---|---|---|
| A-P1-01 | P1 | ADR-003:14, design-brief D-03(29행)·D-18(94행), `architecture/packages.md:156`, `dev-environment.md:8`·`:78`, `standards/licensing.md:137`·`:217`이 여전히 "`tools` job이 ubuntu+windows 매트릭스로 보증"이라고 쓴다. AGENTS는 결정 변경 시 ADR을 먼저 고치라고 요구한다. | 감사자·에이전트가 accepted ADR을 근거로 사라진 `tools (ubuntu-24.04)`를 찾거나 ruleset에 등록해 PR이 영구 대기한다. SPDX 검증 위치를 잘못 기록한다. | 같은 PR에서 "Linux는 `docs` job, Windows Tier 2는 `tools (windows-2025)`"로 갱신하고 ADR-003·D-03에 개정 기록을 남긴다. |
| A-P2-01 | P2 | `frontend.yml`·`python-package.yml`의 `on.pull_request.paths`, §9 "기본은 실행". GitHub 경로 필터는 diff의 처음 300개 파일만 평가한다. docs 파일은 1380개다. | docs·루트 md가 300개 이상 바뀌고 py·ui 변경이 섞인 PR에서 두 워크플로가 실행되지 않고 merge될 수 있다(필수 check 아님). main push에서 사후 검출된다. | §9에 한계를 적고 대량 PR에서 `workflow_dispatch`·분할 운영 규칙을 둔다. 또는 job 내 판정 + `NOT_RUN` 기록. |
| A-P2-02 | P2 | `docs.yml` tools의 `--base` step 주석. `_scan.py` `policy()`(303–369행)는 allowlist의 `!/` member 항목 때문에 선택 집합과 무관하게 outer archive를 재귀 해제한다. 실측 `--base` 36초 중 `policy()` 34.5초. | 기대한 Windows 단축이 대부분 나오지 않고, PR에서 Windows working-tree 모드(미추적 파일·symlink·junction 경로)를 실제 트리로 검증하지 않게 된다. 안전 회귀는 없다. | CI에서 전후 시간을 측정해 근거를 남기고, 효과가 작으면 되돌리거나 주석을 고친다. 도구의 lazy 검증은 별도 task. |
| A-P2-03 | P2 | `ci-deploy.md` §9 `python-package` 행 "push `main`·`codex/release-*`". 실제 push 트리거는 `main`뿐이다(base부터 존재, 이번 commit이 행을 고치며 유지). ADR-014 문단과도 충돌한다. | release branch에서 python-package가 돈다고 오인한다. | 행을 `push main`으로 고치고 release 경로 `NOT_RUN`을 명시하거나 별도 task로 트리거를 추가한다. |
| A-P3-01 | P3 | 삭제만 있는 PR의 `git diff --quiet` 분기. summary에만 `NOT_RUN`을 쓰고 success로 끝난다. 전체 트리는 같은 run의 Linux job이 맡는다. | check가 초록으로 보인다. | 수용 가능. `::notice::` 병행 권장. |
| A-P3-02 | P3 | `branch-protection.md:18`. `python-package`·`common frontend`는 워크플로 이름이고 실제 check는 `recovery (3.11)`·`recovery (3.13)`·`ops-postgres`·`frontend`다. "아직 없는 packages·python-package" 문장은 낡았다. | job ID·check 이름 혼동. | 실제 check 이름으로 적고 낡은 문장을 정리한다. |
| A-P3-03 | P3 | manifest base `f3342f8bf`는 해석되지 않는다. | 기준선 재현 실패. | `f3342f84d6…`로 정정한다. |

## 공격했으나 finding이 없는 시나리오

- 경로 패턴 순서·부정: 나중 매칭 우선 규칙에 맞다. `*.md`는 루트만 제외하고 재포함 뒤 재제외가 없다. push에는 필터가 없다.
- frontend 교차 입력(`docs/standards/frontend-libraries.md`, `ops/redaction.json`, `tests/ops/*_vectors.json`, `versions.json`, `frontend-dependencies.json`, `eslint.config.mjs`, `.npmrc`, `.nvmrc`, `vendor/**`, `templates/**`, `tests/*.mjs`, `tests/fixtures/**`, `tools/*.mjs`)이 모두 포함된다.
- python 교차 입력은 `packages/ui/src/ops-contract.schema.json` 하나이며 재포함된다.
- docs·tools의 `needs` 제거: 예전에는 secret-scan 실패 시 skipped가 되어 오히려 통과로 보일 수 있었다. `packages`는 needs를 유지하고 `prepare_frontend_release.py` 계약은 그대로다.
- Linux 커버리지 이전: aliases·SPDX → docs, versions self-check → check-versions, `scan_secrets --all` → secret-scan, redaction·npm 도구·validator·unittest → docs. `check_spdx`는 `node_modules`를 제외한다.
- `--base` 의미: 2-dot ACMT HEAD blob 검사, 정책은 HEAD 스냅샷. 낡은 base는 과잉 검사만 만들고, 해석 실패는 도구 exit 2로 fail-closed다. fork PR도 `fetch-depth: 0`이다.
- `setup-node` `cache: npm`: 루트 lockfile이 있고 PR cache는 격리된다.
- 원격 ruleset이 없어 check 이름 변경으로 PR이 영구 대기하지 않는다.
