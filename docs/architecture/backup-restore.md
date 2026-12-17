# DB 백업·복원 hot-swap 공용 엔진과 관리 UI

- 정본 지위: 설계 정본(초안). 구현 task: 공용화 B7. 마지막 갱신: 2026-12-17.
- 근거(조사 기준 origin/main): Map `b4489a1d7`(`scripts/docker-backup.sh`, `src/kortravelmap/infra/backup.py`, `routers/admin_backups.py`, `docs/archive/backup-restore-pre-300.md`), PinVi `d64c3fe1`(`scripts/backup-db.sh`, `scripts/restore-hotswap.sh`, `scripts/trusted-hotswap-entrypoint.py`, `services/backup_service.py`, `RestoreHotswapDialog.tsx`), Geo `fa8f1e7b`(`infra/backup.py`, `infra/hotswap.py`, `infra/restore_drill.py`, `infra/backup_janitor.py`, ADR-030·036), Manager `917126a6`(`services/standalone_backup.py`, `services/offbox_backup_sync.py`, `BackupHistoryPanel.tsx`).

이 문서는 네 저장소가 따로 구현한 DB 백업·검증·보존 정리·복원 교체를 Common의 공용 엔진(Python)과 관리 UI(React)로 모으는 설계다. 호스트 조율(어느 컨테이너에서 도구를 실행하는지, cron, off-box 전송, writer 컨테이너 정지)은 Manager에 남긴다.

## 1. 현재 상태와 문제

| 항목 | Map | PinVi | Geo | Manager |
|---|---|---|---|---|
| 단위 | DB 2개(앱·Dagster) + RustFS tar + 증거 JSONL | `app` 스키마 하나 | DB 하나 | 역할별 DB 하나(공용 instance 7개) |
| pg_dump | custom, 압축 기본 | custom `--schema=app` | directory `-j4` + tar.zst | custom `--compress=6`, `docker exec` |
| manifest | `meta/manifest.json` + `SHA256SUMS` | key=value `.m05-manifest` + `.sha256` + 0600 catalog | `manifest.json` + `checksums.sha256`(tar 안) + DB `ops.artifacts` | `<role>-<unix>.manifest`(JSON) + `.sha256` |
| 검증 | sha256 수동 | sha256 + `pg_restore --list` 해시 | quick(sha) / deep(압축 해제) / drill | plan(sha·인스턴스) / rehearsal(scratch DB 복원) |
| 보존 정리 | 없음(Manager cron) | 문서만 있고 코드 없음 | janitor(TTL·`keep_min`·pinned·대량 소실 보호) | `gc --keep`(같은 instance만) |
| 복원 교체 | 막혀 있음(410). 옛 절차는 DB rename | 스키마 rename + write fence + forensic latch | DB rename + 자동 되돌림(같은 cluster) | 없음 |
| UI | 목록·상세(복원 없음) | 목록 + 정확 파일명 입력 복원 대화 | 4단계 마법사 + hot-swap 탭 + SSE 진행 | 이력 표 + 신선도 배지 |

공통 문제:

1. 공용 instance(`kor-travel-shared-postgres`)에서 앱 역할은 `CREATEDB`가 없다. Geo ADR-036 개정은 공용 instance 복원을 Manager `ktdctl`로 넘겼지만 Manager에는 파괴적 복원이 없다. Map은 복원 경로 자체가 없다.
2. manifest 형식이 넷이라 같은 화면·같은 검증을 쓸 수 없다. PG/PostGIS 버전은 Geo만 기록한다.
3. 보존 정리를 구현한 곳(Geo·Manager)과 문서만 있는 곳(PinVi)이 갈라져 있다.
4. DB rename 교체에서 가장 자주 빠지는 단계(DB 수준 ACL·설정·소유자 이월, Map 옛 문서)가 코드로 강제되지 않는다.

## 2. 목표와 비목표

목표:

- DB 하나 = 백업 하나. 한 형식(PostgreSQL custom format)과 한 manifest(v1)로 백업·검증·보존 정리·복원 교체를 제공한다.
- 복원 교체는 **staging DB 복원 → 검증 → 쓰기 차단·세션 종료 → 한 transaction 안의 두 rename → 확인 → 실패 시 자동 되돌림**이다. 이전 DB는 보존 기간 동안 남긴다.
- 관리 UI는 이력 표와 복원 대화(사전 점검 → 사유·정확 문구 → 단계 진행)를 공유한다. 실행 경로(앱 API 직접 또는 Manager 위임)는 앱 서버가 정한다.
- Manager가 Common에 의존하지 않고 쓸 수 있도록 엔진은 **표준 라이브러리만 쓰는 두 파일**로 둔다(`services/_common/` SHA 고정 사본 방식).

