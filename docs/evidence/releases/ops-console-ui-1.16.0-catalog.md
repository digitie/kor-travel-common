# UI·tokens·toast 1.16.0 후보 제작 기록

main `1492d1db11f5219559f39c7e36262e55970c47de`([#366](https://github.com/digitie/kor-travel-common/pull/366) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 이 카탈로그의 병합 커밋이다. 태그와 Release는 아직 없다.

Python은 새로 만들지 않고 [1.17.0](py-1.17.0.md)을 그대로 쓴다. 두 제작 커밋의 Python 패키지 트리는 같다. 앱은 Python 패키지를 1.17.0 제작 커밋에 고정한다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51945836126/artifacts/17911049992)이다. ZIP SHA-256은 `da1c26316fdc1582456e21f3679e9ebc005735f6b824d0923becc6265dc6e2a7`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.16.0.tgz` | 19569 | `0c165279d37dc4153efd82e9c640494611693261d0a946c4faaca60c214d11be` |
| `kor-travel-tokens-1.16.0.tgz` | 41177 | `a30fdf6d0cb20c33a5fcbca7bf68c06596dee5f360dfeb9fb97c656867c90ef3` |
| `kor-travel-ui-1.16.0.tgz` | 700010 | `eef41b78faaa909052f3b0416e003037f618c385d7a2aa05c18c31d66ed80182` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.17.0을 함께 시험한다. 앱 시험은 모두 NOT_RUN이다. 여덟 앱의 시험과 배포가 끝난 뒤 태그와 Release를 만든다.

고칠 일이 나오면 버전을 올려 새 커밋에서 묶음과 카탈로그를 다시 만든다.

## 적용 전 확인

- 세 UI 패키지만 함께 올리고 Python은 기존 1.17.0을 유지한다.
- [변경 기록](../../../CHANGELOG.md)의 1.16.0 절과 [소비자 문서](../../architecture/consumers.md#ui-1160에서-더할-것)를 확인한다.
