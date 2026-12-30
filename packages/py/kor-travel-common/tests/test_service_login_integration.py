# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Service login against disposable PG18. Put PG18 tools on PATH, run as non-root."""

import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from sqlalchemy import URL

pytestmark = pytest.mark.pg
STORES = {"transport": "fuel_ev_auth", "forest": "forest_auth"}
API = {
    "transport": "https://fuel-api.digitie.mywire.org",
    "forest": "https://fr-api.digitie.mywire.org",
}
CALLBACK = "/auth/oauth/google/callback"
ORIGINS = {
    "fuel": "https://fuel.digitie.mywire.org",
    "parking": "https://pr.digitie.mywire.org",
    "ev": "https://ev.digitie.mywire.org",
    "forest": "https://fr.digitie.mywire.org",
}
ANDROID = "fuel-android"
CLIENTS = (*ORIGINS, ANDROID)


@pytest.fixture(scope="module")
def cluster():
    for tool in ("initdb", "pg_ctl", "psql"):
        if not shutil.which(tool) or " 18." not in subprocess.check_output(
            [tool, "--version"], text=True
        ):
            pytest.skip("requires PostgreSQL 18 tools on PATH")
    if not hasattr(os, "geteuid") or os.geteuid() == 0:
        pytest.skip("initdb requires a non-root Unix user")
    sql = Path(__file__).resolve().parents[1] / "src/kortravelcommon/service_login/sql"
    with tempfile.TemporaryDirectory(prefix="ktpg-") as sock:
        data = Path(sock) / "data"
        env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}

        def run(*args):
            return subprocess.run(
                args, env=env, check=True, text=True, stdout=subprocess.PIPE
            ).stdout.strip()

        def query(db, *args, user="test_admin"):
            return run(
                "psql",
                "-XAtw",
                "-v",
                "ON_ERROR_STOP=1",
                "-h",
                sock,
                "-p",
                "5432",
                "-U",
                user,
                "-d",
                db,
                *args,
            )

        run("initdb", "-D", data, "-U", "test_admin", "-A", "trust", "--no-locale", "-E", "UTF8")
        run(
            "pg_ctl",
            "-D",
            data,
            "-l",
            data / "server.log",
            "-o",
            f"-k '{sock}' -h '' -p 5432",
            "-w",
            "start",
        )
        try:
            for db in STORES.values():
                for _ in range(2):
                    query("postgres", "-v", f"auth_store={db}", "-f", sql / "provision.sql")
            yield sock, query
        finally:
            run("pg_ctl", "-D", data, "-m", "fast", "-w", "stop")


def test_roles_cannot_connect_to_sibling_store(cluster):
    _, query = cluster
    for db in STORES.values():
        assert query(db, "-c", "SELECT current_user", user=db) == db
        other = next(name for name in STORES.values() if name != db)
        with pytest.raises(subprocess.CalledProcessError):
            query(other, "-c", "SELECT 1", user=db)


def group(app):
    return "forest" if app == "forest" else "transport"


def gateway(app):
    return {} if app == "forest" else {"X-KT-Login-Callback": "fuel" if app == ANDROID else app}


def redirect(app):
    return (
        ORIGINS["fuel" if app == ANDROID else app].replace(".digitie.", "-api.digitie.") + CALLBACK
    )


def origin(app):
    return {} if app == ANDROID else {"Origin": ORIGINS[app]}


def destination(app):
    return "digitie-fuel://oauth?" if app == ANDROID else ORIGINS[app] + "/#"


def credential(app, value):
    if app == ANDROID:
        return {"Authorization": "Bearer " + value}
    return {"Cookie": f"__Host-kt-{app}={value}"}


