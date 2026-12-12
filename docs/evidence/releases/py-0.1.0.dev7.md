# Python Common 0.1.0.dev7 릴리스 기록

- 태그 `py-v0.1.0.dev7`(annotated, tag object `567b9e26be65ed33e760ae302e128af046dad10a`)는 커밋 `088fa9450471b5317580f0c23139633115a1728e`를 가리킨다. 이 커밋은 [PR115](https://github.com/digitie/kor-travel-common/pull/115)의 머지 커밋이고 그 앞에 [PR114](https://github.com/digitie/kor-travel-common/pull/114)(운영 콘솔 P0, 같은 dev7 버전)가 들어 있다. 패키지 트리는 `e43de92a030c98d193af038e68a0d4a5b653bf34`다. 이 기록 PR에서 `versions.json` `providers.packages.kor-travel-common`의 ref·packageTree를 같은 값으로 고정한다.
- GitHub Release는 pre-release로 2026-12-12T06:07:33Z에 발행했다. 자산은 wheel·sdist·`SHA256SUMS` 셋이다. ui 0.2.10(같은 PR114)은 이 Python 발행에 포함되지 않는다.
- 소스 커밋의 `python-package` CI(Python 3.11·3.13·ops-postgres)가 success다(push run 48938630780). 같은 커밋의 `common frontend`(run 48938630799)·`docs`(run 48938630821)도 success.
- 같은 소스(`git archive`)를 uv 0.11.21·python:3.13 컨테이너에서 두 번 빌드했고 두 빌드의 바이트가 같았다. wheel 안에 `dist-info/licenses/LICENSE`·`NOTICE`와 `heartbeat`·`dagster_heartbeat`·`ops` 모듈이 있다. 깨끗한 venv에 wheel을 설치해 `check_heartbeat`의 `pid1_started` 인자, `grpc`·`dagster` 미import를 확인했다.

## 자산 digest

| 자산 | 크기(바이트) | SHA-256 |
|---|---|---|
| `kor_travel_common-0.1.0.dev7-py3-none-any.whl` | 176313 | `bc1b156bf7d80f20d205f25fe360e3e0bfbb346ea10c34ae24328de475220171` |
| `kor_travel_common-0.1.0.dev7.tar.gz` | 435467 | `65f8aa5f4e01e209ba0a2358682eac0ac00bb638e3909197e5e33bede198ed33` |
| `SHA256SUMS` | 214 | `ee13a53d9b89b3fefe9ae83b24dba56f3c76bf1fa9bd2e09bfa7679756832645` |

발행 직후 Release 자산을 다시 내려받아 `sha256sum -c SHA256SUMS`가 두 자산 모두 OK였고 GitHub 자산 digest와도 같았다.

## 변경 범위

dev6(`cda3c1a`) 다음 두 변경(공개 API 추가만, 제거 없음):

- PR114 운영 콘솔 P0 공용 프리미티브 — 새 extra `ops`(`kortravelcommon.ops` 원장 DDL·tailer·live WS·ticket·cursor·redaction·signature), `kortravelcommon.http.bounded_request`의 호출 로그 인자(기본 `None`).
- PR115 heartbeat check 재시작 고리 수정(H1 적대 리뷰 P1) — 파일 BOOTTIME이 PID 1 시작보다 앞서거나(앞 컨테이너 실행) 지금보다 앞서면(앞 부팅) escalation하지 않고 unhealthy(1)만, 죽이기 전 PID가 heartbeat 래퍼인지 cmdline 확인. 실제 컨테이너 재현: dev6 45초 재시작 6회 → dev7 0회. `heartbeat.py`·`dagster_heartbeat.py`는 PR114가 건드리지 않았다.

내용은 [CHANGELOG](../../../CHANGELOG.md)의 py 0.1.0.dev7 절에 있다.

## 소비자 채택

| 소비자 | PR | 상태 |
|---|---|---|
| Transport | [kor-travel-transport#373](https://github.com/digitie/kor-travel-transport/pull/373) | 초안. 이 기록 병합 뒤 핀을 `088fa94`(dev7), policy ref를 이 기록 커밋으로 바꾼다 |
| Weather | [kor-travel-weather#350](https://github.com/digitie/kor-travel-weather/pull/350) | 초안. 이 기록 병합 뒤 핀을 `088fa94`(dev7), policy ref를 이 기록 커밋으로 바꾼다 |
| Geo | [kor-travel-geo#666](https://github.com/digitie/kor-travel-geo/pull/666) | 초안. 이 기록 병합 뒤 핀을 `088fa94`(dev7), policy ref를 이 기록 커밋으로 바꾼다 |
| Map | [kor-travel-map#1643](https://github.com/digitie/kor-travel-map/pull/1643) | 초안. 이 기록 병합 뒤 핀을 `088fa94`(dev7), policy ref를 이 기록 커밋으로 바꾼다 |
| PinVi | [pinvi#865](https://github.com/digitie/pinvi/pull/865) | 초안. 이 기록 병합 뒤 핀을 `088fa94`(dev7), policy ref를 이 기록 커밋으로 바꾼다 |
| Concierge | [kor-travel-concierge#295](https://github.com/digitie/kor-travel-concierge/pull/295) | 초안. 이 기록 병합 뒤 핀을 `088fa94`(dev7), policy ref를 이 기록 커밋으로 바꾼다 |
| 공용 Dagster 호스트 이미지(Manager vendored wheel) | [kor-travel-docker-manager#687](https://github.com/digitie/kor-travel-docker-manager/pull/687) | 초안. 이 기록 병합 뒤 핀을 `088fa94`(dev7), policy ref를 이 기록 커밋으로 바꾼다 |

Manager #687은 vendored wheel dev6 → dev7과 dagster-host 이미지 tag(내용 해시)를 함께 바꾼다. Manager #685의 H1 사전 점검은 escalation healthcheck에 dev7(`pid1_started`)을 요구한다.

## 미실행

- NOT_RUN: `consumer-smoke` 워크플로. 소비자 검증은 위 채택 PR의 각 저장소 CI가 맡는다.
- NOT_RUN: 배포 뒤 운영 측정(호스트 healthcheck spawn 수·CPU).
