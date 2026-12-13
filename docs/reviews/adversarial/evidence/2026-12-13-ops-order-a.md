# Common #144 독립 검토 A

**판정 `GO`**. T-325의 A-P2-04를 해소했다. 새 차단 사항이나 현재 소비자 회귀는 확인되지 않았다.

- 실행 ID `/root/common_failure_review_a`
- 시작 UTC `2026-12-13T02:04:19Z`, 종료 UTC `2026-12-13T02:06:22Z`
- 기준 `e931b4aae044001e84f16f99268e5a163d917a20`, 검토 머리 `bf953b9ea07847f26474dfcaabb7a0a41fc3d02d`, 바로 앞 커밋 `5ce0f72e862413504295db6ea6da8d4f56d384e8`
- Ubuntu-26.04 WSL2의 별도 ext4 경로에 `git clone --shared --no-checkout`과 `git checkout --detach`로 사본을 만들었다. 시작·종료 `git status --porcelain=v1`은 두 번 모두 빈 출력이었고 전체 `git diff --check`를 통과했다.

## A-P2-04 종료 근거

기존에는 같은 서명의 두 번째 발생 기록을 커밋하기 전에 전달 완료 트랜잭션이 기존 집계 1을 읽을 수 있었다. 발생을 먼저 커밋하고 전달 완료를 나중에 커밋했을 때, 원장이 더 큰 seq로 집계 1을 발행하는 경로였다. 이벤트를 직접 반영하는 화면에서 누적 건수가 줄어들 수 있었다.

`ops/alert_delivery.py:95–102`의 전달 완료는 발생 기록과 동일한 서명 행을 먼저 잠근다. 잠금을 받은 뒤 별도 SQL로 저장과 요약 읽기를 실행하므로 READ COMMITTED에서 앞선 커밋의 집계가 반영된다. 만료 정리의 서명과 전달 행은 모두 `SKIP LOCKED`다. 일반 claim도 잠긴 전달 행을 건너뛴다. 검토한 경로 중 서명 잠금을 들고 상대 트랜잭션의 대기를 역으로 발생시키는 blocking 경로는 찾지 못했다. 권한을 늘리는 DDL과 공개 응답 형태 변경은 없고, 기존 REST 재조회 소비자 동작이 유지된다.

## 검증

- 임의 포트의 전용 PostgreSQL 18에서 `KT_OPS_REQUIRE_PG=1 .venv/bin/pytest -q tests/ops/{test_ops_failure_store_pg,test_ops_alert_delivery}.py`를 실행했다. 두 커밋 순서와 재시도 조합 4건, 잠긴 서명의 만료 등 총 14건이 통과했다.
- 독립적으로 세 세션에서 PG 잠금을 겹쳤다. 서명 A가 잠긴 동안 만료 워커가 A를 건너뛰고 서명 B를 만료시키며 일반 경보 C를 예약했다. B의 이전 시도 완료는 `pg_blocking_pids`에서 대기함을 확인했고 만료 커밋 뒤 `False`로 반환했다. 이후 A의 만료가 처리됐고 최종 행은 A·B `failed`, C `pending`이었다.
- `uv sync --locked --extra dev --extra ops --extra dagster` 후 전용 PG18에서 `.venv/bin/pytest -q tests/ops` 전체 159건이 통과하고 GraphQL 스키마 1건이 생략됐다. `uv run --no-sync --with dagster-graphql==1.13.24 pytest -q tests/ops/test_ops_bridge_pg.py::test_named_operations_validate_against_pinned_dagster_schema`로 별도 실행해 통과했다. 변경된 Python 파일의 Ruff 검사도 통과했다.

운영 호스트와 실제 Telegram 전송은 이번 검토 범위 밖이었다.
