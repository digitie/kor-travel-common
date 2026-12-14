# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""OpenAPI 출력 형식과 읽기 전용 검사 회귀 시험."""

from pathlib import Path

import pytest

from kortravelcommon.openapi import check_openapi, openapi_cli, render_openapi

SCHEMA = {"paths": {}, "info": {"title": "한글", "description": "설명"}}
SORTED = '{\n  "info": {\n    "description": "설명",\n    "title": "한글"\n  },\n  "paths": {}\n}'


def test_render_preserves_format_variants() -> None:
    assert render_openapi(SCHEMA) == SORTED + "\n"
    assert render_openapi(SCHEMA, trailing_newline=False) == SORTED
    assert render_openapi(SCHEMA, sort_keys=False) == (
        '{\n  "paths": {},\n  "info": {\n    "title": "한글",\n    "description": "설명"\n  }\n}\n'
    )


def test_cli_relative_output_and_read_only_checks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    default = tmp_path / "openapi.json"
    output = tmp_path / "nested/spec.json"

    def run(*args: str) -> int:
        return openapi_cli(lambda: SCHEMA, default, ["--output", "nested/spec.json", *args])

    assert run("--check") == 1
    assert not output.parent.exists()
    assert capsys.readouterr().err == f"OpenAPI file is missing: {output}\n"
    assert run() == 0
    assert capsys.readouterr().out == f"wrote {output}\n"
    assert output.read_bytes() == (SORTED + "\n").encode()
    assert not default.exists()
    assert run("--check") == 0
    assert capsys.readouterr() == ("", "")
    output.write_bytes(SORTED.encode())
    assert run("--check") == 1
    assert capsys.readouterr().err == (
        f"OpenAPI file is stale: {output}\nRun: python scripts/export_openapi.py\n"
    )
    assert output.read_bytes() == SORTED.encode()


def test_check_ignores_only_outer_whitespace_when_requested(tmp_path: Path) -> None:
    output = tmp_path / "openapi.json"
    output.write_text(" \t" + SORTED + "\n", encoding="utf-8")
    assert check_openapi(output, lambda: SORTED, ignore_outer_whitespace=True) == 0
    output.write_text(SORTED.replace("  ", " "), encoding="utf-8")
    assert check_openapi(output, lambda: SORTED, ignore_outer_whitespace=True) == 1


def test_missing_output_skips_render(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    def unexpected() -> str:
        pytest.fail("파일이 없으면 앱을 불러오지 않아야 한다")

    assert check_openapi(tmp_path / "absent", unexpected, missing_message="누락") == 1
    assert capsys.readouterr().err == "누락\n"
