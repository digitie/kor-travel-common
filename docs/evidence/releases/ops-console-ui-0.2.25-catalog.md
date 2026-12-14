# 호출 목록 첫 오류 수정 UI 0.2.25 산출물

[Common #174](https://github.com/digitie/kor-travel-common/pull/174)의 병합 커밋 `0689ffcd3b2c98af6c7743b85529bf5722be0407`에서 제작했다. [Common #173](https://github.com/digitie/kor-travel-common/pull/173) 수정본을 포함한다.
[제작 워크플로](https://github.com/digitie/kor-travel-common/actions/runs/49228666984)의 산출물 16724326230에서 ZIP 해시 `sha256:6dfc879bef623294ec0744e256d26bc92af923df8fbb649c61ef01e46985a4ed`, SOURCE_SHA, SHA256SUMS와 각 패키지의 SHA-512 SRI를 확인했다.

| 패키지 | 버전 | SHA-256 |
| --- | --- | --- |
| @kor-travel/ui | 0.2.25 | `908a0e69926d11fd22ad203fd1990f7df2b2494789abfe7dc77f29887d475aa9` |
| @kor-travel/tokens | 0.1.26 | `7fce0b984357cb82dd571724ae032544cf102cf188b992034021d0ceeb421a21` |
| @kor-travel/toast | 0.1.25 | `60eb3b182dc71c1befe6d0e5fde8abee0e9535de8eef157c10bf2d9f547f6c4d` |

[Common #171](https://github.com/digitie/kor-travel-common/pull/171)의 [갱신 도구](frontend-artifact-update.md)와 테스트는 [병합본](https://github.com/digitie/kor-travel-common/commit/e818046e8a86ef211c457ce530f27f0823109d45)과 일치한다. 일반 설치, workspace, 복사 설치에서 잠금 파일이 함께 갱신되는지 검사한다. 복사 설치된 로컬 패키지의 이전 핀을 발견하면 쓰기 전에 중단한다. 해당 패키지의 저장소 기준 경로를 `--local-package`로 지정한다.

[화면 적용과 브라우저 시험](../../tasks/T-324-ops-console-logs-calls-timeline-screens.md)을 Geo에서 확인한다. Python 기준은 [이전 카탈로그](ops-console-ui-0.2.24-catalog.md)와 같다.