def proof(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")


def failure(response, status=401):
    assert response.status_code == status and not response.content
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers and "location" not in response.headers


class Provider:
    def __init__(self):
        self.codes = {}
        self.profile = {"sub": "test-sub", "email": "map@example.com", "email_verified": True}
        self.requests = []

    async def respond(self, request):
        self.requests.append(request.url.host)
        if str(request.url) == "https://oauth2.googleapis.com/token":
            assert request.method == "POST"
            form = parse_qs(request.content.decode())
            code = form["code"][0]
            if code == "outage":
                raise httpx.ConnectError("provider unavailable")
            app, challenge = self.codes.pop(code)
            service = group(app)
            assert form["redirect_uri"] == [redirect(app)]
            assert form["client_id"] == [service + ".example.com"]
            assert form["grant_type"] == ["authorization_code"]
            if proof(form["code_verifier"][0]) != challenge:
                return httpx.Response(400)
            value = "synthetic"
            return httpx.Response(200, json={"access_token": value})
        if str(request.url) != "https://openidconnect.googleapis.com/v1/userinfo":
            pytest.fail("unexpected outbound HTTP request")
        assert request.headers["authorization"] == "Bearer synthetic"
        return httpx.Response(200, json=self.profile)


@pytest.fixture
def provider(monkeypatch):
    google = Provider()

    async def intercept(self, request):
        return await google.respond(request)

    def block(self, request):
        pytest.fail("unexpected synchronous outbound HTTP request")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", intercept)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", block)
    return google


@pytest.fixture
def configured(cluster, monkeypatch, provider):
    sock, query = cluster
    for service, db in STORES.items():
        query(db, "-c", "TRUNCATE map_auth.grants, map_auth.users, map_auth.rate_limit_buckets")
        prefix = service.upper() + "_MAP_AUTH_"
        monkeypatch.delenv(prefix + "DOMAIN", raising=False)
        monkeypatch.setenv(
            prefix + "DATABASE_URL",
            URL.create(
                "postgresql+asyncpg",
                db,
                secrets.token_urlsafe(),
                database=db,
                query={"host": str(sock)},
            ).render_as_string(hide_password=False),
        )
        monkeypatch.setenv(prefix + "GOOGLE_CLIENT_ID", service + ".example.com")
        monkeypatch.setenv(prefix + "GOOGLE_CLIENT_SECRET", secrets.token_urlsafe())
        monkeypatch.setenv(prefix + "PKCE_SECRET", secrets.token_urlsafe())


def application(service):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from kortravelcommon.service_login import install

    app = FastAPI()

    @app.middleware("http")
    async def downstream(request, call_next):
        assert not request.url.path.startswith(("/map-auth/", CALLBACK))
        return await call_next(request)

    @app.get("/health")
    def health():
        return {"ok": True}

    install(app, group=service)
    return TestClient(app, base_url=API[service], follow_redirects=False)


@pytest.fixture
def clients(configured):
    with ExitStack() as stack:
        apps = {key: stack.enter_context(application(key)) for key in STORES}
        yield {app: apps[group(app)] for app in CLIENTS}


def start(client, provider, app, remember=True):
    verifier = secrets.token_urlsafe(32)
    result = client.post(
        f"/map-auth/{app}/start",
        headers=origin(app),
        json={"code_challenge": proof(verifier), "remember_me": remember},
    )
    assert result.status_code == 200 and set(result.json()) == {"authorize_url"}
    assert result.headers["cache-control"] == "no-store" and not result.cookies
    url = urlsplit(result.json()["authorize_url"])
    assert (url.scheme, url.netloc) == ("https", "accounts.google.com")
    params = parse_qs(url.query)
    assert params["redirect_uri"] == [redirect(app)]
    assert params["client_id"] == [group(app) + ".example.com"]
    assert params["scope"] == ["openid email"] and params["code_challenge_method"] == ["S256"]
    assert params["code_challenge"] != [proof(verifier)] and verifier not in url.query
    code = secrets.token_urlsafe(32)
    provider.codes[code] = app, params["code_challenge"][0]
    return {"state": params["state"][0], "code": code}, verifier


