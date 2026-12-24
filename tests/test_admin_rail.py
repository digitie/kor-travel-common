# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""T-511 서비스별 rail의 대비와 지각 거리를 검사한다."""

from itertools import combinations
import math
from pathlib import Path
import re
import unittest
import tempfile

from tools.kt_contrast import ContrastError, contrast_ratio, parse_color, parse_css, resolve_colors


CSS = (Path(__file__).resolve().parents[1] / "packages/tokens/tokens.css").read_text()
SERVICES = {"map", "pinvi-admin", "geo", "weather", "transport", "forest", "concierge", "manager"}


def palette(service):
    values = {}
    for qualifier in ("", f'="{service}"'):
        selector = f'[data-kt-surface="rail"][data-kt-service{qualifier}]'
        block = CSS.split(selector + " {")[1].split("}")[0]
        values.update(re.findall(r"(--kt-rail-[\w-]+):\s*([^;]+);", block))
    return {key.removeprefix("--kt-rail-"): color for key, color in resolve_colors(values).items()}


def oklab(color):
    """선형 sRGB를 ΔEOK 계산용 Oklab으로 변환한다."""
    r, g, b = color.red, color.green, color.blue
    lms_l = (0.41222147*r + 0.53633254*g + 0.05144599*b) ** (1/3)
    m = (0.21190350*r + 0.68069955*g + 0.10739696*b) ** (1/3)
    s = (0.08830246*r + 0.28171884*g + 0.62997870*b) ** (1/3)
    return (
        0.21045426*lms_l + 0.79361779*m - 0.00407205*s,
        1.97799850*lms_l - 2.42859221*m + 0.45059371*s,
        0.02590404*lms_l + 0.78277177*m - 0.80867577*s,
    )


class AdminRailTest(unittest.TestCase):
    def test_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.css"
            selector = '[data-kt-surface="rail"][data-kt-service="map"]'
            path.write_text(selector + " { --kt-brand: #fff; }")
            with self.assertRaises(ContrastError):
                parse_css([path], dark=False)

    def test_identity(self):
        self.assertEqual(set(re.findall(r'data-kt-service="([^"]+)"', CSS)), SERVICES)
        for a, b in combinations(sorted(SERVICES), 2):
            with self.subTest(a=a, b=b):
                self.assertGreaterEqual(math.dist(oklab(palette(a)["bg"]), oklab(palette(b)["bg"])), 0.08)

    def test_states(self):
        # hover와 누름은 밝히든 어둡게 하든 같은 방향으로 한 단계씩 눈에 띄게 바뀐다.
        for service in sorted(SERVICES):
            with self.subTest(service=service):
                bg, hover, press = (oklab(palette(service)[name])[0] for name in ("bg", "hover", "press"))
                self.assertGreaterEqual(abs(hover - bg), 0.04)
                self.assertGreaterEqual(abs(press - bg), abs(hover - bg) + 0.02)
                self.assertGreater((hover - bg) * (press - hover), 0)

    def test_contrast(self):
        # `:root`(밝은 화면)의 본문 면. 로그인은 이 면 위에 메뉴 색 단추를 놓는다.
        page = parse_color(re.search(r"--kt-surface-page:\s*([^;]+);", CSS)[1])
        for service in sorted(SERVICES):
            colors = palette(service)
            self.assertEqual(colors["muted"], parse_color("#e2e8f0"))

            def check(fg, bg, minimum=4.5):
                with self.subTest(service=service, fg=fg, bg=bg):
                    self.assertGreaterEqual(contrast_ratio(colors[fg], colors[bg]), minimum)

            for bg in ("bg", "hover", "press"):
                for fg in ("fg", "muted", "disabled", "destructive"):
                    check(fg, bg)
                for fg in ("icon", "focus", "border", "active-bg"):
                    check(fg, bg, 3)
            # 로그인 단추는 메뉴 색 그대로 밝은 화면 위에 놓인다.
            for bg in ("bg", "hover", "press"):
                self.assertGreaterEqual(contrast_ratio(colors[bg], page), 3)
            check("active-fg", "active-bg")
            check("destructive", "destructive-tint")
            for bg in ("destructive", "destructive-hover", "destructive-active"):
                check("destructive-foreground", bg)
                check(bg, "bg", 3)
