# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 콘솔 공용 프리미티브(extra `ops`) — 설계 `docs/architecture/ops-console.md`, ADR-022·023.

하위 모듈을 eager import하지 않는다. `kortravelcommon.ops.redaction`·`signature`·`ticket`·
`cursor`·`actions`는 표준 라이브러리만, `models`는 pydantic, `live`·`dagster_bridge`·`events`
런타임 도우미는 FastAPI·SQLAlchemy(asyncio)를 쓴다.
"""
