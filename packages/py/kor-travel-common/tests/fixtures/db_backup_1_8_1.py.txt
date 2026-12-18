# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""DB 백업 엔진 — manifest v1·백업·검증·보존 정리. 설계 `docs/architecture/backup-restore.md`.

표준 라이브러리만 쓴다. Manager가 `services/_common/`에 같은 bytes로 두고 쓸 수 있어야 하므로
`kortravelcommon`의 다른 모듈을 import하지 않는다(시험이 import 목록을 검사한다).

DB 하나 = 백업 하나. artifact 배치:

    <root>/<role>/<backup_id>/{db.dump, manifest.json, SHA256SUMS}

도구는 `PgTools`가 실행한다. 기본 `LocalPgTools`는 로컬 `pg_dump`·`pg_restore`·`psql`을 argv로
실행하고(shell 없음) 비밀번호는 `PGPASSFILE`·`PGSERVICEFILE`로만 받는다.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import zlib
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Protocol

__all__ = [
    "ADVISORY_CLASS_INSTANCE",
    "ADVISORY_CLASS_ROLE",
    "MANIFEST_KIND",
    "BackupError",
    "ArtifactModes",
    "BackupRecord",
    "DatabaseInfo",
    "Finding",
    "GcResult",
    "LocalPgTools",
    "Manifest",
    "PgSession",
    "PgTools",
    "RetentionPolicy",
    "TrustPolicy",
    "VerifyResult",
    "check_trust",
    "create_backup",
    "estimate_backup_bytes",
    "gc_backups",
    "list_backups",
    "load_manifest",
    "read_database_info",
    "redact",
    "role_advisory_key",
    "role_lock",
    "toc_digest",
    "verify_backup",
]

MANIFEST_KIND = "kor-travel-db-backup"
SCHEMA_VERSION = 1
DUMP_NAME = "db.dump"
MANIFEST_NAME = "manifest.json"
SUMS_NAME = "SHA256SUMS"
ADVISORY_CLASS_ROLE = 0x6B746462  # 'ktdb'
ADVISORY_CLASS_INSTANCE = 0x6B746469  # 'ktdi'
GIB = 1024**3

_IDENT = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
_ROLE = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_BACKUP_ID = re.compile(r"^[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}$")
_LABEL_KEY = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
_RETENTION = ("default", "scheduled", "pinned")
_COMPRESSION = re.compile(r"^(zstd|gzip|lz4):[0-9]{1,2}$|^none$")


class BackupError(Exception):
    """제한된 코드와 가린 한 줄 메시지를 가진 실패."""

    def __init__(self, code: str, message: str = "") -> None:
        # str(exc)·traceback에도 가린 문장만 남긴다(도구 stderr 원문 금지).
        self.code = code
        self.message = redact(message)
        super().__init__(f"{code}: {self.message}" if self.message else code)


def _ident(value: str, what: str) -> str:
    if not isinstance(value, str) or not _IDENT.match(value) or len(value.encode()) > 63:
        raise BackupError("NAME_INVALID", f"{what} 이름 형식이 올바르지 않습니다")
    return value


def _role(value: str) -> str:
    if not isinstance(value, str) or not _ROLE.match(value):
        raise BackupError("NAME_INVALID", "역할 이름 형식이 올바르지 않습니다")
    return value


def quote_ident(value: str) -> str:
    """검증한 식별자만 큰따옴표로 감싼다."""
    return '"' + _ident(value, "식별자") + '"'


_REDACTIONS = (
    (re.compile(r"postgres(?:ql)?(?:\+\w+)?://[^\s'\"]+"), "postgresql://[REDACTED]"),
    (re.compile(r"(password\s*=\s*)\S+", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"/(?:home|root|Users)/[^/\s]+"), "/~"),
)


def redact(text: str, limit: int = 200) -> str:
    """연결 문자열·비밀번호·홈 디렉터리를 가린 첫 줄(`limit`자)."""
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    for pattern, replacement in _REDACTIONS:
        line = pattern.sub(replacement, line)
    return line[:limit]


@dataclass(frozen=True)
class Finding:
    code: str
    blocking: bool
    message: str = ""

    def to_json(self) -> dict[str, Any]:
        return {"code": self.code, "blocking": self.blocking, "message": self.message}


# --- 도구 어댑터 ---------------------------------------------------------------------------


class PgSession(Protocol):
    def query(self, script: str) -> list[list[str]]:
        ...

    def close(self) -> None:
        ...


class PgTools(Protocol):
    """도구 실행 어댑터(설계 §3.1). 반환 행은 `psql -At`의 열 목록이다."""

    def dump_to(self, database: str, host_path: Path, *, compression: str,
                no_owner: bool) -> None: ...

    def list_toc(self, host_path: Path) -> str: ...

    def restore_from(self, host_path: Path, database: str, *, jobs: int,
                     application_name: str) -> None: ...

    def restore_copy_bytes(self, host_path: Path) -> int: ...

    def sql(self, database: str, script: str, *, variables: Mapping[str, str] | None = None,
            single_transaction: bool = False,
            application_name: str = "ktdb") -> list[list[str]]: ...

    def session(self, database: str, *, application_name: str) -> PgSession: ...

    def free_bytes(self, kind: Literal["backup", "data", "wal"]) -> int | None: ...

    def tool_majors(self) -> dict[str, int]: ...


