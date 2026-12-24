# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""같은 좌표의 주소 변경을 위한 공통 검증·영속 갱신 엔진."""

from __future__ import annotations

import hashlib
import json
import math
import time
from collections.abc import Callable, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    and_,
    case,
    func,
    insert,
    or_,
    select,
    update,
)
from sqlalchemy.engine import Connection, Engine, make_url

from kortravelcommon.backoff import backoff_seconds

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.ext.asyncio import AsyncEngine

    from .collection_spec import CollectionTargets

refresh_run_id: ContextVar[str | None] = ContextVar("refresh_run_id", default=None)
"""공용 주소 갱신 job이 도는 동안의 실행 번호. `address_engine`이 연결 이름에 적는다."""
REFRESH_INTERVAL = timedelta(days=183)
"""수집 화면에 보일 갱신 간격. 실제로는 마지막 확인일부터 달력 6개월이다(`six_months_after`)."""


class ReverseAddressError(RuntimeError):
    """비밀·원문 응답을 싣지 않는 유한한 실패 코드."""


class OwnershipLost(ReverseAddressError):
    """만료·교체된 worker의 늦은 결과는 게시하지 않는다."""


@dataclass(frozen=True)
class AddressTarget:
    key: str
    longitude: float
    latitude: float

    def __post_init__(self) -> None:
        if not self.key or len(self.key) > 240:
            raise ValueError("위치 식별자가 유효하지 않습니다.")
        if not (math.isfinite(self.longitude) and math.isfinite(self.latitude)):
            raise ValueError("좌표는 유한해야 합니다.")
        if not (-180 <= self.longitude <= 180 and -90 <= self.latitude <= 90):
            raise ValueError("좌표 범위를 벗어났습니다.")

    @property
    def coordinate_key(self) -> str:
        return _digest([float(self.longitude) or 0.0, float(self.latitude) or 0.0])


def _digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def reverse_address_tables(metadata: MetaData) -> tuple[Table, Table]:
    """소비자 migration이 소유하는 두 공통 테이블의 SQLAlchemy 선언."""
    if "reverse_address_entries" in metadata.tables:
        return metadata.tables["reverse_address_entries"], metadata.tables[
            "reverse_address_control"
        ]
    entries = Table(
        "reverse_address_entries",
        metadata,
        Column("provider_id", String(64), primary_key=True),
        Column("target_key", String(240), primary_key=True),
        Column("coordinate_key", String(64), nullable=False, index=True),
        Column("longitude", Float, nullable=False),
        Column("latitude", Float, nullable=False),
        Column("refresh_id", String(64)),
        Column("payload", JSON),
        Column("result_hash", String(64)),
        Column("status", String(20), nullable=False),
        Column("checked_at", DateTime(timezone=True), nullable=False),
        Column("resolved_at", DateTime(timezone=True)),
        Column("next_retry_at", DateTime(timezone=True), index=True),
        Column("next_refresh_at", DateTime(timezone=True), index=True),
        Column("failures", Integer, nullable=False),
        Column("error_code", String(80)),
    )
    control = Table(
        "reverse_address_control",
        metadata,
        Column("provider_id", String(64), primary_key=True),
        Column("refresh_id", String(64)),
        Column("cursor", String(240), nullable=False),
        Column("force_refresh", Boolean, nullable=False, default=False),
        Column("owner", String(36)),
        Column("lease_until", DateTime(timezone=True)),
    )
    return entries, control


class AddressResolver:
    """외부 provider 구현을 소비하는 주입 경계."""

    provider_id: str

    def reverse(self, target: AddressTarget) -> dict[str, Any] | None:
        raise NotImplementedError


def six_months_after(value: datetime) -> datetime:
    """180일이 아닌 달력 6개월. 월말은 대상 월의 마지막 날로 맞춘다."""
    from calendar import monthrange
    from zoneinfo import ZoneInfo

    if value.tzinfo is None:
        raise ValueError("timezone-aware 시각이 필요합니다.")
    original_zone = value.tzinfo
    value = value.astimezone(ZoneInfo("Asia/Seoul"))
    month = value.month + 6
    year = value.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    return value.replace(
        year=year, month=month, day=min(value.day, monthrange(year, month)[1])
    ).astimezone(original_zone)


