# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""Prometheus 경보 규칙 시험 helper(앱 pytest용, extra ``yaml``).

규칙이 조용히 죽는 두 경로를 앱 시험에서 막는다([PA-29] [PA-11]).

1. **규칙이 고르는 지표가 노출에 없다** — 지표 이름·라벨·histogram 버킷 경계(``le="1.0"``)가 바뀌면
   규칙은 에러 없이 빈 벡터를 낸다. :func:`assert_rules_metrics_exposed`가 규칙 파일의 지표 이름·
   라벨·``le`` 리터럴을 앱이 실제로 렌더링한 ``/metrics`` 텍스트와 대조한다.
2. **첫 사건에 울리지 않는다** — 늦게 만들어지는 counter child는 ``increase()``가 첫 사건을 못 본다.
   :func:`assert_counter_preinitialized`가 새 프로세스의 노출 텍스트에 닫힌 라벨 child가 0으로
   있는지 고정한다(:func:`kortravelcommon.prometheus_http.initialize_closed_labels`).

promtool은 운영 Manager 이미지(:data:`PROMTOOL_IMAGE`)로 docker에서 실행한다(weather CI가 쓰던 v3.5.0은
운영과 다른 평가기다). docker·이미지가 없으면 :class:`unittest.SkipTest`(pytest도 skip으로 센다).
PromQL은 파싱하지 않고 지표·라벨·``le`` 선택자만 정규 스캔한다.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Final
from unittest import SkipTest

__all__ = [
    "PROMTOOL_IMAGE",
    "Exposition",
    "PromtoolResult",
    "Selector",
    "assert_counter_preinitialized",
    "assert_promtool_rules",
    "assert_rules_metrics_exposed",
    "parse_exposition",
    "rule_selectors",
    "run_promtool_check",
    "run_promtool_test",
]

#: 운영 Manager ``PROMETHEUS_IMAGE`` 기본값과 같아야 한다. 재사용 workflow
#: ``prometheus-rules-check.yml``의 ``promtool-image`` 기본값과 저장소 시험이 대조한다.
PROMTOOL_IMAGE: Final = "prom/prometheus:v2.53.1"

#: 앱이 내지 않고 Prometheus가 붙이는 라벨 — 선택자에 있어도 노출에서 찾지 않는다.
_PROMETHEUS_LABELS = frozenset({"job", "instance", "host", "alertname", "__name__", "le"})
#: 앱 노출이 아닌 Prometheus 내장 지표.
_BUILTIN_METRICS = re.compile(r"^(?:up|ALERTS|ALERTS_FOR_STATE|scrape_\w+|up:\w+)$")
_KEYWORDS = frozenset({
    "and", "or", "unless", "by", "without", "on", "ignoring", "group_left", "group_right", "bool",
    "offset", "inf", "nan", "start", "end",
})
_CLAUSES = frozenset({"by", "without", "on", "ignoring", "group_left", "group_right"})
_IDENT_START = re.compile(r"[A-Za-z_:]")
_IDENT = re.compile(r"[A-Za-z_:][A-Za-z0-9_:]*")
_MATCHER = re.compile(r'\s*([A-Za-z_][A-Za-z0-9_]*)\s*(=~|!~|!=|=)\s*("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|`[^`]*`)\s*,?')


@dataclass(frozen=True)
class Selector:
    """규칙 표현식 안의 지표 선택자 하나. ``matchers``는 ``(라벨, 연산자, 값)``."""

    rule: str
    metric: str
    matchers: tuple[tuple[str, str, str], ...]


def _unquote(raw: str) -> str:
    body = raw[1:-1]
    return body.replace('\\"', '"').replace("\\\\", "\\") if raw[0] == '"' else body