_SEP = "\x1f"
_ALLOWED_ENV = ("PGHOST", "PGPORT", "PGUSER", "PGPASSFILE", "PGSERVICEFILE", "PGSERVICE",
                "PGSSLMODE", "PGCONNECT_TIMEOUT", "PATH", "HOME")


def _tool_failure(code: str, completed: subprocess.CompletedProcess[bytes]) -> BackupError:
    # stderr에 COPY 행이 섞일 수 있어 첫 줄만, 가린 뒤 남긴다.
    return BackupError(code, completed.stderr.decode(errors="replace"))


def _parse_rows(output: str) -> list[list[str]]:
    return [line.split(_SEP) for line in output.splitlines() if line != ""]


def _psql_variables(variables: Mapping[str, str] | None) -> list[str]:
    argv: list[str] = []
    for key, value in (variables or {}).items():
        if not re.fullmatch(r"[a-z_][a-z0-9_]{0,30}", key):
            raise BackupError("NAME_INVALID", "psql 변수 이름 형식이 올바르지 않습니다")
        if "\n" in value or "\x00" in value:
            raise BackupError("NAME_INVALID", "psql 변수 값에 줄바꿈을 넣을 수 없습니다")
        argv += ["-v", f"{key}={value}"]
    return argv


class _LocalSession:
    """실행 동안 열어 두는 psql 세션. 스크립트마다 끝 표시를 출력해 결과를 나눈다."""

    def __init__(self, argv: list[str], env: dict[str, str]) -> None:
        # stderr는 읽지 않으므로 버린다(채워진 pipe로 세션이 멈추지 않게). 실패는 LOCK_LOST로 본다.
        self._proc = subprocess.Popen(  # noqa: S603 - argv 목록, shell 없음
            argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=env, text=True, bufsize=1,
        )
        self._n = 0

    def query(self, script: str) -> list[list[str]]:
        if self._proc.poll() is not None or self._proc.stdin is None or self._proc.stdout is None:
            raise BackupError("LOCK_LOST", "잠금 세션이 끝났습니다")
        self._n += 1
        marker = f"__ktdb_end_{self._n}_{secrets.token_hex(4)}__"
        self._proc.stdin.write(f"{script.rstrip().rstrip(';')};\n\\echo {marker}\n")
        self._proc.stdin.flush()
        lines: list[str] = []
        while True:
            line = self._proc.stdout.readline()
            if line == "":
                raise BackupError("LOCK_LOST", "잠금 세션이 끝났습니다")
            if line.rstrip("\n") == marker:
                break
            lines.append(line.rstrip("\n"))
        return _parse_rows("\n".join(lines))

    def close(self) -> None:
        if self._proc.poll() is None:
            try:
                if self._proc.stdin is not None:
                    self._proc.stdin.close()
                self._proc.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                self._proc.kill()
                self._proc.wait()


def _conninfo(database: str, application_name: str) -> str:
    """`--dbname` 연결 문자열. 실행 표시(application_name)를 환경이 아니라 argv로 넘겨
    `docker exec` 같은 argv 접두사로 감싸도 유지된다. 두 값은 검증된 식별자·실행 표시다."""
    _ident(database, "DB")
    if not re.fullmatch(r"ktdb(?::[0-9A-Za-z-]{1,40})?", application_name):
        raise BackupError("NAME_INVALID", "application_name 형식이 올바르지 않습니다")
    return f"dbname={database} application_name={application_name}"


