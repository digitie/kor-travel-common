# Python Common 0.1.0.dev8 릴리스 기록

- 태그 `py-v0.1.0.dev8`(annotated, tag object `d1df9b813a4aeab420aadd4c21ec853d498105cd`)는 커밋 `060ee844b6e57db68b17a32344201e41b9316315`를 가리킨다. 이 커밋은 [PR116](https://github.com/digitie/kor-travel-common/pull/116)(운영 콘솔 P0b, T-322)의 머지 커밋이고 패키지 트리는 `a2344e4d3cae2608d21db4747c2f1c4fa0e7c16c`다. 이 기록 PR에서 `versions.json` `providers.packages.kor-travel-common`의 ref·packageTree를 같은 값으로 고정한다.
- GitHub Release는 pre-release로 2026-12-12T07:03:10Z에 발행했다. 자산은 wheel·sdist·`SHA256SUMS` 셋이다.
- 소스 커밋의 `python-package` CI(Python 3.11·3.13·ops-postgres PG18)가 success다(push run 48943277245). 같은 커밋의 `common frontend`(run 48943277284)·`docs`(run 48943277256)도 success.
- 같은 소스(`git archive`)를 uv 0.11.21·python:3.13 컨테이너에서 두 번 빌드했고 두 빌드의 바이트가 같았다. wheel 안에 `dist-info/licenses/LICENSE`·`NOTICE`와 새 모듈 `ops/{context,request_id,store,action_store,log_handler,request_log}.py`가 있다. 깨끗한 venv(추가 extra 없음)에 wheel을 설치해 `ops.request_id`·`ops.context`·`ops.redaction`·`ops.ticket`·`heartbeat` import와 `pydantic`·`httpx`·`dagster` 미import를 확인했다.

## 자산 digest

| 자산 | 크기(바이트) | SHA-256 |
|---|---|---|
| `kor_travel_common-0.1.0.dev8-py3-none-any.whl` | 194632 | `50b77b849c316c21956068efe7630d3df37b3fb3beba04746de254ea8145e376` |
| `kor_travel_common-0.1.0.dev8.tar.gz` | 453862 | `a5dab41c1fca2b7e2fdc3a5ff9809d6968300d7a7a933d817cd779fbca38cda9` |
| `SHA256SUMS` | 214 | `3756dedd2a7a5d299d838f3638e67c2f2a4225cc88e0d9f5e82c0a7607928c21` |

발행 직후 Release 자산을 다시 내려받아 `sha256sum -c SHA256SUMS`가 두 자산 모두 OK였고 GitHub 자산 digest와도 같았다.

## 변경 범위

dev7(`088fa94`) 다음 PR116 한 건(공개 API 추가만, 제거 없음): `kortravelcommon.ops`의 동작 멱등 저장소 `ActionStore`, 저장 레코드 DDL(`ops_action`·`ops_log`·`ops_request_log`·`ops_call_log`, 감사 보호 trigger), `OpsLogHandler`, `RequestLogMiddleware`, `RequestIdMiddleware`, stdlib `ops.context`, `QueueCallSink` 수명주기 보강. dev7이 P0b 병합 전에 발행돼 같은 버전 재발행 금지 규칙에 따라 dev8로 올렸다. 내용은 [CHANGELOG](../../../CHANGELOG.md)의 py 0.1.0.dev8 절에 있다.

## 함께 동결한 UI

같은 소스 커밋의 main pack으로 ui 0.2.10·tokens 0.1.11·toast 0.1.10 catalog를 동결했다([기록](ops-console-ui-0.2.10-catalog.md)).

## 소비자 채택

Map·PinVi의 운영 콘솔 P1 채택(설계 §13)이 이 dev8과 ui 0.2.10을 처음 쓴다. 채택 PR은 각 저장소에서 연다(이 저장소는 소비자를 고치지 않는다). 기존 H1 heartbeat 소비자(dev7 재핀 중)는 dev8로 다시 올릴 필요가 없다(heartbeat 변경 없음).

## 미실행

- NOT_RUN: `consumer-smoke` 워크플로. 소비자 검증은 채택 PR의 각 저장소 CI가 맡는다.
