# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""소비 저장소에 복사하는 Dependabot 템플릿이 보안 PR을 막지 않는지 확인한다."""
import re
import unittest
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / "templates/dependabot.yml"


def ignore_entries(text):
    """`ignore:` 블록의 항목마다 (패키지 이름, 조건 key 집합)을 돌려준다."""
    entries, indent = [], None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        depth = len(line) - len(line.lstrip())
        if indent is not None and depth <= indent:
            indent = None
        if line.strip() == "ignore:":
            indent = depth
        elif indent is not None:
            if name := re.match(r'\s*- dependency-name: "([^"]+)"', line):
                entries.append((name[1], set()))
            elif key := re.match(r"\s*([a-z-]+):", line):
                entries[-1][1].add(key[1])
    return entries


class DependabotTemplateTests(unittest.TestCase):
    def test_ignore_reads_only_ignore_blocks(self):
        text = (
            'updates:\n  - groups:\n      versions: ["x"]\n    ignore:\n'
            '      - dependency-name: "a"  # 설명\n        versions: [">=2"]\n'
            '      - dependency-name: "b"\n    labels: ["c"]\n'
        )
        self.assertEqual(ignore_entries(text), [("a", {"versions"}), ("b", set())])

    def test_ignore_does_not_block_security_updates(self):
        # Dependabot은 보안 PR에 update-types를 적용하지 않지만 versions는 적용한다.
        # versions 없이 update-types만 쓰면 현재 기준 버전과 그 뒤의 보안 수정도 막히지 않는다.
        entries = ignore_entries(TEMPLATE.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(entries), 10)
        for name, keys in entries:
            with self.subTest(name=name):
                self.assertEqual(keys, {"update-types"})

    def test_regular_version_prs_are_off(self):
        text = TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(
            text.count("- package-ecosystem:"),
            len(re.findall(r"^ +open-pull-requests-limit: 0$", text, re.M)),
        )


if __name__ == "__main__":
    unittest.main()
