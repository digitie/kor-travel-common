// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { render, screen } from "@testing-library/react";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { KstTime, formatDurationMs, formatKst } from "../src/ops-time";

const originalTz = process.env.TZ;
beforeAll(() => { process.env.TZ = "America/Los_Angeles"; });
afterAll(() => { process.env.TZ = originalTz; });

describe("KST 시각", () => {
  it("실행 환경 시간대와 무관하게 KST로 보인다(날짜 경계 포함)", () => {
    expect(new Date("2026-12-31T15:30:00Z").getHours()).not.toBe(0);
    expect(formatKst("2026-12-31T15:30:00Z")).toBe("2027-01-01 00:30:00");
    expect(formatKst("2026-12-12T10:15:02.114+09:00")).toBe("2026-12-12 10:15:02");
    expect(formatKst(Date.UTC(2026, 0, 1, 0, 0, 0))).toBe("2026-01-01 09:00:00");
  });

  it("상대 시각은 절대 시각(KST)을 title로 함께 둔다", () => {
    render(<KstTime value="2026-12-12T10:12:00+09:00" relative now={new Date("2026-12-12T10:15:30+09:00")} />);
    const node = screen.getByText("3분 전");
    expect(node.tagName).toBe("TIME");
    expect(node).toHaveAttribute("title", "2026-12-12 10:12:00 KST");
    expect(node).toHaveAttribute("datetime", "2026-12-12T01:12:00.000Z");
  });

  it("미래 상대 시각과 1분 미만", () => {
    const now = new Date("2026-12-12T10:00:00+09:00");
    render(<><KstTime value="2026-12-12T12:00:00+09:00" relative now={now} /><KstTime value="2026-12-12T09:59:30+09:00" relative now={now} /></>);
    expect(screen.getByText("2시간 후")).toBeInTheDocument();
    expect(screen.getByText("방금")).toBeInTheDocument();
  });

  it.each([null, undefined, "", "not-a-date"])("값이 없거나 틀리면 `—`(%s)", (value) => {
    const { container } = render(<KstTime value={value} relative />);
    expect(container.textContent).toBe("—");
    expect(container.querySelector("time")).toBeNull();
  });
});

describe("지속 시간", () => {
  it.each([
    [null, "—"], [-1, "—"], [Number.NaN, "—"], [0, "0ms"], [850, "850ms"], [1234, "1.2초"], [9999, "9.9초"],
    [42_000, "42초"], [60_000, "1분"], [184_000, "3분 4초"], [7_500_000, "2시간 5분"], [97_200_000, "1일 3시간"],
  ])("%s → %s", (ms, text) => {
    expect(formatDurationMs(ms as number | null)).toBe(text);
  });
});
