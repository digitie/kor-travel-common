# UI·토큰·토스트 1.8.1 제작 기록

[뒤로 가기 수정 #307](https://github.com/digitie/kor-travel-common/pull/307)의 병합본 `2713a975164042cc7a0e388b90298305951dff92`에서 제작했다. 카탈로그 PR의 병합 커밋을 소비 앱의 정책 기준으로 쓴다. Python 1.10.0 핀은 바꾸지 않는다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/51120095515/artifacts/17575450342) 커밋 2713a975164042cc7a0e388b90298305951dff92 · ZIP sha256:1bd1f3ec229b63d1b918b19f4ffe568787c6367fdde92a71346126e6f77ddd60

GitHub에서 같은 커밋을 새로 받아 별도 컨테이너에서 빌드한 파일 세 개와 CI 제작본의 바이트가 일치한다. 제작본의 `SHA256SUMS`와 SRI도 카탈로그와 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.8.1.tgz` | 19514 | `925b2903d4ebf018f5d93629a4b34dd7a02b242890a748d5f7404e8237f8fd76` |
| `kor-travel-tokens-1.8.1.tgz` | 36372 | `808c9f28fc0f5cc65f87ade0407915ce9187e1a92c83ef33c71a3be444cdf7a1` |
| `kor-travel-ui-1.8.1.tgz` | 557337 | `57e6d6343bf2ad0b28a4809a54303ae2d9bc266f34d464e9d0c1b7ed7d72ac0f` |

1.8.0과 비교하면 UI는 `dist/back-dismiss`와 README, tokens는 `tokens.css`의 forest 색이 바뀌었다. 세 패키지의 `package.json`과 `dependency-policy.json`은 버전만 다르다. toast는 이 두 파일만 바뀌었다.

## 발행 전 확인

태그와 Release는 아직 만들지 않았다. PinVi 적용 PR에서 이 제작본의 시험이 통과한 뒤 발행한다. 주소로 여닫는 창이 있는 앱은 `BackDismissRoot`가 필수다. 1.8.0에서 올리는 앱은 세 패키지를 함께 바꾸고, 1.7.4에서 올리는 앱은 [변경 기록의 이관 절](../../../CHANGELOG.md#174에서-이관)을 따른다.
