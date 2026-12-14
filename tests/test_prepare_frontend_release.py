# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""릴리즈 출처와 압축 파일 변조 거부."""
import hashlib
import io
import json
from pathlib import Path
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