비목표(v1):

- 스키마 단위 교체(PinVi `app_restore_<id>` → `app`). PinVi의 write fence·forensic latch·trusted root entrypoint는 그대로 둔다. PinVi는 manifest·검증·보존 정리·UI만 채택한다. 스키마 교체의 공용화는 별도 task로 남긴다(§9).
- directory format·부분 복원(Geo `allow_partial`). Geo는 채택 시 custom format으로 전환하거나 자체 경로를 유지한다. manifest의 `dump.format`은 확장 지점으로 둔다.
- 객체 저장소(RustFS)·JSONL 같은 앱 부가 파일. 같은 artifact 디렉터리에 둘 수 있고 `SHA256SUMS`가 덮지만, 형식과 복원은 앱 소유다.
- off-box 전송(rsync)과 cron. Manager 소유로 남는다. 엔진은 `SHA256SUMS`로 원격 검증이 가능한 형태만 보장한다.
- 클러스터 전체(`pg_dumpall`), PITR·WAL 보관.

## 3. 배치

| 계층 | 위치 | 의존 |
|---|---|---|
| 엔진: manifest·백업·검증·보존 정리 | `kortravelcommon/db_backup.py` | 표준 라이브러리만 |
| 엔진: 복원 교체 계획·실행·되돌림 | `kortravelcommon/db_restore_swap.py` | 표준 라이브러리 + 같은 디렉터리의 `db_backup` |
| 도구 실행 어댑터 | `PgTools` protocol(엔진 안). 기본 구현 `LocalPgTools`(로컬 `pg_dump`·`pg_restore`·`psql` subprocess) | 앱·Manager가 `docker exec` 등으로 구현 가능 |
| 관리 UI | `@kor-travel/ui/backup-restore`(이력 표, 복원 대화, 단계 목록)와 `@kor-travel/ui/backup-restore-model`(JSON 형식) | ui·tokens |
| 호스트 조율 | Manager(`ktdctl db-backup`, cron, off-box, writer 정지) | 엔진 사본 |

엔진은 DB 연결 드라이버를 쓰지 않는다. 모든 SQL은 `PgTools.sql()`(기본 `psql -X -v ON_ERROR_STOP=1 --no-psqlrc`)로 실행한다. 그래서 Manager는 지금처럼 컨테이너 안 unix socket·trust로 실행하고 비밀번호를 다루지 않는다. 앱이 로컬에서 쓸 때는 `PG*` 환경 변수로 연결을 준다. 엔진은 연결 문자열·비밀번호를 manifest·로그·오류에 남기지 않는다.

## 4. 백업 artifact와 manifest v1

### 4.1 배치

    <root>/<role>/<backup_id>/
      db.dump          pg_dump --format=custom
      manifest.json    §4.2
      SHA256SUMS       db.dump·manifest.json·앱 부가 파일 (sha256sum -c 호환, 자기 자신 제외)

- `role`은 소문자 식별자(`^[a-z][a-z0-9_]{0,62}$`)다. 앱 하나에 DB가 둘이면 역할도 둘(예 Map `map_app`·`map_dagster`)이다.
- `backup_id`는 `YYYYMMDDTHHMMSSZ-<8 hex>`다. 시각 순 정렬과 충돌 회피를 함께 만족한다.
- 쓰기는 `<root>/<role>/.<backup_id>.partial/`에서 하고 모든 파일의 fsync 뒤 디렉터리 rename으로 공개한다. 공개된 디렉터리는 항상 완전하다. 파일 0600, 디렉터리 0700이 기본이고 공유 그룹은 호출자가 정한다.
- 남은 `.partial`은 보존 정리가 `stale_partial_after`(기본 6시간) 뒤 지운다.

### 4.2 manifest.json

    {
      "kind": "kor-travel-db-backup",
      "schema_version": 1,
      "backup_id": "20261217T030000Z-1a2b3c4d",
      "role": "map_app",
      "created_at": "2026-12-17T03:00:00Z",
      "duration_ms": 81234,
      "database": {
        "name": "kor_travel_map",
        "owner": "kor_travel_map",
        "server_version": "18.1",
        "server_version_num": 180001,
        "postgis_version": "3.6.1",
        "size_bytes": 123456789,
        "encoding": "UTF8"
      },
      "source": {"instance": "shared-postgres", "system_identifier": "7412…", "database_oid": 16384},
      "schema_revision": "476_ops_failure_signatures",
      "dump": {
        "format": "custom",
        "compression": "zstd:3",
        "filename": "db.dump",
        "size_bytes": 23456789,
        "sha256": "…",
        "toc_sha256": "…",
        "toc_entries": 1234,
        "pg_dump_version": "18.1",
        "no_owner": false
      },
      "retention": "default",
      "labels": {}
    }

