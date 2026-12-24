# UI·tokens·toast 1.12.1 후보 제작 기록

main `2580ed42f08d5945f4e1ebc45ff9ff69bedc0b29`([#339](https://github.com/digitie/kor-travel-common/pull/339) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 이 카탈로그의 병합 커밋이다. 같은 커밋에서 [Python 1.14.1](py-1.14.1.md)도 만들었다. 태그와 Release는 아직 없다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51637355565/artifacts/17789212825)이다. ZIP SHA-256은 `918e74142cb0f6a02fdae5f17260222361e94ffc2bc6afc38f0fd7d080eb3f13`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.12.1.tgz` | 19567 | `7c8e254585f2c4c7141b0d87175a60474bd79368142ee2cd2855f5e150e42a39` |
| `kor-travel-tokens-1.12.1.tgz` | 36409 | `ce89a1490765706312ab3b1bb09ca46a4604b86474e9170ee2036f76129a1172` |
| `kor-travel-ui-1.12.1.tgz` | 647888 | `b404e8614463259812cbc19709960ebd6c91911298199ae76646a1a43f0591d7` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.14.1을 함께 시험한다. PinVi, Map, Geo, Weather, Transport, Forest, Concierge, Manager 모두 NOT_RUN이다. 통과하고 적어도 한 앱이 운영에서 정상인 것을 본 뒤 태그와 Release를 만든다.

고칠 일이 나오면 버전을 올려 새 커밋에서 묶음과 카탈로그를 다시 만든다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 앱이 할 일은 [변경 기록](../../../CHANGELOG.md)의 1.12.1 절과 1.12.0 절, [로그인 색과 첫 메뉴 "홈" 채택](../../architecture/consumers.md#20-관리자-로그인-색과-첫-메뉴-홈-채택ui-1120-후보)을 따른다.
- Python 1.14.1도 같은 PR에서 올린다. 화면은 옛 서버의 응답도 읽는다.
