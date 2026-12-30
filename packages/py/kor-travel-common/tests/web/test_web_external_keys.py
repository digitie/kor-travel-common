# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""공개 키 의존성, 접근 로그 가림, 요청 로그, 그리고 외부 키가 내부 경로에 들어가지 못하는 것."""

from __future__ import annotations

import functools
import logging
import sys
from pathlib import Path

import pytest
from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    HTTPException,
    Request,
    WebSocket,
    WebSocketException,
)
from fastapi.testclient import TestClient
from starlette.convertors import Convertor, register_url_convertor
from starlette.endpoints import HTTPEndpoint
from starlette.responses import PlainTextResponse
from starlette.routing import Route

sys.path.insert(0, str(Path(__file__).parents[1]))

from test_external_key_runtime import KEY, OTHER, FakeDatabase, row, store, sync  # noqa: E402

from kortravelcommon.ops.request_log import RequestLogMiddleware  # noqa: E402
from kortravelcommon.service_tokens import ServiceKey  # noqa: E402
from kortravelcommon.testing.api_callers import (  # noqa: E402
    assert_external_key_stays_outside,
    internal_routes,
)
from kortravelcommon.web.access_log import (  # noqa: E402
    SecretQueryLogFilter,
    install_access_log_redaction,
)
from kortravelcommon.web.external_keys import public_api_key_dependency  # noqa: E402
from kortravelcommon.web.service_tokens import service_token_dependency  # noqa: E402

HEADER, SERVICE = "X-App-Api-Key", "X-App-Service-Token"
SENT = "service-0123456789abcdef0123456789"


class Sink:
    def __init__(self) -> None:
        self.records = []

    def submit(self, record) -> None:
        self.records.append(record)


async def build(*rows, query="key", loaded=True, callers=True, leak=False, **options):
    keys = store(FakeDatabase(*rows))
    if loaded:
        await keys.refresh()
    app, sink = FastAPI(), Sink()
    public = APIRouter(dependencies=[Depends(public_api_key_dependency(keys, header=HEADER, query=query, **options))])
    server = [ServiceKey("exports", SENT, scopes=["ops:read"], actor="service:pinvi")]
    internal = APIRouter(prefix="/internal", dependencies=[
        Depends(service_token_dependency(server, header=SERVICE, scope="ops:read"))])

    @public.get("/v1/places/{place_id}")
    async def place(place_id: str):
        return {"id": place_id}

    @internal.get("/runs/{run_id}")
    @internal.post("/runs/{run_id}")
    async def run(run_id: int):
        return {}

    @app.websocket("/internal/live")
    async def live(socket: WebSocket):
        if socket.headers.get(SERVICE) != SENT and not leak:
            raise WebSocketException(1008)
        await socket.accept()

    app.include_router(public)
    app.include_router(internal)
    if leak:
        app.include_router(public, prefix="/internal/copied")
    app.add_middleware(RequestLogMiddleware, sink=sink, client_key=b"k" * 32,
                       sample_rate=1.0, callers=callers)
    return TestClient(app), sink, keys


@sync
async def test_header_first_and_query_only_as_a_replacement():
    http, _, _ = await build(row(), row(2, OTHER))
    assert http.get("/v1/places/1", headers={HEADER: KEY}).status_code == 200
    assert http.get(f"/v1/places/1?key={KEY}").status_code == 200
    # 틀린 헤더를 주소의 맞는 키로 대신하지 않는다.
    assert http.get(f"/v1/places/1?key={KEY}", headers={HEADER: "wrong"}).status_code == 401
    assert http.get("/v1/places/1", headers=[(HEADER, KEY), (HEADER, OTHER)]).status_code == 401
    assert http.get(f"/v1/places/1?key={KEY}&key={KEY}").status_code == 401
    closed, _, _ = await build(row(), query=None)
    assert closed.get(f"/v1/places/1?key={KEY}").json()["detail"] == "API 키가 필요합니다."