def ticket(client, provider, app, remember=True):
    params, verifier = start(client, provider, app, remember)
    result = client.get(
        CALLBACK,
        params={**params, "return_to": "https://ignored.invalid"},
        headers={**gateway(app), "X-Forwarded-Host": "ignored.invalid"},
    )
    assert result.status_code == 303 and not result.cookies
    assert result.headers["referrer-policy"] == "no-referrer"
    assert result.headers["cache-control"] == "no-store"
    match = re.fullmatch(
        re.escape(destination(app)) + r"map_code=([A-Za-z0-9_-]{43})", result.headers["location"]
    )
    assert match and params["code"] not in provider.codes
    replay = client.get(CALLBACK, params=params, headers=gateway(app))
    assert replay.headers["location"] == destination(app) + "map_error=denied"
    return {"code": match[1], "code_verifier": verifier}


def exchange(client, app, body):
    return client.post(f"/map-auth/{app}/exchange", headers=origin(app), json=body)


def login(client, app, body, remember=True):
    result = exchange(client, app, body)
    assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
    payload = result.json()
    if app == ANDROID:
        assert "set-cookie" not in result.headers
        value = payload.pop("token")
    else:
        cookie = result.headers["set-cookie"].lower()
        assert all(x in cookie for x in ("secure", "httponly", "path=/", "samesite=lax"))
        assert "domain=" not in cookie
        if remember:
            assert "max-age=2592000" in cookie
        else:
            assert "max-age" not in cookie and "expires=" not in cookie
        assert list(result.cookies) == [f"__Host-kt-{app}"]
        value = result.cookies[f"__Host-kt-{app}"]
        client.cookies.clear()
    assert payload == {"authenticated": True, "remember_me": remember}
    return value


@pytest.mark.parametrize("app", CLIENTS)
@pytest.mark.parametrize("remember", [False, True])
def test_round_trip(clients, provider, cluster, app, remember):
    client = clients[app]
    body = ticket(client, provider, app, remember)
    for other in CLIENTS:
        if other != app:
            failure(exchange(clients[other], other, body))
    failure(exchange(client, app, {**body, "code_verifier": secrets.token_urlsafe(32)}))
    value = login(client, app, body, remember)
    failure(exchange(client, app, body))
    headers = credential(app, value)
    path = f"/map-auth/{app}/"
    session = client.get(path + "session", headers=headers)
    assert session.json() == {"authenticated": True, "remember_me": remember}
    assert session.headers["cache-control"] == "no-store"
    assert client.get(path + "check", headers=headers).status_code == 204
    for other in CLIENTS:
        if other != app:
            failure(
                clients[other].get(f"/map-auth/{other}/check", headers=credential(other, value))
            )

    _, query = cluster
    db = STORES[group(app)]
    row = query(
        db,
        "-c",
        """
        SELECT client, digest, round(extract(epoch FROM expires_at - last_login_at))
        FROM map_auth.grants JOIN map_auth.users ON user_id=id WHERE kind='session'
    """,
    )
    name, digest, seconds = row.split("|")
    assert name == app and digest == hashlib.sha256(value.encode()).hexdigest()
    assert abs(int(seconds) - (2592000 if remember else 43200)) < 5

    result = client.post(path + "logout", headers={**headers, **origin(app)}, json={})
    assert result.status_code == 204 and not result.content
    if app == ANDROID:
        assert "set-cookie" not in result.headers
    else:
        assert "Max-Age=0" in result.headers["set-cookie"]
    for route in ("session", "check"):
        failure(client.get(path + route, headers=headers))
    assert query(db, "-c", "SELECT count(*) FROM map_auth.grants") == "0"


