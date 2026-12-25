// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { act, fireEvent, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { createStatStrip } from "../src/stat-strip.js";
import { createDetailList } from "../src/detail-list.js";
import { createStatusBadges } from "../src/status-badge.js";
import { createEmptyFilter } from "../src/empty-filter.js";
import { createJsonViewer } from "../src/json-viewer.js";
import { createConfirmDialog, TriggerConfirm } from "../src/confirm-dialog.js";
import { useClipboardCopy } from "../src/copy-button.js";
import { HelpTip } from "../src/help-tip.js";
import { SelectableRow, SelectableRowGroup } from "../src/selectable-row.js";
import { createAppErrorPanel } from "../src/app-error-panel.js";

const links = { Link: (props: React.ComponentProps<"a">) => <a {...props} />, HelpTip };
const copy = {
  NULL_GLYPH: "—",
  CopyButton: ({ value }: { value: string }) => <button>{value}</button>,
};
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("통계는 0과 누락·로딩을 구분하고 링크와 단위를 유지한다", () => {
  const Strip = createStatStrip({ ...links, formatCount: (n) => (n == null ? "—" : String(n)) });
  render(
    <Strip
      items={[
        { label: "값", value: 0, unit: "건", href: "/jobs" },
        { label: "대기", value: 4, loading: true, unit: "명" },
        { label: "없음", value: null, unit: "개" },
      ]}
    />,
  );
  expect(screen.getByRole("link")).toHaveAttribute("href", "/jobs");
  expect(screen.getByText("0")).toBeVisible();
  expect(screen.getAllByText("—")).toHaveLength(2);
  expect(screen.getByText("건")).toBeVisible();
  expect(screen.queryByText(/^(명|개)$/)).toBeNull();
});
it("통계의 여백과 선은 앱이 격자나 칸을 넘기면 앱의 것이다", () => {
  const formatCount = (n: number | null) => String(n);
  const items = [{ label: "값", value: 0 }, { label: "대기", value: 4 }];
  const Own = createStatStrip({ ...links, formatCount, classes: { grid: "app-grid" } });
  const Tinted = createStatStrip({ ...links, formatCount, classes: { divider: "[&>*]:border-app-line" } });
  const { container } = render(<><Own items={items} /><Tinted items={items} /><Tinted items={items} framed /></>);
  const [own, open, framed] = Array.from(container.querySelectorAll("dl"));
  expect(own!.className).toBe("app-grid");
  expect(own!.firstElementChild).toHaveClass("first:pl-0");
  expect(open).toHaveClass("[&>*]:border-app-line", "gap-x-8");
  expect(open).not.toHaveClass("[&>*]:border-border");
  expect(open!.firstElementChild).not.toHaveClass("first:pl-0");
  expect(framed).toHaveClass("overflow-clip", "px-4", "py-4");
  expect(framed).not.toHaveClass("[clip-path:inset(-100vmax_-100vmax_-100vmax_-0.5rem)]");
  expect(framed!.firstElementChild).toHaveClass("before:border-inherit");
});
it("상세 목록은 원시 값만 복사하고 빈 링크를 만들지 않는다", () => {
  const Details = createDetailList({ ...links, ...copy });
  render(
    <Details
      layout="inline"
      items={[
        { label: "값", value: 0, copyable: true },
        { label: "누락", value: "", href: "/hidden", copyable: true },
        { label: "요소", value: <i>문자</i>, copyable: true },
      ]}
    />,
  );
  expect(screen.getByRole("button")).toHaveTextContent("0");
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.getByText("—").closest("dl")?.querySelectorAll(":scope > dd")).toHaveLength(3);
});
it("일반 JSON은 표시 문자열과 복사 값이 같다", () => {
  const Viewer = createJsonViewer(copy);
  const { container } = render(<Viewer value={'{"a":0}'} copyable />);
  expect(screen.getByRole("button").textContent).toBe(JSON.stringify({ a: 0 }, null, 2));
  expect(container.querySelector("pre")?.textContent).toBe(screen.getByRole("button").textContent);
});
it("상태 사전과 HTTP 톤은 소비자가 정한다", () => {
  const { LiveBadge, HttpStatusBadge } = createStatusBadges({
    Badge: ({ statusTone, ...props }) => <span {...props} data-test={statusTone} />,
    NULL_GLYPH: "—",
    statusLabel: () => "연결",
    toneFor: () => "success",
    httpStatusTone: () => "warning",
  });
  render(
    <>
      <LiveBadge state="live" />
      <HttpStatusBadge code={429} />
    </>,
  );
  expect(screen.getByRole("status")).toHaveTextContent("연결");
  expect(screen.getByText("429")).toHaveAttribute("data-tone", "warning");
});
it("명시적 필터 라벨은 선택지와 힌트를 접근명에서 제외한다", () => {
  const { FilterField, EmptyState } = createEmptyFilter({ separateLabel: true });
  render(
    <>
      <FilterField htmlFor="r" label="노선" hint="선택">
        <select id="r">
          <option>서울</option>
        </select>
      </FilterField>
      <EmptyState title="없음" action={<button>해제</button>} />
    </>,
  );
  expect(screen.getByRole("combobox", { name: "노선" })).toBeVisible();
  expect(screen.getByRole("button")).toHaveTextContent("해제");
});
it("비활성 행은 키보드 이동과 선택에서 제외한다", () => {
  const select = vi.fn();
  render(
    <SelectableRowGroup>
      <SelectableRow selected onSelect={select}>
        가
      </SelectableRow>
      <SelectableRow disabled selected={false} onSelect={select}>
        나
      </SelectableRow>
      <SelectableRow selected={false} onSelect={select}>
        다
      </SelectableRow>
    </SelectableRowGroup>,
  );
  const [first, disabled, last] = screen.getAllByRole("option");
  first!.focus();
  fireEvent.keyDown(first!, { key: "ArrowDown" });
  expect(last).toHaveFocus();
  fireEvent.click(disabled!);
  fireEvent.keyDown(last!, { key: "Enter" });
  expect(select).toHaveBeenCalledTimes(1);
});
it("복사 미지원·거부와 성공 표시 시간을 구분한다", async () => {
  vi.useFakeTimers();
  vi.stubGlobal("isSecureContext", false);
  const writeText = vi.fn().mockRejectedValueOnce(new Error()).mockResolvedValueOnce(undefined);
  vi.stubGlobal("navigator", { clipboard: { writeText } });
  const { result } = renderHook(() => useClipboardCopy("값", { failureDuration: 4000 }));
  await act(() => result.current.copy());
  expect(result.current.state).toBe("unsupported");
  expect(writeText).not.toHaveBeenCalled();
  vi.stubGlobal("isSecureContext", true);
  await act(() => result.current.copy());
  expect(result.current.state).toBe("error");
  await act(() => result.current.copy());
  expect(result.current.copied).toBe(true);
  act(() => {
    vi.advanceTimersByTime(1200);
  });
  expect(result.current.state).toBe("idle");
});
it("도움말 클릭과 Escape는 팝오버를 열고 닫는다", async () => {
  render(<HelpTip label="상태">설명</HelpTip>);
  fireEvent.click(screen.getByRole("button", { name: "도움말: 상태" }));
  expect(await screen.findByRole("dialog")).toHaveTextContent("설명");
  fireEvent.keyDown(document, { key: "Escape" });
  expect(screen.queryByRole("dialog")).toBeNull();
});
it("키보드로 연 확인창은 취소에 먼저 포커스하고 Enter로 거절한다", async () => {
  const user = userEvent.setup();
  const { ConfirmDialogProvider, useConfirm } = createConfirmDialog(
    ({ children, onClick }) => <button onClick={onClick}>{children}</button>,
    false,
  );
  const answer = vi.fn();
  function Launcher() {
    const confirm = useConfirm();
    return (
      <button onClick={async () => answer(await confirm({
        title: "삭제할까요?", description: "되돌릴 수 없습니다.", confirmLabel: "삭제",
        destructive: true, cancelLabel: "돌아가기",
      }))}>열기</button>
    );
  }
  render(<ConfirmDialogProvider><Launcher /></ConfirmDialogProvider>);
  await user.tab();
  await user.keyboard("{Enter}");
  expect(await screen.findByRole("button", { name: "돌아가기" })).toHaveFocus();
  await user.keyboard("{Enter}");
  expect(answer).toHaveBeenCalledExactlyOnceWith(false);
  expect(screen.queryByRole("alertdialog")).toBeNull();
});
it("연속 확인은 앞 요청을 취소하고 마지막 요청만 승인한다", async () => {
  const { ConfirmDialogProvider, useConfirm } = createConfirmDialog(
    ({ children, onClick }) => <button onClick={onClick}>{children}</button>,
    false,
  );
  const { result } = renderHook(() => useConfirm(), { wrapper: ConfirmDialogProvider });
  const ask = () => result.current({ title: "작업", description: "설명", confirmLabel: "보관" });
  let a!: Promise<boolean>, b!: Promise<boolean>;
  act(() => {
    a = ask();
    b = ask();
  });
  await expect(a).resolves.toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "보관" }));
  await expect(b).resolves.toBe(true);
});
it("트리거 확인창은 호출자의 비활성 조건과 추가 입력을 유지한다", () => {
  const submit = vi.fn();
  render(
    <TriggerConfirm
      title="작업"
      description="설명"
      trigger={<button>열기</button>}
      footer={() => (
        <button disabled onClick={submit}>
          실행
        </button>
      )}
    >
      <input aria-label="이름" />
    </TriggerConfirm>,
  );
  fireEvent.click(screen.getByText("열기"));
  expect(screen.getByLabelText("이름")).toBeVisible();
  fireEvent.click(screen.getByText("실행"));
  expect(submit).not.toHaveBeenCalled();
});
it("오류 화면의 재시도와 뒤로 가기는 주입한 복구 정책을 사용한다", () => {
  const retry = vi.fn(),
    goBack = vi.fn();
  const Panel = createAppErrorPanel({
    Button: ({ onClick, children }) => <button onClick={onClick}>{children}</button>,
    useRecovery: () => ({ recoverable: true, details: "id", retry, goBack }),
  });
  render(<Panel error={new Error()} />);
  fireEvent.click(screen.getByText("다시 시도"));
  fireEvent.click(screen.getByText("이전 화면"));
  expect(retry).toHaveBeenCalledOnce();
  expect(goBack).toHaveBeenCalledOnce();
});
