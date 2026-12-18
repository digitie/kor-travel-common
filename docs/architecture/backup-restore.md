# DB 백업·복원 hot-swap 공용 엔진과 관리 UI

- 정본 지위: 설계 정본(초안). 구현 task: 공용화 B7. 마지막 갱신: 2026-12-18(§12 manifest v2·directory 형식, Python 1.9.0 후보).
- 근거(조사 기준 origin/main): Map `b4489a1d7`(`scripts/docker-backup.sh`, `src/kortravelmap/infra/backup.py`, `routers/admin_backups.py`, `docs/archive/backup-restore-pre-300.md`), PinVi `d64c3fe1`(`scripts/backup-db.sh`, `scripts/restore-hotswap.sh`, `scripts/trusted-hotswap-entrypoint.py`, `services/backup_service.py`, `RestoreHotswapDialog.tsx`), Geo `fa8f1e7b`(`infra/backup.py`, `infra/hotswap.py`, `infra/restore_drill.py`, `infra/backup_janitor.py`, ADR-030·036), Manager `917126a6`(`services/standalone_backup.py`, `services/offbox_backup_sync.py`, `BackupHistoryPanel.tsx`).
- 코드: `kortravelcommon.db_backup`, `kortravelcommon.db_restore_swap`(추가 extra 없음). 실제 PostgreSQL 18 왕복 시험은 CI `db-backup-postgres` job.
- 리뷰: 설계 적대 리뷰 2인(PostgreSQL 정확성·데이터 안전 / 구조·보안·채택성)의 finding을 반영한 판이다. 반영 목록은 §11.

이 문서는 네 저장소가 따로 구현한 DB 백업·검증·보존 정리·복원 교체를 Common의 공용 엔진(Python)과 관리 UI(React)로 모으는 설계다. 호스트 조율(어느 컨테이너에서 도구를 실행하는지, cron, off-box 전송, writer 컨테이너 정지, 운영자 인증·감사)은 Manager에 남긴다.

## 1. 현재 상태와 문제

| 항목 | Map | PinVi | Geo | Manager |
|---|---|---|---|---|
| 단위 | DB 2개(앱·Dagster) + RustFS tar + 증거 JSONL | `app` 스키마 하나 | DB 하나 | 역할별 DB 하나(공용 instance 7개) |
| pg_dump | custom, 압축 기본 | custom `--schema=app` | directory `-j4` + tar.zst | custom `--compress=6`, `docker exec` |
| manifest | `meta/manifest.json` + `SHA256SUMS` | key=value `.m05-manifest` + `.sha256` + 0600 catalog | `manifest.json` + `checksums.sha256`(tar 안) + DB `ops.artifacts` | `<role>-<unix>.manifest`(JSON) + `.sha256` |
| 검증 | sha256 수동 | sha256 + `pg_restore --list` 해시 | quick(sha) / deep(압축 해제) / drill | plan(sha·인스턴스) / rehearsal(scratch DB 복원) |
| 보존 정리 | 없음(Manager cron) | 문서만 있고 코드 없음 | janitor(TTL·`keep_min`·pinned·대량 소실 보호) | `gc --keep`(같은 instance만) |
| 복원 교체 | 막혀 있음(410). 옛 절차는 DB rename | 스키마 rename + write fence + forensic latch(root 전용 진입점) | DB rename + 자동 되돌림(같은 cluster, 공용 instance에서는 막힘) | 없음 |
| UI | 목록·상세(복원 없음) | 목록 + 정확 파일명 입력 복원 대화 | 4단계 마법사 + hot-swap 탭 + SSE 진행 | 이력 표 + 신선도 배지 |

공통 문제:

1. 공용 instance(`kor-travel-shared-postgres`)에서 앱 역할은 `CREATEDB`가 없다. Geo ADR-036 개정은 공용 instance 복원을 Manager `ktdctl`로 넘겼지만 Manager에는 파괴적 복원이 없다. Map은 복원 경로 자체가 없다.
2. manifest 형식이 넷이라 같은 화면·같은 검증을 쓸 수 없다. PG/PostGIS 버전은 Geo만, locale은 아무도 기록하지 않는다.
3. 보존 정리를 구현한 곳(Geo·Manager)과 문서만 있는 곳(PinVi)이 갈라져 있다.
4. DB rename 교체에서 가장 자주 빠지는 단계(DB 수준 ACL·설정·소유자 이월, Map 옛 문서)가 코드로 강제되지 않는다.

## 2. 목표와 비목표

목표:

- DB 하나 = 백업 하나. 한 형식(PostgreSQL custom format)과 한 manifest(v1)로 백업·검증·보존 정리·복원 교체를 제공한다.
- 복원 교체는 **staging DB 복원 → 검증 → 쓰기 정지·세션 종료 → 한 transaction 안의 이월+두 rename → 확인 → 실패 시 자동 되돌림**이다. 어떤 실패 경로에서도 `<db>` 이름의 DB가 연결을 받는 상태로 끝난다(§5.6 불변식).
- 관리 UI는 이력 표와 복원 대화(사전 점검 → 사유·정확 문구 → 단계 진행)를 공유한다.
- Manager가 Common에 의존하지 않고 쓸 수 있도록 엔진은 **표준 라이브러리만 쓰는 두 파일**로 둔다(`services/_common/` SHA 고정 사본 방식).

실행 주체(v1):

| 환경 | 파괴적 동작(복원 교체·되돌림·이전 DB 삭제·drill) 실행자 | 앱 관리 UI |
|---|---|---|
| 공용 instance | **Manager만**(`ktdctl`·Manager UI, Manager 운영자 인증, Manager 감사 기록). 엔진은 superuser(`docker exec --user postgres`, unix socket)로 돈다 | 이력 표 + 읽기 전용 계획 |
| 앱이 소유한 독립 instance(개발·Geo standalone) | 그 instance의 superuser로 실행하는 앱 도구(`LocalPgTools`) | 이력 표 + 복원 대화 |

앱이 공용 instance의 교체를 요청하는 경로(요청 → 운영자 승인 대기열)는 v1에 없다. 필요해지면 별도 설계로 정한다. 앱 컨테이너는 백업 root를 읽기 전용으로 mount하거나 mount하지 않는다.

비목표(v1):

- 스키마 단위 교체(PinVi `app_restore_<id>` → `app`). PinVi의 write fence·forensic latch·trusted root entrypoint는 그대로 둔다. PinVi는 manifest·검증·보존 정리·UI만 채택한다. 이 설계는 PinVi 코드를 복사하지 않는다(AGENTS §6.8). 스키마 교체의 공용화는 별도 task로 남긴다.
- 부분 복원(Geo `allow_partial`). directory format은 manifest v2(§12)에서 들어왔다.
- 객체 저장소(RustFS)·JSONL 같은 앱 부가 파일의 형식과 복원. 같은 artifact 디렉터리에 둘 수 있고 `SHA256SUMS`가 덮는다.
- off-box 전송(rsync)과 cron. Manager 소유다. 엔진은 `SHA256SUMS`로 원격 검증이 가능한 형태만 보장한다.
- 클러스터 전체(`pg_dumpall`), PITR·WAL 보관, 논리 복제 slot·subscription의 재개.

## 3. 배치

| 계층 | 위치 | 의존 |
|---|---|---|
| 엔진: manifest·백업·검증·보존 정리 | `kortravelcommon/db_backup.py` | 표준 라이브러리만 |
| 엔진: 복원 교체 계획·실행·되돌림·latch 해소 | `kortravelcommon/db_restore_swap.py` | 표준 라이브러리 + `from .db_backup import …`(상대 import 하나) |
| 도구 실행 어댑터 | `PgTools` protocol(§3.1). 기본 구현 `LocalPgTools`(로컬 subprocess) | Manager는 `docker exec` 구현을 자기 저장소에 둔다 |
| hook | `RestoreHooks` protocol(§5.4) | 앱·Manager가 구현(Manager는 `docker exec <svc> <cmd>` 명령) |
| 관리 UI | `@kor-travel/ui/backup-restore`, `@kor-travel/ui/backup-restore-model` | ui·tokens |
| 호스트 조율 | Manager | 엔진 사본 |

- 두 파일은 `kortravelcommon`의 다른 모듈을 import하지 않는다. 같은 디렉터리 상대 import만 허용하므로 Manager `_common/`에 같은 bytes로 두어도 동작한다. `fcntl`은 함수 안에서 import해 Windows에서도 모듈을 읽을 수 있다. 시험이 import 목록을 검사한다.
- 엔진은 DB 드라이버를 쓰지 않는다. SQL은 `PgTools.sql()`로 실행한다. Manager는 지금처럼 컨테이너 안 unix socket·trust로 실행해 비밀번호를 다루지 않는다. `LocalPgTools`는 `PGPASSFILE`·`PGSERVICEFILE`만 받고 `PGPASSWORD`·argv 비밀번호를 거부한다.

### 3.1 `PgTools` protocol

| 메서드 | 의미 |
|---|---|
| `dump_to(database, host_path, *, compression, no_owner)` | `pg_dump --format=custom` 결과를 호스트 경로에 쓴다. stdout을 받아 쓰므로 컨테이너 안 임시 파일이 없다 |
| `dump_directory_to(database, host_path, *, compression, jobs, no_owner)` | `pg_dump --format=directory --jobs N --file=<container_path>`(§12). 도구가 경로에 직접 쓴다. directory 형식 백업에만 필요하다 |
| `prepare_output(partial)`(선택) | directory 덤프 직전에 부른다. 도구(컨테이너 uid 등)가 partial 디렉터리에 쓸 수 있게 어댑터가 준비한다. 없으면 부르지 않는다(§12.1). 어댑터가 `needs_output_hooks = True`를 선언하면 필수 |
| `adopt_output(path)`(선택) | 덤프 직후와 실패한 덤프의 partial을 지우기 직전에 부른다. 컨테이너 uid가 쓴 파일의 소유자를 실행 uid로 넘기는 어댑터용(엔진은 그 뒤 `ArtifactModes`로 권한을 맞춘다). 없는 경로에도 안전해야 한다(멱등). 어댑터의 예외는 `OUTPUT_HOOK_FAILED`로 감싼다 |
| `list_toc(host_path)` | `pg_restore --list` 출력(custom 파일은 stdin, directory는 **디렉터리**를 `container_path`로) |
| `restore_from(host_path, database, *, jobs, application_name)` | `pg_restore --exit-on-error --jobs N`. 도구가 파일을 직접 읽어야 하므로 경로 대응(`container_path`)을 어댑터가 맡는다. 컨테이너로 복사하면 `restore_copy_bytes()`가 그 크기를 돌려주고 공간 점검에 더한다. stdin으로 흘리는 어댑터는 `jobs`를 1로 낮춘다. v2 directory에서는 `host_path`가 디렉터리이고 `restore_copy_bytes`는 트리의 파일 크기 합이어야 한다(§12.4, 엔진의 `dump_bytes`) |
| `sql(database, script, *, variables, single_transaction, application_name)` | `psql -X --no-psqlrc -v ON_ERROR_STOP=1 [--single-transaction]` 한 번 호출. 값은 `-v`와 `:'x'`·`:"x"`로만 넣는다. 출력은 `-At` 구분자 행 |
| `session(database, *, application_name)` | 실행 동안 열어 두는 `psql` 세션(advisory 잠금 보유, §7.2). `query(script)`만 있다 |
| `free_bytes(kind)` | `backup`·`data`·`wal`(`pg_wal`, 따로 없으면 `data`와 같음)의 남은 bytes, 모르면 None |
| `tool_majors()` | `pg_dump`·`pg_restore`·`psql` major |

