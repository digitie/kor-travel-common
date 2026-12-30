# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""공통 UX 금지 패턴을 보고하고 신규 위반을 검사한다. MDX 문법은 고정 Node 파서를 사용한다."""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Collection, Mapping, Sequence


TARGET_EXTENSIONS = {".tsx", ".ts", ".css", ".mdx"}
SKIP_DIRECTORIES = {".git", "node_modules", ".next", "dist", "build", "coverage", "__pycache__", "e2e", "tests", "vendor"}
_MDX_LINE_TERMINATORS = frozenset("\r\n\u2028\u2029")


class UxLintError(ValueError):
    """입력·git diff·baseline이 잘못된 경우의 오류."""


class _UxArgumentParser(argparse.ArgumentParser):
    """argparse가 입력 원문을 오류 채널에 되풀이하지 않게 한다."""

    def error(self, message: str) -> None:
        raise UxLintError("명령 인자가 잘못되었습니다")


PATTERNS: tuple[tuple[str, str, str], ...] = (
    (
        "P1",
        "transition-all/colors 또는 bare transition",
        r"(?<![\w-])transition(?:-all|-colors)?(?=$|[\s\"'`])",  # 글자로 쓴 transition은 _is_prose가 뺀다
    ),
    ("P2", "임의 px 텍스트 크기", r"\btext-\[[0-9]+(?:\.[0-9]+)?px\]"),
    ("P3", "큰 radius 또는 임의 radius", r"\brounded(?:-[a-z]{1,2})?-(?:2xl|3xl|4xl|\[(?!calc\(var\(--(?:kt-)?radius-(?![\w-]*[234]xl)[\w-]+\)-\d+(?:\.\d+)?px\)\]))"),
    (
        "P4a",
        "유틸리티 안 raw 색상",
        r"\b(?:bg|text|border|outline|ring|fill|stroke|from|to|via)-\[(?:#|oklch\(|rgba?\(|hsla?\()",
    ),
    (
        "P4b",
        "토큰 파일 밖 raw 색상",
        r"(?<![\w-])#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b|\b(?:oklch|rgba?|hsla?)\s*\(",
    ),
    (
        "P5",
        "팔레트 alpha 유틸리티",
        r"\b(?:bg|text|border|ring|outline|fill|stroke|from|to|via|shadow)-[a-z][a-z0-9-]*/[0-9]{1,3}\b",
    ),
    ("P6", "outline-none", r"\boutline-none\b"),
    ("P7", "aria-disabled/busy opacity", r"\baria-(?:disabled|busy):opacity-"),
    ("P8", "window.confirm 또는 bare confirm", r"\bwindow\.confirm\b|(?<![.\w])confirm\("),
)
COMPILED_PATTERNS = tuple((name, description, re.compile(expression)) for name, description, expression in PATTERNS)
WARNINGS: tuple[tuple[str, str], ...] = (
    ("W1", "12px 미만 글자(CSS)"),
    ("W2", "라벨의 대문자 변환이나 벌린 자간"),
    ("W3", "대신할 표시가 없는 outline: none"),
    ("W4", "움직임 줄이기에서 멈추는 스피너"),
    ("W5", "viewport-fit=cover 없이 쓰는 safe-area-inset"),
    ("W6", "진행 중에 native disabled로 막는 단추"),
)
"""기본 보고는 기존 warnings 필드를 유지하고, 검사 모드에서는 P 규칙과 같은 판정을 내린다."""
_FONT = re.compile(r"(?<![\w-])font(?:-size)?\s*:(?P<value>[^;{}]*)")
_FONT_SIZE = re.compile(r"(?<!\S)(?P<size>\d+(?:\.\d+)?|\.\d+)(?P<unit>px|rem)(?![\w-])")
_WIDE_LABEL_CSS = re.compile(
    r"(?<![\w-])(?:text-transform\s*:\s*uppercase|letter-spacing\s*:\s*\+?(?=[\d.]*[1-9])[\d.]+(?:px|r?em)?)(?![\w-])"
)
_WIDE_LABEL_CLASS = re.compile(
    r"(?<![\w-])(?:uppercase|tracking-(?:wide|wider|widest|\[(?=[\d.]*[1-9])[\d.]+(?:px|r?em)\]))(?=$|[\s\"'`])"
)
_NO_OUTLINE = re.compile(r"(?<![\w-])outline(?:-style|-width)?\s*:\s*(?:none|0(?:px)?)(?![\w.-])")
_FOCUS_MARK = re.compile(r"(?<![\w-])(?:box-shadow|border(?!-[a-z-]*radius)(?:-[a-z]+)*|background(?:-color)?|text-decoration|outline(?:-style|-width)?)\s*:(?!\s*(?:none|0(?:px)?)\s*(?:[;!]|$))")
_FOCUS_STATE = re.compile(r":focus(?:-visible|-within)?(?![\w-])")
_STILL_SPINNER = re.compile(r"(?<![\w-])(?:motion-reduce:animate-none|motion-safe:animate-spin)(?![\w-])")
_SAFE_AREA = re.compile(r"\bsafe-area-inset-(?:top|right|bottom|left)\b")
_VIEWPORT_COVER = re.compile(r"viewport-fit\s*=\s*cover|viewportFit\s*:\s*[\"'`]cover[\"'`]")
_BUTTON = re.compile(r"<[Bb]utton(?=[\s/>])")
_IN_PROGRESS = re.compile(
    r"(?:(?<![A-Za-z])(?:pending|loading|fetching|submitting|saving|busy|mutating)"
    r"|(?:Pending|Loading|Fetching|Submitting|Saving|Busy|Mutating))(?![a-z]|Count)"
)
_CLOSES = re.compile(r"\{\s*(?:\(\)\s*=>\s*)?\w*(?:close|cancel|discard|dismiss)\w*(?:\(\))?\s*\}", re.IGNORECASE)
_NATIVE_APP = re.compile(r"\bfrom\s+[\"'](?:react-native|expo-router)[\"']")
KNOWN_RULES = {name for name, _, _ in PATTERNS} | set(dict(WARNINGS))
_LOCAL_CONFIRM = re.compile(
    r"\b(?:const|let|var)\s+(?:confirm\b(?:\s*:[^=;\n]*)?|\{(?P<names>[^{}]*)\}(?:\s*:[^=;\n]*)?)"
    r"\s*=(?!=|[\s(]*(?:window|globalThis|self|document\.defaultView)\b)"
)
_PROSE_PREFIX = re.compile(
    r"(?:(?<!const )(?<!let )(?<!var )(?<!, )(?<!\{ )(?<!\( )(?<![\w,{(-])"
    r"(?:id|description|title|label|placeholder|alt|summary|aria-label|aria-description)=\{?\s*"
    r"|(?<![\w-])id\s*:\s*)([\"'`])(?P<text>[^\"'`\n]*)$"
)
_SECRET_PATH_PART = re.compile(r"(?:gh[pousr]_[A-Za-z0-9_-]{16,}|github_pat_[A-Za-z0-9_\-]{16,}|sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{12,})")
_PRIVATE_ADDRESS_PART = re.compile(r"(?<![\w])(?:\d{1,3}\.){3}\d{1,3}(?![\w])")