- `schema_revision`은 앱이 준 값(alembic head 등)이고 없으면 `null`이다. 엔진은 해석하지 않고 비교만 한다.
- `toc_sha256`은 `pg_restore --list` 출력에서 주석 줄(`;`로 시작)을 뺀 본문의 sha256이다. 덤프 시각·도구 경로가 들어간 머리말을 빼야 같은 덤프를 다시 나열했을 때 같은 값이 나온다.
- `retention`은 `default`·`scheduled`·`pinned`. `pinned`는 보존 정리 대상이 아니다.
- `labels`는 앱 정의 문자열 사전이다(키 `^[a-z][a-z0-9_.-]{0,63}$`, 값 200자 이하, 32개 이하). 비밀값을 넣지 않는다.
- 알 수 없는 최상위 키나 `schema_version != 1`은 읽기 오류(`MANIFEST_UNSUPPORTED`)다. 목록은 실패하지 않고 그 artifact를 `unreadable`로 보인다(Manager 동작 유지).

### 4.3 백업 절차(`create_backup`)

1. 이름·경로 검증, 역할 잠금(§7.1) 획득.
2. 공간 사전 점검(§4.5). 부족하면 아무것도 만들지 않고 `INSUFFICIENT_SPACE`.
3. 원본 식별(`system_identifier`·DB OID·버전·크기·소유자·인코딩·PostGIS)을 한 번 읽는다.
4. `pg_dump --format=custom --compress=zstd:3 --no-sync`를 `.partial`에 쓴다(`--no-owner`·`--no-privileges`는 쓰지 않는다 — 교체 복원이 소유자·ACL을 보존해야 한다. 옵션으로 끌 수 있고 manifest `no_owner`에 남긴다).
5. 원본 식별을 다시 읽어 같지 않으면 실패(`SOURCE_CHANGED`) — 덤프 중 DB 교체·rename을 잡는다.
6. `pg_restore --list`로 TOC를 읽어 `toc_sha256`·`toc_entries`를 계산한다. 이 단계가 실패하면 덤프가 깨진 것이다.
7. sha256 계산, manifest·`SHA256SUMS` 작성, fsync, rename 공개.

### 4.4 검증(`verify_backup`)

| 수준 | 내용 | 쓰기 |
|---|---|---|
| `quick` | manifest 형식, `SHA256SUMS` 전체, `dump.size_bytes`·`dump.sha256` 대조 | 없음 |
| `toc` | quick + `pg_restore --list` 재계산이 `toc_sha256`와 같은지 | 없음 |
| `drill` | toc + scratch DB(`<db>__drill_<8hex>`) 복원 → 확인 hook → **항상 삭제** | scratch DB 하나 |

결과는 `VerifyResult(ok, level, findings[])`이고 예외를 던지지 않는다. finding은 `code`·`blocking`·`message`(가린 문장)다. `drill`의 확인 hook 기본값은 §5.3과 같다(크기·schema revision).

### 4.5 공간 사전 점검

엔진은 사용 가능 공간을 직접 재지 않는다. `PgTools.free_bytes(path_kind)`가 백업 디렉터리(`backup`)와 DB 데이터 디렉터리(`data`)의 남은 공간을 돌려준다(Manager는 컨테이너 볼륨을 잰다).

- 백업: 필요 = `예상 덤프 크기 × 1.3 + max(2 GiB, 디스크 2%)`. 예상 덤프 크기는 같은 역할·같은 instance의 직전 덤프 크기 × (현재 DB 크기 / 직전 DB 크기), 첫 백업이면 `DB 크기 × 0.5`.
- 복원 교체·drill: 데이터 디렉터리에 `manifest.database.size_bytes × 1.2 + max(2 GiB, 디스크 2%)`. 교체는 이전 DB를 보존 기간 동안 유지하므로 같은 DB가 두 벌 있게 된다는 점을 계획에 표시한다.

## 5. 복원 교체(`db_restore_swap`)

### 5.1 이름