`application_name`(`ktdb:<run_id>`)은 연결 문자열(`--dbname "dbname=… application_name=…"`)로 넘긴다. 그래서 기본 구현 `LocalPgTools(argv_prefix=["docker", "exec", "-i", "--user", "postgres", "<컨테이너>"])`처럼 argv 접두사로 감싸도 실행 표시가 유지된다. Manager는 `container_path`·`restore_copy_bytes`·`free_bytes`만 하위 클래스로 바꾸면 된다. 권한은 `ArtifactModes`(기본 0700/0600/0600, Manager 공유 그룹은 0o2770/0o640/0o660)로 준다.

## 4. 백업 artifact와 manifest v1

> 1.9.0 후보부터 새 백업은 manifest v2(§12)다. 이 절은 v1 형식이고, 엔진은 v1 artifact를 계속 읽고 검증·복원·보존 정리한다.

### 4.1 배치와 신뢰

    <root>/<role>/<backup_id>/
      db.dump          pg_dump --format=custom
      manifest.json    §4.2
      SHA256SUMS       db.dump·manifest.json·앱 부가 파일 (sha256sum -c 호환, 자기 자신 제외)

- `role`은 소문자 식별자(`^[a-z][a-z0-9_]{0,62}$`)다. 앱 하나에 DB가 둘이면 역할도 둘(예 Map `map_app`·`map_dagster`)이다.
- `backup_id`는 `YYYYMMDDTHHMMSSZ-<8 hex>`다.
- 쓰기는 `<root>/<role>/.<backup_id>.partial/`에서 하고 모든 파일의 fsync 뒤 디렉터리 rename으로 공개한다. 파일 0600, 디렉터리 0700이 기본이다.
- **신뢰 검사**(`UNTRUSTED_ARTIFACT`): `SHA256SUMS`는 같은 디렉터리에 있으므로 작성자를 증명하지 않는다. 덤프는 superuser로 복원되므로 실행자가 설정한 `TrustPolicy(trusted_uids, trusted_gid)`로 `<root>`, 역할 디렉터리, artifact 디렉터리와 그 안 파일을 확인한다: 소유자 ∈ `trusted_uids`, other 쓰기 없음, symlink 없음, 파일은 group 쓰기 없음, 디렉터리의 group 쓰기는 group이 `trusted_gid`일 때만 허용. Manager의 공유 그룹 배치(`KTDM_BACKUP_SHARED_GROUP`: setgid 0o2770 디렉터리, backend·cron uid가 만든 0640 파일)는 두 uid와 그 group을 신뢰 목록에 넣어 통과한다. 그 group에는 앱 uid를 넣지 않는다. 이 검사는 계획·복원·drill에서만 blocking이고, 다른 uid로 읽는 앱의 `quick`·`toc` 검증에서는 `trusted` 속성으로만 보고한다.
- 남는 위험(수용): 신뢰 검사는 파일 변조를 막지만 앱 역할이 백업 전에 자기 DB에 넣은 객체(함수 인덱스 식 등)까지 막지는 않는다. PostgreSQL은 인덱스 생성·`ANALYZE`의 식을 테이블 소유자 권한(보안 제한 동작)으로 실행하므로 superuser 권한으로 실행되지 않는다. 이벤트 트리거는 superuser만 만들 수 있어 앱 역할 소유 덤프에 들어가지 않는다.

### 4.2 manifest.json

    {
      "kind": "kor-travel-db-backup",
      "schema_version": 1,
      "backup_id": "20261217T030000Z-1a2b3c4d",
      "role": "map_app",
      "created_at": "2026-12-17T03:00:00Z",
      "duration_ms": 81234,
      "database": {
        "name": "kor_travel_map", "oid": 16384, "owner": "kor_travel_map",
        "server_version": "18.1", "server_version_num": 180001, "postgis_version": "3.6.1",
        "size_bytes": 123456789, "encoding": "UTF8",
        "locale_provider": "libc", "collate": "C.UTF-8", "ctype": "C.UTF-8",
        "locale": null, "icu_rules": null, "tablespace": "pg_default"
      },
      "source": {"instance": "shared-postgres", "system_identifier": "7412…"},
      "schema_revision": "476_ops_failure_signatures",
      "dump": {
        "format": "custom", "compression": "zstd:3", "filename": "db.dump",
        "size_bytes": 23456789, "sha256": "…", "toc_sha256": "…", "toc_entries": 1234,
        "owners": ["kor_travel_map", "postgres"],
        "pg_dump_major": 18, "pg_restore_major": 18, "no_owner": false
      },
      "retention": "default",
      "labels": {}
    }

- `schema_revision`은 앱이 준 값(alembic head 등)이고 없으면 `null`이다. 엔진은 비교만 한다.
- `toc_sha256`은 `pg_restore --list`의 항목 줄을 정규화한 필드(dumpId·종류·스키마·이름·소유자)만 이어 붙인 sha256이다. 머리말 주석과 tableoid·oid는 뺀다. `pg_restore_major`가 현재 도구와 다르면 비교하지 않고 경고(`TOC_TOOL_CHANGED`)만 낸다 — PG 업그레이드 직후 복원이 막히지 않게 한다.
- `owners`는 TOC 항목 소유자 집합이다. 복원 전 역할 존재 확인(§5.2)에 쓴다.
- `compression`은 실제 쓴 값이다. 기본 `zstd:3`, 도구가 zstd 없이 빌드됐으면 `gzip:6`으로 다시 시도하고 그 값을 남긴다.
- `retention`은 `default`·`scheduled`·`pinned`. `pinned`는 보존 정리 대상이 아니다.
- `labels`는 앱 정의 문자열 사전이다(키 `^[a-z][a-z0-9_.-]{0,63}$`, 값 200자 이하, 32개 이하). 비밀값을 넣지 않는다.
- `schema_version != 1`이거나 필수 키가 없으면 `unreadable`이다. v1 안에서 모르는 키는 무시한다(사본을 고정한 Manager와 새 앱 사이의 버전 차이로 artifact가 읽히지 않게 되는 것을 막는다). 호환되지 않는 변경만 `schema_version`을 올린다. 목록은 실패하지 않고 그 artifact를 `unreadable`로 보인다.

### 4.3 백업 절차(`create_backup`)

1. 이름·경로 검증, 역할 잠금(§7.2) 획득, 도구 major ≥ 서버 major 확인(`CLIENT_TOO_OLD`).
2. 공간 사전 점검(§4.5). 부족하면 아무것도 만들지 않고 `INSUFFICIENT_SPACE`.
3. 원본 식별(`system_identifier`·DB OID·버전·크기·소유자·locale·PostGIS)을 읽는다.
4. `dump_to`로 `.partial/db.dump`를 쓴다. 기본은 소유자·ACL을 보존한다(`--no-owner` 없음). 끄면 manifest `no_owner=true`이고 그 artifact는 교체 복원에 쓸 수 없다(`NO_OWNER_DUMP`, blocking).
5. 원본 식별을 다시 읽어 다르면 실패(`SOURCE_CHANGED`).
6. `list_toc`로 `toc_sha256`·`toc_entries`·`owners`를 계산한다. 실패하면 덤프가 깨진 것이다.
7. sha256, manifest, `SHA256SUMS` 작성, fsync, rename 공개.

### 4.4 검증(`verify_backup`)

| 수준 | 내용 | 쓰기 |
|---|---|---|
| `quick` | 신뢰 속성, manifest 형식, `SHA256SUMS` 전체, `dump.size_bytes`·`dump.sha256` 대조 | 없음 |
| `toc` | quick + `toc_sha256` 재계산 대조 | 없음 |
| `drill` | toc + scratch DB(`<db>__drill_<run8>`) 복원 → `validate` hook → **항상 삭제** | scratch DB 하나 |

결과는 `VerifyResult(ok, level, findings[])`이고 예외를 던지지 않는다. finding은 `code`·`blocking`·`message`(가린 한 줄)다. drill은 복원 교체와 같은 인스턴스 잠금·공간 점검(§4.5)을 쓴다.

### 4.5 공간 사전 점검

엔진은 공간을 직접 재지 않고 `PgTools.free_bytes()`를 쓴다. 여유분 `margin = max(2 GiB, 디스크 2%)`.

- 백업(`backup`): `예상 덤프 크기 × 1.3 + margin`. 예상 덤프 크기는 같은 역할·같은 instance 직전 덤프 × (현재 DB 크기 / 직전 DB 크기), 첫 백업이면 `DB 크기 × 0.5`.
- 복원 교체·drill(`data`): `size × 1.2 + restore_copy_bytes + margin`. 교체 뒤 이전 DB가 보존 기간 동안 남아 같은 DB가 두 벌이 된다는 사실을 계획에 표시한다.
- WAL(`wal`): `min(max_wal_size, size) + margin`. `pg_restore`는 데이터만큼 WAL을 쓴다. `pg_wal`이 가득 차면 instance 전체가 멈추므로 별도 볼륨이면 따로 확인한다. `max_wal_size`는 재활용이 될 때만 상한이다. `archive_command` 실패 중(`pg_stat_archiver.last_failed_time > last_archived_time`), 뒤처진 물리 slot, `wal_keep_size > 0`이면 필요량을 `size + wal_keep_size + margin`으로 올리고, 그래도 부족하면 `WAL_RETENTION_RISK`(blocking)다.
- 같은 instance의 복원·drill은 인스턴스 잠금(§7.2)으로 하나씩만 돈다. 그래서 다른 역할의 복원이 같은 여유 공간을 동시에 쓰지 않는다.

## 5. 복원 교체(`db_restore_swap`)

### 5.1 이름

| 이름 | 형식 | 비고 |
|---|---|---|
| 현재 DB | 실행자 설정값 | 예 `kor_travel_map` |
| staging | `<db>__rs_<run8>` | `run8` = 실행 ID 앞 8 hex |
| 이전 DB | `<db>__prev_<YYYYMMDDHHMMSS>` | 63 bytes를 넘으면 `<db>` 쪽을 자른다 |

