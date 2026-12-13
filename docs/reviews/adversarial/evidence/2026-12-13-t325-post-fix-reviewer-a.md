# Common T-325 재검토 A

**판정 `GO_WITH_FOLLOW_UP`**. A-P1 두 건은 최종 후보에서 해소됐다. 새 A-P2-04는 공용 이벤트의 직접 소비에 해당한다. Concierge의 목록 재조회 경로에는 영향을 주지 않는다.

- 실행 ID `/root/common_failure_review_a`
- 시작 UTC `2026-12-13T00:19:26Z`, 종료 UTC `2026-12-13T00:23:42Z`
- 최초 후보 `e5161db1098ca06c0dd84d3fd9958199c5eff5ee`, 중간 후보 `188f7b5aa6b0306bbe01e8e54ee01eec7d824430`, 최종 후보 `5edf1a8002e06a0ae6e8d6b3aac5df8829e453ef`
- 공통 diff 기준 `417715142e0cabbabb6b2a795bc44c00667ce1e2`
- WSL Ubuntu-26.04 ext4의 독립 detached worktree에서 `git rev-parse HEAD HEAD^`로 최종 후보와 부모를 대조했다. 시작·종료 `git status --porcelain=v1` 출력은 비어 있었고 전체 `git diff --check`를 통과했다.

| ID | 결과 | 검증 |
|---|---|---|
| A-P1-01 | 해소 | PG18에서 t3 성공 시각이 기존 해결 그룹에 남았다. 100일 전 성공 요약 2건을 공용 정비 함수로 지운 뒤 t2 실패를 지연 기록해도 `resolved`와 최초 대기 경보 1건을 유지했다. 중간 후보에서는 같은 시험이 재개방과 추가 경보를 재현했다. |
| A-P1-02 | 해소 | PG18 브리지에 종료 상세 `BAD_TERMINAL_CURSOR`를 주입해도 다른 실행을 포함해 `dagster.run`이 기록되고 종료 실행은 기본 로그의 실패 단서를 사용했다. |
| A-P2-01 | 해소 | 다섯 번째 lease가 만료된 행을 잠근 상태에서 `lock_timeout` 100ms인 별도 트랜잭션이 다른 경보를 예약했다. |
| A-P2-02 | 해소 | 기본 브리지가 2,010개 로그 뒤의 첫 단계 오류를 기록했다. leader 교체 뒤 오류 이름 `ValueError`와 최대 실행 시간 초과 취소 분류를 유지했고 종료 후 힌트가 비워졌다. |
| A-P2-03 | 해소 | 만료된 전달에서 `delivery.error_code`가 새 이벤트에 들어갔고, 성공 처리 시 `delivery.status=sent`가 새 이벤트에 들어갔다. |
| A-P2-04 | 후속 | `failure_store.py:379–413`, `alert_delivery.py:93–112`. 브리지 트랜잭션에서 같은 서명의 새 발생을 기록한 채 열어 두고 다른 트랜잭션에서 이전 전송을 완료했다. 브리지, 전송 완료 순으로 커밋하자 PG18 원장이 `(seq,count,status)=(1,1,pending),(2,2,pending),(3,1,sent)`를 발행했다. 직접 상태를 반영하는 소비자는 더 큰 seq에서 발생 횟수가 이전 값으로 돌아갈 수 있다. 공용 소비자에게 REST 재조회 신호로 문서화하거나 쓰기 순서와 스냅샷의 버전을 일치시키는 후속 조치를 권고한다. |

`uv sync --locked --extra dev --extra ops --extra dagster` 후 격리된 로컬 PG18 컨테이너에서 `KT_OPS_REQUIRE_PG=1 .venv/bin/pytest -q tests/ops`를 실행해 151건이 통과했고 GraphQL 스키마 시험 하나는 해당 환경에서 건너뛰었다. 이어 `uv run --no-sync --with dagster-graphql==1.13.24 pytest -q tests/ops/test_ops_bridge_pg.py::test_named_operations_validate_against_pinned_dagster_schema`로 스키마 시험을 별도로 실행해 통과했다. 공유 PG18에서 동시에 실행한 첫 전수 시험은 기존 전역 XID 계측 한 건에서 예상 상한 2 대신 3을 관측했다. 독립 클러스터에서는 동일 전체 시험이 통과했다. 운영 호스트와 실제 Telegram 전송은 검토 범위 밖이었다.
