# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""tools/validate_document_links.py 회귀 시험: 상대 링크만 허용, 절대 링크 오류, 산문 오탐 제외."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "validate_document_links.py"
SPEC = importlib.util.spec_from_file_location("kor_travel_common_document_links", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class DocumentLinkValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="kor-travel-common-links-test-")
        self.root = Path(self.temp.name)
        (self.root / "docs").mkdir()
        (self.root / "docs" / "target.md").write_text("# target\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write(self, name: str, body: str) -> None:
        (self.root / "docs" / name).write_text(body, encoding="utf-8")

    def test_relative_link_passes(self) -> None:
        self.write("a.md", "[t](target.md) [frag](target.md#절) [ext](https://example.com)\n")
        errors, documents, count = MODULE.validate(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(documents, 2)
        self.assertEqual(count, 2)

    def test_journal_fragment_links_only_use_final_location(self) -> None:
        (self.root / "docs/journal.d").mkdir()
        self.write("journal.md", "# 일지\n")
        self.write("journal.d/entry.md", "[정상](target.md#절) [오류](../journal.md)\n")
        errors, _, count = MODULE.validate(self.root)
        self.assertEqual(count, 2)
        self.assertEqual(errors, [f"{Path('docs/journal.d/entry.md')} -> ../journal.md"])

    def test_journal_readme_keeps_its_own_location(self) -> None:
        (self.root / "docs/journal.d").mkdir()
        self.write("journal.d/README.md", "[정상](../target.md) [오류](target.md)\n")
        errors, _, count = MODULE.validate(self.root)
        self.assertEqual(count, 2)
        self.assertEqual(errors, [f"{Path('docs/journal.d/README.md')} -> target.md"])

    def test_missing_target_fails(self) -> None:
        self.write("a.md", "[t](missing.md)\n")
        errors, _, _ = MODULE.validate(self.root)
        self.assertEqual(len(errors), 1)
        self.assertIn("missing.md", errors[0])

    def test_license_notice_links_are_checked(self) -> None:
        directory = self.root / "LICENSES"
        directory.mkdir()
        (directory / "README.md").write_text("[사본](missing.txt)\n", encoding="utf-8")
        errors, _, _ = MODULE.validate(self.root)
        self.assertEqual(len(errors), 1)
        self.assertIn("missing.txt", errors[0])

    def test_absolute_link_is_error(self) -> None:
        self.write("a.md", "[w](F:/dev/kor-travel-common/docs/target.md) [l](/mnt/f/dev/x/docs/target.md)\n")
        errors, _, _ = MODULE.validate(self.root)
        self.assertEqual(len(errors), 2)
        self.assertTrue(all("절대 경로" in e for e in errors))

    def test_prose_bracket_paren_is_not_a_link(self) -> None:
        self.write("a.md", "어느 쪽이 이기는지는 [미확인](Tailwind 문서에서 찾지 못했다).\n")
        errors, _, count = MODULE.validate(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(count, 0)

    def test_fenced_block_is_ignored(self) -> None:
        self.write("a.md", "```md\n[x](missing.md)\n```\n")
        errors, _, count = MODULE.validate(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(count, 0)

    def test_inline_code_is_not_a_link(self) -> None:
        self.write("a.md", "`def fn[T](...)`와 ``[T](missing.md) `중첩` `` [정상](target.md)\n")
        errors, _, count = MODULE.validate(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(count, 1)

    def test_angle_target_and_encoded_filename(self) -> None:
        self.write("공통.md", "# 대상\n")
        self.write("a.md", "[대상](<target.md>) [한글](%EA%B3%B5%ED%86%B5.md#없는-절)\n")
        errors, _, count = MODULE.validate(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(count, 2)


if __name__ == "__main__":
    unittest.main()