def address_engine(database_url: str) -> Engine:
    """앱의 같은 DB에 연결하되 작업/조회가 끝나면 소비자가 dispose한다.

    공용 주소 갱신 job 안에서 만들면 부하를 재는 쪽이 찾는 연결 이름을 붙인다.
    """
    from sqlalchemy import create_engine

    url = make_url(database_url)
    if url.drivername in {"postgres", "postgresql", "postgresql+asyncpg"}:
        url = url.set(drivername="postgresql+psycopg2")
    elif url.drivername == "sqlite+aiosqlite":
        url = url.set(drivername="sqlite")
    options: dict[str, Any] = {"pool_pre_ping": True}
    if url.get_backend_name() == "postgresql":
        connect: dict[str, Any] = {
            "connect_timeout": 5,
            "options": "-c statement_timeout=10000 -c lock_timeout=2000",
        }
        if run_id := refresh_run_id.get():
            connect["application_name"] = f"dagster-run:{run_id[:8]}"
        options.update(pool_size=1, max_overflow=0, connect_args=connect)
    return create_engine(url, **options)


class ReverseAddressStore:
    """소비자 DB의 파생 주소·커서. 원천 테이블은 읽거나 쓰지 않는다."""

    def __init__(self, engine: Engine, provider_id: str) -> None:
        self.engine = engine
        self.provider_id = provider_id
        self.entries, self.control = reverse_address_tables(MetaData())

    def _control_where(self) -> Any:
        return self.control.c.provider_id == self.provider_id

    def claim(self, owner: str, now: datetime) -> bool:
        from sqlalchemy.exc import IntegrityError

        with self.engine.begin() as conn:
            if conn.execute(select(self.control).where(self._control_where())).first() is None:
                try:
                    with conn.begin_nested():
                        conn.execute(
                            insert(self.control).values(
                                provider_id=self.provider_id,
                                cursor="",
                                refresh_id=None,
                                force_refresh=False,
                            )
                        )
                except IntegrityError:
                    pass
            count = conn.execute(
                update(self.control)
                .where(
                    self._control_where(),
                    or_(self.control.c.owner.is_(None), self.control.c.lease_until <= now),
                )
                .values(owner=owner, lease_until=now + timedelta(seconds=90))
            ).rowcount
        return count == 1

    def _fence(self, conn: Connection, owner: str, now: datetime) -> None:
        count = conn.execute(
            update(self.control)
            .where(
                self._control_where(),
                self.control.c.owner == owner,
                self.control.c.lease_until > now,
            )
            .values(lease_until=now + timedelta(seconds=90))
        ).rowcount
        if count != 1:
            raise OwnershipLost("lease_lost")

    def prepare(self, owner: str, force: bool, now: datetime) -> tuple[str, str, bool]:
        with self.engine.begin() as conn:
            self._fence(conn, owner, now)
            row = conn.execute(select(self.control).where(self._control_where())).mappings().one()
            if force and not row["force_refresh"]:
                cycle = str(uuid4())
                conn.execute(
                    update(self.control)
                    .where(self._control_where())
                    .values(refresh_id=cycle, cursor="", force_refresh=True)
                )
                return "", cycle, True
            return row["cursor"], row["refresh_id"] or "", bool(row["force_refresh"])

    def complete_cycle(self, owner: str, now: datetime) -> None:
        with self.engine.begin() as conn:
            self._fence(conn, owner, now)
            conn.execute(
                update(self.control)
                .where(self._control_where())
                .values(cursor="", force_refresh=False)
            )

    def advance(self, owner: str, cursor: str, now: datetime) -> None:
        with self.engine.begin() as conn:
            self._fence(conn, owner, now)
            conn.execute(update(self.control).where(self._control_where()).values(cursor=cursor))

    def release(self, owner: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                update(self.control)
                .where(
                    self._control_where(),
                    self.control.c.owner == owner,
                )
                .values(owner=None, lease_until=None)
            )

    def row(self, key: str) -> Mapping[str, Any] | None:
        with self.engine.connect() as conn:
            return (
                conn.execute(
                    select(self.entries).where(
                        self.entries.c.provider_id == self.provider_id,
                        self.entries.c.target_key == key,
                    )
                )
                .mappings()
                .first()
            )

    def reuse(
        self, target: AddressTarget, cycle: str, force: bool, now: datetime
    ) -> Mapping[str, Any] | None:
        with self.engine.connect() as conn:
            eligible = (
                and_(self.entries.c.refresh_id == cycle, self.entries.c.next_refresh_at > now)
                if force
                else (self.entries.c.next_refresh_at > now)
            )
            return (
                conn.execute(
                    select(self.entries)
                    .where(
                        self.entries.c.provider_id == self.provider_id,
                        self.entries.c.coordinate_key == target.coordinate_key,
                        self.entries.c.status.in_(["ok", "not_found"]),
                        eligible,
                    )
                    .order_by(self.entries.c.checked_at.desc())
                    .limit(1)
                )
                .mappings()
                .first()
            )

    def retries(self, now: datetime, limit: int) -> list[str]:
        with self.engine.connect() as conn:
            return list(
                conn.execute(
                    select(self.entries.c.target_key)
                    .where(
                        self.entries.c.provider_id == self.provider_id,
                        self.entries.c.next_retry_at <= now,
                    )
                    .order_by(self.entries.c.next_retry_at, self.entries.c.target_key)
                    .limit(limit)
                ).scalars()
            )

    def save(
        self,
        owner: str,
        target: AddressTarget,
        cycle: str,
        now: datetime,
        payload: dict[str, Any] | None,
        error: str | None,
        reused_from: Mapping[str, Any] | None = None,
    ) -> bool:
        with self.engine.begin() as conn:
            self._fence(conn, owner, now)
            where = and_(
                self.entries.c.provider_id == self.provider_id,
                self.entries.c.target_key == target.key,
            )
            old = conn.execute(select(self.entries).where(where)).mappings().first()
            same = old is not None and old["coordinate_key"] == target.coordinate_key
            failures = ((old["failures"] if same else 0) + 1) if error else 0
            keep = same and (error is not None or payload is None)
            value = {
                "provider_id": self.provider_id,
                "target_key": target.key,
                "coordinate_key": target.coordinate_key,
                "longitude": target.longitude,
                "latitude": target.latitude,
                "refresh_id": (old["refresh_id"] if same else None) if error else cycle,
                "payload": old["payload"] if keep else payload,
                "result_hash": old["result_hash"]
                if keep
                else (
                    _digest({k: payload.get(k) for k in ("address", "region")})
                    if payload is not None
                    else None
                ),
                "status": "error" if error else "ok" if payload is not None else "not_found",
                "checked_at": now,
                "resolved_at": old["resolved_at"] if keep else now if payload else None,
                "failures": failures,
                "error_code": error,
                "next_refresh_at": (old["next_refresh_at"] if same else None)
                if error
                else six_months_after(now),
                # 같은 장애로 함께 실패한 행이 같은 시각에 다시 몰리지 않게 간격의 1/4을 흩뜨린다.
                "next_retry_at": now
                + timedelta(
                    seconds=backoff_seconds(
                        failures + 1, base_seconds=60, cap_seconds=86400, jitter=0.25
                    )
                )
                if error
                else None,
            }
            if reused_from is not None:
                # 동일 좌표 재사용은 제공자 확인일을 연장하지 않는다.
                for name in ("checked_at", "next_refresh_at"):
                    value[name] = reused_from[name]
                if payload is not None:
                    value["resolved_at"] = reused_from["resolved_at"]
            if old is None:
                conn.execute(insert(self.entries).values(**value))
            else:
                conn.execute(update(self.entries).where(where).values(**value))
            return bool(
                same
                and old["payload"] is not None
                and payload is not None
                and not error
                and old["result_hash"] != value["result_hash"]
            )

    def projections(self, targets: Sequence[AddressTarget]) -> dict[str, dict[str, Any]]:
        if not targets:
            return {}
        expected = {target.key: target.coordinate_key for target in targets}
        result = {}
        with self.engine.connect() as conn:
            for offset in range(0, len(targets), 200):
                keys = [target.key for target in targets[offset : offset + 200]]
                rows = conn.execute(
                    select(self.entries).where(
                        self.entries.c.provider_id == self.provider_id,
                        self.entries.c.target_key.in_(keys),
                    )
                ).mappings()
                for row in rows:
                    if expected.get(row["target_key"]) != row["coordinate_key"]:
                        continue
                    result[row["target_key"]] = {
                        "status": row["status"],
                        "refresh_id": row["refresh_id"],
                        "provider": (row["payload"] or {}).get("provider"),
                        "next_refresh_at": _iso(row["next_refresh_at"]),
                        "stale": row["status"] != "ok"
                        or row["next_refresh_at"] is None
                        or row["next_refresh_at"].replace(
                            tzinfo=row["next_refresh_at"].tzinfo or UTC
                        )
                        <= datetime.now(UTC),
                        "address": (row["payload"] or {}).get("address"),
                        "region": (row["payload"] or {}).get("region"),
                        "checked_at": _iso(row["checked_at"]),
                        "resolved_at": _iso(row["resolved_at"]),
                        "error_code": row["error_code"],
                    }
        return result


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.replace(tzinfo=value.tzinfo or UTC).astimezone(UTC).isoformat()


