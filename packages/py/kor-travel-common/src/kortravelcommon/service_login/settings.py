# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Bind one deployment to its own environment. Never infer destinations from Host."""

import os
import re
from dataclasses import dataclass
from typing import Literal

from .credentials import Client, Denied
from .google import derive_verifier

type Group = Literal["transport", "forest"]
CALLBACK = "/auth/oauth/google/callback"
WEB = {"fuel": "fuel", "ev": "ev", "parking": "pr", "forest": "fr"}


@dataclass(frozen=True, slots=True, repr=False)
class Settings:
    group: Group
    domain: str
    client_id: str
    client_secret: str
    secret: str
    database_url: str

    @classmethod
    def load(cls, group: Group) -> "Settings":
        if group not in ("transport", "forest"):
            raise ValueError("unknown service")
        prefix = group.upper() + "_MAP_AUTH_"
        domain = os.environ.get(prefix + "DOMAIN", "digitie.mywire.org")
        if len(domain) > 240 or not re.fullmatch(
            r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", domain
        ):
            raise ValueError("invalid configured service domain")

        def required(key: str) -> str:
            value = os.environ.get(prefix + key, "")
            if not value or value != value.strip() or not value.isprintable():
                raise ValueError("missing service login configuration")
            return value

        key = required("PKCE_SECRET")
        if len(key) < 32 or key == required("GOOGLE_CLIENT_SECRET"):
            raise ValueError("invalid PKCE configuration")
        return cls(
            group,
            domain,
            required("GOOGLE_CLIENT_ID"),
            required("GOOGLE_CLIENT_SECRET"),
            key,
            required("DATABASE_URL"),
        )

    @property
    def store(self) -> str:
        return "forest_auth" if self.group == "forest" else "fuel_ev_auth"

    def redirect_uri(self, client: Client) -> str:
        self.target(client)
        host = "fuel-api" if client == "fuel-android" else WEB[client] + "-api"
        return f"https://{host}.{self.domain}{CALLBACK}"

    def target(self, client: Client) -> str:
        if (self.group == "forest") != (client == "forest"):
            raise Denied
        if client == "fuel-android":
            return "digitie-fuel://oauth?"
        if client not in WEB:
            raise Denied
        return f"https://{WEB[client]}.{self.domain}/#"

    def verifier(self, state: str) -> str:
        return derive_verifier(self.secret, state, namespace=f"map-auth:{self.group}")
