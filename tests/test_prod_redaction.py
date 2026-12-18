# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""주소 guard의 대역·예약 호스트·조사 파일 검사를 검증한다."""

import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import unittest
from test_scan_secrets import RepositoryCase, ROOT, archive_bytes, wasm_bytes, fixture_policy


SCRIPT = ROOT / "tools/check_prod_redaction.py"


class ProdRedactionTests(RepositoryCase):
    def test_private_ranges_and_internal_hosts(self):
        values = ["10." + "2.3.4", "172." + "16.2.3", "172." + "31.2.3",
                  "192." + "168.1.2", "fd" + "12::1", "fe" + "80::1",
                  "database." + "internal", "service." + "corp"]
        for value in values:
            with self.subTest(value_type=value[:2]):
                self.write("docs/survey/sample.md", "연결: " + value + ". 다음 문장")
                result = self.run_scan(script=SCRIPT)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertNotIn(value, result.stdout + result.stderr)

    def test_reserved_names_public_ranges_and_filenames(self):
        values = ["172." + "15.1.2", "172." + "32.1.2", "192." + "169.1.2",
                  "203." + "0.113.1", "127." + "0.0.1", "host.docker.internal",
                  "gateway.docker.internal", ".env.local", "notes.local.md",
                  "prod-guide.md", "<prod-host>", "192.168.*"]
        self.write("sample.txt", "\n".join(values))
        self.assertEqual(self.run_scan(script=SCRIPT).returncode, 0)

    def test_project_domain_shape_and_dynamic_dns(self):
        for value in ("weather-api." + "node.example.net", "demo." + "duckdns.org"):
            self.write("sample.txt", "https://" + value)
            self.assertEqual(self.run_scan(script=SCRIPT).returncode, 1)

    def test_staged_redaction_cannot_hide_previous_index_value(self):
        self.write("sample.txt", "192." + "168.1.2")
        self.git("add", "sample.txt")
        self.write("sample.txt", "<prod-address>")
        self.assertEqual(self.run_scan("--staged", script=SCRIPT).returncode, 1)
        self.assertEqual(self.run_scan("--all", script=SCRIPT).returncode, 0)

    def test_scope_limits_the_selected_files(self):
        self.write("docs/safe.md", "공개 문서")
        self.write("private/sample.txt", "192." + "168.1.2")
        scoped = self.run_scan("--all", "--scope", "docs/", script=SCRIPT)
        self.assertEqual(scoped.returncode, 0, scoped.stdout)
        outside = self.run_scan("--all", "--scope", "private", script=SCRIPT)
        self.assertEqual(outside.returncode, 1, outside.stdout)

    def test_nested_checkout_is_not_caller_input(self):
        self.git("init", "-q", "nested-checkout")
        self.write("nested-checkout/private.txt", "192." + "168.1.2")
        self.assertEqual(self.run_scan("--all", script=SCRIPT).returncode, 0)

    def test_sensitive_filename_and_parent_never_print(self):
        marker = "192." + "168.1.2"
        for name in (marker + ".txt", marker + "/sample.txt"):
            path = self.write(name, "안전한 본문")
            for content in ("안전한 본문", marker):
                path.write_text(content, encoding="utf-8")
                result = self.run_scan(script=SCRIPT)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(marker, result.stdout + result.stderr)
            path.unlink()


