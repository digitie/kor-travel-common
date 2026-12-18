// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { OpsResources } from "../src/ops-contract.gen";
import { ResourceBoard } from "../src/ops-resource-board";

const at = "2026-12-13T13:20:00+09:00";
const data: OpsResources = {
  hosts: [{
    host: "node", cpu_pct: 0, load1: null, mem_used_bytes: 6000, mem_total_bytes: 8000,
    disks: [{ mount: "/", total_bytes: 10000, used_bytes: 4000 }],
    psi: { io_full_pct_2m: 7.4 }, sampled_at: at, source: "prometheus",
  }],
  containers: [{
    host: "node", name: "worker", cpu_pct: 140, mem_bytes: null, mem_limit_bytes: null,
    net_rx_bps: 0, net_tx_bps: null, state: null, health: null,
  }],
  db: { lock_waits: 0, long_transactions: [], dead_tuple_top: [], size_bytes: 3000000 },
  concurrency: [], run_queue: null, valkey: null,
};

it("관측된 0과 미수집 값을 구분하고 컨테이너의 여러 코어 사용량을 유지한다", () => {
  render(<ResourceBoard data={data} />);
  expect(screen.getByText("0.0%")).toBeTruthy();
  expect(screen.getByText("140.0%")).toBeTruthy();
  expect(screen.getByText("7.4%")).toBeTruthy();
  expect(screen.getByText(/PSI · 2분/)).toBeTruthy();
  expect(screen.getByLabelText("node 디스크 /").getAttribute("value")).toBe("0.4");
  expect(screen.getByText("등록된 제한이 없습니다.")).toBeTruthy();
  expect(screen.queryByText("Valkey")).toBeNull();
});

it("장애 원천의 이전 수치는 숨기고 나머지 원천은 표시한다", () => {
  render(<ResourceBoard data={data} meta={{ request_id: "r", duration_ms: 2, sources: [
    { name: "prometheus", status: "unavailable", checked_at: at },
    { name: "valkey", status: "unavailable", checked_at: at },
    { name: "dagster", status: "unavailable", checked_at: at },
  ] }} />);
  const notice = screen.getByText("prometheus").closest('[data-slot="ops-source-item"]');
  expect(notice?.classList.contains("flex-wrap")).toBe(true);
  expect(notice?.classList.contains("[overflow-wrap:anywhere]")).toBe(true);
  expect(notice?.textContent).toContain("확인 불가");
  expect(notice?.querySelector("time")).toBeTruthy();
  expect(screen.getByText("호스트 확인 불가")).toBeTruthy();
  expect(screen.queryByText("140.0%")).toBeNull();
  expect(screen.getByText("3.0 MB")).toBeTruthy();
  expect(screen.queryByText("등록된 제한이 없습니다.")).toBeNull();
  expect(screen.getByText("Valkey")).toBeTruthy();
});

it("다시 읽기 실패 때는 오래된 사용량 대신 재시도 동작을 보여 준다", () => {
  const retry = vi.fn();
  render(<ResourceBoard data={data} error="갱신 실패" onRetry={retry} />);
  expect(screen.queryByText("140.0%")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "다시 시도" }));
  expect(retry).toHaveBeenCalledOnce();
});

it("제공하지 않는 원천은 장애로 표시하지 않는다", () => {
  render(<ResourceBoard data={{ ...data, hosts: null, containers: null, concurrency: null }} />);
  expect(screen.queryByText(/확인 불가/)).toBeNull();
  expect(screen.queryByText("컨테이너")).toBeNull();
  expect(screen.getByText("PostgreSQL")).toBeTruthy();
});

it("PSI 두 시간 창과 미관측 표기를 구별한다", () => {
  const host = data.hosts![0]!;
  const { rerender } = render(<ResourceBoard data={{ ...data, hosts: [
    { ...host, psi: { io_some_avg10: 77.7, cpu_some_pct_2m: 1.1 } },
  ] }} />);
  expect(screen.getByText("77.7%")).toBeTruthy();
  expect(screen.getByText("1.1%")).toBeTruthy();
  rerender(<ResourceBoard data={{ ...data, hosts: [{ ...host, psi: {} }] }} />);
  expect(screen.queryByText(/PSI · 10초/)).toBeNull();
  expect(screen.getByText(/PSI.*확인 불가/)).toBeTruthy();
});

it("일부 미수집과 오래된 값을 구별하고 동명 컨테이너에 호스트를 붙인다", () => {
  const item = { ...data.containers![0]!, mem_bytes: 1, mem_limit_bytes: 2 };
  render(<ResourceBoard data={{ ...data, containers: [item, { ...item, host: "other" }] }}
    meta={{ request_id: "r", duration_ms: 2, sources: [
      { name: "prometheus", status: "stale", reason: "INCOMPLETE_SAMPLES", checked_at: at },
      { name: "postgres", status: "stale", checked_at: at },
    ] }} />);
  expect(screen.getByText(/일부 지표만/)).toBeTruthy();
  expect(screen.getByText(/오래된 표본/)).toBeTruthy();
  expect(screen.queryByText(/비워 두었습니다/)).toBeNull();
  expect(screen.getByLabelText("node worker 메모리")).toBeTruthy();
  expect(screen.getByLabelText("other worker 메모리")).toBeTruthy();
});