def _public_path(value: str) -> str:
    """경로에 우연히 포함된 자격증명 형태를 출력에서 가린다."""

    redacted = _SECRET_PATH_PART.sub("<redacted>", value)
    return _PRIVATE_ADDRESS_PART.sub("<redacted>", redacted)


def _read_text_preserving_newlines(path: Path) -> str:
    """소스의 CR/LF/Unicode 줄 종결자를 변환하지 않고 읽는다."""

    with path.open("r", encoding="utf-8", newline="") as stream:
        source = stream.read()
    if "\x00" in source:
        raise UxLintError("검사 소스에 NUL 문자가 있습니다")
    return source


def _find_backtick_run_end(text: str, start: int, run_length: int) -> int:
    """같은 길이의 backtick delimiter 끝을 찾아 닫히지 않으면 끝을 반환한다."""

    delimiter = "`" * run_length
    index = start + run_length
    while index < len(text):
        if text[index] == "\\" and run_length == 1:
            index += 2
            continue
        if text.startswith(delimiter, index):
            run = 0
            while index + run < len(text) and text[index + run] == "`":
                run += 1
            if run == run_length:
                return index
            index += run
            continue
        index += 1
    return len(text)


def _is_mdx_line_terminator(char: str) -> bool:
    """ECMAScript line comment를 끝내는 네 가지 문자인지 확인한다."""

    return char in _MDX_LINE_TERMINATORS


def _find_mdx_line_terminator(text: str, start: int, boundary: int) -> int:
    """범위 안에서 가장 가까운 ECMAScript 줄 종결자 위치를 반환한다."""

    positions = [text.find(char, start, boundary) for char in _MDX_LINE_TERMINATORS]
    found = [position for position in positions if position >= 0]
    return min(found, default=boundary)


def _find_template_end(text: str, start: int) -> int:
    """단일 backtick template의 끝을 찾아 닫히지 않으면 끝을 반환한다."""

    return _find_backtick_run_end(text, start, 1)


def _is_escaped(text: str, index: int) -> bool:
    """문자 앞의 연속 역슬래시 개수가 홀수인지 확인한다."""

    backslashes = 0
    index -= 1
    while index >= 0 and text[index] == "\\":
        backslashes += 1
        index -= 1
    return bool(backslashes % 2)


def _mask_template_interpolation_comments(text: str) -> str:
    """template 보간식 안의 JavaScript 주석만 공백으로 치환한다."""

    output = list(text)
    index = 0
    while index + 1 < len(text):
        if text[index : index + 2] != "${" or _is_escaped(text, index):
            index += 1
            continue
        index += 2
        depth = 1
        quote: str | None = None
        while index < len(text) and depth:
            char = text[index]
            next_char = text[index + 1] if index + 1 < len(text) else ""
            if quote:
                if char == "\\":
                    index += 2
                    continue
                if char == quote:
                    quote = None
                index += 1
                continue
            if char in "\"'`":
                quote = char
                index += 1
                continue
            if char == "/" and next_char == "/":
                output[index] = output[index + 1] = " "
                index += 2
                while index < len(text) and not _is_mdx_line_terminator(text[index]):
                    output[index] = " "
                    index += 1
                continue
            if char == "/" and next_char == "*":
                output[index] = output[index + 1] = " "
                index += 2
                while index < len(text):
                    if text[index] == "*" and index + 1 < len(text) and text[index + 1] == "/":
                        output[index] = output[index + 1] = " "
                        index += 2
                        break
                    output[index] = text[index] if _is_mdx_line_terminator(text[index]) else " "
                    index += 1
                continue
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            index += 1
    return "".join(output)


def _mask_script_comments(text: str) -> str:
    """TS·TSX·CSS의 기존 문자열 보존과 주석 제외 동작을 유지한다."""

    output = list(text)
    index = 0
    while index < len(text):
        char = text[index]
        if char in "\"'":
            quote = char
            index += 1
            while index < len(text):
                if text[index] == "\\":
                    index += 2
                elif text[index] == quote:
                    index += 1
                    break
                else:
                    index += 1
            continue
        if char == "`":
            stop = min(_find_template_end(text, index) + 1, len(text))
            output[index:stop] = _mask_template_interpolation_comments(text[index:stop])
            index = stop
            continue
        if text[index:index + 2] in {"//", "/*"}:
            if text[index:index + 2] == "//":
                stop = _find_mdx_line_terminator(text, index + 2, len(text))
            else:
                closing = text.find("*/", index + 2)
                stop = len(text) if closing < 0 else closing + 2
            for offset in range(index, stop):
                if not _is_mdx_line_terminator(text[offset]):
                    output[offset] = " "
            index = stop
            continue
        index += 1
    return "".join(output)