def test_shared_user_independent_sessions_and_android_exception(clients, provider, cluster):
    _, query = cluster
    tokens = {}
    for app, client in clients.items():
        tokens[app] = login(client, app, ticket(client, provider, app))

    users = "SELECT id FROM map_auth.users WHERE google_sub='test-sub'"
    grants = "SELECT user_id FROM map_auth.grants WHERE kind='session'"
    transport = query("fuel_ev_auth", "-c", users)
    forest = query("forest_auth", "-c", users)
    assert transport and forest and transport != forest
    assert query("fuel_ev_auth", "-c", grants).splitlines() == [transport] * 4
    assert query("forest_auth", "-c", grants) == forest

    fuel = clients["fuel"]
    mobile = credential(ANDROID, tokens[ANDROID])
    web = credential("fuel", tokens["fuel"])
    assert fuel.get("/map-auth/fuel/check", headers=mobile).status_code == 204
    failure(fuel.get("/map-auth/fuel/session", headers=mobile))
    failure(fuel.post("/map-auth/fuel/logout", headers={**mobile, **origin("fuel")}, json={}))
    for other in ("ev", "parking", "forest"):
        failure(clients[other].get(f"/map-auth/{other}/check", headers=mobile))
    for headers in [
        {**web, **mobile},
        {"Cookie": web["Cookie"] + "; " + web["Cookie"]},
        {"Cookie": "pinvi_access=" + tokens["fuel"]},
        {**web, **origin("ev")},
    ]:
        failure(fuel.get("/map-auth/fuel/check", headers=headers))
    for headers in [web, {**web, **origin("ev")}]:
        failure(fuel.post("/map-auth/fuel/logout", headers=headers, json={}))
    assert fuel.get("/map-auth/fuel/check", headers=web).status_code == 204
    result = fuel.post("/map-auth/fuel/logout", headers={**web, **origin("fuel")}, json={})
    assert result.status_code == 204
    failure(fuel.get("/map-auth/fuel/check", headers=web))
    for other in ("ev", "parking", ANDROID, "forest"):
        response = clients[other].get(
            f"/map-auth/{other}/check", headers=credential(other, tokens[other])
        )
        assert response.status_code == 204


@pytest.mark.parametrize("app", CLIENTS)
def test_wrong_service_cannot_start_or_consume_state(clients, provider, app):
    wrong = clients["fuel" if app == "forest" else "forest"]
    body = {"remember_me": True, "code_challenge": proof("test")}
    failure(wrong.post(f"/map-auth/{app}/start", json=body, headers=origin(app)))
    params, _ = start(clients[app], provider, app)
    failure(wrong.get(CALLBACK, params=params))
    assert not provider.requests
    result = clients[app].get(CALLBACK, params=params, headers=gateway(app))
    assert result.headers["location"].startswith(destination(app) + "map_code=")


@pytest.mark.parametrize("app", ["ev", "parking", "forest", ANDROID])
@pytest.mark.parametrize("reason", ["consent", "unverified", "outage", "duplicate"])
def test_denial_consumes_state_without_login(clients, provider, cluster, app, reason):
    client = clients[app]
    params, _ = start(client, provider, app)
    attempt = params.copy()
    if reason == "consent":
        attempt["error"] = "access_denied"
    elif reason == "unverified":
        provider.profile["email_verified"] = False
    elif reason == "outage":
        attempt["code"] = "outage"
    else:
        attempt["code"] = [params["code"], "duplicate"]
    for values in (attempt, params):
        result = client.get(CALLBACK, params=values, headers=gateway(app))
        assert result.status_code == 303 and not result.cookies
        assert result.headers["location"] == destination(app) + "map_error=denied"
        provider.profile["email_verified"] = True
    assert len(provider.requests) == {"unverified": 2, "outage": 1}.get(reason, 0)
    _, query = cluster
    for db in STORES.values():
        for table in ("users", "grants"):
            assert query(db, "-c", f"SELECT count(*) FROM map_auth.{table}") == "0"


def test_origin_and_validation_fail_closed(clients):
    client = clients["fuel"]
    body = {"code_challenge": proof("test"), "remember_me": True}
    path = "/map-auth/fuel/start"
    for headers in [{}, origin("ev"), [("Origin", ORIGINS["fuel"])] * 2]:
        failure(client.post(path, json=body, headers=headers))
    failure(client.post("/map-auth/fuel-android/start", json=body, headers=origin("fuel")))
    for update in [
        {"return_to": "https://ignored.invalid"},
        {"remember_me": "true"},
        {"code_challenge": "short"},
    ]:
        failure(client.post(path, json={**body, **update}, headers=origin("fuel")), 422)
    result = client.options(path, headers=origin("fuel"))
    assert result.status_code == 204 and "access-control-allow-origin" not in result.headers


