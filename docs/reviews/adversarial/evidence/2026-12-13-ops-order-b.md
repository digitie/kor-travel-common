# Common #144 리뷰어 B 독립 적대적 검토

**판정 `PASS`**
리뷰어 `/root/common_failure_review_b` · 2026-12-13 02:04:31–02:07:02 UTC

동일 manifest에 따라 Ubuntu-26.04 WSL ext4의 전용 clone에서 `git clone --shared --no-checkout` 뒤 `git checkout --detach`를 사용했다. 후보 `bf953b9ea07847f26474dfcaabb7a0a41fc3d02d`, 기준 `e931b4aae044001e84f16f99268e5a163d917a20`의 전체 차이를 검토했다. 시작·종료 시 `git status --porcelain=v1` 출력은 비어 있었다.

- **T-325 A-P2-04 `FIXED`** · 기준 구현을 명시적으로 먼저 로딩하고 후보의 새 테스트를 실행했다. 양방향 커밋과 재시도를 조합한 네 건 및 서명 잠금 중 만료 한 건이 모두 예상대로 실패했다. 발생 먼저는 원장 건수가 `[1, 2, 1]`로 되돌아갔고, 완료 먼저는 최종 상태가 `pending`으로 되돌아갔다.
- **수정 경계** · `alert_delivery.py:94–120`에서 전송 완료가 발생 기록과 같은 서명 행을 먼저 잠근다. READ COMMITTED에서 다음 SQL 문장으로 집계를 읽어 바로 앞에 커밋된 발생 및 전달 상태가 반영된다. `alert_delivery.py:40–59`의 만료는 잠긴 서명·전달을 건너뛴다.
- **독립 고장 주입** · 다섯 번째 예약의 만료 트랜잭션을 먼저 잡고, 동일 서명의 뒤늦은 완료와 다음 발생을 두 연결에서 동시에 시작했다. 만료 커밋 후 뒤늦은 완료는 `False`였고 새 발생은 커밋됐다. 원장 건수는 `[1, 1, 2]`, 상태는 `[pending, failed, failed]`였다. 이 교차 시나리오에서 교착과 만료 이벤트 중복은 없었다.
- **소비자 호환** · 호출 시그니처, 반환 형식, 이벤트의 필드와 DDL은 유지됐다. 기존 REST 재조회 방식은 그대로 쓸 수 있다. 패키지 메타데이터와 잠금 파일의 후보 버전은 모두 `0.1.0.dev12`다.

```bash
git rev-parse HEAD e931b4aae044001e84f16f99268e5a163d917a20
git status --porcelain=v1
git diff --check e931b4aae044001e84f16f99268e5a163d917a20 HEAD
uv run --locked --extra dev --extra ops --extra dagster \
  --with dagster-graphql==1.13.24 pytest -q tests/ops/test_ops_{alert_delivery,failure_store_pg,bridge_pg}.py
.venv/bin/ruff check src/kortravelcommon/ops/alert_delivery.py tests/ops/test_ops_failure_store_pg.py
```

임의 포트의 전용 PostgreSQL 18에서 후보 시험 23건과 Ruff가 통과했다. 검토 범위에서 새 차단 사항은 발견되지 않았다. 운영 접근과 실제 Telegram 전송은 검증 범위에서 제외했다.
