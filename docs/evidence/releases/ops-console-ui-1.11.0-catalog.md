# UI·tokens·toast 1.11.0 후보 제작 기록

이 후보는 발행하지 않는다. 앱에서 찾은 고칠 점을 넣은 1.11.1과 1.13.1로 넘어갔다([#332](https://github.com/digitie/kor-travel-common/pull/332)).

main `b2622fb854e8d83f53b0412ce0914349169054fe`([#329](https://github.com/digitie/kor-travel-common/pull/329) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 이 카탈로그의 병합 커밋이다. 같은 커밋에서 [Python 1.13.0](py-1.13.0.md)도 만들었다. 태그와 Release는 아직 없다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51532669962/artifacts/17745963782)이다. ZIP SHA-256은 `db4eb679c5171bd5435a41d70e331b9a6829283fbebd425f4ca1053a7bc50aee`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.11.0.tgz` | 19567 | `d4df5373444687eba9ccec6c9cccafe6a740da1edd697a19f7228576671f5d2a` |
| `kor-travel-tokens-1.11.0.tgz` | 36410 | `a5acd5943c994770f5b30d73560058d722cba3d8d2d90e1ca38b85bec0fde85a` |
| `kor-travel-ui-1.11.0.tgz` | 640574 | `1bf82c82060b18e969c9e749c5b41b25a4f90233cf267fbd17f4df3b699f01fa` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.13.0을 함께 시험한다. PinVi, Map, Geo, Weather, Transport, Forest, Concierge 모두 NOT_RUN이다. 통과하고 적어도 한 앱이 운영에서 정상인 것을 본 뒤 태그와 Release를 만든다.

고칠 일이 나오면 새 커밋에서 묶음과 이 카탈로그를 다시 만든다. 그때 버전 번호가 같으면 파일을 고를 때 위 SHA-256을 대조한다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 앱이 할 일은 [변경 기록](../../../CHANGELOG.md)의 1.11.0 절을 따른다.
- Python 1.13.0도 같은 PR에서 올린다. 화면은 옛 서버의 응답도 읽는다.
