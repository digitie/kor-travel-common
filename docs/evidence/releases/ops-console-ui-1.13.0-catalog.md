# UI·tokens·toast 1.13.0 후보 제작 기록

이 후보는 정식으로 발행하지 않는다. 시트를 미는 도중 내용이 바뀌거나 화면을 돌릴 때의 동작을 고친 UI 1.13.1로 대신한다. Python 1.15.0은 그대로 쓴다.

main `7f6f163744504348d6eaf96652534814764de77f`([#341](https://github.com/digitie/kor-travel-common/pull/341) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 이 카탈로그의 병합 커밋이다. 같은 커밋에서 [Python 1.15.0](py-1.15.0.md)도 만들었다. 태그와 Release는 아직 없다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51690855992/artifacts/17811463267)이다. ZIP SHA-256은 `c839d12f39db79766230a9507f49326c367f8af2399b0bd38467cb74196fc50f`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.13.0.tgz` | 19569 | `801e58d002e06903976687b8541f167ce240d24a34dea3c3f81b00648d1f310a` |
| `kor-travel-tokens-1.13.0.tgz` | 36411 | `c655fb0171e639eaf933d882fb7825f15968cfeb7d392447623be9a07b444838` |
| `kor-travel-ui-1.13.0.tgz` | 677074 | `56b19c9a6294b33efbcaa4a1bf60735df6c6407c0490d405d8925dec721511aa` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.15.0을 함께 시험한다. 첫 채택은 Transport다. PinVi, Map, Geo, Weather, Transport, Forest, Concierge, Manager 모두 NOT_RUN이다. 통과하고 적어도 한 앱이 운영에서 정상인 것을 본 뒤 태그와 Release를 만든다.

고칠 일이 나오면 버전을 올려 새 커밋에서 묶음과 카탈로그를 다시 만든다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 바뀐 점과 앱이 할 일은 [변경 기록](../../../CHANGELOG.md)의 1.13.0 절과 [소비자 문서](../../architecture/consumers.md#ui-1130에서-더할-것)를 따른다.
- Python 1.15.0도 같은 PR에서 올린다. 화면은 옛 서버의 응답도 읽는다.