세 이름은 서로 달라야 하고 실행 전 staging·이전 이름이 없어야 한다. 실행 기록은 이름과 함께 **OID**를 남기고 이후 삭제·되돌림은 OID로 대상을 확인한다.

### 5.2 계획(`plan_restore_swap`, 쓰기 없음)

계획은 단계 목록, 정확 확인 문구 `RESTORE <db> FROM <backup_id>`, `plan_digest`, finding 목록을 돌려준다. `plan_digest`은 (덤프 sha256, 현재 DB OID, staging·이전 이름, 엔진 버전)의 sha256이고 실행은 같은 token과 문구를 받아야 한다 — 운영자가 본 계획과 다른 대상이 실행되지 않는다.

blocking finding:

| 코드 | 조건 |
|---|---|
| `UNTRUSTED_ARTIFACT`·`MANIFEST_INVALID`·`CHECKSUM_MISMATCH`·`TOC_MISMATCH` | §4.1 신뢰 검사, §4.4 `toc` 실패 |
| `NO_OWNER_DUMP`·`ROLE_MISMATCH` | 소유자 없는 덤프, manifest `role`이 대상과 다름 |
| `INSUFFICIENT_PRIVILEGE` | 실행 역할이 superuser가 아님(소유자 이월·역할별 DB 설정·ACL 재부여·superuser 세션 종료·PostGIS 같은 비신뢰 확장 생성에 필요) |
| `ROLE_MISSING` | `dump.owners`의 역할이 대상 instance에 없음. ACL grantee는 TOC에 드러나지 않으므로 없으면 `restoring`에서 실패하고 staging만 지운다 |
| `PG_MAJOR_DOWNGRADE`·`CLIENT_TOO_OLD` | 대상 서버 major < 덤프 major, 도구 major < 서버 major |
| `POSTGIS_MISMATCH` | PostGIS major.minor 다름(`allow_postgis_mismatch`로만 해제) |
| `LOCALE_MISMATCH` | 현재 DB의 encoding·locale provider·collate·ctype·locale·ICU rules·tablespace가 manifest와 다름 |
| `TARGET_MISSING`·`NAME_TAKEN`·`NAME_INVALID` | 현재 DB 없음, staging/이전 이름 있음, 63 bytes·식별자 위반 |
| `LOGICAL_SLOTS_PRESENT`·`ACTIVE_SUBSCRIPTIONS`·`PREPARED_XACTS_PRESENT` | 현재 DB에 논리 복제 slot·subscription·준비된 transaction이 있음(이름이 아니라 OID에 묶여 교체·이전 DB 삭제를 막거나 WAL을 무한히 잡는다) |
| `INSUFFICIENT_SPACE`·`WAL_RETENTION_RISK` | §4.5 |
| `RUN_LATCHED`·`INSTANCE_BUSY` | 끝나지 않은 실행 기록(§5.6), 같은 instance에서 다른 복원·drill 진행 중 |

non-blocking: `PG_MAJOR_UPGRADE`, `TOC_TOOL_CHANGED`, `SCHEMA_REVISION_DIFFERS`(복원 뒤 앱 migration 필요 여부를 알린다), `SOURCE_INSTANCE_DIFFERS`(역할 누락이 있으면 `ROLE_MISSING`이 따로 막는다). 덤프의 subscription은 비활성으로 복원되고 다시 켜지 않는다는 안내를 계획에 넣는다.

### 5.3 실행 단계

실행은 계획을 다시 계산해 blocking이 없고 `plan_digest`·문구가 같을 때만 시작한다. 각 단계 시작 전에 잠금 세션이 advisory 잠금을 여전히 쥐고 있는지(`pg_locks`) 확인하고 아니면 중단한다.

| 단계(`phase`) | 내용 | 실패 시 |
|---|---|---|
| `preflight` | 계획 재계산, 인스턴스·역할 잠금, 실행 기록 생성 | 바뀐 것 없음 |
| `restoring` | `CREATE DATABASE staging OWNER <소유자> TEMPLATE template0 ENCODING … LOCALE_PROVIDER … LC_COLLATE … LC_CTYPE … TABLESPACE …` + provider별 절(`builtin`은 `BUILTIN_LOCALE`, `icu`는 `ICU_LOCALE`·있으면 `ICU_RULES`, `libc`는 없음), `restore_from(jobs=N)` | staging 삭제(OID 확인) |
| `carrying` | 현재 DB의 DB 수준 속성(§5.5)을 staging에 맞춘다 | staging 삭제 |
| `validating` | `ANALYZE`, 기본 확인(크기 ≥ manifest의 50%, `schema_revision` hook이 있으면 덤프 값과 같음), `validate(staging)` hook | staging 삭제 |
| `draining` | `drain()` hook(Manager: writer 컨테이너 정지) → 두 DB `ALLOW_CONNECTIONS false` → `pg_terminate_backend` 반복(최대 `drain_timeout`, 기본 30초)으로 두 DB 세션 0 확인 | 현재 DB 연결 허용, staging 삭제, `undrain()` |
| `switching` | **`sql(single_transaction=True)` 한 번**: DB 수준 속성 재이월(drain 사이 바뀐 ACL 반영), `ALTER DATABASE <db> RENAME TO <prev>`, `ALTER DATABASE <staging> RENAME TO <db>`, `ALTER DATABASE <db> ALLOW_CONNECTIONS true` | rollback = 원상태. 연결이 끊겨 commit 여부를 모르면 OID로 `pg_database`를 다시 읽어 판정한다. 현재 DB 연결 허용, `undrain()` |
| `verifying` | writer가 멈춘 채 기본 smoke(새 `<db>` OID = staging OID, 연결, `schema_revision` — 모두 DB만 보는 `psql` 확인)와 `smoke(db)` hook. 통과하면 `undrain()` | 교체 뒤 쓰기가 없으면 **자동 되돌림**(§5.4), 있으면 `failed_latched` |
| `done` | 이전 DB는 `ALLOW_CONNECTIONS false`로 보존 | — |

- PostgreSQL 18에서 `ALTER DATABASE … RENAME`과 `ALLOW_CONNECTIONS`는 transaction 안에서 실행된다(`SET TABLESPACE`·`CREATE`·`DROP DATABASE`만 불가). rename은 대상에 다른 세션이 있으면 실패하고, 엔진 자신은 maintenance DB(`postgres`)에 연결한다. 그래서 두 rename은 원자적이다.
- `ALLOW_CONNECTIONS false`는 superuser를 포함해 새 연결을 막는다. 기존 세션은 옛 OID에 묶여 있으므로 종료해야 한다. `pg_signal_backend`만으로는 superuser 세션을 끝낼 수 없어 실행자는 superuser여야 한다.
- smoke는 writer를 다시 켜기 전에 돌지만 `drain()`이 모르는 클라이언트(pooler·Dagster·cron)는 연결할 수 있다. 그래서 commit 직후와 되돌림 직전에 새 OID의 `pg_stat_database`(`tup_inserted`·`tup_updated`·`tup_deleted`)와 엔진 표시가 없는 backend(`pg_stat_activity`)를 비교한다. 통계는 읽기 전 `pg_stat_clear_snapshot()`으로 새로 읽고, 통계 반영이 늦을 수 있으므로 commit 뒤 새 DB에서 한 번이라도 본 엔진 표시 없는 세션은 쓰기로 간주한다. 변화가 있으면 자동으로 되돌리지 않고 `failed_latched`로 두고 경보한다(쓰기를 staging 쪽에 버리지 않는다). 수동 되돌림(§5.4)은 교체 뒤 쓰기를 이전 DB 쪽에 두고 떠나므로 문구와 UI가 이를 경고한다.
- 각 단계 전후로 실행 기록(§5.6)을 갱신하고 `on_phase(PhaseEvent)` callback을 부른다.

### 5.4 hook과 되돌림

`RestoreHooks`는 `drain()`, `undrain()`, `validate(database)`, `smoke(database)`, `schema_revision(database)`를 가진다. 각 hook은 `HookResult(ok, code)`를 돌려주고 시간 상한을 가진다. 기본 구현은 DB만 보는 `psql` 확인이고 앱 명령은 선택이다. Manager는 앱 명령을 `drain()`으로 멈춘 컨테이너에 `docker exec`하지 않고, writer를 끈 환경 변수로 띄우는 일회성 컨테이너(`docker compose run --rm --no-deps <svc> <cmd>`, 종료 코드 0 = 통과, 시간 초과 = 실패)로 실행한다. 소비자별 hook 실행 위치는 채택 PR이 정한다. 앱 API 컨테이너가 `drain()`으로 멈추므로 진행 표시는 실행자(Manager)를 polling한다.

- 자동 되돌림: `verifying` 실패이고 교체 뒤 쓰기가 없을 때(§5.3) → 두 DB 연결 차단·세션 종료 → 한 transaction에서 `<db>`→`<staging>`, `<prev>`→`<db>` rename과 `<db>` 연결 허용 → `undrain()`. 결과 `rolled_back`. 복원본은 조사용으로 `ALLOW_CONNECTIONS false`로 남긴다.
- 되돌림 transaction이 실패하면 `<db>` 이름을 가진 DB(OID로 확인)의 연결을 허용하고 `undrain()`을 시도한 뒤 상태를 `failed_latched`로 두고 경보를 낸다. 두 DB가 모두 연결을 거부한 채 끝나지 않는다.
- 수동 되돌림 `rollback_restore_swap(run_id, plan_digest, confirm="ROLLBACK <db> TO <prev>")`: 이전 DB가 실행 기록의 OID 그대로 남아 있을 때만 가능하다. 같은 단계(drain → 한 transaction rename → smoke → undrain)를 쓴다.
- 이전 DB 삭제는 보존 정리(§6)의 `previous_keep`(기본 7일) 뒤, 또는 `drop_previous(run_id, confirm="DROP <prev>")`로만 한다. 이름→OID가 실행 기록과 같고, 이름이 `<db>`가 아니고, 실행 상태가 `done`·`rolled_back`일 때만 `DROP DATABASE … WITH (FORCE)`를 쓴다. `DROP DATABASE`는 transaction 안에서 실행할 수 없으므로 인스턴스 잠금을 쥔 채 삭제 직전에 OID를 다시 읽는다.

### 5.5 DB 수준 속성 이월

custom format 덤프는 `--create` 없이 DB 수준 속성을 담지 않는다. `carrying`과 `switching`은 현재 DB에서 읽어 staging에 같게 만든다.

