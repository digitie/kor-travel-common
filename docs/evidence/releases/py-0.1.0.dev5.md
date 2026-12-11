# Python Common 0.1.0.dev5 릴리스 기록

- 태그 `py-v0.1.0.dev5`(annotated, tag object `6633e111f93315e8439d4bf4959b239b1b9dd9f2`)는 커밋 `8216eeb4007eef8d34cf882d1e8af6a63d979650`를 가리킨다. 이 커밋은 [PR109](https://github.com/digitie/kor-travel-common/pull/109)의 머지 커밋이고 패키지 트리는 `70b0e48e9732db513b1ec4c4faf0ec3d0a287704`다. 이 기록 PR에서 `versions.json` `providers.packages.kor-travel-common`의 ref·packageTree를 같은 값으로 고정한다.
- GitHub Release는 pre-release로 2026-12-11T21:57:50Z에 발행했다. 자산은 wheel·sdist·`SHA256SUMS` 셋이다.
- 소스 커밋의 `python-package` CI(Python 3.11·3.13)가 success다(push run 48882964967). 같은 커밋의 `docs`·`common frontend`·`workflows selftest`도 success.
- 같은 소스(`git archive`)를 uv 0.11.21·python:3.13 컨테이너에서 두 번 빌드했고 두 빌드의 바이트가 같았다. wheel 안에 `dist-info/licenses/LICENSE`·`NOTICE`와 새 모듈 `dagster_runtime`·`dagster_retry`·`process_role`·`prometheus_multiprocess`가 있다.

## 자산 digest

| 자산 | 크기(바이트) | SHA-256 |
|---|---|---|
| `kor_travel_common-0.1.0.dev5-py3-none-any.whl` | 104344 | `f93417fb27ed3373c1341b65cfb229418c2d31f43032ed71fcd662e7723a3fcd` |
| `kor_travel_common-0.1.0.dev5.tar.gz` | 328088 | `62f128f7ad05c50fbd3846516a3c1049f4fef988cad41acdeccda158c0516acf` |
| `SHA256SUMS` | 214 | `68ef888fbb215de5d153937951677b94a1a032c690628c6f933e86b221e00dd1` |

발행 직후 Release 자산을 다시 내려받아 `sha256sum -c SHA256SUMS`가 두 자산 모두 OK였고 GitHub 자산 digest와도 같았다.

## 변경 범위

dev4(`ebae076`) 다음에 Dagster run 런타임 부품을 더했다(공개 API 추가만). `build_bytecode.py`는 `--source` 추가로 bytes가 바뀌었다(`--stdlib` 동작 같음). 내용은 [CHANGELOG](../../../CHANGELOG.md)의 py 0.1.0.dev5 절에 있다.

## 소비자 채택

| 소비자 | PR | 상태 |
|---|---|---|
| kor-travel-weather | [kor-travel-weather#347](https://github.com/digitie/kor-travel-weather/pull/347) | 초안. 로컬 사본 삭제·`prometheus` extra·이미지 `--source`. 이 기록 병합 뒤 핀을 `8216eeb`, policy ref를 이 기록 커밋으로 바꾼다 |
| kor-travel-transport | [kor-travel-transport#371](https://github.com/digitie/kor-travel-transport/pull/371) | 초안. `app/dagster/runtime.py` 삭제·이미지 `--source`. 같은 재핀 필요(`build_bytecode.py` digest 시험 포함) |
| kor-travel-geo | [kor-travel-geo#663](https://github.com/digitie/kor-travel-geo/pull/663) | 초안. 15분 백업 onramp만 in-process. 같은 재핀 필요 |
| Map·PinVi·공용 Dagster 호스트 이미지 | — | 갱신 불필요. 새 모듈은 opt-in이고 daemon·webserver 동작 차이 없다 |

## 미실행

- NOT_RUN: `consumer-smoke` 워크플로. 소비자 검증은 위 채택 PR의 각 저장소 CI가 맡는다.
- NOT_RUN: 배포 뒤 운영 측정(geo 예약 onramp run 시작 → 성공 p50, 기준 34.0초).
