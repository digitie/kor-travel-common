# Python Common 0.1.0.dev11 릴리스 기록

[사전 릴리스](https://github.com/digitie/kor-travel-common/releases/tag/py-v0.1.0.dev11)는 2026-12-13T01:09:01Z에 발행했다.

- [PR #134](https://github.com/digitie/kor-travel-common/pull/134) 병합 커밋 `7094ab8473282b5bb6443fde0a57171f3cb87ccc`에는 [#133](https://github.com/digitie/kor-travel-common/pull/133)의 종료 제한도 포함된다.
- 주석 태그 `py-v0.1.0.dev11`의 객체는 `2c6eea5a61a97455866c40b03470cdcbdd4dc60e`, Python 패키지 트리는 `90e2c0599ed8cefc7ddfe56def01e897ab2128f8`이다.
- 새 옵션을 켜기 전에 [T-325](../../tasks/T-325-ops-failure-store.md)의 DDL을 적용한다. 소비자는 실시간 이벤트 수신 후 REST를 다시 조회한다.
- WSL ext4에서 같은 커밋의 git archive를 두 번 풀어 커밋 시각을 SOURCE_DATE_EPOCH로 지정하고 uv로 빌드했다. 두 결과는 바이트 단위로 같았고 wheel에 LICENSE와 NOTICE를 확인했다.
- 외부 의존성을 추가하지 않은 Python 3.13 환경에서 원장과 실패 저장소를 불러오고 민감한 쿼리 값 가림을 확인했다. 발행 뒤 다시 내려받은 세 파일은 빌드 원본과 일치했다.

## 병합 커밋 검증

- [docs](https://github.com/digitie/kor-travel-common/actions/runs/49048201996) success
- [common frontend](https://github.com/digitie/kor-travel-common/actions/runs/49047162145) success
- [python-package](https://github.com/digitie/kor-travel-common/actions/runs/49047162177) success
- [docs](https://github.com/digitie/kor-travel-common/actions/runs/49047162148) cancelled

## 산출물

| 파일 | 바이트 | SHA-256 |
|---|---|---|
| `kor_travel_common-0.1.0.dev11-py3-none-any.whl` | 221510 | `bdbcd9815f0b950f4952ae4a9bc44fd7e354e646cac499fe5f3a46e1f2e9f909` |
| `kor_travel_common-0.1.0.dev11.tar.gz` | 491095 | `cdca87d65438a502bae6b076846a72541467da91ffb7edd5c0ff5597041cd76a` |
| `SHA256SUMS` | 216 | `bc4f89e90dd7e29278421fb0a6f1c3f47f3d610d1c48b899f00d94773e0c897e` |

main 문서 검사가 후속 병합으로 취소되어 같은 병합 커밋을 가리키는 릴리스 브랜치에서 다시 실행했다. 문서·도구·패키지·비밀 검사를 모두 통과했다.

별도 consumer-smoke와 실제 Telegram 메시지 발송은 수행하지 않았다. Concierge 채택 PR에서 서비스별 검증을 수행한다.
