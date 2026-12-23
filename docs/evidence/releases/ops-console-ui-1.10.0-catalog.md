# UI·tokens·toast 1.10.0 후보 제작 기록

main `921bb02bf8ca8affde867f4aa4f0e4ead1f6c512`([#322](https://github.com/digitie/kor-travel-common/pull/322), [#323](https://github.com/digitie/kor-travel-common/pull/323), [#324](https://github.com/digitie/kor-travel-common/pull/324), [#326](https://github.com/digitie/kor-travel-common/pull/326) 병합본)에서 제작했다. 앱은 이 문서가 든 커밋을 정책 기준으로 쓴다. 같은 커밋에서 [Python 1.12.0](py-1.12.0.md)도 만들었다.

두 번째 후보다. 첫 후보 `077057c7506e`는 앱 시험에서 고칠 것이 나와 버렸고 어디에도 발행하지 않았다. 버전 번호는 같고 내용이 다르므로, 첫 후보를 넣은 앱은 그 묶음을 되돌린 뒤 이 묶음을 넣는다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51338295980/artifacts/17666456129)이다. ZIP SHA-256은 `6add7c9180d1d82fbe17b297c75b66dbea9f77cab4d00e9655c0d79c1789a952`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.10.0.tgz` | 19568 | `963eb62531318f635dca87fd530d8aaf2210a2677700c97d2ddb8a567431647c` |
| `kor-travel-tokens-1.10.0.tgz` | 36410 | `8a1b12e8fb61d5d75519da6c275c0229bde4eb54ebcfcab6ceafddc6664fe9cd` |
| `kor-travel-ui-1.10.0.tgz` | 637198 | `260d66bb4f5954f84ee2a631b58273ce472b1fb7b7559d66470475ad1f86d5a9` |

- `SHA256SUMS`와 `SRI`가 카탈로그와 맞는다. toast와 tokens는 첫 후보와 바이트까지 같고 ui만 바뀌었다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본으로 시험한다(NOT_RUN). common을 고칠 일이 생기면 이 후보를 버리고 새 커밋에서 묶음과 카탈로그를 다시 만든다. 고칠 일이 없으면 이 커밋에 태그를 단다.

## 발행

아직 태그와 Release를 만들지 않았다(NOT_RUN).

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 이관은 [변경 기록](../../../CHANGELOG.md)의 1.10.0 절을 따른다.
- 여러 관리자 계정은 PinVi에 먼저 적용한다.
