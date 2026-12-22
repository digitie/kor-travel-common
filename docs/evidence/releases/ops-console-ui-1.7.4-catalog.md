# UI·토큰·토스트 1.7.4 제작 기록

[Next.js 16.5.3 보안 기준 #301](https://github.com/digitie/kor-travel-common/pull/301)의 병합본 `1a4bfbd039c3fd303aab3b0d7e829a5da65887d1`에서 제작했다. 카탈로그 PR의 병합 커밋을 소비 앱의 정책 기준으로 쓴다. Python 1.10.0 핀은 바꾸지 않는다. #301에서 Python 패키지는 개발용 `uv.lock`만 바뀌었다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/50996005713/artifacts/17520523669) 커밋 1a4bfbd039c3fd303aab3b0d7e829a5da65887d1 · ZIP sha256:ad70b73ac9d727c2eb0b4781ada51c88f214a88151f5365f58b90f21d34fec1c

별도 작업 공간에서 빌드한 파일 세 개와 CI 제작본의 바이트가 일치한다. 제작본의 `SHA256SUMS`와 SRI도 카탈로그와 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.7.4.tgz` | 19519 | `efd61cb0344a2eec6ced6b3c182bf68158349094cf97fda357f6907a150d14ac` |
| `kor-travel-tokens-1.7.4.tgz` | 36203 | `de14bc3aaefcac4100afdce372cebd3c16388f14e4d7f27f255f1833a528aa03` |
| `kor-travel-ui-1.7.4.tgz` | 541313 | `584f859640912b47c85a5a5a0d6dde0943298bafcca3edc8876e4689078b4212` |

1.7.3과 파일 목록이 같다. 세 패키지는 `package.json`과 `dependency-policy.json`이 바뀌었고, UI는 설정 구역 이동 버튼을 고친 `dist/settings-management.js`도 바뀌었다.

## 발행

2026-12-22에 제작 커밋 `1a4bfbd039c3fd303aab3b0d7e829a5da65887d1`에 annotated tag [`tokens-v1.7.4`](https://github.com/digitie/kor-travel-common/releases/tag/tokens-v1.7.4), [`toast-v1.7.4`](https://github.com/digitie/kor-travel-common/releases/tag/toast-v1.7.4), [`ui-v1.7.4`](https://github.com/digitie/kor-travel-common/releases/tag/ui-v1.7.4)를 달고 위 CI 제작본을 그대로 올렸다. 공개한 뒤 빈 폴더에 다시 받은 파일 세 개가 제작본과 바이트까지 같고, `SHA256SUMS`와 카탈로그의 SRI도 일치한다. 원격 태그가 가리키는 커밋도 같다.

## 적용 전 확인

- 앱의 `next`와 `@next/*`를 16.5.3으로 맞추고 [프런트엔드 기준](../../standards/frontend-stack.md)의 Next 16.5 변경 사항을 확인한다.
- 설정 구역 이동 버튼은 48rem 미만에서 최소 높이가 44px다. 앱에 넣은 임시 하한이 있으면 함께 제거한다([T-513](../../tasks/T-513-consumer-followups.md)).
