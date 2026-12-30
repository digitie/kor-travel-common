# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""common의 workflow가 권한(CI-7), 러너(CI-10), 받는 커밋(CI-11), action 고정(CI-12)을 지키는지 본다."""

from __future__ import annotations

import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
RUNNERS = {"ubuntu-24.04", "windows-2025"}
PINNED = re.compile(r"(?P<name>[\w.-]+/[\w./-]+)@(?P<sha>[0-9a-f]{40}) # (?P<version>v\d+\.\d+\.\d+)")


def problems(name: str, source: str, majors: dict[str, str]) -> list[str]:
    """`run: |`의 글까지 줄로 읽는다. workflow의 열쇠와 같은 모양인 줄만 본다."""

    found: list[str] = []
    lines = source.replace("\r\n", "\n").split("\n")
    if name.startswith("workflows/"):
        at = lines.index("permissions:") if "permissions:" in lines else -1
        granted = []
        for line in lines[at + 1 :] if at >= 0 else ():
            if line and not line.startswith((" ", "#")):
                break
            if line.strip() and not line.strip().startswith("#"):
                granted.append(line.split("#")[0].strip())
        if granted != ["contents: read"]:
            found.append("맨 위의 permissions가 contents: read가 아니다")
    for number, line in enumerate(lines, 1):
        if match := re.match(r"\s+runs-on:\s*(.+?)\s*$", line):
            value = match[1]
            if value == "${{ matrix.os }}":
                listed = re.findall(r"^\s+os:\s*\[(.+)\]\s*$", source, re.MULTILINE)
                values = {item.strip() for row in listed for item in row.split(",")}
            else:
                values = {value}
            if not values or not values <= RUNNERS:
                found.append(f"{number}: 정해 둔 러너가 아니다")
        if match := re.match(r"\s+(?:-\s+)?uses:\s*(.+?)\s*$", line):
            if match[1].startswith("./"):
                continue
            pinned = PINNED.fullmatch(match[1])
            if pinned is None:
                found.append(f"{number}: action을 40자 커밋과 버전 주석으로 고정하지 않았다")
            elif majors.get(pinned["name"], pinned["version"].split(".")[0]) != pinned["version"].split(".")[0]:
                found.append(f"{number}: versions.json의 major와 다르다")
    return found


