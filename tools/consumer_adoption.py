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


def verify_packages(packages, workspace, declared, required, versions, manifest):
    """선언, workspace lock, 상위로 해석된 설치본과 고정 Common을 대조한다."""
    runtime = packages[workspace].get("dependencies", {})
    for key in ("tokens", "ui", "toast"):
        name = "@kor-travel/" + key
        if key not in required and name not in runtime and name not in declared:
            continue
        spec = declared.get(name)
        version = versions[name]
        if not isinstance(spec, str) or not spec or runtime.get(name) != spec:
            raise ValueError("direct dependency missing or inconsistent")
        _, entry = cv.npm_entry(packages, workspace, name)
        if not version or entry.get("version") != version or entry.get("link"):
            raise ValueError("Common installation does not match the pinned release")
        if key != "toast" and manifest[key]["version"] != version:
            raise ValueError("Common manifest version mismatch")
        if spec != version and not (
            spec.startswith("file:") and Path(spec[5:]).name == f"kor-travel-{key}-{version}.tgz"
        ):
            raise ValueError("unexpected Common dependency reference")


def dependencies(root, common, repo_name, app, expected, tokens_only=(), tools_only=()):
    if not expected or len(set(expected)) != len(expected):
        raise ValueError("missing or duplicate scope")
    registry = cv.Registry.load(common / 'versions.json')
    path = root / 'kor-travel-common.lock.json'
    if path.is_symlink():
        raise SystemExit('Manifest must be a regular file')
    data = json.loads(path.read_bytes(), object_pairs_hook=unique)
    # OpenAPI 예외의 정본은 common의 레지스트리다. 매니페스트에는 옮겨 적지 않는다.
    if data['openapi']['exceptions']:
        raise SystemExit('OpenAPI exceptions belong in the common registry')
    if data['exceptions']:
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
    versions = json.loads((common / "frontend-dependencies.json").read_bytes())["versions"]
    profiles = {name: ("tokens",) for name in tokens_only}
    profiles.update({name: () for name in tools_only})
    if len(profiles) != len(tokens_only) + len(tools_only) or app in profiles:
        raise ValueError("duplicate or invalid dependency profile")
    seen_main = False
    for scope, (kind, filename, label) in zip(dependencies, expected, strict=True):
        lock = root / filename
        if not lock.is_file() or lock.resolve() != lock or not scope.manifest:
            raise SystemExit('Missing or linked dependency input')
        if kind == 'npm' and scope.manifest != lock.parent / scope.workspace / 'package.json':
            raise SystemExit('Unexpected npm declaration path')
        if kind == 'uv' and scope.manifest != lock.parent / 'pyproject.toml':
            raise SystemExit('Unexpected uv declaration path')
        if kind == 'npm':
            if scope.manifest.resolve() != scope.manifest:
                raise ValueError("linked package manifest")
            directory = scope.manifest.parent.relative_to(root).as_posix()
            seen_main |= directory == app
            required = profiles.pop(directory, ("tokens", "ui"))
            declared = json.loads(scope.manifest.read_bytes(), object_pairs_hook=unique)
            packages = json.loads(lock.read_bytes(), object_pairs_hook=unique)["packages"]
            verify_packages(packages, scope.workspace, declared.get("dependencies", {}),
                            required, versions, data)
        checker = cv.Checker(registry, repo, date.today())
        checker.run([scope])
        results = checker.findings
        mode = 'fail' if kind == 'npm' else registry.enforce(repo)
        print(filename, label, 'mode=' + mode, cv.summarize(results))
        if not any(f.verdict == 'OK' for f in results):
            raise SystemExit('No verified dependency in scope')
        if any(f.verdict in cv.HARD for f in results):
            print('::warning::Common dependency policy conflict in ' + filename)
        if any(f.verdict in ('FLOATING_REF', 'EXEMPT_EXPIRED') for f in results):
            raise SystemExit('Unapproved dependency reference')
        if cv.exit_code(mode, results):
            raise SystemExit('Dependency policy failed')

    if profiles or not seen_main:
        raise ValueError("missing workspace for declared profile")


def checked_path(root: Path, name: str) -> Path:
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


def token_files(root: Path, declared: list[str], palettes: list[str], uis: list[str]) -> dict[str, list[str]]:
    """앱이 색 정의 파일이라고 따로 선언한 파일을 UI 폴더별로 나눈다. 대비를 함께 확인하는 파일만 받는다."""
    result: dict[str, list[str]] = {ui: [] for ui in uis}
    for name in declared:
        path = checked_path(root, name)
        owners = [ui for ui in uis if path.is_relative_to(checked_path(root, ui))]
        if name not in palettes or not path.is_file() or "," in name or not owners:
            raise ValueError("token file must be a palette inside a UX folder")
        for ui in owners:
            relative = path.relative_to(root / ui).as_posix()
            if relative != relative.strip():  # ux_lint가 공백을 떼고 읽어 다른 파일이 풀린다.
                raise ValueError("token file name must not start or end with a space")
            result[ui].append(relative)
    return result


def external_folders(root: Path, declared: list[str], uis: list[str]) -> dict[str, list[str]]:
    """받아 온 외부 코드 폴더를 UI 폴더별로 나눈다. 앱의 UI 폴더를 통째로 뺄 수는 없다."""
    result: dict[str, list[str]] = {ui: [] for ui in uis}
    for name in declared:
        path = checked_path(root, name)
        folders = {ui: checked_path(root, ui) for ui in uis}
        owners = [ui for ui, folder in folders.items() if path.is_relative_to(folder)]
        if not path.is_dir() or "," in name or name != name.strip() or not owners or any(
            folder.is_relative_to(path) for folder in folders.values()
        ):
            raise ValueError("external folder must be a directory below a UX folder")
        for ui in owners:
            result[ui].append(path.relative_to(folders[ui]).as_posix())
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--app", required=True)
    parser.add_argument("--lock", action="append", nargs=3, required=True)
    parser.add_argument("--tokens-only", action="append", default=[])
    parser.add_argument("--tools-only", action="append", default=[])
    parser.add_argument("--palette", action="append", nargs=5, required=True)
    parser.add_argument("--ux", action="append", required=True)
    parser.add_argument("--token-file", action="append", default=[], help="새 raw 색상을 적을 수 있는 색 정의 파일(--palette 가운데)")
    parser.add_argument("--external", action="append", default=[], help="받아 온 외부 코드 폴더(--ux 폴더 안). UX 위반을 따로 세고 막지 않는다")
    args = parser.parse_args()
    root = Path.cwd()
    base = _scan.git(root, "merge-base", _scan.commit(root, args.base), "HEAD").decode().strip()
    consumer_docs.check(COMMON, base)
    dependencies(root, COMMON, args.repo, args.app, [tuple(row) for row in args.lock], args.tokens_only, args.tools_only)
    for path, mode, *names in args.palette:
        contrast(checked_path(root, path).read_text(encoding="utf-8"), names, mode)
    allowed = token_files(root, args.token_file, [row[0] for row in args.palette], args.ux)
    outside = external_folders(root, args.external, args.ux)
    for ui in args.ux:
        options = ["--token-files", ",".join(allowed[ui])] if allowed[ui] else []
        options += ["--external-dirs", ",".join(outside[ui])] if outside[ui] else []
        if not checked_path(root, ui).is_dir() or ux_lint.main(["--root", ui, "--base", base, *options]):
            return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, TypeError, RuntimeError) as exc:
        sys.exit("Common adoption input rejected (" + type(exc).__name__ + ")")
