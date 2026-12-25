# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""공유 Dagster의 작업마다 최근 실행. 처음에만 작업마다 읽고, 그 뒤에는 바뀐 실행만 읽어 더한다.

작업마다 묻는 조회는 작업 수만큼 느려진다. 바뀐 실행만 묻는 조회는 한 번이고 빠르다. 답은 작업마다
새로 읽은 것(`read_last_runs`, `read_run_seconds`, `read_run_history`)과 같다. 다만 Dagster에서
지운 실행은 알 수 없어, 그 작업이 다시 돌거나 API가 다시 뜰 때까지 마지막 실행으로 남는다. 관리
API에서 쓰며 Dagster를 import하지 않는다.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from .dagster_ops import GraphQL, graphql_data
from .schedule_apply import (
    JOBS_PER_REQUEST,
    PastRun,
    RunSeconds,
    past_run,
    read_run_history,
    run_seconds,
    runs_by_job,
)

__all__ = ["RunRecords"]

type _Key = tuple[str, str]

_FIELDS = "runId status creationTime startTime endTime allPools"
_CHANGED = f"""query OpsRunChanges($filter: RunsFilter!, $cursor: String, $limit: Int!) {{
  runs: runsOrError(filter: $filter, cursor: $cursor, limit: $limit) {{
    __typename
    ... on Runs {{ results {{
      {_FIELDS} pipelineName repositoryOrigin {{ repositoryLocationName }}
    }} }}
  }}
}}"""
_OVERLAP = 120
"""앞의 조회와 겹쳐 읽는 초. 두 서버의 시계가 조금 다르거나 기록이 늦게 보여도 빠뜨리지 않는다."""
_ENDED = frozenset({"SUCCESS", "FAILURE", "CANCELED"})


