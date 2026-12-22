# UI·토큰·토스트 1.8.0 제작 기록

[1.8.0 버전 올림 #305](https://github.com/digitie/kor-travel-common/pull/305)의 병합본 `b6324e05ef3952411dbb45790d539516583fbc42`에서 제작했다. 기능은 [#295](https://github.com/digitie/kor-travel-common/pull/295)에 있다. 카탈로그 PR의 병합 커밋을 소비 앱의 정책 기준으로 쓴다. Python 1.10.0 핀은 바꾸지 않는다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/51040669598/artifacts/17539387554) 커밋 b6324e05ef3952411dbb45790d539516583fbc42 · ZIP sha256:ba6b71b7403cac7da73fda8a91ea9fddd53cdae05772e0cf64eab8c8195333b9

GitHub에서 같은 커밋을 새로 받아 별도 컨테이너에서 빌드한 파일 세 개와 CI 제작본의 바이트가 일치한다. 제작본의 `SHA256SUMS`와 SRI도 카탈로그와 같다. main 실행의 `packages`와 `tools (windows-2025)`는 모두 성공했다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.8.0.tgz` | 19518 | `454ca862b6b172033fa09e9b4f649774134145c4e02321c572f4f3154c0a25b9` |
| `kor-travel-tokens-1.8.0.tgz` | 36248 | `daa5333d91067c9bfed13b294254049763be236e02682e1a22553e9b5721368e` |
| `kor-travel-ui-1.8.0.tgz` | 554679 | `bb91e6963bdba2bbf70b6e92359c26d0107b8e76da72e1993bf6607d82f13fd6` |

1.7.4와 비교하면 UI에 `detail-sheet.css`와 `back-dismiss`, `back-dismiss-root`, `detail-sheet` 모듈이 생겼고, 공개한 적 없는 내부 파일 `dist/ops-sheet-history`가 없어졌다. tokens는 `tokens.css`에 forest 색이 들어갔다. toast는 `package.json`과 `dependency-policy.json`만 바뀌었다.

## 발행 전 확인

태그와 Release는 아직 만들지 않았다. [ADR-026](../../adr/026-breaking-changes-ship-as-minor-in-1x.md)에 따라 PinVi 적용 PR([pinvi #948](https://github.com/digitie/pinvi/pull/948))에서 이 제작본을 시험한 뒤 발행한다.

1.8.0 Release 설명에는 다음 제한을 적는다.

> 최상위 `app/layout.tsx`의 `<body>` 바로 아래에 `<BackDismissRoot />`가 있어야 합니다. 없거나 늦게 연결되면 Chrome과 Edge에서 뒤로 가기로 창(폭 1099px 이하의 운영 콘솔 로그 상세 포함)이 닫히지 않고, 창을 닫으면서 시작한 화면 이동이 취소될 수 있습니다. 1.8.1에서 고칩니다. PinVi와 forest 외의 앱은 1.8.1부터 올립니다.

forest 관리 메뉴 색도 1.8.1에서 자주색에서 초록으로 바뀐다. 앱은 [변경 기록의 이관 절](../../../CHANGELOG.md#174에서-이관)을 따른다.
