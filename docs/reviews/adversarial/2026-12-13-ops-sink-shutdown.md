# 2026-12-13 운영 기록 큐 종료 적대적 리뷰

- 리뷰 ID `2026-12-13-ops-sink-shutdown`.
- 시작·종료 2026-12-13 KST, Map·PinVi P1 텔레메트리 종료 회귀 발견 및 수정 작업.
- 기준선 `417715142e0cabbabb6b2a795bc44c00667ce1e2`, 후보 `f9d0c3d36a769cc876f8521aa4b6f1d4ddf3202c`.
- 호출자 취소, 작업자·마지막 저장의 공유 시간 제한과 손실 집계를 검토했다. 릴리스 발행과 소비자 핀 갱신은 범위 밖이다.

[공통 manifest](evidence/2026-12-13-ops-sink-shutdown-manifest.md)를 두 검토자에게 전달했다. [A의 비동기 런타임 검토](evidence/2026-12-13-ops-sink-shutdown-reviewer-a.md)와 [B의 소비자 계약 검토](evidence/2026-12-13-ops-sink-shutdown-reviewer-b.md)는 각각 `PASS`다.

- 지적 및 미해결 사항 없음.
- 수정 전 작업자 유무 두 경로 모두 종료 제한 회귀를 재현했다.
- 수정 후 WSL ext4에서 호출 로그 16건, PostgreSQL을 제외한 운영 테스트 77건, PostgreSQL 18 통합 테스트 65건을 검증했다.
- 후보 wheel 빌드·설치 및 코어 import 검증 통과.
- 소비자 운영 배포 `NOT_RUN(Common 후보 wheel을 소비자에 배포하지 않음)`. 두 앱은 이번 P1에서 발행된 dev10 핀을 사용한다.
