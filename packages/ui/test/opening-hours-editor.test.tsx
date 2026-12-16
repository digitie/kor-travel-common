// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { OpeningHoursEditor } from "../src/opening-hours-editor.js";

it("휴게·익일 마감·오류 복구를 편집하며 원본의 예외일은 유지한다", () => {
  const change = vi.fn(),
    error = vi.fn();
  const special_days = [{ date: "2026-12-25", is_closed: true }];
  render(
    <OpeningHoursEditor
      defaultValue={{ periods: [], partial: false, special_days }}
      onChange={change}
      onErrorChange={error}
    />,
  );
  const click = (name: RegExp) =>
    fireEvent.click(screen.getByRole("button", { name }));
  click(/금요일/);
  click(/^영업$/);
  expect(error).toHaveBeenLastCalledWith(expect.any(String));
  const fill = (label: string, value: string) =>
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  fill("금요일 1구간 시작", "20:00");
  fill("금요일 1구간 종료", "02:00");
  expect(screen.getByRole("button", { name: /토요일 미확인/ })).toBeVisible();
  fireEvent.click(screen.getByRole("checkbox"));
  fill("금요일 1구간 종료", "06:00");
  expect(
    screen.getByRole("button", { name: /토요일 전날부터 06:00까지/ }),
  ).toBeVisible();
  fill("금요일 1구간 종료", "02:00");
  expect(change).toHaveBeenLastCalledWith(
    expect.objectContaining({
      special_days,
      periods: [
        { open: { day: 5, time: "2000" }, close: { day: 6, time: "0200" } },
      ],
    }),
  );
  expect(
    screen.getByRole("button", { name: /토요일 휴무/ }),
  ).toBeInTheDocument();
  click(/시간대 추가/);
  fill("금요일 2구간 시작", "21:00");
  fill("금요일 2구간 종료", "22:00");
  expect(screen.getByRole("alert")).toHaveTextContent("겹칩니다");
  click(/2구간 삭제/);
  expect(error).toHaveBeenLastCalledWith(null);
  click(/토요일/);
  click(/^24시간$/);
  expect(screen.getByRole("alert")).toHaveTextContent("겹칩니다");
  click(/^휴무$/);
  expect(error).toHaveBeenLastCalledWith(null);
});

it("마지막 구간을 지우면 빈 요일은 모두 미확인으로 돌아간다", () => {
  const change = vi.fn();
  render(
    <OpeningHoursEditor
      defaultValue={{
        partial: false,
        periods: [
          { open: { day: 5, time: "2000" }, close: { day: 6, time: "0200" } },
        ],
      }}
      onChange={change}
      onErrorChange={vi.fn()}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: /금요일/ }));
  fireEvent.click(screen.getByRole("button", { name: /1구간 삭제/ }));
  expect(change).toHaveBeenLastCalledWith(null);
  expect(screen.getByRole("button", { name: /토요일 미확인/ })).toBeVisible();
  expect(screen.getByRole("checkbox")).toBeChecked();
});