def _scan_selectors(expr: str, rule: str) -> list[Selector]:
    selectors: list[Selector] = []
    index = 0
    size = len(expr)
    while index < size:
        char = expr[index]
        if char in "\"'`":
            end = index + 1
            while end < size and expr[end] != char:
                end += 2 if expr[end] == "\\" and char != "`" else 1
            index = end + 1
        elif char == "[":
            index = expr.find("]", index) + 1 or size
        elif char.isdigit():
            while index < size and (expr[index].isalnum() or expr[index] in "._"):
                index += 1
        elif _IDENT_START.match(char):
            match = _IDENT.match(expr, index)
            assert match is not None
            name, index = match.group(0), match.end()
            lookahead = index
            while lookahead < size and expr[lookahead].isspace():
                lookahead += 1
            following = expr[lookahead: lookahead + 1]
            if re.match(r"(?:by|without)\s*\(", expr[lookahead:]):
                continue  # `sum by (...) (...)`의 집계 연산자
            if name in _CLAUSES and following == "(":
                depth, index = 0, lookahead
                while index < size:
                    depth += {"(": 1, ")": -1}.get(expr[index], 0)
                    index += 1
                    if depth == 0:
                        break
            elif name in _KEYWORDS or following == "(":
                continue
            elif following == "{":
                close = lookahead + 1
                matchers: list[tuple[str, str, str]] = []
                while True:
                    found = _MATCHER.match(expr, close)
                    if found is None:
                        break
                    matchers.append((found.group(1), found.group(2), _unquote(found.group(3))))
                    close = found.end()
                while close < size and expr[close].isspace():
                    close += 1
                if expr[close: close + 1] != "}":
                    raise ValueError(f"{rule}: 선택자 {name}{{...}}를 읽지 못했다")
                selectors.append(Selector(rule, name, tuple(matchers)))
                index = close + 1
            else:
                selectors.append(Selector(rule, name, ()))
        else:
            index += 1
    return selectors


def rule_selectors(rules_path: str | os.PathLike[str]) -> list[Selector]:
    """규칙 파일의 모든 alert 표현식에서 지표 선택자를 모은다(extra ``yaml``)."""
    from ..yaml_strict import load_strict

    document = load_strict(Path(rules_path).read_text(encoding="utf-8"))
    selectors: list[Selector] = []
    for group in (document or {}).get("groups", []):
        for rule in group.get("rules", []):
            expr = rule.get("expr")
            if isinstance(expr, str):
                selectors.extend(_scan_selectors(expr, str(rule.get("alert") or rule.get("record"))))
    return selectors


# ── 노출 텍스트 ──────────────────────────────────────────────────────────────

_SAMPLE = re.compile(r"^([A-Za-z_:][A-Za-z0-9_:]*)(?:\{(.*)\})?\s+(\S+)(?:\s+-?\d+)?$")
_LABEL = re.compile(r'([A-Za-z_][A-Za-z0-9_]*)="((?:[^"\\]|\\.)*)"')


@dataclass
class Exposition:
    """Prometheus text 형식 노출을 읽은 결과."""

    types: dict[str, str]
    samples: dict[str, list[tuple[dict[str, str], float]]]

    def has_family(self, name: str) -> bool:
        """샘플이 있거나 ``# TYPE``으로 선언됐다(histogram·summary는 접미사 포함 이름도 인정)."""
        if name in self.samples or name in self.types:
            return True
        for suffix in ("_bucket", "_count", "_sum", "_total", "_created"):
            if name.endswith(suffix):
                base = name[: -len(suffix)]
                kind = self.types.get(base) or self.types.get(base + "_total")
                if suffix in ("_bucket", "_count", "_sum") and kind in ("histogram", "summary"):
                    return True
                if suffix == "_total" and kind == "counter":
                    return True
        return False

    def label_names(self, name: str) -> set[str]:
        return {label for labels, _ in self.samples.get(name, []) for label in labels}


def parse_exposition(text: str) -> Exposition:
    types: dict[str, str] = {}
    samples: dict[str, list[tuple[dict[str, str], float]]] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            parts = line.split()
            if len(parts) >= 4 and parts[1] == "TYPE":
                types[parts[2]] = parts[3]
            continue
        match = _SAMPLE.match(line)
        if match is None:
            raise ValueError(f"노출 줄을 읽지 못했다: {line[:80]!r}")
        labels = {k: v.replace('\\"', '"').replace("\\\\", "\\") for k, v in _LABEL.findall(match.group(2) or "")}
        samples.setdefault(match.group(1), []).append((labels, float(match.group(3))))
    return Exposition(types, samples)