- 소유자(`ALTER DATABASE … OWNER TO`), `datacl`(staging의 ACL을 비운 뒤 `aclexplode`한 권한을 grant option 포함 재부여), `datconnlimit`. 재부여의 grantor는 DB 소유자로 기록된다. 소유자가 아닌 grantor의 연쇄 권한은 원래 grantor를 잃으므로 `ACL_GRANTOR_FLATTENED`(non-blocking)로 보고한다.
- `pg_db_role_setting`의 두 종류: `setrole = 0`(`ALTER DATABASE … SET`)과 `setrole <> 0`(`ALTER ROLE … IN DATABASE … SET`). staging의 기존 행은 먼저 `RESET ALL`한다.
- `COMMENT ON DATABASE`, `SECURITY LABEL ON DATABASE`(라벨 공급자가 있을 때만).
- `datistemplate`이 참이면 계획 단계에서 막는다(`NAME_INVALID`).

### 5.6 실행 기록, 불변식, latch 해소

- 실행 기록: `<root>/<role>/.runs/<run_id>.json` — `run_id`, `kind`(`restore_swap`·`rollback`·`drill`), `backup_id`, `plan_digest`, `database`(이름·OID), `staging`(이름·OID), `previous`(이름·OID), `state`(`running`·`done`·`failed`·`rolled_back`·`failed_latched`), `phases[{name, status, started_at, finished_at, code, message}]`, `executor`(인증된 실행 주체, 실행자가 채움), `requester`(요청자, 별도), `reason`(가린 사유), `started_at`, `finished_at`. 단계마다 임시 파일 + fsync + rename으로 갱신한다.
- **불변식**: 실행이 어떤 경로로 끝나든(예외·SIGTERM 포함, `finally`) `<db>` 이름의 DB는 `ALLOW_CONNECTIONS true`다. 단, 교체 뒤 쓰기 때문에 되돌리지 않은 `failed_latched`는 새 DB가 연결을 받는 상태로 남는다. 프로세스가 강제 종료되면 불변식이 깨질 수 있으므로 `check_serving(db)`가 `datallowconn`·latch를 읽어 장애 여부를 돌려준다. 공용 instance에서는 Manager 감시가, 독립 instance에서는 실행한 앱 도구가 시작할 때와 주기적으로 이를 부른다.
- `state`가 `running`·`failed_latched`인 기록이 있으면 다음 계획은 `RUN_LATCHED`다.
- 엔진이 띄우는 모든 `psql`·`pg_restore`·잠금 세션은 `application_name=ktdb:<run_id>`를 쓰고, 잠금 세션의 pid·`backend_start`를 `preflight`에서 실행 기록에 남긴다.
- `resolve_latched_run(run_id, confirm="RESOLVE <run_id>")`는 `ktdb:<run_id>` 표시가 있는 backend와, 실행 기록의 pid·`backend_start`가 같은 잠금 세션(그 실행의 역할 키·인스턴스 키만 대상, 다른 역할의 잠금은 건드리지 않는다)(`docker exec`가 죽어도 서버 쪽 `pg_restore`·`psql`이 살아 있을 수 있다)를 찾아 확인 문구 뒤 `pg_terminate_backend`로 끝낸다. 앱의 일반 세션은 막지 않는다. 그 뒤 아래 표대로 복구하고 기록을 닫는다.

| 멈춘 시점 | 카탈로그 상태 | 복구 동작 | 결과 상태 |
|---|---|---|---|
| `preflight`·`restoring`·`carrying`·`validating` | `<db>` = 원래 OID, staging 있음 | staging 삭제(OID 확인) | `failed` |
| `draining` | `<db>` = 원래 OID, 연결 거부일 수 있음 | `<db>` 연결 허용, `undrain()`, staging 삭제 | `failed` |
| `switching`(commit 전) | 위와 같음 | 위와 같음 | `failed` |
| `switching`(commit 후)·`verifying` | `<db>` = staging OID | 기본 smoke 실행. 통과 → 연결 허용, `undrain()` / 실패 → 자동 되돌림 절차 | `done` 또는 `rolled_back` |
| 되돌림 중 | `<db>` = 어느 쪽이든 | `<db>` 연결 허용, `undrain()`, 운영자에게 어느 OID가 서비스 중인지 보고 | `failed_latched` 해제 |

## 6. 보존 정리(`gc_backups`)

정책 `RetentionPolicy(keep_count=7, keep_days=None, previous_keep=7일, stale_partial_after=6시간, adopt_instances=())`(형식·잠금·실패 격리는 §12.5):

1. 같은 역할·같은 `source.system_identifier`의 artifact만 비교한다. 다른 instance의 artifact는 남기고 `other_instance_kept`로 보고한다. 덤프·복원으로 major를 올려 `system_identifier`가 바뀐 경우 운영자가 `adopt_instances`에 옛 값을 넣어 같은 묶음으로 다룬다.
2. 최신 `keep_count`개, `keep_days` 이내, `pinned`, 최신 `toc` 검증 통과 artifact는 남긴다.
3. `unreadable` artifact는 지우지 않고 보고한다(잘못된 mount·부분 복사에서의 대량 삭제 방지).
4. 남길 것이 0이 되는 정리는 하지 않는다(대량 소실 보호).
5. `.partial` 잔여물(`stale_partial_after` 경과), 끝난 실행 기록의 남은 staging·drill DB, `previous_keep`이 지난 이전 DB를 보고한다. DB 삭제는 `drop_databases=True`일 때만, §5.4의 OID 조건을 모두 만족할 때만 한다.
6. `dry_run=True`가 기본이다. 결과는 지울 목록·남긴 사유·bytes다.

## 7. 보안·동시성

### 7.1 입력과 출력

1. 이름은 모두 `^[a-z_][a-z0-9_]{0,62}$`로 검증하고 SQL에는 큰따옴표 식별자로 넣는다. 사용자 입력은 SQL 문자열 리터럴에 들어가지 않는다(OID·카탈로그 값만 리터럴로 쓴다).
2. 경로는 `<root>` 아래로 resolve한 뒤 symlink를 거부한다. `backup_id`·`run_id`는 형식 검증한다.
3. 도구 실행은 `argv` 목록만 쓴다(shell 없음). 환경 변수는 `PGHOST`·`PGPORT`·`PGUSER`·`PGDATABASE`·`PGPASSFILE`·`PGSERVICEFILE`·`PGSERVICE`·`LC_ALL=C`만 넘긴다.
4. 도구 stderr는 저장하지 않는다. 실패는 코드와 가린 첫 줄만 남긴다(`COPY` 행 내용이 stderr에 섞일 수 있다). 가림은 `postgresql://…`, `password=`, 홈 디렉터리를 지운다.
5. 사유는 5~500자이고 실행 기록에 가린 뒤 남긴다. `executor`는 실행자가 인증으로 채우고 호출자가 준 문자열을 믿지 않는다. 감사 원장 기록은 실행자(Manager·앱) 책임이다.

### 7.2 잠금

| 잠금 | 범위 | 방식 |
|---|---|---|
| 역할 잠금 | 같은 역할의 백업·검증·보존 정리·복원 | `<root>/<role>/.lock`의 `fcntl.flock`(같은 호스트·같은 mount) + advisory 잠금 `(0x6B746462, crc32(role) & 0x7FFFFFFF)` |
| 인스턴스 잠금 | 같은 instance의 복원 교체·되돌림·drill·DB 삭제(공간·WAL 경쟁, 확인 뒤 삭제 사이 경쟁 방지) | advisory 잠금 `(0x6B746469, 0)` — 역할 잠금과 classid가 달라 충돌하지 않는다 |

- 키는 엔진이 정한다. 실행자마다 다른 키를 골라 서로를 놓치는 일이 없다.
- advisory 잠금은 같은 DB에 연결한 세션끼리만 충돌하므로 잠금 세션은 `PGDATABASE`와 무관하게 항상 `postgres` DB에 연결한다.
- advisory 잠금은 `PgTools.session()`의 세션 하나가 쥔다. `idle_session_timeout`·연결 끊김으로 조용히 풀릴 수 있으므로 단계마다 `pg_locks`로 다시 확인한다.
- 다른 역할의 백업은 병렬로 돈다.

## 8. 관리 UI 계약

`@kor-travel/ui/backup-restore-model`은 엔진 JSON(`to_json()`)과 같은 TypeScript 형식이다: `BackupRecord`(manifest 요약 + `state: available|verified|unreadable` + `pinned`), `RestoreFinding`, `RestorePlan`(`steps`, `confirm_phrase`, `plan_digest`, `findings`, `can_run`), `RestoreRun`(§5.6), `RestorePhaseName`·`RestoreRunState` 상수.

`@kor-travel/ui/backup-restore`:

| 컴포넌트 | 동작 |
|---|---|
| `BackupHistoryTable` | 열: 생성 시각, 역할, (선택) 백업 ID, 크기, schema revision, sha256 앞 12자, 상태 배지(검증됨·사용 가능·읽을 수 없음·고정). 역할별 `expectedIntervalHours`를 주면 최신 백업이 1.25배를 넘을 때 신선도 경고. 행 동작은 `renderActions`로 앱이 넣는다(권한은 서버가 정한다). 행은 `BackupHistoryRow`(role·backup_id·state만 필수)라 v1 manifest가 아닌 목록도 같은 표를 쓴다(없는 값은 `—`). 역할 필터로 `items`를 줄이는 화면은 `freshnessItems`에 거르지 않은 목록을 준다(`null`이면 판정하지 않음). `showBackupId`·`sortable`(`aria-sort`, 값 없는 행은 끝)·`defaultSort`, 크기 단위 `sizeBase`(기본 1024, 천 단위 쉼표)·`formatSize`, `revisionLabel`(예: `alembic`). 열 순서·표준 선택 열·앱 전용 열·행 선택은 §8.1 |
| `RestorePlanView` | 계획의 단계·finding(blocking 강조)·공간·이전 DB 보존 안내. 앱의 읽기 전용 계획 화면도 이것을 쓴다 |
| `RestoreSwapDialog` | 1) `RestorePlanView`, 2) 사유(5자 이상)와 정확 문구 입력(복사·자동 채움 없음, 일치 여부 aria-live), blocking이 있거나 문구가 다르면 실행 불가, 3) 실행 중 `RestorePhaseList`. 실행 중에는 Escape·바깥 클릭으로 닫히지 않는다. 계획 조회·실행(`plan_digest` 동봉)·진행 조회는 callback으로 받는다 |
| `RestorePhaseList` | 단계별 상태(대기·진행·완료·실패·되돌림)와 코드·메시지. 진행 조회가 실패하면 `switching`·`verifying` 중에는 "확인 불가"로 표시하고 성공으로 표시하지 않는다 |

진행 조회 계약: 실행 응답은 `run_id`를 즉시 돌려주고(비동기), UI는 `RestoreRun`을 2초 간격으로 조회해 `state`가 `running`이 아니면 멈춘다. 서버가 같은 판정(문구·token·권한)을 다시 한다. UI 확인은 편의다.

### 8.1 앱 목록을 대체하는 열 구성(UI 1.6.1 후보)

앱이 자기 백업 목록 표를 지우고 `BackupHistoryTable` 하나로 옮길 수 있게 열을 고른다. 새 prop은 모두 선택이고 주지 않으면 예전 열·표시 그대로다.

