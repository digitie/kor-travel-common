// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { OpeningHoursList } from "../src/opening-hours.js";

it("토요일 01시 현재 영업과 주간 휴무를 함께 표시하고 06시 경계도 서버 표기를 따른다", () => {
  const week = [
    { label: "금요일", value: "20:00 ~ 다음 날 02:00" },
    { label: "토요일", value: "휴무" },
  ] as const;
  const { rerender } = render(
    <OpeningHoursList today={{ label: "오늘 01:00", value: "영업 중" }} week={week} />,
  );
  const panel = screen.getByRole("region", { name: "영업시간" });
  expect(panel).toHaveAttribute("data-slot", "opening-hours-list");
  const today = panel.querySelector('[data-slot="opening-hours-today"]');
  expect(today?.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  expect(today?.querySelector("dd")).toHaveClass("text-kt-lg", "font-semibold");
  const weekly = within(screen.getByLabelText("주간 영업시간"));
  for (const term of weekly.getAllByRole("term")) {
    expect(term.parentElement).toHaveClass("grid-cols-[min(4em,30%)_minmax(0,1fr)]");
  }
  expect(within(panel).getAllByRole("definition").map((el) => el.textContent)).toEqual([
    "영업 중", "20:00 ~ 다음 날 02:00", "휴무",
  ]);
  rerender(
    <OpeningHoursList
      today={{ label: "오늘 01:00", value: "영업 중" }}
      week={[{ label: "금요일", value: "20:00 ~ 다음 날 06:00" }, { label: "토요일", value: "00:00 ~ 06:00" }]}
    />,
  );
  expect(screen.queryByText("휴무")).toBeNull();
  expect(screen.getByText("00:00 ~ 06:00")).toBeVisible();
});

it("주간·예외일·출처별 부분 정보를 원문과 순서대로 보존한다", () => {
  const text = "09:00 ~ 종료 미제공\n<em>사전 문의</em>";
  render(
    <OpeningHoursList
      label="박물관 관람시간"
      week={[{ label: "평일", value: "09:00 ~ 18:00" }]}
      exceptions={[{ label: "12월 25일", value: "특별 개관 10:00 ~ 14:00" }]}
      sources={[
        { label: "공휴일", value: text, source: "박물관" },
        { label: "공휴일", value: null, source: "지자체" },
      ]}
    />,
  );
  const panel = screen.getByRole("region", { name: "박물관 관람시간" });
  expect(panel).toHaveClass("min-w-0", "[overflow-wrap:anywhere]");
  expect(within(panel).getAllByRole("term").map((el) => el.textContent)).toEqual([
    "평일", "12월 25일", "공휴일", "공휴일",
  ]);
  expect(within(screen.getByLabelText("예외일")).getByText("특별 개관 10:00 ~ 14:00")).toBeVisible();
  const source = within(screen.getByLabelText("출처별 안내"));
  const [first, second] = source.getAllByRole("definition");
  expect(first?.firstChild?.textContent).toBe(text);
  expect(first).toHaveClass("whitespace-pre-wrap");
  expect(first).toHaveTextContent("출처 박물관");
  expect(second).toHaveTextContent("미제공");
  expect(second).toHaveTextContent("출처 지자체");
  expect(panel.querySelector("em")).toBeNull();
  expect(screen.queryByText("휴무")).toBeNull();
});

it("정보가 없으면 영역을 생략하고 출처 원문만 있어도 오늘 요약을 만들지 않는다", () => {
  const { rerender } = render(<OpeningHoursList today={null} week={[]} />);
  expect(screen.queryByRole("region")).toBeNull();
  rerender(<OpeningHoursList sources={[{ label: "관람 안내", value: "월요일 휴관" }]} />);
  expect(screen.getByText("월요일 휴관")).toBeVisible();
  expect(screen.queryByText("오늘")).toBeNull();
  expect(screen.queryByText("주간 영업시간")).toBeNull();
  expect(screen.queryByText("예외일")).toBeNull();
});
