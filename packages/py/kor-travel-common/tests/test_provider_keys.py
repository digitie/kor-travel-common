# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""외부 API 키 저장(T-520)에서 DB 종류와 관계없는 부분. PostgreSQL 시험은 tests/ops에 있다."""

from __future__ import annotations

import asyncio
import pickle
import sys
from types import SimpleNamespace

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("cryptography")
pytest.importorskip("fastapi")

from fastapi import FastAPI  # noqa: E402
from fastapi.exceptions import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pydantic import SecretStr  # noqa: E402
from sqlalchemy import Column, MetaData, String, Table, create_engine  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from kortravelcommon.provider_keys import (  # noqa: E402
    PROVIDER_KEYS_NOT_LOADED,
    AsyncProviderKeys,
    ProviderKey,
    ProviderKeyRotationError,
    ProviderKeys,
    ProviderKeyStoreError,
    ProviderKeyUnavailable,
    _runtime,
    provider_key_table,
)
from kortravelcommon.provider_keys.api import (  # noqa: E402
    PROVIDER_KEY_ERRORS,
    ProviderKeySettings,
    ProviderKeyUpdate,
    provider_key_problem,
    provider_key_settings,
)
from kortravelcommon.provider_keys.metrics import provider_keys_exposition  # noqa: E402
from kortravelcommon.secrets import SecretCipher  # noqa: E402
from kortravelcommon.web.problems import problem_exception_handler  # noqa: E402

VALUE, OTHER, ENV = "fake-provider-key-0001", "fake-provider-key-0002", "fake-environment-0003"
KEYS = [
    ProviderKey("vworld", "VWorld", "FAKE_VWORLD_KEY"),
    ProviderKey("data_go_kr", "공공데이터포털", "FAKE_DATA_KEY", env_visible=False),
]


def build(*, key: str | None = "", environment=None, **options) -> ProviderKeys:
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    table = provider_key_table(MetaData())
    table.create(engine)
    cipher = SecretCipher.from_value(
        SecretCipher.generate_key() if key == "" else key, required=False)
    return ProviderKeys(engine, table, KEYS, environment=(environment or {}).get, cipher=cipher,
                        audit=None, key_env="FAKE_ENCRYPTION_KEY", **options)


def break_reads(keys) -> None:
    def fail():
        raise OSError("connect to db.example.test failed")

    keys._read = fail


def test_table_matches_the_first_apps_and_keeps_its_names() -> None:
    metadata = MetaData(naming_convention={"ck": "ck_%(table_name)s_%(constraint_name)s"})
    table = provider_key_table(metadata)
    assert table.name == "runtime_settings"
    assert [column.name for column in table.columns] == [
        "key", "ciphertext", "hint", "updated_at", "updated_by"]
    checks = [c.name for c in table.constraints if type(c).__name__ == "CheckConstraint"]
    assert checks == ["ck_runtime_settings_ciphertext"]
    assert provider_key_table(metadata) is table
    Table("other", metadata, Column("name", String))
    with pytest.raises(ValueError):
        provider_key_table(metadata, name="other")


def test_names_are_checked_and_unique() -> None:
    with pytest.raises(ValueError):
        ProviderKey("Bad Name", "x", "X")
    with pytest.raises(ValueError):
        ProviderKeys(create_engine("sqlite://"), provider_key_table(MetaData()),
                     [KEYS[0], KEYS[0]], environment=lambda _: None, cipher=None, audit=None)


def test_construction_does_not_touch_the_database() -> None:
    engine = create_engine("sqlite:////no/such/directory/fake.db")
    keys = ProviderKeys(engine, provider_key_table(MetaData()), KEYS,
                        environment=lambda _: SecretStr(ENV), cipher=None, audit=None)
    assert not keys.loaded and not keys.read_failed
    assert keys.refresh() == frozenset()
    with pytest.raises(ProviderKeyUnavailable) as caught:
        keys.get("vworld")
    assert caught.value.code == PROVIDER_KEYS_NOT_LOADED
    with pytest.raises(KeyError):
        keys.get("unknown")


def test_failed_reads_are_retried_after_a_short_pause() -> None:
    now = 100.0
    keys = build(clock=lambda: now)
    good, calls = keys._read, []

    def fail():
        calls.append(now)
        raise OSError

    keys._read = fail
    keys.refresh()
    keys.refresh()
    assert calls == [100.0]
    now += _runtime.RETRY_SECONDS
    keys._read = good
    keys.refresh()
    assert keys.loaded


def test_limit_counts_from_the_start_of_the_read() -> None:
    now = 0.0
    keys = build(clock=lambda: now)
    read = keys._read

    def slow():
        nonlocal now
        now += 4
        return read()

    keys._read = slow
    keys.refresh()
    # 첫 읽기와 다음 읽기가 각각 4초 걸려도 30초 안에 두 번째 읽기가 끝나야 한다.
    assert _runtime.REFRESH_SECONDS == 30
    now = 24.9
    keys.refresh()
    assert now == 24.9
    now = 25.0
    keys.refresh()
    assert now == 29.0
    assert _runtime.WATCH_SECONDS + 2 * _runtime.READ_TIMEOUT_SECONDS <= _runtime.REFRESH_SECONDS


