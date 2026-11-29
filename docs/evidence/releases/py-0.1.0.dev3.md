# Python Common 0.1.0.dev3 릴리스 기록

- 태그 `py-v0.1.0.dev3`(annotated, tag object `95ed2f51a6636210866e8cccf95ffe8a709e24d0`, tagger 2026-11-28T08:50:13Z)는 커밋 `aefdc8695aecc09fd73c97c083b00e6379681c07`를 가리킨다. 이 커밋은 [PR95](https://github.com/digitie/kor-travel-common/pull/95)의 머지 커밋이고 패키지 트리는 `10aec3730cf1ac19af132424ab7da4d548d09dff`다. `versions.json` `providers.packages.kor-travel-common`의 ref·packageTree와 같다(PR98, 73761c5에서 고정).
- GitHub Release는 pre-release로 2026-11-28T08:50:18Z에 발행했다. 자산은 wheel·sdist·`SHA256SUMS` 셋이다.
- 소스 커밋의 `python-package` CI(Python 3.11·3.13)가 success다(push run 46099700423, 재실행 결과).
- 같은 소스를 uv 0.11.21·python:3.13 환경에서 두 번 빌드했고 두 빌드의 digest가 같았다. wheel을 설치한 뒤 `import kortravelcommon.dagster_ops`를 확인했다(발행자 기록, Release 노트).

## 자산 digest

| 자산 | 크기(바이트) | SHA-256 |
|---|---|---|
| `kor_travel_common-0.1.0.dev3-py3-none-any.whl` | 86933 | `4b282edf503bdb6aee128dde792cb841b3e88f78bbeb8310e4c7cf9aa287eb80` |
| `kor_travel_common-0.1.0.dev3.tar.gz` | 300156 | `fc39353ed301348f9aa77baf526e6f5d5ce50ce77d2c5e3337fa7aa519655618` |
| `SHA256SUMS` | 214 | `829d7e5b444e1d4902610d7ac271d8f2bb0c4ba95ae98f803db6e23c0e90cf31` |

2026-11-29에 이 기록 PR에서 Release 자산을 다시 내려받았다. `sha256sum -c SHA256SUMS`가 두 자산 모두 OK였고 GitHub 자산 digest와도 같았다. wheel 안에 `kortravelcommon/dagster_ops.py`와 `dist-info/licenses/LICENSE`·`NOTICE`가 있다. `license-files`가 `LICENSE`·`NOTICE` 둘이라 `THIRD_PARTY_NOTICES.md`는 dev2와 마찬가지로 wheel에 들어 있지 않다.

## 변경 범위

dev2(`f1faf56`) 다음에 `kortravelcommon.dagster_ops` 모듈을 추가했다. 기존 공개 시그니처는 바뀌지 않았다. 변경 내용은 [CHANGELOG](../../../CHANGELOG.md)의 py 0.1.0.dev3 절에 있다.

## 소비자 채택

| 소비자 | PR | 머지 커밋 | 상태 |
|---|---|---|---|
| kor-travel-map | [#1572](https://github.com/digitie/kor-travel-map/pull/1572) | `6ddb0eba2e4452a67c26467a9619ea1f314cccf3` | 채택(py 0.1.0.dev3·ui 0.2.8·tokens 0.1.9), 2026-11-28 머지 |
| pinvi | [#817](https://github.com/digitie/pinvi/pull/817) | `ca0002ba87f5c1840291d5532c1a7a186f42ea90` | 채택(py 0.1.0.dev3·ui 0.2.8·tokens 0.1.9), 2026-11-28 머지 |
| 공용 Dagster 호스트 이미지(Manager) | — | — | dev2 유지. Manager가 vendored wheel·파일 해시·adoption 시험·이미지 tag를 갱신하기 전까지 daemon·webserver는 dev2다. dev2→dev3의 `packages/py` 차이는 `dagster_ops.py`·시험·README·버전 문자열뿐이라 daemon·webserver 동작은 같다 |

## 미실행

- NOT_RUN: 이 기록 PR에서 두 번째 빌드를 직접 재현하지 않았다. 동일 digest는 발행자 기록을 따른다.
- NOT_RUN: `consumer-smoke` 워크플로. 소비자 검증은 위 두 채택 PR의 각 저장소 CI가 맡았다.
- 외부 선행: Manager의 vendored wheel 갱신과 공용 Dagster 호스트 이미지 재빌드.
