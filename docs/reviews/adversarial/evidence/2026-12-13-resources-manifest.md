# 운영 콘솔 자원 화면 검토 요청

[설계](../../../architecture/ops-console.md) §4.7·§7.1·§12와 [T-326](../../../tasks/T-326-ops-resource-board.md) 기준이다.
공용 Pydantic 모델, 지표 조회와 UI를 검토한다. 운영 변경과 소비자 배포는 범위 밖이다.

## 검토별 요청 원문

- A — Dagster CI는 제가 인수합니다. 이어서 Common #147 독립 적대적 검토 A 담당입니다. Python·Prometheus 안전성, 부분 실패·모델·성능 중심. 변경하지 말고 검증·finding·판정만 나에게 보고.
- B — Geo 로컬 검사도 계속하되 Common #147 독립 적대적 검토 B를 먼저 부탁합니다. UI·접근성·계약 호환성·release 의존성 중심, 변경 없이 검증·finding·판정만 나에게 보고.

## 공통 요청 원문

```text
WSL ~/dev/wsl-builds/concierge-common-resources, base b7543aaab853d840dbfc9354a4627de85a292986 head ee97809a627627238eed2e54aa64f6529a616514 tree 67fbc92fcc8e47ff0b87239daa6b2cfd39feb9ea; git diff --binary b7543aa ee97809 | sha256sum = 644ba6265b45fc8fa36492b6d173d06c5f92e574a43fe001cebf380719ce2e83. 검증 export PATH=$HOME/.local/node-v26.13.1/bin:$PATH; PK=packages/py/kor-travel-common; PYTHONPATH=$PWD/$PK/src ../concierge-common-ops-failures/$PK/.venv/bin/python -m pytest -q $PK/tests/ops/{test_ops_resources,test_ops_primitives}.py; (cd packages/ui; ../../node_modules/.bin/vitest run test/{ops-resource-board.test.tsx,ops-contract.test.ts}); npm run check; npm run doctor. 소스 변경하지 말고 담당 영역 관련 검증만 실행. 나중에 post-fix 재검토 요청 예정.
```

## 수정 후 독립 검토 요청 원문

- A — Common #147 A post-fix 독립 재검토. 최초 동일 범위 + DB 잠금, 공유 집계, Prometheus body/API 상태.
- B — Common #147 B post-fix 독립 재검토. 최초 동일 범위 + UI 범위, 접근성, 스키마.

```text
WSL ~/dev/wsl-builds/concierge-common-resources git object-only 또는 별도 ext4 임시 git archive 사용. head 84312951a6db90a4db48125772aa878ff0e3e327 tree 4aafaec968bd3a6ac4e886193bc00f2d756baddc; base b7543aa diff --binary SHA256 166f8ae9f5d571f2c4e1fa6af91e6f3892ce2b912c853ef9d63e371f7b9e3338. Python tests/ops/test_{ops_resources,resource_snapshot}.py -m 'not pg', UI test/ops-resource-board.test.tsx 중 담당 영역 검증. 리뷰 기록은 다른 작업자 편집 중이므로 읽지 말고 변경 금지. 시작 종료 UTC, finding 판정, 검증 원문 요약 전달.
```
