# UI·tokens·toast 1.14.0 제작 기록

main `5c0c9b51655e06290fd283132fae2468b701a2de`([#353](https://github.com/digitie/kor-travel-common/pull/353) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 [카탈로그 #354](https://github.com/digitie/kor-travel-common/pull/354)의 `b021bf742e74e126792864dd6e6c938caea79df2`이다. Python은 같은 커밋에서 만든 [1.16.0](py-1.16.0.md)을 함께 쓴다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51786966989/artifacts/17850140436)이다. ZIP SHA-256은 `89457aa2e590a0fc396eb66bba2d3dd32fe28c21195e073def10643470901e5a`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.14.0.tgz` | 19566 | `f994e600765c13f41a0c52099ff16f90309ee8c5dc37de8ff61b644db01d986e` |
| `kor-travel-tokens-1.14.0.tgz` | 41177 | `e15f512e6a57c6468b99b75696ed79170a84a3ff3a350be1492f4110f049b60c` |
| `kor-travel-ui-1.14.0.tgz` | 691635 | `1d511c26cbe315d486d4988942244c6bff97a7639e6f7f788f51805f25fb631f` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

여덟 앱의 채택 PR에서 이 제작본과 Python 1.16.0을 함께 시험했다. CI가 모두 통과했고, 발행을 막는 문제는 나오지 않았다. 시험한 내용은 각 PR에 있다: [Geo #740](https://github.com/digitie/kor-travel-geo/pull/740), [Forest #61](https://github.com/digitie/kor-travel-forest/pull/61), [Manager #788](https://github.com/digitie/kor-travel-docker-manager/pull/788), [Map #1738](https://github.com/digitie/kor-travel-map/pull/1738), [PinVi #978](https://github.com/digitie/pinvi/pull/978), [Concierge #378](https://github.com/digitie/kor-travel-concierge/pull/378), [Weather #432](https://github.com/digitie/kor-travel-weather/pull/432), [Transport #481](https://github.com/digitie/kor-travel-transport/pull/481).

여덟 앱이 고정한 제작 커밋, 정책 커밋, 들어 있는 묶음 파일의 해시를 이 기록과 대조했고 모두 같다. Map과 PinVi는 toast를 쓰지 않아 두 묶음만 넣었다. Manager는 Python 파일을 사본으로 두며, 사본도 제작 커밋의 파일과 같다.

쓰면서 찾은 것은 [다음 버전](../../tasks/T-534-next-ui-py.md)에서 고친다.

## 발행

2026-12-26에 제작 커밋에 annotated tag [`tokens-v1.14.0`](https://github.com/digitie/kor-travel-common/releases/tag/tokens-v1.14.0), [`toast-v1.14.0`](https://github.com/digitie/kor-travel-common/releases/tag/toast-v1.14.0), [`ui-v1.14.0`](https://github.com/digitie/kor-travel-common/releases/tag/ui-v1.14.0)을 달고 위 CI 제작본을 그대로 올렸다. 공개한 뒤 다시 받은 세 파일이 표의 SHA-256과 같다.

## 적용 전 확인

- UI·tokens·toast와 Python을 한 번에 올린다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.14.0 절을, 앱이 할 일은 [소비자 문서](../../architecture/consumers.md#ui-1140에서-더할-것)를 따른다.