def mask_mdx_sources(sources: Sequence[str]) -> list[str]:
    """고정 MDX 파서로 문서 인용·JS 주석을 가린다. 분석 실패는 입력 오류다."""

    if not sources:
        return []
    node = shutil.which("node")
    if not node:
        raise UxLintError("MDX 검사에는 Node.js와 common 루트의 npm ci가 필요합니다")
    helper = Path(__file__).with_name("mdx_mask.mjs").resolve()
    env = {key: value for key, value in os.environ.items() if key.upper() not in {"NODE_OPTIONS", "NODE_PATH"}}
    try:
        result = subprocess.run(
            [node, str(helper)], input=json.dumps(list(sources)), capture_output=True,
            text=True, encoding="utf-8", env=env, timeout=30,
        )
        if result.returncode != 0:
            raise UxLintError("MDX 파서를 실행할 수 없습니다. common 루트에서 npm ci를 확인하세요")
        payload = json.loads(result.stdout)
    except (OSError, UnicodeError, subprocess.TimeoutExpired, json.JSONDecodeError) as error:
        raise UxLintError("MDX 파서를 실행하거나 결과를 읽을 수 없습니다") from error
    if not isinstance(payload, list) or len(payload) != len(sources):
        raise UxLintError("MDX 파서 결과 형식이 올바르지 않습니다")
    masks = []
    for source, item in zip(sources, payload):
        if not isinstance(item, dict):
            raise UxLintError("MDX 파서 결과 형식이 올바르지 않습니다")
        if item.get("error"):
            raise UxLintError("MDX 문법을 해석할 수 없습니다. 문서 컴파일 오류를 먼저 수정하세요")
        masked = item.get("masked")
        if not isinstance(masked, str) or len(masked) != len(source) or any(
            before != after for before, after in zip(source, masked)
            if before in _MDX_LINE_TERMINATORS or after in _MDX_LINE_TERMINATORS
        ):
            raise UxLintError("MDX 파서가 원본 좌표를 보존하지 않았습니다")
        masks.append(masked)
    return masks


def _mask_mdx_source(text: str) -> str:
    return mask_mdx_sources([text])[0]


def _mask_comments_and_backticks(text: str, ignore_backticks: bool) -> str:
    """확장자별 문법 처리기를 선택하며 결과의 원본 위치를 유지한다."""

    return _mask_mdx_source(text) if ignore_backticks else _mask_script_comments(text)


