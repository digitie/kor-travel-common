# T-502 gate 승격: `check_versions`·`kt_contrast`·`ux_lint`를 소비자별 2회 green 후 `enforce: fail`(common PR) + 승격 절차 runbook — 완료 (2026-12-30, PR #384)

- 상태: DONE
- 우선순위: P2
- Gate: CI
- 선행: T-403, T-103

## 목표

Phase 1~4에서 `report` 모드로 돌던 세 gate(`tools/check_versions.py`, `tools/kt_contrast.py`, `tools/ux_lint.py`)를 소비자별로 `fail`로 승격하는 절차를 runbook으로 고정하고, 승격 조건(해당 소비자 report 2회 연속 위반 0)을 충족한 소비자부터 common `versions.json`의 `consumers.<repo>.enforce`를 바꾸는 PR을 실제로 1회 이상 만든다. 강등(fail → report) 절차도 같은 runbook에 둔다.

## 고정 결정

- 모드 3단 `report → warn → fail`, 승격 권한은 common `versions.json`이 소유하고 앱 자율 선언은 기각: 브리프 D-07·D-30, ADR-008([ADR 색인](../adr/README.md)), [versions 규칙](../standards/versions.md).
- 승격 조건 = 지금 단계로 돈 해당 소비자의 CI가 2회 연속 위반 0(D-07, [versions 규칙 §3.5](../standards/versions.md)). `FLOATING_REF`·`BLOCKED`·`EXEMPT_EXPIRED`는 report 모드에서도 `::error::` 주석.
- `kt_contrast`는 report 기본 + 앱 `contrast-baseline.json`(미달 쌍 + `until`), 승격 후에도 **신규 미달만** fail: 브리프 D-12, [design-tokens 규칙](../standards/design-tokens.md).
- `ux_lint`는 채택 시점부터 `--base <sha>` diff-based fail + 전체 report(D-13·D-30). 이 task에서의 승격 대상은 "전체 report에 남은 위반을 모두 없앤 뒤 전체 fail 전환" 판정이다(지금 건수는 아래 "2026-12-25 — 앱별 위반 수"): [ux-guide](../standards/ux-guide.md).
- 소비자 워크플로는 common 재사용 워크플로를 태그/SHA로 호출하고 job `name:`을 유지(D-18); 단계는 common 레지스트리 값으로만 바꾸고, 앱이 고정한 common 커밋을 올릴 때 쓰인다.
- 근거: `docs/survey/cross/version-matrix.md` §7.4(봇 없이 "격차를 실패가 아닌 보고로" 내는 단계가 선행), `docs/survey/inventory/kor-travel-docker-manager.md` §8-18·19(fail-close 레지스트리 선례), 판정 보고서 `docs/plan/design-panel/judge-directive-fidelity.md` O12.

## 구현 범위

