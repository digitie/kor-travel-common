# UI·tokens·toast 1.12.0 후보 제작 기록

이 후보는 발행하지 않는다. 앱에서 찾은 것을 고친 UI 1.12.1과 Python 1.14.1로 대신한다.

main `8fb7e957931e29d9c5170296eb411e240a078da8`([#337](https://github.com/digitie/kor-travel-common/pull/337) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 이 카탈로그의 병합 커밋이다. 같은 커밋에서 [Python 1.14.0](py-1.14.0.md)도 만들었다. 태그와 Release는 아직 없다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51615645078/artifacts/17780637841)이다. ZIP SHA-256은 `5aee7c158c665030241dca6cf2fb89320178919e20ad727ec4481674019f0cd2`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.12.0.tgz` | 19568 | `614bc8daad1703b6db74b67d7efc2e5bb9911ad4fd0b9f5dbd4e713983570d46` |
| `kor-travel-tokens-1.12.0.tgz` | 36411 | `9ef00084acb91e6b700ae8f0d0be2f637ff38de9964c03a5ac068c6bbe0ac2bc` |
| `kor-travel-ui-1.12.0.tgz` | 646008 | `cec150a0d871c4049a83b6ae84496382ef2930febfdeefaf3f7a7666332db43e` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.14.0을 함께 시험한다. PinVi, Map, Geo, Weather, Transport, Forest, Concierge, Manager 모두 NOT_RUN이다. 통과하고 적어도 한 앱이 운영에서 정상인 것을 본 뒤 태그와 Release를 만든다.

고칠 일이 나오면 버전을 올려 새 커밋에서 묶음과 카탈로그를 다시 만든다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 앱이 할 일은 [변경 기록](../../../CHANGELOG.md)의 1.12.0 절과 [로그인 색과 첫 메뉴 "홈" 채택](../../architecture/consumers.md#20-관리자-로그인-색과-첫-메뉴-홈-채택ui-1120-후보)을 따른다.
- Python 1.14.0도 같은 PR에서 올린다. 화면은 옛 서버의 응답도 읽는다.
