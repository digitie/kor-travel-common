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
| Manager | backend는 common에 의존하지 않는다(`test_application_stack_install.py`). `services/_common/`의 SHA 고정 사본 방식으로 `yaml_strict`·`secure_state_file`·`cron_period`를 가져오고 원본 세 파일을 지운다 | `insecure_mode_allowed`는 앱에 남긴다 |
| Weather | `partitions.py`·`default_partition.py`·`guc.py`의 일반 절차를 `pg_partitions`·`pg_guc`로 바꾼다. `DailyPartitions(parent="weather_values", column="known_at", tz=ZoneInfo("Asia/Seoul"))`(tz는 `tzinfo`) | autovacuum 판별·짧은 lock 재시도·FK 떼기는 Weather에 남는다. 이관 전후 `existing_partitions`·`expired_partitions` 결과가 같은지 운영 사본에서 비교한다 |
| PinVi | `services/hash_chain.py`를 `hash_chain`으로, 감사 검증 API의 루프를 `verify_chain`·`verify_window`로 바꾼다. `core/pii_masking.py`를 `pii_masking`으로 | 저장된 사슬과 같은 hash가 나오는지 기존 행으로 검증한 뒤 바꾼다 |
| Map·Geo·Transport·Concierge | 해당 코드가 없다. 감사 원장이나 일별 파티션을 새로 만들 때 이 모듈을 쓴다 | — |

## 검증

- `uv run pytest -q tests/test_yaml_strict.py tests/test_secure_state_file.py tests/test_cron_period.py tests/test_pg_partitions.py tests/test_hash_chain.py tests/test_pii_masking.py`
- PostgreSQL 18 통합: `KT_OPS_PG_DSN=... uv run pytest -q -m pg tests/ops/test_pg_partitions_pg.py`(CI `ops-postgres`)
- 소비자 실측: NOT_RUN(이관 PR에서)
