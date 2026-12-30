# T-506 분기별 cross-repo drift 감사 runbook + 첫 실행 + 조사 기준 커밋 갱신 절 — 완료 (2026-12-30, PR #384)

- 상태: DONE
- 우선순위: P2
- Gate: 문서 검증
- 선행: T-012
- 외부 선행: 없음

## 목표

7개 소비자와 common 사이의 drift(버전 격차·만료 예외·매니페스트 불일치·OpenAPI 예외 review 도래·contrast/ux baseline 잔존·npm 소비자 우회 패치·provider SHA 변화)를 분기마다 같은 절차로 감사하는 runbook을 만들고 첫 실행 결과를 남긴다. 같은 실행에서 조사 문서(`docs/survey/`)의 기준 커밋을 갱신한 새 절을 추가한다(본문 불변).

## 고정 결정

- 조사 문서는 분기 감사(T-506) 때 기준 커밋을 갱신한 **새 절로만** 확장: 브리프 D-33; [documentation maintenance](../runbooks/documentation-maintenance.md) §2 "조사 기준 커밋 갱신" 행; `docs/survey/README.md` §8 갱신 규칙.
- drift·EXEMPT·enforce 전환 수는 분기 보고 지표(D-28); 이 task의 감사 report가 T-503 보고서의 원천이 된다.
- `exceptions[].until` 필수, `EXEMPT_EXPIRED`는 report 모드에서도 `::error::`: 브리프 D-07, [versions 규칙](../standards/versions.md).
- OpenAPI 예외 레지스트리 항목은 `review` 날짜 필수: 브리프 D-14, [openapi 규칙](../standards/openapi.md).
- `docs/integration-map.md`는 `tools/collect_manifests.py` 생성물(수기 편집 금지): 브리프 D-19, ADR-010([ADR 색인](../adr/README.md)).
- 근거: `docs/survey/cross/version-matrix.md` §7.4(봇 부재·수동 갱신 관행), `docs/survey/cross/ci-deploy.md` §4(`consumer-smoke` pinned SHA), 판정 보고서 `docs/plan/design-panel/judge-directive-fidelity.md` M-12(재조사 주기).

## 구현 범위

1. runbook `docs/runbooks/quarterly-drift-audit.md` 신설 + [runbooks README](../runbooks/README.md) 표 행 추가. 절 구성: ① `consumers.pins.json` 각 소비자 SHA를 현재 `main`으로 갱신(PR) ② `collect_manifests.py` → `docs/integration-map.md` 재생성 ③ 소비자 7곳 `check_versions --mode report` JSON 수집 ④ 만료·도래 예외 목록(`versions.json` `exceptions[].until`, `openapi-exceptions.yaml` `review`, `contrast-baseline.json` `until`) ⑤ ux baseline 잔존 수(`ux_lint` 전체 report) ⑥ `ui_drift.py` 우회 패치 수 ⑦ provider SHA 변화(`providers` 절 대조) ⑧ 판정 표 + 후속 task 생성 규칙(만료 예외 = 연장 PR 또는 T-4xx 하위 task) ⑨ 조사 기준 커밋 갱신 절 작성 규칙 ⑩ report 파일 `docs/reports/drift-audit-YYYY-QN.md`.
2. 첫 실행: `docs/reports/drift-audit-2026-Q4.md`(소비자 × 축 판정 표; 실행 못 한 항목 `NOT_RUN(사유)`).
3. `docs/survey/README.md`에 "§2.1 기준 커밋(2026-Q4 감사)" 같은 새 절을 추가해 7 저장소의 감사 시점 커밋을 표로 기록. 기존 절·인벤토리·횡단 문서 본문은 수정하지 않는다.
4. T-503 보고서와의 역할 분리를 runbook에 1문장으로 명시(감사 = 사실 수집, 회수 보고 = 경제성 판정).

## 범위 밖

- 발견된 drift의 실제 해소(각 앱 T-4xx, 승격 T-502, 재평가 T-507).
- 조사 문서 본문 재작성·수치 정정(README §6.2 정정 기록 방식만).
- 감사 자동화 워크플로(첫 실행은 수동; 자동화는 2회차 이후 판단).

