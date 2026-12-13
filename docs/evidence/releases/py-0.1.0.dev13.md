# Python Common 0.1.0.dev13 릴리스 기록

[사전 릴리스](https://github.com/digitie/kor-travel-common/releases/tag/py-v0.1.0.dev13)를 2026-12-13T07:43:00Z에 발행했다.

- [#147](https://github.com/digitie/kor-travel-common/pull/147)의 호스트·컨테이너·DB·Dagster 읽기와 [#149](https://github.com/digitie/kor-travel-common/pull/149)의 필수 고지를 포함한다. dev12에서 DB 변경은 없다.
- 주석 태그 py-v0.1.0.dev13의 객체는 `0ac996265e94aeb25fc0552ce7878624ad3d2f88`, 커밋은 `4b82bbe2ab5b5c241e37823a75721954820a1f1f`, 패키지 트리는 `1ac8f5d5ca4c6a979bc48bacb311cdb5de13d3f4`다.
- [Python CI](https://github.com/digitie/kor-travel-common/actions/runs/49082013611)를 통과했다. WSL ext4에서 git archive와 같은 커밋 시각으로 uv 빌드를 두 번 실행하고 wheel과 sdist의 고지 3종 및 메타데이터를 대조했다. 발행 후 세 자산을 다시 받아 원본과 비교했다.
- Python 3.13에서 기본 설치의 민감 값 가림, ops 추가 설치의 자원 모듈 로드와 운영 콘솔 시험 119건을 확인했다. Concierge의 PostgreSQL 포함 시험 26건을 통과했다.
- [독립 검토](../../reviews/adversarial/2026-12-13-dev13.md)와 [UI 카탈로그](ops-console-ui-0.2.15-catalog.md)를 참조한다. PSI 또는 컨테이너 표본 누락은 부분 수집으로 표시한다. 실환경 화면 검증은 소비자에서 진행한다.

| 파일 | 바이트 | SHA-256 |
|---|---|---|
| `SHA256SUMS` | 216 | `86facdfe5b51c23d254dc90f7304dd8bda5db24044173f1b54cbc8a318adcddb` |
| `kor_travel_common-0.1.0.dev13-py3-none-any.whl` | 231022 | `f89dbdf869b5d2bd9dfc83fcbe6b6fa0f35c09448a10548d79f3ad6a4a8a97e5` |
| `kor_travel_common-0.1.0.dev13.tar.gz` | 504893 | `cd5f2ce9dd2d8110c92c1339edcdc5cf544a65408c89ec7d25458125a3111719` |
