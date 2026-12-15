// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { createRef } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { MAP_MARKERS, clusterBubbleFontSize, clusterBubbleText } from "../src/map-markers.js";
import {
  MapClusterBubble, MapOverlapPicker, MapTileNotice, focusClusterCanvas, mapTileState,
  sumClusterCounts, updateClusterBubble,
} from "../src/map-presentation.js";

describe("지도 묶음", () => {
  it("서버 묶음과 개별 지점의 원래 건수를 더한다", () => {
    const leaves = [{ properties: { count: 200 } }, { properties: { count: 40 } }, { properties: null }];
    expect(sumClusterCounts(leaves, leaf => leaf.properties ? leaf.properties.count : 1)).toBe(241);
    expect(sumClusterCounts([], () => 1)).toBe(0);
  });

  it.each([null, undefined, "5", 0, -1, 1.5, NaN, Infinity, Number.MAX_SAFE_INTEGER])(
    "불확실한 건수나 합계 초과는 부분 합계를 노출하지 않는다 (%s)", value => {
      expect(sumClusterCounts([1, value], item => item)).toBeNull();
    },
  );

  it("DOM과 React가 같은 치수·축약을 쓰며 접근 가능한 이름에는 전체 수량을 남긴다", () => {
    const props = { count: 12345, unit: "건", label: (text: string) => "도로 " + text + " 확대" };
    render(<><MapClusterBubble {...props} /><button type="button" data-slot="region-marker">임시</button></>);
    const react = screen.getByRole("img", { name: "도로 12345건 확대" });
    const element = screen.getByRole("button");
    const click = vi.fn();
    element.addEventListener("click", click);
    element.focus();
    updateClusterBubble(element, props);
    const text = clusterBubbleText(props.count, props.unit);
    for (const node of [element, react]) {
      expect(node).toHaveTextContent(text);
      expect(node).toHaveAccessibleName("도로 12345건 확대");
      expect(node).toHaveAttribute("data-feature-count", "12345");
      expect(node.style.width).toBe(String(MAP_MARKERS.clusterSize) + "px");
      expect(node.style.height).toBe(node.style.width);
      expect(node.style.fontSize).toBe(String(clusterBubbleFontSize(text)) + "px");
    }
    updateClusterBubble(element, { count: props.count });
    expect(element).toHaveAccessibleName("12345곳");
    expect(element).toHaveAttribute("data-kt-map-bubble");
    expect(react).toHaveAttribute("data-kt-map-bubble");
    expect(element).toHaveAttribute("data-slot", "region-marker");
    expect(element).toHaveFocus();
    element.click();
    expect(click).toHaveBeenCalledOnce();
  });

  it("확대가 지연되어 초점이 바뀌면 빼앗지 않고 버튼 제거 전에는 캔버스로 넘긴다", () => {
    const { container, rerender } = render(<><canvas tabIndex={0} />
      <button aria-label="두 곳 확대"><MapClusterBubble count={2} decorative /></button><input /></>);
    const canvas = container.querySelector("canvas")!;
    const button = screen.getByRole("button");
    expect(button.firstChild).toHaveAttribute("aria-hidden", "true");
    screen.getByRole("textbox").focus();
    expect(focusClusterCanvas(button, canvas)).toBe(false);
    expect(screen.getByRole("textbox")).toHaveFocus();
    button.focus();
    expect(focusClusterCanvas(button, null)).toBe(false);
    expect(focusClusterCanvas(button, canvas)).toBe(true);
    rerender(<><canvas tabIndex={0} /></>);
    expect(canvas).toHaveFocus();
  });
});