## 예상 변경 파일

예정 경로는 존재·실행 증거가 아니다.

```text
docs/runbooks/quarterly-drift-audit.md     (신설)
docs/runbooks/README.md                    (행 추가)
docs/reports/drift-audit-2026-Q4.md        (신설; docs/reports/README.md는 T-503과 먼저 끝나는 쪽이 만든다)
docs/survey/README.md                      (새 절 추가만)
consumers.pins.json                        (SHA 갱신)
docs/integration-map.md                    (생성물 재생성)
docs/journal.md, docs/resume.md, docs/tasks/T-506-quarterly-drift-audit.md
```

## 수용 기준

- runbook의 10개 절 각각에 입력·명령·판정 기준·출력 위치가 있고, 규범(D-07·D-14·D-19)을 복제하지 않고 링크한다.
- 첫 실행 report에 7 소비자 × 7 축(버전·매니페스트·versions 예외·openapi 예외·contrast·ux·우회 패치) 표가 있고 각 셀이 값 또는 `NOT_RUN(사유)`다. 0건은 실행 증거(JSON 파일명·run URL)와 함께만 적는다.
- 만료·30일 내 도래 예외마다 후속(연장 PR 또는 task ID)이 적혀 있다.
- `git diff --stat -- docs/survey/`가 `docs/survey/README.md` 1파일만 보여 주고, 그 diff는 새 절 추가뿐이다.
- `docs/integration-map.md`가 재생성물이며 수기 diff가 없다(`collect_manifests.py` 재실행 시 diff 0).
- `consumers.pins.json` 갱신 후 `consumer-smoke` 1회 green run URL이 있다(실패면 report에 기록하고 pin을 되돌린다).
- 두 validator가 통과한다.

## 검증 명령

```bash
python3 -B -X utf8 tools/collect_manifests.py --pins consumers.pins.json --out docs/integration-map.md && git diff --exit-code -- docs/integration-map.md
for m in <consumer-checkout>/*/kor-travel-common.lock.json; do python3 -B -X utf8 tools/check_versions.py --registry versions.json --manifest "$m" --mode report --json "/tmp/drift-$(basename $(dirname "$m")).json"; done
python3 -B -X utf8 tools/ux_lint.py --root <consumer-checkout> --json
git diff --stat -- docs/survey/
gh run list --workflow consumer-smoke.yml -L 1
python3 -B -X utf8 tools/validate_document_links.py
python3 -B -X utf8 tools/validate_plan.py
```

승인된 역할의 원격 실행과 UI 우회 대조는 [분기 절차 §1·6](../runbooks/quarterly-drift-audit.md)을 따른다. 인자 이름은 [tools/README.md](../../tools/README.md)의 최종 인터페이스를 따른다. 소비자 체크아웃은 읽기 전용이며 파일을 만들지 않는다. Git Bash에서 동일하게 실행한다.

## evidence

- `docs/reports/drift-audit-2026-Q4.md`가 evidence다. JSON 출력은 저장소에 넣지 않고 report에 요약·파일명·실행 일시를 적는다.
- `docs/journal.md` 최신 항목에 소비자 체크아웃 커밋 7개·실행 명령·NOT_RUN 목록·도구 버전을 남긴다.

### 2026-12-30 첫 로컬 감사

