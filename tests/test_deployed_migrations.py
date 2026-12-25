# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""배포한 migration 검사기를 임시 저장소로 검증한다."""

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/deployed_migrations.py"
CONFIG = "kor-travel-common.policy.toml"
HEAD = 'schema = "kor-travel-common.policy.v1"\nrepo = "fixture"\n'
LIST, VERSIONS = "alembic/deployed.sha256", "alembic/versions"


class DeployedMigrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="kt-deployed-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "app"
        self.root.mkdir()
        self.git("init", "-q")
        self.configure("max-pending = 1\n")
        self.write(LIST, "# 운영에 배포한 파일\n")
        self.write(f"{VERSIONS}/__init__.py", "")
        self.write(f"{VERSIONS}/0001_init.py", "one\n")
        self.first = self.commit()

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.autocrlf=false", *args],
            check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()

    def configure(self, extra="", versions=VERSIONS, path=LIST):
        self.write(CONFIG, f'{HEAD}\n[[deployed]]\nversions = "{versions}"\nlist = "{path}"\n{extra}')

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def read(self, name=LIST):
        return (self.root / name).read_text(encoding="utf-8")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "x")
        return self.git("rev-parse", "HEAD")

    def run_tool(self, *args, code=0, says=""):
        done = subprocess.run([sys.executable, "-B", "-X", "utf8", str(TOOL), "--root", str(self.root), *args],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        self.assertIn(says, done.stdout + done.stderr)

    def check(self, *bases, **expected):
        self.run_tool("check", *(part for base in bases for part in ("--base", base)), **expected)

    def recorded(self):
        """첫 파일을 배포하고 적은 커밋."""
        self.run_tool("record", self.first, says="0001_init.py")
        return self.commit()

    def test_a_file_is_free_until_recorded_then_fixed(self):
        self.write(f"{VERSIONS}/0001_init.py", "changed\n")
        released = self.commit()
        self.check(self.first)
        self.run_tool("record", released, says=hashlib.sha256(b"changed\n").hexdigest() + "  0001_init.py")
        self.assertNotIn("__init__", self.read())
        base = self.commit()
        self.check(base)
        self.run_tool("record", released, says="더할 것이 없다")

        self.write(f"{VERSIONS}/0001_init.py", "again\n")
        self.commit()
        self.check(base, code=1, says="0001_init.py: 배포한 뒤 바뀌었다")

    def test_checkout_line_endings_do_not_matter(self):
        base = self.recorded()
        (self.root / VERSIONS / "0001_init.py").write_bytes(b"one\r\n")
        self.check(base)

    def test_deleting_or_renaming_a_deployed_file_fails(self):
        base = self.recorded()
        self.git("mv", f"{VERSIONS}/0001_init.py", f"{VERSIONS}/0001_start.py")
        self.commit()
        self.check(base, code=1, says="0001_init.py: 배포한 파일이 없다")
        self.git("rm", "-q", f"{VERSIONS}/0001_start.py")
        self.write(f"{VERSIONS}/0002_next.py", "two\n")
        self.commit()
        self.check(base, code=1, says="0001_init.py: 배포한 파일이 없다")

    def test_the_list_only_grows(self):
        base = self.recorded()
        self.write(f"{VERSIONS}/0001_init.py", "changed\n")
        self.write(LIST, hashlib.sha256(b"changed\n").hexdigest() + "  0001_init.py\n")
        self.commit()
        self.check(says="그대로다")
        self.check(base, code=1, says="해시를 바꿨다")
        self.write(LIST, "# 지움 0001_init.py: 파일은 남아 있다\n")
        self.commit()
        self.check(base, code=1, says="줄을 지웠다")

    def test_a_squash_removes_a_line_with_its_file_and_a_reason(self):
        base = self.recorded()
        self.git("rm", "-q", f"{VERSIONS}/0001_init.py")
        self.write(f"{VERSIONS}/0100_base.py", "all\n")
        self.write(LIST, "# 운영에 배포한 파일\n")
        self.commit()
        self.check(base, code=1, says="# 지움 0001_init.py")
        self.write(LIST, "# 지움 0001_init.py: 0100_base.py로 합쳤다\n")
        self.commit()
        self.check(base, says="사람이 확인할 것: " + LIST)
        self.configure()
        self.commit()
        self.check(base, says="max-pending을 올리거나 지웠다")

    def test_moving_or_dropping_the_list_fails(self):
        base = self.recorded()
        self.git("mv", LIST, "alembic/other.sha256")
        self.configure(path="alembic/other.sha256")
        self.commit()
        self.check(base, code=1, says="빼거나 옮겼다")

    def test_narrowing_the_settings_fails(self):
        self.configure('suffixes = [".py", ".sql"]\n')
        self.write(f"{VERSIONS}/sql/1.sql", "select 1;\n")
        self.run_tool("record", self.commit())
        base = self.commit()
        # 배포한 내용을 다른 폴더에 남겨 두고 진짜 파일을 고친다.
        self.write("alembic/old/0001_init.py", "one\n")
        self.write("alembic/old/sql/1.sql", "select 1;\n")
        self.write(f"{VERSIONS}/0001_init.py", "changed\n")
        self.configure('suffixes = [".py", ".sql"]\n', versions="alembic/old")
        self.commit()
        self.check(base, code=1, says="versions를 바꿨다")
        self.git("reset", "-q", "--hard", base)
        self.configure()
        self.write(f"{VERSIONS}/sql/1.sql", "select 2;\n")
        self.write(LIST, "\n".join(line for line in self.read().splitlines() if "sql" not in line) + "\n# 지움 sql/1.sql: 뺐다\n")
        self.commit()
        self.check(base, code=1, says="suffixes에서 .sql를 뺐다")
        self.check(base, code=1, says="sql/1.sql의 줄을 지웠다")

    def test_a_branch_behind_the_base_is_not_blamed(self):
        self.git("checkout", "-q", "-b", "behind")
        self.write("README.md", "x\n")
        behind = self.commit()
        self.git("checkout", "-q", "-b", "ahead", self.first)
        base = self.recorded()
        self.git("checkout", "-q", behind)
        self.check(base)
        self.git("checkout", "-q", "--orphan", "alone")
        self.commit()
        self.check(base, code=2, says="갈라진 커밋을 찾지 못했습니다")

    def test_every_base_is_compared(self):
        base = self.recorded()
        self.write(LIST, "")
        dropped = self.commit()
        self.check(dropped)
        self.check(dropped, base, code=1, says="줄을 지웠다")

    def test_a_forgotten_record_is_found_at_the_next_file(self):
        self.write(f"{VERSIONS}/0002_next.py", "two\n")
        self.commit()
        self.check(self.first, code=1, says="목록에 없는 파일이 2개다")
        self.recorded()
        self.check(self.first)
        self.configure()
        self.write(f"{VERSIONS}/0003_more.py", "three\n")
        self.commit()
        self.check(self.first)

    def test_record_refuses_changed_files_and_foreign_commits(self):
        self.write(f"{VERSIONS}/0001_init.py", "changed\n")
        self.commit()
        before = self.read()
        self.run_tool("record", self.first, code=2, says="0001_init.py")
        self.assertEqual(self.read(), before)
        released = self.commit()
        self.git("reset", "-q", "--hard", self.first)
        self.run_tool("record", released, code=2, says="지금 branch에 배포한 커밋이 없습니다")
        self.run_tool("record", "0" * 40, code=2, says="커밋을 찾지 못했습니다")

    def test_sql_files_and_subfolders(self):
        self.configure('suffixes = [".py", ".sql"]\n')
        self.write(f"{VERSIONS}/sql/0001.sql", "select 1;\n")
        released = self.commit()
        self.run_tool("record", released, says="sql/0001.sql")
        base = self.commit()
        self.write(f"{VERSIONS}/sql/0001.sql", "select 2;\n")
        self.commit()
        self.check(base, code=1, says="sql/0001.sql: 배포한 뒤 바뀌었다")

    def test_bad_settings_never_pass(self):
        for name, setting in {
            "없는 폴더": {"versions": "alembic/none"}, "없는 목록": {"path": "alembic/none.sha256"},
            "저장소 밖": {"versions": "../outside"}, "절대 경로": {"path": "/etc/hosts"},
            "빈 확장자": {"extra": "suffixes = []\n"}, "음수": {"extra": "max-pending = -1\n"},
            "모르는 키": {"extra": "pending = 1\n"}, "migration이 없는 폴더": {"versions": "docs"},
        }.items():
            with self.subTest(name):
                self.write("docs/a.md", "a\n")
                self.configure(**setting)
                self.commit()
                self.check(code=2, says="설정 오류")
        self.write(CONFIG, HEAD)
        self.check(code=2, says="[[deployed]]가 없습니다")
        self.configure()
        self.write(LIST, "abc 0001_init.py\n")
        self.commit()
        self.check(code=2, says=f"{LIST}:1")
        self.check("0" * 40, code=2, says="커밋을 찾지 못했습니다")

    def link(self, name, target):
        """권한 없이도 되도록 Git에 직접 링크를 넣는다."""
        blob = subprocess.run(["git", "-C", str(self.root), "hash-object", "-w", "--stdin"], input=target.encode(),
                              check=True, capture_output=True).stdout.decode().strip()
        self.git("update-index", "--add", "--cacheinfo", f"120000,{blob},{name}")
        self.git("commit", "-q", "-m", "link")

    def test_links_fail(self):
        self.link(f"{VERSIONS}/0002_link.py", "../../secret.py")
        self.check(code=2, says="0002_link.py: 보통 파일이 아닙니다")
        self.git("reset", "-q", "--hard", self.first)
        self.link(LIST, "other")
        self.check(code=2, says="보통 파일이 아닙니다")

    @unittest.skipIf(os.name == "nt", "Windows는 링크를 만들 권한이 따로 필요하다")
    def test_a_linked_folder_fails(self):
        (self.root / "linked").symlink_to(self.root / VERSIONS, target_is_directory=True)
        self.configure(versions="linked")
        self.commit()
        self.check(code=2, says="설정 오류")


if __name__ == "__main__":
    unittest.main()