1. runbook `docs/runbooks/gate-promotion.md` 신설 + [runbooks README](../runbooks/README.md) 표에 행 추가. 절: 입력(소비자·도구·최근 2회 run URL) → 판정 표(2회 연속 위반 0, 만료 예외 0, `FLOATING_REF`/`BLOCKED` 0) → `versions.json` 변경 diff 규칙(승격 소비자 1곳 또는 도구 1종만) → 승격 PR 본문 항목 → 승격 후 첫 소비자 CI 확인 → 강등 조건·명령.
2. `enforce` 값의 도구별 분리 여부 확인: [versions 규칙](../standards/versions.md)이 정한 스키마를 따르고, 스칼라 1개뿐이면 `enforce.{versions,contrast,ux}` 형태로 확장하는 스키마 minor 변경을 이 task에서 제안한다. → 확장하지 않는다. 색 대비와 새 화면 위반은 단계와 상관없이 이미 막고, `enforce`는 의존성 검사에만 쓰인다([runbook](../runbooks/gate-promotion.md#무엇이-바뀌나)).
3. 첫 승격 PR: 조건을 가장 먼저 충족한 소비자(예상: forest 또는 weather. 의존성 실패 후보가 0이다)부터 `check_versions` → `kt_contrast` 순으로 승격. 2인 리뷰(`versions.json`은 비면제, D-04).
4. `tests/test_check_versions.py`에 `enforce: fail`일 때 exit 1·`report`일 때 exit 0 회귀 케이스가 없으면 추가.

## 범위 밖

- 소비자 저장소 워크플로 파일 수정(재사용 워크플로 호출 자체는 T-403).
- `exceptions[]` 신규 등록·`until` 연장 판단(분기 감사 T-506, 재평가 T-507).
- ux baseline 잔존 항목의 실제 코드 수정(각 앱 T-4xx).

## 예상 변경 파일

예정 경로는 존재·실행 증거가 아니다.

```text
docs/runbooks/gate-promotion.md            (신설)
docs/runbooks/README.md                    (행 추가)
versions.json                              (consumers.<repo>.enforce 값만)
docs/standards/versions.md                 (enforce 키 형태를 바꿀 때만)
tools/check_versions.py, tests/test_check_versions.py   (enforce 키 형태를 바꿀 때만)
docs/journal.md, docs/resume.md, docs/tasks/T-502-gate-promotion-enforce-fail.md
```

## 수용 기준

- runbook에 승격 판정 표·PR 본문 항목·강등 절차·"승격은 common PR만" 문장이 있고 다른 문서(D-07 정본)를 복제하지 않는다.
- 첫 승격 PR의 `versions.json` diff가 `consumers.<repo>.enforce` 값 외의 줄을 바꾸지 않는다.
- 승격된 소비자·도구마다 직전 2회 연속 위반 0인 CI run URL 2개가 evidence에 있다(같은 커밋의 재실행은 1회로 센다).
- 승격 후 해당 소비자 CI가 fail 모드로 1회 green이고 run URL이 evidence에 있다.
- 로컬에서 `check_versions.py --mode fail`이 해당 소비자 lockfile에 대해 exit 0이다.
- `EXEMPT_EXPIRED`·`FLOATING_REF`·`BLOCKED`가 승격 소비자에서 0이다.
- `kt_contrast` 승격 소비자는 `contrast-baseline.json`이 매니페스트 `contrast.baseline`에 등록돼 있고 신규 미달 0이다.
- 2인 리뷰 report가 [review archive](../reviews/README.md)에 있다.

## 검증 명령

```bash
python3 -B -X utf8 tools/check_versions.py --registry versions.json --manifest <consumer>/kor-travel-common.lock.json --mode fail; echo "exit=$?"
python3 -B -X utf8 tools/kt_contrast.py --tokens <consumer>/<override>.css --baseline <consumer>/contrast-baseline.json --mode fail; echo "exit=$?"
python3 -B -X utf8 -m unittest discover -s tests -p "test_check_versions.py"
gh run list --repo digitie/<consumer> --workflow versions-check -L 3 --json conclusion,url,headSha
python3 -B -X utf8 tools/validate_document_links.py
python3 -B -X utf8 tools/validate_plan.py
```

인자 이름은 [tools/README.md](../../tools/README.md)의 최종 인터페이스를 따른다. Git Bash에서 동일하게 실행한다.

## evidence

- 이 파일 하단 표: 소비자 × 도구 × (run URL 1·2, 승격 PR, 승격 후 run URL, exit code).
- `docs/journal.md` 최신 항목에 실행 명령·도구 버전·NOT_RUN 목록. 실행하지 못한 소비자는 `NOT_RUN(사유)`로 남기고 승격하지 않는다.

## rollback 또는 release 차단 조건

- 승격 뒤 앱의 CI가 이 검사 때문에 막히면 [runbook의 순서](../runbooks/gate-promotion.md#되돌리기)로 되돌린다.
- 2회 연속 green evidence가 없는 소비자를 승격한 PR은 merge하지 않는다.
- `enforce` 키 형태를 바꾸는 변경은 스키마 minor 상향 + `tests/test_check_versions.py` 통과 전에는 merge하지 않는다.

## 2026-12-25 — 앱별 위반 수

앱의 main에서 다시 셌다. 표와 기준 커밋은 [보고서](../reports/2026-12-25-openapi-exceptions-and-gates.md#5-앱별-위반-수)에 있다. 승격한 앱은 없다. 이번 실행은 로컬에서 돌린 것이라 "CI 2회 연속"에 넣지 않는다.

| 앱 | 의존성 실패 후보 | 화면 규칙(색 변수를 정하는 줄 제외) |
|---|---:|---:|
| forest | 0 | 0 |
| weather | 0 | 11 |
| map | 0 | 3 |
| geo | 0 | 64 |
| ktdm | 0 | 9 |
| concierge | 0 | 65 |
| transport | 0 | 55 |
| pinvi | 0 | 30 |

- [x] `check_versions`가 workflow의 여러 줄 문자열, constraints 파일, `.nvmrc`를 읽게 한다.
- [x] `ux_lint`가 앱의 `confirm()`, 설명 글의 `transition`, radius 토큰에서 계산한 값을 위반으로 세지 않게 한다.
- [x] 전체 검사에서 색 변수를 정하는 줄을 빼는 길을 정한다. 같은 파일의 화면 규칙은 계속 검사한다.
- [x] geo, weather, concierge의 CI에 공용 채택 검사를 붙인다. 세 앱의 main CI에서 `policy / check`의 "공통 적용"이 도는 것을 확인했다.
- [x] 앱 배포가 모두 끝난 뒤 forest부터 CI 실행 두 번을 확인하고 승격 PR을 만든다.
- [x] forest가 다음 채택 PR에서 common 커밋을 올린 뒤, `warn`으로 두 번 이어서 통과하면 `fail`로 올린다.

## 승격 기록

| 앱 | 단계 | CI 실행 1 | CI 실행 2 | 올린 뒤의 CI |
|---|---|---|---|---|
| forest | `report` → `warn` | [`e32514ff`](https://github.com/digitie/kor-travel-forest/actions/runs/51830065641) | [`9805aca1`](https://github.com/digitie/kor-travel-forest/actions/runs/51832934283) | [#62](https://github.com/digitie/kor-travel-forest/actions/runs/51911781974/job/160498505402) |
| forest | `warn` → `fail` | [#62](https://github.com/digitie/kor-travel-forest/actions/runs/51911781974/job/160498505402) | [#63](https://github.com/digitie/kor-travel-forest/actions/runs/52654867278/job/162948779231) | 새 정책 채택 뒤 확인 |

두 커밋은 내용이 다르고, 사이의 [`c09d5e3d`](https://github.com/digitie/kor-travel-forest/actions/runs/51831640245)도 통과했다. 세 실행 모두 잠금 파일 세 개에서 막을 것이 0이다. `9805aca1`의 세 잠금 파일은 `--mode fail`로도 통과했고, 화면 규칙의 전체 검사는 색을 정하는 파일에서만 나온다.

## 2026-12-30 색 선언 검사

전체 검사에서는 CSS 사용자 지정 속성의 정의만 제외한다. 변경분 검사는 등록한 토큰 파일의 정의에만 이 예외를 적용한다. 같은 파일이나 줄에 있는 실제 화면의 색 사용은 계속 검사한다. Forest의 두 번 연속 통과는 소비 앱의 새 핀으로 따로 확인한다.

## 2026-12-30 추가 확인 (PR #377)

Forest의 Python 잠금 검사를 warn → fail로 올린다. [#62](https://github.com/digitie/kor-travel-forest/actions/runs/51911781974/job/160498505402)와 [#63](https://github.com/digitie/kor-travel-forest/actions/runs/52654867278/job/162948779231)는 서로 다른 트리이며 각 실행에서 차단 대상과 만료 예외가 0건이다. 병합본은 중복으로 세지 않았다. 관리자 npm, 공개 웹 npm, Python 잠금은 각각 강제 모드에서 종료 0이다. npm은 이미 fail이다. 승격 후 CI는 Forest에서 새 정책을 채택한 뒤 확인한다. [두 검토 원문과 조치](../reviews/adversarial/2026-12-30-forest-gate.md)를 남겼다.

## 2026-12-30 최종 대조

Forest의 backend 잠금 검사를 차단으로 높이기 전에 서로 다른 두 버전의 실행에서 만료 예외와 차단 대상이 모두 0건인 것을 확인했다. [#62](https://github.com/digitie/kor-travel-forest/actions/runs/51911781974/job/160498505402)와 [#63](https://github.com/digitie/kor-travel-forest/actions/runs/52654867278/job/162948779231)를 각각 한 번만 집계했다.

승격 뒤 [Forest #65 정책 실행](https://github.com/digitie/kor-travel-forest/actions/runs/52695059708/job/163080783273)에서 backend 잠금이 `mode=fail`, 최종 판정은 `failing=0`이었다. 권장 버전과 다른 항목도 보고되므로 모든 항목이 권장 판정이라는 의미는 아니다. 이 PR의 검사 25개가 통과했고 병합본의 트리도 일치한다. [공용 검사 정책 #381](https://github.com/digitie/kor-travel-common/pull/381)과 [#383](https://github.com/digitie/kor-travel-common/pull/383)에서 신규 UX 위반과 처리 중 버튼의 초점 조건을 검증했다.