| 이름 | 형식 | 비고 |
|---|---|---|
| 현재 DB | 앱 설정값 | 예 `kor_travel_map` |
| staging | `<db>__rs_<run8>` | `run8` = 실행 ID 앞 8 hex |
| 이전 DB | `<db>__prev_<YYYYMMDDHHMMSS>` | 63 bytes를 넘으면 `<db>` 쪽을 자른다 |

세 이름은 서로 달라야 하고, 실행 전 staging·이전 이름이 없어야 한다.

### 5.2 계획(`plan_restore_swap`, 쓰기 없음)

계획은 순서 있는 단계, 정확 확인 문구, finding 목록을 돌려준다. 확인 문구는 `RESTORE <db> FROM <backup_id>`다.

blocking finding:

| 코드 | 조건 |
|---|---|
| `MANIFEST_INVALID`·`CHECKSUM_MISMATCH`·`TOC_MISMATCH` | §4.4 `toc` 수준 실패 |
| `ROLE_MISMATCH` | manifest `role`이 대상 역할과 다름 |
| `PG_MAJOR_MISMATCH` | 대상 서버 major < 덤프 major(높은 버전으로의 복원은 허용, 경고) |
| `POSTGIS_MISMATCH` | PostGIS major.minor 다름(`allow_postgis_mismatch`로만 해제) |
| `TARGET_MISSING`·`NAME_TAKEN`·`NAME_INVALID` | 현재 DB 없음, staging/이전 이름 이미 있음, 63 bytes·식별자 위반 |
| `INSUFFICIENT_SPACE` | §4.5 |
| `RUN_LATCHED` | 끝나지 않은 이전 실행 기록이 있음(§5.5) |
| `NOT_SUPERUSER` | 실행 역할이 `CREATEDB`·대상 DB 소유자·`pg_signal_backend`를 갖지 못함 |

non-blocking: `PG_MAJOR_UPGRADE`, `SCHEMA_REVISION_DIFFERS`(현재 DB와 덤프 revision이 다름 — 복원 뒤 앱 migration 필요 여부를 알린다), `SOURCE_INSTANCE_DIFFERS`.

### 5.3 실행 단계

실행은 계획을 다시 계산해 blocking이 없고 정확 문구가 같을 때만 시작한다(UI 확인은 편의, 서버가 다시 판정).

| 단계(`phase`) | 내용 | 실패 시 |
|---|---|---|
| `preflight` | 계획 재계산, 잠금, 실행 기록 생성 | 아무것도 바뀌지 않음 |
| `restoring` | `CREATE DATABASE staging OWNER <원래 소유자> TEMPLATE template0 ENCODING …`, `pg_restore --exit-on-error --jobs N --dbname staging` | staging 삭제 |
| `validating` | `ANALYZE`, 확인 hook(기본: 크기가 manifest의 50% 이상, `schema_revision` 조회 hook이 있으면 덤프 값과 같음), 앱 hook | staging 삭제 |
| `carrying` | 현재 DB의 소유자·`datacl`·`pg_db_role_setting`(DB 단위 `SET`)·`datconnlimit`을 staging에 이월 | staging 삭제 |
| `draining` | 앱 hook `drain()`(Manager: writer 컨테이너 정지) → `ALTER DATABASE <db> ALLOW_CONNECTIONS false`·staging도 같은 처리 → `pg_terminate_backend` 반복(최대 `drain_timeout`, 기본 30초)으로 두 DB 세션 0 확인 | 연결 허용 복구, staging 삭제, `undrain()` |
| `switching` | **한 transaction**: `ALTER DATABASE <db> RENAME TO <prev>`, `ALTER DATABASE <staging> RENAME TO <db>`, `ALTER DATABASE <db> ALLOW_CONNECTIONS true` | transaction rollback = 원상태, 연결 허용 복구, `undrain()` |
| `verifying` | 앱 hook `undrain()` 뒤 `smoke()`(기본: 새 DB 연결·`schema_revision`) | **자동 되돌림**(§5.4) |
| `done` | 이전 DB는 `ALLOW_CONNECTIONS false`로 보존 | — |