class ArchiveProdRedactionTests(RepositoryCase):
    def test_compressed_text_and_native_ascii_addresses_are_detected_privately(self):
        address = "192." + "168.7.9"
        for name, content in (("source.txt", ("연결 " + address).encode()),
                              ("engine.wasm", wasm_bytes(b"\0" + address.encode() + b"\0"))):
            nested = archive_bytes([(name, content)])
            self.write("vendor/lib.tgz", archive_bytes([("package/source.tar.gz", nested)]))
            result = self.run_scan("--all", script=SCRIPT)
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertNotIn(address, result.stdout + result.stderr)
            self.assertIn("PRIVATE-IPV4", result.stdout)
            if name.endswith(".wasm"):
                self.assertIn('"byte":', result.stdout)

    def test_production_member_name_is_never_disclosed(self):
        marker = "192." + "168.7.9"
        self.write("vendor/lib.tgz", archive_bytes([("package/" + marker + "/file.txt", "safe")]))
        result = self.run_scan(script=SCRIPT)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(marker, result.stdout + result.stderr)

    def test_invalid_archive_does_not_disclose_native_string_or_traceback(self):
        marker = "192." + "168.7.9"
        self.write("vendor/lib.tgz", b"\x1f\x8b" + marker.encode())
        result = self.run_scan(script=SCRIPT)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(marker, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_plain_unknown_binary_remains_failure(self):
        self.write("unknown.data", b"\xff\xfe")
        self.assertEqual(self.run_scan(script=SCRIPT).returncode, 2)


class ArchiveBinaryAllowlistTests(RepositoryCase):
    def configure(self, body):
        self.write("vendor/lib.tgz", archive_bytes([("engine.wasm", body)]))
        record = {"path": "vendor/lib.tgz!/engine.wasm", "rules": ["INTERNAL-HOST"],
                  "sha256": hashlib.sha256(body).hexdigest(), "reason": "공개 compiler 상수의 고정 bytes"}
        self.write(".prod-redaction-patterns", fixture_policy(".prod-redaction-patterns") + "\n[[allowlist]]\n" +
                   "\n".join(key + "=" + json.dumps(value, ensure_ascii=False) for key, value in record.items()) + "\n")

    def test_binary_digest_bound_exception_is_rule_specific(self):
        host = "compiler." + "local"
        body = wasm_bytes(b"\0" + host.encode() + b"\0")
        self.configure(body)
        self.assertEqual(self.run_scan(script=SCRIPT).returncode, 0)
        address = "192." + "168.7.9"
        body = wasm_bytes(b"\0" + host.encode() + b"\0" + address.encode() + b"\0")
        self.configure(body)
        result = self.run_scan(script=SCRIPT)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("PRIVATE-IPV4", result.stdout)
        self.assertNotIn(host, result.stdout + result.stderr)
        self.assertNotIn(address, result.stdout + result.stderr)

    def test_binary_change_and_same_rule_archive_metadata_are_not_exempt(self):
        host = "compiler." + "local"
        body = wasm_bytes(b"\0" + host.encode() + b"\0")
        self.configure(body)
        self.write("vendor/lib.tgz", archive_bytes([("engine.wasm", wasm_bytes(b"changed"))]))
        self.assertEqual(self.run_scan(script=SCRIPT).returncode, 2)
        info = tarfile.TarInfo("engine.wasm")
        extra = "metadata." + "local"
        info.pax_headers = {"comment": extra}
        self.write("vendor/lib.tgz", archive_bytes([(info, body)]))
        result = self.run_scan(script=SCRIPT)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertNotIn(extra, result.stdout + result.stderr)


WORKFLOW = ROOT / ".github/workflows/redaction-check.yml"


def workflow_step(name):
    """재사용 workflow의 `run:` 본문을 그대로 꺼낸다(검사기를 따로 부르지 않는다)."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == f"- name: {name}")
    run = next(i for i in range(start, len(lines)) if lines[i].strip() == "run: |")
    indent = len(lines[run]) - len(lines[run].lstrip()) + 2
    body = []
    for line in lines[run + 1:]:
        if line.strip() and len(line) - len(line.lstrip()) < indent:
            break
        body.append(line[indent:])
    return "\n".join(body) + "\n"


@unittest.skipUnless(shutil.which("bash") and os.name == "posix", "bash(POSIX) 필요")
class ChangedOnlyWorkflowTests(RepositoryCase):
    """`changed-only: true`의 merge-base 비교 경로(정책 그대로면 `--base`, 바뀌면 전체)."""

    def run_step(self, base, scope="."):
        link = self.root / ".kor-travel-common"
        if not link.is_symlink():
            os.symlink(ROOT, link)
            self.addCleanup(link.unlink)
        summary = self.root.parent / f"{self.root.name}-summary.md"
        self.addCleanup(lambda: summary.unlink(missing_ok=True))
        env = dict(os.environ, PATTERNS=".prod-redaction-patterns", SCOPE=scope,
                   CHANGED_ONLY="true", BASE_SHA=base, GITHUB_WORKSPACE=str(self.root),
                   GITHUB_STEP_SUMMARY=str(summary))
        result = subprocess.run(["bash", "-c", workflow_step("운영 정보 검사")], cwd=self.root,
                                env=env, capture_output=True, text=True, encoding="utf-8")
        return result, summary.read_text(encoding="utf-8") if summary.exists() else ""

    def test_changed_file_leak_fails(self):
        base = self.git("rev-parse", "HEAD")
        self.write("docs/new.md", "연결 192." + "168.1.2")
        self.git("add", "docs/new.md")
        self.commit()
        result, _ = self.run_step(base)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_old_leak_outside_diff_is_not_rescanned_unless_policy_changes(self):
        self.write("old.txt", "연결 192." + "168.1.2")
        self.git("add", "old.txt")
        base = self.commit()
        self.write("docs/clean.md", "공개 문서")
        self.git("add", "docs/clean.md")
        self.commit()
        result, _ = self.run_step(base)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        # 정책 파일이 바뀌면 기존 파일도 새 규칙으로 다시 본다(전체 검사).
        policy = self.root / ".prod-redaction-patterns"
        policy.write_text(policy.read_text(encoding="utf-8") + "\n", encoding="utf-8", newline="\n")
        self.git("add", ".prod-redaction-patterns")
        self.commit()
        result, _ = self.run_step(base)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_no_changed_file_in_scope_passes_with_summary(self):
        base = self.git("rev-parse", "HEAD")
        self.write("other/clean.md", "공개 문서")
        self.git("add", "other/clean.md")
        self.commit()
        (self.root / "docs").mkdir(exist_ok=True)
        result, summary = self.run_step(base, scope="docs")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("검사할 것이 없다", summary)