@dataclass
class LocalPgTools:
    """PostgreSQL 도구 실행. 연결은 `PGHOST`·`PGPORT`·`PGUSER`·`PGPASSFILE` 등 환경으로 준다.

    - `PGPASSWORD`는 이 도구 설정으로 받지 않고 프로세스 환경에 있어도 자식에게 넘기지 않는다.
    - `argv_prefix`를 주면 모든 도구를 그 접두사로 감싼다(예 Manager
      `["docker", "exec", "-i", "--user", "postgres", "<컨테이너>"]`).
      덤프는 stdout, TOC는 stdin으로 주고받으므로 그대로 동작한다. `restore_from`은
      도구가 파일을 직접 읽어야 하므로(`--jobs`)
      `container_path()`·`restore_copy_bytes()`를 하위 클래스가 바꾼다.
    """

    bin_dir: Path | None = None
    env: Mapping[str, str] = field(default_factory=dict)
    backup_dir: Path | None = None
    data_dir: Path | None = None
    wal_dir: Path | None = None
    timeout: float = 6 * 3600
    argv_prefix: Sequence[str] = ()

    def __post_init__(self) -> None:
        if "PGPASSWORD" in self.env:
            raise BackupError("INSECURE_PASSWORD", "PGPASSWORD 대신 PGPASSFILE을 쓰세요")

    def _bin(self, name: str) -> list[str]:
        return [*self.argv_prefix, str(self.bin_dir / name) if self.bin_dir else name]

    def _env(self) -> dict[str, str]:
        base = {key: os.environ[key] for key in _ALLOWED_ENV if key in os.environ}
        base.update({k: v for k, v in self.env.items() if k in _ALLOWED_ENV})
        base["LC_ALL"] = "C"
        return base

    def container_path(self, host_path: Path) -> str:
        """도구가 읽을 경로. 로컬 실행은 호스트 경로 그대로."""
        return str(host_path)

    def _run(self, argv: list[str], code: str, *, stdout: Any = subprocess.PIPE,
             stdin: Any = None) -> subprocess.CompletedProcess[bytes]:
        try:
            completed = subprocess.run(  # noqa: S603 - argv 목록, shell 없음
                argv, stdout=stdout, stdin=stdin, stderr=subprocess.PIPE, env=self._env(),
                timeout=self.timeout, check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BackupError(code, "도구 실행 시간이 초과됐습니다") from exc
        except OSError as exc:
            raise BackupError(code, type(exc).__name__) from exc
        if completed.returncode != 0:
            raise _tool_failure(code, completed)
        return completed

    def dump_to(self, database: str, host_path: Path, *, compression: str,
                no_owner: bool) -> None:
        argv = [*self._bin("pg_dump"), "--format=custom", f"--compress={compression}",
                "--no-sync", "--dbname", _conninfo(database, "ktdb")]
        if no_owner:
            argv += ["--no-owner", "--no-privileges"]
        fd = os.open(host_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as handle:
            self._run(argv, "DUMP_FAILED", stdout=handle)
            handle.flush()
            os.fsync(handle.fileno())

    def list_toc(self, host_path: Path) -> str:
        with host_path.open("rb") as handle:
            return self._run([*self._bin("pg_restore"), "--list"], "TOC_UNREADABLE",
                             stdin=handle).stdout.decode()

    def restore_from(self, host_path: Path, database: str, *, jobs: int,
                     application_name: str) -> None:
        self._run([*self._bin("pg_restore"), "--exit-on-error", f"--jobs={jobs}",
                   "--dbname", _conninfo(database, application_name),
                   self.container_path(host_path)], "RESTORE_FAILED")

    def restore_copy_bytes(self, host_path: Path) -> int:
        return 0

    def _psql_argv(self, database: str, variables: Mapping[str, str] | None,
                   application_name: str) -> list[str]:
        return [*self._bin("psql"), "-X", "--no-psqlrc", "-v", "ON_ERROR_STOP=1", "-q", "-At",
                "-F", _SEP, "--dbname", _conninfo(database, application_name),
                *_psql_variables(variables)]

    def sql(self, database: str, script: str, *, variables: Mapping[str, str] | None = None,
            single_transaction: bool = False,
            application_name: str = "ktdb") -> list[list[str]]:
        argv = self._psql_argv(database, variables, application_name)
        if single_transaction:
            argv.append("--single-transaction")
        try:
            completed = subprocess.run(  # noqa: S603
                argv, input=script.encode(), capture_output=True,
                env=self._env(), timeout=self.timeout, check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BackupError("SQL_FAILED", "SQL 실행 시간이 초과됐습니다") from exc
        except OSError as exc:
            raise BackupError("TOOL_MISSING", type(exc).__name__) from exc
        if completed.returncode != 0:
            raise _tool_failure("SQL_FAILED", completed)
        return _parse_rows(completed.stdout.decode())

    def session(self, database: str, *, application_name: str) -> PgSession:
        return _LocalSession(self._psql_argv(database, None, application_name), self._env())

    def free_bytes(self, kind: Literal["backup", "data", "wal"]) -> int | None:
        path = {"backup": self.backup_dir, "data": self.data_dir,
                "wal": self.wal_dir or self.data_dir}[kind]
        return shutil.disk_usage(path).free if path is not None else None

    def tool_majors(self) -> dict[str, int]:
        majors = {}
        for name in ("pg_dump", "pg_restore", "psql"):
            out = self._run([*self._bin(name), "--version"], "TOOL_MISSING").stdout.decode()
            match = re.search(r"\s(\d+)(?:\.\d+)?", out)
            if not match:
                raise BackupError("TOOL_MISSING", f"{name} 버전을 읽지 못했습니다")
            majors[name] = int(match.group(1))
        return majors


# --- 카탈로그 정보 -------------------------------------------------------------------------


@dataclass(frozen=True)
class DatabaseInfo:
    name: str
    oid: int
    owner: str
    encoding: str
    locale_provider: str
    collate: str
    ctype: str
    locale: str | None
    icu_rules: str | None
    tablespace: str
    allow_connections: bool
    is_template: bool
    size_bytes: int
    server_version: str
    server_version_num: int
    system_identifier: str | None
    postgis_version: str | None = None

    @property
    def locale_tuple(self) -> tuple[Any, ...]:
        return (self.encoding, self.locale_provider, self.collate, self.ctype, self.locale,
                self.icu_rules, self.tablespace)


_PROVIDERS = {"c": "libc", "i": "icu", "b": "builtin"}

_DB_INFO_SQL = """SELECT d.oid, d.datname, pg_catalog.pg_get_userbyid(d.datdba),
  pg_catalog.pg_encoding_to_char(d.encoding), d.datlocprovider, d.datcollate, d.datctype,
  COALESCE(d.datlocale, E'\\\\N'), COALESCE(d.daticurules, E'\\\\N'), t.spcname,
  d.datallowconn, d.datistemplate, pg_catalog.pg_database_size(d.oid),
  current_setting('server_version'), current_setting('server_version_num'),
  COALESCE((SELECT system_identifier::text FROM pg_catalog.pg_control_system()), E'\\\\N')
FROM pg_catalog.pg_database d JOIN pg_catalog.pg_tablespace t ON t.oid = d.dattablespace
WHERE d.datname = :'db'"""


def _opt(value: str) -> str | None:
    return None if value == "\\N" else value


def read_database_info(tools: PgTools, database: str, *,
                       maintenance_db: str = "postgres") -> DatabaseInfo | None:
    rows = tools.sql(maintenance_db, _DB_INFO_SQL, variables={"db": _ident(database, "DB")})
    if not rows:
        return None
    r = rows[0]
    postgis = None
    if r[10] == "t":
        found = tools.sql(database, "SELECT extversion FROM pg_catalog.pg_extension "
                                    "WHERE extname = 'postgis'")
        postgis = found[0][0] if found else None
    return DatabaseInfo(
        name=r[1], oid=int(r[0]), owner=r[2], encoding=r[3],
        locale_provider=_PROVIDERS.get(r[4], r[4]), collate=r[5], ctype=r[6],
        locale=_opt(r[7]), icu_rules=_opt(r[8]), tablespace=r[9],
        allow_connections=r[10] == "t", is_template=r[11] == "t", size_bytes=int(r[12]),
        server_version=r[13], server_version_num=int(r[14]), system_identifier=_opt(r[15]),
        postgis_version=postgis,
    )


# --- manifest ------------------------------------------------------------------------------

_TOC_LINE = re.compile(r"^(\d+);\s+\d+\s+\d+\s+(.*)$")


def toc_digest(listing: str) -> tuple[str, int, list[str]]:
    """`pg_restore --list` 항목 줄을 정규화한 sha256, 항목 수, 소유자 집합.

    머리말 주석(`;`)과 tableoid·oid는 뺀다. 남는 필드(dumpId·종류·스키마·이름·소유자)는
    같은 도구 major에서 같은 덤프를 다시 나열해도 같다.
    """
    digest = hashlib.sha256()
    owners: set[str] = set()
    entries = 0
    for raw in listing.splitlines():
        line = raw.rstrip("\r\n")
        match = _TOC_LINE.match(line.lstrip())
        if not match:
            continue
        entries += 1
        fields = match.group(2).split()
        digest.update(f"{match.group(1)}\t{' '.join(fields)}\n".encode())
        # 소유자가 없는 항목(EXTENSION·그 COMMENT 등)은 줄이 공백으로 끝난다. 그때 마지막
        # 토큰은 이름이므로 소유자로 세지 않는다.
        if fields and not line.endswith(" ") and _IDENT.match(fields[-1]):
            owners.add(fields[-1])
    return digest.hexdigest(), entries, sorted(owners)


@dataclass(frozen=True)
class Manifest:
    backup_id: str
    role: str
    created_at: str
    duration_ms: int
    database: dict[str, Any]
    source: dict[str, Any]
    schema_revision: str | None
    dump: dict[str, Any]
    retention: str = "default"
    labels: dict[str, str] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return {
            "kind": MANIFEST_KIND, "schema_version": SCHEMA_VERSION,
            "backup_id": self.backup_id, "role": self.role, "created_at": self.created_at,
            "duration_ms": self.duration_ms, "database": self.database, "source": self.source,
            "schema_revision": self.schema_revision, "dump": self.dump,
            "retention": self.retention, "labels": self.labels,
        }

    @classmethod
    def from_json(cls, data: Any) -> Manifest:
        """v1 필수 키를 검증한다. v1 안에서 모르는 키는 무시한다."""
        try:
            if data.get("kind") != MANIFEST_KIND or data.get("schema_version") != SCHEMA_VERSION:
                raise BackupError("MANIFEST_UNSUPPORTED")
            dump, database, source = data["dump"], data["database"], data["source"]
            if not (_BACKUP_ID.match(data["backup_id"]) and _ROLE.match(data["role"])):
                raise BackupError("MANIFEST_INVALID", "식별자")
            if not (_SHA.match(dump["sha256"]) and _SHA.match(dump["toc_sha256"])):
                raise BackupError("MANIFEST_INVALID", "sha256")
            if dump["filename"] != DUMP_NAME or dump["format"] != "custom":
                raise BackupError("MANIFEST_INVALID", "덤프 형식")
            for key in ("size_bytes", "toc_entries", "pg_dump_major", "pg_restore_major"):
                if type(dump[key]) is not int or dump[key] < 0:
                    raise BackupError("MANIFEST_INVALID", key)
            for key in ("name", "owner", "encoding", "locale_provider", "collate", "ctype",
                        "tablespace", "server_version"):
                if not isinstance(database[key], str):
                    raise BackupError("MANIFEST_INVALID", key)
            for key in ("oid", "size_bytes", "server_version_num"):
                if type(database[key]) is not int:
                    raise BackupError("MANIFEST_INVALID", key)
            datetime.strptime(data["created_at"], "%Y-%m-%dT%H:%M:%SZ")
            retention = data.get("retention", "default")
            if retention not in _RETENTION:
                raise BackupError("MANIFEST_INVALID", "retention")
            labels = data.get("labels") or {}
            _check_labels(labels)
            revision = data.get("schema_revision")
            if revision is not None and not isinstance(revision, str):
                raise BackupError("MANIFEST_INVALID", "schema_revision")
            return cls(
                backup_id=data["backup_id"], role=data["role"], created_at=data["created_at"],
                duration_ms=int(data.get("duration_ms", 0)), database=dict(database),
                source=dict(source), schema_revision=revision, dump=dict(dump),
                retention=retention, labels=dict(labels),
            )
        except BackupError:
            raise
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise BackupError("MANIFEST_INVALID", type(exc).__name__) from exc


def _check_labels(labels: Any) -> None:
    if not isinstance(labels, dict) or len(labels) > 32:
        raise BackupError("MANIFEST_INVALID", "labels")
    for key, value in labels.items():
        if not (isinstance(key, str) and _LABEL_KEY.match(key)):
            raise BackupError("MANIFEST_INVALID", "labels 키")
        if not isinstance(value, str) or len(value) > 200:
            raise BackupError("MANIFEST_INVALID", "labels 값")


# --- 경로·신뢰 -----------------------------------------------------------------------------


def _artifact_dir(root: Path, role: str, backup_id: str) -> Path:
    _role(role)
    if not _BACKUP_ID.match(backup_id):
        raise BackupError("NAME_INVALID", "backup_id 형식이 올바르지 않습니다")
    return root / role / backup_id


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class TrustPolicy:
    """복원해도 되는 artifact의 소유자와 group(설계 §4.1).

    소유자 ∈ `trusted_uids`, other 쓰기 없음, symlink 없음, 파일 group 쓰기 없음. 디렉터리
    group 쓰기는 group이 `trusted_gid`일 때만 허용한다(Manager 공유 그룹 배치).
    """

    trusted_uids: frozenset[int]
    trusted_gid: int | None = None

    @classmethod
    def current_user(cls) -> TrustPolicy:
        return cls(frozenset({os.getuid()}) if hasattr(os, "getuid") else frozenset())


def check_trust(root: Path, role: str, backup_id: str, policy: TrustPolicy) -> list[str]:
    """신뢰 위반 사유 목록(비면 신뢰). 경로마다 lstat로 symlink를 막는다."""
    problems: list[str] = []
    artifact = _artifact_dir(root, role, backup_id)
    paths = [root, root / role, artifact]
    if artifact.is_dir() and not artifact.is_symlink():
        paths += sorted(artifact.iterdir())
    for path in paths:
        try:
            st = path.lstat()
        except OSError:
            problems.append(f"{path.name}: 없음")
            continue
        if stat.S_ISLNK(st.st_mode):
            problems.append(f"{path.name}: symlink")
            continue
        if st.st_uid not in policy.trusted_uids:
            problems.append(f"{path.name}: 신뢰하지 않는 소유자")
        if st.st_mode & stat.S_IWOTH:
            problems.append(f"{path.name}: other 쓰기 권한")
        if st.st_mode & stat.S_IWGRP:
            directory = stat.S_ISDIR(st.st_mode)
            if not directory or policy.trusted_gid is None or st.st_gid != policy.trusted_gid:
                problems.append(f"{path.name}: group 쓰기 권한")
    return problems


# --- 잠금 ----------------------------------------------------------------------------------


def role_advisory_key(role: str) -> tuple[int, int]:
    return ADVISORY_CLASS_ROLE, zlib.crc32(_role(role).encode()) & 0x7FFFFFFF


@dataclass(frozen=True)
class ArtifactModes:
    """디렉터리·파일·잠금 파일 권한. 기본은 실행 uid 전용.

    Manager 공유 그룹 배치는 `ArtifactModes(0o2770, 0o640, 0o660)`처럼 준다. 파일에 group 쓰기를
    주면 신뢰 검사(`check_trust`)가 막는다.
    """

    dir_mode: int = 0o700
    file_mode: int = 0o600
    lock_mode: int = 0o600

    def __post_init__(self) -> None:
        if self.file_mode & 0o022 or self.dir_mode & 0o002 or self.lock_mode & 0o002:
            raise BackupError("NAME_INVALID",
                              "artifact 권한에 other 쓰기·파일 group 쓰기를 줄 수 없습니다")


DEFAULT_MODES = ArtifactModes()


def _mkdir(path: Path, modes: ArtifactModes, *, exist_ok: bool = False) -> None:
    existed = path.is_dir()
    path.mkdir(mode=0o700, parents=True, exist_ok=exist_ok)
    if not existed:
        os.chmod(path, modes.dir_mode)  # umask와 무관하게 정한 권한(setgid 포함)


@contextmanager
def role_lock(root: Path, role: str, modes: ArtifactModes = DEFAULT_MODES) -> Iterator[None]:
    """같은 호스트·같은 mount의 역할 잠금(`fcntl.flock`). 잡지 못하면 즉시 `ROLE_BUSY`."""
    import fcntl

    directory = root / _role(role)
    _mkdir(directory, modes, exist_ok=True)
    path = directory / ".lock"
    try:
        fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0),
                     modes.lock_mode)
    except OSError as exc:
        raise BackupError("LOCK_UNAVAILABLE", "역할 잠금 파일을 열지 못했습니다") from exc
    try:
        if os.fstat(fd).st_uid == os.getuid():
            os.fchmod(fd, modes.lock_mode)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BackupError("ROLE_BUSY", "같은 역할의 다른 작업이 진행 중입니다") from exc
        yield
    finally:
        os.close(fd)


@contextmanager
def _role_advisory(tools: PgTools, role: str, maintenance_db: str) -> Iterator[None]:
    """다른 호스트·mount의 같은 역할 작업과도 겹치지 않게 advisory 역할 잠금을 함께 쥔다."""
    cls, key = role_advisory_key(role)
    session = tools.session(maintenance_db, application_name="ktdb")
    try:
        rows = session.query(f"SELECT pg_try_advisory_lock({cls}, {key})")
        if not rows or rows[0][0] != "t":
            raise BackupError("ROLE_BUSY", "같은 역할의 다른 작업이 진행 중입니다")
        yield
    finally:
        session.close()


# --- 기록 ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class BackupRecord:
    role: str
    backup_id: str
    state: Literal["available", "unreadable"]
    manifest: Manifest | None = None
    reason: str | None = None

    @property
    def pinned(self) -> bool:
        return self.manifest is not None and self.manifest.retention == "pinned"

    def to_json(self) -> dict[str, Any]:
        m = self.manifest
        return {
            "role": self.role, "backup_id": self.backup_id, "state": self.state,
            "reason": self.reason, "pinned": self.pinned,
            "created_at": m.created_at if m else None,
            "database": m.database.get("name") if m else None,
            "size_bytes": m.dump.get("size_bytes") if m else None,
            "sha256": m.dump.get("sha256") if m else None,
            "schema_revision": m.schema_revision if m else None,
            "server_version": m.database.get("server_version") if m else None,
            "source_instance": m.source.get("instance") if m else None,
            "retention": m.retention if m else None,
            "labels": m.labels if m else {},
        }


def load_manifest(root: Path, role: str, backup_id: str) -> Manifest:
    path = _artifact_dir(root, role, backup_id) / MANIFEST_NAME
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BackupError("MANIFEST_INVALID", type(exc).__name__) from exc
    manifest = Manifest.from_json(data)
    if manifest.role != role or manifest.backup_id != backup_id:
        raise BackupError("MANIFEST_INVALID", "디렉터리와 manifest가 다릅니다")
    return manifest


def list_backups(root: Path, role: str | None = None) -> list[BackupRecord]:
    """최신순. 깨진 artifact는 목록을 실패시키지 않고 `unreadable`로 보인다."""
    roles = [_role(role)] if role else sorted(
        p.name for p in root.iterdir() if p.is_dir() and _ROLE.match(p.name)
    ) if root.is_dir() else []
    records = []
    for name in roles:
        directory = root / name
        if not directory.is_dir():
            continue
        for entry in directory.iterdir():
            if not _BACKUP_ID.match(entry.name) or entry.is_symlink():
                continue
            try:
                records.append(BackupRecord(name, entry.name, "available",
                                            load_manifest(root, name, entry.name)))
            except BackupError as exc:
                records.append(BackupRecord(name, entry.name, "unreadable", reason=exc.code))
    records.sort(key=lambda r: r.backup_id, reverse=True)
    return records


# --- 공간 ----------------------------------------------------------------------------------


def _margin(free: int | None) -> int:
    return max(2 * GIB, int((free or 0) * 0.02))


def estimate_backup_bytes(records: Sequence[BackupRecord], role: str, system_identifier: str
                          | None, db_size: int) -> int:
    """직전 같은 instance 덤프를 DB 크기 증가율로 늘린 값. 첫 백업이면 DB 크기의 절반."""
    for record in records:
        m = record.manifest
        if (record.role == role and m is not None
                and m.source.get("system_identifier") == system_identifier):
            previous_db = max(int(m.database.get("size_bytes") or 1), 1)
            return int(m.dump["size_bytes"] * max(db_size / previous_db, 1.0))
    return db_size // 2


# --- 백업 ----------------------------------------------------------------------------------


def _write_file(path: Path, data: bytes, mode: int = 0o600) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.fchmod(fd, mode)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _fsync_dir(path: Path) -> None:
    if os.name != "posix":
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _now_utc() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def new_backup_id(now: datetime | None = None) -> str:
    stamp = (now or _now_utc()).astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{secrets.token_hex(4)}"


def create_backup(
    tools: PgTools,
    root: Path,
    role: str,
    database: str,
    *,
    instance: str,
    schema_revision: str | None = None,
    labels: Mapping[str, str] | None = None,
    retention: str = "default",
    no_owner: bool = False,
    compression: str = "zstd:3",
    maintenance_db: str = "postgres",
    modes: ArtifactModes = DEFAULT_MODES,
) -> Manifest:
    """DB 하나를 백업한다(설계 §4.3). 실패하면 `.partial`을 지우고 `BackupError`."""
    _role(role)
    _ident(database, "DB")
    if retention not in _RETENTION or not _COMPRESSION.match(compression):
        raise BackupError("NAME_INVALID", "retention 또는 compression 값이 올바르지 않습니다")
    _check_labels(dict(labels or {}))
    started = datetime.now(UTC)
    with role_lock(root, role, modes), _role_advisory(tools, role, maintenance_db):
        majors = tools.tool_majors()
        info = read_database_info(tools, database, maintenance_db=maintenance_db)
        if info is None:
            raise BackupError("TARGET_MISSING", "DB가 없습니다")
        server_major = info.server_version_num // 10000
        if min(majors["pg_dump"], majors["pg_restore"]) < server_major:
            raise BackupError("CLIENT_TOO_OLD", "도구 major가 서버보다 낮습니다")
        expected = estimate_backup_bytes(list_backups(root, role), role,
                                         info.system_identifier, info.size_bytes)
        free = tools.free_bytes("backup")
        if free is not None and free < int(expected * 1.3) + _margin(free):
            raise BackupError("INSUFFICIENT_SPACE", "백업 디렉터리 공간이 부족합니다")
        backup_id = new_backup_id()
        partial = root / role / f".{backup_id}.partial"
        _mkdir(partial, modes)
        try:
            dump = partial / DUMP_NAME
            used = compression
            try:
                tools.dump_to(database, dump, compression=compression, no_owner=no_owner)
            except BackupError as exc:
                if not compression.startswith("zstd") or "zstd" not in exc.message.lower():
                    raise
                dump.unlink(missing_ok=True)
                used = "gzip:6"
                tools.dump_to(database, dump, compression=used, no_owner=no_owner)
            os.chmod(dump, modes.file_mode)
            after = read_database_info(tools, database, maintenance_db=maintenance_db)
            if after is None or (after.oid, after.system_identifier) != (
                info.oid, info.system_identifier
            ):
                raise BackupError("SOURCE_CHANGED", "덤프 중 원본 DB가 바뀌었습니다")
            toc_sha, toc_entries, owners = toc_digest(tools.list_toc(dump))
            if toc_entries == 0:
                raise BackupError("TOC_UNREADABLE", "TOC가 비었습니다")
            manifest = Manifest(
                backup_id=backup_id, role=role,
                created_at=started.strftime("%Y-%m-%dT%H:%M:%SZ"),
                duration_ms=int((datetime.now(UTC) - started).total_seconds() * 1000),
                database={
                    "name": info.name, "oid": info.oid, "owner": info.owner,
                    "server_version": info.server_version,
                    "server_version_num": info.server_version_num,
                    "postgis_version": info.postgis_version, "size_bytes": info.size_bytes,
                    "encoding": info.encoding, "locale_provider": info.locale_provider,
                    "collate": info.collate, "ctype": info.ctype, "locale": info.locale,
                    "icu_rules": info.icu_rules, "tablespace": info.tablespace,
                },
                source={"instance": instance, "system_identifier": info.system_identifier},
                schema_revision=schema_revision,
                dump={
                    "format": "custom", "compression": used, "filename": DUMP_NAME,
                    "size_bytes": dump.stat().st_size, "sha256": _sha256_file(dump),
                    "toc_sha256": toc_sha, "toc_entries": toc_entries, "owners": owners,
                    "pg_dump_major": majors["pg_dump"],
                    "pg_restore_major": majors["pg_restore"], "no_owner": no_owner,
                },
                retention=retention, labels=dict(labels or {}),
            )
            body = json.dumps(manifest.to_json(), ensure_ascii=False, indent=2, sort_keys=True)
            _write_file(partial / MANIFEST_NAME, body.encode() + b"\n", modes.file_mode)
            sums = "".join(
                f"{_sha256_file(partial / name)}  {name}\n"
                for name in sorted(p.name for p in partial.iterdir())
            )
            _write_file(partial / SUMS_NAME, sums.encode(), modes.file_mode)
            _fsync_dir(partial)
            final = _artifact_dir(root, role, backup_id)
            os.rename(partial, final)
            _fsync_dir(final.parent)
            return manifest
        except BaseException:
            shutil.rmtree(partial, ignore_errors=True)
            raise


# --- 검증 ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    level: str
    findings: tuple[Finding, ...]
    trusted: bool | None = None

    def to_json(self) -> dict[str, Any]:
        return {"ok": self.ok, "level": self.level, "trusted": self.trusted,
                "findings": [f.to_json() for f in self.findings]}


def _read_sums(path: Path) -> dict[str, str]:
    sums = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        if not _SHA.match(digest) or "/" in name or name in ("", ".", ".."):
            raise BackupError("CHECKSUM_MISMATCH", "SHA256SUMS 형식")
        sums[name] = digest
    return sums


def verify_backup(
    tools: PgTools | None,
    root: Path,
    role: str,
    backup_id: str,
    *,
    level: Literal["quick", "toc"] = "quick",
    trust: TrustPolicy | None = None,
    block_untrusted: bool = False,
) -> VerifyResult:
    """quick·toc 검증(설계 §4.4). 예외를 던지지 않는다. drill은 `db_restore_swap.drill_backup`."""
    findings: list[Finding] = []
    trusted: bool | None = None
    try:
        artifact = _artifact_dir(root, role, backup_id)
        if trust is not None:
            problems = check_trust(root, role, backup_id, trust)
            trusted = not problems
            if problems:
                findings.append(Finding("UNTRUSTED_ARTIFACT", block_untrusted,
                                        redact("; ".join(problems))))
        manifest = load_manifest(root, role, backup_id)
        sums = _read_sums(artifact / SUMS_NAME)
        present = {p.name for p in artifact.iterdir()} - {SUMS_NAME}
        if set(sums) != present:
            findings.append(Finding("CHECKSUM_MISMATCH", True, "SHA256SUMS 파일 목록이 다릅니다"))
        for name, digest in sorted(sums.items()):
            path = artifact / name
            if path.is_symlink() or not path.is_file() or _sha256_file(path) != digest:
                findings.append(Finding("CHECKSUM_MISMATCH", True, f"{name} sha256이 다릅니다"))
        dump = artifact / DUMP_NAME
        if (sums.get(DUMP_NAME) != manifest.dump["sha256"]
                or not dump.is_file() or dump.stat().st_size != manifest.dump["size_bytes"]):
            findings.append(Finding("CHECKSUM_MISMATCH", True, "manifest와 덤프가 다릅니다"))
        if level == "toc" and not any(f.blocking for f in findings):
            if tools is None:
                raise BackupError("TOOL_MISSING", "toc 검증에는 PgTools가 필요합니다")
            major = tools.tool_majors()["pg_restore"]
            if major != manifest.dump["pg_restore_major"]:
                findings.append(Finding("TOC_TOOL_CHANGED", False,
                                        "pg_restore major가 달라 TOC를 비교하지 않았습니다"))
            elif toc_digest(tools.list_toc(dump))[0] != manifest.dump["toc_sha256"]:
                findings.append(Finding("TOC_MISMATCH", True, "TOC가 manifest와 다릅니다"))
    except BackupError as exc:
        findings.append(Finding(exc.code, True, exc.message))
    except (OSError, ValueError) as exc:
        findings.append(Finding("MANIFEST_INVALID", True, type(exc).__name__))
    return VerifyResult(not any(f.blocking for f in findings), level, tuple(findings), trusted)


# --- 보존 정리 -----------------------------------------------------------------------------


@dataclass(frozen=True)
class RetentionPolicy:
    keep_count: int = 7
    keep_days: int | None = None
    previous_keep: timedelta = timedelta(days=7)
    stale_partial_after: timedelta = timedelta(hours=6)
    adopt_instances: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if type(self.keep_count) is not int or self.keep_count < 1:
            raise BackupError("NAME_INVALID", "keep_count는 1 이상이어야 합니다")


@dataclass(frozen=True)
class GcResult:
    delete: tuple[str, ...]
    kept: dict[str, str]
    unreadable: tuple[str, ...]
    other_instance_kept: tuple[str, ...]
    stale_partials: tuple[str, ...]
    freed_bytes: int
    dry_run: bool

    def to_json(self) -> dict[str, Any]:
        return {"delete": list(self.delete), "kept": self.kept,
                "unreadable": list(self.unreadable),
                "other_instance_kept": list(self.other_instance_kept),
                "stale_partials": list(self.stale_partials), "freed_bytes": self.freed_bytes,
                "dry_run": self.dry_run}


def _dir_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.iterdir() if p.is_file() and not p.is_symlink())