@sync
async def test_status_codes_and_retry_after():
    http, _, _ = await build(row(per_minute=1), row(2, OTHER, sites=[]))
    assert http.get("/v1/places/1").status_code == 401
    assert http.get(f"/v1/places/1?key={OTHER}").status_code == 403
    assert http.get("/v1/places/1", headers={HEADER: KEY}).status_code == 200
    limited = http.get("/v1/places/1", headers={HEADER: KEY})
    assert (limited.status_code, limited.headers["Retry-After"]) == (429, "55")
    down, _, _ = await build(row(), loaded=False)
    waiting = down.get("/v1/places/1", headers={HEADER: KEY})
    assert (waiting.status_code, waiting.headers["Retry-After"]) == (503, "5")


@sync
async def test_browser_key_uses_origin_then_referer():
    http, _, _ = await build(row(sites=["https://map.example"]))
    url = f"/v1/places/1?key={KEY}"
    assert http.get(url, headers={"Origin": "https://map.example"}).status_code == 200
    assert http.get(url, headers={"Referer": "https://map.example/page"}).status_code == 200
    assert http.get(url, headers={"Origin": "https://evil.example", "Referer": "https://map.example/"}).status_code == 403
    assert http.get(url).status_code == 403


@sync
async def test_request_log_says_who_without_the_value():
    http, sink, keys = await build(row(7))
    http.get("/v1/places/123", headers={HEADER: KEY})
    http.get(f"/v1/places/123?key={KEY}")
    http.get("/internal/runs/1", headers={SERVICE: SENT})
    http.get("/internal/runs/1", headers={SERVICE: KEY})
    who = [(r["actor"], r["caller_kind"], r["caller_scopes"], r["status"]) for r in sink.records]
    assert who == [("external:7", "external", ["public:read"], 200)] * 2 + [
        ("service:pinvi", "server", ["ops:read"], 200), (None, None, None, 401)]
    assert KEY not in repr(sink.records) and SENT not in repr(sink.records)
    # 사용량에는 번호가 든 주소가 아니라 경로 틀이 남는다.
    assert [operation for _, _, operation in keys._usage] == ["/v1/places/{place_id}"]


@sync
async def test_request_log_columns_are_opt_in():
    http, sink, _ = await build(row(7), callers=False)
    http.get("/v1/places/1", headers={HEADER: KEY})
    assert sink.records[0]["actor"] == "external:7" and "caller_kind" not in sink.records[0]


@sync
async def test_external_key_cannot_enter_internal_routes():
    http, _, _ = await build(row())
    outside = lambda _method, path: path.startswith(("/v1/", "/docs", "/redoc", "/openapi"))  # noqa: E731
    options = {"public": outside, "carriers": [HEADER, SERVICE], "queries": ["key"]}
    assert internal_routes(http.app, outside) == [
        ("GET", "/internal/runs/{run_id}"), ("POST", "/internal/runs/{run_id}"), ("WEBSOCKET", "/internal/live")]
    assert assert_external_key_stays_outside(http, http.app, KEY, **options) == 3 * 5
    # 도우미 자신이 새는 경로를 잡는지 본다.
    leaking, _, _ = await build(row(), leak=True)
    with pytest.raises(AssertionError) as caught:
        assert_external_key_stays_outside(leaking, leaking.app, KEY, **options)
    assert "/internal/copied/v1/places/{place_id} (header X-App-Api-Key): 처리기가 실행됨(200)" in str(caught.value)
    assert "WEBSOCKET /internal/live" in str(caught.value) and KEY not in str(caught.value)


OPEN = {"public": lambda _method, path: path.startswith(("/docs", "/redoc", "/openapi")), "carriers": [HEADER]}


def outside(app: FastAPI, **options) -> str:
    """막혔으면 빈 글자, 아니면 알린 문구."""
    try:
        assert_external_key_stays_outside(TestClient(app, raise_server_exceptions=False), app, KEY, **{**OPEN, **options})
    except AssertionError as failed:
        assert KEY not in str(failed)
        return str(failed)
    return ""


def guard(status: int, detail: str | None = None):
    def refuse():
        raise HTTPException(status, detail)

    return [Depends(refuse)]


@pytest.mark.parametrize("status", [401, 403, 404])
@pytest.mark.parametrize("asynchronous", [True, False])
def test_a_refusal_from_the_handler_itself_is_not_a_refusal(status, asynchronous):
    """확인 없이 처리기까지 갔는데 그 자료가 없어 404인 경로."""
    app = FastAPI()

    def plain(job_id: str):
        raise HTTPException(status)

    async def waiting(job_id: str):
        raise HTTPException(status)

    app.get("/internal/jobs/{job_id}")(waiting if asynchronous else plain)
    assert f"처리기가 실행됨({status})" in outside(app)
    # 처리기 안에서 확인하는 경로라고 적으면 응답으로 본다.
    assert outside(app, checks_inside=lambda _method, path: path.startswith("/internal/jobs")) == ""


