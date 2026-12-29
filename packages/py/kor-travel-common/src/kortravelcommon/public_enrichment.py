# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# 원천 경로를 한 줄로 보존한다.
# ruff: noqa: E501
# Origin: kor-travel-map@9eb41158 packages/kor-travel-map-api/src/kortravelmap/api/routers/pinvi_enrichment.py
# Modified: 2026-12-30 — 공개 데이터와 출처 검사만 분리하고 기존 OpenAPI 이름을 보존했다.
"""장소의 공개 보강본. 게시 판 번호와 분류, 철회는 서비스에서 처리한다."""

from collections.abc import Iterable, Mapping
from datetime import date
from typing import Annotated, Any, Literal, Protocol, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    model_validator,
)

from .opening_hours import validate_research_hours
from .public_links import normalize_public_link

type Text = Annotated[str, Field(min_length=1, max_length=1500, pattern=r"^[^<>\x00-\x1f]+$")]
type OptionalText = Text | None
type Id = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")]
Day = Annotated[
    str,
    Field(pattern=r"^\d{4}-\d{2}-\d{2}$"),
    AfterValidator(lambda s: date.fromisoformat(s).isoformat()),
]
Link = Annotated[str, AfterValidator(normalize_public_link)]


def _schedule(value: dict[str, Any]) -> dict[str, Any]:
    return validate_research_hours(value, require_partial=True)


Schedule = Annotated[dict[str, Any], AfterValidator(_schedule)]


class PinviRecord(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, str_strip_whitespace=True, hide_input_in_errors=True
    )


class PinviSource(PinviRecord):
    id: Id
    title: Text
    url: Link


class PinviFact(PinviRecord):
    source_ids: list[Id] = Field(min_length=1)


class PinviHomepage(PinviFact):
    title: Text
    url: Link
    scope: Literal["branch", "brand", "institution"]
    operator: Text


class PinviDated(PinviFact):
    start_date: Day | None = None
    end_date: Day | None = None


class PinviNote(PinviDated):
    closure_scope: Literal["full", "partial"] | None = None
    text: Text
    menu_id: Id | None = None


class PinviReservation(PinviFact):
    target: Text
    status: Literal["required", "optional", "unavailable", "unknown"]
    deadline: OptionalText = None
    method: OptionalText = None
    url: Link | None = None


class PinviVisit(PinviRecord):
    source_ids: list[Id] = []
    opening_hours: Schedule | None = None
    hours: OptionalText = None  # 이전 저장본만 사용
    closed_days: OptionalText = None
    break_time: OptionalText = None
    last_order: OptionalText = None
    admission: OptionalText = None
    parking: OptionalText = None
    last_entry: OptionalText = None


class PinviMenu(PinviFact):
    id: Id
    name: Text
    price_krw: Annotated[int, Field(ge=0)] | None = None
    featured: bool


class PinviExhibition(PinviDated):
    id: Id
    title: Text
    description: Text
    permanent: bool
    venue: OptionalText = None
    opening_hours: Schedule | None = None
    hours: OptionalText = None  # 이전 저장본만 사용
    admission: OptionalText = None
    booking_url: Link | None = None
    url: Link | None = None
    artists: OptionalText = None
    age: OptionalText = None
    duration: OptionalText = None


class MissingCitation(ValueError):
    """출처 ID가 없거나 같은 판에 없는 출처를 참조한다."""


class UncitedLink(ValueError):
    """해당 항목의 근거로 제시하지 않은 주소다."""


def index_sources[T](sources: Iterable[tuple[str, T]]) -> dict[str, T]:
    """중복 ID로 앞의 주소를 덮어쓰지 않는다."""
    index: dict[str, T] = {}
    for key, source in sources:
        if key in index:
            raise ValueError("출처 ID가 중복됩니다.")
        index[key] = source
    return index


class _CitedFact(Protocol):
    source_ids: list[str]


def validate_fact_sources(sources: Mapping[str, str], fact: _CitedFact) -> None:
    """다른 항목의 출처로 이 항목의 링크를 뒷받침할 수 없다."""
    if not fact.source_ids or any(key not in sources for key in fact.source_ids):
        raise MissingCitation("공개 항목의 출처가 없거나 누락됐습니다.")
    url = getattr(fact, "url", None)
    booking_url = getattr(fact, "booking_url", None)
    if url or booking_url:
        cited = {sources[key] for key in fact.source_ids}
        if url and url not in cited:
            raise UncitedLink("출처와 연결되지 않은 주소입니다.")
        if booking_url and booking_url not in cited:
            raise UncitedLink("출처와 연결되지 않은 예약 주소입니다.")


class PinviPublicData(PinviRecord):
    confidence: int | None = Field(default=None, ge=1, le=5)

    checked_at: (
        Annotated[
            str,
            Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T"),
            AfterValidator(lambda s: TypeAdapter(AwareDatetime).validate_python(s).isoformat()),
        ]
        | None
    ) = None
    homepage: PinviHomepage | None = None
    sources: list[PinviSource] = []
    menus: list[PinviMenu] = []
    family: list[PinviNote] = []
    tips: list[PinviNote] = Field(default_factory=list, max_length=3)
    reviews: list[PinviNote] = []
    notices: list[PinviNote] = []
    reservations: list[PinviReservation] = []
    visit: PinviVisit | None = None
    exhibitions: list[PinviExhibition] = []

    @model_validator(mode="after")
    def _check_sources(self) -> Self:
        sources = index_sources((source.id, source.url) for source in self.sources)
        facts: list[PinviFact | PinviVisit] = [
            *self.menus,
            *self.reservations,
            *self.notices,
            *self.tips,
            *self.exhibitions,
            *self.family,
            *self.reviews,
        ]
        if self.homepage is not None:
            facts.append(self.homepage)
        if self.visit and self.visit.model_dump(exclude_none=True, exclude_defaults=True):
            facts.append(self.visit)
        for fact in facts:
            validate_fact_sources(sources, fact)
        return self
