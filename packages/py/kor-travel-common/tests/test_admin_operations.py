# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import asyncio
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta

import pytest

from kortravelcommon.admin_checks import CheckRegistry
from kortravelcommon.mcp_tokens import issue_token
from kortravelcommon.rotation import (
    Credential,
    RotationError,
    change_password,
    rotate_key,
    verification_keys,
)


def test_checks():
    async def ok():
        return True

    async def fail():
        raise RuntimeError("private")

    async def run():
        checks = {
            "db": ok,
            "bad": fail,
            "slow": lambda: asyncio.sleep(1),
            "missing": lambda: asyncio.sleep(0),
            "raw": lambda: asyncio.sleep(0, "private"),
        }
        registry = CheckRegistry(checks, timeout_seconds=0.05)
        checks["extra"] = ok
        for name in ["extra", "http://localhost"]:
            with pytest.raises(KeyError):
                await registry.run(name)
        for name, status in zip(
            checks, ["ok", "failed", "timeout", "unconfigured", "failed"], strict=False
        ):
            result = await registry.run(name)
            assert result["status"] == status and result["elapsed_ms"] >= 0
            assert "private" not in repr(result)

    asyncio.run(run())


def test_token():
    allowed = frozenset({"read", "write"})
    with pytest.raises(ValueError):
        issue_token(frozenset({"other"}), allowed=allowed)
    issued = issue_token(frozenset({"read"}), allowed=allowed)
    token, record = issued.plaintext, issued.record
    assert token not in repr(issued) + repr(asdict(record))
    used = record.authorize(token, required="read", allowed=allowed)
    assert used.last_used_at and not record.last_used_at
    for row, value, scope, policy in [
        (used.revoke(), token, "read", allowed),
        (used, "wrong", "read", allowed),
        (used, token, "write", allowed),
        (used, token, "read", frozenset()),
    ]:
        with pytest.raises(PermissionError):
            row.authorize(value, required=scope, allowed=policy)


class Memory:
    def __init__(self):
        self.value = Credential(1, "old")
        self.events = []
        self.mode = ""

    def read(self):
        return self.value

    def commit(self, expected, value, audit):
        if self.mode == "failure":
            raise OSError("private")
        if self.mode == "race" or expected != self.value.version:
            return False
        self.events.append(audit)
        self.value = value
        return True

    def rejected(self, audit):
        self.events.append(audit)


def test_key():
    store = Memory()
    rotate_key(
        store, actor="admin", expected=1, new="next", validate=bool, grace=timedelta(seconds=30)
    )
    assert verification_keys(store) == ("next", "old")
    store.value = replace(store.value, expires_at=datetime.now(UTC))
    assert verification_keys(store) == ("next",)
    rotate_key(
        store,
        actor="admin",
        expected=2,
        new="final",
        validate=bool,
        grace=timedelta(seconds=30),
        compromised=True,
    )
    assert verification_keys(store) == ("final",)
    with pytest.raises(RotationError):
        rotate_key(store, actor="admin", expected=3, new="", validate=bool)
    assert [e.outcome for e in store.events] == ["success", "success", "failure"]


def test_key_rotation_failure_preserves_grace_and_audits_retry():
    store = Memory()
    rotate_key(
        store,
        actor="admin",
        expected=1,
        new="active-sample",
        validate=bool,
        grace=timedelta(minutes=5),
    )
    before = store.read()

    def replace_active():
        rotate_key(store, actor="admin", expected=2, new="retry-sample", validate=bool)

    for mode, code in [("failure", "storage_failed"), ("race", "conflict")]:
        store.mode = mode
        with pytest.raises(RotationError, match=f"^{code}$"):
            replace_active()
        assert store.read() == before
        assert verification_keys(store) == ("active-sample", "old")

    store.mode = ""
    replace_active()
    assert verification_keys(store) == ("retry-sample",)
    assert [(e.kind, e.version, e.outcome) for e in store.events] == [
        ("key", 2, "success"),
        ("key", 2, "failure"),
        ("key", 2, "failure"),
        ("key", 3, "success"),
    ]
    assert all(value not in repr(store.events) for value in ("active-sample", "retry-sample"))


def test_password():
    store = Memory()
    old = "기존 비밀번호 예시입니다"
    new = "바꾼 비밀번호 예시입니다"

    def encode(value):
        return {old: "first", new: "second"}[value]

    def verify(value, digest):
        return value in (old, new) and encode(value) == digest

    def change(current=old, replacement=new, encoder=encode):
        change_password(
            store,
            actor="admin",
            expected=1,
            current=current,
            new=replacement,
            verify=verify,
            encode=encoder,
        )

    store.value = Credential(1, encode(old))
    for attempt in [
        lambda: change("wrong"),
        lambda: change(old, old),
        lambda: change(old, "short"),
        lambda: change(old, " " * 12),
        lambda: change(old, new + "\n"),
        lambda: change(encoder=lambda _: "invalid"),
    ]:
        with pytest.raises(RotationError):
            attempt()
    for mode in ("failure", "race"):
        store.mode = mode
        with pytest.raises(RotationError) as error:
            change()
        assert "private" not in str(error.value)
        assert verify(old, store.read().active)
    store.mode = ""
    change()
    assert verify(new, store.read().active) and not verify(old, store.read().active)
    assert store.read().previous is None
    with pytest.raises(RotationError, match="conflict"):
        change()
    assert [e.outcome for e in store.events] == ["failure"] * 8 + ["success", "failure"]
    assert all(v not in repr(store.events) for v in (old, new, "first", "second"))


def test_failure_audit_unavailable():
    class Offline(Memory):
        def rejected(self, audit):
            raise OSError("private")

    store = Offline()
    with pytest.raises(RotationError, match="audit_failed"):
        rotate_key(store, actor="admin", expected=1, new="invalid", validate=lambda _: False)
    assert store.value.version == 1


def test_token_expiry_checked_on_every_authorization():
    allowed = frozenset({"read"})
    deadline = datetime.now(UTC) + timedelta(hours=1)
    issued = issue_token(allowed, allowed=allowed, expires_at=deadline)
    assert issued.record.expires_at == deadline
    assert issued.record.authorize(issued.plaintext, required="read", allowed=allowed).last_used_at
    for end in (datetime.now(UTC), deadline.replace(tzinfo=None)):
        with pytest.raises(ValueError):
            issue_token(allowed, allowed=allowed, expires_at=end)
        expired = replace(issued.record, expires_at=end)
        with pytest.raises(PermissionError):
            expired.authorize(issued.plaintext, required="read", allowed=allowed)