def test_a_hidden_route_must_look_exactly_like_a_missing_one():
    app = FastAPI()
    app.get("/hidden", dependencies=guard(404))(lambda: None)
    app.get("/refused", dependencies=guard(403, "안 됩니다"))(lambda: None)
    assert outside(app) == ""
    app.get("/jobs/{job_id}", dependencies=guard(404, "그런 작업이 없습니다"))(lambda job_id: None)
    assert "GET /jobs/{job_id} (header X-App-Api-Key): 없는 경로와 다른 404" in outside(app)


def test_the_address_must_reach_the_route():
    app = FastAPI()
    for path in ("/a/{job:uuid}", "/b/{n:int}/{rest:path}", "/c/{at:float}"):
        app.get(path)(lambda: None)
    found = outside(app)
    assert found.count("처리기가 실행됨") == 3 * 3 and "닿지 않습니다" not in found

    class Word(Convertor):
        regex = "[a-z]+"
        convert = to_string = staticmethod(str)

    register_url_convertor("ktword", Word())
    app = FastAPI()
    app.get("/d/{word:ktword}", dependencies=guard(401))(lambda: None)
    assert "GET /d/{word:ktword}: 만든 주소 /d/1가 이 경로에 닿지 않습니다" in outside(app)
    assert outside(app, samples={"word": "abc"}) == ""
    # 앞의 경로가 먼저 받으면 뒤의 경로를 확인한 것이 아니다.
    app = FastAPI()
    app.get("/e/{name}", dependencies=guard(401))(lambda name: None)
    app.get("/e/{name}/", dependencies=guard(401))(lambda name: None)
    app.get("/e/1", dependencies=guard(401))(lambda: None)
    assert outside(app).count("닿지 않습니다") == 1


def test_a_mount_that_cannot_be_read_is_reported():
    async def raw(scope, receive, send):
        await PlainTextResponse("열림")(scope, receive, send)

    app = FastAPI()
    app.get("/internal", dependencies=guard(401))(lambda: None)
    app.mount("/sealed", raw)
    assert "MOUNT /sealed: 안의 경로를 볼 수 없습니다" in outside(app)
    assert ("MOUNT", "/sealed") in internal_routes(app, OPEN["public"])
    assert outside(app, public=lambda method, path: (method, path) == ("MOUNT", "/sealed") or OPEN["public"](method, path)) == ""
    # 안을 볼 수 있는 앱은 안의 경로를 본다.
    inner = FastAPI(openapi_url=None)
    inner.get("/jobs")(lambda: None)
    app = FastAPI()
    app.mount("/inner", inner)
    assert "GET /inner/jobs (header X-App-Api-Key): 처리기가 실행됨(200)" in outside(app)


@pytest.mark.parametrize("method", ["HEAD", "OPTIONS"])
def test_a_route_with_only_head_or_options_is_reported(method):
    app = FastAPI()
    app.add_api_route("/ops", lambda: {}, methods=["GET", "HEAD", "OPTIONS"], dependencies=guard(401))
    assert outside(app) == "" and internal_routes(app, OPEN["public"]) == [("GET", "/ops")]
    app.add_api_route("/ops", lambda: {}, methods=[method])  # 처리기가 따로다
    assert f"{method} /ops: 이 시험이 부르지 않는 메서드만 받습니다" in outside(app)
    assert outside(app, public=lambda verb, path: verb == method or OPEN["public"](verb, path)) == ""


def test_class_and_callable_handlers_are_watched():
    class Page(HTTPEndpoint):
        async def get(self, request):
            raise HTTPException(404)

    class Handler:
        async def __call__(self):
            raise HTTPException(404)

    app = FastAPI()
    app.router.routes.append(Route("/page", Page))
    app.get("/handler")(Handler())
    app.get("/partial")(functools.partial(Handler()))
    found = outside(app)
    assert all(f"GET {path} (header X-App-Api-Key): 처리기가 실행됨(404)" in found for path in ("/page", "/handler", "/partial"))