def _as_text(exposition: str | bytes | Exposition) -> Exposition:
    if isinstance(exposition, Exposition):
        return exposition
    if isinstance(exposition, bytes):
        exposition = exposition.decode("utf-8")
    return parse_exposition(exposition)


def assert_rules_metrics_exposed(
    rules_path: str | os.PathLike[str],
    exposition: str | bytes | Exposition,
    *,
    ignore: Iterable[str] = (),
    check_labels: bool = True,
) -> None:
    """규칙 파일이 고르는 지표·라벨·``le`` 리터럴이 노출에 있는지 확인한다(PA-29).

    - 지표 이름: 노출에 샘플이나 ``# TYPE``이 있어야 한다(``*_bucket``·``*_count``·``*_sum``은
      histogram·summary 선언을 인정). Prometheus 내장(``up``·``ALERTS``·``scrape_*``)과 ``ignore``
      (다른 job의 지표 — 예: Dagster 프로세스에서만 나오는 것)는 건너뛴다.
    - 라벨: 선택자의 라벨 이름이 그 지표 샘플 어딘가에 있어야 한다(``check_labels``). 샘플이 아직 없는
      지표(자식이 없는 counter)는 이름만 본다. ``job``·``instance``·``host``는 Prometheus가 붙인다.
    - ``le="1.0"``: ``*_bucket`` 샘플의 ``le`` 값 중 글자까지 같은 것이 있어야 한다 — 경계가 바뀌면
      규칙이 조용히 0을 센다. 라벨 있는 histogram은 한 번 관측한 뒤의 노출을 넘긴다.

    모든 문제를 모아 한 ``AssertionError``로 낸다. 노출은 앱의 실제 렌더링 결과(``/metrics`` 본문,
    ``generate_latest(registry)``)여야 한다.
    """
    parsed = _as_text(exposition)
    skip = frozenset(ignore)
    problems: list[str] = []
    selectors = rule_selectors(rules_path)
    if not selectors:
        raise AssertionError(f"{rules_path}: 규칙에서 지표 선택자를 하나도 찾지 못했다 — 검사가 항진이 된다")
    for selector in selectors:
        metric = selector.metric
        if metric in skip or _BUILTIN_METRICS.match(metric):
            continue
        if not parsed.has_family(metric):
            problems.append(f"{selector.rule}: 지표 {metric}가 노출에 없다")
            continue
        exposed = parsed.label_names(metric)
        for label, operator, value in selector.matchers:
            if label == "le":
                if operator in ("=", "!="):
                    values = {labels.get("le") for labels, _ in parsed.samples.get(metric, [])}
                    if operator == "=" and not values:
                        problems.append(f"{selector.rule}: {metric}에 버킷 샘플이 없어 le={value!r}를 확인할 수 없다 "
                                        "(라벨 있는 histogram은 한 번 관측한 뒤 노출한다)")
                    elif operator == "=" and value not in values:
                        problems.append(f"{selector.rule}: {metric}의 le={value!r}가 노출 버킷 경계 "
                                        f"{sorted(v for v in values if v)}에 없다")
                continue
            if check_labels and exposed and label not in _PROMETHEUS_LABELS and label not in exposed:
                problems.append(f"{selector.rule}: {metric}에 라벨 {label}가 없다(노출 라벨 {sorted(exposed)})")
    if problems:
        raise AssertionError("규칙이 고르는 지표가 노출과 맞지 않는다:\n- " + "\n- ".join(dict.fromkeys(problems)))


