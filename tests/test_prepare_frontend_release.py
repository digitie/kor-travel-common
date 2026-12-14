# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""릴리즈 출처와 압축 파일 변조 거부."""
from argparse import Namespace
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import prepare_frontend_release as release  # noqa: E402


class ReleaseTests(unittest.TestCase):
    def test_run_and_zip_identity(self):
        sha = "a" * 40
        info = dict(head_sha=sha, head_branch="main", event="push", path=".github/workflows/docs.yml",
                    repository={"full_name": release.REPO})
        jobs = {"jobs": [{"name": "packages", "conclusion": "success"}]}
        blob = b"zip"
        artifact = dict(name="common-release-packs-" + sha, id=1, expired=False, size_in_bytes=len(blob),
                        digest="sha256:" + hashlib.sha256(blob).hexdigest())

        def read(path):
            return { "runs/1": json.dumps(info).encode(), "runs/1/jobs": json.dumps(jobs).encode(),
                     "runs/1/artifacts": json.dumps({"artifacts": [artifact]}).encode(),
                     "artifacts/1/zip": blob }[path]

        with patch.object(release, "api", side_effect=read):
            self.assertEqual(release.download(sha, 1), (artifact, blob))
            for field, value in (("event", "pull_request"), ("head_sha", "b" * 40), ("head_branch", "feature")):
                with patch.dict(info, {field: value}), self.assertRaises(ValueError):
                    release.download(sha, 1)
            artifact["digest"] = "sha256:" + "0" * 64
            with self.assertRaises(ValueError):
                release.download(sha, 1)

    def test_unexpected_file_not_written(self):
        blob = io.BytesIO()
        with ZipFile(blob, "w") as z:
            z.writestr("../x", b"file")
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            release.verify(dict.fromkeys(release.NAMES, "1.0.0"), "a" * 40, blob.getvalue(), {}, Path(tmp))


SOURCE, HEAD, REF, TREE = (letter * 40 for letter in "abcd")


def registry(ref, tree, **extra):
    pin = dict(repo=f"https://github.com/{release.REPO}", ref=ref, packageTree=tree, **extra)
    return json.dumps({"providers": {"packages": {"kor-travel-common": pin}}, "policy": 1}).encode()


class CatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "common"
        self.root.mkdir()
        self.versions = self.root / "versions.json"
        self.before = registry("e" * 40, "f" * 40)
        self.after = registry(SOURCE, TREE)
        self.versions.write_bytes(self.after)
        self.git_data = {
            ("rev-parse", "HEAD"): HEAD.encode(),
            ("show", SOURCE + ":versions.json"): self.before,
            ("show", HEAD + ":versions.json"): self.after,
            ("cat-file", "-t", TREE): b"tree",
        }
        for sha in (HEAD, SOURCE, REF):
            self.git_data["cat-file", "-t", sha] = b"commit"
            self.git_data["merge-base", "--is-ancestor", sha, HEAD] = b""
            self.git_data["rev-parse", "--verify", sha + ":" + release.PYTHON_PACKAGE] = TREE.encode()
        self.git = self.enterContext(patch.object(release, "git", side_effect=self.git_read))

    def git_read(self, root, *args):
        self.assertEqual(root, self.root)
        if args[0] == "diff":
            return b""
        result = self.git_data[args]
        if isinstance(result, Exception):
            raise result
        return result

    def check(self, data):
        self.versions.write_bytes(data)
        self.git_data["show", HEAD + ":versions.json"] = data
        return release.check_source(self.root, SOURCE)

    def test_committed_pin_or_unchanged_registry(self):
        self.assertEqual(self.check(self.before), HEAD)
        self.assertEqual(self.check(self.after), HEAD)
        self.assertEqual(self.check(registry(REF, TREE)), HEAD)
        self.git.assert_any_call(self.root, "merge-base", "--is-ancestor", REF, HEAD)
        self.git.assert_any_call(self.root, "diff", "--quiet", SOURCE, HEAD, "--",
                                 "packages", "frontend-dependencies.json", "package-lock.json")
        paths = ("packages", "frontend-dependencies.json", "package-lock.json",
                 "versions.json", "frontend-artifacts.json")
        self.git.assert_any_call(self.root, "diff", "--quiet", "--cached", HEAD, "--", *paths)
        self.git.assert_any_call(self.root, "diff", "--quiet", "--", *paths)

    def test_only_pin_fields_may_change(self):
        for data in (registry("main", TREE), registry(SOURCE, "d" * 39), registry(SOURCE, TREE, extra=True),
                     self.after.replace(b"digitie/", b"other/"), self.after.replace(b": 1}", b": true}"),
                     self.after.replace(b'"policy":', b'"policy": 1, "policy":'), self.after + b"\n"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.check(data)

    def test_same_sha_in_other_provider_is_not_a_common_pin(self):
        def with_other(data, ref):
            return b'{"other": "' + ref.encode() + b'", ' + data[1:]

        self.git_data["show", SOURCE + ":versions.json"] = with_other(self.before, "e" * 40)
        self.assertEqual(self.check(with_other(self.after, "e" * 40)), HEAD)
        with self.assertRaises(ValueError):
            self.check(with_other(self.after, SOURCE))

    def test_uncommitted_pin_fails_even_when_valid(self):
        self.git_data["show", HEAD + ":versions.json"] = self.before
        with self.assertRaises(ValueError):
            release.check_source(self.root, SOURCE)

    def test_ref_must_be_ancestor_commit_with_unchanged_package_tree(self):
        for sha in (SOURCE, REF):
            key = ("merge-base", "--is-ancestor", sha, HEAD)
            with patch.dict(self.git_data, {key: subprocess.CalledProcessError(1, "git")}):
                with self.assertRaises(subprocess.CalledProcessError):
                    self.check(registry(REF, TREE))
        for sha in (SOURCE, REF, HEAD):
            key = ("rev-parse", "--verify", sha + ":" + release.PYTHON_PACKAGE)
            with patch.dict(self.git_data, {key: b"0" * 40}), self.assertRaises(ValueError):
                self.check(registry(REF, TREE))
        for sha in (REF, TREE):
            with patch.dict(self.git_data, {("cat-file", "-t", sha): b"blob"}), self.assertRaises(ValueError):
                self.check(registry(REF, TREE))

    def test_announcement_matches_stdout_and_identical_rerun_is_read_only(self):
        path = self.root.parent / "release.md"
        args = Namespace(source=SOURCE, run=5, apply=False, announcement=path, output=None)
        self.git_data["show", HEAD + ":frontend-artifacts.json"] = b"{}\n"
        (self.root / "frontend-artifacts.json").write_bytes(b"{}\n")
        for name in release.NAMES:
            self.git_data["show", SOURCE + ":packages/" + name.split("/")[1] + "/package.json"] = b'{"version":"1.0.0"}'
        asset = {"id": 7, "digest": "sha256:" + "0" * 64}
        self.enterContext(patch.object(release, "__file__", str(self.root / "tools" / "prepare.py")))
        self.enterContext(patch.object(release, "download", return_value=(asset, b"zip")))
        self.enterContext(patch.object(release, "verify", return_value=dict.fromkeys(release.NAMES, "1" * 64)))
        with redirect_stdout(io.StringIO()) as first:
            release.prepare(args)
        content = first.getvalue()
        self.assertIn("actions/runs/5/artifacts/7", content)
        for value in (SOURCE, HEAD, asset["digest"], *release.NAMES):
            self.assertIn(value, content)
        self.assertEqual(path.read_bytes(), content.encode())
        stamp = path.stat().st_mtime_ns
        with redirect_stdout(io.StringIO()) as second:
            release.prepare(args)
        self.assertEqual(second.getvalue(), content)
        self.assertEqual(path.stat().st_mtime_ns, stamp)
        path.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            release.prepare(args)
        self.assertEqual(path.read_bytes(), b"keep")

    def test_announcement_rejects_repository_paths_and_non_markdown(self):
        folder = self.root.parent
        for path in (self.root / "release.md", folder / "report.txt"):
            with self.assertRaises(ValueError):
                release.write_announcement(self.root, path, b"notice")
            self.assertFalse(path.exists())

    def test_announcement_rejects_symlinks(self):
        folder = self.root.parent
        link = folder / "alias.md"
        try:
            link.symlink_to(folder / "missing.md")
            (folder / "alias").symlink_to(self.root, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"symlink unavailable: {exc}")
        for path in (link, folder / "alias" / "release.md"):
            with self.assertRaises(ValueError):
                release.write_announcement(self.root, path, b"notice")
        self.assertFalse((folder / "missing.md").exists())
        self.assertFalse((self.root / "release.md").exists())
