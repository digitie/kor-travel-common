# 라이브러리·플랫폼 버전 일치 정책 (versions)

- 정본 지위: 이 문서는 버전 정렬 **정책**의 정본이고, 기준선 **값**의 정본은 루트 [`versions.json`](../../versions.json)(schema `kor-travel-common.version-registry.v1`)이다. 두 문서가 어긋나면 `versions.json`이 값을, 이 문서가 규칙을 이긴다. 검사기는 [`tools/check_versions.py`](../../tools/check_versions.py).
- 확정 task: T-005(정책·npm v3 구현, 독립 리뷰 진행), T-005a(`uv.lock` 확장), T-005b(`poetry.lock`·`requirements.txt`), T-011(consumer-manifest.v1 strict validator), T-403(소비자 CI 삽입), T-502(gate 승격), T-507(재평가). 이 문서는 버전 정책 정본이고 매니페스트 필드·초안은 [T-011](../tasks/T-011-consumer-manifest-schema.md)과 `templates/`가 소유한다.
- 마지막 갱신: 2026-09-07. 결정 근거: [설계 브리프](../plan/design-brief.md) D-06·D-07·D-30·D-31, ADR-008([ADR 색인](../adr/README.md)).
- 상위 문서: [standards 색인](README.md). 관련: [frontend-stack](frontend-stack.md), [backend-stack](backend-stack.md), [ci-deploy](ci-deploy.md), [consumer adoption runbook](../runbooks/consumer-adoption.md), [release runbook](../runbooks/release.md).

## 1. 목적과 범위

사용자 지시 (2) "라이브러리/플랫폼 버전 일치"를 **레지스트리 + 대조 도구 + 단계적 강제**로 구현한다. 8개 소비 저장소(transport·concierge·docker-manager·geo·map·weather·pinvi·forest)의 프론트엔드·백엔드·런타임 축을 하나의 기준선(2026-09)에 맞추되, 정렬은 "선언"이 아니라 **lockfile에 기록된 설치본**으로 판정한다. 조사에서 선언 하한과 설치본이 크게 어긋난 사례(dm react-query `^5.28` ↔ 설치 5.101, concierge rhf `^7.51.5` ↔ 7.77 — [version-matrix](../survey/cross/version-matrix.md) §7.1)가 다수였기 때문이다.

범위 밖: PostgreSQL/PostGIS major(별도 트랙, `vm` §5.1), 공유 라이브러리(`maplibre-vworld-*`, `python-*-api`)의 배포·정렬 주체(보고만, O-16), Docker 이미지 digest 값 자체(형식 규칙만 [ci-deploy](ci-deploy.md)).

## 2. 용어

| 용어 | 뜻 |
|---|---|
| 축(axis) | `versions.json` `axes.<key>` 한 항목. 패키지 하나 또는 묶음(`react`+`react-dom`)에 대응 |
| floor | 하한. 설치본(또는 선언 하한)이 이보다 낮으면 `BELOW_FLOOR`. 접두 비교(`22.12`는 `22.12.x` 전체) |
| recommended | 권장 접두. 설치본이 이 접두와 일치하면 `OK`, 아니면 `NOT_RECOMMENDED`(정보용, 어느 모드에서도 실패 아님). 범위 선언(`>=22`)의 하한에는 적용하지 않는다 |
| max | 배타 상한. 근거가 있는 축에만(`typescript` 6.1 · `maplibre-gl` 6 · `@tanstack/react-table` 9). 설치본이 이 값 이상이면 `ABOVE_MAX` |
| 선언 | `package.json` `dependencies`/`devDependencies`/`optionalDependencies`/`engines`/`packageManager`, `pyproject.toml` `[project]`/`[tool.poetry]`, `requirements.txt`의 범위 문자열 |
| 설치본 | `package-lock.json`(lockfileVersion 3) `packages[…].version`, `uv.lock` `[[package]].version`. lockfile이 없으면 설치본은 **미확인**이다 |
| 예외(exception) | `exceptions[]{repo,key,installed,reason,until,review}`. 해당 저장소·축·설치본 접두에 한해 원 판정을 `EXEMPT`로 덮는다. `until` 경과 시 `EXEMPT_EXPIRED` |
| 차단(blocked) | `blocked[]{ecosystem,name,range,reason,since}`. 설치본이 범위에 들면 `BLOCKED` |
| enforce | `consumers.<repo>.enforce` ∈ `report`/`warn`/`fail`. 소비자별 강제 수준(D-30) |
| 매니페스트 | 소비 저장소의 `kor-travel-common.lock.json`(`consumer-manifest.v1`, T-011). `validate_manifest.py`가 전체 v1 계약을 strict 검사한 뒤 `check_versions.py`가 `lockfiles[]`·`repo`와 저장소 루트 workflow를 읽는다 |

## 3. 정책

### 3.1 계층별 하이브리드(D-07)

| 계층 | 선언 방식 | lockfile | 대조 |
|---|---|---|---|
| common 자체 패키지(`packages/*`, `packages/py/*`) | **정확 핀** | 루트 `package-lock.json` 커밋, `packages/py/.../uv.lock` 커밋(D-33) | common CI `check-versions(report)` job이 자기 자신을 대조 |
| 소비자 플랫폼·프레임워크·툴체인 축(node·npm·python·next·react·typescript·tailwindcss·eslint·vitest·playwright·fastapi·sqlalchemy·alembic·pytest·ruff·mypy·dagster) | 선언 형식 자유(caret·범위·exact) | **의무** | 설치본을 floor/recommended/max와 대조 |
| 그 밖의 라이브러리 축(react-query·zod·zustand·rhf·httpx·structlog 등) | 자유 | 의무 | 동일(대개 `NOT_RECOMMENDED`까지만) |
| 앱 도메인 의존성(provider 라이브러리·LLM SDK 등) | 자유 | 의무 | 축 없음. git 참조 고정 여부와 `blocked`만 검사 |

근거: map의 exact 핀 + 상수 검증(`verify-*.mjs`), pinvi lock 무결성 검사, weather `--locked`, dm SHA 핀이 각각 다른 계층을 이미 강제하고 있어(`vm` §3.6·§7.2 P3) 하나로 통일하면 어느 쪽이든 큰 이동이 필요하다. 전면 정확 핀(P1)은 봇 없이 유지 불가, caret+lock(P2)만으로는 매니페스트만 봐서 판정 불가라 기각했다.

프론트엔드의 승인 exact 축은 정식 SemVer 전체(안정 버전, prerelease, build metadata)를 허용한다. 숫자 core와 prerelease 숫자의 선행 0, 빈 식별자, ASCII 밖 문자는 거부한다. build 숫자 식별자의 선행 0은 SemVer 규칙대로 허용한다. 이 축은 checked: false와 recommended: null로 기존 접두 버전 검사에서 제외하고, 생성 프론트엔드 정책이 metadata까지 정확 문자열 및 산출물 bytes를 검사한다. Lightning CSS 적용과 공유 vendor 경로는 [프론트엔드 라이브러리](frontend-libraries.md)의 CSS compiler 규칙을 따른다.

### 3.1.1 빌드·테스트 도구 선택(ADR-018)

일반 버전 report의 floor·권고 판정과 별도로 빌드·테스트 도구 선택은 강제한다.
`axes.node.recommended`·`axes.npm.recommended`의 정확 patch가 정본이며 private 앱
anchor의 `packageManager`, `engines.node`, `engines.npm`을 그 값과 일치시킨다.
저장소 `.nvmrc`도 같은 Node를 선택하며 `.node-version`이 있으면 일치해야 한다.
anchor 옆 `.npmrc`는 공식 `ini`로 해석한 전역 `engine-strict === true`와 `force === undefined` 또는 `force === false`만 수용한다. root private devDependency의 정확 핀과 lock/SRI가 파서 정본이다. 인용 key·section·중복은 공식 parser 의미를 따르며, 배열·객체·null·다른 문자열을 자체 변환하거나 truthiness로 승인하지 않는다. 무관한 peer·lifecycle 설정은 바꾸지 않는다.
workspace 멤버는 private root anchor를 상속하므로 공개 library manifest를 수정하지 않는다.
독립 앱·테스트 프로젝트는 별도 private anchor로 검사한다. floor는 호환 하한으로 유지하며
정확 선택을 위해 floor를 올리거나 라이브러리 의존성 graph를 재해석하지 않는다.