class DatabaseAddressSource:
    """소비자가 선언한 위치 SELECT를 keyset으로 읽는 공통 연결."""

    def __init__(self, store: ReverseAddressStore, selectable: Any) -> None:
        self.store = store
        self.source = selectable.subquery("address_targets")

    def _target(self, row: Mapping[str, Any]) -> AddressTarget:
        return AddressTarget(
            str(row["target_key"]), float(row["longitude"]), float(row["latitude"])
        )

    def page(
        self, cursor: str, limit: int, now: datetime | None = None,
        cycle: str = "", force: bool = False,
    ) -> list[AddressTarget]:
        statement = select(self.source).where(self.source.c.target_key > cursor)
        if now is not None:
            statement = statement.select_from(self._joined()).where(self._work(now, cycle, force))
        with self.store.engine.connect() as conn:
            rows = conn.execute(
                statement.order_by(self.source.c.target_key).limit(limit)
            ).mappings()
            return [self._target(row) for row in rows]

    def lookup(self, key: str) -> AddressTarget | None:
        with self.store.engine.connect() as conn:
            row = (
                conn.execute(select(self.source).where(self.source.c.target_key == key))
                .mappings()
                .first()
            )
            return self._target(row) if row is not None else None

    def _joined(self) -> Any:
        entries = self.store.entries
        return self.source.outerjoin(
            entries,
            and_(
                entries.c.provider_id == self.store.provider_id,
                entries.c.target_key == self.source.c.target_key,
            ),
        )

    def _due(self, now: datetime) -> Any:
        entries = self.store.entries
        return or_(
            entries.c.target_key.is_(None),
            entries.c.longitude != self.source.c.longitude,
            entries.c.latitude != self.source.c.latitude,
            and_(entries.c.status == "error", entries.c.next_retry_at <= now),
            and_(
                entries.c.status != "error",
                or_(
                    entries.c.next_refresh_at.is_(None),
                    entries.c.next_refresh_at <= now,
                ),
            ),
        )

    def _work(self, now: datetime, cycle: str, force: bool) -> Any:
        if not force:
            return self._due(now)
        entries = self.store.entries
        return or_(
            self._due(now),
            and_(
                entries.c.status != "error",
                or_(entries.c.refresh_id.is_(None), entries.c.refresh_id != cycle),
            ),
        )

    def _any(self, conn: Connection, where: Any) -> bool:
        """원천 전체와 entries를 맞대는 "하나라도 있는가"를 LIMIT 1 없이 count로 묻는다.

        sensor의 평소 답은 "없음"이고, 없음을 증명하려면 원천을 전부 비교해야 한다.
        LIMIT 1·EXISTS는 planner가 OR 술어 때문에 due 행이 많다고 잘못 추정해 원천
        행마다 entries PK를 찌르는 nested loop를 고른다(원천 N행 → index probe N회).
        count에는 조기 종료가 없어 planner가 전체 비용으로 계획하고, 운영 실측에서는
        hash join 한 번(원천·entries 각 1회 scan)이었다. 일이 있을 때 조기 종료를 잃지만
        비용은 "없음"일 때와 같다. 성능 회귀가 되므로 `.limit()`·`exists()`로 되돌리지 않는다.
        """
        statement = select(func.count()).select_from(self._joined()).where(where)
        return conn.execute(statement).scalar_one() > 0

    def has_work(self, now: datetime | None = None, *, automatic: bool = True) -> bool:
        now = now or datetime.now(UTC)
        with self.store.engine.connect() as conn:
            control = (
                conn.execute(select(self.store.control).where(self.store._control_where()))
                .mappings()
                .first()
            )
            if control is not None and control["force_refresh"]:
                if self._any(conn, self._work(now, control["refresh_id"] or "", True)):
                    return True
                if not self._any(conn, self._failed()):
                    # 대기 중 원천이 비활성/삭제됐으면 한 번만 cycle을 정리한다.
                    return True
                return False
            if control is not None and control["cursor"]:
                return True
            if not automatic:
                return False
            return self._any(conn, self._due(now))

    def targets(
        self, now: datetime | None = None, *, automatic: bool = True
    ) -> CollectionTargets:
        """수집 화면에 보일 대상의 수와 다음 확인 때(`CollectionConsole(targets=…)`).

        때가 됐는지는 `has_work`와 같은 규칙으로 정한다. 수동 전체 갱신이 도는 동안에는 이번에
        아직 확인하지 않은 위치를 센다. 자동 갱신을 껐고(``automatic``) 이어 갈 수동 갱신도 없으면
        감지기가 시작할 대상이 없으므로 0을 돌려준다.
        남은 위치 없이 수동 갱신이나 커서를 정리만 할 때는 `has_work`가 참이어도 0이다.
        """
        with self.store.engine.connect() as conn:
            return self._targets(conn, now, automatic)

    async def targets_async(
        self, engine: AsyncEngine, now: datetime | None = None, *, automatic: bool = True
    ) -> CollectionTargets:
        """`targets`와 같은 답을 비동기 앱의 연결로 읽는다. thread로 보내지 않아도 된다."""
        async with engine.connect() as conn:
            return await conn.run_sync(self._targets, now, automatic)

    def _targets(
        self, conn: Connection, now: datetime | None, automatic: bool
    ) -> CollectionTargets:
        from .collection_spec import CollectionTargets

        now = now or datetime.now(UTC)
        entries = self.store.entries
        at = case(
            (entries.c.status == "error", entries.c.next_retry_at),
            else_=entries.c.next_refresh_at,
        )
        control = (
            conn.execute(select(self.store.control).where(self.store._control_where()))
            .mappings()
            .first()
        )
        force = bool(control and control["force_refresh"])
        if not (automatic or force or (control and control["cursor"])):
            return CollectionTargets(count=0, due=0)
        due = self._work(now, (control["refresh_id"] if control else None) or "", force)
        count, waiting, first = conn.execute(
            select(
                func.count(), func.count(case((due, 1))), func.min(case((due, None), else_=at))
            ).select_from(self._joined())
        ).one()
        return CollectionTargets(
            count=count, due=waiting, min_interval=REFRESH_INTERVAL,
            max_interval=REFRESH_INTERVAL,
            next_check_at=first and first.replace(tzinfo=first.tzinfo or UTC),
        )

    def _failed(self) -> Any:
        return self.store.entries.c.status == "error"

    def pending_failures(self) -> bool:
        """현재 활성 원천의 실패만 세며 삭제·비활성 원천은 cycle을 붙잡지 않는다."""
        with self.store.engine.connect() as conn:
            return self._any(conn, self._failed())

    def retries(self, now: datetime, limit: int) -> list[AddressTarget]:
        """원천 join 후 한도를 적용해 사라진 위치의 오류가 슬롯을 독점하지 않게 한다."""
        with self.store.engine.connect() as conn:
            rows = conn.execute(
                select(self.source)
                .select_from(self._joined())
                .where(self.store.entries.c.status == "error", self._due(now))
                .order_by(self.store.entries.c.next_retry_at, self.source.c.target_key)
                .limit(limit)
            ).mappings()
            return [self._target(row) for row in rows]

    def summary(self) -> dict[str, Any]:
        entries = self.store.entries
        with self.store.engine.connect() as conn:
            total = conn.execute(select(func.count()).select_from(self.source)).scalar_one()
            due = conn.execute(
                select(func.count()).select_from(self._joined()).where(self._due(datetime.now(UTC)))
            ).scalar_one()
            control = (
                conn.execute(select(self.store.control).where(self.store._control_where()))
                .mappings()
                .first()
            )
            failed = conn.execute(
                select(func.count()).select_from(self._joined()).where(self._failed())
            ).scalar_one()
            last = conn.execute(
                select(func.max(entries.c.resolved_at)).select_from(self._joined()).where(
                    entries.c.longitude == self.source.c.longitude,
                    entries.c.latitude == self.source.c.latitude,
                )
            ).scalar_one()
        return {
            "total": total,
            "due": due,
            "failed": failed,
            "last_resolved_at": _iso(last),
            "in_progress": bool(
                control
                and (
                    control["cursor"]
                    or control["force_refresh"]
                    or (
                        control["owner"]
                        and control["lease_until"]
                        and control["lease_until"].replace(
                            tzinfo=control["lease_until"].tzinfo or UTC
                        )
                        > datetime.now(UTC)
                    )
                )
            ),
            "manual_cycle": bool(control and control["force_refresh"]),
            "refresh_months": 6,
            "items": self.sample(),
        }

    def sample(self, limit: int = 50) -> list[dict[str, Any]]:
        entries = self.store.entries
        with self.store.engine.connect() as conn:
            rows = (
                conn.execute(
                    select(self.source)
                    .select_from(self._joined())
                    .where(
                        entries.c.coordinate_key.is_not(None),
                        entries.c.longitude == self.source.c.longitude,
                        entries.c.latitude == self.source.c.latitude,
                    )
                    .order_by(entries.c.checked_at.desc(), self.source.c.target_key)
                    .limit(min(50, max(1, limit)))
                )
                .mappings()
                .all()
            )
        targets = [self._target(row) for row in rows]
        projections = self.store.projections(targets)
        return [
            {
                "target_key": row["target_key"],
                "name": row.get("display_name"),
                **projections[row["target_key"]],
            }
            for row in rows
            if row["target_key"] in projections
        ]