it("동명 컨테이너의 표본이 없는 호스트를 별도로 표시한다", () => {
  const item = data.containers![0]!;
  render(<ResourceBoard data={{ ...data, containers: [
    item, { ...item, host: "other", sampled: false },
  ] }} />);
  expect(screen.getByText("other · worker").parentElement?.textContent).toContain("최근 표본 없음");
  expect(screen.getAllByText("140.0%")).toHaveLength(1);
});

it("별도 디스크의 사용 가능 공간과 공유 네트워크를 표시한다", () => {
  const host = { ...data.hosts![0]!, disks: [
    { mount: "/", total_bytes: 100, used_bytes: 31, avail_bytes: 65 },
    { mount: "/mnt/media", total_bytes: null, used_bytes: null, avail_bytes: null },
  ] };
  const item = { ...data.containers![0]!, shared_network: true };
  const { rerender } = render(<ResourceBoard data={{ ...data, hosts: [host], containers: [item] }} />);
  expect(screen.getByText("사용 가능").textContent).toBe("사용 가능 65 B");
  expect(screen.getByText("65 B").classList.contains("whitespace-nowrap")).toBe(true);
  expect(screen.getByText("디스크 /mnt/media").textContent).toContain("최근 표본 없음");
  expect(screen.getByText("호스트 공유")).toBeTruthy();
  expect(screen.queryByText(/bit\/s/)).toBeNull();
  rerender(<ResourceBoard data={{ ...data, containers: [{ ...item, sampled: false }] }} />);
  expect(screen.getByText("앱별 표본 확인 불가")).toBeTruthy();
  expect(screen.getByText("CPU 사용률")).toBeTruthy();
  expect(screen.queryByText("140.0%")).toBeNull();
});

it.each([2, 3])("앱 대기 %i건과 공유 한도, 태그 및 풀 범위를 구분한다", (queued) => {
  render(<ResourceBoard data={{ ...data,
    run_queue: { queued, in_progress: 0, max_concurrent: 8, counts_scope: "app", limit_scope: "instance" },
    concurrency: [
      { key: "shared", scope: "instance", kind: "pool", active: 1, slots: 4, pending_steps: 0 },
      { key: "batch", scope: "app", kind: "tag", active: 0, slots: 1, pending_steps: 0 },
    ],
  }} />);
  expect(screen.getByText("앱 대기").nextElementSibling?.textContent).toBe(String(queued));
  expect(screen.getByText("공유 인스턴스 한도").nextElementSibling?.textContent).toBe("8");
  expect(screen.getByText(/공유 인스턴스 · 풀 · shared/)).toBeTruthy();
  expect(screen.getByText(/앱 · 태그 · batch/)).toBeTruthy();
});

it("입력에서 밝히지 않은 한도의 범위를 추정하지 않는다", () => {
  render(<ResourceBoard data={{ ...data, run_queue: { queued: 1, in_progress: 0, max_concurrent: 4 } }} />);
  expect(screen.getByText("범위 미확인 한도")).toBeTruthy();
});

it("좁은 화면에서 사용량과 총량은 따로 접고 각 숫자와 단위는 함께 표시한다", () => {
  const host = { ...data.hosts![0]!, mem_used_bytes: 8_600_000_000, mem_total_bytes: 16_000_000_000 };
  const worker = { ...data.containers![0]!, mem_bytes: 8_000_000_000_000_000, mem_limit_bytes: null };
  render(<ResourceBoard data={{ ...data, hosts: [host], containers: [worker] }} />);

  const meter = screen.getByRole("meter", { name: "node 메모리" });
  const capacity = meter.closest('[data-slot="ops-meter"]')!;
  expect(capacity.textContent).toBe("8.6 GB / 16.0 GB");
  expect(meter.getAttribute("value")).toBe("0.5375");
  expect(Array.from(capacity.querySelectorAll(".whitespace-nowrap"), (part) => part.textContent))
    .toEqual(["8.6 GB", "16.0 GB"]);
  expect(screen.getByText("8,000.0 TB").classList.contains("whitespace-nowrap")).toBe(true);
  expect(screen.getByText("메모리 / 한도").nextElementSibling?.textContent).toBe("8,000.0 TB / —");
  expect(screen.queryByRole("meter", { name: "node worker 메모리" })).toBeNull();
  const board = meter.closest('[data-slot="resource-board"]')!;
  expect(board.classList.contains("@container/resource-board")).toBe(true);
  expect(board.className).toContain("[&_[data-slot=ops-meter]]:flex-wrap");
  expect(screen.getByText("메모리 / 한도").closest("dl")!.className)
    .toContain("@max-[16rem]/resource-board:grid-cols-1");
});