@sync
async def test_openapi_shows_both_ways_only_when_named():
    http, _, _ = await build(row())
    assert "security" not in http.get("/openapi.json").json()["paths"]["/v1/places/{place_id}"]["get"]
    http, _, _ = await build(row(), scheme_name="PublicApiKey")
    spec = http.get("/openapi.json").json()
    schemes = spec["components"]["securitySchemes"]
    assert (schemes["PublicApiKey"]["in"], schemes["PublicApiKeyQuery"]["in"]) == ("header", "query")
    assert spec["paths"]["/v1/places/{place_id}"]["get"]["security"] == [{"PublicApiKey": []}, {"PublicApiKeyQuery": []}]


def test_access_log_hides_the_key_in_the_address():
    install_access_log_redaction()
    install_access_log_redaction()
    for name in ("uvicorn.access", "uvicorn.error", "httpx"):
        assert sum(isinstance(f, SecretQueryLogFilter) for f in logging.getLogger(name).filters) == 1
    try:
        lines = []
        handler = logging.Handler()
        handler.emit = lambda record: lines.append((record.getMessage(), record.args, record.exc_text))
        logger = logging.getLogger("uvicorn.access")
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        # uvicorn이 쓰는 모양 그대로
        logger.info('%s - "%s %s HTTP/%s" %d', "192.0.2.1:5", "GET", f"/v1/places?key={KEY}&q=a", "1.1", 200)
        logger.info('%s - "%s %s HTTP/%s" %d', "192.0.2.1:5", "GET", f"/v1/places?q=a&KEY={KEY}", "1.1", 200)
        logger.info('%s - "%s %s HTTP/%s" %d', "192.0.2.1:5", "GET", "/v1/places?q=a", "1.1", 200)
        try:
            raise RuntimeError(f"GET /v1/places?key={KEY}")
        except RuntimeError:
            logger.exception("실패")
        assert len(lines) == 4 and KEY not in repr(lines)
        assert lines[0][1][4] == 200 and len(lines[0][1]) == 5
        assert "q=a" in lines[0][0] and lines[2][0].endswith('"GET /v1/places?q=a HTTP/1.1" 200')
    finally:
        logger.removeHandler(handler)
        for name in ("uvicorn.access", "uvicorn.error", "httpx"):
            for item in list(logging.getLogger(name).filters):
                logging.getLogger(name).removeFilter(item)


@pytest.mark.parametrize("scheme", [None, "External"])
@sync
async def test_blank_headers_cannot_hide_duplicates_behind_a_query(scheme):
    http, _, keys = await build(row(per_day=1), scheme_name=scheme)
    url = f"/v1/places/1?key={KEY}"
    for pair in (("", ""), (" ", "\t"), ("", KEY), (KEY, ""), ("wrong", "wrong")):
        response = http.get(url, headers=[(HEADER, value) for value in pair])
        assert response.status_code == 401
        assert response.json()["detail"] == "API 키는 하나만 보내야 합니다."
    assert keys._results["duplicate"] == 5
    assert http.get(url, headers={HEADER: " "}).status_code == 200
    assert http.get(url, headers={HEADER: ""}).status_code == 429