def refresh_reverse_addresses(
    store: ReverseAddressStore,
    client: AddressResolver,
    page: Callable[[str, int, datetime, str, bool], Sequence[AddressTarget]],
    retries: Callable[[datetime, int], Sequence[AddressTarget]],
    *,
    pending_failures: Callable[[], bool],
    batch_size: int = 50,
    budget_seconds: float = 30.0,
    force: bool = False,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, int | str]:
    """부분 완료를 영속화하고 다음 tick에서 남은 위치를 이어 처리한다."""
    if not 1 <= batch_size <= 500 or not 0 < budget_seconds <= 300:
        raise ValueError("배치/시간 예산이 허용 범위를 벗어났습니다.")
    owner = str(uuid4())
    stats: dict[str, int | str] = {
        "status": "success",
        "processed": 0,
        "requests": 0,
        "changed": 0,
        "failed": 0,
        "reused": 0,
        "skipped": 0,
    }
    if not store.claim(owner, now()):
        return {**stats, "status": "busy"}
    deadline = clock() + budget_seconds
    try:
        cursor, cycle, force = store.prepare(owner, force, now())
        retry_targets = list(retries(now(), min(10, batch_size)))
        page_targets = list(page(cursor, batch_size, now(), cycle, force))
        if not page_targets and cursor:
            # 기다리는 실패가 마지막 key를 붙잡아도 앞쪽 신규/변경/due를 읽는다.
            cursor = ""
            store.advance(owner, cursor, now())
            page_targets = list(page(cursor, batch_size, now(), cycle, force))
        targets = []
        # 실패 위치가 호출/시간 예산을 계속 소진해 새 위치를 영구히 막지 않도록,
        # 매 tick 첫 슬롯은 커서 진행에 주고 재시도와 번갈아 처리한다.
        for index in range(max(len(page_targets), len(retry_targets))):
            if index < len(page_targets):
                targets.append((page_targets[index], True))
            if index < len(retry_targets):
                targets.append((retry_targets[index], False))
        seen = set()
        for target, advance in targets:
            if clock() >= deadline or int(stats["processed"]) >= batch_size:
                break
            if target.key in seen:
                if advance:
                    cursor = target.key
                    store.advance(owner, cursor, now())
                continue
            seen.add(target.key)
            old = store.row(target.key)
            same = old is not None and old["coordinate_key"] == target.coordinate_key
            verified = (
                same
                and old["status"] in {"ok", "not_found"}
                and (not force or old["refresh_id"] == cycle)
                and old["next_refresh_at"] is not None
                and old["next_refresh_at"].replace(tzinfo=old["next_refresh_at"].tzinfo or UTC)
                > now()
            )
            waiting = (
                same
                and old["next_retry_at"] is not None
                and (
                    old["next_retry_at"].replace(tzinfo=old["next_retry_at"].tzinfo or UTC) > now()
                )
            )
            if verified or waiting:
                stats["skipped"] = int(stats["skipped"]) + 1
            else:
                # HTTP 직전에도 갱신하여 오래된 worker가 새 외부 호출을 시작하지 않게 한다.
                store.advance(owner, cursor, now())
                cached = store.reuse(target, cycle, force, now())
                error = None
                try:
                    if cached is not None:
                        payload = cached["payload"] if cached["status"] == "ok" else None
                        stats["reused"] = int(stats["reused"]) + 1
                    else:
                        stats["requests"] = int(stats["requests"]) + 1
                        payload = client.reverse(target)
                except ReverseAddressError as exc:
                    error, payload = str(exc), None
                    stats["failed"] = int(stats["failed"]) + 1
                changed = store.save(owner, target, cycle, now(), payload, error, cached)
                stats["changed"] = int(stats["changed"]) + int(changed)
            stats["processed"] = int(stats["processed"]) + 1
            if advance:
                cursor = target.key
                store.advance(owner, cursor, now())
        remaining = bool(page(cursor, 1, now(), cycle, force))
        if not remaining and cursor and page("", 1, now(), cycle, force):
            # HTTP 중 앞쪽에 생긴 대상도 수동 cycle이 끝나기 전에 이어 처리한다.
            cursor = ""
            store.advance(owner, cursor, now())
            remaining = True
        retry_pending = force and pending_failures()
        # 수동 cycle은 실패 재시도까지 끝나야 완료다. 자동 갱신을 꺼도
        # 수동 요청의 실패는 이어가되 backoff 중에는 sensor run을 만들지 않는다.
        if not remaining and not retry_pending:
            store.complete_cycle(owner, now())
        stats["remaining"] = int(remaining or retry_pending)
        if stats["failed"]:
            stats["status"] = "partial_failure"
        return stats
    finally:
        store.release(owner)