def test_expired_grants(clients, provider, cluster):
    _, query = cluster
    client = clients["ev"]

    def expire():
        query("fuel_ev_auth", "-c", "UPDATE map_auth.grants SET expires_at=now()-interval '1s'")

    params, _ = start(client, provider, "ev")
    expire()
    response = client.get(CALLBACK, params=params, headers=gateway("ev"))
    assert response.headers["location"] == destination("ev") + "map_error=denied"
    assert not provider.requests
    body = ticket(client, provider, "ev")
    expire()
    failure(exchange(client, "ev", body))
    token = login(client, "ev", ticket(client, provider, "ev"))
    expire()
    failure(client.get("/map-auth/ev/check", headers=credential("ev", token)))


@pytest.mark.parametrize("fault", ["missing", "wrong_store"])
def test_bad_config_is_local(configured, monkeypatch, provider, fault):
    key = "TRANSPORT_MAP_AUTH_DATABASE_URL"
    if fault == "missing":
        monkeypatch.delenv(key)
    else:
        monkeypatch.setenv(key, os.environ["FOREST_MAP_AUTH_DATABASE_URL"])
    with application("transport") as fuel, application("forest") as forest:
        assert fuel.get("/health").json() == {"ok": True}
        failure(
            fuel.post(
                "/map-auth/fuel/start",
                json={"code_challenge": proof("test"), "remember_me": True},
                headers=origin("fuel"),
            ),
            503,
        )
        token = login(forest, "forest", ticket(forest, provider, "forest"))
        headers = credential("forest", token)
        assert forest.get("/map-auth/forest/check", headers=headers).status_code == 204


@pytest.fixture(scope="module")
def node_with_typescript():
    """Only the UI contract cases need Node. CI can use Node 24+ without npm install."""
    node = shutil.which("node")
    if (
        not node
        or subprocess.run(
            [node, "-e", "process.exit(process.features.typescript ? 0 : 1)"], timeout=10
        ).returncode
    ):
        pytest.skip("UI integration requires node on PATH with native TypeScript enabled")
    return node


@pytest.mark.parametrize("app", CLIENTS)
@pytest.mark.parametrize("remember", [True, False])
def test_workspace_login_client(node_with_typescript, clients, provider, app, remember):
    """No web server. Node sends real login-client.ts requests to the ASGI test client."""
    script = Path(__file__).with_name("service_login_client.mjs")
    client = clients[app]
    command = [node_with_typescript, script, app, API[group(app)], str(remember).lower()]
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as proc:
        statuses = []
        try:
            for line in proc.stdout:
                request = json.loads(line)
                if "authorize" in request:
                    params = parse_qs(urlsplit(request["authorize"]).query)
                    assert params["redirect_uri"] == [redirect(app)]
                    code = secrets.token_urlsafe(32)
                    provider.codes[code] = app, params["code_challenge"][0]
                    result = client.get(
                        CALLBACK,
                        headers=gateway(app),
                        params={"state": params["state"][0], "code": code},
                    )
                    assert result.status_code == 303
                    prefix = destination(app) + "map_code="
                    assert result.headers["location"].startswith(prefix)
                    reply = {"code": result.headers["location"].removeprefix(prefix)}
                else:
                    headers = request["headers"]
                    if request["method"] == "POST":
                        headers.update(origin(app))
                    response = client.request(
                        request["method"],
                        request["url"],
                        headers=headers,
                        content=request.get("body"),
                    )
                    statuses.append(response.status_code)
                    reply = {
                        "status": response.status_code,
                        "data": response.json() if response.content else None,
                    }
                print(json.dumps(reply), file=proc.stdin, flush=True)
            assert proc.wait(timeout=5) == 0
            assert statuses == [200, 200, 200, 204, 401]
        finally:
            if proc.poll() is None:
                proc.kill()


