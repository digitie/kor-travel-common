# kor-travel-common CI·배포·운영 규약

이 문서는 [규칙 문서 색인](README.md)에 속한 재사용 워크플로 계약·CI 하드닝·포트·명명·컨테이너 최소 규약·redaction·common 자체 CI의 정본이다. 마지막 갱신: 2026-12-25.

릴리스 절차(태그·rc·CHANGELOG)는 [release](../runbooks/release.md), 소비자 도입 절차는 [consumer adoption](../runbooks/consumer-adoption.md), 버전 값은 [versions](versions.md)·`versions.json`이 정본이다. 이 문서는 계약과 기본값만 정한다.

## 1. 목표와 기준

- 짧은 정책 검사는 공용 `policy-check.yml` 하나로, 필수 검사의 판정은 공용 action `gate` 하나로 맞춘다([ADR-027](../adr/027-single-gate-required-check.md)). lint, 시험, 빌드는 앱마다 달라 앱의 workflow에 둔다(§3.4).
- 다른 브랜치를 대상으로 쌓은 PR은 전체 시험을 실행한다. 필수 검사 gate는 기본 브랜치가 확인되지 않은 PR의 범위 축소를 거부한다. 수동 실행에서만 켜는 Transport 운영 시험 live-e2e의 조건은 policy가 별도로 검사한다.
- 권한, 시간 제한, runner, action의 고정 방법은 §4를 모든 저장소가 따른다.
- 포트의 정본은 Manager의 `docs/ports.md` 하나다. 이 문서는 규칙만 인용하고 앱별 값을 옮기지 않는다.
- 운영 호스트·자격증명은 문서에 넣지 않는다. common 전체 트리는 prod 도메인/IP redaction 대상이다.

## 2. 문서 사용법

| 변경 대상 | 상세 정본 |
|---|---|
| 재사용 워크플로 이름·inputs·단계 배포 | 이 문서 §3 |
| 워크플로 하드닝 기본값·액션 버전 | 이 문서 §4, 값은 `versions.json` `actions` 절 |
| 포트 대역·슬롯·sibling 등록 | Manager `docs/ports.md`(정본), 이 문서 §5(슬롯 규칙) |
| 서비스/컨테이너/이미지/볼륨/네트워크/env 접두 | 이 문서 §6 |
| Dockerfile·compose 최소 규약 | 이 문서 §7 |
| prod redaction·secret scan | 이 문서 §8, 절차는 [agent workflow](../runbooks/agent-workflow.md) §7 |
| common 자체 CI job·branch protection | 이 문서 §9, 현행 파일 [docs.yml](../../.github/workflows/docs.yml) |
| 패키지 릴리스·태그·rc | [release](../runbooks/release.md), D-11·D-31 |
| Python 품질 게이트 내용 | [backend-stack](backend-stack.md) §4 |
| 프론트 품질 게이트 내용 | [frontend-stack](frontend-stack.md) |
| 개발 환경(Windows Tier 2·WSL) | [dev-environment](../dev-environment.md) |
| 결정 이유 | [ADR-003](../adr/003-linux-wsl-canonical-env-windows-tier2-worktree.md)·[ADR-005](../adr/005-release-channel-immutable-tags-semver-0x.md)·[ADR-008](../adr/008-version-alignment-policy.md)([ADR 색인](../adr/README.md)) |

## 3. 재사용 워크플로 계약

### 3.1 호출 규칙

| ID | 규칙 | 근거 |
|---|---|---|
| CI-1 | 호출 형식은 `uses: digitie/kor-travel-common/.github/workflows/<name>.yml@<40자 커밋>`이다. 한 앱의 workflow는 모두 같은 커밋을 쓴다. `@main` 같은 이동 참조는 금지한다 | `ci` §2.3; D-07 |
| CI-2 | 새로 옮기는 앱의 필수 검사는 `gate` 하나다. 아직 옮기지 않은 앱은 정책별 workflow의 `name` input(`frontend-consumer-guard.yml`에는 없다)에 지금의 필수 검사 이름을 넘겨 지킨다 | [ADR-027](../adr/027-single-gate-required-check.md) |
| CI-3 | 도입은 앱의 workflow에 job을 더하는 방식이다. 앱만의 job은 유지하고, 공용 검사가 대신한 job만 같은 PR에서 지운다. Prometheus 규칙의 정적 검사와 `promtool` 시험은 공용 검사로 대신할 수 있다([PA-27](prometheus-alerting.md)) | `ci` §2.2; [절차](../runbooks/ci-gate.md) |
| CI-4 | 운영 시스템을 호출하는 job은 필수 검사로 두지 않고 `workflow_dispatch`나 스케줄로 나눈다 | `ci` §2.2 |
| CI-5 | common은 공개 저장소다. 다른 저장소에서 그대로 부를 수 있다. 접근할 수 없는 환경은 고정한 커밋을 `.kor-travel-common`에 checkout해 `tools/*.py`를 직접 돌린다([consumer adoption](../runbooks/consumer-adoption.md)) | `ci` §2.3 |
| CI-6 | 재사용 워크플로 변경은 common `workflows-selftest` job(fixture `tests/fixtures/python-app`·`node-app`)을 통과해야 하며 독립 리뷰를 면제하지 않는다 | `ci` §4 |

