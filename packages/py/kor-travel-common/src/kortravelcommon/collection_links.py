# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집 설명의 주소가 열리는지 보는 별도 점검. CI를 막지 않는다::

    python -m kortravelcommon.collection_links app.dagster.collections:catalog

정부 사이트는 점검 시간이나 자동 접속 차단으로 자주 실패한다. 그래서 결과를 알리기만 하고 종료
코드는 언제나 0이다. 같은 주소는 한 번만 열고 하나씩 천천히 연다. 열린다고 그 자료의 페이지라는
뜻은 아니다. 없어진 자료도 200으로 안내 화면을 돌려주는 곳이 있다.
"""

from __future__ import annotations

import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .collection_spec import CollectionCatalog, load_catalog, url_problem

__all__ = ["LinkResult", "check_links", "main"]

_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; link-check)", "Accept": "text/html,*/*"}


@dataclass(frozen=True, slots=True)
class LinkResult:
    url: str
    schedules: tuple[str, ...]
    status: int | None
    """HTTP 상태. 응답을 받지 못했으면 ``None``이다."""

    @property
    def ok(self) -> bool:
        return self.status is not None and 200 <= self.status < 400


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        if not newurl.lower().startswith("https://"):
            raise urllib.error.HTTPError(req.full_url, code, "https가 아닌 이동", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url: str) -> int | None:
    opener = urllib.request.build_opener(_HttpsOnly)
    try:
        with opener.open(urllib.request.Request(url, headers=_HEADERS), timeout=15) as response:
            return int(response.status)
    except urllib.error.HTTPError as error:
        with error:
            return error.code if error.code >= 400 else None
    except (OSError, ValueError):
        return None


def check_links(
    catalog: CollectionCatalog,
    *,
    fetch: Callable[[str], int | None] = _open,
    pause_seconds: float = 1.0,
    sleep: Callable[[float], None] = time.sleep,
) -> list[LinkResult]:
    """형식이 맞는 주소만 연다. 결과는 주소 순이다."""
    users: dict[str, set[str]] = {}
    named = [
        *((s.schedule, s) for s in catalog.specs),
        *((s.name, s) for s in (*catalog.sensors, *catalog.loops)),
    ]
    for name, spec in named:
        for value in (spec.apply_url, spec.docs_url):
            if isinstance(value, str) and url_problem(value) is None:
                users.setdefault(value, set()).add(name)
    results = []
    for index, url in enumerate(sorted(users)):
        if index:
            sleep(pause_seconds)
        results.append(LinkResult(url, tuple(sorted(users[url])), fetch(url)))
    return results


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1 or args[0].startswith("-"):
        print("사용법: python -m kortravelcommon.collection_links module:이름", file=sys.stderr)
        return 2
    results = check_links(load_catalog(args[0]))
    bad = [r for r in results if not r.ok]
    for result in bad:
        print(f"{result.status or '응답 없음'} {result.url} ({', '.join(result.schedules)})")
    print(f"주소 {len(results)}개 가운데 {len(bad)}개를 열지 못했습니다.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
