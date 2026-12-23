# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""임시 소비자와 메모리에서 만든 npm 제작본으로 오프라인 갱신을 검증한다."""
from __future__ import annotations

import base64
from contextlib import redirect_stderr, redirect_stdout
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import update_frontend_artifacts as updater  # noqa: E402

HEAD, SOURCE, OLD = "a" * 40, "b" * 40, "c" * 40
UI, TOKENS, TOAST = updater.UI, updater.TOKENS, updater.TOAST
WORKFLOW = ".github/workflows/ci.yml"
CI = f"""# {OLD}
jobs:
  policy:
    uses: '{updater.GUARD}{OLD}' # {OLD}
    with:
      common-ref: "{OLD}"
  unrelated:
    uses: digitie/kor-travel-common/.github/workflows/docs-check.yml@{OLD}
    with:
      common-ref: {OLD}
  script:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          repository: digitie/kor-travel-common
          ref: {OLD}
      - run: |
          uses: {updater.GUARD}{OLD}
          common-ref: {OLD}
"""


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def contents(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def bundle(package, extra=None):
    data = io.BytesIO()
    with tarfile.open(mode="w", fileobj=data) as archive:
        for name in ["package/package.json"] + ([extra] if extra else []):
            payload = json.dumps(package).encode()
            member = tarfile.TarInfo(name)
            member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))
    # 작업공간의 두 배치에서 같은 패키지를 재생성하므로 gzip 시각도 고정한다.
    return gzip.compress(data.getvalue(), mtime=0)