def _relative(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except (OSError, RuntimeError, ValueError):
        raise UxLintError("검사 경로가 작업 root 밖에 있습니다")


def collect_files(inputs: Sequence[Path], root: Path) -> list[tuple[Path, str]]:
    """입력 파일·디렉터리에서 검사 대상 확장자만 수집한다."""

    result: dict[str, Path] = {}
    for item in inputs:
        if not item.exists():
            raise UxLintError("검사 대상을 찾을 수 없습니다")
        base = item if item.is_dir() else None
        candidates = [item] if item.is_file() else [path for path in item.rglob("*") if path.is_file()]
        for path in candidates:
            if path.suffix.lower() not in TARGET_EXTENSIONS:
                continue
            relative_to_input = path.relative_to(base).parts if base else ()
            if (base and any(part in SKIP_DIRECTORIES for part in relative_to_input[:-1])) or ".test." in path.name or path.name.endswith(".gen.ts"):
                continue
            relative = _relative(path, root)
            result[relative] = path
    return sorted((path, relative) for relative, path in result.items())


def _binds_confirm(names: str) -> bool:
    """구조 분해 안에서 ``confirm``이라는 이름을 새로 만드는지 본다. ``confirm: ask``는 만들지 않는다."""

    return any(re.fullmatch(r"\s*(?:[\w$]+\s*:\s*)?confirm\s*(?:=(?!=).*)?", name, re.S) for name in names.split(","))


_PAIRS = {")": "(", "]": "[", "}": "{"}


def _without_string_brackets(masked: str) -> str:
    """한 줄 문자열 안의 괄호를 길이를 바꾸지 않고 지운다. 괄호 짝을 맞출 때만 쓴다."""

    return re.sub(
        r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'",
        lambda match: re.sub(r"[{}()\[\],;]", " ", match.group()), masked,
    )


def _block_end(text: str, start: int, closer: str = "") -> int:
    """``start``를 감싼 ``closer``의 자리. 비우면 식의 끝이라 쉼표, 세미콜론, 끝난 줄도 본다.

    글에 섞인 짝 없는 괄호는 바깥 괄호가 닫힐 때 버린다. 그러지 않으면 범위가 다음 함수까지 늘어난다.
    """

    opened: list[str] = []
    for mark in re.finditer(r"[{}()\[\],;\n]", text[start:]):
        char, at = mark.group(), start + mark.start()
        if char in "{([":
            opened.append(char)
        elif char in _PAIRS:
            if _PAIRS[char] in opened:
                while opened.pop() != _PAIRS[char]:
                    pass
            elif not closer or char == closer:
                return at
        elif not closer and not opened:
            before, after = text[start:at].rstrip(), text[at:].lstrip()
            if char != "\n" or (before and before[-1] not in "=>(,?:&|+-*/" and re.match(r"[\w$}\"'`]", after)):
                return at
    return len(text)


def _parameter_scope(masked: str, name_at: int) -> tuple[int, int] | None:
    """``name_at``의 ``confirm``이 함수 매개변수면 그 함수 본문의 범위."""

    depth, opening = 0, -1
    for index in range(name_at - 1, max(-1, name_at - 4000), -1):
        if masked[index] in ")":
            depth += 1
        elif masked[index] == "(":
            if depth == 0:
                opening = index
                break
            depth -= 1
    before = re.search(r"([\w$]*)\s*$", masked[max(0, opening - 80):opening])
    word = before.group(1) if before else ""
    if opening < 0 or word in {"if", "for", "while", "switch", "catch", "with"}:
        return None
    closing = _block_end(masked, opening + 1, ")")
    body = re.compile(r"\)(?:\s*(?::[^={}();]*)?(=>\s*\{?)|[ \t]*(?::[^={}();]*)?(\{))").match(masked, closing)
    if body is None:
        return None
    arrow = body.group(1) is not None
    if arrow and word and word not in {"async", "return", "default", "yield", "await"}:
        return None  # 화살표 앞의 것이 매개변수가 아니라 함수 호출이다.
    parameters, start, level = [], opening + 1, 0
    for index in range(opening + 1, closing):
        if masked[index] in "{([<":
            level += 1
        elif masked[index] in "})]" or masked[index] == ">" and masked[index - 1] != "=":
            level -= 1
        elif masked[index] == "," and level == 0:
            parameters.append(masked[start:index])
            start = index + 1
    parameters.append(masked[start:closing])
    for parameter in parameters:
        pattern = re.match(r"\s*\{([^{}]*)\}", parameter)
        if (_binds_confirm(pattern.group(1)) if pattern
                else re.match(r"\s*confirm\s*(?:\?\s*)?(?:[:=]|$)", parameter)):
            return body.end(), _block_end(masked, body.end(), "}" if body.group().endswith("{") else "")
    return None


def _local_confirm_ranges(masked: str) -> list[tuple[int, int]]:
    """앱이 ``confirm``을 지역 이름으로 만든 범위. 여기의 ``confirm(``은 브라우저 대화상자가 아니다.

    변수(훅의 결과와 구조 분해)와 함수 매개변수를 본다. ``window``에서 꺼낸 것은 지역 이름으로 보지 않는다.
    """

    ranges = []
    masked = _without_string_brackets(masked)
    for match in _LOCAL_CONFIRM.finditer(masked):
        names = match.group("names")
        if names is None or _binds_confirm(names):
            ranges.append((match.end(), _block_end(masked, match.end(), "}")))
    for match in re.finditer(r"(?<![.\w$])confirm\b(?!\s*\()", masked):
        scope = _parameter_scope(masked, match.start())
        if scope is not None:
            ranges.append(scope)
    return ranges


def _is_prose(masked: str, start: int) -> bool:
    """맨 ``transition``이 클래스가 아니라 식별자나 설명 글의 낱말인지 본다."""

    line_start = masked.rfind("\n", 0, start) + 1
    return _PROSE_PREFIX.search(masked[line_start:start]) is not None


def scan_file(path: Path, relative: str, token_files: set[str], masked: str | None = None, *, changed_only: bool = False) -> list[dict[str, object]]:
    if masked is None:
        try:
            text = _read_text_preserving_newlines(path)
        except (OSError, UnicodeError) as error:
            raise UxLintError("검사 파일을 읽을 수 없습니다") from error
        masked = _mask_comments_and_backticks(text, ignore_backticks=path.suffix.lower() == ".mdx")
    findings: list[dict[str, object]] = []
    dialogs = _local_confirm_ranges(masked)
    for name, description, pattern in COMPILED_PATTERNS:
        if name == "P4b" and path.suffix.lower() != ".css":
            continue
        for match in pattern.finditer(masked):
            if name == "P4b" and (not changed_only or relative in token_files):
                # 한 파일·한 줄 안에도 토큰 정의와 실제 사용 선언이 섞일 수 있다.
                start = max(masked.rfind(ch, 0, match.start()) for ch in ";{}") + 1
                if re.match(r"\s*--[\w-]+\s*:", masked[start:match.start()]):
                    continue
            if match.group() == "confirm(" and any(start <= match.start() < end for start, end in dialogs):
                continue
            if match.group() == "transition" and _is_prose(masked, match.start()):
                continue
            line = masked.count("\n", 0, match.start()) + 1
            line_start = masked.rfind("\n", 0, match.start()) + 1
            column = match.start() - line_start + 1
            findings.append(
                {
                    "file": relative,
                    "line": line,
                    "column": column,
                    "pattern": name,
                    "description": description,
                }
            )
    return sorted(findings, key=lambda finding: (int(finding["line"]), int(finding["column"]), str(finding["pattern"])))


def _button_attributes(masked: str, start: int) -> tuple[dict[str, tuple[int, str]], int]:
    """`<button`의 이름 뒤부터 여는 태그가 끝날 때까지 속성의 자리와 값을 읽는다. 태그가 끝난 자리도 준다."""

    found: dict[str, tuple[int, str]] = {}
    index = start
    while index < len(masked) and masked[index] != ">":
        name = re.compile(r"[A-Za-z][\w:-]*").match(masked, index)
        if name is None:
            index = _value_end(masked, index) if masked[index] == "{" else index + 1
            continue
        index = name.end()
        while index < len(masked) and masked[index].isspace():
            index += 1
        if masked[index : index + 1] != "=":
            found[name.group()] = name.start(), "true"
            continue
        index += 1
        while index < len(masked) and masked[index].isspace():
            index += 1
        end = _value_end(masked, index)
        found[name.group()] = name.start(), masked[index:end]
        index = end
    return found, index


def _value_end(masked: str, start: int) -> int:
    """따옴표나 중괄호로 싼 값의 끝. 닫히지 않았으면 글의 끝이다."""

    opener = masked[start : start + 1]
    if opener in {'"', "'"}:
        end = masked.find(opener, start + 1)
        return len(masked) if end < 0 else end + 1
    if opener != "{":
        return start + 1
    depth, index = 0, start
    while index < len(masked):
        char = masked[index]
        if char in "\"'`":
            index += 1
            while index < len(masked) and masked[index] != char:
                index += 2 if masked[index] == "\\" else 1
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return len(masked)


def _css_rules(masked: str) -> list[tuple[str, str, int]]:
    """안에 다른 규칙이 없는 규칙의 선택자, 본문, 본문의 자리. 큰 파일도 한 번만 훑는다."""

    rules: list[tuple[str, str, int]] = []
    last, selector, opened = 0, "", -1
    for mark in re.finditer(r"[{};]", masked):
        at = mark.start()
        if mark.group() == "{":
            selector, opened = " ".join(masked[last:at].split()), at + 1
        elif mark.group() == "}":
            if opened >= 0 and selector:
                rules.append((selector, masked[opened:at], opened))
            opened = -1
        last = at + 1
    return rules


def _focus_is_marked(selector: str, body: str, marked: set[str]) -> bool:
    """초점을 외곽선 대신 다른 모양으로 보이는지 같은 파일 안에서만 본다."""

    if _FOCUS_STATE.search(selector) and _FOCUS_MARK.search(body):
        return True
    names = {_FOCUS_STATE.sub("", item).split(":not(")[0].strip() for item in selector.split(",")}
    if any(":not(:focus-visible)" in item.replace(" ", "") for item in selector.split(",")):
        return True
    return names <= marked


def _external_folders(root: Path, declared: str | None) -> tuple[str, ...]:
    """앱이 받아 온 외부 코드라고 선언한 폴더. 없는 폴더나 root 자체는 받지 않는다."""

    folders = []
    for item in (declared or "").split(","):
        if not (name := item.strip()):
            continue
        path = root / name
        try:
            inside = path.resolve().relative_to(root)
        except (OSError, RuntimeError, ValueError) as error:
            raise UxLintError("외부 코드 폴더가 검사 root 밖에 있습니다") from error
        if not path.is_dir() or inside == Path("."):
            raise UxLintError("외부 코드 폴더를 찾을 수 없습니다")
        folders.append(inside.as_posix() + "/")
    return tuple(folders)


def _split(items: list[dict[str, object]], folders: tuple[str, ...]) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    if not folders:
        return items, []
    return (
        [item for item in items if not str(item["file"]).startswith(folders)],
        [item for item in items if str(item["file"]).startswith(folders)],
    )


def _covers_viewport(root: Path, sources: Collection[str]) -> bool:
    if not any(_SAFE_AREA.search(source) for source in sources) or any(_VIEWPORT_COVER.search(source) for source in sources):
        return True
    for directory, names, files in os.walk(root):
        names[:] = [name for name in names if name not in SKIP_DIRECTORIES]
        for name in files:
            if name.lower().endswith(".html"):
                try:
                    if _VIEWPORT_COVER.search(_read_text_preserving_newlines(Path(directory, name))):
                        return True
                except (OSError, UnicodeError, UxLintError):
                    continue  # 검사하는 파일이 아니다. 경고 때문에 검사가 실패하면 안 된다.
    return False


def _wide_labels(masked: str) -> list[int]:
    """코드 입력의 자간과 대소문자 모양을 라벨로 세지 않는다. 줄마다 한 번만 센다."""
    positions: dict[int, int] = {}
    end = 0
    for match in re.finditer(r"<[Ii]nput(?=[\s/>])|" + _WIDE_LABEL_CLASS.pattern, masked):
        if match.start() < end:
            continue
        if match.group().startswith("<"):
            _, end = _button_attributes(masked, match.end())
        elif not _is_prose(masked, match.start()):
            positions.setdefault(masked.rfind("\n", 0, match.start()), match.start())
    return list(positions.values())


def _keeps_focus_when_pending(value: str, opening: str, loading: str) -> bool:
    """진행 중이면 disabled를 해제하는 형태만 인정한다. 다른 조건의 부정은 제외한다."""
    expr = value.strip()[1:-1].strip()
    if not expr.startswith("!") or len(expr) > 2048:
        return False
    # 첫 항만 부정해도 뒤의 ||, 삼항식이 다시 disabled를 켤 수 있다.
    depth = 0
    first = None
    for i, ch in enumerate(expr):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return False
        elif depth == 0:
            if expr.startswith("||", i) or ch == "?":
                return False
            if first is None and expr.startswith("&&", i):
                first = i
    if depth != 0 or first is None:
        return False
    guard = expr[1:first].strip()
    if not re.fullmatch(r"[\w.]+", guard):
        return False
    # 복원과 페이지 이동 등 여러 동작이 같은 잠금을 공유할 수 있다.
    # 이 단추의 pendingProps에 넘긴 값과 disabled를 푸는 조건이 같아야 한다.
    calls = re.findall(r"\bpendingProps\s*\(", opening)
    if calls:
        return len(calls) == 1 and bool(re.search(
            r"\{\s*\.\.\.\s*pendingProps\s*\(\s*" + re.escape(guard) + r"\s*\)\s*\}", opening
        ))
    if loading:
        return loading[1:-1].strip() == guard
    return bool(_IN_PROGRESS.search(guard)) and not _IN_PROGRESS.search(expr[first + 2 :])


def _loading_preserves_focus(disabled: str, loading: str) -> bool:
    """공용 Button이 같은 동작에서 native disabled를 해제할 때만 제외한다."""
    if loading == "true":
        return True
    action = loading[1:-1].strip()
    if action == "true":
        return True
    if not re.fullmatch(r"[\w.]+", action) or action in {"false", "null", "undefined"}:
        return False
    expr = disabled[1:-1].strip()
    return any(part.strip() == action for part in expr.split("||"))



def scan_warnings(path: Path, relative: str, masked: str, viewport_cover: bool = True) -> list[dict[str, object]]:
    """라벨, 초점, 진행 상태 등 화면에서 점검할 모양을 찾는다."""

    spots: list[tuple[int, str]] = []
    if path.suffix.lower() == ".css":
        spots += [
            (font.start(), "W1") for font in _FONT.finditer(masked)
            if (match := _FONT_SIZE.search(font["value"]))
            and 0 < float(match["size"]) * (16 if match["unit"] == "rem" else 1) < 12
        ]
        spots += [(match.start(), "W2") for match in _WIDE_LABEL_CSS.finditer(masked)]
        rules = _css_rules(masked)
        marked = {
            _FOCUS_STATE.sub("", item).strip()
            for selector, body, _ in rules if _FOCUS_STATE.search(selector) and _FOCUS_MARK.search(body)
            for item in selector.split(",") if _FOCUS_STATE.search(item)
        }
        # 1px 지도 원점에 초점이 오면 실제 보이는 자식 카드에 표시할 수 있다.
        # 형제나 다른 마커의 표시는 인정하지 않는다.
        for selector, body, _ in rules:
            if _FOCUS_MARK.search(body):
                for part in selector.split(","):
                    child = re.fullmatch(r"(\.[\w-]+):focus-visible\s+(?:>\s*)?\.[\w-]+", part.strip())
                    if child:
                        marked.add(child[1])
        for selector, body, at in rules:
            if (match := _NO_OUTLINE.search(body)) and not _focus_is_marked(selector, body, marked):
                spots.append((at + match.start(), "W3"))
    else:
        spots += [(start, "W2") for start in _wide_labels(masked)]
        for match in _STILL_SPINNER.finditer(masked):
            line_start = masked.rfind("\n", 0, match.start()) + 1
            line_end = masked.find("\n", match.end())
            if "animate-spin" in masked[line_start : line_end if line_end >= 0 else len(masked)]:
                spots.append((match.start(), "W4"))
        # React Native의 단추는 키보드 초점을 잃지 않는다.
        end = 0
        for match in () if _NATIVE_APP.search(masked) else _BUTTON.finditer(masked):
            if match.start() < end:
                continue  # 앞 단추의 속성 안이다. 닫히지 않은 태그를 거듭 읽지 않는다.
            attributes, end = _button_attributes(masked, match.end())
            at, value = attributes.get("disabled", (0, ""))
            if not _IN_PROGRESS.search(value):
                continue
            loading = attributes.get("loading", (0, ""))[1].strip() if match.group() == "<Button" else ""
            if _keeps_focus_when_pending(value, masked[match.end():end], loading):
                continue
            if loading and _loading_preserves_focus(value, loading):
                continue
            # 저장하는 동안 닫기를 막는 것처럼, 자기 일이 아닌 때에 막는 단추는 세지 않는다.
            if _CLOSES.fullmatch(attributes.get("onClick", (0, ""))[1][:200]) and "cancel" not in value.lower():
                continue
            spots.append((at, "W6"))
    if not viewport_cover and (match := _SAFE_AREA.search(masked)):
        spots.append((match.start(), "W5"))
    described = dict(WARNINGS)
    return [
        {
            "file": relative,
            "line": masked.count("\n", 0, start) + 1,
            "column": start - masked.rfind("\n", 0, start),
            "pattern": name,
            "description": described[name],
        }
        for start, name in sorted(spots)
    ]


def _git_output(root: Path, args: Sequence[str]) -> str:
    try:
        completed = subprocess.run(["git", "-C", str(root), *args], check=False, capture_output=True)
    except (OSError, UnicodeError) as error:
        raise UxLintError("git diff를 실행할 수 없습니다") from error
    if completed.returncode != 0:
        raise UxLintError("Git 명령을 실행할 수 없습니다")
    try:
        return completed.stdout.decode("utf-8")
    except UnicodeError as error:
        raise UxLintError("Git 출력이 UTF-8이 아닙니다") from error


def git_root(path: Path) -> Path:
    """검사 대상이 속한 Git top-level을 반환한다."""

    probe = path if path.is_dir() else path.parent
    try:
        output = _git_output(probe, ["rev-parse", "--show-toplevel"]).strip()
    except UxLintError as error:
        raise UxLintError("검사 root의 Git 저장소를 찾을 수 없습니다") from error
    if not output:
        raise UxLintError("검사 root의 Git 저장소를 찾을 수 없습니다")
    return Path(output).resolve()


def resolve_base(root: Path, base: str) -> str:
    """옵션으로 해석되지 않도록 기준 ref를 commit SHA로 고정한다."""

    try:
        return _git_output(root, ["rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}"]).strip()
    except UxLintError as error:
        raise UxLintError("--base 커밋을 확인할 수 없습니다") from error


def _is_tracked(root: Path, relative: str) -> bool:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "--literal-pathspecs", "ls-files", "--error-unmatch", "--", relative],
            check=False,
            capture_output=True,
        )
    except (OSError, UnicodeError) as error:
        raise UxLintError("Git 파일 상태를 확인할 수 없습니다") from error
    return completed.returncode == 0 and bool(completed.stdout.strip())


