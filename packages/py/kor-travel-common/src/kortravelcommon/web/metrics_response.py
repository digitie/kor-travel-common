# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""기본 또는 앱 전용 레지스트리의 동기 노출(extra web·prometheus)."""

from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, CollectorRegistry, generate_latest
from starlette.responses import Response

__all__ = ["metrics_response"]


def metrics_response(registry: CollectorRegistry = REGISTRY) -> Response:
    """앱에서 인증과 값 갱신을 마친 뒤 호출한다. 라우트 등록과 캐시는 하지 않는다."""
    return Response(content=generate_latest(registry), media_type=CONTENT_TYPE_LATEST)
