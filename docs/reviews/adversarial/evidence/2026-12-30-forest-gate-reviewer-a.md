# Forest 정책 검토 A 원본

원문에 적힌 파일명은 격리 시험에서만 쓰인 상대 경로다. 원문의 SHA-256은 `7536137769cb5f17fa87ff546b4eb61a23d36ae7b5006e2d96f16bc066fb0cf5`다.

````text
# T-502 · Common #377 · Forest 의존성 승격 독립 리뷰 A

**승격 자격 및 제안한 한 줄의 판정은 PASS.** 서로 다른 두 트리에서 현 단계의 차단 후보가 연속 0건이다. #63 원본 잠금 3개로 강제 모드와 기본 모드 모두 통과했고 오류 대조군은 의도대로 차단했다. **현재 #377 통합 판정은 CONDITIONAL.** 이 리뷰는 병합 승인이나 T-502 종료 증명이 아니다.

- Review ID `2026-12-30-t502-forest-377` · FULL · Reviewer A · 실행 ID `forest502a-20261230T111227+0900-0feda86` (이번 실행의 로컬 식별자). 전문 영역은 의존성 판정, 연속 CI 근거와 우회 가능성이다. 독립 원본 상태 COMPLETE. 다른 리뷰어 결과를 열지 않았다.
- 2026-12-30 KST 11:12:27 ~ 11:17:16. 요청자는 #377 조정 담당자. [검토 규칙](common/docs/reviews/README.md), [agent workflow §5](common/docs/runbooks/agent-workflow.md), [승격 절차](common/docs/runbooks/gate-promotion.md), [versions §3.4~3.5](common/docs/standards/versions.md), [T-502](common/docs/tasks/T-502-gate-promotion-enforce-fail.md)를 기준으로 삼았다.
- 전달 입력 원문

> Independently verify T502 Forest warn -> fail eligibility for #377 per record30/docs/runbooks/gate-promotion.md. Read-only, review exact change record30@0feda86 versions.json consumers.kor-travel-forest.enforce only warn->fail, test it in separate scratch ext4 under metrics30/forest502a, run all 3 check_versions --mode fail on Forest #63 and review logs evidence #62 final + #63 (jobs 160498505402,162948779231,162954047751). Verify 2 distinct trees, all gate conditions, note issues. Save review report with times, SHAs, SHA256 proposed versions, ID and dispositions per docs/reviews conventions in metrics30/forest502a/results.md. Do not modify repos, push or deploy. WSL Ubuntu-26.04 ext4 exclusively.

## 기준선과 격리

