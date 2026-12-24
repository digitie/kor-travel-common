# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Original implementation for kor-travel-common.
"""기능 응답은 실제 등록과 현재 주체의 권한만 반영한다."""

import pytest

from kortravelcommon.ops.action_handler import ActionAccess
from kortravelcommon.ops.capabilities import build_ops_capabilities
from kortravelcommon.ops.live import DEFAULT_TOPICS, TopicSpec

_READ = "ops:read"
_LOGS = "ops:logs"
_METRICS = "ops:metrics"
_AUDIT = "ops:audit"
_SPECS = {spec.name: spec for spec in DEFAULT_TOPICS}
_TOPICS = ("action", "dagster.run", "log.tail", "metrics.host", "dagster.run_log")
_BASIC = ["overview", "dagster", "failures", "datasets", "calls", "app.custom"]


@pytest.mark.parametrize(
    ("actor", "scopes", "screens", "topics"),
    [
        ("", {_READ, _LOGS, _METRICS}, [], []),
        ("  ", {_READ}, [], []),
        ("a", {_LOGS, _METRICS}, [], []),
        ("a", {_READ}, ["live", *_BASIC], ["dagster.run"]),
        (
            "a",
            {_READ, _LOGS},
            ["logs", "live", *_BASIC],
            ["dagster.run", "log.tail", "dagster.run_log"],
        ),
        ("a", {_READ, _AUDIT}, ["live", *_BASIC], ["dagster.run"]),
        ("a", {_READ, _METRICS}, ["live", *_BASIC, "resources"], ["dagster.run", "metrics.host"]),
        (
            "b", {_READ, _LOGS, _METRICS, _AUDIT},
            ["logs", "live", *_BASIC, "resources"], list(_TOPICS),
        ),
    ],
)
def test_registered_order_and_scope_boundaries(actor, scopes, screens, topics):
    access = ActionAccess(actor, frozenset(scopes), frozenset({"retry", "ack", "unregistered"}))
    result = build_ops_capabilities(
        access,
        capabilities=["logs", "live", *_BASIC, "logs", "resources", "live"],
        topics=(_SPECS[name] for name in (*_TOPICS, "action", "dagster.run")),
        actions=iter(["retry", "ungranted", "ack", "retry"]),
        live_enabled=True,
    )
    assert result.model_dump() == {
        "ops_contract": 1,
        "capabilities": screens,
        "topics": topics,
        "actions": ["retry", "ack"] if screens else [],
    }


def test_registered_topics_and_actions_are_independent_of_storage():
    def offered(actor, scopes, actions, *, live=True, candidates=("logs", "live")):
        return build_ops_capabilities(
            ActionAccess(actor, frozenset(scopes), frozenset(actions)),
            capabilities=candidates,
            topics=[TopicSpec("action", True, _READ), TopicSpec("custom", True, _READ)],
            actions=["retry"],
            live_enabled=live,
        )

    stored = offered("a", {_READ, _LOGS}, {"retry"}, live=False)
    assert stored.capabilities == ["logs"] and stored.topics == [] and stored.actions == ["retry"]
    absent = offered("a", {_READ, _LOGS}, set(), candidates=("logs",))
    assert absent.capabilities == ["logs"] and absent.topics == []
    viewer = offered("b", {_READ}, set())
    assert viewer.capabilities == ["live"] and viewer.topics == ["custom"] and not viewer.actions
    before = offered("a", {_READ, _LOGS, _AUDIT}, {"retry"})
    after = offered("a", {_READ, _LOGS, _AUDIT}, set())
    assert before.actions == ["retry"] and after.actions == []
    assert before.topics == after.topics == ["action", "custom"]
    assert before.capabilities == after.capabilities == ["logs", "live"]
    assert offered("a", {_READ, _METRICS}, set()) == viewer