class RunRecords:
    """한 event loop에서 여러 요청이 함께 쓴다. 읽다가 실패하면 그때까지 읽은 것을 두고 오류를
    낸다. 다시 물으면 읽지 못한 작업만 읽는다."""

    def __init__(
        self, graphql: GraphQL, *, samples: int = 20, fresh: float = 5, history: float = 3 * 86400,
        page: int = 200, pages: int = 10, now: Callable[[], float] = time.time,
    ) -> None:
        """``fresh``초 안에 다시 물으면 읽지 않는다. ``history``는 지난 실행을 두는 초다. 오래 묻지
        않아 바뀐 실행이 ``page * pages``개를 넘으면 처음부터 다시 읽는다."""
        self._graphql, self._samples, self._fresh = graphql, samples, fresh
        self._history, self._page, self._pages, self._now = history, page, pages, now
        self._lock = asyncio.Lock()
        self._forget()

    def _forget(self) -> None:
        self._rows: dict[_Key, dict[str, dict[str, Any]]] = {}
        self._past: dict[str, PastRun] | None = None
        """실행 번호마다 하나. 끝난 시각이 나중에 바뀌면 새것으로 바꾼다."""
        self._with_last: set[_Key] = set()
        self._with_seconds: set[_Key] = set()
        self._since: float | None = None
        """이때까지 바뀐 실행을 읽었다."""

    async def last(self, jobs: Iterable[_Key]) -> dict[_Key, dict[str, Any]]:
        """(코드 위치, 작업)마다 마지막 실행 하나. 실행한 적이 없는 작업은 빠진다."""
        asked = sorted(set(jobs))
        await self._sync()
        await self._read(asked, self._with_last, operation="OpsLastRuns", limit=1)
        return {key: _newest(rows.values())[0] for key in asked if (rows := self._rows.get(key))}

    async def seconds(self, jobs: Iterable[_Key]) -> dict[_Key, RunSeconds]:
        """(코드 위치, 작업)마다 최근 성공한 실행이 걸린 시간. 기록이 없는 작업은 빠진다."""
        asked = sorted(set(jobs))
        await self._sync()
        await self._read(
            asked, self._with_seconds, operation="OpsRunSeconds", limit=self._samples,
            statuses=("SUCCESS",),
        )
        found = {key: run_seconds(self._succeeded(key)) for key in asked}
        return {key: seconds for key, seconds in found.items() if seconds is not None}

    async def _read(
        self, asked: Sequence[_Key], known: set[_Key], *, operation: str, limit: int,
        statuses: Sequence[str] | None = None,
    ) -> None:
        """``known``에 없는 작업을 묶음마다 읽어 더한다. 뒤의 묶음이 실패해도 앞의 것은 남는다."""
        missing = [key for key in asked if key not in known]
        for offset in range(0, len(missing), JOBS_PER_REQUEST):
            part = missing[offset : offset + JOBS_PER_REQUEST]
            self._merge(await runs_by_job(
                self._graphql, part, operation=operation, limit=limit, fields=_FIELDS,
                statuses=statuses,
            ))
            known.update(part)

    async def history(self) -> list[PastRun]:
        """``history``초 안에 끝난 모든 앱의 실행."""
        await self._sync()
        if self._past is None:
            past = {run.run_id: run for run in await read_run_history(
                self._graphql, since=self._now() - self._history
            )}
            # 읽는 동안 다른 요청이 더한 것도 넣는다.
            for key, rows in self._rows.items():
                past |= _past(key, rows.values())
            self._past = past
        oldest = self._now() - self._history
        self._past = {run_id: run for run_id, run in self._past.items() if run.end > oldest}
        return sorted(
            self._past.values(), key=lambda run: (run.start, run.end, run.location, run.job_name)
        )

    async def _sync(self) -> None:
        async with self._lock:
            began = self._now()
            if self._since is None:
                self._since = began  # 이 뒤에 바뀐 것은 다음에 읽는다. 앞의 것은 작업마다 읽는다.
                return
            if 0 <= began - self._since < self._fresh:
                return
            changed = await self._changed(self._since - _OVERLAP)
            if changed is None:
                self._forget()
            else:
                self._merge(changed)
            self._since = began

    async def _changed(self, since: float) -> dict[_Key, list[dict[str, Any]]] | None:
        """``since`` 뒤에 바뀐 실행. 너무 많으면 ``None``이다."""
        found: dict[_Key, list[dict[str, Any]]] = {}
        cursor: str | None = None
        for _ in range(self._pages):
            data = graphql_data(await self._graphql(_CHANGED, {
                "filter": {"updatedAfter": since}, "cursor": cursor, "limit": self._page,
            }))
            runs = data.get("runs") or {}
            if runs.get("__typename") != "Runs":
                raise ValueError("바뀐 실행을 읽지 못했습니다.")
            for row in runs["results"]:
                location = (row["repositoryOrigin"] or {}).get("repositoryLocationName", "")
                found.setdefault((location, row["pipelineName"]), []).append(row)
            if len(runs["results"]) < self._page:
                return found
            cursor = runs["results"][-1]["runId"]
        return None

    def _merge(self, found: Mapping[_Key, Sequence[dict[str, Any]]]) -> None:
        for key, results in found.items():
            rows = self._rows.setdefault(key, {})
            for row in results:
                old = rows.get(row["runId"])
                # 작업마다 읽는 동안 바뀐 실행을 먼저 읽었을 수 있다. 끝난 실행은 되돌리지 않는다.
                if old is None or old["status"] not in _ENDED or row["status"] in _ENDED:
                    rows[row["runId"]] = row
            if self._past is not None:
                self._past |= _past(key, results)
            keep = {row["runId"] for row in _newest(rows.values())[:1]}
            keep.update(row["runId"] for row in self._succeeded(key))
            for run_id in rows.keys() - keep:
                del rows[run_id]

    def _succeeded(self, key: _Key) -> list[dict[str, Any]]:
        rows = self._rows.get(key, {}).values()
        return _newest(row for row in rows if row["status"] == "SUCCESS")[:self._samples]


def _newest(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dagster처럼 늦게 만든 실행부터."""
    return sorted(rows, key=lambda row: float(row["creationTime"]), reverse=True)


def _past(key: _Key, rows: Iterable[Mapping[str, Any]]) -> dict[str, PastRun]:
    return {run.run_id: run for row in rows if (run := past_run(*key, row)) is not None}
