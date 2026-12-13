# T-325 리뷰어 B 수정 후 재검토

**판정 `PASS`**
리뷰어 `/root/common_failure_review_b` · 2026-12-13 00:19:30–00:23:33 UTC

동일한 T-325 manifest를 사용했습니다. WSL ext4 분리 worktree에서 최종 후보 `5edf1a8002e06a0ae6e8d6b3aac5df8829e453ef`, 직전 후보 `188f7b5aa6b0306bbe01e8e54ee01eec7d824430`, 최초 후보 `e5161db1098ca06c0dd84d3fd9958199c5eff5ee`와 기준 `417715142e0cabbabb6b2a795bc44c00667ce1e2`를 대조했습니다. 시작·종료 때 `git status --porcelain=v1` 출력은 비어 있었습니다.

- **B-P0-01 `FIXED`** · Telegram 요청·응답 hook이 있으면 URL을 만들기 전에 전달을 거부합니다. 가림과 정상 전달을 다루는 기존 모의 시험도 통과했습니다.
- **B-P1-01 `FIXED`** · 실패한 종료 상세 조회는 실행별로 마지막 기본 로그 단서로 대체합니다. 동시기 다른 실행과 원장 커서가 커밋되는 PostgreSQL 통합 시험을 확인했습니다.
- **B-P1-02 `FIXED`** · 기본 로그 페이지에서 실패 단서·초과 실행 시간 표지를 확보합니다. 2,000개를 넘은 실행과 재시작 후 단서 복구 및 초과 실행 시간 취소 분류가 통합 시험을 통과했습니다.
- **B-P1-03 `FIXED`** · 자유 텍스트와 구성 요소의 U+0000을 SQL 바인딩 전에 제거합니다. U+0000이 포함된 실행의 PostgreSQL 저장 시험이 통과했습니다.
- **B-P1-04 `FIXED`** · 이후에 기록된 최신 성공을 늦은 실패의 재개 판단에 사용합니다. 실행 요약을 삭제한 뒤에도 기존 묶음이 해결 상태에 머물고 경보가 중복되지 않았습니다.
- **B-P1-05 `FIXED`** · 실제 Dagster 1.13.24의 실패 op를 실행해 GraphQL `failureMetadata`로 받은 구조화된 모듈 포함 예외 이름, SQLSTATE, 상위 호출 필드가 Common 파서까지 도달하는 것을 확인했습니다. 생산자가 해당 메타데이터를 발행하지 않은 실행은 기본 Dagster 예외 이름을 사용합니다.

```bash
git rev-parse HEAD HEAD^
git status --porcelain=v1
git diff --check 417715142e0cabbabb6b2a795bc44c00667ce1e2 HEAD
uv run --locked --extra dev --extra ops --extra dagster \
  --with dagster-graphql==1.13.24 pytest -q tests/ops
.venv/bin/ruff check --output-format concise src/kortravelcommon/ops tests/ops
```

공유 PostgreSQL 첫 실행에서 클러스터 전체 XID를 세는 두 시험이 실패했습니다. 전용 로컬 PostgreSQL 18 인스턴스에서 최종 후보의 운영 콘솔 시험 152건이 모두 통과했고 Ruff도 통과했습니다. 배포, 실제 Telegram 전송, 운영 부하 측정은 검토 범위 밖입니다.
