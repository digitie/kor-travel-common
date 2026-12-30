# UI·tokens·toast 1.18.0 후보 제작 기록

[Common #372](https://github.com/digitie/kor-travel-common/pull/372)의 병합 커밋 `87faca4454f0f3561c6d56c869acbaf27477e60c`에서 만들었다. [main 실행](https://github.com/digitie/kor-travel-common/actions/runs/52646773475)과 [CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/52646773475/artifacts/18199208583)을 확인했다. 카탈로그는 앱 검증에 쓸 후보를 고정한다. 정식 태그와 운영 배포는 별도다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.18.0.tgz` | 15,381 | `15341314293f818f941b2a63580c6ff9942203c23f24bc3a6d7e7b6b761075a6` |
| `kor-travel-tokens-1.18.0.tgz` | 36,650 | `6bcc6f394a0e8e2ec07f6753346f9fe754a74cd0e8517ef2fd142e961b06d04f` |
| `kor-travel-ui-1.18.0.tgz` | 700,454 | `951ca2a21ee8b0b4558ba0d5bd3dbe558d3c8c38e60378a4082f547f3a811270` |

`tools/prepare_frontend_release.py`로 ZIP 해시, 제작 커밋, 파일 목록, SHA-256, SRI를 확인했다. Ubuntu 26.04의 ext4에서 같은 소스 트리로 만든 세 파일과 바이트 단위로 대조했다. Python은 [1.19.0](py-1.19.0.md)을 사용한다.

## 적용 순서

1. 원본 커밋으로 Python 의존성을 고정한다. 앱 CI는 이번 카탈로그 변경이 병합된 커밋에 고정한다.
2. 각 앱의 파일과 잠금 정보를 함께 바꾸고 내장 peer 검사와 중앙 정책 검사를 통과시킨다. 패키지 검사기의 기존 CLI는 유지한다.
3. 공개 장소 데이터는 Map에서 수신을 검증하고 Pinvi에서 송신을 검증한다. 원본과 사용자 동의를 자동으로 공개하지 않는다.
4. Manager와 Transport의 실제 전환은 양방향 후보를 준비한 뒤에 한다. [복원 조건](../../tasks/T-482b-transport-retry-sensor-for-jobs.md)을 지킨다.

## 정책 전환과 공지

[내장 검사 분리](../../tasks/T-025-decouple-embedded-policy.md)에 따라 8개 저장소의 11개 프론트엔드에서 main을 따라가는 옛 호출이 없는지 확인했다. [Geo #745](https://github.com/digitie/kor-travel-geo/pull/745)와 [Concierge #381](https://github.com/digitie/kor-travel-concierge/pull/381)에 2026년 12월 30일 발행 예정일과 전환 순서를 알렸다. 세 패키지는 자기 식별자와 직접 peer를 확인한다. 기존 CLI와 함께 고정한 중앙 검사기를 실행해야 전체 앱 정책을 검사할 수 있다.

## 선행 검증

소스 검토에서 확인한 이슈와 조치는 [검토 기록](../../reviews/adversarial/2026-12-30-common-371.md)에 있다. Transport의 분리 복귀 후보와 #372의 경보 수정을 확인한 뒤 최종 검토 두 건에서 미해결 차단 지적은 없었다. 세 엔진의 뒤로 가기·시트·글자 크기·초점 시험은 981건 통과, 43건 건너뜀이다. 앱별 최종 검증은 각 채택 PR에서 확인한다.
