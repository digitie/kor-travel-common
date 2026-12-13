# Python Common 0.1.0.dev12 릴리스 기록

[사전 릴리스](https://github.com/digitie/kor-travel-common/releases/tag/py-v0.1.0.dev12)는 2026-12-13T02:36:21Z에 발행했다.

- [PR #144](https://github.com/digitie/kor-travel-common/pull/144) 병합 커밋 `60630ba77514cca51330f52975485543ae51abc1`에서 같은 실패 서명의 집계와 전송 결과 갱신 순서를 맞췄다.
- 주석 태그 `py-v0.1.0.dev12`의 객체는 `bbcf5c586617222d56281c0b669cb702836fa3a6`, Python 패키지 트리는 `0d93c274683820afa32b4b6ec6c0f8d3c83d3ebc`이다.
- dev11에서 추가 마이그레이션은 없다. 이전 버전에서 처음 채택할 때만 [T-325](../../tasks/T-325-ops-failure-store.md)의 DDL을 적용한다. [PR #140](https://github.com/digitie/kor-travel-common/pull/140)의 Dagster 브리지 페이지 크기 검증도 포함한다. 최종 병합본의 운영 콘솔 시험 168건이 통과했다.
- WSL ext4에서 같은 커밋의 git archive를 두 번 풀어 커밋 시각을 SOURCE_DATE_EPOCH로 지정하고 uv로 빌드했다. 두 결과는 바이트 단위로 같았고 wheel에 LICENSE와 NOTICE를 확인했다.
- 외부 의존성을 추가하지 않은 Python 3.13 환경에서 원장과 실패 저장소를 불러오고 민감한 쿼리 값 가림을 확인했다. 발행 뒤 다시 내려받은 세 파일은 빌드 원본과 일치했다.

## 병합 커밋 검증

- [common frontend](https://github.com/digitie/kor-travel-common/actions/runs/49056135267) success
- [python-package](https://github.com/digitie/kor-travel-common/actions/runs/49056135295) success
- [docs](https://github.com/digitie/kor-travel-common/actions/runs/49056135276) success

## 산출물

| 파일 | 바이트 | SHA-256 |
|---|---|---|
| `kor_travel_common-0.1.0.dev12-py3-none-any.whl` | 221949 | `8d991496bc4a50e6238bff8ad66a88ab0740902b848009d45530f25711ef2343` |
| `kor_travel_common-0.1.0.dev12.tar.gz` | 492328 | `d33bee6ca62d4f9bb10969593515efdfffe58fe26df729dd64954c58e3191ed4` |
| `SHA256SUMS` | 216 | `452dbbab3206dc1db9be584dd621bd76231854173fdc201bc58c105cb0f1c99d` |

문서·도구·패키지·비밀 검사를 모두 통과했다.

별도 consumer-smoke와 실제 Telegram 메시지 발송은 수행하지 않았다. Concierge 채택 PR에서 서비스별 검증을 수행한다.