@sync
@pytest.mark.parametrize("service,short,alias", [
    ("map", "M", "X-Kor-Travel-Map-Api-Key"), ("geo", "G", None),
    ("concierge", "C", "X-API-Key"), ("forest", "F", None),
    ("transport", "T", None), ("weather", "W", None),
])
async def test_external_read_policy(service, short, alias):
    from kortravelcommon.external_keys.runtime import ApiKeyRejected
    from kortravelcommon.web.external_keys import ExternalReadPolicy, public_api_key_rejection

    keys = store(FakeDatabase(row(sites=[]), row(2, OTHER, sites=["https://map.example"])))
    await keys.refresh()
    app = FastAPI()
    policy = ExternalReadPolicy(service, frozenset({"/v1/places/{place}"}))
    header = f"X-KT{short}-API-Key"
    assert policy.header == header

    async def authorize(request: Request):
        try:
            caller = policy.check(request, keys)
        except ApiKeyRejected as exc:
            raise public_api_key_rejection(exc) from None
        assert policy.presented(request) and caller is request.state.caller

    for path in ["/v1/places/{place}", "/v1/places/{place}/admin"]:
        app.add_api_route(path, authorize, methods=["GET", "HEAD", "POST", "DELETE"])
    url = "/v1/places/1"
    origin = ("origin", "https://map.example")
    with TestClient(app) as http:
        for method in (http.get, http.head):
            assert method(url, headers={header: KEY}).status_code == 200
            assert method(url, params={"key": OTHER}, headers=[origin]).status_code == 200
        assert http.get(url, params={"key": OTHER}, headers={"referer": "https://map.example/x"}).status_code == 200
        for field, bad in (
            ("origin", "https://map.example/path"),
            ("origin", "https://map.example:"),
            ("referer", "https://map.example:/path"),
            ("origin", "https://map.example?x=1"),
            ("origin", "https://map.example\\other"),
            ("referer", "https://map.example\\other"),
        ):
            assert http.get(url, params={"key": OTHER}, headers={field: bad}).status_code == 403
        assert http.get(url, headers={header: OTHER}).status_code == 403
        assert http.get(url).status_code == 401
        assert http.get(url, params={"key": OTHER}).status_code == 403
        assert http.get(url, params={"key": KEY}, headers=[origin]).status_code == 403
        assert http.get(url, params={"key": OTHER}, headers=[origin, origin]).status_code == 403
        assert http.get(url, params={"key": OTHER}, headers=[origin, (header, "")]).status_code == 401
        assert http.get(url, params={"key": OTHER}, headers=[origin, (header, OTHER)]).status_code == 401
        assert http.get(url, params=[("key", OTHER), ("key", OTHER)], headers=[origin]).status_code == 401
        assert http.get(url, headers=[(header, KEY), (header, KEY)]).status_code == 401
        if alias:
            assert http.get(url, headers={alias: KEY}).status_code == 200
            assert http.get(url, headers={header: KEY, alias: KEY}).status_code == 401
        for method in (http.post, http.delete):
            assert method(url, headers={header: KEY}).status_code == 403
            assert method(url, params={"key": OTHER}, headers=[origin]).status_code == 403
        assert http.get(f"{url}/admin", headers={header: KEY}).status_code == 403


@sync
@pytest.mark.parametrize("legacy", [True, False])
async def test_read_policy_never_promotes_an_old_server_key_to_browser(legacy):
    from test_external_key_runtime import digest

    from kortravelcommon.external_keys.runtime import ApiKeyRejected
    from kortravelcommon.web.external_keys import ExternalReadPolicy

    db = FakeDatabase(row()) if legacy else FakeDatabase()
    keys = store(db, fallback_sha256=[digest(KEY)])
    await keys.refresh()
    policy = ExternalReadPolicy("geo", frozenset({"/read"}))
    scope = {"type": "http", "method": "GET", "route": Route("/read", lambda _: None)}
    with pytest.raises(ApiKeyRejected) as exc:
        policy.check(Request({**scope, "headers": [], "query_string": f"key={KEY}".encode()}), keys)
    assert exc.value.reason == "query"
    policy.check(Request({**scope, "headers": [(b"x-ktg-api-key", KEY.encode())], "query_string": b""}), keys)


@sync
async def test_geo_post_read_requires_header_and_exact_route():
    from kortravelcommon.external_keys.runtime import ApiKeyRejected
    from kortravelcommon.web.external_keys import ExternalReadPolicy

    keys = store(FakeDatabase(row(sites=[]), row(2, OTHER, sites=["https://map.example"])))
    await keys.refresh()
    policy = ExternalReadPolicy("geo", frozenset(), header_read_posts=frozenset({"/v2/search"}))
    scope = {"type": "http", "method": "POST", "route": Route("/v2/search", lambda _: None)}
    header = {"headers": [(b"x-ktg-api-key", KEY.encode())], "query_string": b""}
    policy.check(Request({**scope, **header}), keys)
    with pytest.raises(ApiKeyRejected) as exc:
        policy.check(Request({**scope, "headers": [(b"origin", b"https://map.example")],
                              "query_string": f"key={OTHER}".encode()}), keys)
    assert exc.value.reason == "query"
    with pytest.raises(ApiKeyRejected) as exc:
        policy.check(Request({**scope, **header, "route": Route("/v2/write", lambda _: None)}), keys)
    assert exc.value.reason == "scope"
