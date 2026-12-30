# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: pinvi@601ea878 apps/api/app/services/map_auth.py
# Modified: 2026-12-31 service-scoped authentication
"""Single-use authorization state and tickets. Tokens stored only by digest."""

import hashlib
import secrets
from datetime import timedelta
from typing import Literal
from uuid import UUID

import httpx
from sqlalchemy import ColumnElement, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from . import google
from .credentials import Client, Denied
from .models import MapGrant, MapUser
from .settings import Settings

REMEMBER_SECONDS = 30 * 86400
SESSION_SECONDS = 12 * 3600


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _mint(
    db: AsyncSession,
    client: Client,
    kind: Literal["state", "code", "session"],
    remember: bool,
    seconds: int,
    challenge: str | None = None,
    user_id: UUID | None = None,
) -> str:
    value = secrets.token_urlsafe(32)
    if kind == "state":
        value = f"map.{client}.{value}"
    db.add(
        MapGrant(
            user_id=user_id,
            digest=_digest(value),
            client=client,
            kind=kind,
            challenge=challenge,
            remember=remember,
            expires_at=func.now() + timedelta(seconds=seconds),
        )
    )
    return value


async def start(
    config: Settings, db: AsyncSession, client: Client, challenge: str, remember: bool
) -> str:
    config.target(client)
    # Bound cleanup per login. Expired rows are never accepted, even before removal.
    expired = (
        select(MapGrant.digest)
        .where(MapGrant.expires_at <= func.now())
        .order_by(MapGrant.expires_at)
        .limit(64)
    )
    await db.execute(
        delete(MapGrant)
        .where(MapGrant.digest.in_(expired))
        .execution_options(synchronize_session=False)
    )
    state = _mint(db, client, "state", remember, 600, challenge)
    # Google's proof is independent of the app proof. Never expose the app challenge to Google.

    await db.commit()
    return google.authorization_url(
        client_id=config.client_id,
        redirect_uri=config.redirect_uri(client),
        state=state,
        verifier=config.verifier(state),
    )


def _match(client: Client, kind: str, value: str) -> tuple[ColumnElement[bool], ...]:
    return (
        MapGrant.digest == _digest(value),
        MapGrant.client == client,
        MapGrant.kind == kind,
        MapGrant.expires_at > func.now(),
    )


async def callback(
    config: Settings, db: AsyncSession, client: Client, state: str, code: str | None
) -> str:
    destination = config.target(client)
    failed = destination + "map_error=denied"
    result = await db.execute(
        delete(MapGrant)
        .where(*_match(client, "state", state))
        .returning(MapGrant.challenge, MapGrant.remember)
    )
    row = result.one_or_none()
    # Durable consumption precedes any provider I/O, including denials/timeouts.
    await db.commit()

    if not row or not code:
        return failed
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False) as http:
            key = config.client_secret
            info = await google.exchange_userinfo(
                client=http,
                code=code,
                verifier=config.verifier(state),
                client_id=config.client_id,
                client_secret=key,
                redirect_uri=config.redirect_uri(client),
            )
        identity = google.verified_identity(info)
    except (ValueError, TypeError, httpx.HTTPError):
        return failed
    # 식별자는 이 저장소의 Google sub뿐이다. 동시 최초 로그인도 같은 내부 ID를 받는다.
    create = insert(MapUser).values(google_sub=identity.sub, verified_email=identity.verified_email)
    user_id = (
        await db.execute(
            create.on_conflict_do_update(
                index_elements=[MapUser.google_sub],
                set_={"verified_email": identity.verified_email},
            ).returning(MapUser.id)
        )
    ).scalar_one()
    ticket = _mint(db, client, "code", row.remember, 90, row.challenge, user_id)
    await db.commit()
    return destination + "map_code=" + ticket


async def exchange(db: AsyncSession, client: Client, code: str, verifier: str) -> tuple[str, bool]:
    result = await db.execute(
        delete(MapGrant)
        .where(*_match(client, "code", code), MapGrant.challenge == google.challenge(verifier))
        .returning(MapGrant.remember, MapGrant.user_id)
    )
    row = result.one_or_none()
    if row is None or row.user_id is None:
        raise Denied
    remember, user_id = row
    # 교환을 완료한 경우에만 마지막 로그인 시각을 세션과 함께 확정한다.
    await db.execute(
        update(MapUser).where(MapUser.id == user_id).values(last_login_at=func.clock_timestamp())
    )
    seconds = REMEMBER_SECONDS if remember else SESSION_SECONDS
    token = _mint(db, client, "session", remember, seconds, user_id=user_id)
    await db.commit()
    return token, remember


async def session(db: AsyncSession, client: Client, token: str) -> bool:
    remember = await db.scalar(select(MapGrant.remember).where(*_match(client, "session", token)))
    if remember is None:
        raise Denied
    return remember


async def logout(db: AsyncSession, client: Client, token: str) -> None:
    await db.execute(delete(MapGrant).where(*_match(client, "session", token)))
    await db.commit()