각 Node job과 fresh Docker build stage는 npm 정본 버전을 명시 선택하고
`npm ci --engine-strict`를 사용한다. 기존 peer·lifecycle flag를 보존한다.
`npx npm@<정본> ci`는 해당 호출만 선택하며 이후 bare npm의 버전까지 보장하지 않는다.
Node Dockerfile은 정확 Node tag와 SHA256 digest를 핀한다. 배포판·libc는 앱별로
보존하며 중앙 레지스트리는 공통 digest 값을 강제하지 않는다.

[`check_node_toolchain.mjs`](../../tools/check_node_toolchain.mjs)는 선언·selector·경로·
Docker 기본값과 실제 Node/npm을 검사한다. `npm run check:toolchain`의 `--runtime`은
Node 실행 버전과 npm run의 user agent를 검사하므로 `node` 직접 실행만으로 runtime gate를
대체하지 않는다. Node 이미지 ARG는 전역 기본값과 stage 별칭만 정적으로 해석하며
해석할 수 없는 FROM은 실패한다. Docker npm 선택 검사는 단순 RUN/CMD/ENTRYPOINT의
literal `npm install --global npm@<정본>` 또는 호출별 `npx --yes npm@<정본>`만 지원한다.
전역 pin은 동일 stage와 FROM 상속에만 적용하며 fresh Node stage의 bare npm/npx는 거부한다.
node만 실행하는 runtime에는 불필요한 npm 설치를 요구하지 않는다. shell 치환·간접 wrapper의
npm 명령은 정적으로 검증하지 못하므로 명시 literal로 통일하거나 실패로 남긴다. Docker heredoc과 기본 backslash 이외 escape 지시문은 해석하지 않고 거부한다. shell 형식은 설치된 shell-quote의 token으로 실행 파일과 data 인수를 구분한다. npm 구간 선택보다 먼저 RUN 전체의 연산자를 확인하여 && 외 제어·리다이렉션·glob을 거부하며 JSON exec-form의 문자 인수는 shell로 재해석하지 않는다. command/arithmetic substitution·비단순 변수 확장은 지원하지 않는다. 호스트 환경을 읽지 않는 lookup 표식은 data 인수에만 허용한다.
지원하는 비-npm 실행 파일은 소비자의 literal node·mkdir·chown·echo·printf·rm이며 그 인수의 npm/npx 문자는 data다. sh 또는 /bin/sh에 절대 literal .sh 경로를 넘기는 기존 정적 script 호출은 opaque로 두고 본문은 검사하지 않는다. 그 외 wrapper·절대 npm/npx CLI·동적 실행 파일 선택은 거부한다. 임의 shell script 내부 동작·실제 build context·이미지 런타임은 이 정적 검사의 보증 범위 밖이다.
지원 npm 명령은 canonical 전역 install, ci·run·start·prune·버전 조회와 workspace 선택으로 한정한다. npm exec·다른 install 형식·package/prefix/location/global selector 및 미지원 자체 옵션은 pin 이후에도 거부한다. npm 자체 옵션은 engine-strict·ignore-scripts·no-audit·no-fund·prefer-offline·if-present·omit·workspace/workspaces만 지원한다. run/start의 `--` 뒤 앱 인수는 npm selector로 해석하지 않는다.
`npm ci`에는 명시 `--engine-strict` 또는 true 동등 표기를 요구하며 모순·해제·분리 false는 shell/exec JSON 모두 거부한다. 또한 검사하는 Docker npm 명령의 `--force`/`-f`·`--legacy-peer-deps`(등호형 포함)는 거부한다. digest 존재·형식 검사는 registry에서 digest가 실제 tag와
일치함을 증명하지 않으므로 앱 image 선정 시 별도로 검증한다.

재사용 `frontend-consumer-guard.yml`은 기존 `frontends` matrix의 패키지와 선택 입력
`toolchain-manifests`(추가 경로 JSON 배열), `node-dockerfiles`(생산 Node Dockerfile JSON 배열)를
검사한다. 기본값은 각각 빈 배열이며 frontend 패키지 검사는 생략되지 않는다.
일반 파일·저장소 내부 경로만 허용하며 절대 경로·상위 경로·외부 symlink는 거부한다.
선택 입력 `root`(기본 `.`)는 위 경로들과 `.nvmrc`를 찾을 기준 디렉터리다.
고정 common 코드가 기존 frontend 검사를 통과시킨 뒤 **같은 `common-ref`의** `versions.json`
도구 축으로 runtime gate를 실행한다([ADR-019](../adr/019-frontend-policy-guard-model.md)). guard 자신의
Node는 그 ref의 `.nvmrc`, npm은 `axes.npm.recommended`로 고르므로 축을 올린 ref를 고정한 소비자도
그 값으로 검사된다. main의 축이 바뀌어도 ref를 올리지 않은 소비자는 영향이 없고, 차이는 주간 지연
보고로 본다. 옛 판 가운데 `97f8ed9`·`9e16393`은 검사기를 Node 22.23.1로 돌리고 main 축과 대조하므로
그 판의 호출자가 남아 있는 동안 main의 Node/npm 축을 바꾸지 않는다([T-029](../tasks/T-029-node-axis-to-latest-lts.md)).
`55a921b`는 도구 단계가 없어 축 변경의 영향을 받지 않지만 정책 세 파일은 main에서 읽는다.
기본 registry는 entry와 동일한 physical checker 경로에서 유도한다. alias 부모의 다른/없는 registry로 바뀌지 않으며 명시 `--registry` override는 유지한다.
소비자 연결은 이 입력을 실제 제공하는 리뷰·머지된 불변 code ref로만 한다. consumer-smoke와 새 guard가 checkout하는 common-ref에도 `check:toolchain` script가 있어야 한다. SHA/tag 입력 형식의 허용은 구 ref의 실행 호환성을 뜻하지 않으며, script가 없는 구 ref는 fallback 없이 실패한다.
Common private tool의 공식 ini·shell-quote 두 parser dependency만 root graph 예외로 승인한다. 나머지 lock entry의 deep equality와 새 node의 공식 SRI를 검증하며 소비자 graph·C11 공개 패키지·산출물·65개 프론트 버전/정책은 변경·재발행하지 않는다.

### 3.2 lockfile 의무

