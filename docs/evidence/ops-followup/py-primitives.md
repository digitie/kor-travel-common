# 작은 Python 프리미티브 승격(2026-12-17)

공용화 브리프 B12·B15·B18(일부)의 Python 몫이다. 여러 앱에 같은 성격의 코드가 있거나 한 앱의
구현이 다른 앱이 곧 필요로 하는 계약(감사 사슬·개인정보 가림·파티션 보존)이라 승격했다.
각 모듈 첫 줄의 `Origin`·`Derived-From`·`Modified`가 원천 커밋과 바뀐 점을 적는다. 이 PR은
소비자 저장소를 바꾸지 않는다. 아래 표는 각 앱이 이관 PR에서 할 일이다.

| 모듈 | extra | 원천 | 바뀐 점 |
|---|---|---|---|
| `yaml_strict` | `yaml` | Manager `services/yaml_strict.py` | `load_strict(str \| bytes)` 공개 이름. 옛 이름 `load_yaml_rejecting_duplicate_keys` 별칭 유지 |
| `secure_state_file` | core | Manager `services/secure_state_file.py` | `str` 경로 허용. `insecure_mode_allowed`(앱 정책)는 옮기지 않음 |
| `cron_period` | core | Manager `services/cron_period.py` | 입력 길이·식 개수 상한 |
| `pg_partitions` | `pg` | Weather `partitions.py`·`default_partition.py` | 표·열·시각대를 `DailyPartitions`로 주입, 식별자 검증, 경계를 timestamptz로 읽음, 만료를 상한 경계로 판정 |
| `pg_guc` | `pg` | Weather `guc.py` | 시작 옵션의 앱 기본값(JIT)을 `defaults` 인자로, 상한 인자 검증 |
| `hash_chain` | core | PinVi `services/hash_chain.py` + `api/v1/admin/audit.py` 검증 루프 | 전체·구간 검증을 순수 함수로 분리. canonical JSON 규칙은 바이트 단위로 같다 |
| `pii_masking` | core | PinVi `core/pii_masking.py` | 접근 로그 logger 이름 주입 |

## 앱별 이관

| 앱 | 할 일 | 주의 |
|---|---|---|
| Manager | backend는 common에 의존하지 않는다(`test_application_stack_install.py`). `services/_common/` SHA 고정 사본 방식으로 옮긴다 — 아래 "Manager 사본 절차" | `insecure_mode_allowed`는 `services/_common/` 밖 앱 모듈(예 `services/env_flags.py`)에 `env_flag`를 감싸 남긴다 |
| Weather | `partitions.py`·`default_partition.py`·`guc.py`의 일반 절차를 `pg_partitions`·`pg_guc`로 바꾼다. `DailyPartitions(parent="weather_values", column="known_at", tz=ZoneInfo("Asia/Seoul"))`(tz는 `ZoneInfo`·`datetime.timezone`만, pytz 거부) | autovacuum 판별·짧은 lock 재시도·FK 떼기는 Weather에 남는다. **만료 판정이 바뀐다**: Weather는 "하한 날짜+1일 ≤ cutoff", common은 "상한 경계 ≤ cutoff 하루 시작"이다. KST 경계 파티션은 같고, 옛 UTC 경계 파티션(`weather_values_20260917` 이전)은 하루 늦게 지워진다. 이관 전후 `expired_partitions` 결과를 운영 사본에서 비교한다. DDL은 부모 스키마에 만든다(search_path 무관) |
| PinVi | `services/hash_chain.py`를 `hash_chain`으로, 감사 검증 API의 루프를 `verify_chain`·`verify_window`로 바꾼다. `core/pii_masking.py`를 `pii_masking`으로 | 저장된 사슬과 같은 hash가 나오는지 기존 행으로 검증한 뒤 바꾼다. `ChainVerification.rows_checked`는 검사한 행 수(어긋난 행에서 멈춤)라 PinVi 응답의 `rows_checked`(전체 `len(rows)`)와 다르다 — 응답 계약을 지키려면 `len(rows)`를 따로 넣는다. `mask_emails_in_text`가 비ASCII·아포스트로피·IDN·`%2540`을 새로 가리고 `react@18.2.0`은 더 이상 가리지 않는다(접근 로그 문자열이 달라진다) |
| Map·Geo·Transport·Concierge | 해당 코드가 없다. 감사 원장이나 일별 파티션을 새로 만들 때 이 모듈을 쓴다 | — |

## Manager 사본 절차

`backend/src/kor_travel_docker_manager/services/_common/__init__.py`는 원본 커밋(현재
`kor-travel-common@04c7ea3`)을 docstring에 적고, import 때 `_SHA256`의 각 파일 해시를 대조한다.

1. docstring의 원본 커밋을 이 PR의 **머지 커밋**으로 올린다. 그 커밋에서 기존 두 사본
   (`dagster_deploy_runs.py`·`public_api_keys.py`)이 바뀌지 않았는지 `git diff 04c7ea3 <merge>`로 확인한다.
   바뀌었으면 같은 PR에서 사본과 해시를 함께 갱신한다.
2. `yaml_strict.py`·`secure_state_file.py`·`cron_period.py`를 그 커밋의 `git show` 결과 그대로
   `services/_common/`에 두고, `_SHA256`에 세 파일의 SHA-256을 더한다(`test_deploy_runs_copy`류 시험도 확장).
3. 사본의 docstring·주석이 가리키는 `kortravelcommon.stall`·`kortravelcommon.scheduling`·
   `kortravelcommon.ops.redaction`은 Manager에 없다 — 사본은 고치지 않고(해시가 깨진다) 참조만 끊긴 것으로 둔다.
4. `yaml_strict`는 PyYAML이 필요하다(Manager backend는 이미 의존). 원본 세 파일과 그 import를 바꾼다.
   `load_yaml_rejecting_duplicate_keys` 이름은 그대로 쓸 수 있다.

## 동작 차이(원본 대비)

- `yaml_strict`: 병합 키로 펼친 쌍이 10,000을 넘으면 거부(`max_merged_pairs`). bytes 입력도 TAB이 없으면 C 파서.
- `cron_period`: 2000자 초과·cron 목록 16개 초과는 `None`(감시 대상에서 빠진다).
- `pg_partitions`: 위 Weather 행. `ensure_partitions`는 같은 이름의 떨어진 표가 있으면 ValueError,
  `drop_detached_partition`은 어떤 부모에도 붙지 않은 보통 표만 지운다. 동시 생성 경합은 `is_retryable_ddl_error`.

## 검증

- `uv run pytest -q tests/test_yaml_strict.py tests/test_secure_state_file.py tests/test_cron_period.py tests/test_pg_partitions.py tests/test_hash_chain.py tests/test_pii_masking.py`
- PostgreSQL 18 통합: `KT_OPS_PG_DSN=... uv run pytest -q -m pg tests/ops/test_pg_partitions_pg.py`(CI `ops-postgres`)
- 소비자 실측: NOT_RUN(이관 PR에서)
