# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
from pathlib import Path
import base64
import hashlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import mobile_login as tool  # noqa: E402


class MobileLoginTest(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        root = Path(sandbox.name)
        self.archive = root / "fixture.tgz"
        self.dest = root / "expo"
        self.catalog = root / "catalog.json"
        stub = patch.object(tool, "CATALOG", self.catalog)
        stub.start()
        self.addCleanup(stub.stop)
        self.make()

    def make(self, extra="dist/web.js"):
        with tarfile.open(self.archive, "w:gz") as tar:
            for path in (*tool.FILES, "package.json", extra):
                item = tarfile.TarInfo("package/" + path)
                data = b'{"name":"@kor-travel/ui","version":"1.19.0"}' if path == "package.json" else b"source"
                item.size = len(data)
                tar.addfile(item, io.BytesIO(data))
        sri = base64.b64encode(hashlib.sha512(self.archive.read_bytes()).digest()).decode()
        pin = dict(filename=self.archive.name, version="1.19.0", integrity="sha512-" + sri)
        self.catalog.write_text(json.dumps({"packages": {"@kor-travel/ui": pin}}))

    def test_roundtrip(self):
        for app in ("pinvi", "fuel"):
            files = tool.extract(self.archive, "@" + app + "/mobile-login")
            self.assertNotIn("web.js", files)
            self.assertNotIn("dependencies", json.loads(files["package.json"]))
            root = self.dest.parent / app
            tool.sync(root, files, True)
            tool.sync(root, files)
            with self.assertRaises(FileExistsError):
                tool.sync(root, files, True)

    def test_tampering(self):
        files = tool.extract(self.archive, "@pinvi/mobile-login")
        tool.sync(self.dest, files, True)
        path = self.dest / "login-client.js"
        path.write_bytes(b"other")
        with self.assertRaises(ValueError):
            tool.sync(self.dest, files)
        path.unlink()
        with self.assertRaises(ValueError):
            tool.sync(self.dest, files)
        self.archive.write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "integrity"):
            tool.extract(self.archive, "@pinvi/mobile-login")

    def test_tree_drift(self):
        for extra in ("NOTICE", "android-google/android/unknown.gradle"):
            self.make(extra)
            with self.assertRaises(ValueError):
                tool.extract(self.archive, "@fuel/mobile-login")