- npm: `package-lock.json` **lockfileVersion 3** 커밋. CI·Docker는 `npm ci`. lockfileVersion 1·2는 `NO_LOCK`으로 본다. `npm-shrinkwrap.json`이 함께 있으면 npm이 이를 우선하므로, 미지원 shrinkwrap 대신 package-lock을 신뢰하지 않고 `NO_LOCK`으로 보고한다.
- Python: `uv.lock` 커밋 + CI·Docker 모두 `uv sync --locked`(weather 선례, `vm` §2.1). airport(CI만)·pinvi(미소비)는 T-482·T-484에서 소비 일관화한다. 과도기 Poetry는 `poetry.lock`의 package/version·Python metadata와 git source를 제한적으로 읽고, `requirements*.txt`는 재귀 선언을 읽되 정확 `==` 핀만 설치본 후보로 삼는다. requirements 결과에는 `NO_LOCK`을 남기며 범위 선언은 설치본 대조가 아니다. 다만 앱의 정책 파일 `[[python]]`에 `constraints`를 적었으면 그 `root` 아래의 requirements는 그 파일(이름에 `constraints`가 있고 모든 줄이 `==`나 40자리 SHA)과 대조한다. 거기에 없거나 버전이 선언과 맞지 않는 것만 `NO_LOCK`이다. 매니페스트에 적은 constraints 파일 자체도 잠금으로 본다. constraints에 빠진 전이 의존성은 알 수 없다. 모든 줄에 `--hash`가 있는 requirements도 잠금이다. strict 매니페스트 검사에서는 재귀 include의 최종 경로도 소비자 root 안이어야 하며, root 밖 파일·symlink는 입력 오류(exit 2)로 닫는다. Poetry parser의 결과도 uv lock 도입·소비자 gate를 대신하지 않는다(T-005b, T-471·T-450).
- `poetry.lock` 검사기는 `[[package]]`의 `name`·`version`·유효한 source 형식을 축과 대조하고 `[package.source] type = "git"`의 `reference`·`resolved_reference`를 검사한다. Poetry가 생성하는 최상위 `extras`, legacy source의 `reference`, Git source의 `subdirectory`는 타입을 확인한 뒤 보존하며 판정을 우회하지 않는다. `metadata.python-versions`가 없거나 문자열·범위가 아니면 입력 오류(exit 2)로 닫는다. 40자리 `resolved_reference`는 lock SHA로 확인하지만 선언 branch는 `FLOATING_REF`로 남긴다. `requirements*.txt`의 `-r`·`--requirement`(공백·등호·축약형)는 상대 파일을 재귀 확장하고 순환·누락·미지원 옵션·형식 오류는 exit 2로 닫는다. 인라인 주석과 per-requirement `--hash`는 선언에서 제거한 뒤 검사하며 editable Git도 같은 고정 참조 규칙을 따른다. requirements marker는 알려진 변수·인용 문자열·비교의 조합(and/or)과 역순 비교를 확인하고, 잘못된 연산자·RHS·괄호는 exit 2로 닫는다. URL 대괄호 호스트는 실제 IPv6 주소만 허용해 malformed URL이 보고서에 부동 참조로 남지 않게 한다. `==2.*`·`~=`·교집합 등 지원하는 PEP 440 범위가 `blocked[]`와 겹치면 설치본이 없어도 `BLOCKED`로 보고한다.
- `uv.lock` 검사기는 Python 3.12 표준 라이브러리 `tomllib`으로 schema `version = 1`, `revision` 0~5, 최상위 `requires-python`, `[[package]]`의 이름·버전·`source`(registry/git/editable/directory/virtual)를 제한적으로 읽는다. `resolution-markers`·workspace 관련 메타데이터는 알려진 필드만 허용하고, 미지 schema·source·형식은 exit 2로 닫힌다. uv의 lock 내부 형식은 안정적인 공개 API가 아니므로 이 경계는 [공식 lockfile versioning 문서](https://docs.astral.sh/uv/concepts/resolution/#lockfile-versioning)(2026-07-30 문서 revision)와 [upstream source 3c979abda4530fe9bf3d92e9bcf5c5575e3b3126](https://github.com/astral-sh/uv/blob/3c979abda4530fe9bf3d92e9bcf5c5575e3b3126/crates/uv-resolver/src/lock/mod.rs)에 고정한 검사 범위다. universal lock의 marker별 복수 package와 PEP 735 `dependency-groups`, `tool.uv.sources`의 복수 git 항목을 모두 보고하며, 실제 `uv sync --locked` 성공이나 metadata 해석 결과를 대신하지 않는다.
- 워크스페이스: npm 워크스페이스는 루트 lock 하나가 전 멤버를 해석한다(map·pinvi). 매니페스트 `scope`가 `root`이면 lock 옆 root `package.json`을, 그 밖이면 lockfile 디렉터리 기준 workspace 경로의 멤버 `package.json`을 별도 범위로 보고한다. 설치본은 `<멤버>/node_modules/<pkg>`부터 각 상위 디렉터리의 `node_modules/<pkg>`를 거쳐 루트까지 찾는다. 직접 선언 대조 뒤 lock 전체의 나머지 축·차단 대상·전이 git/URL 선언과 resolved를 검사한다. 로컬 링크의 축·차단 대상은 NO_LOCK으로 남긴다. npm 이름의 점·밑줄·하이픈을 서로 합치지 않으며 Python 이름만 정규화한다. 전이 행의 scope에는 lock 내부 경로를 붙이되 민감한 경로·scope 값은 비식별화한다. 명시한 멤버 범위라도 공유 lock 전체를 검사한다. uv의 세부 워크스페이스 해석은 T-005a가 확정한다.
- 매니페스트 root 경계: strict 호출은 저장소 root와 manifest를 함께 받아 `lockfiles[].path`, workspace 멤버 선언, Python 동반 선언과 workflow의 최종 resolved 경로가 root 밖이면 exit 2로 닫는다. 빈 `lockfiles`는 `app` 경로에 선언(`package.json`, `pyproject.toml`, `requirements*.txt`)이 있으면 해당 범위를 `NO_LOCK`으로 보고한다. scope·오류 진단은 비밀형 입력과 제어 문자를 재출력하지 않는다.
- lock 재생성 사고 방지: `--package-lock-only`로 만든 lock은 `integrity`가 빠질 수 있다(pinvi T-352, `vm` §3.6). 채택 PR은 lock 동반 커밋이 필수다(D-24).

### 3.3 판정 어휘(D-07)

| 판정 | 조건 | report | warn | fail |
|---|---|---|---|---|
| `OK` | floor 이상, max 미만, recommended 접두 일치(범위 선언은 floor·max만) | — | — | — |
| `NOT_RECOMMENDED` | floor 이상이지만 recommended 접두와 다름 | — | `::warning::` | `::warning::`(실패 아님) |
| `BELOW_FLOOR` | 설치본 또는 선언 하한이 floor 미만 | — | `::warning::` | `::error::` + exit 1 |
| `ABOVE_MAX` | 설치본이 max 이상 | — | `::warning::` | `::error::` + exit 1 |
| `NO_LOCK` | lockfile 없음·버전 불일치·lock에 항목 없음·constraints로 고정하지 않은 requirements 입력 | — | `::warning::` | `::error::` + exit 1 |
| `NO_ENGINES` | `engines.node`(또는 `requires-python`) 미선언, 하한 없는 범위(`*`) | — | `::warning::` | `::error::` + exit 1 |
| `FLOATING_REF` | git/URL 의존성이 SHA·버전 태그·릴리스 자산으로 고정되지 않음(`@main`, 참조 없음, `semver:` 범위), 직접 npm 선언 `*`/`latest`(워크스페이스 링크 제외) | **`::error::`** | `::error::` | `::error::` + exit 1 |
| `BLOCKED` | 설치본이 `blocked[]` 범위에 포함 | **`::error::`** | `::error::` | `::error::` + exit 1 |
| `EXEMPT` | 예외 등록·`until` 이내(비고에 원 판정 표기) | — | — | — |
| `EXEMPT_EXPIRED` | 예외 `until` 경과 | **`::error::`** | `::error::` | `::error::` + exit 1 |

우선순위: `BLOCKED` > 예외(`EXEMPT`/`EXEMPT_EXPIRED`) > `ABOVE_MAX` > `BELOW_FLOOR` > `NOT_RECOMMENDED` > `OK`. `NO_LOCK`·`NO_ENGINES`·`FLOATING_REF`는 대조 자체가 불가능한 상태이므로 축 판정과 별개 행으로 나온다.

### 3.4 강제 수준 3단(D-30)

| 모드 | exit | 용도 |
|---|---|---|
| `report`(기본) | 항상 0. 단 `FLOATING_REF`·`BLOCKED`·`EXEMPT_EXPIRED`는 `::error::` 주석 | Phase 0~1 전 소비자. 격차를 실패가 아닌 보고로 낸다(`vm` §7.4) |
| `warn` | 0. 실패 후보 전부 `::warning::` | 승격 직전 관찰 기간 |
| `fail` | `BELOW_FLOOR`·`ABOVE_MAX`·`NO_LOCK`·`NO_ENGINES`·`FLOATING_REF`·`BLOCKED`·`EXEMPT_EXPIRED`가 하나라도 있으면 1 | 승격 후 |

`NOT_RECOMMENDED`는 어느 모드에서도 실패가 아니다. 권장값은 분기 감사에서 상향되며 강제는 floor/max로만 한다.

### 3.5 승격 권한과 절차(D-07·D-30)

- **모드는 common `versions.json` `consumers.<repo>.enforce`가 소유한다.** 소비 저장소의 매니페스트·워크플로에는 `enforce`를 두지 않으며(D-19), 재사용 워크플로(`versions-check.yml`, T-010)는 `--mode`를 넘기지 않는다. `--mode`는 로컬 실행용 override이고 CI에서 쓰면 규약 위반이다.
- 승격 조건: 지금 단계로 돈 해당 소비자의 CI에서 **실패 후보(§3.4 fail 기준) 0인 실행이 2회 연속**. 내용이 서로 다른 커밋이어야 하고, 사이에 이 검사가 실패한 실행이 있으면 다시 센다. `report → warn → fail` 순으로만 올리며 단계를 건너뛰지 않는다. 실행 주소는 T-502의 승격 기록에 적는다. `consumers.<repo>.clean_runs`는 지금 단계에서 센 횟수를 적어 둘 때만 쓰고, 단계를 바꾸는 PR에서는 지운다.
- 강등 조건: 소비자가 우회 패치(검사 비활성·lock 제거)로 green을 만든 흔적이 발견되면 `report`로 내리고 journal에 기록한다. 강등도 common PR.
- 소비자 자율 선언(각 앱이 자기 강제 수준을 정하는 방식)은 지시 (2)의 완화이므로 기각했다.

### 3.6 예외 등록과 만료

- 예외는 `exceptions[]` 한 항목 = 저장소 1 × 축 1 × 설치본 접두 1. 여섯 필드(`repo`·`key`·`installed`·`reason`·`until`·`review`) 모두 필수이며 `until`은 ISO 날짜, `review`는 재판정 task ID(또는 열린 결정 O-n)와 조사 근거다.
- `until`이 없는 예외는 등록할 수 없다(레지스트리 로더가 거부). 기본 만료는 다음 분기 감사(`versions.json`의 `next_review`, T-506). 만료되면 `EXEMPT_EXPIRED`로 `::error::`가 뜨며, 연장은 새 `until`과 갱신된 `reason`으로 common PR을 낸다.
- 예외는 **위반을 없애지 않는다**. 원 판정이 비고에 남고 [adoption-readiness](../architecture/adoption-readiness.md)의 gate 표에 집계된다.
- 사용자 승인 대기 항목은 예외로 등록하지 않는다. 현재 Pinvi 모바일은 승인된 NativeWind5 RC·Tailwind4/C11을 사용하므로 과거 Tailwind3 예외 후보를 현행 예외로 취급하지 않는다. 설치한 버전이 기준 안으로 들어오면 앱 main의 lockfile을 근거로 예외를 지운다. 2026-12-25에 남은 세 건을 모두 지웠다([대조 결과](../reports/2026-12-25-openapi-exceptions-and-gates.md)).

### 3.7 차단 목록

`blocked[]`는 회귀가 확인된 버전 범위다. 초기 등록: `mcp >=2`(PyPI) — FastMCP→MCPServer API 변경으로 concierge `ktc/mcp_server/server.py` v1 API와 비호환, 2026-09-04 배포에서 전이 의존성으로 2.1.1이 설치되며 깨졌다([inv/ktc](../survey/inventory/kor-travel-concierge.md) §4.1, `vm` §7.3). 차단은 report 모드에서도 `::error::`이며 해제는 근거(호환 PR 머지)와 함께 common PR로만 한다. dm 런타임 핀 레지스트리의 `blocked_pinsets`(삭제 API 없음, fail-close) 원칙을 따른다(`vm` §7.3).

### 3.8 floating 참조 금지(D-11)

`@main`·branch·참조 없는 git URL, `latest` 태그, npm `*`/`latest` 선언은 `FLOATING_REF`다. 허용되는 고정 형식: 40자리 SHA, GitHub `/tarball|/archive|/commit/<sha>`, GitHub Release 자산 URL(`/releases/download/<tag>/…` — common npm 배포 형식), 버전형 태그(`v1.2.3`, `py-v0.1.0`; `uv.lock`이 SHA를 기록). 관찰된 위반: pinvi `apps/etl` `python-kasi-api@main`(`vm` §2.7), RustFS/mc `latest` 이미지(도구 범위 밖, [ci-deploy](ci-deploy.md)). 재사용 워크플로 참조(`uses: digitie/kor-travel-common/.github/workflows/x.yml@<tag|sha>`)도 같은 규칙이다.

`tools/check_versions.py`는 저장소 루트와 manifest 기준 루트의 `.github/workflows/*.yml`·`*.yaml`에서 job/step의 `uses`를 정적으로 보고한다. `owner/repo@<40자리 SHA|버전형 태그>`는 `OK`, branch·unknown·ref 누락은 `FLOATING_REF`다. `./` local action은 저장소 안의 경로가 존재할 때만 `OK`, `docker://`는 기본 image 이름이 유효하고 버전형 tag 또는 sha256 digest일 때만 `OK`이며 원격 이미지·action의 실제 버전이나 major를 조회·추정하지 않는다. `actions/setup-node`의 정확한 step에 있는 정적 문자열 `with.node-version`만 런타임 하한과 대조하고, matrix·expression·list·비문자열은 `NO_ENGINES`다. `node-version-file`은 저장소 루트의 `.nvmrc`가 정확한 버전(`x.y.z`)일 때만 읽고 나머지는 `NO_ENGINES`다. 위치는 workflow 상대 경로와 원본 행으로 보고한다.

파서는 **2칸씩 증가하는** block map/list·인용/일반 scalar와 **trailing separator 없는** 단순 flow sequence만 지원한다. 이 subset의 plain scalar 예약 문자, single quote의 doubled escape, YAML double-quoted escape를 끝까지 소비하며 잘못된 quote·괄호·alias·colon 구조는 정상화하지 않는다. flow mapping, anchor/alias, block scalar, YAML tag/document stream, 중복 key, tab 들여쓰기와 잘못된 들여쓰기는 일반 입력 오류(exit 2)로 닫는다. job/step에 정적 `uses` 대상이 하나도 없거나 workflow·local 경로가 입력 root 밖으로 symlink된 경우도 빈 성공으로 만들지 않고 입력 오류로 닫는다. 진단·JSON·Markdown·step summary의 workflow 원문·경로는 비밀형 값과 제어 문자를 비식별화한다. 이 오류는 원문 값·경로를 재출력하지 않는다. T-009는 common 자체 workflow의 핀·실행 검증을, T-005c는 이 제한된 정적 보고를 소유한다.

### 3.9 기준선 갱신

- 값 변경(`axes`·`blocked`·`exceptions`·`consumers.enforce`)은 common PR + 2인 리뷰 비면제(D-04) + `CHANGELOG.md` 기록.
- 분기마다(T-506) 최신 안정 버전을 재조회해 `recommended`를 올리고 `floor`는 EOL·보안 floor·peer 제약이 있을 때만 올린다. Node 24/26·Vitest 5·react-table 9·lucide 1.x·mypy 2·TS 7 재평가는 T-507.
- 앱은 정기 버전 PR을 받지 않는다(소유자 결정 2026-12-22). common에서 새 버전을 확인해 기준을 올린 뒤 앱마다 PR 하나로 반영한다.
- GitHub Dependabot security updates가 자동으로 여는 보안 PR은 npm과 Python 의존성만 대상이다. Docker 기반 이미지(Node·nginx·Python 등)는 보안 PR이 없고, SHA로 고정한 Actions는 취약점 알림이 오지 않는다([지원 범위](https://docs.github.com/en/code-security/dependabot/ecosystems-supported-by-dependabot/supported-ecosystems-and-repositories), [Actions 고정](https://docs.github.com/en/actions/reference/security/secure-use)). 이 두 영역은 한 달에 한 번 [T-507](../tasks/T-507-reevaluate-publishing-and-baselines.md)의 새 버전 확인과 함께 사람이 확인한다.
- 보안 PR은 기준을 올리라는 신호로 쓴다. common이 버전을 정하는 패키지는 기준이 먼저 올라야 앱 검사를 통과하므로 보안 PR을 그대로 머지하지 않는다. 순서는 다음과 같다.
  1. common PR에서 `versions.json`과 생성 파일을 올린다. 패키지 안의 `dependency-policy.json`이 바뀌면 그 패키지 버전도 올린다.
  2. 병합본으로 배포 파일을 제작하고 대조한 뒤 카탈로그 PR을 병합한다([release](../runbooks/release.md)).
  3. 앱마다 PR 하나로 카탈로그 PR의 병합 커밋을 고정하고 버전과 lockfile을 함께 올린다.
  4. 대체된 보안 PR을 닫는다.
- common이 정하지 않는 전이 의존성은 앱 PR에서 바로 올린다.
- Dependabot의 `ignore`에서 `update-types`는 정기 PR에만, `versions`는 보안 PR에도 적용된다([dependabot-core](https://github.com/dependabot/dependabot-core/blob/main/common/lib/dependabot/config/ignore_condition.rb)). 그래서 `.github/dependabot.yml`에는 `versions`를 쓰지 않는다. 기준에 맞지 않는 버전은 `check_versions`와 `blocked`가 막는다.
- GitHub 취약점 목록에는 늦게 올라오는 취약점이 있다. Next.js 같은 핵심 라이브러리는 제작사의 릴리스 노트와 보안 공지도 함께 확인한다. 예를 들어 Next.js는 `gh api repos/vercel/next.js/security-advisories`로 조회한다.
- 보안 수정으로 `floor`를 올릴 때 취약한 구간이 분명하면 `blocked`에도 넣는다. `blocked`는 report 모드에서도 오류로 표시된다.
- 기준선을 올리면 `baseline`을 `YYYY-MM`으로 바꾸고 변경 이유와 영향받는 축을 CHANGELOG에 기록한다. 과거 기준선은 CHANGELOG에 남기고 레지스트리에 이력을 쌓지 않는다.

## 4. 기준선 값과 축

수치의 유일한 정본은 [`versions.json`](../../versions.json)의 `axes`·`actions`·`providers`·`exceptions`다. 표를 수동 복제하지 않는다. `packages[]`가 있는 축은 여러 npm/Python 이름을 같은 정책으로 묶는다. `checked: false`인 이미지·DB·도구 축은 실제 실행 버전 검사 결과가 아니다.

기준선 결정은 ADR-008과 브리프 D-06에 있으며, 변경 시 §3.9 절차를 따른다. `actions.common`은 사용할 major 정책이고 실제 workflow SHA 대조는 T-009다.

## 5. 소비자 실측

[T-005 고정 입력 보고](../evidence/t005/README.md)는 7개 소비자의 commit·입력 digest·실행 환경·판정 목록을 보존한다. 값은 해당 commit의 관찰이며 현재 배포 상태나 소비자 빌드 성공을 뜻하지 않는다. report exit 0은 정책 준수 증거가 아니며, 이번 위반 결과로 `clean_runs`나 `enforce`를 올리지 않는다.

## 6. 전환 트랙(매트릭스 §3.3)

아래 표는 2026-09 조사 기준선의 역사이며 현재 미완료 목록이 아니다. 완료된 C11 프론트엔드
전환은 [T-218](../tasks/T-218-radix-library-unification.md), 현재 도구 선택은 ADR-018과
`versions.json`을 따른다. 당시 npm 차이를 현재 예외로 해석하지 않는다.

| 트랙 | 대상 | 근거 | task |
|---|---|---|---|
| Tailwind v4 도입(미도입→도입) | weather admin, airport main(WIP), pinvi mobile(v3→v4, NativeWind 5 대기) | `vm` §1.2·§1.7; [inv/weather](../survey/inventory/kor-travel-weather.md) §9.1; [inv/airport](../survey/inventory/kor-travel-airport.md) §3.2 | T-462, T-430, O-8 |
| `@config` v3 config 잔존 제거 | geo, concierge, pinvi web | [design-tokens](../survey/cross/design-tokens.md) §3.1.1·§3.6.3 | T-441, T-453, T-421 |
| React 18→19 | geo, docker-manager | `vm` §5.3 | T-443(O-25), T-470 |
| Next 14/15→16 | docker-manager(14.2.35), weather(15.5.24) | `vm` §5.3(Async Request API·`proxy`·`next lint` 제거) | T-470, T-460 |
| Radix→Base UI | geo | [ui-components](../survey/cross/ui-components.md) §5.2 | T-444 |
| TypeScript 기준선 | airport 7.0.2 → 5.9(또는 6.x 경유) | `vm` §6 | T-433(O-6) |
| ESLint 8→9/10 | docker-manager; airport는 0에서 도입 | `vm` §1.6 | T-470, T-433 |
| Vitest 3→4 | weather | `vm` §1.6 | T-460 |
| Node 20 CI→22 | docker-manager, geo, weather(Node 20 EOL 2026-04-30) | `vm` §1.1·§4.4 | T-403 |
| npm 실행기 정책 | map 12.0.1 vs pinvi 11.19.1 vs 동봉 10.9 | `vm` §3.2 | T-005(O-10) |
| Python lockfile 도입 | geo, map, docker-manager, concierge | `vm` §2.1·§7; `be` §5.3 | T-440, T-480, T-471, T-450 |
| Python floor 3.11 vs 3.12 | map·weather·docker-manager(3.11) vs airport·geo·pinvi(3.12) | `be` §2.1·§7-1 | O-7 |
| lockfile 소비 일관화 | airport Docker pip, pinvi CI·Docker pip | `vm` §2.1 | T-482, T-484 |
| lucide-react 0.x→1.x | docker-manager, geo, weather, pinvi | `vm` §1.3(breaking 미조회) | T-507 |
| starlette/alembic 상한 | map `starlette<1.0`, `alembic<1.20` | `vm` §2.2·§2.3 | T-480 |
| provider git SHA 정렬 | `python-kma-api`(map ≠ weather), `python-kasi-api`(airport SHA vs pinvi etl `@main`), `python-airkorea-api`(weather path vs map SHA) | `vm` §2.7 | T-505(O-16) |
| PostgreSQL/PostGIS major | 전 앱 16+3.5(최신 18+3.6) — 분리 | `vm` §3.4·§5.1 | 범위 밖 |
| Prometheus major | ktdm·pinvi v2.53.1 vs weather v3.5.0 | `vm` §3.4 | [ci-deploy](ci-deploy.md) |

## 7. 레지스트리 스키마(`kor-travel-common.version-registry.v1`)

전체 형식과 현재 값은 [`versions.json`](../../versions.json)을 참조한다. 아래는 필드 의미와 검사 계약이다.

| 절 | 필드 | 규칙 |
|---|---|---|
| 머리 | `schema`(고정 문자열)·`baseline`(`YYYY-MM`)·`updated`·`next_review`·`policy`·`source` | schema 고정·문자열·YYYY-MM·ISO 날짜 검사, 미지 필드 exit 2 |
| `axes.<key>` | `ecosystem` ∈ `runtime`/`npm`/`pypi`/`image`/`tool`/`db`(필수), `packages[]`(생략 시 key), `floor`/`recommended`/`max`(문자열 또는 null), `image`, `check`, `checked`(기본 true), `note`, `source`, `exact`, `application`, `buildTool`, `requiresPython`, `compatible` | `runtime` 축은 `engines.node`·`engines.npm`(또는 `packageManager`)·`requires-python`의 **하한**을 대조하고, exact 값이면 recommended까지 대조 |
| `actions` | `consumer_policy`·`common{}`·`checked: false` | 현재 미검사. 정적 참조 보고는 T-005c가 소유하며 SHA의 액션 major 실측과 구분한다 |
| `exceptions[]` | `repo`(consumers 키)·`key`(axes 키)·`installed`(접두)·`reason`·`until`(ISO)·`review` — 6개 모두 필수 | 숫자 접두 일치 시에만 적용; 같은 저장소·축의 중첩 접두는 거부; 다른 설치본이면 무효 |
| `blocked[]` | `ecosystem`·`name`·`range`·`reason`(필수)·`since`·`source` | `range`는 `>=`·`<`·`==`·`,` 조합 |
| `consumers.<repo>` | `enforce`(`report`/`warn`/`fail`)·`clean_runs`·`aliases[]`·`note` | 앱 8개와 옛 이름 `kor-travel-airport`. 신규 소비자는 common PR |
| `providers` | `policy: "report"`·`packages{name:{repo,ref?}}`·`note` | 기본은 보고 전용. application 모드의 canonical SDK는 full SHA 대조. Common Python은 `packageTree`도 검사 |

형식은 dm 런타임 핀 레지스트리(`schema`·`blocked_pinsets`·"값은 파일이, 계약은 코드가 소유")를 라이브러리 축으로 옮긴 것이다(`vm` §7.3). 소비자 매니페스트(`consumer-manifest.v1`, T-011)는 별도 파일이며 이 레지스트리에 소비자 값을 복제하지 않는다.

## 8. 도구 사용법(`tools/check_versions.py`)

```bash
# 소비 저장소 체크아웃을 자동 탐색(package.json·pyproject.toml·requirements*.txt·.github/workflows/*.yml|*.yaml, 깊이 4, node_modules 제외)
python3 -B -X utf8 tools/check_versions.py /path/to/kor-travel-map --repo kor-travel-map

# 매니페스트의 lockfiles[]와 저장소 루트 workflow를 대조(T-011 이후 CI 표준 호출)
python3 -B -X utf8 tools/check_versions.py /path/to/consumer-repo \
  --manifest /path/to/consumer-repo/<app-dir>/kor-travel-common.lock.json \
  --json report.json --markdown report.md

# 예외 만료를 미리 보기
python3 -B -X utf8 tools/check_versions.py /path/to/app --repo wx --today 2027-01-15
```

- 인자: 위치 인자 = 저장소 루트(여러 개 가능), `--manifest`, `--registry`(기본 common 루트 `versions.json`), `--repo`(consumers 키 또는 별칭; 기본 매니페스트 `repo` → 디렉터리 이름), `--mode`(로컬 override), `--today`, `--json`, `--markdown`, `--no-step-summary`, `--quiet`, `--self-check`(형식·순서·예외 만료). T-011 strict 호출은 저장소 루트와 `--manifest`를 함께 준다.
- 출력: 표준 출력에 Markdown 표(범위·축·생태계·선언·설치·판정·비고) + GitHub annotation(`::error::`/`::warning::`) + 요약 1줄. `--json`은 `kor-travel-common.version-report.v1`. `GITHUB_STEP_SUMMARY`가 있으면 표를 덧붙인다.
- exit: 0(report·warn), 1(fail 모드 실패 후보 존재 또는 `--self-check` 예외 만료), 2(레지스트리·매니페스트·경로 오류). 자체 검사는 소비자 report 모드와 별개로 만료를 실패 처리한다.
- 읽는 것: `package.json`·`package-lock.json`(v3)·`pyproject.toml`(PEP 621·Poetry 선언)·`uv.lock`·`poetry.lock`·`requirements*.txt`(재귀 선언)·`.github/workflows/*.yml|*.yaml`(제한된 정적 YAML). 쓰는 것: `--json`·`--markdown` 출력 파일뿐. 네트워크 없음. Python 3.12+ 표준 라이브러리(`tomllib`)만 쓰며 Windows에서 동작한다(D-03 Tier 2; 회귀 시험 `tests/test_check_versions.py`).
- 한계(사실): Poetry lock은 제한된 package/version·metadata·git source만 읽고 requirements 설치본은 정확 핀 후보와 차단 범위만 보고하며 두 입력 모두 uv lock을 대신하지 않는다. workflow는 §3.8의 제한된 YAML과 `uses`·setup-node 정적 선언만 읽고 실제 실행 버전·액션 major·Docker digest의 이미지 내용을 확인하지 않는다. 지원 밖 YAML·빈 대조 범위·root 밖 symlink는 exit 2, 동적 Node 값은 `NO_ENGINES`, 이동 ref와 기본 구조가 잘못된 Docker/remote target은 `FLOATING_REF`이며 `actions.checked`를 활성화하지 않는다. 실제 실행 버전·Docker 파서는 범위 밖이고 git 고정 판정은 §3.8 휴리스틱이다. 지원 범위는 전체 Poetry resolver·전체 PEP 440 해석기가 아니며 lock과 선언의 만족 여부는 소비자의 `npm ci`·`uv sync --locked` gate가 검증한다. npm 사전 배포 버전·별칭·로컬 링크는 안정 원 패키지와 비교하지 않고 `NO_LOCK`으로 보고한다. npm 설치본은 `major.minor.patch`와 선택적 build metadata만 지원한다. 런타임/정책 숫자 접두와 이미지 `-slim`은 별도 허용한다. 런타임 하한은 단일 숫자와 제한된 비교·compatible·wildcard·교집합·`||` 대안을 지원하며 해석할 수 없는 범위는 안전한 정상 판정으로 축소하지 않는다.
- CI 연동: common `check-versions(report)` job(T-009)과 재사용 워크플로 `versions-check.yml`(T-010). 소비자는 기존 워크플로에 job을 추가하는 방식으로 호출하며 required check 이름은 입력으로 개방한다([ci-deploy](ci-deploy.md)).

### 8.1 선택 psycopg 3 정확 pin CI 검사

`versions.json`의 `axes.psycopg.exact`는 psycopg 3를 실제 사용하는 소비자가 선택한 patch 정본이다. 기본 survey의 floor/recommended 판정·T-005 `NO_LOCK` 기록은 바꾸지 않는다. 아래 opt-in 명령은 다른 라이브러리·워크플로를 검사하지 않으며, 변경 가능한 Common branch 대신 검토 후 병합한 Common 전체 SHA의 checker와 레지스트리를 함께 사용한다.

```bash
# 소비자 root 하나를 전달한다. uv workspace의 선언과 공유 lock을 함께 발견한다.
python3 -B "$COMMON/tools/check_versions.py" "$CONSUMER" --repo kor-travel-weather --strict-psycopg
# Geo의 별도 Dagster constraints도 같은 선택값으로 검사한다(root 상대 경로).
python3 -B "$COMMON/tools/check_versions.py" "$CONSUMER" --repo kor-travel-geo --strict-psycopg --constraints path/to/dagster-constraints.txt
# requirements 기반 소비자도 실제 선언을 검사한다.
python3 -B "$COMMON/tools/check_versions.py" "$CONSUMER" --repo kor-travel-concierge --strict-psycopg
```

- 실제 dependency의 `psycopg[binary]`(다른 extra와 병용 가능)와 정확 pin을 요구한다. Poetry 문자열·table 선언을 지원한다. 발견한 uv/Poetry lock은 core와 binary 모두 같은 선택값·registry source여야 한다. 같은 uv lock을 쓰는 workspace 선언은 함께 판단한다.
- requirements의 `-r`은 실제 선언, `-c` 및 `--constraints`는 해석 제한으로 구분한다. constraint에 `[binary]`를 써도 binary 설치 요청을 대신하지 못한다. 별도 `--constraints` 입력은 core/binary 정확 제한을 모두 요구한다. lock/constraint에 driver 흔적이 있는데 실제 선언이 검사되지 않았으면 실패한다. `--lockfiles`로 입력을 제한할 때도 필요한 실제 선언을 빠뜨리면 안 된다.
- 정상은 exit 0, drift·floating·누락은 exit 1, 잘못된 입력/검사할 Python scope 없음은 exit 2다. `--mode`로 완화할 수 없다. psycopg2·asyncpg만 쓰는 Python scope는 `NOT_USED`이며 사용하지 않는 driver를 추가하지 않는다.
- requirements만 있는 정상 결과는 **소스 pin/extra 확인**이다. lock 해석값·설치 성공·실행 중 구현을 증명하지 않는다. 모든 strict 결과의 설치 버전 칸은 비우고 runtime 구현은 `NOT_CHECKED`로 남긴다. 소비자는 별도 실제 설치/native 증거로 core/binary 배포 버전과 `psycopg.pq.__impl__`을 확인한다([backend-stack §3.1](backend-stack.md#31-선택-psycopg-3-driver)).

## 9. 열린 결정(사용자 확인 필요; 기본값으로 진행)

| # | 결정 | 기본값(이 문서·레지스트리 반영) |
|---|---|---|
| O-5 | 패키지 식별자 | [ADR-014](../adr/014-common-implementation-without-registry-publishing.md)로 확정. 공개 registry 이름 확보 제외 |
| O-6 | TS 기준선·airport 7.0.2 | 5.9.3 + airport 예외(`until` 2026-12-31, T-433) |
| O-7 | Python 앱 floor 3.12 시점 | 2026-12-22 결정: 전 저장소를 3.12로 맞춘 뒤 3.14로 함께 옮긴다. Manager만 서버의 시스템 Python을 써서 지금부터 3.14다 |
| O-8 | pinvi mobile | 승인된 NativeWind5 RC·Tailwind4/C11 사용. 과거 Tailwind3 예외 후보는 현행 예외가 아님 |
| O-10 | Node/npm | [ADR-018](../adr/018-exact-node-npm-build-toolchain.md)로 확정. 권고 exact patch를 private 빌드·테스트 선택으로 강제하며 일반 floor는 별도 유지 |
| O-16 | 공유 라이브러리·provider SHA | 기본 `providers` 보고 유지; 선택 application 모드는 아래 canonical Git source 검사 |
| O-18 | Renovate | 미설치 전제, [`templates/dependabot.yml`](../../templates/dependabot.yml). 정기 PR은 받지 않는다(§3.9) |

## 10. 근거

- 결정: [design-brief](../plan/design-brief.md) D-06·D-07·D-30·D-31·D-33, §2 O-5~O-10·O-16·O-18, §7.
- 조사: [version-matrix](../survey/cross/version-matrix.md) §1~§7(선언/설치 표, 2026-09-06 최신 조회, 핀 정책 후보 P1~P5, dm 레지스트리 형식), [commonality-matrix](../survey/commonality-matrix.md) §3, [backend](../survey/cross/backend.md) §2.1·§5, [ci-deploy](../survey/cross/ci-deploy.md) §1.3, [inv/map](../survey/inventory/kor-travel-map.md) §9, [inv/ktc](../survey/inventory/kor-travel-concierge.md) §4.1, [inv/ktdm](../survey/inventory/kor-travel-docker-manager.md) §8.
- 조사 오기 정정값은 [survey README](../survey/README.md) §6.2를 따른다(Node 22 동봉 npm 10.9.8, common Python floor 3.11).

### 입력 오류와 자체 검사

`check_versions.py --self-check`는 소비자 버전 조회 없이 레지스트리 형식·판정 정책을 검증한다. 모든 정책 객체의 미지 필드, 잘못된 enforce/버전/날짜/예외/차단 값, 뒤집힌 `floor <= recommended < max`, 겹치는 예외 접두와 빈 검사 범위는 입력 오류(exit 2)다. 현재 지원하지 않는 actions의 `checked: true`와 providers의 report 외 정책도 거부한다. 자체 검사에서 `until` 다음 날부터 `EXEMPT_EXPIRED` 주석과 exit 1을 반환한다. 설치 버전 파싱 실패는 axes 밖의 차단 전용 패키지에도 NO_LOCK, 하한 없는 OR 또는 지원하지 않는 런타임 범위는 NO_ENGINES이며 OK로 바꾸지 않는다. URL은 npm 선언의 `#ref`, Python 선언의 `@rev`, uv lock git source의 전체 SHA fragment를 구분해 실제 ref 위치를 해석하고 임의 query·자산 fragment의 SHA를 고정 근거로 삼지 않는다. 지원 파서의 확대와 실제 소비자 대조는 T-005·T-005a·T-005b에서 검증한다.


### npm 입력 형식 근거

2026-09-07 조회: [npm package-lock 문서](https://docs.npmjs.com/cli/v11/configuring-npm/package-lock-json/)(표시 버전 11.19.1)의 packages·link·shrinkwrap 우선순위와 [node-semver README](https://github.com/npm/node-semver/blob/6e05b7637396ac66522cff8731f07cfe0ef49a29/README.md)의 사전 배포 구분을 참고했다. 이 도구는 안정 버전 수치 비교만 구현하며 node-semver 전체 문법 지원을 주장하지 않는다.


### 전이 npm 참조의 범위

전이 패키지의 git/URL 선언은 resolved가 SHA여도 원 선언이 branch이면 FLOATING_REF다. 전이 numeric/wildcard 선언은 lock 설치본으로 대조하고 직접 manifest의 `*`/`latest` 금지와 구분한다. 기본 npm registry의 `/-/<이름>-<설치버전>.tgz` 경로는 registry 설치본으로 분류한다. 그 외 외부 resolved는 §3.8의 고정 참조 규칙을 적용하므로 미지원 사설 registry/mirror는 FLOATING_REF일 수 있다. 실제 파일 다운로드·integrity 검증은 이 읽기 전용 검사기의 성공 주장에 포함하지 않는다.


## 선택 Python application profile

`versions.json`의 PyPI 축 `application: true`·`exact`와 기존 직접 축은 opt-in application 검사에 사용한다. 2026-11-20의 실제 공유 lock 비교에서 직접 축 외 전이·dev 차이와 서로 같지만 오래된 버전이 확인되어, 원래 네 uv lock의 공유 이름 105개(PyPI 102·Git SDK 3)에서 시작하고, 추가 owned 역할의 소스/실제 설치 교집합 49개와 필요한 정확 동반 배포까지 유한한 catalog로 확장했다. 이 범위가 모든 앱의 실제 전체 전이 의존성을 조사했다는 뜻은 아니다. 값의 정본은 catalog 하나이며 기존 floor/recommended survey와 `--strict-psycopg` 계약은 유지한다. `checked: false`인 새 application 축은 기본 survey에 강제를 추가하지 않는다.

```bash
# consumer와 Common checkout은 형제 디렉터리
python common/tools/check_versions.py consumer --repo kor-travel-weather \
  --strict-python-application --json application-profile.json

# requirements 이미지의 실제 소비 constraints + 별도 실제 설치 관측
python common/tools/check_versions.py consumer --repo kor-travel-concierge \
  --strict-python-application --python-version 3.12 \
  --constraints constraints-application.txt \
  --installed-versions native-installed-versions.json --json application-native.json
```

- 직접 선언뿐 아니라 uv/Poetry lock의 runtime·전이·dev 행과 dependency 참조를 전부 대조한다. 실제 사용하는 catalog 이름의 해석값은 정확 정책과 같아야 하고 원 선언도 허용해야 한다. 오래된 lock, 참조한 행의 삭제, registry 대신 URL로 바꾼 해석값은 실패한다. 전이 항목을 새 직접 의존성으로 올릴 필요는 없다.
- FastAPI/Pydantic/settings를 쓰면 Pydantic/core 짝도 검사한다. Psycopg 3을 직접 선택하면 기존 정확 core/binary guard를 적용한다. 사용하지 않는 driver·dev 도구를 이미지에 추가하지 않는다.
- lock이 없는 경우는 정확 선언 또는 실제 이미지/installer가 소비하는 `--constraints`가 필요하다. 반복 입력과 기존 `-r`/`-c` parser·root 경계를 재사용한다. constraints의 catalog pin은 잠재 소비 때도 틀리지 않도록 모두 검사하되 그 존재만으로 lock 행이나 설치를 요구하지 않는다. Dockerfile/installer 소비 연결은 소비자 계약 시험, 설치 결과는 normal/native 증거로 따로 확인한다.
- `--installed-versions`는 실제 읽은 JSON `{"python":"3.12.7","packages":{"anyio":"4.16.0"}}`를 받는다. catalog와 실제 설치 이름의 교집합만 정확 대조하며, 없는 catalog 항목을 설치하라고 요구하지 않는다. 관측 Python·중복 정규화 이름·잘못된 버전·빈 교집합은 입력 오류(exit 2)다. JSON의 `installedVersionIntersection`은 검사 여부·개수·Python을 기록한다. 입력 파일을 지정하지 않으면 설치본 미검증으로 남긴다.
- 실제 버전 관측은 배포 바이트·동작·Git SDK source 증명이 아니다. `selectedPythonApplication.runtimeImplementation`은 항상 `NOT_CHECKED`다. full Common module/native proof와 실제 consumer smoke를 유지하며, source guard나 JSON 파일 형식만으로 runtime PASS를 만들지 않는다. 선택 profile은 OK 이외 판정에서 exit 1, 입력 해석 오류는 exit 2다.

### 명시적인 build 도구 분류

`pip`·`setuptools`·`wheel`은 catalog의 `buildTool: true`이며 기본 application 집합에 넣지 않는다. 실제 installer/build 환경을 검사할 때만 기존 모드에 `--python-build-tools`를 더한다. 직접 선언/lock·실제 소비 constraints·명시적 설치 관측의 교집합 검사 방식을 그대로 쓰며 없는 도구를 설치하라고 요구하지 않는다. 앱 lock 밖의 installer 도구는 실제 소비 constraints와 설치 관측에 묶으며 앱 lock 행을 새로 요구하지 않는다. 이미 앱이 선언/참조/lock한 도구의 기존 lock 대조는 유지한다. 이 선택 여부는 JSON `buildToolsSelected`에 남긴다.

pip constraints는 설치 요청이 아니다. 실제 pip bootstrap 및 PEP 517 build 격리에 쓰는 constraints와 설치된 도구의 관측을 소비자가 연결한다. runtime에 없는 setuptools/wheel을 새로 적재해 정렬 수치를 만들지 않는다. `pip -c`만으로 격리 build dependency가 고정됐다고 주장하지 않는다.

MCP 실제 사용 시 `requires_dist`의 정확 동반 배포 `mcp-types`도 lock/constraints에서 확인한다. dormant constraint만으로 MCP/동반 배포를 lock이나 이미지에 요구하지 않는다. MCP 2의 공개 서버 API 이관과 transport/도구 schema 보존은 소비자 시험이 소유한다. 기존 일반 survey의 과거 API 차단 기록과 default floor 동작은 이 선택 profile의 수용 증거를 대신하지 않는다.

### 호환 최신과 Python 경계

2026-11-20 [PyPI JSON API](https://docs.pypi.org/api/json/)의 `requires_dist`·`requires_python`을 조회하고 CPython 3.12/3.13·Linux ARM 대상 `uv pip compile --no-build`로 함께 해석했다. metadata 해석은 설치·ABI·실행 검증이 아니다. catalog의 `source`·`note`가 각 값의 근거다. 단일 패키지 latest를 독립 선택하지 않고 다음 실제 상한을 보존한다.

- 현재 Dagster family와 host>=CS 계약을 유지한다. 그 family가 요구하는 coloredlogs·watchdog·grpcio-health-checking 및 protobuf 상한을 함께 따른다. 외부 host family를 이 작업으로 올리지 않는다.
- Graphene/GraphQLRelay의 graphql-core 상한 때문에 gql의 호환 판을 선택한다. botocore/Graphene의 python-dateutil 상한도 지킨다. 이 호환값은 미조사 최신이라고 표시하지 않는다.
- `compatible`은 특정 저장소가 기본 정확 버전을 쓸 수 없을 때만 저장소와 역할을 좁혀 적는다. Python이 3.12로 통일되면서 Concierge의 Python 3.11과 옛 Google SDK용 항목은 지웠다. 옛 SDK를 아직 쓰면 앱 PR에서 먼저 제거한다.
- 앱과 공통 패키지의 `requires-python`은 모두 `>=3.12`다. `--python-version`은 실제 Dockerfile의 Python과 맞춘다.

### Git 전용 SDK

`providers.packages`에서 `ref`가 지정된 Git 전용 SDK는 catalog의 canonical repo·full SHA로 검사한다. source 선언과 uv/Poetry lock의 해석 SHA가 모두 맞아야 하며 PyPI 숫자 버전, 다른 repo, 이전 ref, source/lock 불일치는 실패한다. 기존 requirements의 GitHub archive URL도 full SHA에 묶인 경우 허용한다. Git SDK에 같은 이름의 PyPI 배포가 없다는 이유로 다른 패키지로 바꾸지 않는다. 실제 설치 bytes/readback은 별도 native 경로가 소유한다.

### 범위와 별도 host 프로필

Weather·Transport·Geo·Concierge·Manager backend·Pinvi Python에서 실제 사용하는 축에 적용한다. Manager는 `consumer/backend`, Pinvi는 `consumer/apps/api`와 `consumer/apps/etl`을 각각 application root로 사용할 수 있다. Manager backend의 SQLAlchemy도 검사 대상이며 host 예외로 덮지 않는다. 사용하지 않는 asyncpg/Psycopg/Common Python을 새로 추가하지 않는다.

외부 shared Dagster/Map 소유 daemon-pool 프로필은 별도이다. 그 SQLAlchemy 정확 계약은 [Common Python metadata](../../packages/py/kor-travel-common/pyproject.toml)의 `daemon-pool` extra를 유지한다. application 모드를 그 host dependency root에 적용하거나 이 작업으로 Map source/runtime/CI를 바꾸지 않는다. `dagster` extra는 daemon-pool을 선택하지 않는다. Common package import나 SQLAlchemy entry-point 등록만으로 daemon pool이 활성화되지 않는다.

### Common Python tree

`providers.packages.kor-travel-common`의 `repo`·`ref`·`packageTree`가 정본이다. 직접 사용한 Common Python은 지정 repository/subdirectory와 전체 immutable SHA에 고정하고, lock이 있으면 그 해석 SHA도 선언과 일치해야 한다. canonical ref는 catalog의 검증된 tree에 묶인다. 다른 immutable SHA는 Common catalog checkout의 **로컬 Git object**로 전체 Python package tree가 같음을 증명한 경우 허용한다. 원격 fetch나 설치를 검사기가 실행하지 않는다. shallow checkout에 과거 object가 없으면 fail closed이므로 canonical ref를 쓰거나 Common checkout의 기존 `fetch-depth: 0`을 선택한다.

Common checkout은 consumer의 형제 디렉터리에 둬 자동 root 발견을 오염시키지 않는다. 동일 tree의 Git 문자열 차이만으로 library 코드가 바뀌었다고 주장하지 않는다. Geo의 기존 imported recovery API와 deadline 기본 경로는 소비자 채택 시험으로 별도 보존한다. 기존 UI catalog·npm 축·공개 pack은 이 profile에서 변경하지 않는다.