def added_lines(root: Path, base: str, files: Mapping[str, Path]) -> dict[str, set[int]]:
    """파일별 git diff -U0에서 추가 행을 추출한다(인용 경로도 보존)."""

    if not files:
        raise UxLintError("--base에는 검사할 파일이 필요합니다")
    result: dict[str, set[int]] = defaultdict(set)
    for relative, path in files.items():
        if not _is_tracked(root, relative):
            try:
                source = _read_text_preserving_newlines(path)
                line_count = source.count("\n") + (1 if source and not source.endswith("\n") else 0)
            except (OSError, UnicodeError) as error:
                raise UxLintError("검사 파일을 읽을 수 없습니다") from error
            result[relative].update(range(1, line_count + 1))
            continue
        # -diff 속성이나 textconv로 실제 추가 행이 숨겨지지 않게 원문을 비교한다.
        output = _git_output(root, [
            "--literal-pathspecs", "diff", "--no-ext-diff", "--no-textconv", "--text",
            "--no-color", "--unified=0", base, "--", relative,
        ])
        current_line: int | None = None
        for raw_line in output.split("\n"):
            if raw_line.startswith("@@"):
                match = re.search(r"\+(\d+)(?:,(\d+))?", raw_line)
                current_line = int(match.group(1)) if match else None
                continue
            if current_line is None:
                continue
            if raw_line.startswith("+"):
                result[relative].add(current_line)
                current_line += 1
            elif raw_line.startswith(" "):
                current_line += 1
    return result


