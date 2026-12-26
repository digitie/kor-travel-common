# UI·tokens·toast 1.15.1 후보 제작 기록

main `7e2c07a3f4ba627e61fadcf81a8940600516032a`([#364](https://github.com/digitie/kor-travel-common/pull/364) 병합본)에서 제작했다. 고친 내용은 [#363](https://github.com/digitie/kor-travel-common/pull/363)에 있고, #364는 문서만 바꾼다. 소비 앱의 정책과 gate 기준은 이 카탈로그의 병합 커밋이다. 태그와 Release는 아직 없다.

Python은 새로 만들지 않고 [1.17.0](py-1.17.0.md)을 그대로 쓴다. 두 제작 커밋의 Python 패키지 트리는 같다. 앱은 Python 패키지를 1.17.0 제작 커밋에 고정한다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51907584623/artifacts/17897241514)이다. ZIP SHA-256은 `11b19235af8363ba0a0b61627f556ece70ae12d0e6b9ec07e82aaaea80f541a0`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.15.1.tgz` | 19566 | `b38eb1d6b2f7f62300db938de43348fd64c6dab7b1c649bea39ad908c500edf6` |
| `kor-travel-tokens-1.15.1.tgz` | 41175 | `96cfccb0a8a2870f70d72290bd56fe6839136b667b15f5e51ef4da580922735e` |
| `kor-travel-ui-1.15.1.tgz` | 696602 | `b72bf39c7980766fcaba4be31bfeabc4a4cda0cd2695f6bc48980e551a986cb3` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.17.0을 함께 시험한다. 앱 시험은 모두 NOT_RUN이다. 여덟 앱의 시험과 배포가 끝난 뒤 태그와 Release를 만든다.

고칠 일이 나오면 버전을 올려 새 커밋에서 묶음과 카탈로그를 다시 만든다.

## 적용 전 확인

- UI·tokens·toast와 Python을 한 번에 올린다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.15.1과 1.15.0 절을, 앱이 할 일은 [소비자 문서](../../architecture/consumers.md#ui-1151에서-더할-것)를 따른다.
- 여덟 앱 모두 1.15.0이 아니라 이 버전을 쓴다.
