# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""소비자 저장소에서 실행하는 문서·의존성·화면 검사. 경로와 색상 이름만 호출자가 정한다."""

from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys
import tomllib

COMMON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(COMMON / "tools"))
import _scan
import check_versions as cv
import consumer_docs
import kt_contrast as kt
import ux_lint


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate key")
    return result


def dependencies(root, common, repo_name, app, expected):
    if not expected or len(set(expected)) != len(expected):
        raise ValueError("missing or duplicate scope")
    registry = cv.Registry.load(common / 'versions.json')
    path = root / 'kor-travel-common.lock.json'
    if path.is_symlink():
        raise SystemExit('Manifest must be a regular file')
    data = json.loads(path.read_bytes(), object_pairs_hook=unique)
    if data['exceptions'] or data['openapi']['exceptions']:
        raise SystemExit('Review adoption exceptions separately')
    if data['repo'] != repo_name or data['app'] != app:
        raise SystemExit('Unexpected consumer')
    if [(e['kind'], e['path'], e['scope']) for e in data['lockfiles']] != expected:
        raise SystemExit('Review changes to dependency coverage')
    repo, scopes = cv.scopes_from_manifest(path, root=root, strict=True, registry_path=registry.path)
    metadata = common / 'packages/py/kor-travel-common/pyproject.toml'
    if data['python']['version'] != tomllib.loads(metadata.read_text())['project']['version']:
        raise SystemExit('Common Python version mismatch')

    # 의존성 선언 범위만 검사한다. 워크플로 검사는 check_versions CLI의 별도 범위다.
    dependencies = [s for s in scopes if s.kind in ('npm', 'python')]
    for scope, (kind, filename, label) in zip(dependencies, expected, strict=True):
        lock = root / filename
        if not lock.is_file() or lock.resolve() != lock or not scope.manifest:
            raise SystemExit('Missing or linked dependency input')
        if kind == 'npm' and scope.manifest != lock.parent / scope.workspace / 'package.json':
            raise SystemExit('Unexpected npm declaration path')
        if kind == 'uv' and scope.manifest != lock.parent / 'pyproject.toml':
            raise SystemExit('Unexpected uv declaration path')
        if kind == 'npm':
            packages = json.loads(lock.read_bytes())['packages']
            if scope.workspace not in packages:
                raise SystemExit('Missing workspace in npm lock')
            runtime = packages[scope.workspace].get('dependencies', {})
            for key in ('ui', 'tokens'):
                if scope.manifest.parent == root / data['app'] or '@kor-travel/' + key in runtime:
                    _, entry = cv.npm_entry(packages, scope.workspace, '@kor-travel/' + key)
                    if not entry.get('version') or entry['version'] != data[key]['version']:
                        raise SystemExit('Common npm version mismatch')
        checker = cv.Checker(registry, repo, date.today())
        checker.run([scope])
        results = checker.findings
        print(filename, label, cv.summarize(results))
        if not any(f.verdict == 'OK' for f in results):
            raise SystemExit('No verified dependency in scope')
        if any(f.verdict in cv.HARD for f in results):
            print('::warning::Common dependency policy conflict in ' + filename)
        if any(f.verdict in ('FLOATING_REF', 'EXEMPT_EXPIRED') for f in results):
            raise SystemExit('Unapproved dependency reference')
        mode = 'fail' if kind == 'npm' else registry.enforce(repo)
        if cv.exit_code(mode, results):
            raise SystemExit('Dependency policy failed')

def local(root: Path, name: str) -> Path:
    path = root / name
    if not name or Path(name).is_absolute() or path.resolve(strict=True) != path or path == root:
        raise ValueError("expected relative path without symlinks")
    return path


def contrast(css: str, keys: list[str], profile: str) -> None:
    """앱이 지정한 명시 색상만 대조한다. 브라우저의 전체 cascade 검사는 별도다."""
    names = ("text-primary", "text-secondary", "surface-page")
    if len(set(keys)) != 3 or not all(re.fullmatch(r"[a-z][a-z0-9-]*", key) for key in keys):
        raise ValueError("expected three different color names")
    pairs = [p for p in kt.PAIRS if p.foreground in names[:2] and p.background == names[2]]
    if len(pairs) != 2 or profile not in ("light", "both", "theme"):
        raise ValueError("unknown contrast contract")
    selector = r"@theme" if profile == "theme" else r":root|\.dark"
    blocks = re.findall(
        r"(?m)^\s*(?:(@media\s*\(prefers-color-scheme:\s*dark\)\s*\{)\s*)?("
        + selector + r")\s*\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    )
    palettes = {}
    for media, selected, block in blocks:
        mode = "dark" if media or selected == ".dark" else "light"
        for declaration in block.split(";"):
            key, _, value = declaration.strip().partition(":")
            for alias, name in zip(keys, names, strict=True):
                if key.strip() != "--" + alias:
                    continue
                palette = palettes.setdefault(mode, {})
                property_name = "--kt-" + name
                if property_name in palette:
                    raise ValueError("duplicate foreground or background")
                palette[property_name] = value.strip()
    if set(palettes) != ({"light", "dark"} if profile == "both" else {"light"}):
        raise ValueError("unexpected theme coverage")
    for mode, palette in palettes.items():
        for result in kt.inspect(palette, pairs):
            print(mode, result["pair"], round(result["measured"], 3))
            if not result["pass"]:
                raise ValueError("insufficient contrast")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--app", required=True)
    parser.add_argument("--lock", action="append", nargs=3, required=True)
    parser.add_argument("--palette", action="append", nargs=5, required=True)
    parser.add_argument("--ux", action="append", required=True)
    args = parser.parse_args()
    root = Path.cwd()
    base = _scan.git(root, "merge-base", _scan.commit(root, args.base), "HEAD").decode().strip()
    consumer_docs.check(COMMON, base)
    dependencies(root, COMMON, args.repo, args.app, [tuple(row) for row in args.lock])
    for path, mode, *names in args.palette:
        contrast(local(root, path).read_text(encoding="utf-8"), names, mode)
    for ui in args.ux:
        if not local(root, ui).is_dir() or ux_lint.main(["--root", ui, "--base", base]):
            return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, TypeError, RuntimeError) as exc:
        sys.exit("Common adoption input rejected (" + type(exc).__name__ + ")")