### 3.2 workflow와 inputs

새로 붙이는 앱은 `policy-check.yml`을 쓴다. 아래 정책별 workflow는 아직 옮기지 않은 앱을 위해 남긴 것이며 새로 붙이지 않는다. input의 정본은 각 파일이다.

| workflow | 하는 일 |
|---|---|
| `policy-check.yml` | `kor-travel-common.policy.toml`에 적은 검사를 모두 돌리고 실패한 이름을 모아 보인다. common 커밋을 입력으로 받지 않는다(CI-48) |
| `versions-check.yml` | lockfile의 버전을 `versions.json`과 견준다 |
| `contrast-check.yml` | 토큰의 대비를 잰다. 보고만 한다 |
| `docs-check.yml` | 문서 링크, 운영 정보, 할 일 목록(선택) |
| `redaction-check.yml` | 운영 정보 |
| `task-ledger-check.yml` | 할 일 목록과 상세 문서가 맞는지 |
| `fragments-check.yml` | 작업 기록 조각 |
| `vendored-copies-check.yml` | 공용 코드의 사본이 고정한 원본과 같은지 |
| `alembic-check.yml` | migration의 순서와 head |
| `prometheus-rules-check.yml` | 경보 규칙의 정적 검사와 `promtool` 시험([prometheus-alerting](prometheus-alerting.md)) |
| `frontend-consumer-guard.yml` | 프런트 버전, lock, Docker 도구 기준 |

`frontend-guard-lag-report.yml`과 `consumer-smoke.yml`은 common에서만 돌린다.

composite action은 `gate`(ADR-027), `setup-python-app`, `setup-node-app`이다. 옮기는 절차는 [CI policy와 gate](../runbooks/ci-gate.md)에 있다. 정책 검사별 재사용 workflow는 모든 앱이 `policy-check.yml`로 옮긴 뒤 지운다.

### 3.3 호출 예시

`<커밋>`은 두 곳이 같은 40자 SHA다. 전체 모양과 옮기는 순서는 [CI policy와 gate](../runbooks/ci-gate.md)에 있다.

```yaml
jobs:
  policy:
    uses: digitie/kor-travel-common/.github/workflows/policy-check.yml@<커밋>
  backend:            # 앱의 job은 그대로 둔다
    # ...
  gate:
    needs: [policy, backend]
    if: ${{ !cancelled() }}
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    steps:
      - uses: digitie/kor-travel-common/.github/actions/gate@<커밋>
        with:
          needs: ${{ toJSON(needs) }}
```

### 3.4 만들지 않는 것

앱의 lint, 형 검사, 시험, 빌드를 통째로 도는 공용 workflow(`node-quality`, `python-quality`)와 OpenAPI·생성 타입 비교 workflow는 만들지 않는다([ADR-020](../adr/020-python-ui-scope-after-resurvey.md)). 앱마다 하는 일이 달라 앱의 CI에 둔다. 공용 정책 검사는 `policy-check.yml`, 필수 검사의 판정은 composite action `gate`로 맞춘다.

## 4. 하드닝 기본값