def test_concurrent_callback_and_exchange_have_one_winner(clients, provider, cluster):
    client = clients[ANDROID]
    params, verifier = start(client, provider, ANDROID)
    with ThreadPoolExecutor(max_workers=2) as pool:
        callbacks = [
            pool.submit(client.get, CALLBACK, params=params, headers=gateway(ANDROID))
            for _ in range(2)
        ]
        results = [future.result(timeout=10) for future in callbacks]
        assert all(response.status_code == 303 for response in results)
        targets = [response.headers["location"] for response in results]
        targets.remove(destination(ANDROID) + "map_error=denied")
        prefix = destination(ANDROID) + "map_code="
        assert targets[0].startswith(prefix)
        assert provider.requests == ["oauth2.googleapis.com", "openidconnect.googleapis.com"]
        body = {"code": targets[0].removeprefix(prefix), "code_verifier": verifier}
        attempts = [pool.submit(exchange, client, ANDROID, body) for _ in range(2)]
        assert sorted(f.result(timeout=10).status_code for f in attempts) == [200, 401]
    _, query = cluster
    assert query("fuel_ev_auth", "-c", "SELECT kind FROM map_auth.grants") == "session"


def test_store_failure_does_not_authorize_or_break_forest(clients, provider, cluster):
    _, query = cluster
    fuel, forest = clients["fuel"], clients["forest"]
    web = credential("fuel", login(fuel, "fuel", ticket(fuel, provider, "fuel")))
    other = credential("forest", login(forest, "forest", ticket(forest, provider, "forest")))
    query("fuel_ev_auth", "-c", "REVOKE SELECT ON map_auth.grants FROM fuel_ev_auth")
    try:
        for route in ("check", "session"):
            failure(fuel.get("/map-auth/fuel/" + route, headers=web), 503)
        assert forest.get("/map-auth/forest/check", headers=other).status_code == 204
    finally:
        query("fuel_ev_auth", "-c", "GRANT SELECT ON map_auth.grants TO fuel_ev_auth")
    assert fuel.get("/map-auth/fuel/check", headers=web).status_code == 204


@pytest.mark.parametrize("app", ["fuel", "ev", "parking", ANDROID])
def test_wrong_transport_gateway_preserves_state(clients, provider, app):
    client = clients[app]
    params, _ = start(client, provider, app)
    for other in ({}, gateway("ev" if app != "ev" else "parking"), list(gateway(app).items()) * 2):
        failure(client.get(CALLBACK, params=params, headers=other))
    assert not provider.requests
    result = client.get(CALLBACK, params=params, headers=gateway(app))
    assert result.headers["location"].startswith(destination(app) + "map_code=")


@pytest.mark.parametrize("remember", [True, False])
def test_android_native_account_and_single_use(clients, provider, cluster, monkeypatch, remember):
    from kortravelcommon.service_login import native
    from kortravelcommon.service_login.google import Identity

    android = clients[ANDROID]
    root = "/map-auth/fuel-android/"
    client = clients["fuel"]
    login(client, "fuel", ticket(client, provider, "fuel"))
    for app in ORIGINS:
        failure(
            clients[app].post(
                f"/map-auth/{app}/native-start", headers=origin(app), json={"remember_me": remember}
            )
        )
    response = android.post(root + "native-start", json={"remember_me": remember})
    assert response.status_code == 200
    start_data = response.json()
    assert start_data["client_id"] == "transport.example.com"
    calls = []

    async def identity(value, *, client_id, nonce):
        calls.append(1)
        assert value == "synthetic" and client_id == start_data["client_id"]
        assert nonce == start_data["nonce"]
        return Identity("test-sub", "user@example.com")

    monkeypatch.setattr(native, "verify_google_id_token", identity)
    value = "synthetic"
    body = dict(nonce=start_data["nonce"], id_token=value)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(lambda _: android.post(root + "native-exchange", json=body), range(2))
        )
    assert sorted(r.status_code for r in results) == [200, 401]
    assert calls == [1]
    data = next(r.json() for r in results if r.status_code == 200)
    assert data["remember_me"] is remember
    headers = credential(ANDROID, data["token"])
    assert android.get(root + "session", headers=headers).status_code == 200
    assert android.post(root + "logout", headers=headers, json={}).status_code == 204
    failure(android.get(root + "session", headers=headers))
    _, query = cluster
    assert query("fuel_ev_auth", "-c", "select count(*) from map_auth.users") == "1"
