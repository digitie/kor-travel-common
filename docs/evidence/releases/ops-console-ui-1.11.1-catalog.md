# UI·tokens·toast 1.11.1 제작 기록

main `153f356090ccaa007522b6a9bad5e9a7db41123d`([#332](https://github.com/digitie/kor-travel-common/pull/332) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 [카탈로그 #334](https://github.com/digitie/kor-travel-common/pull/334)의 `efa7d358a5e47fcb07ef0084a467116482d49d75`이다. 같은 커밋에서 [Python 1.13.1](py-1.13.1.md)도 만들었다. 앞의 [1.11.0 후보](ops-console-ui-1.11.0-catalog.md)를 대신하며 1.11.0은 발행하지 않는다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51550509078/artifacts/17753119048)이다. ZIP SHA-256은 `2e22561881f805ad32b6f0e90ccac9c7a7a009c33b23fb810151ce1f50a910ef`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.11.1.tgz` | 19566 | `41988c130302e7e891ea8b9775e8af6dbe7355020279d4b6ffdfeb5b62217720` |
| `kor-travel-tokens-1.11.1.tgz` | 36408 | `bb0c40c4e308f427a5c7b79bb888d9ca084222e692c4c6581708f6d71d6d76a8` |
| `kor-travel-ui-1.11.1.tgz` | 641175 | `5fcf908b5bd9f7f623dd4e85f6803b062fced9262d8e4b18fe4751d871e14749` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.13.1을 함께 시험했다. common을 고칠 일은 나오지 않았다. 일곱 앱이 저장소에 넣은 묶음의 SHA-256, lock의 integrity, Python 핀이 모두 이 기록과 같다.

| 앱 | 채택 PR | 로컬 전체 시험 | CI |
|---|---|---|---|
| PinVi | [#972](https://github.com/digitie/pinvi/pull/972) | 통과 | 통과 |
| Map | [#1732](https://github.com/digitie/kor-travel-map/pull/1732) | 통합 시험 4건 실패. 앞선 시험의 순서에 따라 갈리며 앱의 main에서도 같다. 나머지는 통과 | 통과 |
| Geo | [#735](https://github.com/digitie/kor-travel-geo/pull/735) | 지도 타일 1건은 VWorld 키가 필요해 로컬에서 실패. 나머지는 통과 | 통과 |
| Weather | [#429](https://github.com/digitie/kor-travel-weather/pull/429) | 통과 | 통과 |
| Transport | [#478](https://github.com/digitie/kor-travel-transport/pull/478) | 통과 | 통과 |
| Forest | [#56](https://github.com/digitie/kor-travel-forest/pull/56) | 시험 PC의 설치 파일이 달라져 1건 실패. 다시 설치해 관련 시험을 모두 통과 | 통과 |
| Concierge | [#375](https://github.com/digitie/kor-travel-concierge/pull/375) | 통과 | 통과 |

Concierge, Geo, Forest, Map, PinVi는 운영에서도 이 버전으로 정상인 것을 확인했다. Weather와 Transport도 발행한 뒤 운영에서 정상인 것을 확인했다.

## 발행

2026-12-24에 제작 커밋에 annotated tag [`tokens-v1.11.1`](https://github.com/digitie/kor-travel-common/releases/tag/tokens-v1.11.1), [`toast-v1.11.1`](https://github.com/digitie/kor-travel-common/releases/tag/toast-v1.11.1), [`ui-v1.11.1`](https://github.com/digitie/kor-travel-common/releases/tag/ui-v1.11.1)을 달고 위 CI 제작본을 그대로 올렸다. 공개한 뒤 빈 폴더에 다시 받은 세 파일이 표의 SHA-256과 같고 올린 파일과 바이트까지 같다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 앱이 할 일은 [변경 기록](../../../CHANGELOG.md)의 1.11.1 절과 1.11.0 절을 따른다.
- Python 1.13.1도 같은 PR에서 올린다. 화면은 옛 서버의 응답도 읽는다.