| ID | 기본값 | 근거 |
|---|---|---|
| CI-7 | `permissions: contents: read`를 워크플로 최상위에 두고 쓰기 권한은 job 단위로만 연다 | `ci` §1.3 |
| CI-8 | PR이나 push로 직접 시작하는 workflow에 `concurrency`를 둔다: `group: <name>-${{ github.event.pull_request.number \|\| github.sha }}`, `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`. `<name>`에는 그 파일만의 이름을 적고 **`github.workflow`를 쓰지 않는다.** `workflow_call`로 불리면 부른 쪽 이름이 되어 서로 취소할 수 있다. 불리기만 하는 workflow에는 두지 않아도 된다. 부른 쪽이 취소되면 함께 취소된다 | [T-518](../tasks/T-518-ci-speed-and-uniformity.md) |
| CI-9 | 모든 job에 `timeout-minutes`(기본 30; docker 60·postgis 30 허용) | `ci` §1.3 |
| CI-10 | `runs-on: ubuntu-24.04` 고정(`ubuntu-latest` 금지 — 러너 이미지 갱신에 무방비). common `tools` job은 `windows-2025`에서 실행(D-03 Tier 2, Linux 쪽은 §9의 `docs` 등) | `ci` §1.3 |
| CI-11 | PR에서는 `ref: ${{ github.event.pull_request.head.sha \|\| github.sha }}`로 head SHA를 체크아웃한다(merge ref 아님) | `ci` §1.3 |
| CI-12 | action은 `owner/repo@<40자 SHA> # vX.Y.Z` 형식으로 고정한다. 값은 `versions.json`의 `actions` 절이 정본이다 | `vm` §4.4 |
| CI-13 | `secrets.*`는 원칙적으로 0개다. CI 더미값(DB 접속 문자열·`NEXT_PUBLIC_*`)은 평문 허용하되 실제 운영값과 달라야 하고 redaction guard 대상이다 | `ci` §1.3·§1.11 |
| CI-14 | 캐시는 `setup-node` npm cache, `setup-uv` `enable-cache`, common의 `setup-python-app`·`setup-node-app`만 쓴다. common action은 main에서만 저장하려고(CI-51) 안에서 `actions/cache`로 npm과 pip의 내려받기 폴더를 다룬다. `node_modules`·`.venv` 자체는 캐시하지 않는다 | `ci` §1.3 |
| CI-15 | 설치 명령은 lock을 소비한다: `npm ci --no-audit --no-fund`(선택 `--ignore-scripts`), `uv sync --locked`. `npm install`·`pip install -e`는 CI에서 금지 | [backend-stack](backend-stack.md) BE-2 |

### 4.1 골격 예시

재사용 워크플로의 머리 부분이다. 불리기만 하므로 `concurrency`가 없다(CI-8). `<sha>`는 자리이며 실제 값은 `versions.json` `actions` 절에서 가져온다.

```yaml
name: example-check
on:
  workflow_call:
    inputs:
      config: { type: string, default: example.toml }
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@<sha> # vX.Y.Z
        with:
          ref: ${{ github.event.pull_request.head.sha || github.sha }}
          persist-credentials: false
```

### 4.2 PR 검사의 모양 (2026-12-22)

근거는 [CI 조사](../reports/2026-12-22-ci-survey.md)와 [ADR-027](../adr/027-single-gate-required-check.md)이다. 새로 만들거나 고치는 workflow부터 따르고, 옮기는 순서는 [T-518](../tasks/T-518-ci-speed-and-uniformity.md)이 정한다.

| ID | 규칙 |
|---|---|
| CI-46 | PR 검사는 `ci.yml` 하나에 모으고 필수 검사는 `gate` 하나로 한다. job 이름에 언어나 데이터베이스 버전을 넣지 않는다. 표준 이름은 `changes`, `policy`, `lint`, `backend`, `frontend`, `e2e`, `image`, `gate`다 |
| CI-47 | 경로로 범위를 줄일 때는 workflow의 `paths`가 아니라 `changes` job이 정한다. 모르는 경로는 모두 돌린다. main push에서는 줄이지 않는다. **base가 기본 branch가 아닌 PR에서도 줄이지 않는다**(base를 바꿔도 검사가 다시 돌지 않는다). 범위나 통과를 정하는 도구가 바뀌면 모두 돌린다. 불린 workflow 안에는 job의 `if`를 두지 않고 `ci.yml`로 옮긴다. 안에서 건너뛴 job은 `gate`에 성공으로 보인다([ADR-027](../adr/027-single-gate-required-check.md)) |
| CI-48 | 공통 버전, 작업 기록, 문서, 사본, migration 같은 짧은 정책 검사는 `policy` job 하나에서 돌린다. 하나가 실패해도 나머지를 마저 돌리고 실패한 검사의 이름을 모두 보인다. push 전에 같은 검사를 한 명령으로 돌릴 수 있어야 한다 |
| CI-49 | 앱은 운영과 같은 언어 버전 하나로 시험한다. 라이브러리는 지원하는 가장 낮은 버전과 앱이 쓰는 버전으로 시험한다. 버전은 `.python-version`과 `.nvmrc`에 한 번만 적는다 |
| CI-50 | 시험을 나누면 조각의 합이 전체 목록과 같고 겹치지 않는지 확인한다. 가장 긴 조각이 평균의 1.2배를 넘으면 다시 나눈다. 준비 시간이 시험 시간의 3분의 1을 넘으면 더 나누지 않는다 |
| CI-51 | 의존성 캐시는 main에서만 저장하고 PR은 읽기만 한다 |
| CI-52 | 다른 workflow가 끝나기를 기다리는 job을 두지 않는다 |
| CI-53 | 흔들리는 시험을 재시도로 가리지 않는다. 자체 runner는 공개 저장소에 쓰지 않는다 |