- [#377](https://github.com/digitie/kor-travel-common/pull/377) 조회 시 head 및 제안의 base `0feda86cfdf19853cf2bf7d02d100c41f708f23a`, tree `d77c0b3edaa33e9b1ed6ccd19fba7fb39c907c35`, 해당 base의 parent `8e1820f94291cf737fcc0b9ea180770779f523fb`. 별도 candidate commit·post-fix commit은 없다. 후보는 이 base에 [정확한 diff](proposal.diff)를 적용한 파일로 한정한다.
- [변경 전](base.json) SHA-256 `e78c9f4b15cc55dcbb0da20de3ed5dbce4fabb61c41f1daf3c355ea3624f13bd`
- [제안 versions.json](common/versions.json) SHA-256 **`acee66088f88d74e17a6be989cc156aa8a009f590f3db589fab1106b5ddfb519`**
- 2259행 `consumers.kor-travel-forest.enforce`의 `warn` → `fail`만 바뀐다. 바이트와 파싱한 객체를 모두 대조했다. 단계 건너뛰기 없음. 기존 `clean_runs` 키 없음. 별칭·다른 앱·예외·판정 임계값 불변.
- Ubuntu-26.04 WSL2. 소스와 scratch는 findmnt ext4. 시작·종료 시 record30의 porcelain 6행은 검토와 무관한 기존 문서 변경이다. Forest는 0행이었다. 실제 입력은 고정 Git 객체를 git archive로 추출했다. [전체 blob 대조](verify.py)에서 Common 2,942개, Forest 749개가 변경 전 원본과 일치했다. 종료 시 제안 파일만 별도 기대값으로 대조해 불일치 0개. Forest의 별도 지도 gitlink는 초기화하지 않았다. 해당 경로에는 검사할 잠금이 없다.
- 사용자 지시에 따라 저장소·Git에 쓰지 않고 독립 복사본을 사용했다. 검사 시 bwrap으로 입력을 읽기 전용, 네트워크를 차단하고 scratch 출력만 허용했다. 원격은 GitHub GET으로 실행·job·로그·커밋·PR과 기존 핀 확인에 한정했다. 원시 로그는 메모리에서만 읽고 [선별 근거와 로그 SHA-256](jobs.json)을 남겼다. 원본에 대한 detached worktree 생성은 하지 않았다.

## 실행 순서와 트리

[PR head·병합 대조](prs.tsv)와 [Common adoption 연속 실행 목록](runs.tsv)을 확인했다. 전체 로그의 실제 checkout 두 SHA, job과 run의 head, 원격 Git commit의 tree를 대조했다. 로컬에 있는 #62 양쪽과 #63 head의 tree는 git rev-parse로도 일치했다. #63 병합은 원격 Git commit 객체로 확인했다.

| 실행과 dependencies job | Forest SHA | tree | 판정 |
|---|---|---|---|
| [276 · #62 최종](https://github.com/digitie/kor-travel-forest/actions/runs/51911781974/job/160498505402) | `93a8ad7b0d633d250c11e645a4d52f5c0536236f` | `84b8a287827e4933fd9f9961be34b2a8e7c65ecd` | 성공 ① |
| [277 · #62 main](https://github.com/digitie/kor-travel-forest/actions/runs/51913193439/job/160502986610) | `160c2dba24c443943d3f9aeb2ff874d064b5ba33` | `84b8a287827e4933fd9f9961be34b2a8e7c65ecd` | 성공, ① 중복 |
| [278 · #63 최종](https://github.com/digitie/kor-travel-forest/actions/runs/52654867278/job/162948779231) | `f4b2fa320836cde5533e06583c48332d6757e343` | `795ff3d07f3ebd16d3f72f4f72c6bef6ccfca376` | 성공 ② |
| [279 · #63 main](https://github.com/digitie/kor-travel-forest/actions/runs/52656481694/job/162954047751) | `02a3eaa0cc6cbe45f6d0635ccba1e980fa2d9064` | `795ff3d07f3ebd16d3f72f4f72c6bef6ccfca376` | 성공, ② 중복 |
| [280 · 후속 PR](https://github.com/digitie/kor-travel-forest/actions/runs/52657076537/job/162956016803) | `1c44c26e88c74d92033ad9c5edfc7a7f3968c96b` | `e0c97fbd5d23feafe5cd4ae854d4df91347ac851` | 추가 성공, 요청한 두 트리 계산에서 제외 |

- #62와 #63의 대표 근거는 276과 278이다. 중간 277도 확인했으므로 실패로 횟수가 초기화되지 않았다. 가장 최근 두 트리를 요구해도 279·280이 충족한다. 278·279만 묶으면 한 트리다.
- 276·277은 Common `265d47d2120295f576ae13cfbdffefcd3d78fd9a`, 278~280은 `27b878aba72911037e67d093e4f17a7f1b2ff7be`를 체크아웃했다. 양쪽 registry 모두 Forest warn. 5회 모두 attempt 1, run·job 및 job의 각 step 성공. [읽기 스크립트](evidence.py)로 원본 15행을 파싱하고 [교차 검증](cross.py)했다. 기존 잘린 발췌본에서 빠진 항목을 0으로 가정하지 않았다.
- 두 PR의 workflow 차이는 공용 SHA 갱신뿐이다. [#63 workflow](forest/.github/workflows/common-adoption.yml)와 [정책](forest/kor-travel-common.policy.toml), 채택 매니페스트의 잠금 세 경로가 일치했다. 앱의 모드 강제, 검사 비활성화, 잠금 삭제나 예외 추가 없음. npm은 원래 fail이며 단계 판단에는 backend 줄을 썼다.

## 로컬 검증과 반례

[run.sh](run.sh)로 Python 3.14.4 환경에서 제안 registry를 사용했다. 아래 결과는 각 job과 로컬 양쪽에서 동일했다. [요약 JSON과 종료 코드](output/)에서 강제 3회와 자동 3회 모두 exit 0을 확인했다.

| Forest #63 잠금 경로 | CI 모드 | OK | NOT_RECOMMENDED | 강제 / 자동 |
|---|---|---:|---:|---|
| packages/kor-travel-forest-admin/frontend/package-lock.json | fail | 46 | 1 | [0](output/fail-admin.json) / [0](output/auto-admin.json) |
| packages/kor-travel-forest-web/package-lock.json | fail | 43 | 1 | [0](output/fail-web.json) / [0](output/auto-web.json) |
| backend/uv.lock | warn | 9 | 11 | [0](output/fail-backend.json) / [0](output/auto-backend.json) |

`BELOW_FLOOR`, `ABOVE_MAX`, `BLOCKED`, `FLOATING_REF`, `EXEMPT_EXPIRED`, `NO_LOCK`, `NO_ENGINES` 및 유효 `EXEMPT` 모두 각 행에서 0. 권장 버전 차이 13건은 §3.4의 비차단 항목이다. 자동 3회의 mode_source는 모두 `versions.json consumers.kor-travel-forest.enforce`, mode는 fail이다.

```bash
cd ~/dev/wsl-builds/common-30/metrics30/forest502a
bash run.sh
bash adopt.sh
python3 -B cross.py
# run.sh 내부에서 common 디렉터리를 기준으로 실행한 명령
cd common
for dir in backend packages/kor-travel-forest-admin/frontend packages/kor-travel-forest-web; do
  python3 -B -X utf8 tools/check_versions.py "../forest/$dir" --repo kor-travel-forest --mode fail --no-step-summary
done
```

[실제 dependencies 함수 대조](output/adopt.log)에서 원본 #63은 기존·후보 모두 통과했고 backend만 warn → fail로 바뀌었다. [별도 대조군](adopt.py)은 복제본의 backend/pyproject.toml에서 requires-python 한 줄만 제거했다. NO_ENGINES 1건이 기존에는 통과하고 후보에서는 Dependency policy failed로 차단됐다. 강제 옵션만으로는 드러나지 않는 무효 설정 가능성을 점검했다.

## 지적과 disposition

**P0 0 · P1 0 · P2 0 · P3 1 (관련 기록).** 제안한 한 줄 자체에는 지적이 없다.

- **A-P3-01 · OPEN** — 기준 [T-502](common/docs/tasks/T-502-gate-promotion-enforce-fail.md) 102·108·118행에는 기존 승격 후 NOT_RUN 및 첫 warn만 확인했다는 설명이 남아 있다. [#377 본문 조회](common-pr.tsv) 시점에도 276·278의 실행 ID가 없었다. 그대로 두면 후속 채택과 신규 승격 근거를 추적할 수 없다. #377 담당자는 병합 전 기존 행의 후속 CI를 276으로 고치고 새 warn → fail 행과 PR 본문에 276·278 링크 및 3개 exit 0을 명시한다. 277·279는 중복 확인, 280은 보강 근거로 남긴다. CHANGELOG에 승격 한 줄도 추가한다. 실제 수정 후 재확인이 필요하다.

**남은 필수 절차** — 별도 후보 커밋이 없으므로 지금은 제안 파일에 대한 독립 사전 검토다. 실제 커밋에서 이 SHA-256과 한 줄 diff를 맞추고 동일 기준선의 두 독립 리뷰·원본·통합 disposition·색인과 필수 CI를 확인해야 한다. 전체 #377과 다른 앱, 대비·UX 전체 승격은 범위 밖이다. 병합 후 Forest가 새 Common SHA를 고정한 CI에서 backend/uv.lock의 `mode=fail`과 성공 URL을 원장에 남길 때까지 승격 후 검증은 **NOT_RUN**이다. 279·280은 모두 warn이므로 이를 대신할 수 없다.
````
