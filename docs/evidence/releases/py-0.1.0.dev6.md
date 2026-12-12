# Python Common 0.1.0.dev6 릴리스 기록

- 태그 `py-v0.1.0.dev6`(annotated, tag object `88dd505e79d31fe6f803846df25a29d24f25bb77`)는 커밋 `cda3c1a7fcdc64acde9a2ab6b2cfeebf35bc73c1`를 가리킨다. 이 커밋은 [PR111](https://github.com/digitie/kor-travel-common/pull/111)의 머지 커밋이고 패키지 트리는 `76eee32098318f26afad1fcf9417ad147780598b`다. 이 기록 PR에서 `versions.json` `providers.packages.kor-travel-common`의 ref·packageTree를 같은 값으로 고정한다.
- GitHub Release는 pre-release로 2026-12-12T02:58:34Z에 발행했다. 자산은 wheel·sdist·`SHA256SUMS` 셋이다.
- 소스 커밋의 `python-package` CI(Python 3.11·3.13)가 success다(push run 48921675741). 같은 커밋의 `common frontend`·`workflows selftest`도 success. `docs` run은 다음 main 병합(#112)의 concurrency로 취소되어 다시 돌렸다(run 48921675841).
- 같은 소스(`git archive`)를 uv 0.11.21·python:3.13 컨테이너에서 두 번 빌드했고 두 빌드의 바이트가 같았다. wheel 안에 `dist-info/licenses/LICENSE`·`NOTICE`와 새 모듈 `heartbeat`·`dagster_heartbeat`가 있다. 깨끗한 venv에 wheel을 설치해 두 모듈 import, `grpc`·`dagster` 미import를 확인했다.

## 자산 digest

| 자산 | 크기(바이트) | SHA-256 |
|---|---|---|
| `kor_travel_common-0.1.0.dev6-py3-none-any.whl` | 117231 | `b85e56d67002edc94304c68b5183768a208c6872d90ba71c6cdd291c9a8b7f22` |
| `kor_travel_common-0.1.0.dev6.tar.gz` | 345651 | `5b234cb5a4818876b75607bbce349048a531b86382e306902376cee008052960` |
| `SHA256SUMS` | 214 | `6e3c8ecf952eafeb2174deee4224448d49f331b83e4145af1db95554b61c2556` |

발행 직후 Release 자산을 다시 내려받아 `sha256sum -c SHA256SUMS`가 두 자산 모두 OK였고 GitHub 자산 digest와도 같았다.

## 변경 범위

dev5(`8216eeb`) 다음에 heartbeat 파일 healthcheck를 더했다(공개 API 추가만): `kortravelcommon.heartbeat`(프로세스 안 serving 경로 점검 → 파일 원자 갱신, 래퍼 `run`, 바깥 escalation `check --escalate-*`), `kortravelcommon.dagster_heartbeat`(Dagster code server inline probe를 프로세스 안으로). 적대 리뷰 반영(바깥 escalation, 비-gRPC 예외 미계수, RPC 공유 예산 등)을 포함한다. 내용은 [CHANGELOG](../../../CHANGELOG.md)의 py 0.1.0.dev6 절에 있다.

## 소비자 채택

| 소비자 | PR | 상태 |
|---|---|---|
| kor-travel-transport | [kor-travel-transport#373](https://github.com/digitie/kor-travel-transport/pull/373) | 초안. code server heartbeat 래퍼 + escalation healthcheck. 이 기록 병합 뒤 핀을 `cda3c1a`, policy ref를 이 기록 커밋으로 바꾼다 |
| kor-travel-weather | [kor-travel-weather#350](https://github.com/digitie/kor-travel-weather/pull/350) | 초안. 같은 재핀 필요 |
| kor-travel-geo | [kor-travel-geo#666](https://github.com/digitie/kor-travel-geo/pull/666) | 초안. 같은 재핀 필요 |
| kor-travel-map | [kor-travel-map#1643](https://github.com/digitie/kor-travel-map/pull/1643) | 초안. 같은 재핀 필요 |
| pinvi | [pinvi#865](https://github.com/digitie/pinvi/pull/865) | 초안. 같은 재핀 필요 |
| kor-travel-concierge | [kor-travel-concierge#295](https://github.com/digitie/kor-travel-concierge/pull/295) | 초안. 같은 재핀 필요 |
| 공용 Dagster 호스트 이미지(Manager vendored wheel) | [kor-travel-docker-manager#687](https://github.com/digitie/kor-travel-docker-manager/pull/687) | 초안. code-server compose 전환과 vendored wheel dev3 → dev6 |

## 미실행

- NOT_RUN: `consumer-smoke` 워크플로. 소비자 검증은 위 채택 PR의 각 저장소 CI가 맡는다.
- NOT_RUN: 배포 뒤 운영 측정(호스트 healthcheck spawn 수·CPU — 기준 odroid Python 분당 약 7.5회·Node 6.7회).
