# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Opt-in Google login. Only the owning service can mount its own set of clients."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import FastAPI

    from .settings import Group


def install(app: "FastAPI", *, group: "Group") -> None:
    """Register before serving requests, after the application's ordinary middleware."""
    from .application import LoginBoundary

    if group not in ("transport", "forest") or hasattr(app.state, "service_login_group"):
        raise ValueError("invalid or duplicate login service")
    app.add_middleware(LoginBoundary, group=group)
    app.state.service_login_group = group
