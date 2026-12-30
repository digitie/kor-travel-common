# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""오프라인 통합 지도의 입력 검증과 바이트 재현성을 검사한다."""

from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import collect_manifests as cm


class CollectManifestsTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.out = self.root / "map.md"
        self.gates = self.root / "gates.md"
        self.gates.write_bytes(f"머리\r\n{cm.START}\n이전 표\n{cm.END}\r\n꼬리".encode())
        self.args = ["--out", str(self.out), "--readiness", str(self.gates)]
        self.manifest = json.loads((cm.ROOT / "templates/manifests/map.lock.json").read_bytes())

    def call(self, *args):
        with redirect_stderr(StringIO()):
            return cm.main([*self.args, *args])

    def test_idempotence_and_bytes_outside_markers(self):
        self.assertEqual(self.call("--write"), 0)
        one = self.out.read_bytes(), self.gates.read_bytes()
        self.assertIn(b"(standards/frontend-libraries.md)", one[0])
        self.assertNotIn(b"\r", one[0])
        self.assertTrue(one[1].startswith(f"머리\r\n{cm.START}".encode()))
        self.assertTrue(one[1].endswith(f"{cm.END}\r\n꼬리".encode()))
        self.assertEqual(self.call("--write"), 0)
        self.assertEqual(one, (self.out.read_bytes(), self.gates.read_bytes()))
        self.assertEqual(self.call("--check"), 0)

    def test_check_detects_each_output_without_rewriting(self):
        for path in (self.out, self.gates):
            self.assertEqual(self.call("--write"), 0)
            changed = path.read_bytes().replace(b"\n", b"\r\n")
            path.write_bytes(changed)
            self.assertEqual(self.call("--check"), 1)
            self.assertEqual(path.read_bytes(), changed)

    def test_invalid_markers_leave_both_outputs_untouched(self):
        for text in ("", cm.END + cm.START, cm.START * 2 + cm.END):
            self.gates.write_text(text, encoding="utf-8")
            self.assertEqual(self.call("--write"), 2)
            self.assertFalse(self.out.exists())
            self.assertEqual(self.gates.read_text(encoding="utf-8"), text)

    def test_consumer_uses_registry_and_pin_and_rejects_wrong_repo(self):
        data = json.loads((cm.ROOT / "versions.json").read_bytes())
        data["consumers"]["kor-travel-map"]["enforce"] = "fail"
        registry = self.root / "registry.json"
        registry.write_text(json.dumps(data), encoding="utf-8")
        self.manifest["ui"]["version"] = "1.2.3"
        path = self.root / "kor-travel-common.lock.json"
        path.write_text(json.dumps(self.manifest), encoding="utf-8")
        args = ["--consumer", f"map={self.root}"]
        self.assertEqual(self.call(*args, "--registry", str(registry)), 0)
        text = self.out.read_text(encoding="utf-8")
        self.assertIn("| fail |", text)
        self.assertIn("1.2.3", text)
        pin = next(row for row in cm.load_pins(cm.ROOT / "consumers.pins.json") if row["role"] == "map-ui")
        self.assertIn(pin["revision"], text)
        self.assertNotIn("pinvi", text)
        self.assertEqual(self.call("--consumer", f"geo={self.root}"), 2)
        self.assertEqual(self.call(*args, *args), 2)

    def test_no_implicit_fallback_to_templates(self):
        args = ["--consumer", f"map={self.root}"]
        self.assertEqual(self.call(*args), 2)
        self.assertEqual(self.call(*args, "--allow-missing"), 0)
        self.assertIn("매니페스트 없음", self.out.read_text(encoding="utf-8"))
        self.assertIn("OPEN(파일 없음)", self.gates.read_text(encoding="utf-8"))
        (self.root / "kor-travel-common.lock.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.call(*args, "--allow-missing"), 2)

    def test_input_order_and_missing_pin_do_not_invent_a_revision(self):
        consumers = []
        for app in ("map", "forest"):
            root = self.root / app
            root.mkdir()
            data = dict(self.manifest, repo=f"kor-travel-{app}")
            (root / "kor-travel-common.lock.json").write_text(json.dumps(data), encoding="utf-8")
            consumers.append(f"--consumer={app}={root}")
        pins = json.loads((cm.ROOT / "consumers.pins.json").read_bytes())
        pins["sources"] = [row for row in pins["sources"] if row["role"] == "map-ui"]
        file = self.root / "pins.json"
        file.write_text(json.dumps(pins), encoding="utf-8")
        self.assertEqual(self.call(*consumers, "--pins", str(file)), 0)
        one = self.out.read_bytes()
        self.assertIn("미등록", one.decode())
        self.assertEqual(self.call(*reversed(consumers), "--pins", str(file)), 0)
        self.assertEqual(one, self.out.read_bytes())

    def test_bad_or_duplicate_templates(self):
        args = ["--input", str(self.root)]
        self.assertEqual(self.call(*args), 2)
        for name in ("a", "b"):
            (self.root / f"{name}.lock.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        self.assertEqual(self.call(*args), 2)
        (self.root / "b.lock.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.call(*args), 2)
