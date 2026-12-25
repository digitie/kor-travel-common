# UI·tokens·toast 1.12.1 제작 기록

main `2580ed42f08d5945f4e1ebc45ff9ff69bedc0b29`([#339](https://github.com/digitie/kor-travel-common/pull/339) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 [카탈로그 #340](https://github.com/digitie/kor-travel-common/pull/340)의 `84829748eb41b48bca812483b7ec5d844f4f567c`이다. 같은 커밋에서 [Python 1.14.1](py-1.14.1.md)도 만들었다. 앞의 [1.12.0 후보](ops-console-ui-1.12.0-catalog.md)를 대신하며 1.12.0은 발행하지 않는다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51637355565/artifacts/17789212825)이다. ZIP SHA-256은 `918e74142cb0f6a02fdae5f17260222361e94ffc2bc6afc38f0fd7d080eb3f13`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.12.1.tgz` | 19567 | `7c8e254585f2c4c7141b0d87175a60474bd79368142ee2cd2855f5e150e42a39` |
| `kor-travel-tokens-1.12.1.tgz` | 36409 | `ce89a1490765706312ab3b1bb09ca46a4604b86474e9170ee2036f76129a1172` |
| `kor-travel-ui-1.12.1.tgz` | 647888 | `b404e8614463259812cbc19709960ebd6c91911298199ae76646a1a43f0591d7` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.14.1을 함께 시험했다. 발행을 막는 문제는 나오지 않았다. 앱이 저장소에 넣은 묶음은 이 기록의 파일과 바이트까지 같다. Map은 toast를 쓰지 않는다. Python은 일곱 앱이 이 기록의 제작 커밋에 고정했고, Manager는 필요한 파일만 사본으로 쓴다.

| 앱 | 채택 PR | 로컬 전체 시험 | CI |
|---|---|---|---|
| PinVi | [#975](https://github.com/digitie/pinvi/pull/975) | 통과(API 단위 3,979·통합 1,397, 웹 단위 1,409, 브라우저 370) | 통과 |
| Map | [#1734](https://github.com/digitie/kor-travel-map/pull/1734) | 통과(브라우저 340) | 통과 |
| Geo | [#737](https://github.com/digitie/kor-travel-geo/pull/737) | 지도 타일 1건은 VWorld 키가 필요해 로컬에서 실패. 나머지는 통과(백엔드 단위 2,620·통합 498·Dagster 237, 화면 단위 509, 브라우저 150) | 통과 |
| Weather | [#430](https://github.com/digitie/kor-travel-weather/pull/430) | 통과(백엔드 3,750, 화면 단위 633, 브라우저 111) | 통과 |
| Transport | [#479](https://github.com/digitie/kor-travel-transport/pull/479) | 백엔드 5,081건 가운데 1건 실패. 응답을 2초까지만 기다리는 시험이 바쁜 PC에서 2.8초 걸렸다. 그 파일을 세 번 다시 돌려 모두 통과 | 통과 |
| Forest | [#59](https://github.com/digitie/kor-travel-forest/pull/59) | 통과(백엔드 1,810, 화면 단위 436, 관리 브라우저 76) | 통과 |
| Concierge | [#376](https://github.com/digitie/kor-travel-concierge/pull/376) | 통과(백엔드 1,541, 브라우저 72) | 통과 |
| Manager | [#786](https://github.com/digitie/kor-travel-docker-manager/pull/786) | 통과(백엔드 7,042, 화면 단위 119, 브라우저 28) | 통과 |

PinVi의 CI는 처음에 1건이 실패했다. 시험 도중 1분 창이 바뀌면 횟수가 다시 시작되는 앱의 기존 시험이다. 실패한 작업을 다시 돌려 통과했다.

여덟 앱 모두 이 버전으로 운영에 배포했고, 배포 직후 확인에서 정상이었다.

쓰면서 찾은 것은 [다음 버전](../../tasks.md)에서 고친다. 도움말 단추가 있는 상단 바가 좁은 터치 화면에서 옆으로 2px 넘치고, 앱을 막 띄운 뒤에는 수집 목록과 주기 바꾸기 창의 첫 응답이 느리다.

## 발행

2026-12-25에 제작 커밋에 annotated tag [`tokens-v1.12.1`](https://github.com/digitie/kor-travel-common/releases/tag/tokens-v1.12.1), [`toast-v1.12.1`](https://github.com/digitie/kor-travel-common/releases/tag/toast-v1.12.1), [`ui-v1.12.1`](https://github.com/digitie/kor-travel-common/releases/tag/ui-v1.12.1)을 달고 위 CI 제작본을 그대로 올렸다. 공개한 뒤 다시 받은 세 파일이 표의 SHA-256과 같고 올린 파일과 바이트까지 같다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 앱이 할 일은 [변경 기록](../../../CHANGELOG.md)의 1.12.1 절과 1.12.0 절, [로그인 색과 첫 메뉴 "홈" 채택](../../architecture/consumers.md#20-관리자-로그인-색과-첫-메뉴-홈-채택ui-1120-후보)을 따른다.
- Python 1.14.1도 같은 PR에서 올린다. 화면은 옛 서버의 응답도 읽는다.