def load_baseline(path: Path) -> list[dict[str, object]]:
    try:
        data = json.loads(_read_text_preserving_newlines(path))
    except (OSError, UnicodeError, ValueError, RecursionError, json.JSONDecodeError) as error:
        raise UxLintError("baseline JSON을 읽을 수 없습니다") from error
    if not isinstance(data, dict) or data.get("schema") != "kor-travel-common.ux-baseline.v1":
        raise UxLintError("UX baseline schema가 kor-travel-common.ux-baseline.v1이 아닙니다")
    entries = data.get("entries")
    if not isinstance(entries, list):
        raise UxLintError("UX baseline은 entries 배열이어야 합니다")
    result: list[dict[str, object]] = []
    for entry in entries:
        required = ("rule", "path", "count", "reason", "until", "task")
        if not isinstance(entry, dict) or not all(key in entry for key in required):
            raise UxLintError("UX baseline 항목 필드가 부족합니다")
        if not isinstance(entry["rule"], str) or entry["rule"] not in KNOWN_RULES:
            raise UxLintError("UX baseline rule 형식이 잘못되었습니다")
        if not isinstance(entry["path"], str) or not entry["path"] or Path(entry["path"]).is_absolute() or "\\" in entry["path"]:
            raise UxLintError("UX baseline path 형식이 잘못되었습니다")
        if isinstance(entry["count"], bool) or not isinstance(entry["count"], int):
            raise UxLintError("UX baseline count 형식이 잘못되었습니다")
        if not isinstance(entry["until"], str):
            raise UxLintError("UX baseline until 형식이 잘못되었습니다")
        try:
            count = entry["count"]
            until = entry["until"]
            from datetime import date

            date.fromisoformat(until)
        except (TypeError, ValueError, OverflowError) as error:
            raise UxLintError("UX baseline count/until 형식이 잘못되었습니다") from error
        if count < 0:
            raise UxLintError("UX baseline count는 0 이상이어야 합니다")
        if not isinstance(entry["reason"], str) or not entry["reason"] or not isinstance(entry["task"], str) or not entry["task"]:
            raise UxLintError("UX baseline reason/task 형식이 잘못되었습니다")
        result.append({"rule": entry["rule"], "path": entry["path"].replace("\\", "/"), "count": count, "reason": entry["reason"], "until": until, "task": entry["task"]})
    return result


