# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""Common Python 의존 범위가 공유 application 정책(`versions.json`)의 exact 버전을 품는지.

앱은 정책 exact 버전으로 설치한다. common extra 범위가 그 버전을 빼면
`kor-travel-common[extra]`를 설치할 수 없다(1.8.0 `secrets`의 `cryptography<48` 대 정책 50.0.2).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import sys
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/check_versions.py"
SPEC = importlib.util.spec_from_file_location("kor_travel_common_check_versions_extras", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
CV = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = CV
SPEC.loader.exec_module(CV)

# 정책 exact와 일부러 다른 extra. 키는 (출처, 이름), 값은 근거.
DELIBERATE = {
    ("extra daemon-pool", "sqlalchemy"): (
        "외부 Dagster daemon 프로필 고정(SQLAlchemy 2.0.54) — 앱 runtime 정책(2.1.x)과 분리된 "
        "daemon 전용 설치다(docs/journal.md 2.0.54 고정 근거)."
    ),
}

REQUIREMENT = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*([^;]*?)\s*(?:;.*)?$")


def _requirements() -> list[tuple[str, str, str]]:
    """(출처, 정규화 이름, 버전 범위) — 본 의존과 모든 extra."""
    project = tomllib.loads((ROOT / "packages/py/kor-travel-common/pyproject.toml")
                            .read_text("utf-8"))["project"]
    groups = {"dependencies": project.get("dependencies", [])}
    groups.update({f"extra {name}": items
                   for name, items in project.get("optional-dependencies", {}).items()})
    out = []
    for origin, items in groups.items():
        for item in items:
            match = REQUIREMENT.match(item)
            assert match is not None, item
            out.append((origin, CV.normalize_name(match.group(1)), match.group(2)))
    return out


def _policy_exact() -> dict[str, str]:
    axes = json.loads((ROOT / "versions.json").read_text("utf-8"))["axes"]
    return {CV.normalize_name(name): entry["exact"] for name, entry in axes.items()
            if isinstance(entry, dict) and entry.get("ecosystem") == "pypi"
            and entry.get("application") is True and isinstance(entry.get("exact"), str)}


class CommonExtrasPolicyTest(unittest.TestCase):
    def test_every_bound_admits_the_policy_exact_version(self) -> None:
        policy = _policy_exact()
        self.assertIn("cryptography", policy)
        problems = []
        checked = 0
        for origin, name, spec in _requirements():
            exact = policy.get(name)
            if exact is None or not spec or (origin, name) in DELIBERATE:
                continue
            checked += 1
            version = CV.parse_version(exact)
            self.assertIsNotNone(version, exact)
            if not CV.range_contains(version, spec):
                problems.append(f"{origin}: {name}{spec}가 정책 {exact}를 빼다")
        self.assertGreater(checked, 0)
        self.assertEqual(problems, [])

    def test_deliberate_exceptions_still_exist(self) -> None:
        # 예외가 가리키는 선언이 사라지면 예외도 지운다(죽은 예외가 새 어긋남을 숨기지 않게).
        declared = {(origin, name) for origin, name, _ in _requirements()}
        self.assertEqual(set(DELIBERATE) - declared, set())

    def test_secrets_extra_admits_policy_cryptography(self) -> None:
        specs = [spec for origin, name, spec in _requirements()
                 if origin == "extra secrets" and name == "cryptography"]
        self.assertEqual(len(specs), 1)
        self.assertTrue(CV.range_contains(CV.parse_version(_policy_exact()["cryptography"]),
                                          specs[0]))


if __name__ == "__main__":
    unittest.main()
