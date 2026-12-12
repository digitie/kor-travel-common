# Python Common 0.1.0.dev10 릴리스 기록

- 태그 `py-v0.1.0.dev10`(annotated, tag object `bc8bb5694ee2a636633f95a48199371d00e42f44`)는 커밋 `f874eaff1dcfaf83de19c7a1f7668450ad0258bf`을 가리킨다. 이 커밋은 [PR129](https://github.com/digitie/kor-travel-common/pull/129)(운영 콘솔 후속)의 머지 커밋이다. 패키지 트리는 `1930d8281d7df6ff36c4bed5f462598f3cfaf221`이며, 이 기록 PR에서 `versions.json` `providers.packages.kor-travel-common`의 ref·packageTree를 같은 값으로 고정한다.
- GitHub Release는 pre-release로 2026-12-12T16:19:27Z에 발행했다. 자산은 wheel·sdist·`SHA256SUMS` 셋이다.
- 소스 커밋의 push CI는 모두 success다: `python-package`(Python 3.11·3.13·ops-postgres PG18, run 48995379653), `common frontend`(run 48995379689), `docs`(run 48995379606).
- 같은 소스(`git archive`)를 uv 0.11.21·python:3.13 컨테이너에서 두 번 빌드했고 두 빌드의 바이트가 같았다. wheel에 `dist-info/licenses/LICENSE`·`NOTICE`가 들어 있다.
- 추가 extra 없이 깨끗한 venv에 wheel을 설치해 확인한 것:
  - `ops.redaction`·`ops.ticket`·`ops.context`·`ops.request_id`·`heartbeat`·`dagster_ops`를 import할 수 있다.
  - `pydantic`·`httpx`·`dagster`는 import되지 않는다.
  - `redact_text("GET /v1/x?key=a")`의 결과는 `GET /v1/x?key=[REDACTED]`, `RunAction.CANCEL`의 값은 `cancel`이다.

## 자산 digest

| 자산 | 크기(바이트) | SHA-256 |
|---|---|---|
| `kor_travel_common-0.1.0.dev10-py3-none-any.whl` | 209465 | `4a9dc662ac8549aa23c2d34a34ba9fe7855773014e193e81fdac2f08a794269b` |
| `kor_travel_common-0.1.0.dev10.tar.gz` | 475654 | `98546cff75d3fc13bbd25601ff4f4d90c58a312adfbe4853ed6d37ddceb5e2c4` |
| `SHA256SUMS` | 216 | `33df11129ce861517b9c1c0d6419ac1da2def789093eef9f09a718923bcfbbb7` |

발행 직후 Release 자산을 다시 내려받아 `sha256sum -c SHA256SUMS`를 돌렸고 두 자산 모두 OK였다. GitHub 자산 digest와도 같았다.

## 변경 범위

dev9(`16f3c42`) 다음은 PR129 한 건이다. 들어간 것:

- 정상 취소 `run.cancel`과 강제 종료 조건 변경
- `ActionStore.resolve_unknown`, `store_patch_sql`, purge 가드와 감사 trigger
- 파이프라인 화면 계약의 `Ops*` 정본화
- 가림 확장
- 호출 기록을 본문이 끝난 시점에 확정하도록 바꾸고 취소된 호출도 기록
- UI 잔여 항목

**Breaking**: 앱을 배포하기 전에 `store_patch_sql(cfg)`를 먼저 적용해야 한다. 세부는 [CHANGELOG](../../../CHANGELOG.md) dev10 절에 있다.

## 함께 동결한 UI

같은 소스 커밋의 main pack으로 ui 0.2.12·tokens 0.1.13·toast 0.1.12 catalog를 동결했다([기록](ops-console-ui-0.2.12-catalog.md)).

## 미실행

- NOT_RUN: `consumer-smoke` 워크플로. 소비자 검증은 각 저장소의 채택 PR CI가 맡는다.
