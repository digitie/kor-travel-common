# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""common 모듈 사본 검사기의 매니페스트 검증·SHA 대조·참조 상수 확인을 검증한다."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/check_vendored_copies.py"
sys.path.insert(0, str(ROOT / "tools"))

import check_vendored_copies as vendored  # noqa: E402


SOURCE = "packages/py/kor-travel-common/src/kortravelcommon/mod.py"
BODY = b"VALUE = 1\n"
DIGEST = hashlib.sha256(BODY).hexdigest()


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True).stdout.decode().strip()


class VendoredCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="kt-vendored-")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.common = base / "common"
        self.consumer = base / "consumer"
        self.common.mkdir()
        self.consumer.mkdir()
        git(self.common, "init", "-q")
        git(self.common, "config", "core.autocrlf", "false")
        (self.common / SOURCE).parent.mkdir(parents=True)
        (self.common / SOURCE).write_bytes(BODY)
        git(self.common, "add", "-A")
        git(self.common, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "c")
        self.commit = git(self.common, "rev-parse", "HEAD")
        self.copy = self.consumer / "scripts/_common/mod.py"
        self.copy.parent.mkdir(parents=True)
        self.copy.write_bytes(BODY)
        (self.consumer / "scripts/run.py").write_text(f'_SHA = "{DIGEST}"\n', encoding="utf-8")
        self.manifest = {
            "schema": vendored.SCHEMA,
            "common_commit": self.commit,
            "copies": [{"path": "scripts/_common/mod.py", "source": SOURCE, "sha256": DIGEST,
                        "referenced_by": ["scripts/run.py"]}],
        }
        self.save()

    def save(self):
        (self.consumer / vendored.DEFAULT_MANIFEST).write_text(json.dumps(self.manifest), encoding="utf-8")

    def run_tool(self, *args, common=True):
        extra = ["--common-root", str(self.common)] if common else []
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--root", str(self.consumer),
                               *extra, *args], capture_output=True, text=True, encoding="utf-8")

    def test_matching_copy_passes(self):
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1개", result.stdout)

    def test_drifted_copy_fails_without_printing_content(self):
        self.copy.write_bytes(b"SECRET_MARKER = 2\n")
        result = self.run_tool(common=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("선언한 sha256과 다르다", result.stderr)
        self.assertNotIn("SECRET_MARKER", result.stdout + result.stderr)

    def test_manifest_sha_must_match_pinned_common(self):
        changed = b"VALUE = 2\n"
        self.copy.write_bytes(changed)
        digest = hashlib.sha256(changed).hexdigest()
        self.manifest["copies"][0]["sha256"] = digest
        (self.consumer / "scripts/run.py").write_text(digest, encoding="utf-8")
        self.save()
        self.assertEqual(self.run_tool(common=False).returncode, 0)
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("common@", result.stderr)

    def test_reference_constant_must_follow(self):
        (self.consumer / "scripts/run.py").write_text('_SHA = "old"\n', encoding="utf-8")
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("리터럴", result.stderr)

    def test_unknown_commit_is_input_error(self):
        self.manifest["common_commit"] = "0" * 40
        self.save()
        self.assertEqual(self.run_tool().returncode, 2)

    def test_symlinked_copy_is_rejected(self):
        self.copy.unlink()
        try:
            self.copy.symlink_to(self.common / SOURCE)
        except OSError:
            self.skipTest("심볼릭 링크를 만들 수 없음")
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("링크", result.stderr)

    def test_pinned_commit_must_be_on_common_branch(self):
        main = git(self.common, "rev-parse", "--abbrev-ref", "HEAD")
        self.assertEqual(self.run_tool("--common-branch", main).returncode, 0)
        git(self.common, "checkout", "-q", "-b", "unreviewed")
        (self.common / SOURCE).write_bytes(b"VALUE = 3\n")
        git(self.common, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "x")
        side = git(self.common, "rev-parse", "HEAD")
        self.copy.write_bytes(b"VALUE = 3\n")
        digest = hashlib.sha256(b"VALUE = 3\n").hexdigest()
        self.manifest["common_commit"] = side
        self.manifest["copies"][0]["sha256"] = digest
        (self.consumer / "scripts/run.py").write_text(digest, encoding="utf-8")
        self.save()
        self.assertEqual(self.run_tool().returncode, 0)
        result = self.run_tool("--common-branch", main)
        self.assertEqual(result.returncode, 1)
        self.assertIn("머지된 커밋이 아니다", result.stderr)

    def test_crlf_only_difference_is_named(self):
        self.copy.write_bytes(BODY.replace(b"\n", b"\r\n"))
        result = self.run_tool(common=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("CRLF", result.stderr)

    def test_backup_engine_files_are_one_group(self):
        """db_backup.py와 db_restore_swap.py는 한 커밋·한 디렉터리의 묶음이다(상대 import)."""
        core = "packages/py/kor-travel-common/src/kortravelcommon/"
        for name in ("db_backup.py", "db_restore_swap.py"):
            (self.common / core).mkdir(parents=True, exist_ok=True)
            (self.common / core / name).write_bytes(f"# {name}\n".encode())
        git(self.common, "add", "-A")
        git(self.common, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "e")
        self.manifest["common_commit"] = git(self.common, "rev-parse", "HEAD")

        def entry(name, folder):
            body = f"# {name}\n".encode()
            target = self.consumer / folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
            return {"path": f"{folder}/{name}", "source": core + name,
                    "sha256": hashlib.sha256(body).hexdigest()}

        base = self.manifest["copies"][:1]
        # 한쪽만 있으면 거절한다.
        self.manifest["copies"] = base + [entry("db_backup.py", "svc/_common")]
        self.save()
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("db_restore_swap.py", result.stderr)
        self.assertIn("한 묶음", result.stderr)
        # 서로 다른 디렉터리면 거절한다.
        self.manifest["copies"] = base + [entry("db_backup.py", "svc/_common"),
                                          entry("db_restore_swap.py", "svc/other")]
        self.save()
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("한 디렉터리", result.stderr)
        # 사본 이름을 바꾸면(상대 import `from .db_backup import …`가 깨진다) 거절한다.
        renamed = entry("db_restore_swap.py", "svc/_common")
        renamed["path"] = "svc/_common/restore_swap_copy.py"
        (self.consumer / "svc/_common/restore_swap_copy.py").write_bytes(b"# db_restore_swap.py\n")
        self.manifest["copies"] = base + [entry("db_backup.py", "svc/_common"), renamed]
        self.save()
        result = self.run_tool()
        self.assertEqual(result.returncode, 1)
        self.assertIn("파일 이름이 원본", result.stderr)
        self.assertIn("restore_swap_copy.py", result.stderr)
        # 둘 다 같은 디렉터리·같은 커밋이면 통과한다.
        self.manifest["copies"] = base + [entry("db_backup.py", "svc/_common"),
                                          entry("db_restore_swap.py", "svc/_common")]
        self.save()
        self.assertEqual(self.run_tool().returncode, 0, self.run_tool().stderr)

    def test_print_commit(self):
        result = self.run_tool("--print-commit", common=False)
        self.assertEqual(result.stdout.strip(), self.commit)


class ManifestTests(unittest.TestCase):
    def test_rejects_bad_manifests(self):
        good = {"schema": vendored.SCHEMA, "common_commit": "a" * 40,
                "copies": [{"path": "a.py", "source": "b.py", "sha256": "c" * 64}]}
        vendored.parse_manifest(good)
        mutations = [
            {"schema": "x"},
            {"common_commit": "main"},
            {"copies": []},
            {"extra": 1},
            {"copies": [{"path": "../a.py", "source": "b.py", "sha256": "c" * 64}]},
            {"copies": [{"path": "a.py", "source": "b.py", "sha256": "C" * 64}]},
            {"copies": [{"path": "a.py", "source": "b.py", "sha256": "c" * 64, "mode": 1}]},
            {"copies": [{"path": "a.py", "source": "b.py", "sha256": "c" * 64},
                        {"path": "A.py", "source": "b.py", "sha256": "c" * 64}]},
        ]
        for change in mutations:
            with self.subTest(change=change), self.assertRaises(vendored.InputError):
                vendored.parse_manifest({**good, **change})

    def test_consumer_templates_point_at_existing_common_sources(self):
        for path in sorted((ROOT / "templates/vendored").glob("*.json")):
            with self.subTest(path=path.name):
                manifest = vendored.parse_manifest(json.loads(path.read_text(encoding="utf-8")))
                for copy in manifest["copies"]:
                    self.assertTrue((ROOT / copy["source"]).is_file(), copy["source"])


if __name__ == "__main__":
    unittest.main()
