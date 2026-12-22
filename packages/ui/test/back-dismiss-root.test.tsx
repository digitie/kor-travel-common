// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, render, screen } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import { BackDismissRoot, useBackDismiss } from "../src/back-dismiss";

afterEach(() => { vi.unstubAllEnvs(); vi.restoreAllMocks(); });

function Panel() {
  useBackDismiss({ open: true, onDismiss: () => {} });
  return <p>상세</p>;
}

// 경고와 루트의 상태는 문서가 끝날 때까지 남으므로 다른 시험과 파일을 나눈다.
it("루트가 첫 화면과 함께 연결됐으면 개발 모드에서도 알리지 않는다", async () => {
  vi.stubEnv("NODE_ENV", "development");
  const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
  const app = <><BackDismissRoot /><Panel /></>;
  const container = document.body.appendChild(document.createElement("div"));
  container.innerHTML = renderToString(app);
  render(app, { container, hydrate: true });
  await act(() => new Promise<void>(resolve => setTimeout(resolve, 40)));
  expect(screen.getByText("상세")).toBeInTheDocument();
  expect(history.state.ktBack.above).toBe(1);
  expect(warn).not.toHaveBeenCalled();
});