## 5. 포트 규칙

| ID | 규칙 | 근거 |
|---|---|---|
| CI-16 | **정본은 Manager의 `docs/ports.md`** 하나다: `12000 + 순번 × 100 + offset`, DB `+0`, API `+1`, `+2`부터 추가, Web `+5`. 대역을 새로 쓰거나 바꾸는 것은 Manager PR로만 한다 | `ci` §1.9 |
| CI-17 | 슬롯: `00` DB, `01` API(`/metrics`도 같은 포트), `02` worker·Dagster·MCP, `03` 보조 지표, `04` 로컬 관측 예약, `05` Web, `06~09` 추가 Web·BFF, `10~99` 임시·E2E | `ci` §3.1-2 |
| CI-18 | 컨테이너 안에서도 호스트와 **같은** 포트로 연다. 안쪽 포트를 다르게 쓰는 앱은 매니페스트 `exceptions[]`에 등록한다 | `ci` §1.6 |
| CI-19 | 앱의 대역은 `docs/ports.md`의 표에 줄로 등록한다. `+5`가 아닌 Web 포트는 예외로 등록한다 | `ci` §1.9 |
| CI-20 | common 시험은 포트를 실행할 때 정한다. common은 운영 포트를 갖지 않는다 | [ADR-015](../adr/015-common-shared-systems-scope.md) |
| CI-21 | 컨테이너 이름은 `<project>-<role>[-<lane>]`을 권한다. 지금 이름을 바꿀지는 Manager가 정한다 | `ci` §3.2 |

앱별 대역은 여기에 옮기지 않는다.

## 6. 명명 표준

새로 짓는 이름에 적용한다. 이미 있는 이름은 바꾸지 않아도 되고, 바꿀 때는 그 이름을 쓰는 스크립트도 함께 고친다.

| ID | 대상 | 표준 | 비고 |
|---|---|---|---|
| CI-22 | 앱 자체 compose 서비스명 | 짧은 역할명 고정 어휘: `postgres`, `api`, `web`, `dagster`, `dagster-daemon`, `mcp`, `scheduler`, `migrate`, `rustfs`, `rustfs-init`, `prometheus`, `grafana`, `cadvisor`, `backup` | 앱은 compose 프로젝트명으로 구분한다 |
| CI-23 | Manager 통합 compose 서비스명 | `<project>-<role>`(`kor-travel-geo-api`, `pinvi-web`) | — |
| CI-24 | `container_name` | `<project>-<role>[-<lane>]`, `${<PREFIX>_<ROLE>_CONTAINER:-…}`로 바꿀 수 있게 한다 | CI-21 |
| CI-25 | 이미지명 | `<project>-<role>:<tag>`; tag 어휘 `latest-main`(로컬 최신 main 빌드), `local`(작업 트리), `ci-<sha>`(CI 검증). 배포 단위는 digest나 소스 커밋이지 tag가 아니다. 변형 접미(`-gdal`)는 `<role>` 뒤 | — |
| CI-26 | 볼륨 | `<project>-<purpose>`(`kor-travel-map-postgres`) | 이미 있는 볼륨은 `name:`으로 고정한다 |
| CI-27 | 네트워크 | bridge는 `<project>-net`, host 모드는 `network_mode: ${<PREFIX>_DOCKER_NETWORK_MODE:-host}` | 목적이 따로 있는 네트워크는 그 이름을 쓴다 |
| CI-28 | compose 프로젝트명 | 파일 `name: <project>[-<stack>]`. 디렉터리명 의존 금지 | — |
| CI-29 | health 경로 | `/health`(liveness) + `/readyz`(readiness) + `/version` — [openapi](openapi.md) M5 | — |
| CI-30 | env 접두 | 앱당 단일 접두 필수. 신규 `KOR_TRAVEL_<APP>_`, 기존 `KTG_`·`KTC_`·`KTDM_`·`PINVI_` 유지. 브라우저 노출은 `NEXT_PUBLIC_<접두>`·`EXPO_PUBLIC_<접두>`. compose 인프라 키(`POSTGRES_*`·`RUSTFS_*`)와 외부 API 키(`KMA_API_KEY` 등)는 예외 목록 | [backend-stack](backend-stack.md) BE-12 |
| CI-31 | 약칭 | `transport`(옛 이름 airport, `kta`), `ktc`, `ktdm`, `geo`(env `KTG`), `map`(env `KOR_TRAVEL_MAP`), `weather`(env `KOR_TRAVEL_WEATHER`), `forest`, `pinvi` | — |
| CI-32 | Manager `.env.example`에 있는 앱 키의 사본 | 앱의 `.env.example`과 같은지 두 저장소가 확인한다 | 공용 도구는 없다 |

