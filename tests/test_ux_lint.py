# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""ux_lint의 금지 패턴·인용 제외·diff 판정을 검증한다."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "ux_lint.py"


class UxLintTests(unittest.TestCase):
    def run_tool(self, root: Path, *args: str | Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPT), *(str(arg) for arg in args)],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_token_definitions_do_not_exempt_adjacent_rules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "theme.css").write_text(
                ":root { --brand: #abc; color: #fff; --hover: rgb(1 2 3); }\n"
                ".card { --mix: /* token */\n linear-gradient(#abc,#fff); background: #000; }\n"
                ".button { color: var(--brand, #abc); }", encoding="utf-8"
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            colors = [i["line"] for i in json.loads(result.stdout)["findings"] if i["pattern"] == "P4b"]
            self.assertEqual(colors, [1, 3, 4])

    def test_all_patterns_report_and_executable_templates_are_checked(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.tsx"
            fixture.write_text(
                """const positive = <div className=\"bg-[#fff] text-[13px] rounded-2xl bg-blue-500/50 outline-none transition transition-colors aria-disabled:opacity-50\" />;
// window.confirm rounded-2xl
const quoted = `window.confirm #fff text-[12px] rounded-2xl`;
window.confirm('확인');
""",
                encoding="utf-8",
            )
            (root / "fixture.css").write_text(".raw { color: #fff; background: oklch(50% 0.1 20); }\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            patterns = {item["pattern"] for item in payload["findings"]}
            self.assertEqual(patterns, {"P1", "P2", "P3", "P4a", "P4b", "P5", "P6", "P7", "P8"})
            self.assertEqual(sum(item["pattern"] == "P8" for item in payload["findings"]), 2)

    def warnings(self, files: dict[str, str], *args: str) -> list[tuple[str, int]]:
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            for name, source in files.items():
                (root / name).write_text(source, encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--json", *args)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual((payload["status"], payload["findings"]), ("PASS", []))
            return [(item["pattern"], item["line"]) for item in payload["warnings"]]

    def test_report_keeps_warning_format(self):
        found = self.warnings({
            "a.css": "\n".join((
                ".a { font-size: 11px; }", ".b { font-size:0.6875rem; }", ".c { font: 600 .7rem/1.2 sans-serif; }",
                ".d { text-transform: uppercase; }", ".e { letter-spacing: 0.05em; }",
                ".f:focus { outline: none; outline-offset: 2px; border-radius: 4px; } .h:focus { outline: 0px }", ".g { padding: env(safe-area-inset-bottom); }",
            )),
            "b.tsx": "\n".join((
                '<dt className="text-xs uppercase tracking-wide">주소</dt>;',
                '<Icon className="animate-spin motion-reduce:animate-none" />;',
                '<Icon className="motion-safe:animate-spin" />;',
                "<Button disabled={save.isPending} onClick={() => save.mutate()}>저장</Button>;",
                "<button type=\"submit\" disabled={!name || actionPending}>저장</button>;",
                "<Button",
                "  onClick={() => { if (a > b) run('}'); }}",
                "  disabled={busyId === row.id}",
                ">받기</Button>;",
            )),
        })
        self.assertEqual(found, [
            ("W1", 1), ("W1", 2), ("W1", 3), ("W2", 4), ("W2", 5), ("W3", 6), ("W3", 6), ("W5", 7),
            ("W2", 1), ("W4", 2), ("W4", 3), ("W6", 4), ("W6", 5), ("W6", 8),
        ])

    def test_warnings_skip_allowed_shapes(self):
        self.assertEqual(self.warnings({
            "a.css": "\n".join((
                ".a { font-size: 12px; } .b { font-size: 0.75rem; } .c { font-size: 0; }",
                "h1 { letter-spacing: -0.02em; } .n { letter-spacing: 0; text-transform: none; }",
                ".i:focus { outline: none; box-shadow: 0 0 0 2px var(--ring); }",
                ".j { outline: none; }", ".j:focus-visible { outline: 2px solid var(--ring); }",
                ".k:focus:not(:focus-visible) { outline: 0; }",
                ".l { padding: env(safe-area-inset-bottom); }",
                "/* font-size: 9px; */",
            )),
            "layout.tsx": 'export const viewport = { viewportFit: "cover" };\n',
            "b.tsx": "\n".join((
                '<h1 className="tracking-tight">제목</h1>;',
                '<div className="animate-pulse motion-reduce:animate-none" />;',
                "<Button loading={pending} disabled={pending || !valid}>저장</Button>;",
                "<Button disabled={!valid}>저장</Button>;", "<Button disabled={pendingCount === 0}>처리</Button>;",
                "<Button disabled={saving} onClick={onClose}>닫기</Button>;",
                "<input disabled={saving} />;",
            )),
            "native.tsx": 'import { View } from "react-native";\n<Button disabled={saving}>저장</Button>;\n',
        }), [])

    def test_viewport_is_read_from_html_and_not_judged_for_single_files(self):
        css = ".a { padding: env(safe-area-inset-top); }\n"
        html = '<meta name="viewport" content="width=device-width, viewport-fit=cover">'
        self.assertEqual(self.warnings({"a.css": css, "index.html": html}), [])
        self.assertEqual(self.warnings({"a.css": css}), [("W5", 1)])
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            path = Path(directory, "a.css")
            path.write_text(css, encoding="utf-8")
            result = self.run_tool(Path(directory), path, "--json")
            self.assertEqual(json.loads(result.stdout)["warnings"], [])

    def test_warnings_do_not_fail_on_unreadable_html(self):
        for area in ("", ".a { padding: env(safe-area-inset-top); }"):
            with self.subTest(area=area), tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                root = Path(directory)
                (root / "a.css").write_text(area + "\n", encoding="utf-8")
                (root / "old.html").write_bytes("옛 화면".encode("euc-kr"))
                (root / "nul.html").write_bytes(b"a\0b")
                result = self.run_tool(root, "--root", root, "--json")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len(json.loads(result.stdout)["warnings"]), 1 if area else 0)

    def test_warnings_stay_quick_on_large_files(self):
        """앞의 셋은 실제 CSS에도 나오는 모양이다. 고치기 전에는 저마다 30초를 넘었다."""
        data = "url(data:font/woff2;base64," + "Ab9/" * 25_000 + ")"
        pairs = "".join(f".a{i}{{outline:none}}.a{i}:focus{{color:red}}\n" for i in range(4_000))
        for name, source, count in (
            ("data.css", ".a{ background:" + data + "; &:hover{ color:inherit } }", 0),
            ("pairs.css", pairs, 4_000),
            ("comment.css", ".a{color:inherit}\n/*" + " x" * 25_000 + "*/", 0),
            ("font.css", ".a{font:/*" + " x" * 10_000 + "*/ 11px sans-serif}", 1),
            ("digits.css", ".a{font-size:" + "1" * 20_000 + "}", 0),
            ("open.tsx", "<button x={'" * 3_000, 0),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                root = Path(directory)
                (root / name).write_text(source, encoding="utf-8")
                result = subprocess.run(
                    [sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--root", str(root), "--json"],
                    capture_output=True, text=True, encoding="utf-8", timeout=20,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len(json.loads(result.stdout)["warnings"]), count)

    def test_warnings_follow_added_lines(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            source = root / "a.css"
            source.write_text(".a { font-size: 11px; }\n", encoding="utf-8")
            for command in (
                ["init", "-q"], ["add", "a.css"],
                ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "t"],
            ):
                subprocess.run(["git", "-C", str(root), *command], check=True, capture_output=True)
            source.write_text(".a { font-size: 11px; }\n.b { font-size: 10px; }\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--base", "HEAD")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("| `a.css` | 1 | `W1` | REPORT |", result.stdout)
            self.assertIn("| `a.css` | 2 | `W1` | FAIL |", result.stdout)

    def test_all_six_rules_block_full_gate(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            (root / "a.css").write_text(
                ".a {font-size:11px; outline:none; padding:env(safe-area-inset-top)}", encoding="utf-8",
            )
            (root / "b.tsx").write_text(
                '<label className="uppercase" />\n<Icon className="animate-spin motion-reduce:animate-none" />'
                '<button disabled={saving} />', encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json", "--fail-new")
            self.assertEqual(result.returncode, 1, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["fail_count"], 6)
            self.assertEqual({f["pattern"] for f in data["findings"] if f["fail"]}, {f"W{i}" for i in range(1, 7)})
            self.assertEqual(data["warnings"], [])

    def test_disabled_guard_checks_polarity(self):
        self.assertEqual(self.warnings({
            "a.tsx": "\n".join((
                "<button disabled={!save.isPending && (!name || locked)} />",
                "<button disabled={!valid && saving} />",
                "<button disabled={!busy && !valid || saving} />",
                "<button disabled={!busy && !valid ? false : submitting} />",
            ))
        }), [("W6", 2), ("W6", 3), ("W6", 4)])

    def test_disabled_guard_must_match_pending_action(self):
        self.assertEqual(self.warnings({
            "actions.tsx": "\n".join((
                "<button disabled={!deleting && busy} {...pendingProps(deleting)} />",
                "<button disabled={!deleting && busy} {...pendingProps(editing)} />",
                "<button disabled={!next && (loading || locked)} {...pendingProps(next)} />",
                "<button disabled={!next && locked || loading} {...pendingProps(next)} />",
                "<Button disabled={saving} loading={false} />",
            ))
        }), [("W6", 2), ("W6", 4), ("W6", 5)])

    def test_only_same_button_action_preserves_focus(self):
        self.assertEqual(self.warnings({
            "async.tsx": "\n".join((
                "<button disabled={!otherPending && saving} {...pendingProps(saving)} />",
                "<button disabled={saving} loading={saving} />",
                "<Button disabled={saving} loading={otherPending} />",
                "<Button disabled={saving} loading={ false } />",
                "<Button disabled={!valid || form.saving} loading={form.saving} />",
                "<button disabled={!saving && otherPending} {...pendingProps(saving)} />",
                "<button disabled={!saving && busy} {...pendingProps(saving)} {...pendingProps(busy)} />",
            ))
        }), [("W6", 1), ("W6", 2), ("W6", 3), ("W6", 4), ("W6", 7)])

    def test_jsx_attribute_spacing_cannot_bypass_focus_check(self):
        self.assertEqual(self.warnings({
            "async.tsx": "\n".join((
                "<Button disabled={saving} loading = { false } />",
                "<Button disabled={saving} loading = {otherPending} />",
                "<Button disabled = {saving} loading={ false } />",
                "<button disabled = {!otherBusy && saving} {...pendingProps(saving)} />",
                "<Button disabled={!otherPending && saving} loading={false} />",
                "<button disabled = {!saving && otherBusy} {...pendingProps (saving)} />",
                "<Button disabled={saving} loading />",
                "<Button loading=\n { false } disabled = {saving} />",
                "<Button disabled={!savingAll && (saving || !valid)} loading={savingAll} />",
            ))
        }), [("W6", line) for line in (1, 2, 3, 4, 5, 9)])

    def test_code_fields_and_marker_focus_are_local(self):
        self.assertEqual(self.warnings({
            "a.css": ".pin:focus-visible{outline:0} .pin:focus-visible .card{outline:2px solid currentColor}\n"
                     ".other:focus-visible{outline:0} .other:focus-visible + .card{outline:2px solid currentColor}",
            "b.tsx": '<Input\n className={cn(active ? "tracking-widest" : null)} />'
                     '<input className="uppercase" /><label className="uppercase">name</label>',
        }), [("W3", 2), ("W2", 2)])

    def test_external_folders_are_counted_apart(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            for name in ("charts/deep", "charts-own"):
                (root / name).mkdir(parents=True)
                (root / name / "a.css").write_text(".a { color: #abc; font-size: 11px; }\n", encoding="utf-8")
            command = ("--root", root, "--fail-new", "--json", "--external-dirs")
            result = self.run_tool(root, *command, "charts")
            payload = json.loads(result.stdout)
            # 이름이 비슷한 앱 폴더는 전처럼 막는다.
            self.assertEqual(result.returncode, 1)
            self.assertEqual([item["file"] for item in payload["findings"]], ["charts-own/a.css"] * 2)
            self.assertEqual(payload["warnings"], [])
            self.assertEqual([item["pattern"] for item in payload["external"]], ["P4b", "W1"])
            result = self.run_tool(root, "--root", root, "--fail-new", "--external-dirs", "charts, charts-own")
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("(`charts/`, `charts-own/`)의 위반: 4건 · P4b=2, W1=2", result.stdout)
            for name in (".", "..", "none", "charts/deep/a.css"):
                with self.subTest(name=name):
                    self.assertEqual(self.run_tool(root, *command, name).returncode, 2)

    def test_shared_confirm_dialog_is_not_the_browser_confirm(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            (root / "fixture.tsx").write_text(
                """function Shared() {
  const confirm = useConfirm();
  const typed: ConfirmFn = confirm;
  async function remove(id: string) { if (!(await confirm({ title: `${id} 삭제` }))) return; }
  if (window.confirm("브라우저")) return null;
  return <button onClick={() => { void confirm({ title: "보관" }); }} />;
}
function Browser() {
  const other = useConfirm();
  if (confirm("브라우저")) return null;
  return <p />;
}
function Early() {
  confirm("묶기 전");
  const confirm: ConfirmFn = useConfirm();
  return confirm({ title: "묶은 뒤" });
}
""",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual([(item["pattern"], item["line"]) for item in findings], [("P8", 5), ("P8", 10), ("P8", 14)])

    def test_local_confirm_is_not_browser_confirm(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            (root / "fixture.tsx").write_text(
                """function Panel() {
  const { confirm, confirmation } = usePanelConfirm({ fallbackFocus: () => document.querySelector("main") });
  async function remove() { if (!(await confirm({ title: "삭제" }))) return; }
  if (window.confirm("브라우저")) return null;
  return confirmation;
}
function Wrapped() {
  const {
    confirmation,
    confirm,
  } = usePanelConfirm();
  return confirm({ title: "보관" });
}
function Renamed() {
  const { confirm: ask, confirmation } = usePanelConfirm();
  if (confirm("브라우저")) return null;
  return ask({ title: "보관" });
}
function Other() {
  const { confirm } = useSomething();
  return confirm("지역 이름");
}
function Native() {
  const { confirm } = window;
  return confirm("브라우저");
}
function Cast() { const confirm = (window as any).confirm; return confirm("브라우저"); }
function useDrill(run: () => void, confirm: ConfirmFn): Drill {
  return () => confirm({ title: "연습" });
}
export function Card({ role, confirm }: { role: string; confirm: ConfirmFn }) {
  return confirm({ title: role });
}
function Typed({ role }: { role: string; confirm: ConfirmFn }) {
  return confirm(role);
}
const run = (confirm: ConfirmFn) => confirm("지역"), other = confirm("브라우저");
if (confirm) { confirm("브라우저"); }
function Alias({ confirm: ask }: Props) {
  return confirm("브라우저");
}
""",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual([(item["pattern"], item["line"]) for item in findings], [
                ("P8", line) for line in (4, 16, 25, 27, 35, 37, 38, 40)])

    def test_local_confirm_range_stops_at_its_function(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            (root / "fixture.tsx").write_text(
                """function Text({ confirm }: Props) { mark("{"); confirm("지역"); return <p>아쉽네요 :(</p>; }
function After() { return confirm("브라우저"); }
const arrow = (confirm: ConfirmFn) => confirm("지역")
confirm("브라우저");
ok ? run(confirm) : (z) => { confirm("브라우저"); };
run(confirm)
{ confirm("브라우저"); }
function Cast() { const { confirm } = (window as Window); return confirm("브라우저"); }
function View() { const { confirm } = document.defaultView!; return confirm("브라우저"); }
""",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual([item["line"] for item in findings if item["pattern"] == "P8"], [2, 4, 5, 7, 8, 9])

    def test_transition_word_and_inner_radius_are_not_violations(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            (root / "fixture.tsx").write_text(
                """const columns = [{ id: "transition", header: "전이" }];
<Section description="candidate transition timeline입니다" />
<div className="transition duration-100" />
const button = cva("transition", { variants: { title: "transition" } });
<div title="상태" className="transition" />
<div className="rounded-l-[calc(var(--radius-control)-1px)] rounded-[var(--other)]" />
<div className="rounded-[calc(var(--radius-control)+9px)] rounded-[7px]" />
<div id="transition-all x" />
<div className="rounded-[calc(var(--radius-2xl)-1px)] rounded-[calc(var(--kt-radius-4xl)-0px)]" />
const title = "transition duration-150", label = "text-sm transition";
function Link({ title = "transition" }) { return <a className={title} />; }
""",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual([(item["pattern"], item["line"]) for item in findings], [
                ("P1", 3), ("P1", 4), ("P1", 4), ("P1", 5), ("P3", 6), ("P3", 7), ("P3", 7), ("P1", 8), ("P3", 9), ("P3", 9),
                ("P1", 10), ("P1", 10), ("P1", 11)])

    def test_mdx_inline_code_is_ignored_but_executable_templates_are_checked(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.mdx"
            fixture.write_text(
                "`outline-none window.confirm()`\n"
                "`${window.confirm('문서 예시')}`\n"
                "const value = <div className={`outline-none ${window.confirm('확인')}`} />;\n"
                "const safe = `${/* window.confirm('주석') */ value}`;\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual({item["pattern"] for item in payload["findings"]}, {"P6", "P8"})
            self.assertEqual(sum(item["pattern"] == "P8" for item in payload["findings"]), 1)

    def test_mdx_tagged_templates_fences_and_colon_examples(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.mdx"
            fixture.write_text(
                "Example: `outline-none window.confirm()`\n"
                "```tsx\nconst ignored = `outline-none`; window.confirm('문서');\n```\n"
                "~~~tsx\nconst alsoIgnored = `outline-none`; window.confirm('문서');\n~~~\n"
                "export const X = () => <div className={String.raw`outline-none`} />;\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual({item["pattern"] for item in findings}, {"P6"})
            self.assertEqual(len(findings), 1)

    def test_mdx_js_templates_inside_array_ternary_and_arbitrary_tags_are_checked(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.mdx"
            fixture.write_text(
                "export const A = () => <div className={[\"kt\", `outline-none`].join(\" \" )} />;\n"
                "export const B = () => <div className={true ? `outline-none` : \"kt\"} />;\n"
                "export const C = () => <div className={classes`outline-none`} />;\n"
                "export const D = () => <div className={String['raw']`outline-none`} />;\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual(sum(item["pattern"] == "P6" for item in findings), 4)

    def test_mdx_fence_length_and_suffix_are_preserved_and_blockquote_code_is_ignored(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.mdx"
            fixture.write_text(
                "````tsx\n``\nwindow.confirm(\"문서 예시\");\n````\n"
                "```tsx\n```not-a-closing-fence\nwindow.confirm(\"문서 예시\");\n```\n"
                "> `outline-none window.confirm()`\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_mdx_multiline_jsx_and_blockquote_jsx_templates_are_checked(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.mdx"
            fixture.write_text(
                "export const X = () => (\n"
                "  <div\n"
                "    className={\n"
                "      `outline-none`\n"
                "    }\n"
                "  />\n"
                ");\n\n"
                "> <div className={\n"
                ">   classes`outline-none`\n"
                "> } />\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual(sum(item["pattern"] == "P6" for item in findings), 2)

    def test_mdx_two_backtick_inline_code_span_is_ignored(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.mdx"
            fixture.write_text("Example: `` `outline-none window.confirm()` ``\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_mdx_nested_jsx_expression_and_unindented_esm_are_checked(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            nested = root / "nested.mdx"
            nested.write_text(
                "export function classes(a,b){return b;}\n\n"
                "export function X() {\n"
                "  return <div className={classes(\n"
                "    {},\n"
                "    `outline-none`\n"
                "  )} />;\n"
                "}\n",
                encoding="utf-8",
            )
            esm = root / "esm.mdx"
            esm.write_text("export const classes =\n`outline-none`;\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual(sum(item["pattern"] == "P6" for item in findings), 2)

    def test_mdx_unclosed_span_does_not_hide_later_jsx_and_docs_do_not_leak_context(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.mdx"
            fixture.write_text(
                "Example `` unmatched\n\n"
                "export const X = () => <div className=\"outline-none\" />;\n",
                encoding="utf-8",
            )
            docs = root / "docs.mdx"
            docs.write_text("문법 예시: `className={`\n\n다른 인용: `outline-none`\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual(sum(item["pattern"] == "P6" for item in findings), 1)

    def test_mdx_comments_do_not_close_jsx_expression_and_code_examples_do_not_leak(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.mdx"
            fixture.write_text(
                "export function X() {\n"
                "  return <div className={\n"
                "    // }\n"
                "    `outline-none`\n"
                "  } />;\n"
                "}\n\n"
                "문법 예시: `<div className={`\n\n다른 인용: `outline-none`\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual(sum(item["pattern"] == "P6" for item in findings), 1)

    def test_mdx_inline_spans_stop_at_blank_lines_and_cover_file_start(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            cases = {
                "paragraphs.mdx": (
                    "Example `` unmatched\n\n"
                    "export const X=()=> <div className=\"outline-none\"/>;\n\n"
                    "Later `` delimiter\n"
                ),
                "same-paragraph.mdx": "Example ` unmatched <span className=\"outline-none\" />\n",
                "same-paragraph-double.mdx": "Example `` unmatched <div className=\"outline-none\"/>\n",
                "blockquote.mdx": "> Example ` unmatched\n>\n> <div className=\"outline-none\" />\n",
                "backslash.mdx": "Example `path\\`<span className=\"outline-none\" />\n",
                "expression-comment.mdx": "Example ` unmatched {/* note */ window.confirm('x')}\n",
                "expression-combining.mdx": "Example ` unmatched {e\u0301 && window.confirm('x')}\n",
                "expression-decimal.mdx": "Example ` unmatched {.5 && window.confirm('x')}\n",
                "expression-division.mdx": "const n = 1;\nExample ` unmatched {n / window.confirm('x')}\n",
                "expression-escape.mdx": "Example ` unmatched {\\u006e && window.confirm('x')}\n",
                "expression-one.mdx": "Example ` unmatched {window.confirm('x')}\n",
                "expression-double.mdx": "Example `` unmatched {window.confirm('x')}\n",
                "expression-keyword.mdx": "Example ` unmatched {void window.confirm('x')}\n",
                "expression-logical.mdx": "Example ` unmatched {true && window.confirm('x')}\n",
                "expression-number.mdx": "Example ` unmatched {1 && window.confirm('x')}\n",
                "expression-regexp.mdx": "Example ` unmatched {/x/.test(window.confirm('x'))}\n",
                "expression-unicode.mdx": "Example ` unmatched {값 && window.confirm('x')}\n",
                "expression-unary.mdx": "Example ` unmatched {!window.confirm('x')}\n",
                "expression-xor.mdx": "const n = 1;\nExample ` unmatched {n ^ window.confirm('x')}\n",
                "expression-zwnj.mdx": "Example ` unmatched {a\u200c && window.confirm('x')}\n",
                "multiline-expression.mdx": (
                    "Example `` unmatched\n"
                    "<div className={\n"
                    " [`outline-none`].join(\" \")\n"
                    "}/>\n"
                ),
                "start.mdx": "`<div className={`\n\n다른 인용: `outline-none`\n",
                "triple.mdx": "문법 예시: ```<div className={```\n\n다른 인용: `outline-none`\n",
            }
            for name, source in cases.items():
                (root / name).write_text(source, encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual(
                [(item["file"], item["pattern"]) for item in findings],
                [
                    ("backslash.mdx", "P6"),
                    ("blockquote.mdx", "P6"),
                    ("expression-combining.mdx", "P8"),
                    ("expression-comment.mdx", "P8"),
                    ("expression-decimal.mdx", "P8"),
                    ("expression-division.mdx", "P8"),
                    ("expression-double.mdx", "P8"),
                    ("expression-escape.mdx", "P8"),
                    ("expression-keyword.mdx", "P8"),
                    ("expression-logical.mdx", "P8"),
                    ("expression-number.mdx", "P8"),
                    ("expression-one.mdx", "P8"),
                    ("expression-regexp.mdx", "P8"),
                    ("expression-unary.mdx", "P8"),
                    ("expression-unicode.mdx", "P8"),
                    ("expression-xor.mdx", "P8"),
                    ("expression-zwnj.mdx", "P8"),
                    ("multiline-expression.mdx", "P6"),
                    ("paragraphs.mdx", "P6"),
                    ("same-paragraph-double.mdx", "P6"),
                    ("same-paragraph.mdx", "P6"),
                ],
            )

    def test_mdx_expression_resume_uses_ecmascript_identifier_boundaries(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            expressions = {
                "unicode-iv.mdx": "\u2163 && window.confirm('x')",
                "unicode-script.mdx": "\u2118 && window.confirm('x')",
                "unicode-greek.mdx": "\u037a && window.confirm('x')",
                "unicode-middle-dot.mdx": "a\u00b7 && window.confirm('x')",
                "unicode-ano-teleia.mdx": "a\u0387 && window.confirm('x')",
                "unicode-new-script.mdx": "\U00011f02 && window.confirm('x')",
                "unicode-new-cjk.mdx": "\U0002ebf0 && window.confirm('x')",
                "unicode-feff-leading.mdx": "\ufeff\u2118 && window.confirm('x')",
                "unicode-feff-between.mdx": "\u2118\ufeff&& window.confirm('x')",
                "async-arrow.mdx": "async x => window.confirm('x')",
            }
            for name, expression in expressions.items():
                (root / name).write_text(
                    f"Example ` unmatched {{{expression}}}\n"
                    f"Example `` unmatched {{{expression}}}\n",
                    encoding="utf-8",
                )
            (root / "closed.mdx").write_text(
                "Example ` {\u2118 && window.confirm('x')} `\n",
                encoding="utf-8",
            )
            (root / "plain.mdx").write_text(
                "{\u2118 && window.confirm('x')}\n",
                encoding="utf-8",
            )

            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            counts = {name: 0 for name in (*expressions, "closed.mdx", "plain.mdx")}
            for finding in findings:
                self.assertEqual(finding["pattern"], "P8")
                counts[finding["file"]] += 1
            self.assertEqual(counts["plain.mdx"], 1)
            self.assertEqual(counts["closed.mdx"], 0)
            for name in expressions:
                self.assertEqual(counts[name], 2)

    def test_ecmascript_line_terminators_end_line_comments(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            for suffix, terminator in (("ls", "\u2028"), ("ps", "\u2029")):
                (root / f"line-comment-{suffix}.ts").write_text(
                    f"// 설명{terminator}window.confirm('x')\n",
                    encoding="utf-8",
                )
                (root / f"line-comment-{suffix}.mdx").write_text(
                    f"// 설명{terminator}window.confirm('x')\n"
                    "Example ` unmatched {window.confirm('x')}\n"
                    "Example `` unmatched {window.confirm('x')}\n",
                    encoding="utf-8",
                )

            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            counts = {finding["file"]: 0 for finding in findings}
            for finding in findings:
                self.assertEqual(finding["pattern"], "P8")
                counts[finding["file"]] += 1
            self.assertEqual(counts, {
                "line-comment-ls.mdx": 3,
                "line-comment-ls.ts": 1,
                "line-comment-ps.mdx": 3,
                "line-comment-ps.ts": 1,
            })

    def test_mdx_all_line_terminators_preserve_paragraph_and_fence_boundaries(self):
        for separator in ("\r", "\n", "\r\n", "\u2028", "\u2029"):
            with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                root = Path(directory)
                if separator in ("\r", "\n", "\r\n"):
                    paragraph = root / "paragraph.mdx"
                    paragraph.write_bytes(
                        (
                            f"Example `` unmatched{separator}{separator}"
                            f"<div className=\"outline-none\"/>{separator}{separator}"
                            f"Later `` delimiter{separator}"
                        ).encode("utf-8")
                    )
                    fence = root / "fence.mdx"
                    fence.write_bytes(
                        (
                            f"~~~tsx{separator}<div className=\"outline-none\"/>{separator}"
                            f"~~~{separator}<div className=\"outline-none\"/>{separator}"
                        ).encode("utf-8")
                    )
                    quoted = root / "quoted.mdx"
                    quoted.write_bytes(
                        f"export const x = {{}}{separator}{separator}"
                        f"Example: `window.confirm(\"quoted\")`{separator}".encode("utf-8")
                    )
                    esm = root / "esm.mdx"
                    esm.write_bytes(
                        (
                            f"Example `` unmatched{separator}{separator}"
                            f"export const X = <div className=\"outline-none\" />{separator}"
                        ).encode("utf-8")
                    )
                    expected = [("esm.mdx", "P6"), ("fence.mdx", "P6"), ("paragraph.mdx", "P6")]
                else:
                    for run_length in (1, 2, 3):
                        delimiter = "`" * run_length
                        quoted = root / f"quoted-{run_length}.mdx"
                        quoted.write_bytes(
                            (
                                f"Example {delimiter} outline-none{separator}{separator}"
                                f"{{window.confirm(\"quoted\")}} {delimiter}{separator}"
                            ).encode("utf-8")
                        )
                    expected = []

                result = self.run_tool(root, "--root", root, "--json")
                self.assertEqual(result.returncode, 0, result.stderr)
                findings = json.loads(result.stdout)["findings"]
                self.assertEqual(
                    [(item["file"], item["pattern"]) for item in findings],
                    expected,
                )

    def test_mdx_fence_closing_line_rejects_unicode_nonspace_suffix(self):
        for suffix, expected in (("\u2028", []), ("\u2029", []), (" ", ["P6"]), ("\t", ["P6"])):
            with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                root = Path(directory)
                fixture = root / "fence.mdx"
                fixture.write_bytes(
                    (
                        "~~~tsx\nquoted\n"
                        f"~~~{suffix}\n"
                        "<div className=\"outline-none\"/>\n"
                        "~~~\n"
                    ).encode("utf-8")
                )
                result = self.run_tool(root, "--root", root, "--json")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    [item["pattern"] for item in json.loads(result.stdout)["findings"]],
                    expected,
                )

    def test_mdx_fence_closing_line_allows_indent_without_indented_code(self):
        # MDX는 CommonMark의 indented code를 비활성화한다(ADR-016).
        for indent, expected in (("", ["P6"]), (" ", ["P6"]), ("   ", ["P6"]), ("    ", ["P6"]), ("\t", ["P6"]), (" \t", ["P6"])):
            with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                root = Path(directory)
                fixture = root / "fence.mdx"
                fixture.write_text(
                    (
                        "~~~tsx\nquoted\n"
                        f"{indent}~~~\n"
                        "<div className=\"outline-none\"/>\n"
                        "~~~\n"
                    ),
                    encoding="utf-8",
                )
                result = self.run_tool(root, "--root", root, "--json")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    [item["pattern"] for item in json.loads(result.stdout)["findings"]],
                    expected,
                )

    def test_mdx_backtick_info_string_rejects_backtick_fence_and_scans_next_paragraph(self):
        for separator in ("\n", "\r\n", "\r"):
            with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                root = Path(directory)
                fixture = root / "inline.mdx"
                fixture.write_bytes(
                    (
                        f"```a`b```{separator}{separator}"
                        f"{{window.confirm(\"x\")}}{separator}"
                    ).encode("utf-8")
                )
                result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(
                    [item["pattern"] for item in json.loads(result.stdout)["findings"]],
                    ["P8"],
                )

    def test_mdx_invalid_backtick_info_does_not_hide_next_fence_paragraph(self):
        for prefix in ("", "> ", ">> "):
            for separator in ("\n", "\r\n", "\r"):
                with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                    root = Path(directory)
                    fixture = root / "invalid-info.mdx"
                    fixture.write_bytes(
                        (
                            f"{prefix}```bad`info{separator}"
                            f"{prefix}{{window.confirm(\"x\")}}{separator}"
                            f"{prefix}```{separator}"
                        ).encode("utf-8")
                    )
                    result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertEqual(
                        [item["pattern"] for item in json.loads(result.stdout)["findings"]],
                        ["P8"],
                    )

    def test_mdx_invalid_backtick_info_distinguishes_inline_and_block_boundaries(self):
        for prefix in ("", "> ", ">> "):
            for separator in ("\n", "\r\n", "\r"):
                with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                    root = Path(directory)
                    fixture = root / "invalid-info-boundary.mdx"
                    fixture.write_bytes(
                        (
                            f"{prefix}```<div className=\"outline-none\"/> "
                            f"{{window.confirm(\"inline\")}}```{separator}"
                            f"{prefix}```bad`info{separator}"
                            f"{prefix}{{window.confirm(\"same paragraph\")}} ```{separator}"
                            f"{prefix}```bad`info{separator}"
                            f"{prefix}{{window.confirm(\"block fence\")}}{separator}"
                            f"{prefix}```{separator}"
                        ).encode("utf-8")
                    )
                    result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                    self.assertEqual(result.returncode, 1, result.stderr)
                    findings = json.loads(result.stdout)["findings"]
                    self.assertEqual([item["pattern"] for item in findings], ["P8"])

    def test_mdx_invalid_backtick_info_does_not_cross_container_or_indent_boundaries(self):
        cases = (
            ("> ", "", "quoted-to-plain"),
            ("", "> ", "plain-to-quoted"),
            (">> ", "> ", "nested-to-quoted"),
        )
        for opener_prefix, closing_prefix, name in cases:
            for run in (3, 4):
                for separator in ("\n", "\r\n", "\r"):
                    with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                        root = Path(directory)
                        fixture = root / f"{name}-{run}.mdx"
                        delimiter = "`" * run
                        fixture.write_bytes(
                            (
                                f"{opener_prefix}{delimiter}bad`info{separator}"
                                f"{opener_prefix}{{window.confirm(\"outside\")}}{separator}"
                                f"{closing_prefix}{delimiter}{separator}"
                            ).encode("utf-8")
                        )
                        result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                        self.assertEqual(result.returncode, 1, result.stderr)
                        self.assertEqual(
                            [item["pattern"] for item in json.loads(result.stdout)["findings"]],
                            ["P8"],
                        )

        for indent in ("     ", "\t\t", " \t\t"):
            for run in (3, 4):
                for separator in ("\n", "\r\n", "\r"):
                    with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                        root = Path(directory)
                        fixture = root / "overindented-closing.mdx"
                        delimiter = "`" * run
                        fixture.write_bytes(
                            (
                                f"> {delimiter}bad`info{separator}"
                                f"> {{window.confirm(\"quoted\")}}{separator}"
                                f">{indent}{delimiter}{separator}"
                            ).encode("utf-8")
                        )
                        result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                        self.assertEqual(result.returncode, 1, result.stderr)
                        self.assertEqual([item["pattern"] for item in json.loads(result.stdout)["findings"]], ["P8"])

    def test_mdx_invalid_backtick_info_stops_before_an_intermediate_fence(self):
        for prefix in ("", "> ", ">> "):
            for run in (3, 4):
                for separator in ("\n", "\r\n", "\r"):
                    with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                        root = Path(directory)
                        fixture = root / "intermediate-fence.mdx"
                        delimiter = "`" * run
                        fixture.write_bytes(
                            (
                                f"{prefix}{delimiter}bad`info{separator}"
                                f"{prefix}<div className=\"outline-none\"/> "
                                f"{{window.confirm(\"outside\")}}{separator}"
                                f"{prefix}~~~js{separator}"
                                f"{prefix}text {delimiter}{separator}"
                                f"{prefix}~~~{separator}"
                            ).encode("utf-8")
                        )
                        result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                        self.assertEqual(result.returncode, 1, result.stderr)
                        self.assertEqual(
                            [item["pattern"] for item in json.loads(result.stdout)["findings"]],
                            ["P6", "P8"],
                        )

    def test_mdx_prose_triple_backtick_and_short_runs_keep_inline_context(self):
        for separator in ("\n", "\r\n", "\r"):
            with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                root = Path(directory)
                prose = root / "prose.mdx"
                prose.write_bytes(
                    (
                        f"Example ```literal{separator}"
                        f"{{window.confirm(\"outside\")}}{separator}"
                        f"```{separator}"
                    ).encode("utf-8")
                )
                short = root / "short-run.mdx"
                short.write_bytes(
                    (
                        f"```bad`info{separator}`{separator}"
                        f"{{window.confirm(\"quoted\")}}{separator}"
                        f"close ```{separator}"
                    ).encode("utf-8")
                )
                result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                self.assertEqual(result.returncode, 1, result.stderr)
                findings = json.loads(result.stdout)["findings"]
                self.assertEqual([item["file"] for item in findings], ["prose.mdx", "short-run.mdx"])
                self.assertEqual([item["pattern"] for item in findings], ["P8", "P8"])

    def test_mdx_inline_runs_stop_at_intermediate_block_fence(self):
        for prefix in ("", "> ", ">> "):
            for run in (1, 2, 3, 4):
                for fence in ("~~~js", "`" * max(3, run + 1) + "js"):
                    for separator in ("\n", "\r\n", "\r"):
                        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                            root = Path(directory)
                            fixture = root / "short-inline.mdx"
                            delimiter = "`" * run
                            fixture.write_bytes(
                                (
                                    f"{prefix}Example {delimiter}literal{separator}"
                                    f"{prefix}{{window.confirm(\"outside\")}}{separator}"
                                    f"{prefix}{fence}{separator}"
                                    f"{prefix}close {delimiter}{separator}"
                                    f"{prefix}{'~~~'}{separator}"
                                ).encode("utf-8")
                            )
                            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                            self.assertEqual(
                                result.returncode,
                                1,
                                f"{prefix=!r} {run=} {fence=!r} {separator=!r} {result.stderr}",
                            )
                            self.assertEqual(
                                [item["pattern"] for item in json.loads(result.stdout)["findings"]],
                                ["P8"],
                            )

    def test_mdx_inline_short_runs_keep_normal_closing_and_indent_boundaries(self):
        for run in (1, 2):
            with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                root = Path(directory)
                fixture = root / "short-inline.mdx"
                delimiter = "`" * run
                fixture.write_text(
                    f"Example {delimiter}literal\n"
                    f"{{window.confirm(\"hidden\")}}\n"
                    f"    ~~~js\n"
                    f"close {delimiter}\n"
                    f"    ~~~\n",
                    encoding="utf-8",
                )
                normal = root / "normal-inline.mdx"
                normal.write_text(
                    f"Example {delimiter}literal {delimiter}\n"
                    f"{{window.confirm(\"outside\")}}\n",
                    encoding="utf-8",
                )
                result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                self.assertEqual(result.returncode, 1, result.stderr)
                findings = json.loads(result.stdout)["findings"]
                self.assertEqual([item["file"] for item in findings], ["normal-inline.mdx", "short-inline.mdx"])
                self.assertEqual([item["pattern"] for item in findings], ["P8", "P8"])

    def test_mdx_inline_opener_preserves_same_line_patterns_before_fence(self):
        for prefix in ("", "> ", ">> "):
            for run in (1, 2):
                for separator in ("\n", "\r\n", "\r"):
                    with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                        root = Path(directory)
                        fixture = root / "same-line.mdx"
                        delimiter = "`" * run
                        fixture.write_bytes(
                            (
                                f"{prefix}Example {delimiter}literal "
                                f"<div className=\"outline-none\"/> "
                                f"{{window.confirm(\"same\")}}{separator}"
                                f"{prefix}~~~js{separator}"
                                f"{prefix}close {delimiter}{separator}"
                                f"{prefix}~~~{separator}"
                            ).encode("utf-8")
                        )
                        result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                        self.assertEqual(result.returncode, 1, result.stderr)
                        self.assertEqual(
                            [item["pattern"] for item in json.loads(result.stdout)["findings"]],
                            ["P6", "P8"],
                        )

    def test_mdx_unclosed_inline_span_stops_before_fence(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            before = root / "before-fence.mdx"
            before.write_text(
                "Example `literal\n"
                "{window.confirm(\"before\")}\n"
                "~~~js\n"
                "{window.confirm(\"inside\")}\n"
                "~~~\n",
                encoding="utf-8",
            )
            after = root / "after-fence.mdx"
            after.write_text(
                "Example `literal\n"
                "~~~js\n"
                "{window.confirm(\"inside\")}\n"
                "~~~\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
            self.assertEqual(result.returncode, 1, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual([item["file"] for item in findings], ["before-fence.mdx"])
            self.assertEqual([item["pattern"] for item in findings], ["P8"])

    def test_mdx_inline_fence_boundary_masks_comments_on_opener_and_unclosed_lines(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            opener_comment = root / "opener-comment.mdx"
            opener_comment.write_text(
                "Example `literal {/* window.confirm(\"opener\") */}\n"
                "~~~js\nclose `\n~~~\n",
                encoding="utf-8",
            )
            unclosed_comment = root / "unclosed-comment.mdx"
            unclosed_comment.write_text(
                "Example `literal\n"
                "{/* <div className=\"outline-none\"/> "
                "{window.confirm(\"unclosed\")} */}\n"
                "~~~js\ncode\n~~~\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_mdx_prose_url_does_not_start_javascript_line_comment(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "url.mdx"
            fixture.write_text(
                "Example `literal https://example.invalid {window.confirm(\"x\")}\n"
                "~~~js\nclose `\n~~~\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(
                [item["pattern"] for item in json.loads(result.stdout)["findings"]],
                ["P8"],
            )

    def test_mdx_prose_apostrophe_does_not_disable_fence_masking(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "apostrophe.mdx"
            fixture.write_text(
                "Example `don't\n"
                "~~~js\n{window.confirm(\"x\")}\nclose `\n~~~\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_mdx_prose_apostrophe_keeps_block_comment_masking(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "comment.mdx"
            fixture.write_text(
                "Example `literal don't {/* <div className=\"outline-none\"/> "
                "{window.confirm(\"x\")} */}\n"
                "~~~js\nclose `\n~~~\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_mdx_prose_boundaries_cover_containers_runs_and_line_endings(self):
        for prefix in ("", "> ", ">> "):
            for run in (1, 2):
                for separator in ("\n", "\r\n", "\r"):
                    with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                        root = Path(directory)
                        delimiter = "`" * run
                        url = root / "url.mdx"
                        url.write_bytes(
                            (
                                f"{prefix}Example {delimiter}literal https://example.invalid "
                                f"{{window.confirm(\"x\")}}{separator}"
                                f"{prefix}~~~js{separator}"
                                f"{prefix}close {delimiter}{separator}"
                                f"{prefix}~~~{separator}"
                            ).encode("utf-8")
                        )
                        apostrophe = root / "apostrophe.mdx"
                        apostrophe.write_bytes(
                            (
                                f"{prefix}Example {delimiter}don't{separator}"
                                f"{prefix}~~~js{separator}"
                                f"{prefix}{{window.confirm(\"x\")}}{separator}"
                                f"{prefix}close {delimiter}{separator}"
                                f"{prefix}~~~{separator}"
                            ).encode("utf-8")
                        )
                        result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                        self.assertEqual(result.returncode, 1, result.stderr)
                        findings = json.loads(result.stdout)["findings"]
                        self.assertEqual(
                            [(item["file"], item["pattern"]) for item in findings],
                            [("url.mdx", "P8")],
                        )

    def test_mdx_tilde_info_string_allows_backtick(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "tilde.mdx"
            fixture.write_text(
                "~~~a`b\n<div className=\"outline-none\"/>\n~~~\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_mdx_blockquote_fences_are_ignored_and_stop_at_container_boundary(self):
        for separator in ("\n", "\r\n", "\r"):
            with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                root = Path(directory)
                fixture = root / "blockquote.mdx"
                fixture.write_bytes(
                    (
                        f"> ~~~tsx{separator}"
                        f"> <div className=\"outline-none\"/>{separator}"
                        f"> {{window.confirm(\"quoted\")}}{separator}"
                        f"> ~~~{separator}{separator}"
                        f"{{window.confirm(\"outside\")}}{separator}"
                    ).encode("utf-8")
                )
                result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                self.assertEqual(result.returncode, 1, result.stderr)
                findings = json.loads(result.stdout)["findings"]
                self.assertEqual([item["pattern"] for item in findings], ["P8"])

    def test_mdx_blockquote_backtick_fence_masks_blank_quoted_line(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "blockquote.mdx"
            fixture.write_text(
                "> ```tsx\n>\n> <div className=\"outline-none\"/>\n> ```\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_mdx_blockquote_fence_tracks_nested_depth_and_post_marker_indent(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            nested = root / "nested.mdx"
            nested.write_text(
                ">> ~~~tsx\n>> <div className=\"outline-none\"/>\n>> ~~~\n"
                "> {window.confirm(\"outside\")}\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual([item["pattern"] for item in json.loads(result.stdout)["findings"]], ["P8"])

            nested.unlink()
            for indent, expected in (
                ("", ["P6"]),
                (" ", ["P6"]),
                ("   ", ["P6"]),
                ("    ", ["P6"]),
                ("\t", ["P6"]),
                (" \t", ["P6"]),
                ("     ", ["P6"]),
                ("\t\t", ["P6"]),
                (" \t\t", ["P6"]),
            ):
                fixture = root / "indent.mdx"
                fixture.write_bytes(
                    (
                        "> ~~~tsx\n"
                        f">{indent}~~~\n"
                        "> <div className=\"outline-none\"/>\n"
                        "> ~~~\n"
                    ).encode("utf-8")
                )
                result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                findings = json.loads(result.stdout)["findings"]
                self.assertEqual(result.returncode, 1 if expected else 0, result.stderr)
                self.assertEqual([item["pattern"] for item in findings], expected)

            fixture.write_text(
                ">    ~~~tsx\n> <div className=\"outline-none\"/>\n> ~~~\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"], [])

            fixture.write_text(
                ">     ~~~tsx\n> <div className=\"outline-none\"/>\n> ~~~\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"], [])

    def test_mdx_blockquote_fence_padding_keeps_p8_after_valid_closing(self):
        valid_padding = ("", " ", "   ", "    ", "\t", " \t", "     ", "\t\t", " \t\t")
        for marker in ("~~~", "```"):
            for padding in valid_padding:
                with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                    root = Path(directory)
                    fixture = root / "padding.mdx"
                    fixture.write_bytes(
                        (
                            f"> {marker}tsx\n> quoted\n>{padding}{marker}\n"
                            "> {window.confirm(\"after\")}\n"
                        ).encode("utf-8")
                    )
                    result = self.run_tool(root, "--root", root, "--fail-new", "--json")
                    self.assertEqual(result.returncode, 1, result.stderr)
                    findings = json.loads(result.stdout)["findings"]
                    self.assertEqual([item["pattern"] for item in findings], ["P8"])
    def test_mdx_blockquote_fence_keeps_indented_nested_marker_in_container(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "nested.mdx"
            fixture.write_text(
                ">> ~~~\n>> quoted\n>     > literal\n>> {window.confirm(\"outside\")}\n",
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--fail-new", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual(findings, [])

    def test_escaped_template_text_remains_scannable(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.tsx"
            fixture.write_text("const X = () => <div className={`\\${/* outline-none */}`} />;\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            findings = json.loads(result.stdout)["findings"]
            self.assertEqual({item["pattern"] for item in findings}, {"P6"})

    def test_baseline_and_added_lines(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            self.git(root, "init", "-q")
            fixture = root / "fixture.tsx"
            fixture.write_text("const old = 'outline-none';\n", encoding="utf-8")
            self.git(root, "add", "fixture.tsx")
            self.git(root, "-c", "user.name=테스트", "-c", "user.email=test@example.invalid", "commit", "-q", "-m", "base")
            fixture.write_text("const old = 'outline-none';\nconst added = 'outline-none';\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--base", "HEAD", "--json")
            self.assertEqual(result.returncode, 1)
            payload = json.loads(result.stdout)
            self.assertEqual([item["line"] for item in payload["findings"] if item["fail"]], [2])

    def test_front_insertion_cannot_consume_baseline_budget(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            self.git(root, "init", "-q")
            fixture = root / "fixture.tsx"
            fixture.write_text("const old = 'outline-none';\n", encoding="utf-8")
            self.git(root, "add", "fixture.tsx")
            self.git(root, "-c", "user.name=테스트", "-c", "user.email=test@example.invalid", "commit", "-q", "-m", "base")
            fixture.write_text("const added = 'outline-none';\nconst old = 'outline-none';\n", encoding="utf-8")
            baseline = root / "baseline.json"
            baseline.write_text(
                json.dumps(
                    {
                        "schema": "kor-travel-common.ux-baseline.v1",
                        "entries": [{"rule": "P6", "path": "fixture.tsx", "count": 1, "reason": "이관 전", "until": "2099-12-31", "task": "T-103"}],
                    }
                ),
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--baseline", baseline, "--base", "HEAD", "--json")
            self.assertEqual(result.returncode, 1)
            payload = json.loads(result.stdout)
            self.assertEqual([item["line"] for item in payload["findings"] if item["fail"]], [1])

    def test_baseline_schema_exempts_count_and_expiry_fails(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.tsx"
            fixture.write_text("const value = 'outline-none';\n", encoding="utf-8")
            baseline = root / "baseline.json"
            baseline.write_text(
                json.dumps(
                    {
                        "schema": "kor-travel-common.ux-baseline.v1",
                        "entries": [
                            {"rule": "P6", "path": "fixture.tsx", "count": 1, "reason": "이관 전", "until": "2099-12-31", "task": "T-103"}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            active = self.run_tool(root, "--root", root, "--baseline", baseline, "--fail-new", "--json")
            self.assertEqual(active.returncode, 0, active.stderr)
            baseline.write_text(baseline.read_text(encoding="utf-8").replace("2099-12-31", "2000-01-01"), encoding="utf-8")
            expired = self.run_tool(root, "--root", root, "--baseline", baseline, "--json")
            self.assertEqual(expired.returncode, 1)
            self.assertEqual(json.loads(expired.stdout)["status"], "EXEMPT_EXPIRED")

    def test_step_summary_is_markdown(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.tsx"
            fixture.write_text("const value = 'outline-none';\n", encoding="utf-8")
            summary = root / "summary.md"
            result = self.run_tool(root, "--root", root, "--step-summary", summary)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("ux_lint", summary.read_text(encoding="utf-8"))

    def test_excluded_paths_and_token_allowlist(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            (root / "src").mkdir()
            (root / "tests").mkdir()
            (root / "src" / "keep.tsx").write_text("const value = 'outline-none';\n", encoding="utf-8")
            (root / "src" / "ignored.test.tsx").write_text("const value = 'outline-none';\n", encoding="utf-8")
            (root / "src" / "generated.gen.ts").write_text("const value = 'outline-none';\n", encoding="utf-8")
            (root / "tests" / "ignored.tsx").write_text("const value = 'outline-none';\n", encoding="utf-8")
            token = root / "src" / "tokens.css"
            token.write_text(":root { --color: #fff; }\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--token-files", "src/tokens.css", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            files = {item["file"] for item in json.loads(result.stdout)["findings"]}
            self.assertEqual(files, {"src/keep.tsx"})

    def test_external_root_uses_its_own_git_repository(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory) / "frontend"
            root.mkdir()
            self.git(root, "init", "-q")
            fixture = root / "page.tsx"
            fixture.write_text("const value = 1;\n", encoding="utf-8")
            self.git(root, "add", "page.tsx")
            self.git(root, "-c", "user.name=테스트", "-c", "user.email=test@example.invalid", "commit", "-q", "-m", "base")
            fixture.write_text("const value = 'outline-none';\n", encoding="utf-8")
            result = self.run_tool(ROOT, "--root", root, "--base", "HEAD", "--json")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)["fail_count"], 1)

    def test_invalid_baseline_numbers_are_input_errors(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.tsx"
            fixture.write_text("const value = 'outline-none';\n", encoding="utf-8")
            baseline = root / "baseline.json"
            baseline.write_text(
                json.dumps(
                    {
                        "schema": "kor-travel-common.ux-baseline.v1",
                        "entries": [{"rule": "P6", "path": "fixture.tsx", "count": 1e309, "reason": "이관 전", "until": "2099-12-31", "task": "T-103"}],
                    }
                ),
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--baseline", baseline, "--json")
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)

    def test_huge_integer_baseline_is_input_error_without_traceback(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.tsx"
            fixture.write_text("const value = 'outline-none';\n", encoding="utf-8")
            baseline = root / "baseline.json"
            baseline.write_text(
                '{"schema":"kor-travel-common.ux-baseline.v1","entries":[{"rule":"P6","path":"fixture.tsx","count":'
                + "9" * 5000
                + ',"reason":"이관 전","until":"2099-12-31","task":"T-103"}]}',
                encoding="utf-8",
            )
            result = self.run_tool(root, "--root", root, "--baseline", baseline, "--json")
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)

    def test_deep_json_baseline_is_input_error_without_traceback(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.tsx"
            fixture.write_text("const value = 1;\n", encoding="utf-8")
            baseline = root / "deep.json"
            baseline.write_text("[" * 2000 + "0" + "]" * 2000, encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--baseline", baseline, "--json")
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)

    def test_invalid_option_value_is_generic(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / "fixture.tsx"
            fixture.write_text("const value = 1;\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--json=REVIEW_INPUT_MARKER")
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("REVIEW_INPUT_MARKER", result.stderr)

    def test_nul_in_comment_is_an_input_error(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            (root / "fixture.tsx").write_bytes(b'// \x00\nconst cls = "text-[13px]";\n')
            result = self.run_tool(root, "--root", root, "--base", "HEAD", "--json")
            self.assertEqual(result.returncode, 2)
            self.assertIn("NUL", result.stderr)
            self.assertNotIn("text-[13px]", result.stderr + result.stdout)

    def test_binary_attribute_cannot_hide_added_line(self):
        from tools import ux_lint

        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            attrs = root / ".gitattributes"
            attrs.write_text("*.tsx -diff\n", encoding="utf-8")
            (root / "before.tsx").write_bytes(b"// base\n")
            fixture = root / "after.tsx"
            fixture.write_bytes(b'// base\nconst cls = "text-[13px]";\n')

            def compare(cwd, args):
                # 임시 저장소나 커밋 없이 같은 Git 옵션으로 두 파일을 비교한다.
                index = args.index("diff") + 1
                command = ["git", "-c", f"core.attributesFile={attrs}", *args[:index], "--no-index",
                           *args[index:-3], "--", "before.tsx", fixture.name]
                result = subprocess.run(command, cwd=cwd, capture_output=True, check=False)
                self.assertEqual(result.returncode, 1)
                return result.stdout.decode("utf-8")

            with patch.object(ux_lint, "_is_tracked", return_value=True), \
                    patch.object(ux_lint, "_git_output", side_effect=compare):
                added = ux_lint.added_lines(root, "HEAD", {fixture.name: fixture})
            self.assertEqual(added[fixture.name], {2})

    def test_diff_added_line_starting_with_triple_plus_is_checked(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            self.git(root, "init", "-q")
            fixture = root / "fixture.tsx"
            fixture.write_text("const value = 1;\n", encoding="utf-8")
            self.git(root, "add", "fixture.tsx")
            self.git(root, "-c", "user.name=테스트", "-c", "user.email=test@example.invalid", "commit", "-q", "-m", "base")
            fixture.write_text("const value = 1;\n+++counter; window.confirm('확인');\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--base", "HEAD", "--json")
            self.assertEqual(result.returncode, 1, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["fail_count"], 1)
            self.assertEqual(payload["findings"][0]["line"], 2)

    def test_diff_added_lines_keep_unicode_line_separators_inside_source_rows(self):
        for separator in ("\r", "\u2028", "\u2029"):
            with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
                root = Path(directory)
                self.git(root, "init", "-q")
                fixture = root / "fixture.ts"
                fixture.write_bytes("const text = 'base';\nconst safe = 1;\n".encode("utf-8"))
                self.git(root, "add", "fixture.ts")
                self.git(root, "-c", "user.name=테스트", "-c", "user.email=test@example.invalid", "commit", "-q", "-m", "base")
                fixture.write_bytes(f'const text = "a{separator}@@ -0,0 +99,1 @@";\nwindow.confirm("확인");\n'.encode("utf-8"))

                result = self.run_tool(root, "--root", root, "--base", "HEAD", "--fail-new", "--json")
                self.assertEqual(result.returncode, 1, result.stderr)
                payload = json.loads(result.stdout)
                self.assertEqual(payload["fail_count"], 1)
                self.assertEqual(payload["findings"][0]["line"], 2)
                self.assertTrue(payload["findings"][0]["added"])

    def test_base_option_like_ref_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            self.git(root, "init", "-q")
            fixture = root / "fixture.tsx"
            fixture.write_text("const value = 'outline-none';\n", encoding="utf-8")
            result = self.run_tool(root, "--root", root, "--base=--name-only", "--json")
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)

    def test_secret_like_path_is_redacted_in_outputs(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / ("ghp_" + "Z" * 36 + ".tsx")
            fixture.write_text("const value = 'outline-none';\n", encoding="utf-8")
            summary = root / "summary.md"
            result = self.run_tool(root, "--root", root, "--fail-new", "--step-summary", summary, "--json")
            self.assertEqual(result.returncode, 1)
            raw = result.stdout + summary.read_text(encoding="utf-8")
            self.assertNotIn(fixture.name, raw)
            self.assertIn("<redacted>", raw)

    def test_private_address_like_path_is_redacted_in_outputs(self):
        with tempfile.TemporaryDirectory(prefix="kt-ux-") as directory:
            root = Path(directory)
            fixture = root / ("10" + ".23.45.67.tsx")
            fixture.write_text("const value = 'outline-none';\n", encoding="utf-8")
            summary = root / "summary.md"
            result = self.run_tool(root, "--root", root, "--fail-new", "--step-summary", summary, "--json")
            self.assertEqual(result.returncode, 1)
            raw = result.stdout + summary.read_text(encoding="utf-8")
            self.assertNotIn(fixture.name, raw)
            self.assertIn("<redacted>", raw)

    @staticmethod
    def git(root: Path, *args: str) -> None:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stderr)


if __name__ == "__main__":
    unittest.main()
