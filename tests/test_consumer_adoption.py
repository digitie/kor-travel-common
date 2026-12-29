# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실제 앱 색상 매핑과 문서·경로의 음성 회귀."""

from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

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

    def test_new_raw_colors_only_in_declared_token_files(self):
        """main()을 그대로 돌려 선언한 파일의 새 색만 통과하는지 본다."""
        def git(*args):
            return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                                  cwd=root, check=True, capture_output=True, text=True).stdout.strip()

        def run(*extra):
            argv = ["consumer_adoption.py", "--base", base, "--repo", "r", "--app", "ui", "--lock", "npm", "x", "root",
                    "--palette", "ui/colors.css", "light", "title", "copy", "page",
                    "--palette", "theme/outside.css", "light", "title", "copy", "page", "--ux", "ui", "--ux", "other", *extra]
            with mock.patch("sys.argv", argv), mock.patch.object(ca, "dependencies"), \
                    mock.patch.object(ca.consumer_docs, "check"), redirect_stdout(StringIO()):
                return ca.main()

        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            palette = ":root {--title:#111; --copy:#444; --page:#fff;}\n"
            files = [root / name for name in ("ui/colors.css", "theme/outside.css", "ui/page.css", "other/colors.css")]
            for path in files:
                path.parent.mkdir(exist_ok=True)
                path.write_text(palette)
            git("init", "-q"); git("add", "-A"); git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")
            before = Path.cwd()
            self.addCleanup(os.chdir, before)
            os.chdir(root)
            try:
                self.assertEqual(run(), 0)
                files[0].write_text(palette + ".dot {--new:oklch(60% .12 238);}\n")
                git("commit", "-qam", "color")
                # 선언하지 않으면 --palette로 넘긴 파일도 전과 같이 막는다.
                self.assertEqual(run(), 1)
                self.assertEqual(run("--token-file", "ui/colors.css"), 0)
                files[0].write_text(palette + ".dot {--new:#bbb; color:#abcdef;}\n")
                git("commit", "-qam", "mixed")
                self.assertEqual(run("--token-file", "ui/colors.css"), 1)
                files[0].write_text(palette)
                git("commit", "-qam", "restore palette")
                for path in (files[2], files[3]):
                    path.write_text(palette + ".dot {color:#abcdef;}\n")
                    git("commit", "-qam", "outside")
                    # 같은 폴더의 다른 파일과, 다른 UI 폴더의 이름이 같은 파일은 계속 막는다.
                    self.assertEqual(run("--token-file", "ui/colors.css"), 1)
                    path.write_text(palette)
                    git("commit", "-qam", "restore")
                for name in ("ui/page.css", "theme/outside.css", "ui", "ui/none.css", "../colors.css"):
                    with self.subTest(name=name), self.assertRaises((ValueError, OSError)):
                        run("--token-file", name)
                # 앞뒤의 공백을 떼면 다른 파일이 된다.
                (root / "ui/ page.css").write_text(palette)
                with self.assertRaises(ValueError):
                    run("--palette", "ui/ page.css", "light", "title", "copy", "page", "--token-file", "ui/ page.css")
                (root / "ui/ page.css").unlink()
                # 받아 온 외부 코드 폴더의 위반만 막지 않는다. UI 폴더 전체나 밖은 받지 않는다.
                (root / "ui/charts").mkdir()
                chart = root / "ui/charts/a.css"
                chart.write_text(".dot {color:#abcdef;}\n")
                git("add", "ui/charts"); git("commit", "-qm", "charts")
                self.assertEqual(run("--token-file", "ui/colors.css"), 1)
                self.assertEqual(run("--token-file", "ui/colors.css", "--external", "ui/charts"), 0)
                for name in ("ui", "theme", "ui/none", "../ui", "ui/charts/a.css"):
                    with self.subTest(external=name), self.assertRaises((ValueError, OSError)):
                        run("--external", name)
                git("rm", "-qr", "ui/charts"); git("commit", "-qm", "no charts")
                # UI 폴더가 겹치면 두 폴더의 검사에서 모두 그 파일만 푼다.
                (root / "ui/sub").mkdir()
                nested = root / "ui/sub/colors.css"
                nested.write_text(palette + ".dot {--color:#abcdef;}\n")
                git("add", "ui/sub"); git("commit", "-qm", "nested")
                extra = ("--ux", "ui/sub", "--palette", "ui/sub/colors.css", "light", "title", "copy", "page",
                         "--token-file", "ui/colors.css")
                self.assertEqual(run(*extra), 1)
                self.assertEqual(run(*extra, "--token-file", "ui/sub/colors.css"), 0)
            finally:
                os.chdir(before)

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