def assert_counter_preinitialized(
    exposition: str | bytes | Exposition,
    metric: str,
    labels: Mapping[str, Iterable[str]] | Iterable[Mapping[str, str]],
    *,
    expect_zero: bool = True,
) -> None:
    """닫힌 라벨 child가 시작 시 0으로 노출되는지 확인한다(PA-11).

    ``metric``은 노출 샘플 이름이다(counter는 ``..._total``). ``labels``는 ``{라벨: 값 목록}``(곱)이나
    child 라벨 매핑의 목록이다. 새 프로세스(새 registry)의 노출을 넘겨야 의미가 있다 — 사건이 일어난
    뒤의 노출이면 0 확인이 항진이 되므로 ``expect_zero``가 값을 확인한다.
    """
    parsed = _as_text(exposition)
    if isinstance(labels, Mapping):
        names = list(labels)
        expected = [dict(zip(names, combo, strict=True)) for combo in product(*(tuple(labels[n]) for n in names))]
    else:
        expected = [dict(child) for child in labels]
    if not expected:
        raise AssertionError(f"{metric}: 확인할 child가 없다")
    rows = parsed.samples.get(metric, [])
    problems: list[str] = []
    for child in expected:
        values = [value for sample, value in rows if all(sample.get(k) == v for k, v in child.items())]
        if not values:
            problems.append(f"{metric}{child}: 시작 시 노출되지 않는다(첫 사건에 increase()가 못 본다)")
        elif expect_zero and any(value != 0.0 for value in values):
            problems.append(f"{metric}{child}: 값이 0이 아니다({values}) — 새 프로세스의 노출이어야 한다")
    if problems:
        raise AssertionError("pre-init 누락:\n- " + "\n- ".join(problems))


# ── promtool ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class PromtoolResult:
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0

    def assert_ok(self) -> None:
        if not self.ok:
            raise AssertionError(f"promtool 실패(exit {self.returncode}):\n{self.stdout}\n{self.stderr}")


def _docker(image: str, pull: bool | None) -> str:
    docker = shutil.which("docker")
    if docker is None:
        raise SkipTest("docker가 없어 promtool을 실행하지 못한다(NOT_RUN)")
    probe = subprocess.run([docker, "image", "inspect", image], capture_output=True, text=True, check=False)
    if probe.returncode != 0:
        if pull is None:
            pull = os.environ.get("KT_PROMTOOL_PULL") == "1"
        if not pull:
            raise SkipTest(f"이미지 {image}가 없다 — `docker pull {image}` 또는 KT_PROMTOOL_PULL=1(NOT_RUN)")
        pulled = subprocess.run([docker, "pull", image], capture_output=True, text=True, check=False)
        if pulled.returncode != 0:
            raise SkipTest(f"이미지 {image}를 받지 못했다(NOT_RUN): {pulled.stderr.strip()[:200]}")
    return docker


def _run(docker: str, args: list[str], timeout: float) -> PromtoolResult:
    done = subprocess.run([docker, *args], capture_output=True, text=True, timeout=timeout, check=False)
    return PromtoolResult(done.returncode, done.stdout, done.stderr)


def run_promtool_check(
    rules_path: str | os.PathLike[str], *, image: str = PROMTOOL_IMAGE, pull: bool | None = None,
    timeout: float = 120,
) -> PromtoolResult:
    """``promtool check rules``를 운영 이미지로 실행한다. docker·이미지가 없으면 SkipTest."""
    docker = _docker(image, pull)
    rules = Path(rules_path).resolve()
    return _run(docker, ["run", "--rm", "--entrypoint", "promtool", "-v", f"{rules.parent}:/etc/prometheus:ro",
                         image, "check", "rules", f"/etc/prometheus/{rules.name}"], timeout)


def run_promtool_test(
    rules_path: str | os.PathLike[str], tests_path: str | os.PathLike[str], *, image: str = PROMTOOL_IMAGE,
    pull: bool | None = None, timeout: float = 300,
) -> PromtoolResult:
    """``promtool test rules``를 운영 이미지로 실행한다(시험 파일 ``rule_files``는 ``/etc/prometheus/<규칙 파일>``)."""
    docker = _docker(image, pull)
    rules, tests = Path(rules_path).resolve(), Path(tests_path).resolve()
    return _run(docker, ["run", "--rm", "--entrypoint", "promtool", "-v", f"{rules.parent}:/etc/prometheus:ro",
                         "-v", f"{tests.parent}:/tests:ro", image, "test", "rules", f"/tests/{tests.name}"], timeout)


def assert_promtool_rules(
    rules_path: str | os.PathLike[str],
    tests_path: str | os.PathLike[str],
    *,
    image: str = PROMTOOL_IMAGE,
    pull: bool | None = None,
) -> None:
    """같은 이미지로 규칙 확인 후 경보 시나리오를 시험한다. 실패와 SkipTest는 전파한다."""
    run_promtool_check(rules_path, image=image, pull=pull).assert_ok()
    run_promtool_test(rules_path, tests_path, image=image, pull=pull).assert_ok()