| 구분 | API | 내용 |
|---|---|---|
| 열 순서 | `columns` | 표준 열 `id`와 `extraColumns`의 `id`를 보일 순서로 적는다. 주면 `showBackupId`는 무시하고, 적지 않은 `extraColumns`는 뒤에 붙는다. 동작 열은 `renderActions`가 있으면 늘 마지막. 모르는 id·겹친 id는 빼고 개발·시험에서 `console.error`로 한 번 알린다(운영은 조용히 뺀다) |
| 표준 열 | `BACKUP_STANDARD_COLUMNS` | 예전 `created_at`·`role`·`backup_id`·`size`·`revision`·`sha256`·`state`에 더해 `name`(`display_name`, 없으면 `backup_id` — 파일 이름형 목록), `profile`, `retention`(기본 표기 기본·정기·고정, 모르는 값은 그대로), `expires_at`(날짜), `inventory`(배지 검증됨·불일치·미검증 + `present/total`·`누락 n`, 천 단위 쉼표) |
| 앱 전용 열 | `extraColumns: BackupExtraColumn<T>[]` | `id`·`header`·`headerLabel`(머리글이 글자가 아니면 필수 — 정렬 버튼·`th` 이름)·`cell(item)`·`sortValue(item)`(주면 정렬 가능)·`firstSortDirection`(기본 `asc`)·`align`(`start`·`center`·`end`)·`width`(CSS 길이)·`className`. `id`가 표준 열·`actions`와 겹치면 쓰지 않는다. 칸 안에 앱 testid가 필요한 열(PinVi `admin-backup-filename`)도 extra 열로 그린다 |
| 머리글·표기 | `headerLabels`·`stateLabels`·`retentionLabels`·`profileLabels`·`inventoryLabels`·`placeholder`·`formatDate` | 머리글은 열마다 바꾼다(`revision`은 예전 `revisionLabel`보다 우선, `actions`를 주면 보이는 글자). 상태·보존 표기는 기본 표에 합친다. 상태는 엔진 값 밖의 `creating`(생성 중)·`failed`(실패)·`deleted`(삭제됨)·`expired`(만료됨)도 기본 표기가 있고 모르는 값은 그대로 neutral |
| 행·선택자 | `onRowClick`·`isRowActive`·`getRowLabel`·`getRowTestId`·`caption`·`containerTestId`·`sortButtonTestId`·`loadingText` | 행 누름 또는 행 초점에서 Enter·Space로 상세를 고른다. 동작 칸(`data-slot="backup-history-actions"`) 안의 누름, 칸 안의 버튼·링크·입력 누름, portal(대화·메뉴)에서 올라온 누름, 글자를 끌어 고른 뒤의 누름은 행 선택이 아니다. 고른 행은 `aria-current="true"`·`data-active`이고, `getRowLabel`을 주면 행 초점의 이름이 된다(주지 않으면 칸 내용을 읽는다). `caption`은 화면 낭독기 표 이름이고 가로 스크롤 영역 이름에도 쓴다. 행 `data-testid` 기본은 `backup-row-<backup_id>`, 정렬 버튼·스크롤 영역 testid는 앱이 정한다 |
| 정렬 | `sortable`·`defaultSort`·`sortBackupRows(items, sort, { extraColumns, stateLabels })` | 정렬 가능한 표준 열은 `created_at`·`role`·`name`·`backup_id`·`size`·`state`(보이는 이름)·`profile`·`retention`·`expires_at`. 머리글은 `aria-sort`를 갖는 `th` 안의 버튼이다. 값 없는 행은 방향과 무관하게 끝, 같은 값은 받은 순서 |
| 신선도 | `freshnessDisplay` | `stale`(기본, 예전 한 줄 경고)·`all`(기대 간격이 있는 역할마다 `마지막 백업 N시간 전` 목록, 오래된 역할은 `data-stale`과 경고색·문구). `all`에서도 알림 영역(`role="status"`)에는 경고할 역할 한 줄만 두고, 매 렌더 바뀌는 경과 시간 목록은 알림 밖에 둔다. 판정 원본은 그대로 `freshnessItems`(거르지 않은 목록)이고, `BACKUP_UNUSABLE_STATES`(`unreadable`·`creating`·`failed`·`deleted`·`expired`)는 최신 백업으로 치지 않는다 |

행 형식 `BackupHistoryRow`는 `state`·`retention`이 엔진 값 밖의 문자열도 받고, 선택 필드 `display_name`·`profile`·`expires_at`·`inventory`(`BackupInventorySummary`)가 생겼다. 이 넷은 엔진이 만들지 않는 **앱 공급 값**이다 — manifest v1 형식과 Python `BackupRecord.to_json()`은 바꾸지 않았다(manifest v2는 소유자 보류). 엔진을 쓰는 앱이 profile 같은 값을 남기려면 지금은 `labels`(앱 정의 사전)에 넣고 API가 행으로 옮긴다.

`columns`·`extraColumns`는 컴포넌트 밖 상수나 `useMemo`로 둔다(렌더마다 새 배열이면 정렬을 다시 계산한다). 열 설정 실수 알림은 `process.env.NODE_ENV`가 `production`이면 끈다 — bundler가 이 값을 바꾸지 않는 브라우저 묶음에서는 알림이 한 번씩 남는다.

