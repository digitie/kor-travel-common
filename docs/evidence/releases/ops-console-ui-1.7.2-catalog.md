# UI·토큰·토스트 1.7.2와 Python 1.9.1 제작 기록

[구현 #283](https://github.com/digitie/kor-travel-common/pull/283)의 병합본 `4ac3230964295d161f95fa0fb1b03221f850bc22`에서 제작했다. Python 패키지 트리는 `060b42954593f880a8dcaebdc602500c4fdc5773`이다. [카탈로그 #284](https://github.com/digitie/kor-travel-common/pull/284)는 CI와 소비 앱이 참조할 정렬 기준이다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/50696421569/artifacts/17394772162) 커밋 4ac3230964295d161f95fa0fb1b03221f850bc22 · ZIP sha256:6cf3b76732dc644449fb8a5d4272b1cc3df2fd5fa163a75cf5538a5ad1ffa3d3

별도 작업 공간에서 빌드한 UI 파일 세 개와 CI 제작본의 바이트가 일치한다. Python 배포 파일은 두 번 독립 제작하고 새 가상 환경에서 설치와 새 모듈 가져오기를 확인했다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.7.2.tgz` | 19519 | `94717809e54f295f3655af9dddb5c2b86d1151282cd87fb01856f9c93d2def14` |
| `kor-travel-tokens-1.7.2.tgz` | 36202 | `689b5c06285c47de6360a5186d6b61f15805c2327b47562b037e816bad07adb0` |
| `kor-travel-ui-1.7.2.tgz` | 536128 | `ef7a575881281713c70e86eef2f1dbf6474c0f9f36226bb6c57554c33376713a` |
| `kor_travel_common-1.9.1-py3-none-any.whl` | 628952 | `a397728e734dc17b9e8c3fe71c3ad4040213b4e511521f414dfa733921cb1910` |
| `kor_travel_common-1.9.1.tar.gz` | 1068181 | `beb6e83a7835b94e6341576bdc6c9ca272b49fb834e6b1e9b0f260c8dc41ba9a` |

## 적용 전 확인

- [UI 연결](../../../packages/ui/README.md)에서 검색 입력의 초기화 키와 지도 탭 순서를 먼저 확인한다. 검색 요청과 계정이 바뀌면 이전 응답을 버린다.
- [소비자 판단 가이드](../../standards/consumer-decision-guide.md)의 여섯 가지 사례에서 프로젝트의 원천 조건과 적용 범위를 확인한다.
- 수집 범위와 교체 정책, 지역 버전 불일치 대응, 연결 풀 누락 처리 정책은 각 앱에서 결정한다. 이 릴리스는 수집 예약을 시작하거나 권한을 바꾸지 않는다.