def apply_baseline(
    findings: Sequence[Mapping[str, object]],
    entries: Sequence[Mapping[str, object]],
    root_prefix: str = "",
    added: Mapping[str, set[int]] | None = None,
) -> list[dict[str, object]]:
    from datetime import date

    today = date.today()
    limits = {
        (str(entry["path"]), str(entry["rule"])): int(entry["count"])
        for entry in entries
        if date.fromisoformat(str(entry["until"])) >= today
    }
    grouped: defaultdict[tuple[str, str], list[int]] = defaultdict(list)
    for index, finding in enumerate(findings):
        finding_path = str(finding["file"])
        relative_to_root = finding_path
        if root_prefix and finding_path.startswith(root_prefix.rstrip("/") + "/"):
            relative_to_root = finding_path[len(root_prefix.rstrip("/")) + 1 :]
        candidates = [(finding_path, str(finding["pattern"])), (relative_to_root, str(finding["pattern"]))]
        key = next((candidate for candidate in candidates if candidate in limits), candidates[0])
        grouped[key].append(index)
    result: list[dict[str, object]] = []
    exemptions: dict[int, bool] = {}
    for key, indices in grouped.items():
        ordered = sorted(
            indices,
            key=lambda index: (
                1 if added is not None and int(findings[index]["line"]) in added.get(str(findings[index]["file"]), set()) else 0,
                int(findings[index]["line"]),
                int(findings[index]["column"]),
            ),
        )
        limit = limits.get(key, 0)
        for rank, index in enumerate(ordered):
            exemptions[index] = rank < limit
    for index, finding in enumerate(findings):
        item = dict(finding)
        finding_path = str(finding["file"])
        relative_to_root = finding_path
        if root_prefix and finding_path.startswith(root_prefix.rstrip("/") + "/"):
            relative_to_root = finding_path[len(root_prefix.rstrip("/")) + 1 :]
        candidates = [(finding_path, str(finding["pattern"])), (relative_to_root, str(finding["pattern"]))]
        key = next((candidate for candidate in candidates if candidate in limits), candidates[0])
        item["baseline"] = limits.get(key, 0)
        item["exempt"] = exemptions.get(index, False)
        result.append(item)
    return result


def render_markdown(findings: Sequence[Mapping[str, object]], fail_count: int, mode: str, expired: Sequence[Mapping[str, object]], warnings: Sequence[Mapping[str, object]] = ()) -> str:
    status = "EXEMPT_EXPIRED" if expired else ("PASS" if fail_count == 0 else "FAIL")
    lines = [f"### ux_lint ({mode})", "", f"- 상태: **{status}**", f"- 발견: {len(findings)}건 · 실패 대상: {fail_count}건"]
    counts: defaultdict[str, int] = defaultdict(int)
    for finding in findings:
        counts[str(finding["pattern"])] += 1
    if counts:
        lines.append("- 패턴별 건수: " + ", ".join(f"{name}={counts[name]}" for name in [*(key for key, _, _ in PATTERNS), *dict(WARNINGS)]))
    if expired:
        lines.append(f"- 만료 baseline: {len(expired)}건")
    if findings:
        lines.extend(["", "| 파일 | 행 | 패턴 | 판정 |", "|---|---:|---|---|"])
        for finding in findings:
            state = "EXEMPT" if finding.get("exempt") else ("FAIL" if finding.get("fail") else "REPORT")
            lines.append(f"| `{_public_path(str(finding['file']))}` | {finding['line']} | `{finding['pattern']}` | {state} |")
    if warnings:
        names = [str(warning["pattern"]) for warning in warnings]
        lines.extend([
            "", f"#### 경고 {len(warnings)}건 (실패로 세지 않음)", "",
            *(f"- `{name}` {description}: {names.count(name)}건" for name, description in WARNINGS if name in names),
            "", "| 파일 | 행 | 패턴 |", "|---|---:|---|",
            *(f"| `{_public_path(str(item['file']))}` | {item['line']} | `{item['pattern']}` |" for item in warnings),
        ])
    return "\n".join(lines) + "\n"


def write_step_summary(content: str, explicit: str | None) -> None:
    target = explicit or os.environ.get("GITHUB_STEP_SUMMARY")
    if not target:
        return
    try:
        with Path(target).open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    except OSError as error:
        raise UxLintError("step summary를 쓸 수 없습니다") from error


