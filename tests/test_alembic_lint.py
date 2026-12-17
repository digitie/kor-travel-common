# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""alembic 규약 검사기와 journal 조각 요구 훅을 임시 저장소로 검증한다."""

from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
ALEMBIC = ROOT / "tools/alembic_lint.py"
JOURNAL = ROOT / "tools/check_journal_update.py"
sys.path.insert(0, str(ROOT / "tools"))

import alembic_lint  # noqa: E402


def migration(revision, down):
    return f'"""m"""\nfrom typing import Final\nrevision: Final[str] = {revision!r}\ndown_revision = {down!r}\n'


class AlembicLintTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="kt-alembic-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.write("alembic/versions/__init__.py", "")
        self.write("src/__init__.py", "")
        self.write("alembic/versions/0001_init.py", migration("0001_init", None))
        self.write("alembic/versions/0002_next.py", migration("0002_next", "0001_init"))
        self.write("alembic-lint.toml", 'version = 1\nsingle_head = true\nscan = ["src"]\n'
                   'path_dirs = ["versions", "baseline"]\n')

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def run_tool(self, *args):
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(ALEMBIC), "--root", str(self.root),
                               *args], capture_output=True, text=True, encoding="utf-8")

    def test_valid_chain_passes(self):
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_too_long_revision(self):
        self.write("alembic/versions/0003_x.py", migration("0003_" + "x" * 30, "0002_next"))
        self.assertIn("폭 32", self.run_tool().stderr)

    def test_dangling_duplicate_heads_and_unreadable(self):
        cases = {
            "0003_a.py": (migration("0003_a", "0099_gone"), "선언된 revision이 아니다"),
            "0003_b.py": (migration("0002_next", "0001_init"), "중복"),
            "0003_c.py": (migration("0003_c", "0001_init"), "head가 2개"),
            "0003_d.py": ("revision = make()\ndown_revision = None\n", "읽지 못했다"),
            "0003_e.py": ('revision = "0003_e"\n', "down_revision"),
            "0003_f.py": ('revision = "0003_f"\nrevision += "x" * 40\ndown_revision = "0002_next"\n', "읽지 못했다"),
            "0003_g.py": ('revision = "0003_g"\nif True:\n    revision = "y" * 40\ndown_revision = "0002_next"\n',
                          "읽지 못했다"),
            "0003_h.py": ('revision = "0003_h"\nrevision = "0003_i"\ndown_revision = "0002_next"\n', "읽지 못했다"),
        }
        for name, (text, needle) in cases.items():
            with self.subTest(name=name):
                self.write(f"alembic/versions/{name}", text)
                result = self.run_tool()
                self.assertEqual(result.returncode, 1)
                self.assertIn(needle, result.stderr)
                (self.root / f"alembic/versions/{name}").unlink()

    def test_tuple_down_revision_merge(self):
        self.write("alembic/versions/0003_b.py", migration("0003_b", "0001_init"))
        self.write("alembic/versions/0004_m.py", migration("0004_m", ("0002_next", "0003_b")))
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_path_literals(self):
        self.write("src/ok.py", 'P = "alembic/versions/0001_init.py"\n')
        self.write("src/run.sh", "python alembic/versions/0002_next.py\n")
        self.write("src/glob.py", 'G = "alembic/versions/*.py"\nF = f"alembic/versions/{x}.py"\n')
        result = self.run_tool("--require-path-literals")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2건", result.stdout)
        self.write("src/bad.py", 'P = ROOT / "alembic" / "baseline" / "schema.sql"\n')
        self.write("src/bad2.py", 'Q = "alembic/versions/0000_moved.py"\n')
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("0000_moved.py", result.stderr)
        self.assertIn("baseline/schema.sql", result.stderr)

    def test_missing_scan_and_undecodable_files_fail(self):
        self.write("alembic-lint.toml", 'version = 1\nscan = ["srcc"]\n')
        self.assertIn("scan 경로가 없다", self.run_tool().stderr)
        self.write("alembic-lint.toml", 'version = 1\nscan = ["src"]\n')
        path = self.root / "src/y.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'\xff\nP = "alembic/versions/0000_moved.py"\n')
        self.assertIn("UTF-8", self.run_tool().stderr)

    def test_require_path_literals_when_none_found(self):
        self.write("src/none.py", "x = 1\n")
        self.assertEqual(self.run_tool("--require-path-literals").returncode, 1)

    def test_config_errors(self):
        for data in ({"version": 2}, {"version": 1, "width": 0}, {"version": 1, "versions": ["../v"]},
                     {"version": 1, "suffixes": ["py"]}, {"version": 1, "x": 1}):
            with self.subTest(data=data), self.assertRaises(alembic_lint.ConfigError):
                alembic_lint.parse_config(data)

    def test_templates_parse(self):
        for path in sorted((ROOT / "templates/alembic-lint").glob("*.toml")):
            with self.subTest(path=path.name):
                alembic_lint.parse_config(tomllib.loads(path.read_text(encoding="utf-8")))


class JournalUpdateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="kt-journal-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "core.autocrlf", "false")
        self.write("README.md", "x\n")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "c")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def run_tool(self, *args):
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(JOURNAL), "--root", str(self.root),
                               *args], capture_output=True, text=True, encoding="utf-8")

    def test_staged_source_needs_fragment(self):
        self.write("src/a.py", "x = 1\n")
        self.git("add", "src/a.py")
        self.assertEqual(self.run_tool("--staged").returncode, 1)
        self.write("docs/journal.d/README.md", "안내\n")
        self.git("add", "docs/journal.d/README.md")
        self.assertEqual(self.run_tool("--staged").returncode, 1)
        self.write("docs/journal.d/a.md", "## 기록\n")
        self.git("add", "docs/journal.d/a.md")
        self.assertEqual(self.run_tool("--staged").returncode, 0)

    def test_rename_or_blank_line_is_not_a_record(self):
        self.write("docs/journal.d/old.md", "## 옛 기록\n")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "c")
        self.git("mv", "docs/journal.d/old.md", "docs/journal.d/new.md")
        self.write("src/a.py", "x = 1\n")
        self.git("add", "-A")
        self.assertEqual(self.run_tool("--staged").returncode, 1)
        self.write("docs/journal.d/blank.md", "\n\n")
        self.git("add", "-A")
        self.assertEqual(self.run_tool("--staged").returncode, 1)

    def test_base_mode_and_custom_watch(self):
        self.git("checkout", "-q", "-b", "pr")
        self.write("app/main.py", "x = 1\n")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "c")
        self.assertEqual(self.run_tool("--base", "main").returncode, 0)
        self.assertEqual(self.run_tool("--base", "main", "--watch", "app/*").returncode, 1)


if __name__ == "__main__":
    unittest.main()
