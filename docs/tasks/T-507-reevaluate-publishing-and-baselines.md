# T-507 재평가: Renovate·Vitest 5·Node 24/26·react-table 9·lucide 1.x·mypy 2·TS 7 → `versions.json` 갱신 — 완료 (2026-12-30, PR #377)

- 상태: DONE
- 우선순위: P3
- Gate: 문서·도구 테스트
- 선행: T-005
- 외부 선행: 2026-12 재평가 시점의 공식 버전·peer·소비자 evidence가 필요하다. 미래 결과를 현재 조회로 대신하지 않는다.

## 2026-12-30 조사 결과

[12월 재평가](../plan/reevaluation-2026-12.md)에 공개 자료, 7개 항목의 판정, [월간 확인 절차](../plan/reevaluation-2026-12.md#월간-이미지와-actions-확인)와 앱 8곳의 현행 기준 검사 결과를 기록했다. 아래 9월 및 12월 22일 기록은 당시 계획이다. 현재 airport 예외는 없고 TypeScript 7은 두 린트 도구의 peer 상한 때문에 보류한다. 계정별 Renovate 권한은 확인하지 못했다.

이번 작업은 고정값을 변경하지 않는다. 독립 리뷰와 Forest 정책 변경 후 소비자 재검사를 마쳤다. 버전 변경을 보류한 도구는 다음 갱신에서 다시 확인한다. 실제 레지스트리에서 하한과 권고, TypeScript 상한 및 옛 예외의 부재를 [회귀 시험](../../tests/test_check_versions.py)으로 확인했다.

## 목표

Phase 0에서 의도적으로 보류한 7개 항목을 정해진 시점(airport TS 예외 `until` 2026-12 도래)에 사실 재조사 → 판정 → `versions.json` `floor`/`recommended`/`exceptions` 갱신 PR로 닫는다. 결정이 ADR-008(버전 정책)을 바꾸면 새 ADR로 supersede한다. npm/PyPI 게시는 사용자 지시와 ADR-014로 재평가 범위에서 제외했다.

## 고정 결정

- 2026-09 기준선과 보류 항목: Node 24/26 승격은 Phase 5(T-507), react-table 9는 breaking 미조사, lucide 0.363~1.41 혼재(ui는 인라인 SVG로 peer 회피), Vitest 4.1 floor, mypy 1.13 floor: 브리프 D-06·D-01, [versions 규칙](../standards/versions.md), ADR-008([ADR 색인](../adr/README.md)).
- TS 기준선 5.9.3 + airport 7.0.2 예외(`until`: typescript-eslint peer 확장 또는 2026-12 재판정): 브리프 O-6.
- 앱은 정기 버전 PR을 받지 않는다(소유자 결정 2026-12-22). common에서 새 버전을 확인해 기준을 올린 뒤 앱마다 PR 하나로 반영한다. npm·Python 보안 수정만 자동 PR로 받으며, 기반 이미지와 Actions는 한 달에 한 번 새 버전과 함께 확인한다. 절차는 [versions §3.9](../standards/versions.md)에 있고 확인을 돕는 도구는 [T-516](T-516-version-freshness-report.md)에서 다룬다.
- Renovate는 Phase 5(T-507)에서 재평가한다. 미확인 상태에서는 `templates/dependabot.yml`을 유지한다(브리프 D-07·O-18). npm/PyPI 미게시·이름 확정은 [ADR-014](../adr/014-common-implementation-without-registry-publishing.md)를 따른다.
- `versions.json`은 2인 리뷰 비면제(D-04); 태그 불변·같은 버전 재발행 금지(D-11)는 유지한다.
- 근거: `docs/survey/cross/version-matrix.md` §4.2~4.4(2026-09-06 최신값: Node 26.8.1/24.20.0/22.23.2, vitest 5.0.0 engines `^22.12`, typescript-eslint peer `<6.1.0`, react-table 9.2.4, lucide 1.41.0, mypy 2.3.1, npm 12.0.2), §7.4·열린 질문 12·13(Renovate 미확인, breaking 미조회), `docs/survey/cross/backend.md` §5.2(배포 채널 후보 A~D), 선행 보고서 §8(GitHub Packages 인증 제약; `docs/survey/README.md` §2.2 참조).

## 구현 범위

1. 재평가 문서 `docs/plan/reevaluation-2026-12.md`: 항목별 (2026-09 결정·현재 값·최신 값·breaking 요약·peer/engines 제약·소비자 영향·판정 `채택/보류/거부`·근거 URL+버전+조회일).
2. 항목: ① Renovate 설치 가능 여부(설치 가능하면 `templates/renovate.json` preset 초안, 아니면 dependabot 유지) ② Vitest 5(engines·vite peer; ui 하네스 영향) ③ Node 24/26(Active LTS 전환일·동봉 npm·이미지 digest 7곳) ④ react-table 9(DataTable `manualSorting` 계약 영향) ⑤ lucide 1.x(ui 인라인 SVG이므로 소비자 정렬 축으로만) ⑥ mypy 2(strict 베이스 영향) ⑦ TS 7(typescript-eslint peer·Next `useTypeScriptCli`; airport 예외 해제 또는 `until` 연장).
3. `versions.json` 갱신 PR: `floor`/`recommended` 상향, `exceptions[].until` 갱신, 필요 시 `blocked[]`. 7 소비자 report 재실행으로 신규 `BELOW_FLOOR`가 0이거나 예외로 등록됐음을 확인.
4. `tests/test_check_versions.py` 갱신(새 floor에 대한 fixture).

## 다음 기준 갱신에서 볼 버전

2026-12-22 갱신(#308)에서 npm과 Python 기준을 모두 최신으로 올렸고, 아래만 남겼다. 올린 값은 `versions.json`과 [CHANGELOG](../../CHANGELOG.md)에 있다.

| 대상 | 현재 | 최신 | 남긴 이유와 다음에 할 일 |
|---|---|---|---|
| `radix-ui` | 1.8.1 | 1.9.1 | 1.9.1은 focus-scope 1.3.5를 정확히 요구한다. 공용 수정본(1.3.1+kortravel.fix.2)에서 1.3.5에 들어간 것은 한글 조합 중 키 무시뿐이다. 나머지 두 수정을 1.3.5로 옮기고 세 브라우저에서 시험한 뒤 올린다 |
| TypeScript | 6.0.3 | 7.x | typescript-eslint와 Next lint 설정의 peer가 `<6.1.0`이다 |
| `graphql-core`·`gql`·`graphql-relay` | 3.2.14·4.0.0 등 | 상위 판 | Dagster가 쓰는 graphene의 상한 |
| `python-dateutil`·`watchdog`·`coloredlogs` | 고정 | 상위 판 | botocore와 Dagster의 상한 |
| nginx | 1.30-alpine | 1.31 | 1.31은 개발판이다. 안정판을 유지한다 |

### Python 3.14로 옮기기 전에

전 저장소가 3.12로 맞춰진 뒤 함께 옮긴다. 공용 정확 버전 150개는 uv 0.14로 3.14(amd64, arm64)에서도 소스 빌드 없이 같은 조합으로 풀리는 것을 2026-12-22에 확인했다. 설치와 실행은 시험하지 않았다.

- PyPI의 GDAL은 소스만 배포한다. 배포판의 libgdal과 같은 판을 3.14로 다시 빌드해야 한다(geo, transport).
- 공유 Dagster host와 앱 code server는 같은 Python으로 함께 옮긴다.
- `test_build_bytecode.py` 두 건이 3.14에서 실패한다. 원인을 보고 고친다.

### Dagster의 새 상태 `SUSPENDED`

Dagster 1.13.35에 실행 상태 `SUSPENDED`가 생겼다. 공용 `RunStatus`(`ops/models.py`), `ACTIVE_STATUSES`(`dagster.py`)와 UI는 이 값을 모른다. 지금은 쓰는 앱이 없다. 쓰기 전에 활성 실행으로 볼지 정하고 셋을 함께 고친다.

## 범위 밖

- 소비자 저장소 업그레이드 PR(각 앱 T-4xx 또는 신규 task).
- npm/PyPI 게시·게시 재평가·이름 확보(사용자 지시로 제외).
- PostgreSQL/PostGIS major(별도 트랙, D-06).

## 예상 변경 파일

예정 경로는 존재·실행 증거가 아니다.

```text
docs/plan/reevaluation-2026-12.md          (신설)
versions.json                              (floor/recommended/exceptions/blocked)
docs/standards/versions.md                 (정책 의미 변경 때만; 숫자 정본은 versions.json)
tests/test_check_versions.py
templates/renovate.json                    (Renovate 채택 시만)
docs/adr/<다음-번호>-<slug>.md, docs/adr/README.md (버전 정책 결정이 바뀔 때만)
CHANGELOG.md, docs/journal.md, docs/resume.md, docs/tasks/T-507-reevaluate-publishing-and-baselines.md
```

## 수용 기준

- 7개 항목 모두 판정과 근거(공식 URL·버전·조회일)가 있고, 미조회 항목은 `미확인`으로 표기해 판정을 `보류`로 둔다.
- `versions.json` 변경 뒤 `tests/test_check_versions.py`가 통과하고, 7 소비자 report에서 신규 `BELOW_FLOOR`·`EXEMPT_EXPIRED`가 0이거나 `exceptions[]`에 `until`·`reason`과 함께 등록돼 있다.
- TS 7 항목에 typescript-eslint peer 범위 확인 결과가 있고 airport 예외가 해제되거나 `until`이 갱신됐다.
- Renovate 항목에 설치 가능 여부 확인 방법(조직/개인 계정)과 결과가 있다.
- 2인 리뷰 report가 [review archive](../reviews/README.md)에 있고 `CHANGELOG.md`에 기준선 변경 항목이 있다.
- 두 validator가 통과한다.

## 검증 명령

```bash
npm view typescript-eslint peerDependencies.typescript && npm view vitest engines.node && npm view @tanstack/react-table version && npm view lucide-react version
curl -s https://endoflife.date/api/nodejs.json | python3 -c "import json,sys; [print(r['cycle'], r.get('lts'), r['eol']) for r in json.load(sys.stdin)[:4]]"
uv pip index versions mypy 2>/dev/null || python3 -m pip index versions mypy
python3 -B -X utf8 -m unittest discover -s tests -p "test_check_versions.py"
for m in <consumer-checkout>/*/kor-travel-common.lock.json; do python3 -B -X utf8 tools/check_versions.py --registry versions.json --manifest "$m" --mode report; done
python3 -B -X utf8 tools/validate_document_links.py
python3 -B -X utf8 tools/validate_plan.py
```

조회 결과는 조회일과 함께 재평가 문서에 옮겨 적는다. Git Bash에서 동일하게 실행한다.

## evidence

- 재평가 문서 §"조회 로그"에 명령·출력 요약·조회일. `docs/journal.md` 최신 항목에 도구 버전·NOT_RUN 목록.
- `versions.json` PR 본문에 7 소비자 report 요약 표(판정 어휘별 건수).

## rollback 또는 release 차단 조건

- `versions.json` 갱신으로 소비자 report에 예외 미등록 `BELOW_FLOOR`가 생기면 PR을 merge하지 않는다. merge 후 발견되면 `git revert` 1회로 되돌린다.
- npm/PyPI 게시를 이 task의 조사 결과로 재개하지 않는다. 새 사용자 지시와 별도 ADR이 필요하다.
- Renovate 설치가 확인되지 않으면 dependabot 템플릿을 유지하고 preset 파일을 만들지 않는다.

## 2026-12-30 추가 확인 (PR #377)

[정책 검증 보완](https://github.com/digitie/kor-travel-common/pull/376)에서 Forest와 Transport의 여러 줄 checkout 경로를 확인했다. 정적 경로만 허용하며 다른 단계와 동적 입력은 거부한다. 검사기 단위 시험 129건이 통과했다. 앱 8개씩 두 묶음의 전체 보고 16회에서 하한 미달과 만료 예외가 없었다. 권장값 경고는 제외하지 않았다. Renovate 권한과 TypeScript 7 호환성은 기존 재평가 기준을 유지한다.

[독립 검토 두 건과 앱별 근거](../reviews/adversarial/2026-12-30-version-audit.md)를 연결했다. 권장값을 그대로 둔다. 기존 권한으로는 Renovate 설치 가능 여부를 확인할 수 없어 보류한다.

## 종료 (2026-12-30)

[12월 재평가](../plan/reevaluation-2026-12.md)에서 일곱 가지를 검토했다. 두 차례의 앱별 대조와 Forest 정책 변경 뒤 최종 8곳의 재검사에서 하한 미달과 만료 예외가 0건이었다. 버전 검사 129건과 [보완 검토 두 건](../reviews/adversarial/2026-12-30-version-audit-02.md)을 통과했다. 권한 미확인인 Renovate와 린트 도구 상한을 벗어나는 TypeScript 7은 도입을 보류했다.