## 7. Dockerfile·compose 최소 규약

새로 만들거나 고치는 이미지에 적용한다. 베이스 이미지를 고르는 방법은 [container-base-images](container-base-images.md)에 있다. 컨테이너로 돌지 않는 Manager는 예외다.

| ID | 규칙 | 근거 |
|---|---|---|
| CI-33 | 멀티스테이지 + 최종 스테이지 non-root(`groupadd --system` / `useradd --system … --shell /usr/sbin/nologin`) | `ci` §3.3 |
| CI-34 | `HEALTHCHECK`는 Dockerfile 또는 compose 중 **한 곳**. 명령은 이미지에 이미 있는 런타임으로(`python -c urllib`, `node -e fetch`, `pg_isready -p <port>` — `-p` 누락 시 영원히 unhealthy) | `ci` §3.3 |
| CI-35 | 베이스 이미지는 `<image>:<tag>@sha256:<digest>` 병기. `latest` 참조 금지 | `vm` §3.4 |
| CI-36 | OCI 라벨 `org.opencontainers.image.revision` 필수, `org.opencontainers.image.licenses=GPL-3.0-or-later`([licensing](licensing.md) §6) | [licensing](licensing.md) §6 |
| CI-37 | 빌드는 lock을 소비한다(`uv sync --locked --no-dev`, `npm ci`). dev 서버 이미지(`CMD npm run dev`)를 production으로 쓰지 않는다 | `ci` §3.3 |
| CI-38 | `.gitattributes`는 `* text=auto eol=lf` + 바이너리 목록 | [.gitattributes](../../.gitattributes) |
| CI-39 | 배포한 뒤 `/health` 200과 로그인 왕복(또는 같은 뜻의 검사)을 확인하는 절차를 앱의 runbook에 둔다 | `ci` §1.10 |

## 8. redaction·secret scan

