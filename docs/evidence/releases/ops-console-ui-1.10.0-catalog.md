# UI·tokens·toast 1.10.0 제작 기록

main `921bb02bf8ca8affde867f4aa4f0e4ead1f6c512`([#322](https://github.com/digitie/kor-travel-common/pull/322), [#323](https://github.com/digitie/kor-travel-common/pull/323), [#324](https://github.com/digitie/kor-travel-common/pull/324), [#326](https://github.com/digitie/kor-travel-common/pull/326) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 [카탈로그 #325](https://github.com/digitie/kor-travel-common/pull/325)의 `a2cb7f65fe8bec251cd8af3b0dd67daa044c970c`이다. 같은 커밋에서 [Python 1.12.0](py-1.12.0.md)도 만들었다.

처음 만든 묶음 `077057c7506e`는 앱 시험에서 고칠 것이 나와 버렸고 어디에도 발행하지 않았다. 버전 번호가 같으므로 파일을 고를 때 아래 SHA-256을 대조한다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51338295980/artifacts/17666456129)이다. ZIP SHA-256은 `6add7c9180d1d82fbe17b297c75b66dbea9f77cab4d00e9655c0d79c1789a952`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.10.0.tgz` | 19568 | `963eb62531318f635dca87fd530d8aaf2210a2677700c97d2ddb8a567431647c` |
| `kor-travel-tokens-1.10.0.tgz` | 36410 | `8a1b12e8fb61d5d75519da6c275c0229bde4eb54ebcfcab6ceafddc6664fe9cd` |
| `kor-travel-ui-1.10.0.tgz` | 637198 | `260d66bb4f5954f84ee2a631b58273ce472b1fb7b7559d66470475ad1f86d5a9` |

- `SHA256SUMS`와 `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.12.0을 함께 시험했다. common을 고칠 일은 나오지 않았다.

| 앱 | 채택 PR | 결과 |
|---|---|---|
| PinVi | [#968](https://github.com/digitie/pinvi/pull/968) | 통과 |
| Map | [#1728](https://github.com/digitie/kor-travel-map/pull/1728) | PR의 CI 통과. 병합 전 로컬 전체 시험은 남은 수정을 넣은 뒤 한 번 더 한다(NOT_RUN) |
| Geo | [#733](https://github.com/digitie/kor-travel-geo/pull/733) | 통과 |
| Weather | [#427](https://github.com/digitie/kor-travel-weather/pull/427) | 통과 |
| Transport | [#476](https://github.com/digitie/kor-travel-transport/pull/476) | 통과 |
| Forest | [#53](https://github.com/digitie/kor-travel-forest/pull/53) | 통과 |
| Concierge | [#372](https://github.com/digitie/kor-travel-concierge/pull/372) | 통과 |

운영 서버에 올려 확인하지는 않았다(NOT_RUN). 배포는 앱마다 따로 한다.

## 발행

2026-12-24에 제작 커밋 `921bb02bf8ca8affde867f4aa4f0e4ead1f6c512`에 annotated tag [`tokens-v1.10.0`](https://github.com/digitie/kor-travel-common/releases/tag/tokens-v1.10.0), [`toast-v1.10.0`](https://github.com/digitie/kor-travel-common/releases/tag/toast-v1.10.0), [`ui-v1.10.0`](https://github.com/digitie/kor-travel-common/releases/tag/ui-v1.10.0)을 달고 위 CI 제작본을 그대로 올렸다. 카탈로그 #325는 그 앞에 `2ed23977e61e9ce56e4a39439c7b05c8b951f985`로 병합했다. 공개한 뒤 빈 폴더에 다시 받은 세 파일이 표의 SHA-256, 바이트 수, 카탈로그의 SRI와 같다. 원격 태그가 가리키는 커밋도 같다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 이관은 [변경 기록](../../../CHANGELOG.md)의 1.10.0 절을 따른다.
- 여러 관리자 계정은 PinVi에 먼저 적용한다.
