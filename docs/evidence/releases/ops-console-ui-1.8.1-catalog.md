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

## 발행 전 시험

[ADR-026](../../adr/026-breaking-changes-ship-as-minor-in-1x.md)에 따라 PinVi의 병합 전 PR [pinvi #956](https://github.com/digitie/pinvi/pull/956)(`7f9018e526565b9a7d0ea547e4ad6032f88534b7`)에서 이 제작본을 시험했다. PR에 든 세 파일은 제작본과 바이트가 같다.

- [지도 브라우저 시험](https://github.com/digitie/pinvi/actions/runs/51128295890/job/157892132904): 107개와 3개 통과. 뒤로 가기 전용 시험이 들어 있다.
- [나머지 브라우저 시험](https://github.com/digitie/pinvi/actions/runs/51128295890/job/157892132617): 299개와 1개 통과, 81개 건너뜀.
- [단위 시험](https://github.com/digitie/pinvi/actions/runs/51128295890/job/157895532145): 웹 1,236개 가운데 1개 실패. PinVi가 새로 쓴 지하철 앞뒤 역 시험의 시간 처리 문제이며 이 패키지와 관련이 없다.

실제 iPhone과 Android 기기에서는 확인하지 않았다(NOT_RUN, 기기 없음).

## 발행

2026-12-23에 제작 커밋 `2713a975164042cc7a0e388b90298305951dff92`에 annotated tag [`tokens-v1.8.1`](https://github.com/digitie/kor-travel-common/releases/tag/tokens-v1.8.1), [`toast-v1.8.1`](https://github.com/digitie/kor-travel-common/releases/tag/toast-v1.8.1), [`ui-v1.8.1`](https://github.com/digitie/kor-travel-common/releases/tag/ui-v1.8.1)를 달고 위 CI 제작본을 그대로 올렸다. 공개한 뒤 빈 폴더에 다시 받은 파일 세 개가 제작본, 별도 빌드와 바이트까지 같고, `SHA256SUMS`와 카탈로그의 SRI도 일치한다. 원격 태그가 가리키는 커밋도 같다.

[1.8.0은 발행하지 않았다](ops-console-ui-1.8.0-catalog.md#발행하지-않은-이유). 1.7.4 다음 버전이 1.8.1이다.

## 적용 전 확인

- UI·tokens·toast를 함께 올린다. 1.7.4에서 올리는 앱은 [변경 기록의 이관 절](../../../CHANGELOG.md#174에서-이관)을 따른다.
- 뒤로 가기로 닫는 창이나 로그 화면이 있으면 `BackDismissRoot`를 둔다. 열림을 주소로 정하는 창이 있으면 필수다.
