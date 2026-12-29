# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""월간 점검에서 태그와 SHA를 구분하고 미확인 결과를 성공으로 간주하지 않는다."""

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from tools import version_freshness as vf

SHA = "a" * 40
OLD = "sha256:" + "1" * 64
NEW = "sha256:" + "2" * 64


class FreshnessTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_inventory_is_read_only_and_offline_by_default(self):
        self.put("app/Dockerfile.web", f"ARG BASE=node:26-slim@{OLD}\nFROM --platform=$BUILDPLATFORM "
                 "$BASE AS builder\nFROM builder AS app\nFROM scratch\n")
        self.put("deploy/local.Dockerfile", "FROM example.invalid:5000/app:1.3\n")
        self.put("docker-compose.dev.yml", "services:\n  db:\n    image: 'postgres:18' # 주석\n")
        self.put(".github/workflows/test.yaml", f"steps:\n  - uses: actions/checkout@{SHA} # v7.0.1\n"
                 "  - uses: ./local\n  - uses: docker://busybox:1\n")
        self.put("node_modules/p/Dockerfile", "FROM ignored\n")
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with patch.object(vf, "fetch", side_effect=AssertionError), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(vf.main(["--root", str(self.root)]), 0)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        rows = list(vf.scan(self.root))
        self.assertEqual(len(rows), 5)
        self.assertIn(("app/Dockerfile.web:2", vf.Pin("이미지", "node", "26-slim", OLD)), rows)
        self.assertIn(("docker-compose.dev.yml:3", vf.Pin("이미지", "postgres", "18")), rows)
        self.assertIn("example.invalid:5000/app | 1.3", out.getvalue())
        self.assertIn(SHA + " # v7.0.1", out.getvalue())
        self.assertEqual(out.getvalue().count("| 확인하지 못함 | 확인하지 못함 |"), 5)

    def test_digest_beats_the_version_label_and_variant_is_preserved(self):
        def get(url):
            if url.endswith("?page_size=100"):
                return {"results": [{"name": "26.1.0-slim", "digest": NEW}, {"name": "27.0.0", "digest": NEW}]}
            self.assertTrue(url.endswith("/slim"))
            return {"digest": NEW}

        pin = vf.Pin("이미지", "node", "26.1.0-slim", OLD)
        self.assertEqual(vf.compare(pin, get), ("26.1.0-slim@" + NEW, "digest 다름"))
        self.assertEqual(vf.compare(pin._replace(digest=NEW), get)[1], "digest 일치")

    def test_tag_only_compares_the_resolved_digest(self):
        pin = vf.Pin("이미지", "postgres", "18")
        get = lambda url: {"digest": OLD if url.endswith("/18") else NEW}
        self.assertEqual(vf.compare(pin, get)[1], "digest 다름 (태그만 지정)")
        self.assertEqual(vf.compare(pin._replace(ref="", digest=NEW), get)[1], "digest 일치")

    def test_latest_release_resolves_annotated_tag_and_compares_sha_not_comment(self):
        get = Mock(side_effect=[
            {"tag_name": "v7.0.1"}, {"object": {"type": "tag", "sha": "b" * 40}},
            {"object": {"type": "commit", "sha": SHA}},
        ])
        pin = vf.Pin("Action", "actions/checkout", "c" * 40, comment="v7.0.1")
        self.assertEqual(vf.compare(pin, get), (f"v7.0.1 ({SHA})", "SHA 다름"))
        get = Mock(side_effect=[{"tag_name": "v7.0.1"}, {"object": {"type": "commit", "sha": SHA}}])
        self.assertEqual(vf.compare(pin._replace(ref=SHA, comment="v6"), get)[1], "SHA 일치, 주석 다름")

    def test_network_failure_or_bad_data_never_reports_a_match(self):
        for pin in (vf.Pin("Action", "actions/checkout", SHA), vf.Pin("이미지", "node", "26", OLD)):
            for get in (Mock(side_effect=TimeoutError), Mock(return_value={}), Mock(return_value={"digest": "bad"})):
                self.assertEqual(vf.compare(pin, get), (vf.UNKNOWN, vf.UNKNOWN))

    def test_private_locations_and_placeholders_are_not_requested(self):
        self.put("compose.yaml", "image: private.invalid/web:1\nimage: ${IMAGE}\n")
        self.put(".github/workflows/ci.yml", f"uses: private/repo/path@{SHA}\n")
        get = Mock(side_effect=AssertionError)
        self.assertEqual(vf.report(self.root, get).count("| 확인하지 못함 | 확인하지 못함 |"), 3)
        get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
