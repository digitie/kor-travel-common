# 2026년 12월 버전 재평가

2026-12-30에 [T-507](../tasks/T-507-reevaluate-publishing-and-baselines.md)의 일곱 항목을 조사했다. [12월 25일 레지스트리](../../versions.json)와 소비자 8곳의 작업 트리를 대조했다. 이번 판정은 다음 버전 변경을 검토할 때 쓴다. 고정값과 예외는 그대로 뒀다.

**TypeScript 7은 보류한다.** Next 빌드는 지원하지만 두 린트 도구의 peer 범위를 벗어난다. Vitest 5, Node 26, React Table 9, Lucide 1, mypy 2는 이미 소비자들이 사용한다. React Table과 Lucide의 새 패치는 다음 공용 의존성 검증 후보로 둔다. [버전 규칙 §3.9](../standards/versions.md)에 따라 최신판이 나왔다는 이유만으로 호환 하한을 올리지 않는다.

## 항목별 근거

아래 외부 자료의 조회일은 모두 2026-12-30이다. npm의 최신판은 `latest`, Python의 최신판은 PyPI 프로젝트 응답, Node는 각 major의 공식 배포 목록 기준이다.

| 대상 | 9월 결정과 현재 값 | 최신판과 호환성 | 판정과 영향 |
|---|---|---|---|
| Renovate | 9월에는 설치 여부를 몰라 [Dependabot 템플릿](../../templates/dependabot.yml)을 유지했다. 12월에도 앱의 정기 PR은 받지 않는다. | [CLI 45.59.0](https://registry.npmjs.org/renovate/45.59.0)은 Node `^24.22.3 \|\| ^26.13.1`을 요구한다. [GitHub 앱](https://docs.renovatebot.com/getting-started/installing-onboarding/)의 설치 권한은 별도로 확인해야 한다. | **보류**. 계정별 권한 미확인으로 프리셋을 추가하지 않았다. 보안 PR과 월간 이미지·Actions 점검을 유지한다. |
| Vitest 5 | 하한 4.1을 유지한다. 현재 권고와 8개 앱 모두 5.1.2다. | [5.1.2](https://registry.npmjs.org/vitest/5.1.2)는 Node `^22.12.0 \|\| ^24.0.0 \|\| >=26.0.0`, Vite `^6.4.0 \|\| ^7.0.0 \|\| ^8.0.0`을 요구한다. [5부터](https://vitest.dev/guide/migration/) Vite가 필수 peer로 바뀌고 함수 안의 `vi.mock`이 오류가 된다. | **채택 유지**. Common은 Node 26.15.1, Vite 8.4.5, jsdom 31.3.0으로 표 시험 16건을 통과했다. 8개 앱의 Vite는 8.3.8 또는 8.4.5로 범위 안이다. [Vite 8.4.6](https://registry.npmjs.org/vite/8.4.6)은 별도 후보로 둔다. |
| Node 24·26 | 9월에는 승격을 보류했다. 현재 하한 22.12, 권고 26.15.1, 앱 8곳의 검사 결과도 26.15.1이다. | [일정](https://github.com/nodejs/Release/blob/main/schedule.json)상 24는 2025-10-28 Active LTS, 2026-10-20 Maintenance LTS에 들어갔다. 26은 2026-10-28 Active LTS가 됐다. [최신 24.24.0과 26.15.1](https://nodejs.org/dist/index.json)은 모두 npm 11.21.3을 동봉한다. | **26 채택 유지**, 24로의 변경은 **거부**한다. 동봉 npm을 그대로 쓰면 공용 npm 버전과 어긋난다. [npm 12.2.3](https://registry.npmjs.org/npm/12.2.3)은 `^22.22.2 \|\| ^24.15.0 \|\| >=26.0.0`이 필요하므로 호환 하한 22.12만으로 빌드 환경을 선택할 수 없다. |
| React Table 9 | 9월에는 8.21 하한에서 전환을 보류했다. 현재 권고와 8개 앱은 9.3.5다. | [9.3.8](https://registry.npmjs.org/@tanstack%2freact-table/9.3.8)은 Node 20 이상, React 18 이상을 요구한다. [9의 React API](https://tanstack.com/table/latest/docs/framework/react/guide/migrating)는 `useTable`과 기능별 구성을 쓴다. | **9 채택 유지**, 9.3.8은 **보류**한다. [VirtualTable](../../packages/ui/src/virtual-table.tsx)은 기본 서버 정렬에서 입력 순서를 보존한다. `manualSorting={false}`인 클라이언트 정렬과 제어 상태 변경까지 [현행 시험](../../packages/ui/test/virtual-table.test.tsx)으로 확인했다. 새 패치에서 다시 검증한다. |
| Lucide 1 | 9월에는 0.x와 1.x가 섞여 있었다. 현재 권고와 8개 앱은 1.95.0이다. | [1.96.0](https://registry.npmjs.org/lucide-react/1.96.0)은 React 16.5.1부터 19까지 주요 버전을 지원한다. [1에서 브랜드 아이콘이 삭제됐다](https://lucide.dev/guide/version-1). | **1 채택 유지**, 1.96.0은 **보류**한다. 현재 [UI 패키지](../../packages/ui/package.json)도 직접 의존한다. 앱 정렬 외에 공용 UI의 아이콘 import와 렌더링을 새 버전에서 확인한다. |
| mypy 2 | 9월 하한 1.13을 유지한다. 권고 2.3과 앱 정확 버전 2.5.0은 서로 다른 필드다. | [2.5.0](https://pypi.org/project/mypy/2.5.0/)은 Python 3.10 이상이다. [2.0부터](https://mypy.readthedocs.io/en/stable/changelog.html#mypy-2-0) 지역 부분 타입 추론이 기본이라 다른 범위에서 초기화하는 변수에 명시적 타입이 필요할 수 있다. | **2 채택 유지**. 다섯 앱이 2.5.0을 보고한다. 일반 비교는 권고 접두 2.3과 달라 권고 불일치가 생긴다. 다음 변경에서 두 필드를 함께 검토한다. strict 회귀는 미확인이다. |
| TypeScript 7 | 9월의 5.9.3 권고와 airport 예외 계획을 재검토했다. 현재 하한 5.9, 권고 6.0.3, 상한 6.1 미만이다. | [7.1.2](https://registry.npmjs.org/typescript/7.1.2)의 Node 하한은 16.20.0이다. [typescript-eslint 8.79.0](https://registry.npmjs.org/typescript-eslint/8.79.0)과 [eslint-config-next 16.5.3](https://registry.npmjs.org/eslint-config-next/16.5.3)은 모두 `>=4.8.4 <6.1.0`을 요구한다. | **보류**. [Next 16.5.3의 기본값](https://github.com/vercel/next.js/blob/v16.5.3/packages/next/src/server/config-shared.ts)은 `experimental.useTypeScriptCli: true`다. [CLI 방식](https://nextjs.org/docs/app/api-reference/config/next-config-js/useTypeScriptCli)은 TS 7의 JS 컴파일러 API 부재를 피하지만 린트 제약은 남는다. |

### 계정과 예외

- 개인 계정은 [GitHub 앱 설치 절차](https://docs.github.com/en/apps/using-github-apps/installing-a-github-app-from-github-marketplace-for-your-personal-account)에서 소유 저장소와 권한을 확인한다. 조직은 설치 정책과 [소유자 승인 절차](https://docs.github.com/en/apps/using-github-apps/requesting-a-github-app-from-your-organization-owner)를 확인한다. 이번에는 공개 문서와 CLI 메타데이터만 조회했다. 로그인, 설치 요청 및 계정 설정 변경은 하지 않았다. 두 계정 유형 모두 실제 설치 가능 여부는 미확인이다.
- [T-433](../tasks/T-433-airport-ts7-exception-hygiene.md)은 12월 25일 종료됐다. [버전 규칙 §3.9](../standards/versions.md)는 airport를 옛 이름으로 분류한다. O-6 표와 TypeScript 설명에는 과거 예외가 남아 있지만 실제 `exceptions`는 비어 있다. 연장할 항목이 없다. 회귀 시험은 옛 이름에도 7.0.2를 `ABOVE_MAX`로 판정하는지 확인한다. 정책 설명 정리는 다음 레지스트리 변경에 포함한다.

## 월간 이미지와 Actions 확인

[T-516](../tasks/T-516-version-freshness-report.md)의 [비교 도구](../../tools/version_freshness.py)를 Common 루트에서 실행한다. 기본은 오프라인 목록이다. `--online`을 붙이면 공개 API를 인증 없이 조회해 표준 출력에 표를 쓴다. 파일을 바꾸거나 PR을 만들지 않는다.

```bash
python3 -IB -X utf8 tools/version_freshness.py --root . --online
python3 -IB -X utf8 tools/version_freshness.py --root ../concierge --online
```

GitHub는 `actions`, `docker`, `astral-sh`의 [최신 정식 릴리스](https://docs.github.com/en/rest/releases/releases#get-the-latest-release) 태그를 커밋까지 따라가서 SHA를 대조한다. 주석은 별도로 표시한다. Docker Hub는 공식 이미지와 PostGIS·RustFS의 `latest` 또는 같은 배포판 별칭의 digest로 비교한다. 최근 태그 100개에 같은 digest의 세 자리 버전이 있으면 함께 표시한다. 별칭이 가리키는 최신판은 현재 major를 벗어날 수 있다. 차이가 있어도 자동으로 올리지 않는다.

| 2026-12-30 작업 트리 | 확인 결과 | 남은 확인 |
|---|---|---|
| Common | checkout 40건([v7.0.1](https://github.com/actions/checkout/releases/tag/v7.0.1)), setup-node 7건([v7.2.0](https://github.com/actions/setup-node/releases/tag/v7.2.0)), setup-python 18건([v7.1.0](https://github.com/actions/setup-python/releases/tag/v7.1.0)), upload-artifact 2건([v7.0.2](https://github.com/actions/upload-artifact/releases/tag/v7.0.2))은 SHA가 일치했다. | postgres:18 두 곳은 [latest](https://hub.docker.com/v2/repositories/library/postgres/tags/latest)와 digest가 다르다. DB major 변경은 별도 검토한다. MCR Playwright 1.66.1은 조회 범위 밖이다. |
| Concierge | 공식 Actions 5건과 Node 이미지가 일치했다. Python 3.14-slim-trixie는 [3.15.3-slim-trixie](https://hub.docker.com/v2/repositories/library/python/tags/slim-trixie)와 다르다. RustFS는 latest만 지정돼 있어 현재 일치해도 재현성을 보장하지 않는다. | 내부 재사용 workflow 2건과 PostGIS 18-3.6은 확인하지 못했다. Python은 앱과 공유 Dagster 호환성을 함께 확인한다. |

[Node 26.15.1-trixie-slim](https://hub.docker.com/v2/repositories/library/node/tags/26.15.1-trixie-slim)의 digest는 `sha256:a74d637856659a6f5bb7e8e815a0c9c0be1901711ae0d0279c1e8a53e8d0c27e`다. 도구의 `scan` 결과에서 Node만 골라 [trixie-slim](https://hub.docker.com/v2/repositories/library/node/tags/trixie-slim)과 비교했다. Concierge 1, Forest 3, Geo 3, Map 4, Pinvi 3, Transport 5, Weather 2로 7개 앱 11개 파일의 21개 FROM이 모두 일치했다. Docker Manager에는 이 형태의 Node FROM이 없었다.

도구는 한 줄의 Dockerfile FROM과 ARG 기본값, YAML의 image·uses를 정적으로 읽는다. 셸 스크립트 내부, 여러 줄 표현식, 환경 변수의 실행 시 값까지 해석하지 않는다. 지원하지 않는 출처와 조회 오류는 `확인하지 못함`으로 표시한다.

## 소비자 검사

Common `b6682f94bd` 기반 작업 트리의 레지스트리로 검사했다. 표는 발견 항목 수다. 모든 행에서 `BELOW_FLOOR`, `ABOVE_MAX`, `NO_LOCK`, `NO_ENGINES`, `FLOATING_REF`, `BLOCKED`, `EXEMPT`, `EXEMPT_EXPIRED`는 각각 0건이다. report 모드 종료 코드와 권고 일치 여부는 별도로 확인했다.

| 앱 | 기준 커밋 | OK | NOT_RECOMMENDED |
|---|---|---:|---:|
| Concierge | b2689b4bf9 | 67 | 42 |
| Docker Manager | eba57c66b3 | 69 | 18 |
| Forest | 160c2dba24 | 92 | 15 |
| Geo | 67ce6aaa81 | 67 | 16 |
| Map | 9eb41158a5 | 109 | 11 |
| Pinvi | e4fed877ca | 140 | 29 |
| Transport | e366a4b736 | 114 | 15 |
| Weather | ec39671a49 | 69 | 17 |

## 추가 보류 항목

- [radix-ui 1.10.1](https://registry.npmjs.org/radix-ui/1.10.1)은 focus-scope 1.4.1을 요구한다. 공용 수정본의 동작을 대조하고 세 브라우저에서 확인할 때까지 1.8.1을 유지한다.
- [graphql-core 3.3.3](https://pypi.org/project/graphql-core/3.3.3/)과 [gql 4.4.0](https://pypi.org/pypi/gql/4.4.0/json)은 함께 검토한다. gql은 core 3.3.0a3 이상이 필요하고 [graphene 3.4.3](https://pypi.org/pypi/graphene/3.4.3/json)과 [graphql-relay 3.2.0](https://pypi.org/pypi/graphql-relay/3.2.0/json)은 core 3.3 미만을 요구한다. relay는 이미 최신이다.
- [python-dateutil 4.0.0](https://pypi.org/project/python-dateutil/4.0.0/)은 graphene의 3 미만 상한에 막힌다. [botocore 1.45.6](https://pypi.org/pypi/botocore/1.45.6/json)의 상한은 5 미만이다. [Dagster 1.13.35](https://pypi.org/pypi/dagster/1.13.35/json)는 [watchdog 7.1.1](https://pypi.org/project/watchdog/7.1.1/)과 [coloredlogs 15.0.2](https://pypi.org/project/coloredlogs/15.0.2/)를 허용하지 않는다. 각각 7 미만과 14.0 이하가 필요하다.
- [nginx](https://nginx.org/en/download.html)는 안정판 1.30.9와 mainline 1.31.11을 구분한다. 안정 계열을 유지한다.

## 조회 로그와 검증 범위

Python 3.14.4의 표준 라이브러리로 npm registry의 각 패키지 `/latest`, PyPI `/pypi/<이름>/json`, Node 배포 목록과 LTS 일정을 GET으로 읽었다. 위 표에 버전과 제약을 기록했다. 다음 명령은 Common 루트 기준이다.

```bash
for app in concierge docker-manager forest geo map pinvi transport weather; do
  python3 -B -X utf8 tools/check_versions.py --registry versions.json \
    --manifest "../$app/kor-travel-common.lock.json" --mode report --no-step-summary
done
python3 -B -X utf8 -m unittest discover -s tests -p 'test_check_versions.py'
python3 -B -X utf8 -m unittest discover -s tests -p 'test_version_freshness.py'
(cd packages/ui && ../../node_modules/.bin/vitest run --maxWorkers=1 --no-cache test/virtual-table.test.tsx)
```

버전 검사 127건, 월간 도구 6건, VirtualTable 16건이 통과했다. 문서 링크 검사와 계획 검사도 오류 없이 끝났다. `NOT_RUN` 항목은 새 패치 조합 설치와 전체 앱 시험, strict mypy 실행, 계정 권한 확인, 운영 배포 확인이다. 고정값 변경과 변경 후 재검사, 2인 리뷰 및 변경 기록은 이번 조사 범위에서 제외했다. 이 결과는 레지스트리 변경 승인이 아니다.