- [10단계 절차](../runbooks/quarterly-drift-audit.md)와 [8개 앱별 결과](../reports/drift-audit-2026-Q4.md)를 기록했다. [조사 색인](../survey/README.md)은 새 기준 커밋 절만 추가했다. `git diff --stat -- docs/survey/`에서 색인 1개, 15행 추가를 확인했다.
- `collect_manifests.py --check`, `validate_document_links.py`, `validate_plan.py`는 로컬에서 종료 코드 0이었다. 기한 경과·30일 내 도래 예외가 없어 연장 요청은 만들지 않았다.
- 후속으로 Docker Manager 호스트의 1.12.0과 백엔드 1.17.0 분리 유지 여부, 세 provider의 앱별 Git 참조를 각 소비자 갱신 때 확인한다. `ui_drift.py`를 종료한 [T-211](T-211-ui-registry-channel-drift.md)에 따라 추적 패치와 설치 스크립트 후보를 검색했다.
- 외부 선행은 T-012의 원격 검증, main과 승인 역할 대조, 핀 갱신과 smoke 실행 URL이다. 설치본 변경과 과거 우회 이력도 실측하지 않았다. 로컬 결과에 한정해 종합 판정은 비워 두었다.

## rollback 또는 release 차단 조건

- `consumers.pins.json` 갱신으로 `consumer-smoke`가 실패하면 pin을 직전 SHA로 되돌리는 커밋을 같은 PR에 넣고, 실패 원인은 report의 후속 task로 남긴다.
- 조사 문서 본문에 diff가 생기면 그 변경을 되돌린다(정정은 `docs/survey/README.md` §6.2 방식만).
- `NOT_RUN`이 남은 축이 있으면 DONE 전 `외부 선행`으로 승격하고, report의 판정 열은 비워 둔다.

## 2026-12-25 — OpenAPI 예외와 버전 예외

기한이 2026-12-31이던 OpenAPI 예외 47건과 버전 예외 3건을 앱의 main과 대조했다([결과](../reports/2026-12-25-openapi-exceptions-and-gates.md)). OpenAPI는 17건을 지우고 30건을 남긴 뒤, 등록되지 않은 차이 14건을 더했다. 버전 예외는 모두 지웠다. runbook, 매니페스트 수집, 조사 기준 커밋은 아직 하지 않았고 T-012를 기다린다.

### 앱별 할 일

체크는 12월 30일 병합본에서 구현을 확인한 범위다. 예전 이름·헤더를 함께 받는 기간의 [예외](../standards/openapi-exceptions.yaml)는 호출자 이전을 확인한 뒤 별도로 제거한다.

- map
  - [x] `/readyz`를 더한다(M5).
  - [x] 산출물 세 개의 직렬화를 규약에 맞춘다. 산출물을 고정해 쓰는 앱의 PR을 함께 준비한다(M1, M10).
