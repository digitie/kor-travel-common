# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""공개 API 키 관리 API의 요청·응답 모델. 경로, 관리자 확인, 감사 기록, 응답 봉투는 앱이 붙인다.

원문은 :class:`PublicApiKeyIssued`에만 있고 발급 응답에 한 번 나온다. 그 응답에는
``Cache-Control: no-store``를 붙인다.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from ..callers import PUBLIC_READ, external_scopes
from .store import LABEL_MAX_LENGTH, IssuedKey, PublicApiKeyRecord, UsageRow, normalize_site

__all__ = [
    "PublicApiKeyIssue",
    "PublicApiKeyIssued",
    "PublicApiKeyItem",
    "PublicApiKeyUpdate",
    "PublicApiKeyUsageItem",
    "issued_item",
    "key_item",
    "usage_items",
]


def _scopes(values: list[str]) -> list[str]:
    return sorted(external_scopes(values))


Limit = Annotated[int, Field(ge=1, le=2**31 - 1)]


class PublicApiKeyIssue(BaseModel):
    """발급 요청. 한도는 반드시 보내며 ``null``은 제한 없음이다."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    label: str = Field(min_length=1, max_length=LABEL_MAX_LENGTH)
    scopes: Annotated[list[str], AfterValidator(_scopes)] = Field(
        default_factory=lambda: [PUBLIC_READ], max_length=20
    )
    expires_at: AwareDatetime | None = None
    per_minute: Limit | None
    per_day: Limit | None
    sites: list[Annotated[str, AfterValidator(normalize_site)]] = Field(
        default_factory=list, max_length=20
    )


class PublicApiKeyUpdate(BaseModel):
    """발급한 뒤 바꾸는 요청. 보낸 항목만 바꾼다. ``null``은 제한 없음이나 만료 없음이다."""

    model_config = ConfigDict(extra="forbid")

    expires_at: AwareDatetime | None = None
    per_minute: Limit | None = None
    per_day: Limit | None = None
    sites: Annotated[list[Annotated[str, AfterValidator(normalize_site)]], Field(
        min_length=1, max_length=20)] | None = None

    @model_validator(mode="after")
    def _something(self) -> PublicApiKeyUpdate:
        if not self.model_fields_set:
            raise ValueError("바꿀 항목이 없습니다")
        if "sites" in self.model_fields_set and self.sites is None:
            raise ValueError("허용할 사이트를 하나 이상 적습니다")
        return self

    @property
    def changes(self) -> dict[str, Any]:
        """``update_public_api_key``에 그대로 준다."""
        return {name: getattr(self, name) for name in self.model_fields_set}


class PublicApiKeyItem(BaseModel):
    """목록의 한 줄. ``sites``가 ``null``이면 받는 방법에 제한이 없는 예전 키다."""

    id: str
    label: str | None
    key_hint: str
    status: Literal["active", "expired", "revoked"]
    scopes: list[str]
    created_at: datetime
    created_by: str | None
    expires_at: datetime | None
    revoked_at: datetime | None
    revoked_by: str | None
    per_minute: int | None
    per_day: int | None
    sites: list[str] | None
    last_used_at: datetime | None
    today_requests: int
    today_limited: int


class PublicApiKeyIssued(BaseModel):
    api_key: str = Field(repr=False)
    item: PublicApiKeyItem


class PublicApiKeyUsageItem(BaseModel):
    key_id: str
    day: date
    operation: str
    requests: int
    limited: int


def key_item(record: PublicApiKeyRecord, *, now: datetime | None = None) -> PublicApiKeyItem:
    return PublicApiKeyItem(
        id=record.id, label=record.label, key_hint=record.key_hint,
        status=record.status(now or datetime.now(UTC)),  # type: ignore[arg-type]
        scopes=list(record.scopes), created_at=record.created_at, created_by=record.created_by,
        expires_at=record.expires_at, revoked_at=record.revoked_at, revoked_by=record.revoked_by,
        per_minute=record.per_minute, per_day=record.per_day,
        sites=None if record.sites is None else list(record.sites),
        last_used_at=record.last_used_at, today_requests=record.today_requests,
        today_limited=record.today_limited,
    )


def issued_item(issued: IssuedKey, *, now: datetime | None = None) -> PublicApiKeyIssued:
    raw = issued.value
    return PublicApiKeyIssued(api_key=raw, item=key_item(issued.record, now=now))


def usage_items(rows: Iterable[UsageRow]) -> list[PublicApiKeyUsageItem]:
    return [
        PublicApiKeyUsageItem(key_id=row.key_id, day=row.day, operation=row.operation,
                              requests=row.requests, limited=row.limited)
        for row in rows
    ]
