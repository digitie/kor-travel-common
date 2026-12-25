# UI·tokens·toast 1.13.1 후보 제작 기록

main `3ebe99638ecfca3b2d9dda613569290ab9c6c1dd`([#345](https://github.com/digitie/kor-travel-common/pull/345) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 이 카탈로그의 병합 커밋이다. 태그와 Release는 아직 없다.

Python은 새로 만들지 않고 [1.15.0](py-1.15.0.md)을 그대로 쓴다. 두 제작 커밋의 Python 패키지 트리는 같다. 앱은 Python 패키지를 1.15.0 제작 커밋에 고정한다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51705283948/artifacts/17817522266)이다. ZIP SHA-256은 `f40b7b430ce214ad83a53c7bdb4f4971d42089b71bf1aadf635bb91c1fd91960`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.13.1.tgz` | 19567 | `5eca692c66212e51a4a04f2bdfc6a5944996d46d4b76121355e2448eefd906fe` |
| `kor-travel-tokens-1.13.1.tgz` | 36409 | `4a090944332070cc9f15268a2587a894393aca7b101a8f6475b1227ef50ed3d7` |
| `kor-travel-ui-1.13.1.tgz` | 677696 | `597e6ab1ed757a43740e40ca6954861d0f2b87b84d847959238c5e80e19d735a` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.15.0을 함께 시험한다. 앱 시험은 모두 NOT_RUN이다. 통과하고 적어도 한 앱이 운영에서 정상인 것을 본 뒤 태그와 Release를 만든다.

고칠 일이 나오면 버전을 올려 새 커밋에서 묶음과 카탈로그를 다시 만든다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.13.1 절과 1.13.0 절을, 앱이 할 일은 [소비자 문서](../../architecture/consumers.md#ui-1130에서-더할-것)를 따른다.
- 시트를 미는 훅이나 공개 지도 화면의 틀을 쓰는 앱은 1.13.0이 아니라 이 버전을 쓴다. 1.13.0을 이미 넣은 다른 앱은 다음 버전에서 올린다.
