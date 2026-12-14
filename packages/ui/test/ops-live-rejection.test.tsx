// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import { OpsLiveRejection } from "../src/ops-screen-parts";

it("재연결에는 표시하지 않고 영구 거부일 때만 새로고침을 안내한다", () => {
  const view = render(<OpsLiveRejection reason="reconnecting" />);
  expect(view.queryByRole("status")).toBeNull();
  view.rerender(<OpsLiveRejection reason="error:SCOPE_DENIED" />);
  expect(view.getByRole("status").textContent).toMatch(/SCOPE_DENIED.*새로고침/);
  view.rerender(<OpsLiveRejection reason="error:https://test.invalid/?key=PRIVATE" />);
  expect(view.getByRole("status").textContent).not.toContain("PRIVATE");
  view.rerender(<OpsLiveRejection reason={null} />);
  expect(view.queryByRole("status")).toBeNull();
});