describe("겹친 지점", () => {
  const items = [{ id: 2, name: "같은 이름" }, { id: 5, name: "같은 이름" }];
  const props = {
    items, itemKey: (item: typeof items[number]) => item.id,
    renderItem: (item: typeof items[number]) => item.name,
  };

  it("이름이 같아도 선택한 원본을 한 번만 전달하고 지도 클릭과 구분한다", async () => {
    const select = vi.fn();
    const dismiss = vi.fn();
    const background = vi.fn();
    const list = createRef<HTMLDivElement>();
    render(<div onClick={background}>
      <MapOverlapPicker {...props} listRef={list} onSelect={select} onDismiss={dismiss} />
    </div>);
    expect(screen.getByRole("group")).toHaveAccessibleName("겹친 지점 2건");
    const rows = screen.getAllByRole("button", { name: "같은 이름" });
    expect(list.current).toContainElement(rows[0]!);
    rows[1]!.focus();
    await userEvent.keyboard("{Enter}");
    expect(select).toHaveBeenCalledOnce();
    expect(select.mock.calls[0]![0]).toBe(items[1]);
    expect(dismiss).not.toHaveBeenCalled();
    expect(background).not.toHaveBeenCalled();
  });

  it("선택할 수 없는 지점은 집계에 남기고 키보드 순서에서 제외한다", async () => {
    const select = vi.fn();
    render(<MapOverlapPicker {...props} onSelect={select} onDismiss={vi.fn()} isDisabled={item => item.id === 2} />);
    const [disabled, enabled] = screen.getAllByRole("button");
    expect(disabled).toBeDisabled();
    expect(screen.getByRole("group")).toHaveAccessibleName("겹친 지점 2건");
    await userEvent.click(disabled!);
    expect(select).not.toHaveBeenCalled();
    await userEvent.tab();
    expect(enabled).toHaveFocus();
  });

  it("지도 팝업 내부 닫기 버튼의 Escape만 처리하고 재렌더 뒤에도 최신 콜백을 쓴다", () => {
    const opener = document.createElement("button");
    const dismiss = vi.fn();
    const stale = vi.fn();
    const view = (onDismiss: () => void, empty = false) => <section>
      <button>닫기</button>
      <MapOverlapPicker {...props} items={empty ? [] : items} opener={opener}
        popupRoot={node => node.parentElement} onDismiss={onDismiss} onSelect={vi.fn()} />
    </section>;
    const { container, rerender } = render(view(stale));
    container.append(opener);
    rerender(view(dismiss));
    fireEvent.keyDown(opener, { key: "Escape" });
    expect(dismiss).not.toHaveBeenCalled();
    const close = screen.getByRole("button", { name: "닫기" });
    close.focus();
    fireEvent.keyDown(close, { key: "Escape", isComposing: true });
    expect(dismiss).not.toHaveBeenCalled();
    fireEvent.keyDown(close, { key: "Escape" });
    expect(opener).toHaveFocus();
    expect(stale).not.toHaveBeenCalled();
    rerender(view(dismiss, true));
    expect(screen.queryByRole("group")).toBeNull();
    fireEvent.keyDown(close, { key: "Escape" });
    expect(dismiss).toHaveBeenCalledOnce();
  });
});

describe("배경 타일 상태", () => {
  it("화면 밖 오류와 중복 타일을 제외하고 정책별로 부분 실패를 구분한다", () => {
    const failed = new Map([["a", new Error("표시 금지")], ["outside", new Error()]]);
    const idle = { type: "idle", tiles: ["a", "a", "b"], failed } as const;
    const visible = mapTileState(null, { ...idle, policy: "any" });
    expect(visible).toEqual({ visible: true, failures: 1 });
    expect(mapTileState(null, { ...idle, policy: "all" })).toEqual({ visible: false, failures: 1 });
    expect(mapTileState(visible, { ...idle, policy: "all", tiles: [] })).toBe(visible);
    expect(mapTileState(null, { ...idle, policy: "all", failed: new Set(["a", "b"]) }).visible).toBe(true);
    failed.delete("a");
    expect(mapTileState(visible, { ...idle, policy: "any" })).toEqual({ visible: false, failures: 0 });
  });

  it("임계치 이후에만 안내하고 재시도는 명시적으로 요청할 때만 실행한다", async () => {
    const failure = { type: "failure", threshold: 2 } as const;
    const first = mapTileState(null, failure);
    const retry = vi.fn();
    const { rerender } = render(<MapTileNotice state={first} onRetry={retry} />);
    expect(screen.queryByRole("status")).toBeNull();
    const second = mapTileState(first, failure);
    rerender(<MapTileNotice state={second} onRetry={retry} retryDisabled />);
    const disabled = screen.getByRole("button", { name: "다시 시도" });
    expect(disabled).toBeDisabled();
    await userEvent.click(disabled);
    expect(retry).not.toHaveBeenCalled();
    const mapClick = vi.fn();
    rerender(<div onClick={mapClick}><MapTileNotice state={second} message="배경 지도 오류" onRetry={retry} /></div>);
    expect(screen.getByRole("status")).toHaveTextContent("배경 지도 오류");
    expect(retry).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "다시 시도" }));
    expect(retry).toHaveBeenCalledOnce();
    expect(mapClick).not.toHaveBeenCalled();
    rerender(<MapTileNotice state={mapTileState(second, { type: "reset" })} />);
    expect(screen.queryByRole("status")).toBeNull();
  });
});