class WorkflowRuleTests(unittest.TestCase):
    def sources(self) -> dict[str, str]:
        base = ROOT / ".github"
        paths = [*base.glob("workflows/*.yml"), *base.glob("workflows/*.yaml"), *base.glob("actions/*/action.yml")]
        return {path.relative_to(base).as_posix(): path.read_text(encoding="utf-8") for path in sorted(paths)}

    def test_common_workflows_follow_the_rules(self):
        majors = json.loads((ROOT / "versions.json").read_text(encoding="utf-8"))["actions"]["common"]
        sources = self.sources()
        self.assertGreater(len(sources), 10)
        self.assertEqual({name: rows for name, text in sources.items() if (rows := problems(name, text, majors))}, {})

    def test_one_action_has_one_version(self):
        pins: dict[str, set[tuple[str, str]]] = {}
        for source in self.sources().values():
            for match in PINNED.finditer(source):
                name = "/".join(match["name"].split("/")[:2])
                pins.setdefault(name, set()).add((match["sha"], match["version"]))
        self.assertEqual({name: rows for name, rows in pins.items() if len(rows) != 1}, {})

    def test_pull_requests_check_the_head_commit(self):
        ref = "ref: ${{ github.event.pull_request.head.sha || github.sha }}"
        for name in ("docs", "frontend", "python-package"):
            source = self.sources()[f"workflows/{name}.yml"]
            checkouts = len(re.findall(r"uses: actions/checkout@", source))
            self.assertGreater(checkouts, 0, name)
            self.assertEqual(source.count(ref), checkouts, name)
            self.assertGreaterEqual(source.count('test "$(git rev-parse HEAD)" = "$SOURCE_SHA"'), checkouts, name)

    def test_common_npm_cache_is_saved_once_on_main_only(self):
        sources = self.sources()
        action = sources["actions/setup-node-app/action.yml"]
        self.assertIn("package-manager-cache: false", action)
        self.assertIn("if: github.event_name == 'pull_request' || inputs.cache-read-only == 'true'\n"
                      "      uses: actions/cache/restore@", action)
        self.assertIn("if: github.event_name != 'pull_request' && inputs.cache-read-only == 'false'\n"
                      "      uses: actions/cache@", action)
        writers = []
        for name, count in (("docs", 5), ("frontend", 1), ("workflows-selftest", 1)):
            text = sources[f"workflows/{name}.yml"]
            self.assertNotIn("cache: npm", text)
            calls = text.count("uses: ./.github/actions/setup-node-app\n")
            modes = re.findall(r"^          cache-read-only: (.+)$", text, re.M)
            self.assertEqual(calls, count)
            self.assertEqual(len(modes), calls)
            writers.extend((name, mode) for mode in modes if mode != "'true'")
        self.assertEqual(writers, [("docs", "${{ github.event_name != 'push' || github.ref != 'refs/heads/main' }}")])
        self.assertIn("cache-read-only: ${{ github.event_name", sources["workflows/docs.yml"].split(
            "\n  pack-build:\n")[1].split("\n  browser:\n")[0])

    def test_browser_shards_cover_each_number_once(self):
        """분자와 분모를 실제 Playwright 명령까지 추적한다."""
        source = self.sources()["workflows/docs.yml"]
        browser = source.split("\n  browser:\n")[1].split("\n  packages:\n")[0]
        strategy = browser.split("    strategy:\n")[1].split("\n    runs-on:")[0]
        self.assertEqual(strategy.splitlines(), [
            "      fail-fast: false",
            "      matrix:",
            "        shard: [1, 2, 3, 4]",
        ])
        self.assertNotIn("continue-on-error:", browser)
        steps = [s for s in browser.split("\n      - ") if "playwright test" in s]
        self.assertEqual(len(steps), 1)
        env, command = steps[0].split("\n        run: |\n")
        self.assertEqual(env.splitlines()[1:], [
            "        env:",
            "          SHARD: ${{ matrix.shard }}/${{ strategy.job-total }}",
        ])
        lines = [line.strip() for line in command.splitlines() if line.strip() and not line.lstrip().startswith("#")]
        self.assertEqual(lines[-1],
                         'HOME="$smoke_dir/home" SMOKE_APP="$smoke_app" xvfb-run -a npm exec -- '
                         'playwright test --config packages/ui/smoke/playwright.radix.config.ts '
                         '--workers=2 --shard="$SHARD"')

    def test_packages_requires_all_three_jobs_to_succeed(self):
        """다운로드 전 첫 단계가 실패·생략·취소를 모두 거부해야 한다."""
        job = self.sources()["workflows/docs.yml"].split("\n  packages:\n")[1]
        header, first, _ = job.split("\n      - ", 2)
        self.assertIn("    needs: [pack-build, ui-check, browser]", header.splitlines())
        self.assertIn("    if: ${{ !cancelled() }}", header.splitlines())
        self.assertNotIn("continue-on-error:", header)
        self.assertEqual(first.splitlines()[1:], [
            "        env:",
            "          PACK: ${{ needs.pack-build.result }}",
            "          UI: ${{ needs.ui-check.result }}",
            "          BROWSER: ${{ needs.browser.result }}",
            '        run: test "$PACK/$UI/$BROWSER" = success/success/success',
        ])

    def test_release_packs_must_match_browser_input(self):
        """후보만 바꿔 새 체크섬을 만들어도 거부한다. 실제 업로드 직전 명령을 실행한다."""
        import hashlib
        import subprocess
        import sys
        import tempfile
        import textwrap
        job = self.sources()["workflows/docs.yml"].split("\n  packages:\n")[1]
        verify = job.split("uses: actions/upload-artifact@")[0]
        self.assertIn("test-results/ui-pack", verify)
        script = verify.split("python3 - <<'PY'\n")[1].split("\n          PY\n")[0]
        script = textwrap.dedent(script)
        with tempfile.TemporaryDirectory() as tmp:
            release = Path(tmp, "release-packs")
            smoke = Path(tmp, "ui-pack")
            release.mkdir()
            smoke.mkdir()
            for name in ("ui", "tokens"):
                for folder in (release, smoke):
                    (folder / f"kor-travel-{name}-1.tgz").write_bytes(b"original")

            def accepted():
                checks = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  ./{p.name}\n"
                          for p in release.glob("*.tgz")]
                (release / "SHA256SUMS").write_text("".join(checks), encoding="utf-8")
                return subprocess.run([sys.executable, "-I", "-c", script], cwd=release,
                                      capture_output=True).returncode == 0

            self.assertTrue(accepted())
            for name in ("ui", "tokens"):
                pack = release / f"kor-travel-{name}-1.tgz"
                pack.write_bytes(b"changed")
                self.assertFalse(accepted())
                pack.write_bytes(b"original")
                other = smoke / f"kor-travel-{name}-2.tgz"
                other.write_bytes(b"original")
                self.assertFalse(accepted())
                other.unlink()
                pack.unlink()
                self.assertFalse(accepted())
                pack.write_bytes(b"original")

    def test_both_sqlalchemy_jobs_run_their_postgres_tests(self):
        source = self.sources()["workflows/python-package.yml"]
        job = source.split("\n  ops-postgres:\n")[1].split("\n  db-backup-postgres:")[0]
        self.assertIn("sqlalchemy: [locked, app]", job)
        steps = [step for step in job.split("\n      - ") if "pytest " in step]
        self.assertEqual(len(steps), 2)
        for version, step in zip(("locked", "app"), steps, strict=True):
            self.assertIn(f"if: matrix.sqlalchemy == '{version}'", step)
            self.assertIn("KT_OPS_REQUIRE_PG: '1'", step)
            self.assertIn("-m pg tests/ops", step)
        self.assertIn("KT_OPS_MEASURE_OUT", steps[0])
        self.assertIn("pytest -q -m 'not pg'", steps[1])

    def test_broken_shapes_are_found(self):
        sha = "a" * 40
        good = f"permissions:\n  contents: read\njobs:\n  a:\n    runs-on: ubuntu-24.04\n    steps:\n      - uses: a/b@{sha} # v7.0.1\n      - uses: ./x\n"
        self.assertEqual(problems("workflows/a.yml", good, {"a/b": "v7"}), [])
        for old, new in (
            ("  contents: read\n", "  contents: write\n"),
            ("  contents: read\n", "  contents: read\n  packages: write\n"),
            ("permissions:\n  contents: read\n", ""),
            ("ubuntu-24.04", "ubuntu-latest"),
            (f"@{sha} # v7.0.1", "@v7"),
            (" # v7.0.1", ""),
            ("# v7.0.1", "# v6.0.0"),
        ):
            with self.subTest(new=new):
                self.assertEqual(len(problems("workflows/a.yml", good.replace(old, new), {"a/b": "v7"})), 1)


if __name__ == "__main__":
    unittest.main()