def gc_backups(
    root: Path,
    role: str,
    policy: RetentionPolicy,
    *,
    system_identifier: str | None,
    verified: frozenset[str] = frozenset(),
    dry_run: bool = True,
    now: datetime | None = None,
    modes: ArtifactModes = DEFAULT_MODES,
) -> GcResult:
    """파일 artifact 보존 정리(설계 §6). DB(staging·이전 DB) 정리는 `db_restore_swap`."""
    current = now or datetime.now(UTC)
    with role_lock(root, role, modes):
        records = list_backups(root, role)
        instances = {system_identifier, *policy.adopt_instances}
        mine = [r for r in records if r.manifest is not None
                and r.manifest.source.get("system_identifier") in instances]
        other = tuple(r.backup_id for r in records if r.manifest is not None and r not in mine)
        unreadable = tuple(r.backup_id for r in records if r.state == "unreadable")
        kept: dict[str, str] = {}
        for index, record in enumerate(mine):  # 최신순
            assert record.manifest is not None
            created = datetime.strptime(record.manifest.created_at,
                                        "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
            if index < policy.keep_count:
                kept[record.backup_id] = "keep_count"
            elif policy.keep_days is not None and current - created <= timedelta(
                    days=policy.keep_days):
                kept[record.backup_id] = "keep_days"
            elif record.pinned:
                kept[record.backup_id] = "pinned"
        newest_verified = next((r.backup_id for r in mine if r.backup_id in verified), None)
        if newest_verified is not None and newest_verified not in kept:
            kept[newest_verified] = "newest_verified"
        delete = tuple(r.backup_id for r in mine if r.backup_id not in kept)
        if not kept:
            delete = ()
        partials = tuple(
            p.name for p in (root / role).iterdir()
            if p.name.startswith(".") and p.name.endswith(".partial") and p.is_dir()
            and current.timestamp() - p.stat().st_mtime > policy.stale_partial_after.total_seconds()
        )
        freed = sum(_dir_bytes(root / role / b) for b in delete)
        if not dry_run:
            for backup_id in delete:
                path = _artifact_dir(root, role, backup_id)
                if not path.is_symlink():
                    shutil.rmtree(path)
            for name in partials:
                shutil.rmtree(root / role / name, ignore_errors=True)
        return GcResult(delete, kept, unreadable, other, partials, freed, dry_run)
