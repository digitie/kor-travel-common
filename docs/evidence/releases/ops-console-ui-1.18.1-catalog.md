# UI·tokens·toast 1.18.1 후보 제작 기록

[Common #378](https://github.com/digitie/kor-travel-common/pull/378)의 병합 커밋 `17529b833e11aad03f89ff1106f6f9a2638e4f06`에서 만들었다. [main 실행](https://github.com/digitie/kor-travel-common/actions/runs/52674210564)과 [CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/52674210564/artifacts/18210281345)을 확인했다. 카탈로그는 앱 검증에 쓸 후보를 고정한다. 정식 태그와 운영 배포는 별도다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.18.1.tgz` | 15,379 | `ddbf7d508aedb25eb6f821a216047b119779c2ff3709cfc0a030b2c1e10e1ca0` |
| `kor-travel-tokens-1.18.1.tgz` | 36,650 | `8fe5527a32c38f15cf7a6d21e2b35f8e44cd4ddc54dc8890a07c4529480e5922` |
| `kor-travel-ui-1.18.1.tgz` | 701,609 | `d204cefbc4f7fc407532adb785d20c79c7389577d8d3e57ebb4feecc38fc9109` |

`tools/prepare_frontend_release.py`로 ZIP 해시, 제작 커밋, 파일 목록, SHA-256, SRI를 확인했다. Ubuntu 26.04의 ext4에서 같은 소스 트리로 만든 세 파일과 바이트 단위로 대조했다. Python은 [1.19.1](py-1.19.1.md)을 사용한다.

## 적용 순서

1. 원본 커밋으로 Python 의존성을 고정한다. 앱 CI는 이번 카탈로그 변경이 병합된 커밋에 고정한다.
2. 각 앱의 파일과 잠금 정보를 함께 바꾸고 내장 peer 검사와 중앙 정책 검사를 통과시킨다. 패키지 검사기의 기존 CLI는 유지한다.
3. 공개 장소 데이터는 Map에서 수신을 검증하고 Pinvi에서 송신을 검증한다. 원본과 사용자 동의를 자동으로 공개하지 않는다.
4. Manager와 Transport의 실제 전환은 양방향 후보를 준비한 뒤에 한다. [복원 조건](../../tasks/T-482b-transport-retry-sensor-for-jobs.md)을 지킨다.

## 검증 범위

제작 커밋과 카탈로그의 역할은 다르다. 실제 소비자 저장소의 검증과 병합은 발행 전 확인한다. 장기 운영 관측은 [수집 시각 검증](../../tasks/T-521-collection-schedule-spread.md)에서 따로 추적한다.