@pytest.mark.parametrize(
    ("pool_wait", "connect_time", "query_time", "finished"),
    [(1.0, 1.0, 3.0, 30.0), (2.0, 2.0, 2.0, 31.0)],
    ids=["five-seconds-total", "each-under-five-but-total-over"],
)
def test_sync_refresh_counts_pool_connection_and_query_together(
    monkeypatch, pool_wait, connect_time, query_time, finished,
) -> None:
    now = 0.0
    writer = build()
    reader = ProviderKeys(
        writer.engine, writer._table, KEYS, environment={"vworld": ENV}.get,
        cipher=writer._cipher, audit=None, clock=lambda: now,
    )
    assert reader.get("vworld") == ENV
    writer.save({"vworld": VALUE}, actor="admin")

    # 동기 engine.connect()가 반환되기 전에 풀 대기와 새 연결 수립이 모두 끝난다.
    connect = reader.engine.connect
    read_rows = _runtime._rules.read_rows

    def delayed_connect():
        nonlocal now
        now += pool_wait + connect_time
        return connect()

    def delayed_read(conn, table):
        nonlocal now
        now += query_time
        return read_rows(conn, table)

    monkeypatch.setattr(reader.engine, "connect", delayed_connect)
    monkeypatch.setattr(_runtime._rules, "read_rows", delayed_read)
    now = 24.9
    assert reader.get("vworld") == ENV
    assert now == 24.9
    now = 25.0
    # 합계가 5초를 넘어도 정상적으로 끝난 조회의 새 값을 적용한다.
    assert reader.get("vworld") == VALUE
    assert now == finished


def test_settings_bridge_blanks_first_and_keeps_environment() -> None:
    settings = SimpleNamespace(vworld=ENV, data_go_kr=None)
    keys = build(environment=vars(settings))
    keys.bind_settings(settings, secret_fields=["data_go_kr"])
    assert (settings.vworld, settings.data_go_kr) == (None, None)
    keys.refresh()
    assert settings.vworld == ENV
    keys.save({"vworld": VALUE, "data_go_kr": OTHER}, actor="admin")
    assert settings.vworld == VALUE and settings.data_go_kr.get_secret_value() == OTHER
    keys.save({"vworld": None, "data_go_kr": None}, actor="admin")
    assert (settings.vworld, settings.data_go_kr) == (ENV, None)


def test_settings_bridge_blanks_a_key_that_cannot_be_opened() -> None:
    settings = SimpleNamespace(vworld=ENV, data_go_kr=ENV)
    keys = build(environment=vars(settings))
    keys.bind_settings(settings)
    keys.save({"vworld": VALUE}, actor="admin")
    keys._cipher = None
    keys.refresh(force=True)
    assert (settings.vworld, settings.data_go_kr) == (None, ENV)
    assert keys.blocked() == {"vworld": "SECRET_KEY_MISSING"}


def test_change_callback_gets_names_and_cannot_break_reads(caplog) -> None:
    seen = []

    def on_change(changed):
        seen.append(changed)
        raise RuntimeError(VALUE)

    keys = build(on_change=on_change)
    keys.refresh()
    keys.refresh(force=True)
    keys.save({"vworld": VALUE}, actor="admin")
    assert seen == [{"vworld", "data_go_kr"}, {"vworld"}]
    assert "provider_key_on_change_failed error=RuntimeError" in caplog.text
    assert VALUE not in caplog.text


def test_failed_write_rereads_before_the_next_use() -> None:
    keys = build()
    keys.refresh()
    assert not keys._due()
    keys._audit = lambda conn, changes: (_ for _ in ()).throw(OSError("db.example.test"))
    with pytest.raises(ProviderKeyStoreError) as caught:
        keys.save({"vworld": VALUE}, actor="admin")
    assert keys._due() and "example" not in str(caught.value)
    assert caught.value.__context__ is None and keys.get("vworld") is None


def test_errors_survive_pickling_but_the_store_refuses() -> None:
    for exc in (ProviderKeyUnavailable("a", "B"), ProviderKeyStoreError("E", "55P03"),
                ProviderKeyRotationError(["a"])):
        copy = pickle.loads(pickle.dumps(exc))
        assert (str(copy), copy.code) == (str(exc), exc.code)
    with pytest.raises(TypeError):
        pickle.dumps(build())


