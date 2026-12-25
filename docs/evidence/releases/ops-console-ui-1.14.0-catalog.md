# UI·tokens·toast 1.14.0 후보 제작 기록

main `5c0c9b51655e06290fd283132fae2468b701a2de`([#353](https://github.com/digitie/kor-travel-common/pull/353) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 이 카탈로그의 병합 커밋이다. 태그와 Release는 아직 없다. Python은 같은 커밋에서 만든 [1.16.0](py-1.16.0.md)을 함께 쓴다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51786966989/artifacts/17850140436)이다. ZIP SHA-256은 `89457aa2e590a0fc396eb66bba2d3dd32fe28c21195e073def10643470901e5a`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.14.0.tgz` | 19566 | `f994e600765c13f41a0c52099ff16f90309ee8c5dc37de8ff61b644db01d986e` |
| `kor-travel-tokens-1.14.0.tgz` | 41177 | `e15f512e6a57c6468b99b75696ed79170a84a3ff3a350be1492f4110f049b60c` |
| `kor-travel-ui-1.14.0.tgz` | 691635 | `1d511c26cbe315d486d4988942244c6bff97a7639e6f7f788f51805f25fb631f` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.16.0을 함께 시험한다. 앱 시험은 모두 NOT_RUN이다. 통과하고 적어도 한 앱이 운영에서 정상인 것을 본 뒤 태그와 Release를 만든다.

고칠 일이 나오면 버전을 올려 새 커밋에서 묶음과 카탈로그를 다시 만든다.

## 적용 전 확인

- UI·tokens·toast와 Python을 한 번에 올린다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.14.0 절을, 앱이 할 일은 [소비자 문서](../../architecture/consumers.md#ui-1140에서-더할-것)를 따른다.
