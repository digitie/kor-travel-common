# Python Common 0.1.0.dev4 릴리스 기록

- 태그 `py-v0.1.0.dev4`(annotated, tag object `d2ec2f9c7c4c7b510b50f01690ff2e1c55075755`, tagger 2026-12-04T06:15:51Z)는 커밋 `ebae0766505b81985de3c072ebbad117d4c04d1d`를 가리킨다. 이 커밋은 [PR107](https://github.com/digitie/kor-travel-common/pull/107)의 머지 커밋이고 패키지 트리는 `89a3b0e5236118d46a17eb7819dade3c7b3915a7`다. 이 기록 PR에서 `versions.json` `providers.packages.kor-travel-common`의 ref·packageTree를 같은 값으로 고정한다.
- GitHub Release는 pre-release로 2026-12-04T06:16:03Z에 발행했다. 자산은 wheel·sdist·`SHA256SUMS` 셋이다.
- 소스 커밋의 `python-package` CI(Python 3.11·3.13)가 success다(push run 47279557103).
- 같은 소스(`git archive`)를 uv 0.11.21·python:3.13 컨테이너에서 두 번 빌드했고 두 빌드의 digest가 같았다. wheel 안에 `dist-info/licenses/LICENSE`·`NOTICE`가 있고 `kortravelcommon/reverse_address.py`가 `_any`(count 비교)를 담는다.

## 자산 digest

| 자산 | 크기(바이트) | SHA-256 |
|---|---|---|
| `kor_travel_common-0.1.0.dev4-py3-none-any.whl` | 87338 | `540a39bca22ae47f423a1de99b0d14414d4fca56232de0eeb20b8c098abaeaf4` |
| `kor_travel_common-0.1.0.dev4.tar.gz` | 301517 | `c12e6cd4fa4bf57b8d85a12237ddadc3b4bafe4b84fa2fc9c9e2f422c2bf35f8` |
| `SHA256SUMS` | 214 | `846fbc962462bcc3ebfacd8cec4d47afbf58857e40fad903d1c2c81dff912c1c` |

발행 직후 Release 자산을 다시 내려받아 `sha256sum -c SHA256SUMS`가 두 자산 모두 OK였고 GitHub 자산 digest와도 같았다.

## 변경 범위

dev3(`aefdc86`) 다음에 `DatabaseAddressSource.has_work`·`pending_failures`의 원천 비교를 `LIMIT 1`에서 `count(*) > 0`으로 바꿨다(술어·반환 같음). `packages/py` 차이는 `reverse_address.py`·시험·버전 문자열뿐이다. `http_health.py`·`build_bytecode.py` bytes는 dev3와 같다. 내용은 [CHANGELOG](../../../CHANGELOG.md)의 py 0.1.0.dev4 절에 있다.

## 소비자 채택

| 소비자 | PR | 상태 |
|---|---|---|
| kor-travel-transport | [kor-travel-transport#352](https://github.com/digitie/kor-travel-transport/pull/352) | 초안. 핀·lock만. 배포 뒤 `reference_payload_fingerprint`가 kor-travel-common 배포 정체성을 포함하므로 T3 reference 산출물이 한 번 재생성된다 |
| kor-travel-weather | [kor-travel-weather#340](https://github.com/digitie/kor-travel-weather/pull/340) | 초안. 핀·lock·`tests/test_common_health_adoption.py` `COMMON_COMMIT` |
| Map·PinVi·공용 Dagster 호스트 이미지 | — | 갱신 불필요. `DatabaseAddressSource`를 쓰지 않고, dev3→dev4 차이는 daemon·webserver 동작과 무관하다 |

## 미실행

- NOT_RUN: `consumer-smoke` 워크플로. 소비자 검증은 위 채택 PR의 각 저장소 CI가 맡는다.
- NOT_RUN: 배포 뒤 운영 `pg_stat_statements` 재측정(기대: transport `has_work` 회당 약 8.5천 블록·0.2~0.35초, weather 약 250 블록).
