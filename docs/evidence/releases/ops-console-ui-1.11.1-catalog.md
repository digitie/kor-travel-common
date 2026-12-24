# UI·tokens·toast 1.11.1 후보 제작 기록

main `153f356090ccaa007522b6a9bad5e9a7db41123d`([#332](https://github.com/digitie/kor-travel-common/pull/332) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 이 카탈로그의 병합 커밋이다. 같은 커밋에서 [Python 1.13.1](py-1.13.1.md)도 만들었다. 앞의 [1.11.0 후보](ops-console-ui-1.11.0-catalog.md)를 대신하며 1.11.0은 발행하지 않는다. 태그와 Release는 아직 없다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51550509078/artifacts/17753119048)이다. ZIP SHA-256은 `2e22561881f805ad32b6f0e90ccac9c7a7a009c33b23fb810151ce1f50a910ef`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.11.1.tgz` | 19566 | `41988c130302e7e891ea8b9775e8af6dbe7355020279d4b6ffdfeb5b62217720` |
| `kor-travel-tokens-1.11.1.tgz` | 36408 | `bb0c40c4e308f427a5c7b79bb888d9ca084222e692c4c6581708f6d71d6d76a8` |
| `kor-travel-ui-1.11.1.tgz` | 641175 | `5fcf908b5bd9f7f623dd4e85f6803b062fced9262d8e4b18fe4751d871e14749` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.13.1을 함께 시험한다. PinVi, Map, Geo, Weather, Transport, Forest, Concierge 모두 NOT_RUN이다. 통과하고 적어도 한 앱이 운영에서 정상인 것을 본 뒤 태그와 Release를 만든다.

고칠 일이 나오면 버전을 올려 새 커밋에서 묶음과 카탈로그를 다시 만든다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 앱이 할 일은 [변경 기록](../../../CHANGELOG.md)의 1.11.1 절과 1.11.0 절을 따른다.
- Python 1.13.1도 같은 PR에서 올린다. 화면은 옛 서버의 응답도 읽는다.
