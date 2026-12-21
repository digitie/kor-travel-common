# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("prometheus_client")

from fastapi import Depends, FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from prometheus_client import (  # noqa: E402
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Gauge,
    generate_latest,
)
from starlette.responses import Response  # noqa: E402

from kortravelcommon.web.metrics_auth import bearer_metrics_dependency  # noqa: E402
from kortravelcommon.web.metrics_response import metrics_response  # noqa: E402


def test_registry_exposition_preserves_bytes_and_runs_only_after_authorization():
    registry = CollectorRegistry()
    gauge = Gauge("test_requests", "요청", registry=registry)
    app = FastAPI()
    calls = []
    credential = "t" * 40

    @app.get("/metrics", dependencies=[Depends(bearer_metrics_dependency(credential))])
    def endpoint():
        calls.append(True)
        return metrics_response(registry)

    client = TestClient(app)
    assert client.get("/metrics").status_code == 401
    assert not calls
    for value in (0, 7):
        gauge.set(value)
        actual = client.get("/metrics", headers={"Authorization": "Bearer " + credential})
        expected = Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)
        assert actual.status_code == 200
        assert actual.content == expected.body
        assert actual.headers["content-type"] == expected.headers["content-type"]
    assert len(calls) == 2


def test_default_registry_is_used_only_when_omitted(monkeypatch):
    from prometheus_client import REGISTRY

    from kortravelcommon.web import metrics_response as module

    seen = []

    def render(registry):
        seen.append(registry)
        return b""

    monkeypatch.setattr(module, "generate_latest", render)
    assert metrics_response().body == b""
    assert seen == [REGISTRY]