def test_async_watch_reads_until_cancelled(monkeypatch) -> None:
    async def run() -> None:
        engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
        table = provider_key_table(MetaData())
        async with engine.begin() as conn:
            await conn.run_sync(table.create)
        keys = AsyncProviderKeys(engine, table, KEYS, environment={"vworld": ENV}.get,
                                 cipher=None, audit=None)
        reads = 0
        read = keys._read

        async def count():
            nonlocal reads
            reads += 1
            if reads == 1:
                raise OSError
            return await read()

        monkeypatch.setattr(_runtime, "WATCH_SECONDS", 0.01)
        monkeypatch.setattr(_runtime, "RETRY_SECONDS", 0.01)
        keys._read = count
        task = asyncio.create_task(keys.watch())
        async with asyncio.timeout(5):
            while reads < 3:
                await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert keys.peek("vworld") == ENV
        await engine.dispose()

    asyncio.run(run())


def test_metric_reports_reasons_without_names() -> None:
    keys = build(key=None)
    name = 'app_secret_unreadable{code="%s"} %d'

    def values():
        text = provider_keys_exposition("app", keys).decode()
        assert "# TYPE app_secret_unreadable gauge\n" in text and "vworld" not in text
        return [name % (code, 1) in text for code in (
            "SECRET_KEY_MISSING", "SECRET_DECRYPT_FAILED", PROVIDER_KEYS_NOT_LOADED)]

    assert values() == [False, False, False]  # 아직 읽어 보지 않은 것은 고장이 아니다.
    read = keys._read
    break_reads(keys)
    keys.refresh()
    assert values() == [False, False, True]
    keys._read, keys._cipher = read, SecretCipher([SecretCipher.generate_key()])
    keys.save({"vworld": VALUE}, actor="admin")
    keys._cipher = None
    keys.refresh(force=True)
    assert values() == [True, False, False]
    keys._cipher = SecretCipher([SecretCipher.generate_key()])
    keys.refresh(force=True)
    assert values() == [False, True, False]
    with pytest.raises(ValueError):
        provider_keys_exposition("Bad-Prefix", keys)


def api(keys: ProviderKeys) -> TestClient:
    app = FastAPI()
    app.add_exception_handler(HTTPException, problem_exception_handler)

    @app.get("/settings", response_model=ProviderKeySettings)
    def read():
        try:
            return provider_key_settings(keys, keys.statuses())
        except PROVIDER_KEY_ERRORS as exc:
            raise provider_key_problem(exc) from None

    @app.patch("/settings", response_model=ProviderKeySettings)
    def write(body: ProviderKeyUpdate):
        try:
            return provider_key_settings(keys, keys.save(body.provider_keys, actor="admin"))
        except PROVIDER_KEY_ERRORS as exc:
            raise provider_key_problem(exc) from None

    return TestClient(app)


def test_api_saves_clears_and_reports_state() -> None:
    keys = build(environment={"vworld": ENV})
    client = api(keys)
    body = client.patch("/settings", json={"provider_keys": {"data_go_kr": VALUE}}).json()
    assert body["writable"] is True
    first, second = body["provider_keys"]
    assert (first["key"], first["source"], first["status"]["hint"]) == ("vworld", "env", "0003")
    assert (second["source"], second["env_visible"], second["updated_by"]) == ("db", False, "admin")
    assert VALUE not in str(body)
    body = client.patch("/settings", json={"provider_keys": {"data_go_kr": None}}).json()
    assert body["provider_keys"][1]["source"] == "none"
    assert client.get("/settings").json() == body


def test_api_errors_have_codes_and_no_values() -> None:
    client = api(build(key=None))
    missing = client.patch("/settings", json={"provider_keys": {"vworld": VALUE}})
    assert (missing.status_code, missing.json()["code"]) == (503, "SECRET_KEY_MISSING")
    assert "암호화 키(FAKE_ENCRYPTION_KEY)" in missing.json()["detail"]
    wrong = client.patch("/settings", json={"provider_keys": {VALUE: VALUE}})
    assert (wrong.status_code, wrong.json()["code"]) == (422, "INVALID_PROVIDER_KEY")
    for payload in ({"provider_keys": {"vworld": [VALUE]}}, {"wrong": {"vworld": VALUE}}, [VALUE]):
        response = client.patch("/settings", json=payload)
        assert response.status_code == 422 and VALUE not in response.text
        assert response.json()["detail"][0]["type"] == "provider_keys"
    assert VALUE not in wrong.text + missing.text
    keys = build()
    break_reads(keys)
    down = api(keys).get("/settings")
    assert (down.status_code, down.json()["code"]) == (503, "PROVIDER_KEYS_UNAVAILABLE")
    assert down.headers["Retry-After"] == "5" and "example" not in down.text


def test_importing_the_core_does_not_load_web_or_models() -> None:
    import subprocess

    code = (
        "import sys, kortravelcommon.provider_keys;"
        "assert not {'fastapi', 'pydantic', 'cryptography'} & set(sys.modules)"
    )
    subprocess.run([sys.executable, "-c", code], check=True, timeout=60)