- geo
  - [x] API 계약을 규약(M8)과 대조해 맞춘다.
  - [x] `/health`, `/readyz`, `/version`을 더하고 `/v1/healthz`, `/v1/readyz`를 별칭으로 둔다. 확인하는 쪽을 옮긴 뒤 별칭을 지울지 정한다(M5).
  - [x] `/v1/ops`의 경로 다섯 곳에 남은 422 `HTTPValidationError` 선언을 실제 응답에 맞춘다.
  - [x] [공용 채택 검사](https://github.com/digitie/kor-travel-geo/actions/runs/52654866477/job/162948778460)에서 잠금 3개를 확인했다.
- pinvi
  - [x] API 계약을 규약(M8)과 대조해 맞춘다.
  - [x] `docs/api/common.md` §4.2와 `bbox` 설명의 `lng`를 `lon`으로 고친다. 매개변수의 이름과 순서는 바꾸지 않는다(M6).
  - [x] 산출물의 422 선언을 실제 오류 모양에 맞춘다(N1).
  - [x] `/readyz`와 `/version`을 더한다(M5).
- concierge
  - [x] 요청 본문과 장소 검색 응답의 좌표 이름을 화면과 함께 `lon`/`lat`로 바꾼다(M6).
  - [x] `/version`을 더한다(M5).
  - [x] [공용 채택 검사](https://github.com/digitie/kor-travel-concierge/actions/runs/52654869878/job/162948788348)에서 잠금 8개를 확인했다.
- ktdm
  - [x] API 계약을 규약(M8)과 대조해 맞춘다.
  - [x] 응답의 시각에 UTC 표시를 붙이고 화면의 해석을 함께 확인한다(M7).
  - [x] 지표 경로의 키 전달을 규약에 맞춘다. 지표를 읽는 쪽의 설정을 먼저 바꾼다(N2).
  - [x] `/readyz`와 `/version`을 더한다(M5).
- forest
  - [x] API 계약을 규약(M8)과 대조해 맞춘다.
  - [x] 오류 본문에 `request_id`와 `errors[]`를 더한다. 지금 있는 필드는 바꾸지 않는다(M3).
  - [x] `/readyz`와 `/version`을 더한다(M5).
- transport
  - [x] API 계약을 규약(M8)과 대조해 맞춘다.
  - [x] 일반철도, 도로 소통, 교통 통계의 오류 응답을 선언하고, 쓰지 않는 검증 오류 모델 두 개를 산출물에서 뺀다(N1).
  - [x] 오류 본문에 `request_id`와 `errors[]`를 더한다. 지금 있는 필드는 바꾸지 않는다(M3).
  - [x] `/readyz`와 `/version`을 더하고, 확인하는 쪽을 옮긴 뒤 `/health`에서 DB 조회를 뺀다(M5, N8).
- weather
  - [x] 관리 헤더를 `X-<AppId>-<Purpose>` 형식으로 받는다. 두 이름을 함께 받는 기간을 둔다(M8.1).
  - [x] `/readyz`를 더한다(M5).
  - [x] 산출물의 직렬화를 규약에 맞춘다(M1).
  - [x] [공용 채택 검사](https://github.com/digitie/kor-travel-weather/actions/runs/52654867727/job/162948782178)에서 잠금 3개를 확인했다.

## 2026-12-30 추가 확인 (PR #377)

T-012 원격 검증 대기는 해소됐다. #372 [Linux](https://github.com/digitie/kor-travel-common/actions/runs/52642955045/job/162909170884)·[Windows](https://github.com/digitie/kor-travel-common/actions/runs/52642955045/job/162909170899)와 로컬 지도·문서 검사를 확인했다. 첫 감사는 8앱 7축을 기록했다. 승인 핀은 그대로이고 consumer-smoke 실행은 0건이다. 로컬 1.18.0 후보의 tokens 검사는 통과했고 UI 두 역할은 repository 누락으로 거부됐다. 산출물 재검증, 역할과 SHA 승인, 변경 후 성공 URL과 지도 artifact가 남았다. 실패 시 원인을 기록하고 변경한 핀을 복원한다. Geo의 /v1/healthz 호출자 이전도 유지한다.

## 2026-12-30 통합 검증

[카탈로그 #376](https://github.com/digitie/kor-travel-common/pull/376)에 고정한 앱 PR 8개를 대조했다. 잠금 범위 27개, 프론트엔드 11개, 매니페스트 8개를 확인했다. 권장 차이 141건이며 버전 검사 차단과 엔진 미확인은 0건이다. OpenAPI 예외 31건의 검토일은 2027년 3월 31일 7건, 6월 25일 24건이다. 제공처 22종 가운데 knps·krforest·khoa의 SHA 차이는 계속 추적한다.

## 소비 앱에서 발행 파일 확인

[승인 핀 원복과 재검증](../reports/drift-audit-2026-Q4.md#4-12월-30일-승인-핀-실측)에서 Map tokens 1.18.0으로 최초 원격 검증을 통과했다. 세 서비스의 채택 검사도 이미 적용된 것을 확인했다. 미실행 축은 외부 선행으로 남긴다.

## 2026-12-30 설치본과 호환성 재확인

[앱 8곳 병합 SHA](../evidence/releases/common-118-consumers.md)별로 잠금 파일의 SHA-512 integrity와 [제작 tarball](../evidence/releases/ops-console-ui-1.18.0-catalog.md)을 대조했다. 별도 검증 설치본에서 각 패키지 아래의 의존성 폴더를 제외하고 상대 경로 집합과 파일별 SHA-256을 비교했다. UI 11개(각 453파일), tokens 11개(각 25파일), toast 8개(각 9파일), 총 5,330파일의 추가·누락·내용 차이는 없었다. 운영 설치본은 조사하지 않았다.

| 앱 | UI / tokens / toast 사본 | 4분기 선언·잠금 변경 객체 중 읽은 수 / 대상 |
|---|---|---|
| Map | 1 / 1 / 0 | 10 / 82 |
| Geo | 1 / 1 / 1 | 2 / 58 |
| Concierge | 1 / 1 / 1 | 3 / 68 |
| Forest | 2 / 2 / 2 | 4 / 43 |
| Transport | 3 / 3 / 2 | 9 / 200 |
| Weather | 1 / 1 / 1 | 2 / 64 |
| PinVi | 1 / 1 / 0 | 173 / 173 |
| Docker Manager | 1 / 1 / 1 | 2 / 42 |

병합 SHA에서 `git log --since-as-filter=2026-10-01T00:00:00+09:00 --no-renames --no-abbrev --raw`로 package.json·*lock.yaml 및 UI 패치 파일의 변경 전후 객체를 앱별 중복 제거했다. `git cat-file --batch`로 읽은 205개에서 patch-package·patchedDependencies·patch:@kor-travel/ui는 발견하지 못했다. 설치 경로를 참조하는 24개는 의존성 검사와 개발·빌드 준비 스크립트였다. 추적 UI 패치 경로 변경은 없었다. **NOT_RUN** 부분 복제에서 빠진 525개 객체는 원격 조회 없이 확인할 수 없어 과거 우회 0건으로 결론 내리지 않는다. 전체 이력 대조가 남는다.

OpenAPI 메인 산출물 8개 모두 세 운영 경로와 인증 스킴 참조를 확인했다. 정렬·UTF-8·들여쓰기 2칸·끝 개행으로 다시 직렬화한 결과가 원본과 일치했다. Map의 admin·service·user 산출물은 PinVi의 세 계약 사본과 바이트가 같다. Geo `/v1/ops`의 422 선언 19개에 HTTPValidationError가 없고, 기존 두 별칭은 유지된다. `docker/api.Dockerfile:105`의 `/v1/healthz` 호출 이전은 남는다. 앱별 계약 시험 소스와 응답·헤더 구현도 대조했다. 31개 예외를 일괄 해제하지 않는다.

## 2026-12-30 최종 대조

[승인 핀 갱신](https://github.com/digitie/kor-travel-common/pull/377) 뒤 [Map tokens 설치와 두 번들러 검증](https://github.com/digitie/kor-travel-common/actions/runs/52665379219)이 통과했다. 분기 감사 기준인 여덟 앱과 일곱 항목, 예외별 다음 검토일은 위 표와 [첫 감사](../reports/drift-audit-2026-Q4.md)에 기록했다.

부분 복제에서 빠진 변경 객체를 각 원격에서 가져와 2026년 10월 1일 이후 병합본의 변경을 다시 읽었다. 대상은 Map 82개, PinVi 173개, Weather 64개, Transport 200개, Geo 58개, Forest 43개, Concierge 68개, Manager 42개다. 대상 730개 중 읽지 못한 객체는 0개다. 각 저장소에서 다음 명령의 변경 전후 객체를 중복 없이 추려 `git cat-file --batch`로 검사했다.

```bash
git log --since-as-filter=2026-10-01T00:00:00+09:00 --no-renames --no-abbrev --raw --format= HEAD -- package.json '**/package.json' '*lock.yaml' '**/*lock.yaml' '*.patch' '**/*.patch'
```

`patch-package`, `patchedDependencies`, `patch:@kor-travel/ui` 표식은 없었다. 설치된 UI 경로를 사용하는 633줄은 검사 명령 365줄과 개발·빌드 준비 268줄이었다. 이력 범위 밖의 변경과 추적하지 않은 파일은 이 수치에 포함하지 않는다. Geo의 API 이미지와 배포 스크립트는 `/health`를 기준으로 확인했고 기존 별칭은 유지한다. 격리 환경에서 두 계약 시험 파일 24건이 통과했다. 운영 인스턴스 확인은 배포 기록으로 구분한다.