- `ALTER DATABASE … RENAME`은 transaction 안에서 실행할 수 있으므로 두 rename은 원자적이다. Geo의 "두 번째 rename 실패 시 첫 rename을 되돌리는" 보상 코드가 필요 없다.
- DB 수준 ACL·설정·소유자는 custom format 덤프에 들어가지 않는다(`--create` 없이). `carrying` 단계가 Map 옛 문서의 "가장 자주 빠지는 단계"를 코드로 강제한다.
- `ALLOW_CONNECTIONS false`는 superuser를 포함해 새 연결을 막는다. 엔진 자신은 maintenance DB(`postgres`)에 연결해 실행한다.
- 진행 중 트랜잭션은 `pg_terminate_backend`로 끊긴다. 쓰기 정지는 `drain()` hook이 책임지고 엔진은 세션 0만 확인한다.
- 각 단계 전후로 실행 기록(§5.5)을 갱신하고 `on_phase(PhaseEvent)` callback을 부른다.

### 5.4 되돌림

- 자동: `verifying`의 `smoke()`가 실패하면 drain → 한 transaction에서 `<db>`→`<staging>`, `<prev>`→`<db>` rename, 연결 허용 → `undrain()`. 결과는 `rolled_back`이고 staging(복원본)은 조사용으로 `ALLOW_CONNECTIONS false`로 남긴다.
- 수동: `rollback_restore_swap(run_id, confirm="ROLLBACK <db> TO <prev>")`. 이전 DB가 남아 있을 때만 가능하다. 같은 단계(drain → 한 transaction rename → smoke)를 쓴다.
- 이전 DB 삭제는 보존 정리(§6)의 `previous_keep`(기본 7일) 뒤, 또는 `drop_previous(run_id, confirm="DROP <prev>")`로만 한다.

### 5.5 실행 기록과 잠금 latch

- 실행 기록: `<root>/<role>/.runs/<run_id>.json` — `run_id`, `kind`(`restore_swap`·`rollback`·`drill`), `backup_id`, `database`, `staging`, `previous`, `state`(`running`·`done`·`failed`·`rolled_back`), `phases[{name, status, started_at, finished_at, code, message}]`, `actor`, `reason`(가린 사유), `started_at`, `finished_at`. 단계마다 임시 파일 + fsync + rename으로 갱신한다.
- `state=running`인 기록이 남아 있으면(프로세스가 죽음) 다음 계획은 `RUN_LATCHED`로 막힌다. 운영자가 `resolve_latched_run(run_id, confirm=…)`으로 현재 카탈로그(`pg_database` 이름·연결 허용)를 읽어 실제 상태를 기록하고 latch를 푼다. PinVi forensic latch의 축소판이다.
- 역할 잠금은 `<root>/<role>/.lock`의 `fcntl.flock`(Manager와 같다)과, 실행 중 maintenance DB의 `pg_try_advisory_lock`(키는 호출자가 주는 두 정수)을 함께 쓴다. 다른 호스트·다른 프로세스가 같은 DB를 건드리는 경우를 막는다. 잠금은 실행 동안 열어 둔 `psql` 세션 하나(`PgTools.session()`)가 쥔다.

## 6. 보존 정리(`gc_backups`)

정책 `RetentionPolicy(keep_count=7, keep_days=None, previous_keep=7일, stale_partial_after=6시간)`:

1. 같은 역할·같은 `source.system_identifier`의 artifact만 비교한다. 다른 instance의 artifact는 남기고 `other_instance_kept`로 보고한다(Manager 동작).
2. 최신 `keep_count`개, `keep_days` 이내, `pinned`, **최신 검증 통과 artifact**는 남긴다.
3. `unreadable` artifact는 지우지 않고 보고한다(잘못된 mount·부분 복사에서 대량 삭제를 막는다).
4. 지울 것이 남길 것보다 많고 남길 것이 0이면 아무것도 지우지 않는다(대량 소실 보호, Geo janitor).
5. `.partial` 잔여물과 `previous_keep`이 지난 이전 DB(실행 기록 기준, `ALLOW_CONNECTIONS false`인 것만)를 정리한다. 이전 DB 삭제는 `drop_previous_databases=True`일 때만 한다.
6. `dry_run=True`가 기본이다. 결과는 지울 목록·남긴 사유·바이트 수다.

## 7. 보안·동시성

1. 이름은 모두 `^[a-z_][a-z0-9_]{0,62}$`로 검증하고 SQL에는 항상 큰따옴표 식별자로 넣는다. 사용자 입력이 SQL 문자열 리터럴에 들어가지 않는다.
2. 경로는 `<root>` 아래로 resolve한 뒤 symlink를 거부한다(`backup_id`는 형식 검증).
3. 도구 실행은 `argv` 목록만 쓴다(shell 없음). 환경 변수는 `PG*`·`LC_ALL=C`만 넘긴다.
4. 오류·finding 문장은 `postgresql://…`·`password=`·경로의 홈 디렉터리를 가린다. 도구 stderr는 마지막 2 KiB만, 가린 뒤 남긴다.
5. 복원 사유(`reason`)는 5자 이상, 500자 이하이고 실행 기록에 가린 뒤 남긴다. 감사 원장 기록은 앱 책임이다.
6. 백업·복원·drill·보존 정리는 같은 역할 잠금을 쓴다. 다른 역할끼리는 병렬로 돈다.

