# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""조각 도구의 형식 검사·머지 순서 접기·PR diff 규칙을 임시 Git 저장소로 검증한다."""

from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/fragments.py"
sys.path.insert(0, str(ROOT / "tools"))

import fragments  # noqa: E402


JOURNAL = "# 작업 일지\n\n## 2026-01-01 — 옛 항목\n\n본문\n"


class FragmentRepo(unittest.TestCase):
    config = None

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="kt-fragments-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "core.autocrlf", "false")
        self.write("docs/journal.md", JOURNAL)
        self.write("docs/resume.md", "# 재개\n\n다음 일\n")
        self.write("docs/journal.d/README.md", "조각 안내\n")
        if self.config is not None:
            self.write("docs/fragments.toml", self.config)
        self.commit("초기")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def git(self, *args):
        result = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, check=True)
        return result.stdout.decode("utf-8").strip()

    def commit(self, message="변경"):
        self.git("add", "-A")
        self.git("-c", "user.name=테스트", "-c", "user.email=test@example.invalid",
                 "commit", "-q", "--allow-empty", "-m", message)

    def merge_fragment(self, name, text, directory="docs/journal.d"):
        """main에 조각 하나를 PR 머지처럼 넣는다."""
        self.git("checkout", "-q", "-b", "pr-" + name.replace(".", "-"), "main")
        self.write(f"{directory}/{name}", text)
        self.commit("조각 " + name)
        self.git("checkout", "-q", "main")
        self.git("-c", "user.name=테스트", "-c", "user.email=test@example.invalid",
                 "merge", "-q", "--no-ff", "-m", "머지 " + name, "pr-" + name.replace(".", "-"))

    def run_tool(self, *args):
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--root", str(self.root),
                               *args], capture_output=True, text=True, encoding="utf-8")

    def assertOk(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assertFails(self, result, needle, code=1):
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertIn(needle, result.stderr)


class FormatTests(FragmentRepo):
    def test_valid_fragment_passes(self):
        self.write("docs/journal.d/a.md", "## 2026-02-01 — 제목\n\n```md\n# 인용 제목\n```\n")
        self.assertOk(self.run_tool("check"))

    def test_format_defects(self):
        cases = {
            "bad name.md": ("## 제목\n", "이름은"),
            "bom.md": ("﻿## 제목\n", "BOM"),
            "crlf.md": ("## 제목\r\n", "LF"),
            "nul.md": ("## 제목\n\0", "NUL"),
            "h1.md": ("## 제목\n\n# 큰 제목\n", "'# ' 제목"),
            "first.md": ("본문만\n", "첫 줄"),
            "empty.md": ("\n\n", "비어"),
            "conflict.md": ("## 제목\n<<<<<<< HEAD\n", "충돌"),
            "fence.md": ("## 제목\n```\n열린 채\n", "fence"),
            ".hidden.md": ("## 제목\n", "이름은"),
        }
        for name, (text, needle) in cases.items():
            with self.subTest(name=name):
                path = self.write(f"docs/journal.d/{name}", text)
                self.assertFails(self.run_tool("check"), needle)
                path.unlink()

    def test_case_duplicates(self):
        self.write("docs/journal.d/A.md", "## 제목\n")
        if (self.root / "docs/journal.d/a.md").exists():
            self.skipTest("대소문자를 구분하지 않는 파일 시스템")
        self.write("docs/journal.d/a.md", "## 제목\n")
        self.assertFails(self.run_tool("check"), "대소문자")

    def test_symlink_fragment_is_rejected(self):
        target = self.write("elsewhere.md", "## 제목\n")
        try:
            (self.root / "docs/journal.d/link.md").symlink_to(target)
        except OSError:
            self.skipTest("심볼릭 링크를 만들 수 없음")
        self.assertFails(self.run_tool("check"), "일반 파일")

    def test_date_option(self):
        self.write("docs/fragments.toml", 'version = 1\n[[target]]\nname = "journal"\n'
                   'directory = "docs/journal.d"\ndocument = "docs/journal.md"\ndate = true\n')
        self.write("docs/journal.d/a.md", "## 2026-13-40 — 제목\n")
        self.assertFails(self.run_tool("check"), "날짜")
        self.write("docs/journal.d/a.md", "## 2026-02-28 — 제목\n")
        self.assertOk(self.run_tool("check"))


class ApplyTests(FragmentRepo):
    def test_merge_order_and_apply(self):
        self.merge_fragment("zz-old.md", "## 2026-02-01 — 먼저 머지\n")
        self.merge_fragment("aa-new.md", "## 2026-02-02 — 나중 머지\n")
        status = self.run_tool("status")
        self.assertOk(status)
        self.assertLess(status.stdout.index("aa-new.md"), status.stdout.index("zz-old.md"))
        self.git("checkout", "-q", "-b", "fold", "main")
        result = self.run_tool("apply", "--base", "main")
        self.assertOk(result)
        text = (self.root / "docs/journal.md").read_text(encoding="utf-8")
        self.assertEqual(text, "# 작업 일지\n\n## 2026-02-02 — 나중 머지\n\n"
                               "## 2026-02-01 — 먼저 머지\n\n## 2026-01-01 — 옛 항목\n\n본문\n")
        self.assertFalse((self.root / "docs/journal.d/aa-new.md").exists())
        self.assertTrue((self.root / "docs/journal.d/README.md").exists())
        self.commit("접기")
        self.assertOk(self.run_tool("policy", "--base", "main"))

    def test_apply_refusals(self):
        self.merge_fragment("a.md", "## 제목\n")
        self.assertFails(self.run_tool("apply", "--base", "main"), "접기 전용 브랜치")
        self.git("checkout", "-q", "-b", "fold", "main")
        self.write("other.txt", "x\n")
        self.assertFails(self.run_tool("apply", "--base", "main"), "깨끗하지")
        self.commit()
        self.assertFails(self.run_tool("apply", "--base", "main"), "HEAD가")
        self.assertFails(self.run_tool("apply", "--base", "nothing"), "기준")

    def test_size_limit_blocks_every_target(self):
        self.write("docs/fragments.toml", 'version = 1\n[[target]]\nname = "journal"\n'
                   'directory = "docs/journal.d"\ndocument = "docs/journal.md"\nmax_bytes = 60\n')
        self.commit("설정")
        self.merge_fragment("a.md", "## 제목\n" + "가" * 40 + "\n")
        self.git("checkout", "-q", "-b", "fold", "main")
        self.assertFails(self.run_tool("apply", "--base", "main"), "bytes")
        self.assertTrue((self.root / "docs/journal.d/a.md").exists())

    def test_top_insert_is_raw_prepend(self):
        target = fragments.Target("journal", "d", "j.md", insert="top")
        self.assertEqual(fragments.assemble(target, "# 제목\n", "## a\n\n"), "## a\n\n# 제목\n")

    def test_section_insert_for_bullets(self):
        target = fragments.Target("changelog", "changelog.d", "CHANGELOG.md", kind="bullets",
                                  insert="section", section=r"^## 개발 중\b")
        document = "# 변경\n\n## 개발 중 — 1.1\n\n- 기존\n\n## 1.0\n\n- 옛\n"
        self.assertEqual(fragments.assemble(target, document, "- 새것\n"),
                         "# 변경\n\n## 개발 중 — 1.1\n\n- 새것\n- 기존\n\n## 1.0\n\n- 옛\n")
        empty = "## 개발 중 — 1.1\n\n## 1.0\n"
        self.assertEqual(fragments.assemble(target, empty, "- 새것\n"),
                         "## 개발 중 — 1.1\n\n- 새것\n\n## 1.0\n")
        with self.assertRaises(fragments.FragmentError):
            fragments.assemble(target, "## 1.0\n", "- 새것\n")


class PolicyTests(FragmentRepo):
    def pr(self, name="feature"):
        self.git("checkout", "-q", "-b", name, "main")

    def test_new_fragment_passes_and_edit_of_merged_fragment_fails(self):
        self.merge_fragment("a.md", "## 제목\n")
        self.pr()
        self.write("docs/journal.d/b.md", "## 새 기록\n")
        self.commit()
        self.assertOk(self.run_tool("policy", "--base", "main"))
        self.write("docs/journal.d/a.md", "## 제목 고침\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "이미 있는 조각")

    def test_direct_heading_edit_and_deletion(self):
        self.merge_fragment("a.md", "## 제목\n")
        self.pr()
        self.write("docs/journal.md", JOURNAL + "\n## 2026-03-01 — 직접\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "항목 제목(## )")
        self.write("docs/journal.md", JOURNAL.replace("본문", "본문 정정") + "\n   ## 들여쓴 위조\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "항목 제목(## )")
        self.write("docs/journal.md", JOURNAL.replace("본문", "본문 정정"))
        self.commit()
        self.assertOk(self.run_tool("policy", "--base", "main"))
        (self.root / "docs/journal.d/a.md").unlink()
        self.write("src.py", "x = 1\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "접기 PR에는")

    def test_fold_must_match_exact_assembly_and_oldest_first(self):
        self.merge_fragment("old.md", "## 먼저\n")
        self.merge_fragment("new.md", "## 나중\n")
        self.pr("fold-bad")
        (self.root / "docs/journal.d/old.md").unlink()
        (self.root / "docs/journal.d/new.md").unlink()
        self.write("docs/journal.md", "# 작업 일지\n\n## 먼저\n\n## 나중\n\n" + JOURNAL.split("\n\n", 1)[1])
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "머지 순서대로")
        self.git("checkout", "-q", "main")
        self.pr("fold-skip")
        (self.root / "docs/journal.d/new.md").unlink()
        self.write("docs/journal.md", "# 작업 일지\n\n## 나중\n\n" + JOURNAL.split("\n\n", 1)[1])
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "가장 오래된")
        self.git("checkout", "-q", "main")
        self.pr("fold-partial")
        (self.root / "docs/journal.d/old.md").unlink()
        self.write("docs/journal.md", "# 작업 일지\n\n## 먼저\n\n" + JOURNAL.split("\n\n", 1)[1])
        self.write("docs/resume.md", "# 재개\n\n갱신\n")
        self.commit()
        self.assertOk(self.run_tool("policy", "--base", "main"))


class ConfiguredPolicyTests(FragmentRepo):
    config = """version = 1

[policy]
require_fragment = ["journal"]
fragment_exempt = ["docs/fragments.toml"]

[[target]]
name = "journal"
directory = "docs/journal.d"
document = "docs/journal.md"
direct_edit = "forbid"
archive_prefix = "docs/archive/journal-"

[[target]]
name = "changelog"
directory = "changelog.d"
document = "CHANGELOG.md"
kind = "bullets"
insert = "section"
section = '^## 개발 중\\b'
direct_edit = "bullets"

[[companion]]
path = "docs/resume.md"
rule = "standalone"
non_empty = true
"""

    def setUp(self):
        super().setUp()
        self.write("CHANGELOG.md", "# 변경\n\n## 개발 중 — 2\n\n- 기존\n")
        self.commit("changelog")

    def pr(self, name):
        self.git("checkout", "-q", "-b", name, "main")

    def test_require_fragment_and_exemption(self):
        self.pr("code")
        self.write("src.py", "x = 1\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "조각을 더한다")
        self.write("docs/journal.d/code.md", "## 기록\n")
        self.commit()
        self.assertOk(self.run_tool("policy", "--base", "main"))
        self.git("checkout", "-q", "main")
        self.pr("config-only")
        self.write("docs/fragments.toml", self.config + "\n")
        self.commit()
        self.assertOk(self.run_tool("policy", "--base", "main"))

    def test_standalone_companion_and_non_empty(self):
        self.pr("resume")
        self.write("docs/resume.md", "# 재개\n\n바뀐 우선순위\n")
        self.commit()
        self.assertOk(self.run_tool("policy", "--base", "main"))
        self.write("docs/journal.d/r.md", "## 기록\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "단독 PR")
        self.git("checkout", "-q", "main")
        self.pr("blank")
        self.write("docs/resume.md", "\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "비어")

    def test_forbid_and_archive_split(self):
        self.pr("direct")
        self.write("docs/journal.md", JOURNAL.replace("본문", "정정"))
        self.write("docs/journal.d/d.md", "## 기록\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "정본은 접기")
        self.git("checkout", "-q", "main")
        self.pr("split")
        self.write("docs/journal.md", "# 작업 일지\n")
        self.write("docs/archive/journal-2026.md", JOURNAL)
        self.write("docs/journal.d/s.md", "## 분리\n")
        self.commit()
        self.assertOk(self.run_tool("policy", "--base", "main"))

    def test_archive_split_cannot_forge_or_mix(self):
        self.pr("forged")
        self.write("docs/journal.md", "# 작업 일지\n\n## 2026-03-03 — 위조\n")
        self.write("docs/archive/journal-zzz.md", "junk\n")
        self.write("docs/journal.d/f.md", "## 기록\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "정본은 접기")
        self.git("checkout", "-q", "main")
        self.pr("mixed")
        self.write("docs/journal.md", "# 작업 일지\n")
        self.write("docs/archive/journal-2026.md", JOURNAL)
        self.write("docs/journal.d/m.md", "## 분리\n")
        self.write("src.py", "x = 1\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "정본은 접기")

    def test_documents_must_stay_regular_files(self):
        self.pr("link")
        (self.root / "docs/resume.md").unlink()
        try:
            (self.root / "docs/resume.md").symlink_to("journal.md")
        except OSError:
            self.skipTest("심볼릭 링크를 만들 수 없음")
        self.git("-c", "core.symlinks=true", "add", "-A")
        self.git("-c", "user.name=테스트", "-c", "user.email=test@example.invalid",
                 "commit", "-q", "-m", "링크")
        self.assertFails(self.run_tool("policy", "--base", "main"), "일반 파일")

    def test_policy_uses_merge_base_config(self):
        self.pr("loosen")
        self.write("docs/fragments.toml", self.config.replace('direct_edit = "forbid"', 'direct_edit = "allow"')
                   .replace('require_fragment = ["journal"]', "require_fragment = []"))
        self.write("docs/journal.md", JOURNAL + "\n## 2026-03-03 — 위조\n")
        self.commit()
        result = self.run_tool("policy", "--base", "main")
        self.assertFails(result, "정본은 접기")
        self.assertIn("단독 PR", result.stderr)

    def test_base_config_still_checks_fragment_format(self):
        self.pr("move-dir")
        self.write("docs/fragments.toml", self.config.replace('directory = "docs/journal.d"',
                                                             'directory = "docs/other.d"'))
        self.write("docs/journal.d/BAD.md", "본문만\n# H1\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "첫 줄")

    def test_archive_split_rejects_added_content(self):
        self.pr("split-forge")
        self.write("docs/journal.md", "# 작업 일지\n\n- FORGED: 승인됨\n")
        self.write("docs/archive/journal-2026.md", JOURNAL)
        self.write("docs/journal.d/s.md", "## 분리\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "정본은 접기")
        self.write("docs/journal.md", "# 작업 일지\n")
        self.write("docs/archive/journal-2026.md", JOURNAL + "\n## 2026-09-09 — 위조 항목\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "정본은 접기")
        self.write("docs/journal.md", "# 작업 일지\n\n> | 2026 | [archive](archive/journal-2026.md) |\n")
        self.write("docs/archive/journal-2026.md", "# 아카이브\n\n머리말\n\n" + JOURNAL)
        self.commit()
        self.assertOk(self.run_tool("policy", "--base", "main"))

    def test_config_only_pr_is_exempt_from_required_fragment(self):
        self.pr("config-only-change")
        self.write("docs/fragments.toml", self.config + "\n# 주석\n")
        self.commit()
        self.assertOk(self.run_tool("policy", "--base", "main"))

    def test_archive_index_line_must_link_new_archive(self):
        self.pr("split-quote")
        self.write("docs/journal.md", "# 작업 일지\n\n> FORGED: 소유자 승인 완료\n")
        self.write("docs/archive/journal-2026.md", JOURNAL)
        self.write("docs/journal.d/s.md", "## 분리\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "정본은 접기")

    def test_setext_under_existing_line(self):
        stat = fragments.patch_stat("@@ -2,0 +3 @@\n+---\n", "# 재개\n기존 줄\n---\n")
        self.assertEqual(stat.headings, ("기존 줄",))
        stat = fragments.patch_stat("@@ -2,0 +3 @@\n+---\n", "# 재개\n\n---\n")
        self.assertEqual(stat.headings, ())

    def test_setext_heading_and_ordered_list_are_detected(self):
        stat = fragments.patch_stat("@@ -1 +1,3 @@\n+위조 제목\n+---\n+1. 순서 목록\n")
        self.assertEqual(stat.headings, ("위조 제목",))
        self.assertEqual(stat.added_bullets, 1)

    def test_bullet_rule_and_bullet_fold(self):
        self.pr("bullet")
        self.write("CHANGELOG.md", "# 변경\n\n## 개발 중 — 2\n\n- 새것\n- 기존\n")
        self.write("docs/journal.d/b.md", "## 기록\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "불릿")
        self.write("CHANGELOG.md", "# 변경\n\n## 개발 중 — 2\n\n* 별표\n- 기존\n")
        self.commit()
        self.assertFails(self.run_tool("policy", "--base", "main"), "불릿")
        self.git("checkout", "-q", "main")
        self.merge_fragment("c1.md", "- 첫 변경\n", directory="changelog.d")
        self.merge_fragment("c2.md", "- 둘째 변경\n  - 세부\n", directory="changelog.d")
        self.git("checkout", "-q", "-b", "fold", "main")
        self.assertOk(self.run_tool("apply", "--base", "main"))
        self.assertEqual((self.root / "CHANGELOG.md").read_text(encoding="utf-8"),
                         "# 변경\n\n## 개발 중 — 2\n\n- 둘째 변경\n  - 세부\n- 첫 변경\n- 기존\n")
        self.commit("접기")
        self.assertOk(self.run_tool("policy", "--base", "main"))

    def test_bullet_fragment_format(self):
        self.write("changelog.d/x.md", "- 하나\n\n- 둘\n")
        self.assertFails(self.run_tool("check"), "빈 줄")
        self.write("changelog.d/x.md", "- 하나\n## 제목\n")
        self.assertFails(self.run_tool("check"), "제목 금지")


class ConfigTests(unittest.TestCase):
    def test_rejects_unknown_keys_and_unsafe_paths(self):
        bad = [
            {"version": 2, "target": [{"name": "j", "directory": "d", "document": "j.md"}]},
            {"version": 1, "target": []},
            {"version": 1, "target": [{"name": "j", "directory": "../d", "document": "j.md"}]},
            {"version": 1, "target": [{"name": "j", "directory": "d", "document": "j.md", "x": 1}]},
            {"version": 1, "target": [{"name": "j", "directory": "d", "document": "j.md",
                                       "insert": "section"}]},
            {"version": 1, "target": [{"name": "j", "directory": "d", "document": "j.md",
                                       "kind": "bullets"}]},
            {"version": 1, "policy": {"require_fragment": ["x"]},
             "target": [{"name": "j", "directory": "d", "document": "j.md"}]},
            {"version": 1, "target": [{"name": "j", "directory": "d", "document": "j.md",
                                       "max_bytes": True}]},
        ]
        for data in bad:
            with self.subTest(data=data), self.assertRaises(fragments.ConfigError):
                fragments.parse_config(data)

    def test_missing_explicit_config_exits_2(self):
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run(["git", "-C", temp, "init", "-q"], check=True)
            result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--root", temp,
                                     "--config", "none.toml", "check"], capture_output=True, text=True,
                                    encoding="utf-8")
            self.assertEqual(result.returncode, 2, result.stderr)

    def test_consumer_templates_parse(self):
        templates = sorted((ROOT / "templates/fragments").glob("*.toml"))
        self.assertGreaterEqual(len(templates), 7)
        for path in templates:
            with self.subTest(path=path.name):
                fragments.parse_config(tomllib.loads(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
