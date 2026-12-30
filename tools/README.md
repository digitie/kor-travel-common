# tools — 문서·계획 검증 도구

이 디렉터리는 문서·계획·소스 규칙과 대비를 입력 파일 변경 없이 검사한다. 제품 코드 빌드·테스트는 각 `packages/*`의 도구를 따른다.

| 스크립트 | 검사 내용 | 실행 |
|---|---|---|
| `check_package_peers.mjs` · `sync_package_policy.mjs` | 각 배포물의 식별자·peer를 확인하고 사본을 만든다. | `npm run check:policy` |
| `ci_changed_paths.py` | Git 변경 전후 경로를 NUL 구분으로 읽는다. | `python -m unittest tests.test_ci_changes` |
| `verify-node-modules-lock.mjs` | 실제 설치와 잠금 파일을 대조한다. | `node --test tests/verify-node-modules-lock.test.mjs` |
| `version_freshness.py` | 고정한 버전과 공개된 최신 버전을 비교한다. | `python tools/version_freshness.py --help` |
| `validate_document_links.py` | `docs/`, `packages/`, `tools/`, `templates/`, `tests/`, `LICENSES/`, 루트 Markdown의 저장소 내부 링크 target 존재 여부. 절대 경로 링크는 오류 | `python3 -B -X utf8 tools/validate_document_links.py` |
| `validate_plan.py` | `docs/tasks/T-NNN-*.md` 상세 task의 metadata(상태·우선순위·Gate·선행)와 `docs/tasks.md`/`docs/tasks-done.md` 요약의 일치, 선행 DAG 사이클 | `python3 -B -X utf8 tools/validate_plan.py` |
| `check_versions.py` | 소비 저장소의 지정 `--lockfiles` JSON 배열(또는 일반 탐색 모드)의 `package.json`/`package-lock.json`(v3)/`pyproject.toml`/`uv.lock`/`poetry.lock`/재귀 `requirements*.txt`에서 선언·설치 버전을 읽어 루트 `versions.json`과 대조하고 `OK`~`EXEMPT_EXPIRED` 10종으로 판정(Markdown 표 + JSON + `$GITHUB_STEP_SUMMARY`). 지정 모드는 열거한 lockfile만 읽어 범위가 넓어지지 않는다. 모드는 `versions.json` `consumers.<repo>.enforce`가 소유(`--mode`는 로컬 override). 규칙은 [versions](../docs/standards/versions.md) §3·§8 | `python3 -B -X utf8 tools/check_versions.py <소비 저장소 경로> --lockfiles '["package-lock.json"]' --repo <repo>` 또는 `--manifest <kor-travel-common.lock.json>` |
| `collect_manifests.py` | 예시로 [통합 지도](../docs/integration-map.md)와 [채택 준비 표](../docs/architecture/adoption-readiness.md)를 생성한다. `--write`로 갱신하고 `--check`로 바이트를 대조한다(불일치 1, 입력 오류 2). 실제 체크아웃은 `--consumer`를 반복한다 | `python3 -B -X utf8 tools/collect_manifests.py --check` 또는 `python3 tools/collect_manifests.py --consumer map=../map --out map.md` |
| `validate_manifest.py` | `consumer-manifest.v1` 필수 필드·미지 필드·`enforce` 금지·lockfile 종류·정규 POSIX 상대 경로·`until`/`review` 유효 날짜·`versions.json consumers` 정식 repo key를 strict 검사(exit 0/1). 오류에는 입력 field 원문을 재출력하지 않는다 | `python3 -B -X utf8 tools/validate_manifest.py <kor-travel-common.lock.json>` |
| `check_spdx.py` | 소스 선두 SPDX·저작권·Origin/Modified/Derived-From을 PROVENANCE와 대조. 전체 범위·제외·exit code는 [licensing §5.2](../docs/standards/licensing.md#52-검사-범위와-출처-대조) | `python3 -B -X utf8 tools/check_spdx.py` (`--root`로 fixture 지정) |
| `scan_secrets.py` | 자격증명 값 패턴, 파일·행·규칙 ID만 출력. 스냅샷·예외·exit code는 [CI §8.1](../docs/standards/ci-deploy.md#81-검사-범위와-실패-처리) | `python3 -B -X utf8 tools/scan_secrets.py --all` (`--staged`/`--base <commit>`) |
| `check_prod_redaction.py` | 같은 입력 선택기로 전체 또는 `--scope` 범위의 사설 주소·내부 호스트·운영 서비스 형식 검사 | `python3 -B -X utf8 tools/check_prod_redaction.py --all [--scope docs/]` |
| `fragments.py` | 소비 저장소의 journal·CHANGELOG 조각 형식, PR diff 규칙(직접 편집·조각 수정·접기 내용 대조), 머지 순서 접기. 저장소별 규칙은 `docs/fragments.toml`([템플릿](../templates/fragments)) | `python3 -B -X utf8 tools/fragments.py --root <repo> {status,check,print,policy,apply}` |
| `check_vendored_copies.py` | 소비자의 common 모듈 바이트 동일 사본을 매니페스트 SHA-256·고정 common 커밋·런타임 상수와 대조. 내용은 출력하지 않는다 | `python3 -B -X utf8 tools/check_vendored_copies.py --root <repo> --common-root <common checkout>` |
| `task_ledger.py` | 소비자 task 원장의 malformed 체크박스·활성 마커, 조용한 삭제(완료 원장 이관·감시 원장 근거), fence를 넘지 않는 절 archive 분리 | `python3 -B -X utf8 tools/task_ledger.py --root <repo> {lint,deletions,report,archive}` |
| `check_action_scope.py` | 동작 기록(`ops_action`)을 SQL로 직접 읽으면서 계정 조건(`ACTION_VISIBLE_SQL`)을 빠뜨린 문장. 모든 계정을 봐도 되는 곳에는 `# ops-action: 까닭`을 적는다 | `python3 -B -X utf8 tools/check_action_scope.py <앱의 소스 디렉터리>` |
| `dagster_quiesce.py` | 검사 도구가 아니다. 배포할 때 한 앱의 Dagster 일정과 감지기를 멈추고 되살린다. Linux 서버에서만 쓴다([순서](../docs/runbooks/dagster-quiesce.md)) | 앱 사본으로 실행 |
| `alembic_lint.py` | alembic revision 선언·폭·체인·head와 소스의 alembic 파일 경로 리터럴 | `python3 -B -X utf8 tools/alembic_lint.py --root <repo> [--config alembic-lint.toml]` |
| `deployed_migrations.py` | 운영에 배포한 migration 파일이 그 뒤에 바뀌거나 지워졌는지, 배포 기록이 줄었는지. 배포한 뒤 `record`로 적는다 | `python3 -B -X utf8 tools/deployed_migrations.py --root <repo> {check --base <기준>,record <배포한 커밋>}` |
| `prometheus_rules_lint.py` | 앱 저장소 Prometheus 경보 규칙 파일(`deploy/prometheus/alerts.yml`)의 구조·severity·annotation·duration·`$labels` 생존·`by` 라벨 닫힌 목록·job·계산 gauge 짝·pre-init 선언·시험 존재·Dagster run 실패 규칙 금지(PRL001~012). 표준 라이브러리 YAML 부분집합 파서, 모르는 구문은 실패. 규칙: [prometheus-alerting](../docs/standards/prometheus-alerting.md) | `python3 -B -X utf8 tools/prometheus_rules_lint.py --root <repo> [--config prometheus-rules-lint.toml]` |
| `policy.py` | 앱의 공통 정책 검사를 한 번에 돌린다. 하나가 실패해도 모두 돌린다. push 전에도 같은 명령을 쓴다([절차](../docs/runbooks/ci-gate.md)) | 앱 저장소에서 `python ../kor-travel-common/tools/policy.py` |
| `gate.py` | 필수 검사 `gate`의 판정. `.github/actions/gate`가 부른다 | 직접 실행하지 않는다 |
| `shard_tests.py` | pytest를 파일별 시간으로 나누고 조각의 합이 전체와 같은지 확인한다 | 파일 머리말 |
| `ci_changes.py` | common PR에서 돌릴 검사를 바뀐 경로로 정한다 | `ci.yml`이 부른다 |
| `ci_timing.py` | 여러 저장소의 PR 대기 시간과 대기열을 실행 기록으로 잰다 | 파일 머리말 |
| `check_journal_update.py` | 소스·시험 변경에 journal 조각이 함께 있는지(pre-commit `--staged`, PR `--base`) | `python3 -B -X utf8 tools/check_journal_update.py --root <repo> --staged` |
| `check_aliases.py` | `packages/tokens/aliases`의 `--kt-*` 참조·Tailwind namespace·shadcn 중복·root/dark 완전성·재귀 import와 package/symlink 경계를 검사 | `python3 -B -X utf8 tools/check_aliases.py packages/tokens/aliases` |
| `kt_contrast.py` | canonical `tokens.css`와 순서가 있는 오버라이드의 TK-8 대비 쌍(OKLCH·hex·`var()`·sRGB alpha 합성)을 light/dark로 계산하고 baseline `until`·신규 미달을 판정. `--read-surface muted`로 앱별 추가 읽기 표면을 선언 | `python3 -B -X utf8 tools/kt_contrast.py packages/tokens/tokens.css [override.css ...] [--read-surface muted] [--baseline contrast-baseline.json --fail-new]` |
| `ux_lint.py` | 앱 소스의 UX 금지 규칙 P1~P8(대비 P4a/P4b 포함)을 전체 report하고, W1~W6을 기본 보고에서 따로 적고 검사 모드에서는 실패로 판정하며, `--base` 추가 행·baseline 건수·만료를 판정. `--root`가 지정한 저장소의 Git 기준으로 diff를 계산하며 `--token-files`로 토큰 CSS allowlist를 지정 | `python3 -B -X utf8 tools/ux_lint.py --root <frontend-dir> --baseline ux-baseline.json [--base <sha>] [--token-files tokens.css,brand.css]` |
| `consumer_smoke.py` | `consumers.pins.json`의 소비자 checkout 저장소·40자 SHA·GPL 승인과 후보 npm tarball의 common artifact Release URL·SHA256·GPL metadata·정본 `LICENSE`·`NOTICE`·`THIRD_PARTY_NOTICES.md`·안전한 regular-file archive 구조를 검증. checkout·고정 Node/npm·`npm ci`·type-check·Next webpack/Turbopack 빌드는 workflow가 수행 | `python3 -B -X utf8 tools/consumer_smoke.py --pins consumers.pins.json --role map-tokens --asset candidate.tgz --asset-sha256 <sha256> --asset-url <release-url>` |

소비 저장소용 도구의 재사용 workflow와 채택 절차는 [저장소 공용 도구](../docs/runbooks/repo-tooling.md)가 정본이다.

`validate_document_links.py`·`validate_plan.py`는 canview 저장소의 동명 도구를 kor-travel-common 경로에 맞게 적응한 것이다. 검사 규칙은 [tasks-rule](../docs/tasks-rule.md)과 [documentation maintenance](../docs/runbooks/documentation-maintenance.md)가 정본이며, 도구가 통과했다는 사실은 제품 gate 통과를 뜻하지 않는다.

MDX UX 검사는 `mdx_mask.mjs`와 잠긴 Node 의존을 함께 사용한다. 파서 미설치·잘못된 MDX는 exit 2이며 원문을 출력하거나 fallback으로 PASS 처리하지 않는다. 분석만 수행하며 사용자 import·표현식·플러그인을 실행하지 않는다. 설치 환경은 [개발 환경](../docs/dev-environment.md#6-검증-명령-사다리), 기존 MDX 호환 동작의 변경은 [ADR-016](../docs/adr/016-mdx-parser-for-ux-lint.md)이 정본이다.

회귀 시험(Linux/WSL; Git Bash·PowerShell에서는 `python`/`py -3`):

```bash
npm ci --ignore-scripts
python3 -B -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

매니페스트 기반 버전 검사는 소비자 저장소 루트와 매니페스트 경로를 함께 준다. `lockfiles[].path`와 `.github/workflows`는 저장소 루트에서 해석하고 `scope`가 `root`가 아니면 lockfile 기준 workspace 멤버 선언을 선택한다. lock·동반 선언·workspace·workflow·requirements 재귀 include의 최종 경로가 root 밖이면 exit 2다. 전이 lock scope와 경로는 민감한 값이 보고 채널로 재조합되지 않게 비식별화한다.

```bash
python3 -B -X utf8 tools/check_versions.py <consumer-repo-root> \
  --manifest <consumer-repo-root>/<app-dir>/kor-travel-common.lock.json
```

모든 도구는 Python 3.12+ 표준 라이브러리만 사용하며 Windows Python에서도 동작해야 한다([개발 환경](../docs/dev-environment.md) Tier 2).

`check_versions.py <consumer-root> --repo <consumer> --strict-psycopg`는 선택 psycopg exact/binary 선언·lock guard이며 drift는 exit 1이다. 별도 constraints는 `--constraints <root-relative-path>`로 추가한다. 실제 dependency·constraints 역할, 기본 survey 유지, 설치본/runtime 별도 증거는 [선택 psycopg CI 계약](../docs/standards/versions.md#81-선택-psycopg-3-정확-pin-ci-검사)을 따른다.

`check_versions.py --self-check`는 입력 레지스트리만 검사한다. 소비자 실행에서 검사 범위가 없거나 입력 형식이 잘못되면 exit 2이며, 설치 버전을 해석하지 못하면 NO_LOCK이다. 자체 검사 성공은 소비자 버전 정렬 성공이 아니다.

## Node/npm 도구 선택 검사

`npm run check:toolchain`은 [버전 규약](../docs/standards/versions.md)의 private anchor와 실제
Node/npm을 검사한다. 먼저 Common의 `npm ci --ignore-scripts --engine-strict`로 공식 ini·shell-quote 정확 dependency를 설치한다. `npm run test:toolchain`은 Node 내장 runner와 해당 module로 경로·입력·runtime 음성 대조를
실행한다. CLI는 `--root`, `--registry`, 반복 `--manifest`/`--dockerfile`과 추가 JSON 배열
`--manifests`/`--dockerfiles`를 지원한다. `--runtime` 실행은 npm run을 통해 수행한다.
공개 workspace manifest는 private root를 상속하므로 재발행하지 않는다.

INI 해석은 설치된 공식 package의 전역 typed boolean만 사용하며 수기 parser나 fallback은 없다.
격리 검토 사본도 root package/lock과 SRI 확인된 node_modules/ini와 node_modules/shell-quote의 배포 파일을 함께 둔다.
이 private tool dependency를 앱이나 public C11 package manifest에 추가하지 않는다.

Docker shell의 token 해석은 공식 [shell-quote](https://github.com/ljharb/shell-quote#parsecmd-env) 1.12.0 배포와 lock/SRI로 고정한다(확인: 2026-11-13). 호스트 ENV·shell 실행 없이 whole RUN의 && 외 연산자를 먼저 거부하고 JSON argv는 그대로 검사한다. 지원하는 literal data 명령과 opaque 정적 script 경계는 [버전 규약](../docs/standards/versions.md)에 따른다. 새로운 임의 Docker/shell 해석기를 보증하지 않는다.
