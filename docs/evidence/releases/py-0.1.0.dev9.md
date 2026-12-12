# Python Common 0.1.0.dev9 릴리스 기록

- 태그 `py-v0.1.0.dev9`(annotated, tag object `d84685e6363b2d95dad3164236cabb0e9e8eec01`)는 커밋 `16f3c426e2dacef901b9181ea3673dc2085b801b`를 가리킨다. 이 커밋은 [PR123](https://github.com/digitie/kor-travel-common/pull/123)의 머지 커밋이다(PR120 T-324·PR122 T-323 화면 포함). 패키지 트리는 `06867d25025768c4316ed53578549c732863e200`이다. 이 기록 PR에서 `versions.json` `providers.packages.kor-travel-common`의 ref·packageTree를 같은 값으로 고정한다.
- GitHub Release는 pre-release로 2026-12-12T14:42:48Z에 발행했다. 자산은 wheel·sdist·`SHA256SUMS` 셋이다.
- 소스 커밋의 push CI가 모두 success다: `python-package`(Python 3.11·3.13·ops-postgres PG18, run 48983523080), `common frontend`(run 48983523064), `docs`(run 48983523058).
- 같은 소스(`git archive`)를 uv 0.11.21·python:3.13 컨테이너에서 두 번 빌드했고 두 빌드의 바이트가 같았다. wheel 안에 `dist-info/licenses/LICENSE`·`NOTICE`가 있다. 깨끗한 venv(추가 extra 없음)에 wheel을 설치해 `ops.redaction`·`ops.ticket`·`ops.context`·`ops.request_id`·`heartbeat`를 import했고 `pydantic`·`httpx`·`dagster`가 import되지 않음을 확인했다. `redact_text("http://203.0.113.5:80/x?key=a")` → `http://redacted.invalid:80/x?key=[REDACTED]`.

## 자산 digest

| 자산 | 크기(바이트) | SHA-256 |
|---|---|---|
| `kor_travel_common-0.1.0.dev9-py3-none-any.whl` | 200662 | `a798cbb59f1c00762e2d6434de259dd4df462e05e1d3147b938f12e68697b6e8` |
| `kor_travel_common-0.1.0.dev9.tar.gz` | 462881 | `669528b70ee92d283a4755025ac23277b2a4634ea7ebde34a8f861c2b1da5d0e` |
| `SHA256SUMS` | 214 | `5d9bdd578b300c355dc78a09898079aed6e37a0fa4e643d6c624677a9c7c9a01` |

발행 직후 Release 자산을 다시 내려받아 `sha256sum -c SHA256SUMS`가 두 자산 모두 OK였고, GitHub 자산 digest와도 같았다.

## 변경 범위

dev8(`060ee84`) 다음 세 PR이다. [CHANGELOG](../../../CHANGELOG.md)의 dev9 절에 자세히 적었다.

- PR123: 호출 로그 예외 격리(`record_call`), URL 가림 구조 유지(공인 IP → `redacted.invalid`, 사설·기반 시설 IP 유지), LiveHub 원장 변경 1012, `useOpsLive` 1012/1006 재연결, 운영 계약 schema 이름 `Ops*`, `RequestLogMiddleware` route prefix(`route_template`).
- PR122(T-323): `OpsAllowedAction.dry_run`과 파이프라인 화면.
- PR120(T-324): 로그·호출·타임라인 모델과 화면.

**Breaking**: 계약 이름이 `Ops*`로 바뀌고 가림 출력 모양이 바뀐다.

## 함께 동결한 UI

같은 소스 커밋의 main pack으로 ui 0.2.11·tokens 0.1.12·toast 0.1.11 catalog를 동결했다([기록](ops-console-ui-0.2.11-catalog.md)).

## 소비자 채택

- Map·PinVi·Geo·Concierge 등 호출 로그·가림을 쓰는 앱은 dev9와 ui 0.2.11로 다시 핀한다.
- `Ops*` 이름 치환, 가림 기대값 갱신, 앱 쪽 우회(hook try 감싸기, OpenAPI schema 개명, `RequestLogMiddleware` 하위 클래스) 제거는 CHANGELOG dev9 절의 "이관"을 따른다.
- 서버는 자기 UI가 ui 0.2.11을 채택한 뒤에만 `dry_run` 항목을 내려 준다. dev8 모델(`extra="forbid"`)은 이 항목을 거절한다.

## 미실행

- NOT_RUN: `consumer-smoke` 워크플로. 소비자 검증은 채택 PR의 각 저장소 CI가 맡는다.