## 8. 관리 UI 계약

`@kor-travel/ui/backup-restore-model`은 엔진의 JSON 출력(`to_json()`)과 같은 TypeScript 형식이다: `BackupRecord`(manifest 요약 + `state: available|verified|unreadable` + `pinned`), `RestoreFinding`, `RestorePlan`(`steps`, `confirm_phrase`, `findings`, `can_run`), `RestoreRun`(§5.5), `RestorePhaseName`.

`@kor-travel/ui/backup-restore`:

| 컴포넌트 | 동작 |
|---|---|
| `BackupHistoryTable` | 열: 생성 시각, 역할, 크기, schema revision, sha256 앞 12자, 상태 배지(검증됨·사용 가능·읽을 수 없음·고정). 역할별 `expectedIntervalHours`를 주면 최신 백업이 1.25배를 넘을 때 신선도 경고. 행 동작(복원·검증·삭제)은 `renderActions`로 앱이 넣는다(권한은 서버가 정한다) |
| `RestoreSwapDialog` | 1) 계획 표시: 단계와 finding(blocking은 실행 차단), 2) 사유(5자 이상)와 정확 문구 입력(`confirm_phrase`, 복사·자동 채움 없음, 일치 여부 aria-live), 3) 실행 중 단계 목록. 실행 중에는 Escape·바깥 클릭으로 닫히지 않는다. 계획 조회·실행·진행 polling은 앱이 callback으로 준다 |
| `RestorePhaseList` | 단계별 상태(대기·진행·완료·실패·되돌림)와 코드·메시지 |

UI는 실행 경로를 모른다. 앱 서버가 자기 권한·감사·Manager 위임을 결정하고 같은 JSON을 돌려준다.

## 9. 채택 경로

| 소비자 | 채택 범위 | 선행·비고 |
|---|---|---|
| Manager | `services/_common/`에 두 파일 SHA 고정 사본. `ktdctl db-backup create/gc/restore-plan/rehearse-restore`를 엔진으로 교체하고 `restore-swap`·`rollback`을 추가. `DockerExecPgTools` 구현 | 기존 `.manifest`를 v1로 읽는 1회 변환(이전 파일은 `labels.legacy_manifest`로 보존) |
| Map | 410 경로를 Manager 위임으로 교체하고 UI를 공용 이력 표·복원 대화로 교체. 앱 DB·Dagster DB를 역할 둘로 백업. RustFS·증거 JSONL은 같은 artifact의 부가 파일 | 복원 뒤 `evidence_restore`의 epoch 증가 hook을 `smoke()` 앞 앱 hook으로 둔다 |
| Geo | 공용 instance 복원을 Manager 위임으로(ADR-036 개정 이행). 자체 directory format 경로는 유지 가능 | `ops.artifacts` 카탈로그와 v1 manifest 대응표 |
| PinVi | manifest v1·`toc` 검증·보존 정리·이력 표. 스키마 교체·forensic latch·trusted entrypoint는 유지 | 스키마 단위 교체의 공용화는 후속 task |

## 10. 수용 기준

1. 엔진 두 파일은 표준 라이브러리 외 import가 없다(시험으로 확인).
2. 실제 PostgreSQL 18에서: 백업 → `toc` 검증 → 복원 교체 → 새 DB에 덤프 데이터, 이전 DB에 교체 직전 데이터 → 수동 되돌림까지 왕복한다. DB ACL·DB 단위 설정이 이월된다.
3. `smoke()` 실패 시 자동 되돌림으로 원래 DB가 같은 이름으로 돌아오고 staging이 남는다.
4. `switching` 직전 프로세스 중단을 흉내 내면 다음 계획이 `RUN_LATCHED`로 막히고 `resolve_latched_run`으로 풀린다.
5. 보존 정리는 다른 instance·`unreadable`·`pinned`·최신 검증본을 지우지 않는다.
6. UI는 blocking finding이 있거나 문구가 다르면 실행 버튼을 막고, 실행 중 닫기를 막는다.