앱별로 어느 열이 표준이고 어느 열이 `extraColumns`인지는 [소비자 §13](consumers.md#13-백업-이력-표로-앱-목록-대체ui-161-후보)에 있다.

## 9. 채택 경로

| 소비자 | 채택 범위 | 선행·비고 |
|---|---|---|
| Manager | `services/_common/`에 두 파일 SHA 고정 사본(`_SHA256` 표와 docstring 갱신). `ktdctl db-backup create/gc/verify/restore-plan/rehearse-restore`를 엔진으로 교체하고 `restore-swap`·`rollback`·`resolve`·`drop-previous`를 추가. `DockerExecPgTools`와 명령형 `RestoreHooks` 구현. `check_serving`을 감시에 연결. UI는 공용 이력 표·복원 대화 | 기존 `.manifest`를 v1로 읽는 1회 변환(옛 파일은 `labels.legacy_manifest`로 보존) |
| Map | 410 경로 대신 공용 이력 표 + 읽기 전용 계획. 앱 DB·Dagster DB를 역할 둘로(Manager 백업). RustFS·증거 JSONL은 별도 역할·artifact(같은 artifact의 부가 파일은 `extra_files` 후속, §12.8) | 복원 뒤 `evidence_restore` epoch 증가는 Manager `smoke` hook 명령으로 둔다 |
| Geo | 공용 instance 복원은 Manager로(ADR-036 개정 이행). standalone instance는 `LocalPgTools`로 같은 엔진을 쓸 수 있다. 자체 directory format 경로는 유지 가능 | `ops.artifacts` 카탈로그와 v1 manifest 대응표 |
| PinVi | manifest v1·`toc` 검증·보존 정리·이력 표. 스키마 교체·forensic latch·trusted entrypoint는 유지 | 스키마 단위 교체의 공용화는 후속 task |

## 10. 수용 기준

1. 엔진 두 파일은 표준 라이브러리와 같은 디렉터리 상대 import 외에는 import가 없다(시험).
2. 실제 PostgreSQL 18에서: 백업 → `toc` 검증 → 복원 교체 → 새 DB에 덤프 데이터, 이전 DB에 교체 직전 데이터 → 수동 되돌림까지 왕복한다. DB ACL·두 종류의 DB 단위 설정·주석이 이월된다.
3. `smoke` 실패 시 자동 되돌림으로 원래 OID가 `<db>` 이름과 연결 허용으로 돌아오고 staging이 남는다.
4. `draining` 뒤, `switching` commit 뒤 중단을 흉내 내면 다음 계획이 `RUN_LATCHED`이고 `resolve_latched_run`이 §5.6 표대로 서비스 상태를 복구한다.
5. 보존 정리는 다른 instance·`unreadable`·`pinned`·최신 검증본을 지우지 않고, OID가 다른 DB를 지우지 않는다.
6. 신뢰 검사는 신뢰 목록 밖 소유자·other 쓰기·파일 group 쓰기·symlink를 막고 Manager 공유 그룹 배치는 통과시킨다.
7. UI는 blocking finding이 있거나 문구가 다르면 실행 버튼을 막고, 실행 중 닫기를 막고, 진행 조회 실패를 성공으로 표시하지 않는다.

## 11. 설계 리뷰 반영

| finding | 반영 |
|---|---|
| 중단 시 서비스 DB 없음, 되돌림 실패 시 두 DB 차단 | §5.4 되돌림 실패 처리, §5.6 불변식·`check_serving`·latch 복구 표 |
| locale·provider 미이월 | §4.2 manifest, §5.2 `LOCALE_MISMATCH`, §5.3 `CREATE DATABASE` 명시 |
| 이월 누락(역할별 설정·주석·라벨, drain 사이 변경, 검증 전 이월) | §5.5, §5.3 `carrying`을 `validating` 앞으로, `switching`에서 재이월 |
| OID에 묶인 slot·subscription·준비된 transaction | §5.2 blocking 세 코드 |
| WAL·다른 역할과의 공간 경쟁 | §4.5 WAL 항목, 인스턴스 잠금 |
| 권한·역할 사전 점검 | §5.2 `INSUFFICIENT_PRIVILEGE`·`ROLE_MISSING` |
| 이름만으로 이전 DB 식별 | §5.1·§5.4 OID 조건 |
| `toc_sha256` 도구 버전 의존, zstd 빌드 | §4.2 정규화·`TOC_TOOL_CHANGED`·gzip 대체 |
| 잠금 조용한 해제·키 충돌 | §7.2 엔진 고정 키·단계별 확인 |
| commit 결과 불명 | §5.3 `switching` OID 재확인 |
| 되돌림 시 교체 뒤 쓰기 손실 | §5.3 smoke를 writer 재개 전으로, 수동 되돌림 경고 |
| 남은 staging·drill DB | §6.5 |
| `system_identifier` 변경 | §6.1 `adopt_instances` |
| 조작된 덤프의 superuser 복원 | §4.1 신뢰 검사, §2 앱 mount 읽기 전용 |
| 위임 경로·신뢰 모델 부재 | §2 실행 주체 표: 공용 instance 파괴적 동작은 Manager만 |
| `PgTools` 파일 의미 | §3.1 |
| hook의 프로세스 경계, drain 중 진행 표시 | §5.4 명령형 hook, 실행자 polling |
| Manager 사본 import 규칙, 엄격한 키 | §3, §4.2 |
| stderr 개인정보, 실행 주체 위조 | §7.1-4·5 |
| 계획과 실행의 결속, polling 계약 | §5.2 `plan_digest`, §8 |
| 2차: 공유 그룹 배치와 신뢰 검사, 멈춘 컨테이너 hook, 앱의 quick 검증 | §4.1 `TrustPolicy`·blocking 범위, §5.4 일회성 컨테이너·DB 전용 기본 smoke |
| 2차: 교체 뒤 쓰기와 자동 되돌림 | §5.3 통계·backend 비교, `failed_latched` |
| 2차: latch 해소의 정상 세션, 남은 잠금 보유자 | §5.6 `application_name` 표시, 잠금 보유 backend 종료 |
| 2차: WAL 보존 위험, 잠금 classid, `postgres` 고정, 삭제 경쟁, grantor, provider별 구문 | §4.5, §7.2, §5.4, §5.5, §5.3 |
| `db_restore_swap`·복원 대화의 소비자 수 | 소유자 지시(2026-12-17 공용화 프로그램 B7: "제안한 것도 모두 반영", 엔진에 restore-swap 단계 포함)로 교체 단계를 공용 엔진에 둔다. 실행자는 Manager(공용 instance)와 독립 instance의 앱 도구(Geo standalone·개발, Geo 채택은 선택) 둘이고, 복원 대화는 Manager UI와 독립 instance 앱이 쓴다. 독립 instance 실행자가 생기지 않으면 배치를 다시 검토한다 |
| PinVi 코드 복사 금지 | §2 비목표에 명시 |

## 12. manifest v2와 directory 형식(Python 1.9.0 후보)

1.8.0·1.8.1에서 저장 형식과 복원 절차가 바뀌는 변경이라 소유자가 보류했던 것을 별도 판으로 낸다. 목표는 ① `pg_dump --jobs`로 큰 DB의 백업·복원 시간을 줄이고 ② 파일마다 checksum을 manifest에 남겨 원격(off-box) 검증과 부분 손상 판별을 쉽게 하며 ③ 이미 쌓인 v1 백업을 그대로 복원할 수 있게 하는 것이다.

**롤아웃(소유자 결정 2026-12-18)**: 1.9.0은 **읽기 우선**이다. 모든 엔진 사본이 v1·v2를 읽고 검증·복원·보존 정리하지만, **쓰기 기본값은 1.8.x와 같은 v1·custom 한 파일**이다. v2·directory는 호출자가 인자로 켠 때만 쓴다(`dump_format="directory"` 또는 `manifest_version=2`). 읽는 쪽 사본이 모두 1.9.x가 된 것을 확인한 뒤 후속 minor가 기본값을 바꾼다(§12.6). 그래서 1.9.0을 올려도 어떤 소비자의 목록·보존 정리·신선도 경보도 달라지지 않는다.

### 12.1 배치

    <root>/<role>/<backup_id>/
      db.dir/            pg_dump --format=directory --jobs N (toc.dat, NNNN.dat.zst, blob_*…)
      manifest.json      schema_version 2
      SHA256SUMS         db.dir/…·manifest.json (sha256sum -c 호환, 상대 경로)

- 기본은 custom 한 파일(`dump_format="custom"`, 기본 manifest v1)이다. directory(`dump_format="directory"`, `jobs=4`)는 v2 manifest가 필요하므로 `manifest_version`을 따로 주지 않아도 v2로 쓰고, `manifest_version=1`과 함께 주면 `FORMAT_UNSUPPORTED`다. `dump_format="custom", manifest_version=2`는 v2 manifest에 `db.dump` 한 파일을 담는다(병렬 없음).
- 경로는 artifact 기준 상대 경로이고 **최상위 파일 또는 한 단계 하위 디렉터리의 파일**만 있다(`^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}(/…)?\Z`, 끝의 줄바꿈도 받지 않는다). 점으로 시작하는 이름·`..`·symlink·특수 파일·두 단계 하위는 배치 위반(`CHECKSUM_MISMATCH`)이다. pg_dump directory 출력은 평평하므로 이 규칙에 맞는다. 파일 수는 `MAX_DUMP_FILES`(50,000)를 넘을 수 없다(`TOO_MANY_FILES`, §12.8).
- **원자적 쓰기**는 v1과 같다: `.<backup_id>.partial/`에 쓰고, 덤프 파일마다 fsync, `db.dir` fsync, manifest·SHA256SUMS를 쓰며(각각 fsync), **그 뒤** partial 디렉터리를 fsync하고, 역할 잠금 세션이 살아 있는지 다시 확인한 뒤 디렉터리 rename 한 번으로 공개하고, 부모를 fsync한다. pg_dump는 `--no-sync`로 돌리고 fsync는 엔진이 한다(어느 도구가 썼든 같은 보장). 공개 직전 같은 이름이 있으면 덮지 않고 실패한다. 실패하면 partial을 지운다.
- **출력 소유자 계약**(`prepare_output`·`adopt_output`): directory 덤프는 도구가 `db.dir`을 직접 만든다. `docker exec`처럼 컨테이너 uid가 쓰는 어댑터는 ① 덤프 전에 도구가 partial에 쓸 수 있게 하고(`prepare_output(partial)`) ② 덤프 뒤에 파일을 실행 uid로 돌려받아야(`adopt_output(path)`) 엔진이 권한을 맞추고 manifest를 쓰고 실패 시 지울 수 있다. 엔진은 `prepare_output(partial)`을 덤프 직전에, `adopt_output(db.dir)`을 덤프 직후와 **실패 경로의 partial 삭제 직전**에 부른다(실패 시 컨테이너 uid 소유 파일을 실행 uid가 지울 수 없어 partial이 남는 일을 막는다). 어댑터가 `needs_output_hooks = True`를 선언하면 두 메서드가 없을 때 `OUTPUT_HOOK_MISSING`으로 시작 전에 멈추고, 선언이 없어도 `adopt_outputs`처럼 이름이 비슷한 메서드만 있고 정확한 이름이 없으면 같은 오류다(오타로 조용히 건너뛰지 않는다). 어댑터가 던진 예외는 `BackupError("OUTPUT_HOOK_FAILED")`로 감싼다. 실행 uid가 소유자가 아니면 `ARTIFACT_MODE`다.
- **누가 `db.dir`을 만드나**: pg_dump(컨테이너 uid)다. 엔진은 partial 디렉터리만 만든다. 그래서 Manager는 `prepare_output`·`adopt_output`을 제공하기 전까지 **`dump_format="custom"`만 쓴다**(소유자 결정과 §12.6). 사본 고정 소비자가 directory를 켜려면 `LocalPgTools` 하위 클래스에 이 두 메서드와 `container_path`를 구현한다.
- `dump_directory_to`가 없는 어댑터에 directory를 요청하면 `AttributeError`가 아니라 `BackupError("FORMAT_UNSUPPORTED")`다(시작 전 확인).
- zstd 없는 도구는 v1과 같이 `gzip:6`으로 다시 시도한다(directory면 `adopt_output` 뒤 디렉터리째 지우고 다시).

### 12.2 manifest v2

    {
      "kind": "kor-travel-db-backup",
      "schema_version": 2,
      "engine_version": "2",
      "requires": [],
      "backup_id": "…", "role": "…", "created_at": "…", "duration_ms": 0,
      "database": { …v1과 같음… }, "source": { …v1과 같음… }, "schema_revision": null,
      "dump": {
        "format": "directory", "path": "db.dir", "compression": "zstd:3", "jobs": 4,
        "size_bytes": 23456789, "file_count": 12, "sha256": "<내용 digest>",
        "toc_sha256": "…", "toc_entries": 1234, "table_count": 87, "owners": ["…"],
        "pg_dump_major": 18, "pg_restore_major": 18, "no_owner": false
      },
      "files": [
        {"path": "db.dir/3001.dat.zst", "size_bytes": 1048576, "sha256": "…"},
        {"path": "db.dir/toc.dat", "size_bytes": 81234, "sha256": "…"}
      ],
      "retention": "default", "labels": {}
    }

| 결정 | 내용 | 이유 |
|---|---|---|
| 판 표시 | `schema_version`(형식 판, 정수)과 `engine_version`(작성 엔진 판, 문자열)을 따로 둔다. 상수 이름은 `SCHEMA_VERSION`(형식)·`BACKUP_ENGINE_VERSION`(작성 엔진)이고, 복원 계획 token의 판은 `PLAN_TOKEN_VERSION`(§12.4)이라 서로 다르다 | 형식이 그대로인 엔진 수정이 판을 올리지 않게. 읽기는 `schema_version`·`requires`만 본다 |
| 판 판정 | 1·2만 읽는다. 그 밖(3 이상, 0, bool, 문자열)은 `MANIFEST_UNSUPPORTED` → 목록 `unreadable`, 보존 정리가 지우지 않음 | 새 엔진이 쓴 artifact를 옛 사본(Manager 고정 사본)이 대량 삭제하지 않는다 |
| 기능 요구 `requires` | 문자열 목록(`^[a-z][a-z0-9_.-]{0,63}\Z`). 읽는 엔진이 모르는 이름이 하나라도 있으면 `MANIFEST_UNSUPPORTED`(`unreadable`, 지우지 않음). 지금 쓰는 값은 `[]`다. 없으면 `[]`로 읽는다 | 판을 올리지 않고 선택 기능(예: 암호화 덤프·sidecar)을 더할 때, 모르는 사본이 그 artifact를 평범한 것으로 읽고 복원·삭제하지 않게 한다 |
| 판 안의 모르는 키 | 무시(v1과 같음) | 사본 고정 소비자와 새 엔진 사이 차이 흡수 |
| `dump.path` | `format`에 묶인 고정값(`directory`→`db.dir`, `custom`→`db.dump`). **v1의 `dump.filename`은 v2에 없다** — 이름을 바꿨으므로 `filename`을 읽는 소비자는 `path`(또는 `dump_relpath`)를 쓴다 | 경로 주입 차단, v1 `filename`과 같은 역할 |
| 파일별 checksum | `files[]`에 덤프 파일마다 경로·크기·sha256. 경로순 정렬, 중복 금지, directory는 `db.dir/toc.dat` 필수 | manifest만 들고 가도(원격·객체 저장소) 파일 단위로 검증·부분 손상 판별 |
| `dump.sha256` | **내용 digest**: custom은 그 파일 sha256(v1과 같은 뜻), directory는 `files`를 경로 byte 순으로 `<sha256>  <경로>\n` 이어 붙인 sha256. 이력 JSON은 이 뜻을 `sha256_kind`(`file`·`content_digest`)로 알린다 | 복원 계획 token(`plan_digest`)이 판·형식과 무관하게 sha256 하나를 쓴다. `grep ' db.dir/' SHA256SUMS \| sha256sum`으로 다시 만들 수 있다 |
| `dump.table_count` | 백업 때 TOC에서 파싱한 `TABLE` 항목 수(§12.4 복원 확인의 기준). v1 artifact에는 없다 | TOC 파서가 아무것도 못 읽을 때 복원 확인이 조용히 통과하지 않게 한다 |
| 자기 일관성 | 읽을 때 `file_count = len(files)`, `size_bytes = Σ files`, `sha256 = 내용 digest`를 검사(어긋나면 `MANIFEST_INVALID`). 쓸 때도 같은 검사를 한 번 돌린다. v1·v2 모두 `source`(`instance` 문자열, `system_identifier` 문자열 또는 null)·`owners`(문자열 목록)·`no_owner`(bool)의 형을 검사한다 | 요약과 목록이 다른 manifest가 검증을 우회하지 못하게, 잘못된 형의 값이 보존 정리·복원 계획에서 예외를 내지 않게 |
| `SHA256SUMS`와의 관계 | SHA256SUMS는 artifact 전체(덤프·manifest·앱 부가 파일), `files`는 덤프만. 검증은 둘을 대조한다 | `sha256sum -c` 호환을 유지하면서 manifest가 덤프의 정본 목록이 된다 |

**manifest는 인증되지 않는다.** `manifest.json`과 `SHA256SUMS`는 같은 디렉터리에 있어 서로의 일관성만 증명한다. 쓰기 권한이 있으면 둘을 함께 바꿀 수 있다(신뢰는 §4.1 `TrustPolicy`가 맡는다). 그래서 `create_backup`이 돌려주는 `Manifest`에는 파일 bytes의 sha256인 `manifest_sha256`과 `sums_sha256`이 붙는다(JSON에는 들어가지 않는다). 호출자는 이 둘을 감사 로그나 off-box 기록에 남겨 나중에 같은 artifact인지 대조한다. 복원 계획 token은 `manifest_sha256`을 묶는다(§12.4).

### 12.3 검증(v1·v2 같은 규칙)

1. 디스크의 일반 파일 집합(한 단계 하위 포함, SHA256SUMS 제외) = SHA256SUMS 목록, 각 sha256 일치.
2. manifest 덤프 파일 목록(v1은 `db.dump` 하나로 만든다)이 SHA256SUMS 값·디스크 크기와 같고, **덤프 경로 아래에 목록 밖 파일이 없다**(SHA256SUMS에 함께 올려 심은 파일도 막는다). 덤프 밖 파일은 SHA256SUMS에 있으면 받는다.
3. `toc`는 덤프(파일 또는 디렉터리)를 다시 나열해 `toc_sha256`과 대조(도구 major가 다르면 v1과 같이 `TOC_TOOL_CHANGED`).
4. 신뢰 검사(§4.1)는 `db.dir` 안 파일까지 lstat로 본다(파일 하나의 group 쓰기·symlink도 `UNTRUSTED_ARTIFACT`).
5. 한 artifact의 어떤 읽기 실패(권한, UTF-8이 아닌 파일 이름, 모양이 틀린 manifest 값)도 호출 전체를 중단하지 않고 그 artifact를 `unreadable`(목록) 또는 blocking finding(검증)으로 만든다. 예외 대신 `BackupError` 코드(`ARTIFACT_UNREADABLE`·`MANIFEST_INVALID`·`TOO_MANY_FILES`)다.

**부가 파일**: 엔진은 공개 뒤 artifact를 바꾸지 않는다. 검증은 SHA256SUMS에 이미 올라 있는 덤프 밖 파일을 받지만, 그런 파일을 `create_backup`에 넘기는 인자는 아직 없다(`extra_files`, §12.8). 앱은 공개된 artifact 디렉터리에 파일을 더하지 않는다 — 더하면 SHA256SUMS와 어긋나 `CHECKSUM_MISMATCH`다.

### 12.4 복원과 복원 확인

- 계획·교체·drill은 manifest에서 덤프 경로를 얻는다(`dump_path(root, manifest)`). v1 artifact는 `db.dump`를 그대로 `pg_restore --jobs N`에 준다 — **옛 백업의 복원 절차는 바뀌지 않는다**. directory도 같은 `restore_from`이다(`pg_restore`가 형식을 알아본다).
- **디렉터리 계약**: `list_toc`·`restore_from`·`restore_copy_bytes`는 v2 directory에서 파일이 아니라 **디렉터리**(`db.dir`)를 받는다. `list_toc`는 `pg_restore --list <dir>`(stdin이 아니다), `restore_from`은 도구가 읽을 수 있는 경로로 바꿔(`container_path`) 그 디렉터리 전체를, `restore_copy_bytes`는 컨테이너로 복사해야 한다면 **트리의 파일 크기 합**(inode 크기가 아니다)을 돌려준다. 엔진은 어댑터 구현을 돕는 `dump_bytes(path)`(파일이면 크기, 디렉터리면 일반 파일 크기 합)를 낸다. 시험은 이 계약을 지키는 어댑터로 계획·교체·drill을 돌린다.
- 계획 JSON에 `manifest_version`·`dump_format`·`dump_file_count`·`restore_jobs`를 더했다(UI `RestorePlanView`가 "덤프" 줄로 보인다). 이력 행(`BackupRecord.to_json()`)에는 `schema_version`·`dump_format`·`file_count`·`sha256_kind`가 붙고, UI 표준 열 `dump_format`(`directory · 파일 N개`, 옛 판은 `· v1`)이 보인다. 모두 선택 필드라 옛 엔진 JSON도 그대로 그린다. 이력의 `sha256`은 판·형식에 따라 뜻이 다르다(custom은 파일 sha256, directory는 내용 digest) — 외부 도구로 파일과 대조하려면 `sha256_kind`를 본다.
- **계획 token**(`plan_digest`)은 `[dump.sha256, 현재 DB oid, staging, previous, backup_id, PLAN_TOKEN_VERSION, manifest.json sha256, 정렬한 non-blocking finding 코드, target.jobs]`의 sha256이다. manifest 파일이 계획 뒤 바뀌거나, 계획 뒤 경고가 생기거나 없어지거나, 복원 병렬 수가 다르면 `PLAN_CHANGED`로 다시 확인한다. `run_restore_swap`은 token을 검증한 **그 계획의 manifest 객체**로 실행한다(다시 읽지 않는다 — 검증과 실행 사이 바꿔치기 차단). 옛 엔진이 낸 token으로는 실행할 수 없다(다시 계획한다).
- **복원 확인**(새 단계 검사): `validating`과 drill에서 덤프 TOC의 `TABLE` 항목이 복원본에 모두 있는지 본다. 빠지면 `RESTORE_INCOMPLETE`(blocking) — 교체는 staging만 지우고 서비스 DB는 그대로다. 이름에 공백이 있어 TOC 필드 경계를 알 수 없는 테이블은 건너뛴다(느슨해질 뿐 틀리지 않는다). 값은 JSON 변수 하나로 넘기고 200개씩 나눈다. **fail-open을 막는 규칙**: v2 artifact는 파싱한 테이블 수가 `dump.table_count`와 같아야 하고 다르면 `RESTORE_INCOMPLETE`다(TOC 파서가 일부·전부를 읽지 못해 확인이 비어 버리는 경우). `table_count`가 없는 v1은 같은 비교를 할 수 없어 계획에 `RESTORE_CHECK_LIMITED`(경고)를 내고, TOC 항목은 있는데 파싱한 테이블이 0개이면 drill에 `RESTORE_CHECK_SKIPPED`(경고)를 남긴다.

### 12.5 보존 정리

- v1·v2(custom·directory)를 같은 역할·같은 instance 묶음으로 함께 센다(`keep_count`가 형식을 가리지 않는다). 크기(`freed_bytes`)는 `db.dir` 안 파일까지 센다.
- 지울 artifact는 먼저 `.<backup_id>.deleting`으로 rename해 목록에서 한 번에 뺀 뒤 지운다. 파일이 많은 directory 덤프를 지우다 멈춰도 반쯤 지운 artifact가 `unreadable`로 남아 영영 정리되지 않는 일이 없다. 남은 `.deleting`은 역할 잠금 안에서만 생기므로 다음 정리가 나이와 무관하게 지운다(`stale_partials`에 함께 보고).
- **한 artifact의 실패가 정리를 멈추지 않는다**: rename·삭제가 실패한 artifact·흔적은 `delete_failed`로 보고하고 나머지를 계속 처리한다. `rmtree`가 조용히 실패해 디렉터리가 남았는데 지운 것으로 세지 않는다(`freed_bytes`는 실제로 사라진 것만).
- **잠금**: 지우는 정리(`dry_run=False`)는 `PgTools`를 받아 flock에 더해 advisory 역할 잠금도 쥔다(`create_backup`과 같은 키). 다른 호스트·mount의 백업과 겹치지 않는다. `tools`가 없으면 지우지 않는다(`TOOL_MISSING`). 점검만(`dry_run=True`)은 `tools` 없이도 된다.
- **오래된 `.partial`**: 최신 mtime을 트리 전체에서 재귀로 구한다(실행 중인 pg_dump가 파일을 쓰면 디렉터리 mtime은 변하지 않는다). 기준은 `max(stale_partial_after, 도구 timeout + 1시간)`이라 도구 제한 시간 안에 끝나지 못한 고아 덤프가 쓰는 중인 partial을 지우지 않는다(`tools.timeout`이 숫자일 때).

### 12.6 호환과 전환

| 경우 | 동작 |
|---|---|
| 새 엔진이 v1 artifact를 읽음 | 그대로 목록·검증·복원·drill·보존 정리. `BackupRecord.to_json()`에 `schema_version: 1`, `dump_format: "custom"`, `sha256_kind: "file"` |
| 1.9.0 기본 출력 | **v1·custom, 1.8.x와 같다.** 옛 사본이 읽고 지우는 것이 모두 그대로다. v2·directory는 호출자가 켠 artifact에만 있다 |
| 옛 엔진(1.8.x 사본)이 v2 artifact를 읽음 | `MANIFEST_UNSUPPORTED` → `unreadable`. 복원·검증 불가지만 **보존 정리가 지우지 않는다**. 옛 엔진의 `keep_count`는 v2를 세지 않으므로 v1이 남는 쪽으로만 어긋난다. **신선도 경보**: 옛 UI·옛 엔진 목록은 `unreadable`을 최신 백업으로 치지 않으므로, 역할이 v2만 쓰는 순간 옛 읽는 쪽 화면은 "백업 없음"·오래됨 경보를 낸다 |
| 옛 gc가 v2 역할을 정리 | v2는 세지도 지우지도 않는다. **옛 사본이 그 역할의 유일한 gc 실행자이면 v2 artifact가 쌓여 디스크가 찬다** — v2를 켜기 전에 그 역할의 gc 실행자가 모두 1.9.x인지 확인한다 |
| 판 섞인 운영 | 쓰는 쪽(Manager)이 v2를 켜기 전에 읽는 쪽·gc 실행자 사본이 모두 1.9.x여야 한다. 그때까지는 기본값 그대로(v1·custom)로 둔다 |
| 기본값 전환 | 후속 minor(1.10.0 후보)가 모든 소비자 채택을 확인한 뒤 `dump_format`·`manifest_version` 기본을 `directory`·2로 바꾼다. 그 변경은 CHANGELOG Breaking·Manager 채택 PR로 따로 낸다 |
| 계획 token | `ENGINE_VERSION` → `PLAN_TOKEN_VERSION`(값 `"2"`)과 구성 변경. 1.8.x 엔진이 낸 token으로는 실행할 수 없다. 배포 중 열린 복원 대화는 `PLAN_CHANGED`로 다시 계획한다 |

v1 artifact를 v2로 바꾸는 변환은 두지 않는다(덤프 bytes를 다시 쓰지 않으므로 이득이 없고, manifest를 다시 쓰면 SHA256SUMS·off-box 사본과 어긋난다). v1은 보존 정리로 자연히 빠진다.

**사본 묶음**: `db_backup.py`와 `db_restore_swap.py`는 상대 import로 묶여 있다. 소비자가 사본을 고정할 때(`templates/vendored/*.json`) 두 파일은 **같은 manifest·같은 디렉터리·같은 common commit**의 한 묶음이어야 하고, `tools/check_vendored_copies.py`가 한쪽만 있거나 디렉터리가 다르면 실패한다.

### 12.7 남은 결정(소유자)

소유자 결정과 미결은 §12.8 끝의 "결정 기록" 표에 모았다(초안 PR 본문에 있던 항목과 map 쪽 검토 메모를 옮겼다).

### 12.8 알려진 한계·후속

| 항목 | 한계 | 이유와 후속 |
|---|---|---|
| 고아 pg_dump(R1-2) | `docker exec`가 시간 초과로 끝나도 컨테이너 안 `pg_dump` 프로세스가 남아 partial에 계속 쓸 수 있다. 엔진은 partial을 지우지만 그 프로세스가 `--jobs` 연결을 쥔 채 남을 수 있다 | 덤프마다 고유 `application_name`(`ktdb:<backup_id8>`)을 주고 `pg_terminate_backend`로 정리하려면 `PgTools.dump_to`·`dump_directory_to` 시그니처가 바뀐다. 어댑터 계약 변경이라 이번에 하지 않는다. 지금은 §12.5의 partial 보호 기준(도구 timeout + 1시간)과 운영자 점검에 맡긴다 |
| 파일 수 상한(R1-6) | `MAX_DUMP_FILES`(50,000)를 넘는 덤프는 쓰지도 읽지도 않는다(`TOO_MANY_FILES`). 큰 객체(LO)가 많은 DB의 directory 출력은 객체마다 파일이라 이를 넘길 수 있다 | 큰 객체가 많으면 custom을 쓴다. 큰 객체 수를 미리 세는 점검과 파일 목록을 manifest 밖 sidecar로 빼는 형식은 후속 |
| `RENAME_NOREPLACE`(R1-13) | 공개는 `exists()` 확인 뒤 `rename`이다. 확인과 rename 사이 같은 이름을 만드는 경쟁은 역할 잠금(flock + advisory)이 막는다. 잠금 밖에서 `<root>`에 쓰는 도구에는 안전하지 않다 | `renameat2(RENAME_NOREPLACE)`는 표준 라이브러리 밖이라 쓰지 않는다. 역할 잠금 안에서만 안전하다고 명시 |
| `--jobs` 잠금 충돌(R1-13) | `pg_dump --jobs`는 worker가 `ACCESS SHARE` 잠금을 따로 얻으므로 동시 DDL(`ACCESS EXCLUSIVE`)이 있으면 dump가 실패할 수 있다(R2-9) | jobs=1 또는 custom으로 재시도하는 자동 폴백과 DDL 정지 안내는 후속. 지금은 `DUMP_FAILED`로 끝나며 호출자가 `jobs=1`로 다시 부른다 |
| `verify_backup`은 역할 잠금이 없다(R1-13) | 검증 도중 gc가 artifact를 지우면 `CHECKSUM_MISMATCH` 또는 파일 없음으로 보인다 | 읽기 전용 검사는 잠금을 쓰지 않는다. 결과를 신뢰하기 전에 같은 backup_id가 살아 있는지 다시 확인한다 |
| 부가 파일 인자 | `create_backup`에 `extra_files`가 없어 앱이 같은 artifact에 증거 JSONL 등을 함께 묶을 수 없다 | 후속. 지금은 별도 역할·별도 artifact로 둔다(§9 Map) |
| 활성 DB의 동시 DDL(R2-9) | 위 `--jobs` 항목과 같다 | 후속 |

**결정 기록**(draft PR #266 본문의 "남은 결정"과 map 쪽 세션 메모. 상태는 2026-12-18 기준)

| # | 결정 | 상태 |
|---|---|---|
| 1 | 기본 `jobs=4` | **결정**: directory를 켠 호출자만 쓰는 opt-in 값이다. 켜면 서버 연결을 최소 6개 쓴다(잠금 세션 1 + 리더 1 + worker 4 + 확인 질의). 역할별로 낮출지는 켜는 소비자가 정한다 |
| 2 | Manager 생성 형식 | **결정**: `prepare_output`·`adopt_output`을 공급하기 전까지 `dump_format="custom"`(§12.1) |
| 3 | 전환 순서 | **결정**: 읽는 쪽 먼저, 쓰기 기본값은 나중(§12.6) |
| 4 | role별 writer 목록 | 미결: 역할마다 누가 백업을 쓰는지(Manager 실행자·앱 실행자·gc 실행자) 목록이 있어야 "읽는 쪽·gc 실행자가 모두 1.9.x"를 확인할 수 있다. Manager 채택 PR이 작성한다 |
| 5 | 옛 리허설 코드 삭제 시점 | 미결: 소비자의 자체 복원 리허설 코드를 `drill_backup`으로 바꾸고 지울 시점. 엔진 drill이 채택 소비자에서 한 번 통과한 뒤로 하고, 각 채택 PR이 정한다 |
| 6 | `toc.dat`만으로 `pg_restore --list` 가능한가 | 미결(문서 근거만): `pg_restore --list`는 `toc.dat`의 목차만 읽고 데이터 파일(`NNNN.dat.*`)은 복원 때 연다는 것이 PostgreSQL 소스 구조(`pg_backup_directory.c`)와 문서 설명에서 읽히지만, PG18에서 실행해 확인하지 않았다. 확인되면 off-box 사본의 목차만 받아 TOC 검증하는 길이 열린다. 확인은 CI 시험(`test_db_restore_swap_pg.py`: directory 덤프에서 `toc.dat`만 복사한 디렉터리를 `list_toc`로 나열해 `toc_sha256`과 비교)으로 넘긴다 |
| 7 | 버전 번호 | 미결(릴리스 PR 몫): Python 1.9.0 · UI 1.7.0(minor)로 낼지. 이 PR은 버전을 올리지 않는다 |

### 12.9 리뷰 기록

초안(draft PR #266)을 서로 독립인 두 설계 리뷰 라운드(R1: 안전·운영·호환, R2: 계약·UI·시험)가 검토해 모두 "설계 변경 후 머지"로 결론 냈다. 핵심 형식(자기 일관성 검사, 경로순 content digest, lstat·`S_ISREG` 경로 검사, 모르는 판은 `unreadable`이고 지우지 않음, rename 한 번 공개, fsync 순서, UI 모델과 엔진 JSON의 일치)은 유지됐다. 소유자 결정(2026-12-18)으로 쓰기 기본값은 v1·custom으로 되돌리고 v2·directory는 opt-in으로 낸다(PR 제목: 읽기 지원 우선, 쓰기는 opt-in). 처분은 다음과 같다.

| finding | 처분 |
|---|---|
| R1-1·R2-2·R2-4 `adopt_output` 계약 | 반영: `prepare_output`·`adopt_output` 선택 hook 둘, 실패 경로의 adopt, 예외 감싸기, `needs_output_hooks`·오타 감지, `FORMAT_UNSUPPORTED` 선확인, 디렉터리 계약과 `dump_bytes`, Manager는 custom(§12.1·§12.4) |
| R1-2 고아 pg_dump | 보류(§12.8) |
| R1-3 gc 견고성·advisory·partial 기준 | 반영: 아티팩트별 실패 격리와 `delete_failed`, rmtree 검증, advisory 역할 잠금, 재귀 mtime·timeout 기준(§12.5). create_backup의 공개 전 잠금 세션 재확인(§12.1) |
| R1-4 `requires` | 반영(§12.2) |
| R1-5 계획 token | 반영: manifest.json sha256·경고 코드·`target.jobs` 결속, 계획 manifest 재사용(§12.4) |
| R1-6 파일 수 | 부분 반영: `MAX_DUMP_FILES` 상한과 `TOO_MANY_FILES`. 큰 객체 점검·sidecar 보류(§12.8) |
| R1-7·R2-8 복원 확인 fail-open | 반영: `dump.table_count`, 개수 불일치는 blocking, v1은 경고(§12.4). PG 시험은 CI 전용 |
| R1-8 정규식 `$` | 반영: `\Z`와 시험 |
| R1-9 예외 범위·`source` 형 | 반영(§12.2·§12.3) |
| R1-10 v1 호환 | 반영: owners·no_owner·source 형 검사를 v1에도. v1 `filename`은 1.8.1과 같이 `db.dump`만 받는다(더 엄격한 규칙을 그대로 두며 완화하지 않음). 1.8.1 엔진 원본으로 골든 시험 |
| R1-11·R2-7 `sha256` 의미 | 반영: `sha256_kind`(§12.4) |
| R1-12 감사 digest | 반영: `manifest_sha256`·`sums_sha256`, 인증하지 않음(§12.2) |
| R1-13 `RENAME_NOREPLACE`·jobs 재시도·verify 잠금 | 문서화(§12.8) |
| R2-5 UI 예약 필드·열 id | 반영: 열 id를 `dump_format`으로 바꿔(소비자 없음) 충돌 가능성을 줄이고, `schema_version`·`dump_format`·`file_count`가 예약 필드임을 Breaking에 적음. `T extends BackupHistoryRow` 타입 호환 시험 |
| R2-6 사본 묶음 | 반영: 두 파일을 한 묶음으로 검사(§12.6) |
| R2-9 동시 DDL | 문서화(§12.8) |
| R2-10 시험 | 반영: 1.8.1 골든·hook·`LocalPgTools` 하위 클래스·`ARTIFACT_MODE`·정렬 시험 |
| R2-11 `dump.filename`·상수 이름 | 반영: CHANGELOG에 `filename`→`path`, `ENGINE_VERSION`→`PLAN_TOKEN_VERSION` |
| 문서 오류(§12.1 fsync 순서, §12.6 경보·gc, §12.7 연결 수, §12.3 부가 파일) | 반영 |