def build_parser() -> argparse.ArgumentParser:
    parser = _UxArgumentParser(description="공통 UX 금지 패턴을 검사합니다.")
    parser.add_argument("paths", nargs="*", type=Path, help="파일 또는 디렉터리")
    parser.add_argument("--root", type=Path, help="검사할 프런트엔드 루트")
    parser.add_argument("--token-files", help="변경분 검사에서 P4b 색 변수 선언을 허용할 토큰 파일 목록(쉼표 구분)")
    parser.add_argument("--external-dirs", help="받아 온 외부 코드 폴더 목록(쉼표 구분, --root 기준). 위반을 따로 세고 실패로 하지 않습니다")
    parser.add_argument("--base", help="git diff 기준 커밋; 추가 행만 실패 처리")
    parser.add_argument("--baseline", type=Path, help="기존 위반 건수 JSON")
    parser.add_argument("--fail-new", action="store_true", help="baseline을 초과한 위반을 실패 처리합니다")
    parser.add_argument("--json", action="store_true", dest="as_json", help="JSON으로 출력합니다")
    parser.add_argument("--step-summary", type=str, help="GitHub step summary 파일 경로")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    workspace = Path.cwd().resolve()
    try:
        args = parser.parse_args(argv)
        try:
            scan_root = (args.root or workspace).resolve()
        except (OSError, RuntimeError) as error:
            raise UxLintError("검사 root를 확인할 수 없습니다") from error
        if args.root and not scan_root.exists():
            raise UxLintError("검사 root를 찾을 수 없습니다")
        inputs = ([scan_root] if args.root else []) + list(args.paths)
        if not inputs:
            raise UxLintError("검사할 파일 또는 --root가 필요합니다")
        files = collect_files(inputs, scan_root)
        token_files = set()
        if args.token_files:
            for item in args.token_files.split(","):
                candidate = item.strip()
                if candidate:
                    candidate_path = Path(candidate)
                    if not candidate_path.is_absolute():
                        candidate_path = scan_root / candidate_path
                    token_files.add(_relative(candidate_path, scan_root))
        masks: dict[Path, str] = {}
        mdx_paths = [path for path, _ in files if path.suffix.lower() == ".mdx"]
        try:
            masks.update(zip(mdx_paths, mask_mdx_sources([
                _read_text_preserving_newlines(path) for path in mdx_paths
            ])))
            for path, _ in files:
                if path not in masks:
                    masks[path] = _mask_comments_and_backticks(_read_text_preserving_newlines(path), False)
        except (OSError, UnicodeError) as error:
            raise UxLintError("검사 파일을 읽을 수 없습니다") from error
        findings = [finding for path, relative in files for finding in scan_file(path, relative, token_files, masks[path], changed_only=bool(args.base))]
        # 일부 파일만 볼 때는 화면의 viewport 선언이 어디 있는지 알 수 없다.
        viewport_cover = not args.root or _covers_viewport(scan_root, masks.values())
        warnings = [
            warning for path, relative in files if path.suffix.lower() != ".mdx"
            for warning in scan_warnings(path, relative, masks[path], viewport_cover)
        ]
        folders = _external_folders(scan_root, args.external_dirs)
        findings, external = _split(findings, folders)
        warnings, external_warnings = _split(warnings, folders)
        external += external_warnings
        baseline = load_baseline(args.baseline) if args.baseline else []
        base_sha: str | None = None
        added: dict[str, set[int]] = {}
        if args.base:
            repository = git_root(scan_root)
            base_sha = resolve_base(repository, args.base)
            git_files: dict[str, Path] = {}
            scan_to_git: dict[str, str] = {}
            for path, relative in files:
                try:
                    git_relative = path.resolve().relative_to(repository).as_posix()
                except ValueError as error:
                    raise UxLintError("검사 파일이 Git 저장소 밖에 있습니다") from error
                git_files[git_relative] = path
                scan_to_git[relative] = git_relative
            raw_added = added_lines(repository, base_sha, git_files)
            added = {relative: raw_added.get(git_relative, set()) for relative, git_relative in scan_to_git.items()}
        should_fail = bool(args.base or args.fail_new)
        if should_fail:
            findings.extend(warnings)
            warnings = []
        findings = apply_baseline(findings, baseline, added=added if args.base else None)
        for finding in findings:
            is_added = not args.base or int(finding["line"]) in added.get(str(finding["file"]), set())
            finding["added"] = is_added
            finding["fail"] = bool(should_fail and is_added and not finding.get("exempt", False))
        fail_count = sum(1 for finding in findings if finding.get("fail"))
        from datetime import date

        expired = [
            {"rule": entry["rule"], "path": _public_path(str(entry["path"])), "count": entry["count"], "until": entry["until"]}
            for entry in baseline
            if date.fromisoformat(str(entry["until"])) < date.today()
        ]
        status = "EXEMPT_EXPIRED" if expired else ("PASS" if fail_count == 0 else "FAIL")
        public_findings = []
        for finding in findings:
            public_finding = dict(finding)
            public_finding["file"] = _public_path(str(finding["file"]))
            public_findings.append(public_finding)
        payload = {"tool": "ux_lint", "status": status, "findings": public_findings, "fail_count": fail_count, "base": base_sha, "expired": expired, "warnings": [{**item, "file": _public_path(str(item["file"]))} for item in warnings], "external": [{**item, "file": _public_path(str(item["file"]))} for item in external]}
        markdown = render_markdown(findings, fail_count, "diff" if args.base else "report", expired, warnings)
        if folders:
            names = [str(item["pattern"]) for item in external]
            counted = ", ".join(f"{name}={names.count(name)}" for name in sorted(set(names))) or "없음"
            listed = ", ".join(f"`{_public_path(folder)}`" for folder in folders)
            markdown += f"\n외부 코드로 선언한 폴더({listed})의 위반: {len(external)}건 · {counted}. 실패로 세지 않습니다.\n"
        write_step_summary(markdown, args.step_summary)
        if args.as_json:
            print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        else:
            print(markdown, end="")
        return 1 if status in {"FAIL", "EXEMPT_EXPIRED"} else 0
    except UxLintError as error:
        print(f"ux_lint 오류: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
