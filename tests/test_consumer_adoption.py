# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실제 앱 색상 매핑과 문서·경로의 음성 회귀."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import consumer_adoption as ca


class ConsumerChecks(unittest.TestCase):
    def test_themes(self):
        colors = ["title", "copy", "page"]
        light = ":root {--title:#111; --copy:#444; --page:#fff;}"
        dark = ".dark {--title:#fff; --copy:#eee; --page:#111;}"
        with redirect_stdout(StringIO()):
            ca.contrast(light, colors, "light")
            ca.contrast(light.replace(":root", "@theme"), colors, "theme")
            ca.contrast(light + "\n" + dark, colors, "both")
            ca.contrast(light + "\n@media (prefers-color-scheme: dark) {\n" + dark.replace(".dark", ":root") + "}", colors, "both")
            for css in (light, dark, light.replace("#444", "#eee") + "\n" + dark,
                        light + "\n" + dark + "\n" + dark, light + "\n" + dark.replace("--page", "--other-page")):
                with self.assertRaises(ValueError):
                    ca.contrast(css, colors, "both")

    def test_paths_and_duplicate_configuration(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            ui = root / "frontend"
            ui.mkdir()
            (root / "alias").symlink_to(ui, target_is_directory=True)
            self.assertEqual(ca.checked_path(root, "frontend"), ui)
            for name in ("", ".", "..", "alias", str(ui)):
                with self.assertRaises(ValueError):
                    ca.checked_path(root, name)
            with self.assertRaises(ValueError):
                ca.unique([("key", 1), ("key", 1)])
            with self.assertRaises(ValueError):
                ca.dependencies(root, root, "repo", "app", [])

    def test_folded_and_group_links(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            docs = root / "docs"
            journal = docs / "journal.d" / "entry.md"
            journal.parent.mkdir(parents=True)
            journal.touch()
            page = docs / "app" / "(admin)" / "index.ts"
            page.parent.mkdir(parents=True)
            page.touch()
            doc = docs / "readme.md"
            doc.write_text("[메뉴](app/(admin)/index.ts)")
            self.assertTrue(ca.consumer_docs.folded(root, "docs/journal.d/entry.md -> readme.md"))
            self.assertFalse(ca.consumer_docs.folded(root, "docs/journal.d/entry.md -> missing"))
            error = "docs/readme.md -> app/(admin"
            self.assertTrue(ca.consumer_docs.route_group(root, error))
            doc.write_text(doc.read_text() + " [없음](app/(admin)/none.ts)")
            self.assertFalse(ca.consumer_docs.route_group(root, error))

    def test_direct_packages_are_required_even_when_hoisted(self):
        name = "@kor-travel/tokens"
        workspace = "apps/mobile"
        spec = "file:../web/vendor/kor-travel-tokens-1.7.3.tgz"
        versions = {name: "1.7.3"}
        required = ("tokens",)
        for declared, locked, installed in [
            ({}, {}, "1.7.3"), ({name: spec}, {}, "1.7.3"),
            ({name: spec}, {name: "latest"}, "1.7.3"), ({name: spec}, {name: spec}, "1.0.0"),
            ({name: "latest"}, {name: "latest"}, "1.7.3"),
        ]:
            with self.subTest(installed=installed), self.assertRaises(ValueError):
                ca.verify_packages({
                    workspace: {"dependencies": locked}, "node_modules/" + name: {"version": installed},
                }, workspace, declared, required, versions, {"tokens": {"version": installed}})
        installed = {name: spec}
        ca.verify_packages({
            workspace: {"dependencies": installed}, "node_modules/" + name: {"version": "1.7.3"},
        }, workspace, installed, required, versions, {"tokens": {"version": "1.7.3"}})
