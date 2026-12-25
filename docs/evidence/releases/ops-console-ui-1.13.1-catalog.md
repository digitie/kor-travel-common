# UI·tokens·toast 1.13.1 제작 기록

main `3ebe99638ecfca3b2d9dda613569290ab9c6c1dd`([#345](https://github.com/digitie/kor-travel-common/pull/345) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 [카탈로그 #347](https://github.com/digitie/kor-travel-common/pull/347)의 `4a4c003ce2429293adf480b5cd91934ddc19978c`이다. 앞의 [1.13.0 후보](ops-console-ui-1.13.0-catalog.md)를 대신하며 1.13.0은 발행하지 않는다.

Python은 새로 만들지 않고 [1.15.0](py-1.15.0.md)을 그대로 쓴다. 두 제작 커밋의 Python 패키지 트리는 같다. 앱은 Python 패키지를 1.15.0 제작 커밋에 고정한다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51705283948/artifacts/17817522266)이다. ZIP SHA-256은 `f40b7b430ce214ad83a53c7bdb4f4971d42089b71bf1aadf635bb91c1fd91960`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.13.1.tgz` | 19567 | `5eca692c66212e51a4a04f2bdfc6a5944996d46d4b76121355e2448eefd906fe` |
| `kor-travel-tokens-1.13.1.tgz` | 36409 | `4a090944332070cc9f15268a2587a894393aca7b101a8f6475b1227ef50ed3d7` |
| `kor-travel-ui-1.13.1.tgz` | 677696 | `597e6ab1ed757a43740e40ca6954861d0f2b87b84d847959238c5e80e19d735a` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

시트를 미는 화면이나 지도 틀을 쓰는 세 앱의 채택 PR에서 이 제작본과 Python 1.15.0을 함께 시험했다. 다섯 앱은 1.13.0 후보와 Python 1.15.0으로 시험했고 다음 버전에서 올린다. 두 버전의 차이는 시트와 지도 틀뿐이다([변경 기록](../../../CHANGELOG.md)). 발행을 막는 문제는 나오지 않았다.

| 앱 | 채택 PR | 화면 버전 | 로컬 시험 | CI |
|---|---|---|---|---|
| PinVi | [#976](https://github.com/digitie/pinvi/pull/976) | 1.13.1 | 통과(API 단위 3,982·통합 1,397, ETL 175, 웹 단위 1,411, 브라우저 372와 지도 174) | 통과 |
| Map | [#1735](https://github.com/digitie/kor-travel-map/pull/1735) | 1.13.0 | 통과(백엔드 단위 5,185·API 2,082·통합 2,170·Dagster 1,375, 화면 단위 625, 브라우저 340) | 통과 |
| Geo | [#738](https://github.com/digitie/kor-travel-geo/pull/738) | 1.13.0 | 지도 타일 1건은 VWorld 키가 필요해 로컬에서 실패. 나머지는 통과(백엔드 단위 2,624·통합 503·Dagster 237, 화면 단위 509, 브라우저 151) | 통과 |
| Weather | [#431](https://github.com/digitie/kor-travel-weather/pull/431) | 1.13.0 | 통과(백엔드 3,752·건너뜀 1, 화면 단위 633, 지도 타일 브라우저 5). 전체 브라우저 시험은 로컬에서 돌리지 않았고 CI에서 111개 통과 | 통과 |
| Transport | [#480](https://github.com/digitie/kor-travel-transport/pull/480) | 1.13.1 | 실패 없음(백엔드 5,044·건너뜀 68, 화면 단위 1,076). 백엔드는 네 묶음을 두 커밋에서 나눠 돌렸고 마지막 커밋에서는 CI로 확인했다. 전체 브라우저 시험의 로컬 기록은 없다 | 통과 |
| Forest | [#60](https://github.com/digitie/kor-travel-forest/pull/60) | 1.13.1 | 통과(백엔드 1,812, 화면 단위 437, 브라우저 118) | 통과 |
| Concierge | [#377](https://github.com/digitie/kor-travel-concierge/pull/377) | 1.13.0 | 통과(백엔드 1,596, 화면 단위 594, 브라우저 73) | 통과 |
| Manager | [#787](https://github.com/digitie/kor-travel-docker-manager/pull/787) | 1.13.0 | 통과(백엔드 7,048, 화면 단위 119, 브라우저 28) | 통과 |

여덟 앱 모두 표의 버전으로 운영에 배포했고, 배포 직후 확인에서 정상이었다.

쓰면서 찾은 것은 [다음 버전](../../tasks/T-533-next-ui-py.md)에서 고친다.

## 발행

2026-12-25에 제작 커밋에 annotated tag [`tokens-v1.13.1`](https://github.com/digitie/kor-travel-common/releases/tag/tokens-v1.13.1), [`toast-v1.13.1`](https://github.com/digitie/kor-travel-common/releases/tag/toast-v1.13.1), [`ui-v1.13.1`](https://github.com/digitie/kor-travel-common/releases/tag/ui-v1.13.1)을 달고 위 CI 제작본을 그대로 올렸다. 공개한 뒤 다시 받은 세 파일이 표의 SHA-256과 같다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.13.1 절과 1.13.0 절을, 앱이 할 일은 [소비자 문서](../../architecture/consumers.md#ui-1130에서-더할-것)를 따른다.
- 시트를 미는 훅이나 공개 지도 화면의 틀을 쓰는 앱은 1.13.0이 아니라 이 버전을 쓴다. 1.13.0을 이미 넣은 다른 앱은 다음 버전에서 올린다.