| ID | 규칙 | 근거 |
|---|---|---|
| CI-40 | common의 추적 파일과 ignore되지 않은 새 파일 전체를 `check_prod_redaction.py --all`로 검사한다. `.prod-redaction-patterns`에 사설 IPv4/IPv6·내부 호스트·운영 서비스/DNS의 일반 형식을 정규식으로 둔다. 실제 운영 값은 패턴에도 쓰지 않는다. 소비자는 opt-in | D-18 |
| CI-41 | `docs/survey/**`도 검사한다. 과거 조사에 남은 민감 값은 [보안 정정 기록](../survey/README.md#9-t-009-보안-정정)에 따라 placeholder로 치환하고 기준 커밋·나머지 조사 사실은 보존한다. 디렉터리 전체 제외는 허용하지 않는다 | AGENTS 비밀·운영 정보 금지 |
| CI-42 | `scan_secrets.py`는 `.secret-scan-patterns`의 값 형태·개인키·제공자 token/hash·URL 자격증명 패턴으로 차단한다. 필드명만 찾는 기존 보안 grep은 수동 감사 보조이며 자동 fail 기준과 구분한다. 원문은 출력하지 않고 파일·행·규칙 ID만 출력한다. `.env.example`에는 placeholder만 둔다 | D-18 |
| CI-43 | `git add -A`·`git add .` 금지, staged diff 직접 읽기, 경로별 명시 stage — 절차는 [agent workflow](../runbooks/agent-workflow.md) §7 | [agent workflow](../runbooks/agent-workflow.md) §7 |
| CI-44 | `.gitignore`에 `.env`, `.env.*`, `!.env.example`, `*.local.md`, `*.local.sh`가 있어야 한다 | `ci` §1.11 |
| CI-45 | GitHub Actions secret은 0개가 원칙이며 `github.token`만 쓴다. 외부 저장소 체크아웃이 필요하면 공개 저장소 + 태그 참조로 해결한다 | `ci` §1.11 |

### 8.1 검사 범위와 실패 처리

두 CLI는 Python 3.12 표준 라이브러리와 Git만 사용한다. 기본/`--all`은 추적 파일 및 ignore되지 않은 새 파일의 현재 내용, `--staged`는 변경 파일의 index blob, `--base <commit>`은 해당 commit과 HEAD 사이 변경 파일의 HEAD blob을 검사한다. 변경 파일 전체를 읽으며 삭제된 파일과 삭제된 행은 성공 근거로 세지 않는다. 빈 변경 범위는 exit 2·NOT_RUN이다.

정책 파일도 같은 스냅샷에서 읽는다. unstaged 수정으로 staged 비밀이나 정책을 가리는 것을 막는다. `--patterns`는 저장소 상대 경로이며 기본 파일을 바꿀 때는 정책 diff도 두 독립 리뷰 대상이다. Git 추적 밖의 무시된 로컬 파일·과거 commit 전체는 검사 범위가 아니다.

패턴 파일은 TOML `version = 1`, `[[patterns]]`의 고유 `id`·`regex`를 갖는다. 예외가 필요한 경우 `[[allowlist]]`의 정확한 `path`·`rules`·한국어 `reason`을 검토받는다. wildcard·없는 파일·없는 규칙·빈 사유는 오류다. 파일 내용 전체를 읽되 허용된 규칙의 일치 수를 별도 표시한다. 현재 예외는 없다.

exit 0은 선택 범위의 패턴 일치가 없거나 명시적 예외로 처리됐다는 뜻이다. 발견은 exit 1, Git/경로/정책/읽기/UTF-8/NUL 오류는 exit 2다. 심볼릭 링크·junction·submodule·바이너리는 조용히 건너뛰지 않고 오류로 처리한다. 예약 호스트 `host.docker.internal`·`gateway.docker.internal`, loopback·문서 예시 주소 대역은 운영 주소 패턴과 구분한다.

선택한 정책의 패턴에 파일명·부모 디렉터리를 포함한 경로가 일치하면 본문·allowlist와 무관하게 원문 없는 입력 오류(exit 2)로 중단한다. 그 실행의 발견 목록도 출력하지 않는다. 정책 정규식의 컴파일 깊이 초과는 traceback 없이 같은 입력 오류로 처리한다. 경로 검사도 선택한 패턴의 범위 안에서만 보장한다.

정규식은 모든 비밀·도메인을 식별하는 보증이 아니다. 분할·암호화된 값, 새 제공자 형식과 업무 맥락은 staged diff 수동 감사와 독립 리뷰로 보완한다. source나 패턴 파일에 실제 값을 복사해 탐지 규칙을 만들지 않는다.

## 9. common 자체 CI

checkout과 언어 준비 action은 커밋으로 고정하고, 권한·동시 실행·시간 제한을 둔다. `docs`, `common frontend`, `python-package`의 job은 PR의 head 커밋을 받고, 받은 커밋이 맞는지 확인해 요약에 남긴다. `ci`의 `changes`와 `gate`만 바뀐 범위를 정하려고 병합한 상태(merge ref)를 받는다. 최상위 권한, 러너, 받는 커밋, action 고정은 `tests/test_workflow_rules.py`가 본다.

| workflow·job | 언제 | 내용 | 러너 |
|---|---|---|---|
| `docs` / `docs` | PR, push `main`·`codex/release-*` | 공백 → 별칭·SPDX → 문서 링크 → 할 일 목록 → 도구 시험 → 운영 정보 전체 트리(CI-40) | ubuntu-24.04 |
| `docs` / `tools` | 같음 | Windows Tier 2: 정책 도구, 비밀·운영 정보, 도구 시험. 같은 Linux 검사는 `docs`·`secret-scan`·`check-versions`가 맡는다 | windows-2025 |
| `docs` / `secret-scan` | 같음 | CI-42 패턴, 전체 트리 | ubuntu-24.04 |
| `docs` / `check-versions` | 같음 | 버전 목록 자기 검사와 고정 fixture의 보고 | ubuntu-24.04 |
| `docs` / `packages` | 같음 | tokens·UI의 빌드·검사·시험·pack, toast의 pack, 따로 떼어 낸 앱에 설치해 webpack과 Turbopack 빌드, 브라우저 시험. 제작본을 커밋별로 보관한다 | ubuntu-24.04 |
| `common frontend` | PR(`changes`가 정함), push `main`, `workflow_dispatch` | 프런트 정책·lint·형 검사·doctor·빌드·시험·생성물 비교 | ubuntu-24.04 |
| `python-package` | 같음 | 패키지 시험, PostgreSQL 시험, 빌드, 고지 파일, 설치한 wheel의 import | ubuntu-24.04 |
| `workflows selftest` | PR(`changes`가 정함), push `main`(경로 필터) | 재사용 workflow를 fixture로 호출 | ubuntu-24.04 |
| `ci` / `gate` | PR | 위 결과를 모은 필수 검사 | ubuntu-24.04 |
| `consumer-smoke` | `workflow_dispatch` | §9.1 | ubuntu-24.04 |
| `frontend-guard-lag-report` | 매주, `workflow_dispatch` | 앱이 고정한 커밋과 지금 기준의 차이를 보고한다. 실패로 막지 않는다 | ubuntu-24.04 |

**릴리스 제작본의 실행 경로([ADR-014](../adr/014-common-implementation-without-registry-publishing.md))**: 제작본은 병합된 커밋의 push 실행에서만 만든다. PR의 성공은 다른 병합 커밋의 실행으로 세지 않는다. 실행의 커밋과 제작본의 커밋이 릴리스 커밋과 같아야 한다. `docs`의 job은 `main`과 `codex/release-*` push에서 모두 돈다. `python-package`는 `main` push에서만 돌므로 `codex/release-*`에서 Python을 발행하려면 먼저 그 실행 경로를 더한다. 절차는 [release](../runbooks/release.md)에 있다.

**PR의 검사와 `gate`**: PR에서는 [ci.yml](../../.github/workflows/ci.yml)이 `docs`·`frontend`·`python-package`·`workflows selftest`를 부르고 필수 검사 `gate` 하나로 모은다([ADR-027](../adr/027-single-gate-required-check.md)). 무엇이 필요한지는 `changes` job의 [ci_changes.py](../../tools/ci_changes.py)가 정한다. 기본은 실행이고, 결과에 영향이 없다고 확인한 경로만 바뀌면 건너뛴다. `docs`는 늘 돈다. 건너뛴 검사는 PR에 `skipped`로 보이며 통과로 적지 않는다. 다른 파일이 결과에 영향을 주게 되면 같은 PR에서 그 규칙과 시험을 고친다. main과 `codex/release-*` push는 각 workflow가 직접 돌고 경로를 가리지 않는다. `workflows selftest`의 main push만 경로 필터가 있다.

**동시 실행**: PR은 `ci.yml`이 이전 실행을 통째로 취소한다. `docs`·`python-package`·`common frontend`·`workflows selftest`는 같은 PR의 이전 실행을 취소한다. `docs`(main·`codex/release-*`)와 `python-package`·`common frontend`의 push는 commit별 group이라 push 실행을 취소하거나 대기 중에 교체하지 않는다. `workflows selftest`가 호출하는 정책별 재사용 워크플로는 ref별 취소 group을 가지므로 main 연속 push에서 앞 run의 내부 job이 취소될 수 있다(재사용 동작은 소비자 영향 때문에 바꾸지 않는다). 계정 러너가 포화일 때 지연 대부분은 job queue이므로 shard로 job 수를 늘리지 않는다.

**Windows 비밀·운영 정보 검사 범위**: 전체 트리 검사는 PR마다 Linux `secret-scan`·`docs`가 수행한다. `tools (windows-2025)`는 PR에서 변경 파일(`--base`)만, main·release push에서 전체 트리(`--all`)를 검사한다. 추가·수정 파일이 없는 PR은 notice와 step summary에 `NOT_RUN(추가·수정 파일 없음)`을 남긴다. Windows에서만 나는 `--all` 회귀(symlink·junction·미추적 파일 처리)는 merge 뒤 main push에서 드러날 수 있다. 이를 막는 것은 [release](../runbooks/release.md) 준비의 필수 CI(`docs`·`tools` 등) green 수동 확인이다. `tools/prepare_frontend_release.py`는 같은 run의 `packages` job만 확인하므로 프런트 제작본을 쓰는 사람은 같은 run의 `tools (windows-2025)` 성공도 확인한다.

PR 필수 검사의 이름과 설정 절차는 [branch protection](../runbooks/branch-protection.md)에 있다. check-versions의 표는 [고정 fixture](../../tests/fixtures/version-report/README.md)이며 앱의 실측이 아니다.

### 9.1 `consumers.pins.json`과 consumer-smoke

[consumers.pins.json](../../consumers.pins.json)은 후보 npm 패키지를 넣어 볼 앱과 커밋을 적는다. `url`은 앱 저장소, `revision`은 40자 소문자 SHA, `package`는 후보 패키지, `approval`은 승인 상태와 근거 할 일, 허가서다. PR로만 고친다.

`consumer-smoke.yml`은 `workflow_dispatch`로만 돌린다. `role`, 후보 tarball의 `asset-url`과 `asset-sha256`, `common-ref`를 받아 핀, 승인, digest, 패키지 정보를 확인한 뒤 앱을 고정한 커밋으로 받아 후보를 설치하고 형 검사와 두 가지 빌드를 돌린다. `asset-url`과 `package.repository`는 common의 패키지 Release여야 하고, tarball에는 GPL `LICENSE`와 비어 있지 않은 `NOTICE`·`THIRD_PARTY_NOTICES.md`가 있어야 한다. common fixture의 성공은 앱의 성공으로 세지 않는다.

## 10. 릴리스 참조

패키지별 태그(`tokens-vX.Y.Z`·`ui-vX.Y.Z`·`py-vX.Y.Z`), `-rc.N` → 소비자 PR 검증 → 정식, GitHub Release 자산 tarball/wheel + `SHA256SUMS`, 태그 불변·재발행 금지, CHANGELOG 단일 파일 패키지별 H3(D-11·D-18·D-31). 절차는 [release](../runbooks/release.md)가 정본이다.

## 11. 검증 gate

| gate | 검사 | 실패 조건 |
|---|---|---|
| 워크플로 하드닝 | workflow의 §4 기본값(리뷰로 본다. `workflows-selftest`는 fixture로 호출만 한다) | `ubuntu-latest`, SHA 미핀, `permissions` 누락, `@main` 참조 |
| 포트 | 소비자 매니페스트 `exceptions[]`의 내부 포트 예외, Manager `docs/ports.md` 등록 | 미등록 대역 사용 |
| 명명 | 신규 compose 파일의 CI-22·CI-28·CI-30 준수(리뷰 체크리스트) | 접두 2개 이상, 디렉터리명 의존 프로젝트 |
| 컨테이너 | Dockerfile CI-33~CI-37(리뷰 체크리스트) | non-root 아님, digest 없음, `latest` |
| redaction·secret | CI-40·CI-42 | 패턴 일치 |

## 12. 열린 결정

Windows는 Tier 2(도구와 문서 검사만)이고 common의 CI는 amd64만 돌린다. arm64 이미지는 앱이 만든다([container-base-images](container-base-images.md)). 그 밖에 열린 것은 없다.

## 13. 근거

- 결정: [ADR-003](../adr/003-linux-wsl-canonical-env-windows-tier2-worktree.md), [ADR-020](../adr/020-python-ui-scope-after-resurvey.md), [ADR-027](../adr/027-single-gate-required-check.md), [설계 브리프](../plan/design-brief.md) D-03·D-06·D-07·D-10·D-11·D-18·D-31.
- 조사: [CI 조사(2026-12-22)](../reports/2026-12-22-ci-survey.md), [ci-deploy 횡단 비교(2026-09)](../survey/cross/ci-deploy.md), [version-matrix 횡단 비교](../survey/cross/version-matrix.md).