class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # Windows 임시 폴더의 8.3 별칭도 갱신 도구와 같은 절대 경로로 비교한다.
        root = Path(tmp.name).resolve(strict=True)
        self.consumer = root / "consumer"
        self.common = root / "common"
        self.packs = root / "packs"
        for folder in (self.consumer, self.common, self.packs):
            folder.mkdir()
        self.ci = self.consumer / WORKFLOW
        self.ci.parent.mkdir(parents=True)
        self.ci.write_bytes(CI.replace("\n", "\r\n").encode())
        self.args = ["--common", str(self.common), "--catalog-sha", HEAD, "--packs", str(self.packs),
                     "--consumer", str(self.consumer), "--frontend", "web"]
        self.build()
        mock = patch.object(updater, "git", side_effect=self.git)
        mock.start()
        self.addCleanup(mock.stop)

    def git(self, common, *args):
        self.assertEqual(common, self.common)
        if args == ("rev-parse", "HEAD"):
            return HEAD.encode()
        self.assertEqual(args, ("show", HEAD + ":frontend-artifacts.json"))
        return self.committed

    def build(self, workspace="", names=(TOKENS, UI, TOAST), nested=False, change=None, extra=None,
              target="1.0.1", previous="1.0.0", previous_change=None, at="web"):
        root = self.consumer / at
        self.app = root / workspace
        self.vendor = self.app / "vendor"
        self.vendor.mkdir(parents=True, exist_ok=True)
        self.lock = root / "package-lock.json"
        self.manifest = self.app / "package.json"
        self.ledger = self.app / "common-artifacts.json"
        self.catalog = self.common / "frontend-artifacts.json"
        self.pkg = {"name": "sample", "dependencies": {"other": "1.0.0"}, "devDependencies": {}}
        modules = {"": {"name": "root"}, workspace: self.pkg,
                   "node_modules/other": {"version": "1.0.0", "integrity": "그대로"}}
        self.lock_obj = {"lockfileVersion": 3, "packages": modules}
        sums, sris = [], []
        for version, source in ((previous, OLD), (target, SOURCE)):
            old = source == OLD
            ledger = {"candidate": version, "sources": {"common": source, "kor-travel-toast": source},
                      "packages": {"other": {"keep": old}}, "custom": old}
            for name in (TOKENS, UI, TOAST):
                meta = {"name": name, "version": version, "dependencies": {"other": "1.0.0"}}
                if name == UI:
                    meta["peerDependencies"] = {TOKENS: version, "react": "19.3.1"}
                    if old and previous_change:
                        previous_change(meta)
                    if not old and change:
                        change(meta)
                data = bundle(meta, extra if name == UI and not old else None)
                filename = name[1:].replace("/", "-") + "-" + version + ".tgz"
                sri = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
                ledger["packages"][name] = {"filename": filename, "version": version, "integrity": sri}
                if not old:
                    (self.packs / filename).write_bytes(data)
                    sums.append(hashlib.sha256(data).hexdigest() + "  ./" + filename)
                    sris.append(filename + " " + sri)
                elif name in names:
                    dst = self.vendor / filename
                    dst.write_bytes(data)
                    section = "devDependencies" if name == TOAST else "dependencies"
                    self.pkg[section][name] = "file:vendor/" + filename
                    location = (workspace + "/" if nested else "") + "node_modules/" + name
                    modules[location] = {**meta, "integrity": sri, "dev": name == TOAST,
                                         "resolved": "file:" + dst.relative_to(root).as_posix()}
            write(self.ledger if old else self.catalog, ledger)
        self.committed = self.catalog.read_bytes()
        write(self.manifest, self.pkg)
        write(self.lock, self.lock_obj)
        for name, lines in (("SOURCE_SHA", [SOURCE]), ("SHA256SUMS", sums), ("SRI", sris)):
            (self.packs / name).write_text("\n".join(lines) + "\n")

    def invoke(self, *args, fail=False):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            code = updater.main(self.args + list(args))
        self.assertEqual(code, int(fail), out.getvalue())
        return out.getvalue()

    def reject(self, *args):
        before = contents(self.consumer.parent)
        self.invoke(*args, "--apply", fail=True)
        self.assertEqual(contents(self.consumer.parent), before)

    def local_package(self, version="1.0.0"):
        path = self.consumer / "public" / "src" / "package.json"
        path.parent.mkdir(parents=True)
        name, spec = "@sample/parking-ui", "file:../public/src"
        local = {"name": name, "version": "0.1.0",
                 "dependencies": {TOKENS: version, UI: version, "other": "1.0.0"}}
        self.pkg["dependencies"][name] = spec
        self.lock_obj["packages"]["node_modules/" + name] = {**local, "resolved": spec}
        write(path, local)
        write(self.manifest, self.pkg)
        write(self.lock, self.lock_obj)
        return path

    @staticmethod
    def chart_peers(meta):
        meta["peerDependencies"].update(echarts="6.1.0", motion="14.13.0")
        meta["peerDependenciesMeta"] = {"echarts": {"optional": True}, "motion": {"optional": True}}

    def test_chart_upgrade_and_unchanged_reapplication(self):
        for previous, target in (
            ("1.0.0", "1.2.0"), ("1.1.0", "1.2.0"), ("1.2.0", "1.3.0"),
            ("1.3.0", "1.3.1"), ("1.3.1", "1.4.0"), ("1.4.0", "1.5.0"),
        ):
            with self.subTest(previous=previous):
                self.build(target=target, change=self.chart_peers, previous=previous,
                           previous_change=self.chart_peers if previous != "1.0.0" else None)
                before = contents(self.consumer)
                self.assertIn("package-lock.json", self.invoke())
                self.assertEqual(contents(self.consumer), before)
                self.invoke("--apply")
                modules = json.loads(self.lock.read_bytes())["packages"]
                self.assertEqual(modules.keys(), self.lock_obj["packages"].keys())
                ui = modules["node_modules/" + UI]
                self.assertEqual(ui["version"], target)
                self.assertEqual(ui["peerDependencies"], {
                    TOKENS: target, "react": "19.3.1", "echarts": "6.1.0", "motion": "14.13.0",
                })
                self.assertEqual(ui["peerDependenciesMeta"], {
                    "echarts": {"optional": True}, "motion": {"optional": True},
                })
                applied = contents(self.consumer)
                self.assertIn("변경 없음", self.invoke("--apply"))
                self.assertEqual(contents(self.consumer), applied)

    def test_hoisted_ui_cannot_import_workspace_only_chart_peers(self):
        for target in ("1.1.0", "1.2.0", "1.3.0", "1.3.1", "1.4.0", "1.5.0"):
            with self.subTest(target=target):
                self.build("apps/chart", target=target, change=self.chart_peers)
                args = ("--workspace", "apps/chart")
                modules = self.lock_obj["packages"]
                for name, version in (("echarts", "6.1.0"), ("motion", "14.13.0")):
                    self.pkg["dependencies"][name] = version
                    modules["apps/chart/node_modules/" + name] = {"version": version}
                write(self.manifest, self.pkg)
                write(self.lock, self.lock_obj)
                self.reject(*args)
                modules["node_modules/echarts"] = {"version": "6.1.0"}
                modules["node_modules/node_modules/motion"] = {"version": "14.13.0"}
                write(self.lock, self.lock_obj)
                self.reject(*args)
                del modules["node_modules/node_modules/motion"]
                modules["node_modules/motion"] = {"version": "14.13.0"}
                write(self.lock, self.lock_obj)
                self.invoke(*args, "--apply")
                self.assertIn("변경 없음", self.invoke(*args, "--apply"))
                applied = json.loads(self.lock.read_bytes())
                for field, version in (("echarts", "6.0.0"), ("motion", "14.13.1")):
                    key = "node_modules/" + field
                    old = applied["packages"][key]
                    applied["packages"][key] = {"version": version}
                    write(self.lock, applied)
                    self.reject(*args)
                    applied["packages"][key] = old
                del applied["packages"]["node_modules/motion"]
                write(self.lock, applied)
                self.reject(*args)

    def test_nested_ui_resolves_chart_peers_from_workspace(self):
        self.build("apps/chart", nested=True, target="1.2.0", change=self.chart_peers)
        modules = self.lock_obj["packages"]
        modules["apps/chart/node_modules/echarts"] = {"version": "6.1.0"}
        write(self.lock, self.lock_obj)
        self.reject("--workspace", "apps/chart")
        modules["apps/chart/node_modules/motion"] = {"version": "14.13.0"}
        write(self.lock, self.lock_obj)
        self.invoke("--workspace", "apps/chart", "--apply")
        self.assertIn("변경 없음", self.invoke("--workspace", "apps/chart", "--apply"))

    def test_chart_rejects_matching_but_unapproved_peer_versions_and_dependency_changes(self):
        def wrong_version(meta):
            self.chart_peers(meta)
            meta["peerDependencies"]["motion"] = "14.13.1"

        def extra_dependency(meta):
            self.chart_peers(meta)
            meta["dependencies"]["extra"] = "1.0.0"

        # 이전 tar·lock과 새 tar가 모두 같은 잘못된 버전이어도 거부한다.
        for previous, target in (
            ("1.1.0", "1.2.0"), ("1.2.0", "1.2.0"),
            ("1.3.0", "1.3.1"), ("1.3.1", "1.4.0"), ("1.4.0", "1.5.0"), ("1.3.1", "1.3.1"),
        ):
            with self.subTest(previous=previous, target=target):
                self.build(target=target, previous=previous, previous_change=wrong_version, change=wrong_version)
                self.reject()
        self.build(target="1.2.0", previous="1.1.0", previous_change=self.chart_peers, change=extra_dependency)
        self.reject()
        self.build(target="1.2.0", change=extra_dependency)
        self.reject()

    def test_chart_upgrade_without_install_preserves_unrelated_lock_bytes(self):
        self.build(target="1.1.0", change=self.chart_peers)
        raw = self.lock.read_bytes().replace(b"\n", b"\r\n").replace(b'"other": ', b'"other" :  ')
        self.lock.write_bytes(raw)
        before = contents(self.consumer)
        self.assertIn("package-lock.json", self.invoke())
        self.assertEqual(contents(self.consumer), before)
        self.invoke("--apply")
        data = self.lock.read_bytes()
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))
        self.assertEqual(data.count(b'"other" :  '), raw.count(b'"other" :  '))
        packages = json.loads(data)["packages"]
        self.assertEqual(packages.keys(), self.lock_obj["packages"].keys())
        ui = packages["node_modules/" + UI]
        self.assertEqual(ui["peerDependencies"], {
            TOKENS: "1.1.0", "react": "19.3.1", "echarts": "6.1.0", "motion": "14.13.0",
        })
        self.assertEqual(ui["peerDependenciesMeta"], {
            "echarts": {"optional": True}, "motion": {"optional": True},
        })
        self.assertIn("변경 없음", self.invoke("--apply"))

    def test_chart_upgrade_with_pinned_peers_and_local_copy(self):
        self.build(target="1.1.0", change=self.chart_peers)
        for name, version in (("echarts", "6.1.0"), ("motion", "14.13.0")):
            self.pkg["dependencies"][name] = version
            self.lock_obj["packages"]["node_modules/" + name] = {"version": version}
        path = self.local_package()
        self.invoke("--local-package", "public/src", "--apply")
        self.assertEqual(json.loads(path.read_bytes())["dependencies"][UI], "1.1.0")
        self.assertIn("변경 없음", self.invoke("--local-package", "public/src", "--apply"))

    def test_chart_upgrade_nested_and_hoisted_peer_conflicts(self):
        for nested in (True, False):
            self.build("apps/map", nested=nested, target="1.1.0", change=self.chart_peers)
            modules = self.lock_obj["packages"]
            for key, peer in (
                ("node_modules/echarts", {"version": "6.0.0"}),
                ("apps/map/node_modules/motion", {"version": "14.13.0", "link": True}),
                ("node_modules/motion", {"version": "14.13.0", "name": "other"}),
            ):
                with self.subTest(nested=nested, key=key):
                    modules[key] = peer
                    write(self.lock, self.lock_obj)
                    self.reject("--workspace", "apps/map")
                    del modules[key]
            self.lock.write_text(json.dumps(self.lock_obj, separators=(",", ":")))
            self.invoke("--workspace", "apps/map", "--apply")
            self.assertNotIn(b"\n", self.lock.read_bytes())
            self.assertIn("변경 없음", self.invoke("--workspace", "apps/map", "--apply"))

    def test_chart_peer_missing_install_and_metadata_drift_on_rerun(self):
        self.build(target="1.1.0", change=self.chart_peers)
        self.pkg["dependencies"]["motion"] = "14.13.0"
        write(self.manifest, self.pkg)
        write(self.lock, self.lock_obj)
        self.reject()
        self.lock_obj["packages"]["node_modules/motion"] = {"version": "14.13.0"}
        write(self.lock, self.lock_obj)
        self.invoke("--apply")
        lock = json.loads(self.lock.read_bytes())
        lock["packages"]["node_modules/" + UI]["peerDependenciesMeta"]["motion"]["optional"] = 1
        write(self.lock, lock)
        self.reject()

    def test_chart_upgrade_requires_both_optional_peers_only_on_ui(self):
        for field in ("peerDependencies", "peerDependenciesMeta"):
            def incomplete(meta):
                self.chart_peers(meta)
                del meta[field]["motion"]
            self.build(target="1.1.0", change=incomplete)
            self.reject()
        for name in (TOKENS, TOAST):
            before = {"name": name, "version": "1.0.0"}
            after = {"name": name, "version": "1.1.0", "peerDependencies": {}}
            self.chart_peers(after)
            with self.assertRaises(ValueError):
                updater.compatible(name, before.copy(), before, after, {}, {})

    def test_chart_upgrade_rejects_unapproved_changes(self):
        for field, changes in (
            ("peerDependencies", {"motion": "^14.13.0"}),
            ("peerDependencies", {"echarts": "6.1.1"}),
            ("peerDependencies", {"react": "19.3.2"}),
            ("peerDependencies", {"other": "1.0.0"}),
            ("peerDependenciesMeta", {"react": {"optional": True}}),
            ("peerDependenciesMeta", {"motion": {"optional": False}}),
            ("peerDependenciesMeta", {"motion": {"optional": 1}}),
            ("peerDependenciesMeta", {"echarts": {"optional": True, "other": True}}),
            ("dependencies", {"other": "2.0.0"}),
        ):
            with self.subTest(field=field, changes=changes):
                def change(meta):
                    self.chart_peers(meta)
                    meta[field].update(changes)
                self.build(target="1.1.0", change=change)
                self.reject()
        self.build(change=self.chart_peers)
        self.reject()
        self.build(target="1.1.0", change=self.chart_peers)
        self.lock_obj["packages"]["node_modules/" + UI]["peerDependenciesMeta"] = {}
        write(self.lock, self.lock_obj)
        self.reject()

    def test_copied_local_pins_require_explicit_path_and_update_together(self):
        path = self.local_package()
        self.reject()
        self.reject("--local-package", "../public/src")
        self.reject("--local-package", "public")
        args = ("--local-package", "public/src")
        before = contents(self.consumer)
        self.assertIn("package.json", self.invoke(*args))
        self.assertEqual(contents(self.consumer), before)
        self.invoke(*args, "--apply")
        deps = json.loads(path.read_bytes())["dependencies"]
        lock = json.loads(self.lock.read_bytes())["packages"]
        self.assertEqual(deps, {UI: "1.0.1", TOKENS: "1.0.1", "other": "1.0.0"})
        self.assertEqual(deps, lock["node_modules/@sample/parking-ui"]["dependencies"])
        self.assertIn("변경 없음", self.invoke(*args, "--apply"))

    def test_unrelated_local_link_is_untouched(self):
        self.pkg["dependencies"]["linked"] = "file:../linked"
        link = {"link": True, "resolved": "../linked"}
        self.lock_obj["packages"]["node_modules/linked"] = link
        write(self.manifest, self.pkg)
        write(self.lock, self.lock_obj)
        self.invoke("--apply")
        self.assertEqual(json.loads(self.lock.read_bytes())["packages"]["node_modules/linked"], link)

    def test_local_range_and_drift_do_not_change_files(self):
        path = self.local_package("^1.0.0")
        self.reject("--local-package", "public/src")
        local = json.loads(path.read_bytes())
        local["dependencies"][UI] = "1.0.0"
        write(path, local)
        self.reject("--local-package", "public/src")

    def test_older_pin_dev_dependency_and_nested_workspace(self):
        self.local_package("0.9.9")
        self.reject()
        self.reject("--local-package", "public/src")
        self.build("apps/map", nested=True)
        name = "@sample/parking-ui"
        self.pkg["devDependencies"][name] = "file:../../../public/src"
        self.lock_obj["packages"]["apps/map/node_modules/" + name] = {
            "resolved": "file:../public/src", "dependencies": {TOKENS: "1.0.0"}}
        write(self.manifest, self.pkg)
        write(self.lock, self.lock_obj)
        self.reject("--workspace", "apps/map")
        self.reject("--workspace", "apps/map", "--local-package", "public/src")

    def test_local_dev_copy_and_legacy_tarball_reference(self):
        path = self.local_package()
        name = "@sample/parking-ui"
        self.pkg["devDependencies"][name] = self.pkg["dependencies"].pop(name)
        write(self.manifest, self.pkg)
        write(self.lock, self.lock_obj)
        self.reject()
        local = json.loads(path.read_bytes())
        write(path, {**local, "devDependencies": {"legacy": "file:../../web/vendor/kor-travel-ui-1.0.0.tgz"}})
        self.reject("--local-package", "public/src")
        write(path, local)
        self.invoke("--local-package", "public/src", "--apply")
        self.assertEqual(json.loads(path.read_bytes())["dependencies"][UI], "1.0.1")

    def test_local_protected_folder_and_mixed_versions_rejected(self):
        path = self.local_package()
        self.packs.rename(path.parent / "packs")
        self.packs = path.parent / "packs"
        self.args[self.args.index("--packs") + 1] = str(self.packs)
        self.reject("--local-package", "public/src")
        self.packs.rename(self.consumer.parent / "packs")
        self.packs = self.consumer.parent / "packs"
        self.args[self.args.index("--packs") + 1] = str(self.packs)
        local = json.loads(path.read_bytes())
        local["dependencies"][UI] = "^1.0.0"
        self.lock_obj["packages"]["node_modules/@sample/parking-ui"]["dependencies"] = local["dependencies"]
        write(path, local)
        write(self.lock, self.lock_obj)
        self.reject("--local-package", "public/src")

    def test_dry_run_apply_and_repeat(self):
        before = contents(self.consumer)
        self.assertIn("미리 보기", self.invoke())
        self.assertEqual(contents(self.consumer), before)
        self.invoke("--apply")
        now = contents(self.consumer)
        self.assertIn("변경 없음", self.invoke("--apply"))
        self.assertEqual(contents(self.consumer), now)
        ledger = json.loads(self.ledger.read_bytes())
        self.assertTrue(ledger["custom"] and ledger["packages"]["other"]["keep"])
        self.assertEqual(ledger["sources"]["common"], SOURCE)
        self.assertEqual(self.ci.read_text(), CI)
        lock = json.loads(self.lock.read_bytes())["packages"]
        self.assertEqual(lock["node_modules/other"], self.lock_obj["packages"]["node_modules/other"])
        self.assertEqual(lock["node_modules/" + UI]["peerDependencies"][TOKENS], "1.0.1")
        self.assertEqual(json.loads(self.manifest.read_bytes()), lock[""])
        for name in updater.NAMES:
            artifact = ledger["packages"][name]
            filename = artifact["filename"]
            self.assertEqual((self.vendor / filename).read_bytes(), (self.packs / filename).read_bytes())
            self.assertFalse((self.vendor / filename.replace("1.0.1", "1.0.0")).exists())
            self.assertEqual(lock["node_modules/" + name]["integrity"], artifact["integrity"])
            self.assertEqual(lock["node_modules/" + name]["resolved"], "file:vendor/" + filename)

    def test_workspace_and_uninstalled_toast(self):
        self.args.extend(["--workspace", "apps/map"])
        for nested in (True, False):
            with self.subTest(nested=nested):
                self.build("apps/map", (UI, TOKENS), nested)
                self.invoke("--apply")
                lock = json.loads(self.lock.read_bytes())["packages"]
                prefix = "apps/map/" if nested else ""
                self.assertEqual(lock[prefix + "node_modules/" + UI]["resolved"],
                                 "file:apps/map/vendor/kor-travel-ui-1.0.1.tgz")
                self.assertEqual(lock[""], {"name": "root"})
                self.assertNotIn(TOAST, self.manifest.read_text())
                self.assertFalse(list(self.vendor.glob("*toast*")))
                ledger = json.loads(self.ledger.read_bytes())
                self.assertEqual(ledger["packages"][TOAST]["version"], "1.0.0")
                self.assertEqual(ledger["sources"]["kor-travel-toast"], OLD)

    def test_repository_root_lock(self):
        """package-lock.json이 저장소 루트에 있는 앱(Map)은 --workspace만 준다."""
        self.args = self.args[:-2]
        app = "packages/admin/frontend"
        self.build(app, (UI, TOKENS), at="")
        before = contents(self.consumer.parent)
        message = self.invoke("--frontend", app, fail=True)
        self.assertIn(f"--frontend . --workspace {app}로 지정하세요", message)
        self.assertEqual(contents(self.consumer.parent), before)
        self.invoke("--workspace", app, "--apply")
        lock = json.loads(self.lock.read_bytes())["packages"]
        self.assertEqual(lock["node_modules/" + UI]["resolved"],
                         f"file:{app}/vendor/kor-travel-ui-1.0.1.tgz")
        self.assertIn("변경 없음", self.invoke("--workspace", app, "--apply"))

    def test_preserve_formatting_and_only_direct_tokens(self):
        self.build("mobile", (TOKENS,))
        self.args.extend(["--workspace", "mobile"])
        self.pkg["custom"] = ["한글", "1.0.0", "기타"]
        raw = json.dumps(self.pkg, separators=(",", ":")) + "\r\n"
        self.manifest.write_bytes(raw.encode())
        self.invoke("--apply")
        self.assertEqual(self.manifest.read_bytes(),
                         raw.replace("kor-travel-tokens-1.0.0", "kor-travel-tokens-1.0.1").encode())
        self.assertEqual(len(list(self.vendor.iterdir())), 1)

    def shared_chart_app(self, target="1.2.0", section="dependencies", ui=True):
        self.build("apps/web", target=target, change=self.chart_peers)
        root = self.lock.parent
        shared = root / "apps/chart"
        shared.mkdir(exist_ok=True)
        ledger = json.loads(self.ledger.read_bytes())
        deps = {name: "file:../web/vendor/" + ledger["packages"][name]["filename"]
                for name in ((TOKENS, UI) if ui else (TOKENS,))}
        pkg = {section: deps}
        modules = self.lock_obj["packages"]
        modules["apps/chart"] = pkg
        write(shared / "package.json", pkg)
        for folder in (root, shared):
            write(folder / "common-artifacts.json", ledger)
        write(self.lock, self.lock_obj)
        return modules

    def test_shared_ui_rejects_shadowed_chart_peers_even_on_rerun(self):
        args = ("--workspace", "apps/web", "--shared-workspace", "apps/chart")
        for target, section in (
            ("1.1.0", "dependencies"), ("1.2.0", "devDependencies"), ("1.3.1", "dependencies"), ("1.4.0", "dependencies"), ("1.5.0", "dependencies"),
        ):
            with self.subTest(target=target, section=section):
                modules = self.shared_chart_app(target, section)
                modules["node_modules/echarts"] = {"version": "6.1.0"}
                modules["node_modules/motion"] = {"version": "14.13.0"}
                for name, peer in (
                    ("echarts", {"version": "6.0.0"}),
                    ("motion", {"version": "14.13.0", "link": True}),
                    ("motion", {"version": "14.13.0", "name": "alias"}),
                ):
                    key = "apps/chart/node_modules/" + name
                    modules[key] = peer
                    write(self.lock, self.lock_obj)
                    self.reject(*args)
                    del modules[key]
                modules["apps/chart/node_modules/echarts"] = {"version": "6.1.0"}
                write(self.lock, self.lock_obj)
                self.invoke(*args, "--apply")
                self.assertIn("변경 없음", self.invoke(*args, "--apply"))
                lock = json.loads(self.lock.read_bytes())
                lock["packages"]["apps/chart/node_modules/echarts"]["version"] = "6.1.1"
                write(self.lock, lock)
                self.reject(*args)

    def test_shared_ui_requires_chart_peers_visible_from_hoisted_ui(self):
        args = ("--workspace", "apps/web", "--shared-workspace", "apps/chart")
        modules = self.shared_chart_app()
        modules["apps/chart"]["dependencies"].update(echarts="6.1.0", motion="14.13.0")
        write(self.lock.parent / "apps/chart/package.json", modules["apps/chart"])
        write(self.lock, self.lock_obj)
        self.reject(*args)
        modules["apps/chart/node_modules/echarts"] = {"version": "6.1.0"}
        modules["apps/chart/node_modules/motion"] = {"version": "14.13.0"}
        write(self.lock, self.lock_obj)
        self.reject(*args)
        modules["node_modules/motion"] = {"version": "14.13.0"}
        write(self.lock, self.lock_obj)
        self.reject(*args)
        modules["node_modules/echarts"] = {"version": "6.1.0"}
        write(self.lock, self.lock_obj)
        self.invoke(*args, "--apply")
        self.assertIn("변경 없음", self.invoke(*args, "--apply"))

    def test_shared_tokens_only_ignores_unrelated_nested_chart(self):
        args = ("--workspace", "apps/web", "--shared-workspace", "apps/chart")
        modules = self.shared_chart_app(ui=False)
        modules["apps/chart/node_modules/echarts"] = {"version": "5.0.0"}
        write(self.lock, self.lock_obj)
        self.invoke(*args, "--apply")
        self.assertIn("변경 없음", self.invoke(*args, "--apply"))

    def test_shared_workspace_and_all_guard_pairs(self):
        self.build("apps/web")
        root = self.lock.parent
        mobile = root / "apps/mobile"
        mobile.mkdir()
        pkg = {"dependencies": {TOKENS: "file:../web/vendor/kor-travel-tokens-1.0.0.tgz"}}
        self.lock_obj["packages"]["apps/mobile"] = pkg
        write(mobile / "package.json", pkg)
        write(self.lock, self.lock_obj)
        ledger = json.loads(self.ledger.read_text())
        for folder, prefix in [(root, "apps/web/"), (self.app, ""), (mobile, "../web/")]:
            for name in updater.NAMES:
                entry = ledger["packages"][name]
                entry["file"] = "file:" + prefix + "vendor/" + entry["filename"]
            write(folder / "common-artifacts.json", ledger)
        self.ci.write_text(CI + f"  second:\n    uses: {updater.GUARD}{OLD}\n    with:\n      common-ref: {OLD}\n")
        self.args.extend(["--workspace", "apps/web"])
        self.reject()
        self.args.extend(["--shared-workspace", "apps/mobile", "--workflow", WORKFLOW, "--old-ref", OLD])
        self.reject("--guard-job", "policy")
        jobs = ("--guard-job", "policy", "--guard-job", "second")
        self.invoke(*jobs, "--apply")
        self.assertEqual(self.ci.read_text().count(HEAD), 4)
        for path in (self.lock, mobile / "package.json", root / "common-artifacts.json",
                     mobile / "common-artifacts.json", self.ledger):
            self.assertIn("kor-travel-tokens-1.0.1.tgz", path.read_text())
            self.assertNotIn("kor-travel-tokens-1.0.0.tgz", path.read_text())
        self.args[-1] = HEAD
        self.assertIn("변경 없음", self.invoke(*jobs, "--apply"))

    def test_separate_checkout_job_and_foreign_refs(self):
        self.ci.write_text(CI + f"""  backend:
    steps:
      - uses: actions/checkout@v4
        with:
          repository: digitie/kor-travel-common
          ref: {OLD}
          path: common
  another:
    steps:
      - uses: actions/checkout@v4
        with:
          ref: {OLD}
""")
        self.args.extend(["--workflow", WORKFLOW, "--old-ref", OLD])
        self.reject("--checkout-job", "another")
        self.invoke("--checkout-job", "backend", "--apply")
        self.assertIn("ref: " + OLD, self.ci.read_text().split("  another:")[1])
        self.assertEqual(self.ci.read_text().count(HEAD), 3)

        self.args[-1] = HEAD
        self.assertIn("변경 없음", self.invoke("--checkout-job", "backend", "--apply"))

    def checkout_file(self, name, job, path="common-python-policy", *, named=False, check=None):
        file = self.ci.with_name(name)
        use = "uses: actions/checkout@v4"
        if named:
            use = f"name: Checkout immutable Common policy\n        uses: actions/checkout@{SOURCE} # v7.0.1"
        text = f"""jobs:
  {job}:
    steps:
      - uses: actions/checkout@v4
        with:
          path: consumer
      - {use}
        with:
          repository: digitie/kor-travel-common
          # catalog {OLD}
          ref: {OLD}
          path: {path}
          persist-credentials: false
"""
        if check:
            text += """      - name: Verify policy
        shell: bash
        run: |
          set -euo pipefail
""" + f'          test "$(git -C {check} rev-parse HEAD)" = {OLD}\n'
        file.write_bytes(text.replace("\n", "\r\n").encode())
        return file

    def test_pinvi_checkout_files_share_guard_plan_and_rollback(self):
        api = self.checkout_file("api.yml", "lint-typecheck-test")
        etl = self.checkout_file("etl.yml", "sanity")
        self.ci.write_text(CI + f"  mobile:\n    uses: {updater.GUARD}{OLD}\n    with:\n      common-ref: {OLD}\n")
        self.args += ["--workflow", WORKFLOW, "--guard-job", "policy", "--guard-job", "mobile",
                      "--old-ref", OLD, "--checkout-job", ".github/workflows/api.yml:lint-typecheck-test",
                      "--checkout-job", ".github/workflows/etl.yml:sanity"]
        before = contents(self.consumer)
        preview = self.invoke()
        for file in (self.ci, api, etl):
            self.assertIn(file.name, preview)
        self.assertEqual(before, contents(self.consumer))
        replace = updater.replace

        def fail_last(path, data):
            if path == etl:
                self.assertIn(HEAD, api.read_text())
                raise OSError("마지막 CI 쓰기 실패")
            replace(path, data)

        with patch.object(updater, "replace", side_effect=fail_last):
            self.reject()
        self.invoke("--apply")
        self.assertEqual(self.ci.read_text().count(HEAD), 4)
        for file in (api, etl):
            original = before[file.relative_to(self.consumer)]
            self.assertEqual(file.read_bytes(), original.replace(f"ref: {OLD}".encode(), f"ref: {HEAD}".encode()))
        self.assertIn("변경 없음", self.invoke("--apply"))
        etl.write_bytes(before[etl.relative_to(self.consumer)])
        self.reject()

    def test_guard_files_and_named_checkout_with_workspace_assertion(self):
        policy = self.checkout_file("psycopg-policy.yml", "psycopg-policy", "common", named=True,
                                    check='"$GITHUB_WORKSPACE/common"')
        original = policy.read_bytes()
        self.args += ["--workflow", WORKFLOW, "--old-ref", OLD,
                      "--checkout-job", ".github/workflows/psycopg-policy.yml:psycopg-policy"]
        self.invoke("--apply")
        expected = original.replace(f"ref: {OLD}".encode(), f"ref: {HEAD}".encode())
        expected = expected.replace(f" = {OLD}".encode(), f" = {HEAD}".encode())
        self.assertEqual(policy.read_bytes(), expected)
        self.assertIn("변경 없음", self.invoke("--apply"))

    def test_multiple_guards_and_checkouts_in_one_file(self):
        other = self.ci.with_name("common-frontend-policy.yml")
        other.write_text(CI)
        text = CI
        for job, path, check in [("backend-dependency-policy", "common-policy", "common-policy"),
                                 ("fuel-mcp-ui", ".common-ui-policy", None),
                                 ("backend", ".common-python-policy", None)]:
            step = self.checkout_file("ci.yml", job, path, named=job == "backend", check=check)
            text += step.read_text().removeprefix("jobs:\n")
        self.ci.write_text(text)
        self.args += ["--workflow", ".github/workflows/common-frontend-policy.yml", "--old-ref", OLD,
                      "--checkout-job", WORKFLOW + ":backend-dependency-policy",
                      "--checkout-job", WORKFLOW + ":fuel-mcp-ui", "--checkout-job", WORKFLOW + ":backend"]
        self.reject()
        self.args += ["--workflow", WORKFLOW, "--guard-job", WORKFLOW + ":policy"]
        self.invoke("--apply")
        self.assertEqual(self.ci.read_text().count(HEAD), 6)
        self.assertIn(f'test "$(git -C common-policy rev-parse HEAD)" = {HEAD}', self.ci.read_text())
        self.assertEqual(other.read_text().count(HEAD), 2)
        self.assertIn("변경 없음", self.invoke("--apply"))

    def test_checkout_requires_exact_job_path_and_assertion(self):
        file = self.checkout_file("other.yaml", "policy", "common", check="common")
        original = file.read_text()
        self.args += ["--workflow", WORKFLOW, "--old-ref", OLD,
                      "--checkout-job", ".github/workflows/other.yaml:policy"]
        for flag, value in [("--workflow", WORKFLOW), ("--checkout-job", self.args[-1]),
                            ("--checkout-job", ".github/workflows/../other.yaml:policy"),
                            ("--checkout-job", ".github/workflows/other.yaml:missing"),
                            ("--guard-job", ".github/workflows/other.yaml:policy")]:
            self.reject(flag, value)
        assertion = f'          test "$(git -C common rev-parse HEAD)" = {OLD}'
        for bad in [
            original.replace("-C common", "-C consumer"),
            original.replace("-C common", '-C "$GITHUB_WORKSPACE/consumer"'),
            original.replace("path: common", "path: ../common").replace("-C common", "-C ../common"),
            original.replace("path: common", "path: common\n          path: other"),
            original.replace("rev-parse HEAD", "rev-parse main"),
            original.replace(" = " + OLD, " = " + SOURCE),
            original.replace(assertion, assertion + " || true"),
            original.replace(assertion, assertion + "\n" + assertion),
            original.replace("run: |", "run: >-"),
            original.replace("run: |", "env: |"),
            original.replace("shell: bash", "shell: python"),
            original.replace("shell: bash", "  run: |"),
            original.replace("repository: digitie/kor-travel-common", "repository: another/kor-travel-common"),
            original.replace("set -euo pipefail", "cat <<EOF"),
            original.replace("steps:", "env:"),
            original.replace("actions/checkout@", "foreign/checkout@"),
            original.replace("ref: " + OLD, "ref: " + HEAD),
            original + f"          echo {OLD}\n",
        ]:
            with self.subTest(bad=bad):
                file.write_text(bad)
                self.reject()

    def test_workflow_exact_pair(self):
        self.invoke("--workflow", WORKFLOW, "--old-ref", OLD, "--apply")
        expected = CI.replace(updater.GUARD + OLD, updater.GUARD + HEAD, 1).replace(
            f'common-ref: "{OLD}"', f'common-ref: "{HEAD}"')
        self.assertEqual(self.ci.read_bytes(), expected.replace("\n", "\r\n").encode())

    def test_workflow_refusal_does_not_write(self):
        self.reject("--old-ref", OLD)
        self.reject("--workflow", WORKFLOW)
        self.reject("--workflow", WORKFLOW, "--old-ref", OLD[:8])
        self.reject("--workflow", WORKFLOW, "--old-ref", SOURCE)
        self.reject("--workflow", "../ci.yml", "--old-ref", OLD)
        self.ci.write_text(CI.replace("policy:", "policy: |"))
        self.reject("--workflow", WORKFLOW, "--old-ref", OLD)
        self.ci.write_text(CI.replace(f'"{OLD}"', f'"{SOURCE}"'))
        self.reject("--workflow", WORKFLOW, "--old-ref", OLD)

    def test_untrusted_catalog_and_digests(self):
        self.reject("--catalog-sha", "main")
        self.reject("--catalog-sha", OLD)
        self.catalog.write_bytes(self.committed + b" ")
        self.reject()
        self.catalog.write_bytes(self.committed)
        for name in ("SOURCE_SHA", "SHA256SUMS", "SRI", "kor-travel-toast-1.0.1.tgz"):
            with self.subTest(name=name):
                path = self.packs / name
                original = path.read_bytes()
                offset = original.index(b"sha512-") + 7 if name == "SRI" else 0
                changed = b"1" if original[offset] == ord("0") else b"0"
                path.write_bytes(original[:offset] + changed + original[offset+1:])
                self.reject()
                path.write_bytes(original)
        bad = json.loads(self.committed)
        bad["packages"][UI]["filename"] = "../outside.tgz"
        write(self.catalog, bad)
        self.committed = self.catalog.read_bytes()
        self.reject()

    def test_sha256_alone_cannot_authorize_substitution(self):
        path = self.packs / "kor-travel-ui-1.0.1.tgz"
        original = path.read_bytes()
        path.write_bytes(original + b"extra")
        sums = self.packs / "SHA256SUMS"
        sums.write_text(sums.read_text().replace(hashlib.sha256(original).hexdigest(),
                                                hashlib.sha256(path.read_bytes()).hexdigest()))
        self.reject()

    def test_duplicate_or_escaping_checksum_paths(self):
        path = self.packs / "SHA256SUMS"
        text = path.read_text()
        path.write_text(text + text)
        self.reject()
        path.write_text(text.replace("./", "../"))
        self.reject()

    def test_tar_and_dependency_conflicts(self):
        for change in (dict(scripts={"install": "허용하지 않음"}), dict(name=TOAST), dict(version="8.0.0"), dict(dependencies={"other": "2.0.0"}),
                       dict(peerDependencies={TOKENS: "1.0.0", "react": "19.3.1"}),
                       dict(peerDependencies={TOKENS: "1.0.1", "react": "^19"})):
            with self.subTest(change=change):
                self.build(change=lambda obj: obj.update(change))
                self.reject()
        self.build(extra="package/../other")
        self.reject()

    def test_unsafe_paths_and_conflicting_target(self):
        self.reject("--frontend", "../web")
        self.reject("--workspace", "/tmp")
        self.reject("--workspace", "apps/../web")
        self.pkg["dependencies"][UI] = "file:../vendor/kor-travel-ui-1.0.0.tgz"
        write(self.manifest, self.pkg)
        write(self.lock, self.lock_obj)
        self.reject()
        self.build()
        dst = self.vendor / "kor-travel-ui-1.0.1.tgz"
        dst.write_bytes(b"unrelated")
        self.reject()
        dst.unlink()
        dst.symlink_to(self.packs / dst.name)
        self.reject()
        dst.unlink()
        self.vendor.rename(self.app / "saved")
        self.vendor.symlink_to(self.app / "saved", target_is_directory=True)
        self.reject()

    def test_stale_lock_shared_pin_and_damaged_vendor(self):
        entry = self.lock_obj["packages"]["node_modules/" + UI]
        entry["resolved"] = "file:elsewhere/kor-travel-ui-1.0.0.tgz"
        write(self.lock, self.lock_obj)
        self.reject()
        self.build()
        self.lock_obj["packages"]["apps/other"] = {"dependencies": self.pkg["dependencies"]}
        write(self.lock, self.lock_obj)
        self.reject()
        self.build()
        (self.vendor / "kor-travel-toast-1.0.0.tgz").write_bytes(b"incomplete")
        self.reject()

    def test_rollback_preserves_concurrent_edits_and_restores_safe_files(self):
        replace = updater.replace
        expected = contents(self.consumer)
        recreated = self.vendor / "kor-travel-tokens-1.0.0.tgz"
        added = self.vendor / "kor-travel-toast-1.0.1.tgz"
        edits = {self.manifest: b"edited", added: b"changed", recreated: b"recreated"}

        def fail_last_delete(path, data):
            if path.name == "kor-travel-toast-1.0.0.tgz" and data is None:
                self.assertFalse(recreated.exists())
                self.assertTrue(added.is_file())
                for target, content in edits.items():
                    target.write_bytes(content)
                raise OSError("마지막 삭제 실패")
            replace(path, data)

        err = io.StringIO()
        with patch.object(updater, "replace", side_effect=fail_last_delete), \
                redirect_stdout(io.StringIO()), redirect_stderr(err):
            self.assertEqual(updater.main(self.args + ["--apply"]), 1)
        expected.update({path.relative_to(self.consumer): data for path, data in edits.items()})
        self.assertEqual(contents(self.consumer), expected)
        self.assertIn("마지막 삭제 실패", err.getvalue())
        self.assertIn("복구 충돌", err.getvalue())
        for path in edits:
            self.assertIn(str(path), err.getvalue())

    def test_rollback_io_error_does_not_hide_original_or_stop_other_restores(self):
        replace = updater.replace
        expected = contents(self.consumer)
        blocked = self.vendor / "kor-travel-ui-1.0.1.tgz"

        def fail_twice(path, data):
            if path == self.lock:
                raise OSError("최초 쓰기 실패")
            if path == blocked and data is None:
                raise PermissionError("복구 중 삭제 거부")
            replace(path, data)

        with patch.object(updater, "replace", side_effect=fail_twice):
            report = self.invoke("--apply", fail=True)
        self.assertIn("최초 쓰기 실패", report)
        self.assertIn("복구 중 삭제 거부", report)
        expected[blocked.relative_to(self.consumer)] = (self.packs / blocked.name).read_bytes()
        self.assertEqual(contents(self.consumer), expected)

    def test_rolls_back_on_write_failure(self):
        replace = updater.replace

        def fail_lock(path, data):
            if path == self.lock:
                raise OSError("쓰기 실패")
            replace(path, data)

        with patch.object(updater, "replace", side_effect=fail_lock):
            self.reject()


if __name__ == "__main__":
    unittest.main()
