# UI·tokens·toast 1.10.0 후보 제작 기록

main `077057c7506e095b49091d49b3c1cdd9e2ba721b`([#322](https://github.com/digitie/kor-travel-common/pull/322), [#323](https://github.com/digitie/kor-travel-common/pull/323), [#324](https://github.com/digitie/kor-travel-common/pull/324) 병합본)에서 제작했다. 앱은 이 문서가 든 커밋을 정책 기준으로 쓴다. 같은 커밋에서 [Python 1.12.0](py-1.12.0.md)도 만들었다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/51303964796/artifacts/17651122422) 커밋 077057c7506e095b49091d49b3c1cdd9e2ba721b · ZIP sha256:0b63f5e7aca925df7a3ac2ede7d988e676c55b764c809dd6a0f46b91dff8cde2

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.10.0.tgz` | 19568 | `963eb62531318f635dca87fd530d8aaf2210a2677700c97d2ddb8a567431647c` |
| `kor-travel-tokens-1.10.0.tgz` | 36410 | `8a1b12e8fb61d5d75519da6c275c0229bde4eb54ebcfcab6ceafddc6664fe9cd` |
| `kor-travel-ui-1.10.0.tgz` | 632638 | `c2bf9a6f29827b579376bddee83081ab86a2e848643eb3970c11b540cf54f860` |

- 같은 커밋을 별도 컨테이너에 새로 받아 만든 세 파일이 제작본과 바이트까지 같다.
- 제작본의 `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본으로 시험한다(NOT_RUN). common을 고칠 일이 생기면 이 후보를 버리고 새 커밋에서 묶음과 카탈로그를 다시 만든다. 고칠 일이 없으면 이 커밋에 태그를 단다.

## 발행

아직 태그와 Release를 만들지 않았다(NOT_RUN).

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 이관은 [변경 기록](../../../CHANGELOG.md)의 1.10.0 절을 따른다.
- 여러 관리자 계정은 PinVi에 먼저 적용한다.
