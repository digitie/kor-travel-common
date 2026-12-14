// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// @vitest-environment node
// 실시간 채널 클라이언트 프로토콜(설계 §5.3~§5.10)을 가짜 WebSocket·가짜 timer로 시험한다.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { OpsLivePollData } from "../src/ops-contract";
import { OpsLiveClient, type OpsLiveClientOptions, type OpsLiveDocument, type OpsLiveSocket } from "../src/ops-live-client";

type Frame = Record<string, unknown> & { type: string };

class FakeSocket implements OpsLiveSocket {
  static all: FakeSocket[] = [];
  onopen: OpsLiveSocket["onopen"] = null;
  onmessage: OpsLiveSocket["onmessage"] = null;
  onclose: OpsLiveSocket["onclose"] = null;
  onerror: OpsLiveSocket["onerror"] = null;
  sent: Frame[] = [];
  closed: { code?: number; reason?: string } | null = null;
  constructor(public url: string, public protocols: string[]) {
    FakeSocket.all.push(this);
  }
  send(data: string) { this.sent.push(JSON.parse(data) as Frame); }
  close(code?: number, reason?: string) { this.closed = { code, reason }; }
  open() { this.onopen?.({}); }
  receive(message: unknown) { this.onmessage?.({ data: JSON.stringify(message) }); }
  serverClose(code: number) { this.onclose?.({ code }); }
}

const last = () => FakeSocket.all[FakeSocket.all.length - 1]!;
const flush = () => vi.advanceTimersByTimeAsync(0);
// timer를 돌린 뒤 비동기 ticket 발급(microtask)까지 끝낸다.
async function advance(ms: number) {
  await vi.advanceTimersByTimeAsync(ms);
  await flush();
}
// 서버 hb(15초)를 흉내 내며 시간을 보낸다.
async function withHeartbeats(ms: number) {
  for (let spent = 0; spent < ms; spent += 15_000) {
    await advance(Math.min(15_000, ms - spent));
    last().receive({ type: "hb", server_time: "", delivered_through: {} });
  }
}

function hello(ledger = "L1") {
  return {
    type: "hello", conn_id: "c", ledger_id: ledger, server_time: "", lease_expires_at: "", hb_interval_ms: 15_000,
    max_frame_bytes: 65_536, replay: { purged_through: "0", max_events: 1000 }, topics_allowed: [],
  };
}
function event(subId: string, key: string, seq: string | null, topic = "dagster.run") {
  return { type: "event", sub_ids: [subId], topic, key, seq, ts: "", kind: "run.status_changed", v: 1, data: {} };
}
function subscribeFrames(socket: FakeSocket) {
  return socket.sent.filter((frame) => frame.type === "subscribe") as Array<{ subs: Array<Record<string, unknown>> }>;
}
function lastSubscribe(socket: FakeSocket) {
  const frames = subscribeFrames(socket);
  return frames[frames.length - 1]!.subs;
}

function setup(over: Partial<OpsLiveClientOptions> = {}) {
  const events: Array<[string, string | null, string]> = [];
  const resets: Array<{ name: string; reason: string; resume: (since: string) => void }> = [];
  const states: string[] = [];
  let ticket = 0;
  const client = new OpsLiveClient({
    url: "wss://api.test/v1/ops/live",
    getTicket: async () => `kt1.t${++ticket}.sig`,
    subs: [{ name: "runs", topic: "dagster.run", since: "100" }, { name: "host", topic: "metrics.host" }],
    onEvent: (name, e) => events.push([name, e.seq, e.key]),
    onReset: (name, reason, resume) => resets.push({ name, reason, resume }),
    onStateChange: (state) => states.push(state),
    WebSocket: FakeSocket,
    random: () => 0.5,
    document: null,
    ...over,
  });
  return { client, events, resets, states };
}

async function connected(over: Partial<OpsLiveClientOptions> = {}, ledger = "L1") {
  const ctx = setup(over);
  ctx.client.start();
  await flush();
  last().open();
  last().receive(hello(ledger));
  return ctx;
}

beforeEach(() => {
  FakeSocket.all = [];
  vi.useFakeTimers();
});
afterEach(() => {
  vi.useRealTimers();
});

describe("연결·구독", () => {
  it("하위 프로토콜에 ticket을 싣고 hello 뒤 구독 프레임을 보낸다", async () => {
    const { client, states } = await connected();
    expect(last().url).toBe("wss://api.test/v1/ops/live");
    expect(last().protocols).toEqual(["kt-ops-live.v1", "kt1.t1.sig"]);
    expect(subscribeFrames(last())).toEqual([{
      type: "subscribe", id: "r1",
      subs: [{ sub_id: "runs#1", topic: "dagster.run", since: "100" }, { sub_id: "host#2", topic: "metrics.host" }],
    }]);
    expect(states).toEqual(["connecting", "live"]);
    expect(client.state).toBe("live");
  });

  it("(구독, topic, key)별 seq를 BigInt로 비교해 중복·옛 이벤트를 버린다", async () => {
    const { events } = await connected();
    const ws = last();
    ws.receive(event("runs#1", "k1", "101"));
    ws.receive(event("runs#1", "k1", "101"));
    ws.receive(event("runs#1", "k2", "9"));
    ws.receive(event("runs#1", "k2", "10"));
    ws.receive(event("runs#1", "k2", "9"));
    ws.receive(event("runs#1", "k1", "99999999999999999999"));
    ws.receive(event("runs#1", "k1", "99999999999999999998"));
    ws.receive(event("nobody#9", "k3", "500"));
    ws.receive(event("host#2", "n150", null, "metrics.host"));
    ws.receive(event("host#2", "n150", null, "metrics.host"));
    expect(events).toEqual([
      ["runs", "101", "k1"], ["runs", "9", "k2"], ["runs", "10", "k2"], ["runs", "99999999999999999999", "k1"],
      ["host", null, "n150"], ["host", null, "n150"],
    ]);
  });

  it("중복 제거 기억이 상한을 넘으면 since 이하를 접고도 옛·중복 이벤트를 계속 버린다", async () => {
    const { events } = await connected();
    const ws = last();
    for (let i = 1; i <= 10_001; i += 1) ws.receive(event("runs#1", `k${i}`, String(100 + i)));
    expect(events).toHaveLength(10_001);
    ws.receive(event("runs#1", "k5", "105"));
    ws.receive(event("runs#1", "k10001", "10101"));
    ws.receive(event("runs#1", "fresh", "10050"));
    ws.receive(event("runs#1", "fresh", "10102"));
    expect(events.slice(10_001)).toEqual([["runs", "10102", "fresh"]]);
  });

  it("reset을 받은 구독은 끝나고 이후 이벤트를 버리며, resume이 새 sub_id·since로 다시 구독한다", async () => {
    const { events, resets } = await connected();
    const ws = last();
    ws.receive({ type: "reset", sub_id: "runs#1", reason: "window_exceeded" });
    expect(resets.map(({ name, reason }) => [name, reason])).toEqual([["runs", "window_exceeded"]]);
    ws.receive(event("runs#1", "k1", "200"));
    expect(events).toEqual([]);
    resets[0]!.resume("150");
    expect(lastSubscribe(ws)).toEqual([{ sub_id: "runs#3", topic: "dagster.run", since: "150" }]);
    ws.receive(event("runs#1", "k1", "201"));
    ws.receive(event("runs#3", "k1", "151"));
    expect(events).toEqual([["runs", "151", "k1"]]);
    resets[0]!.resume("160");
    expect(subscribeFrames(ws)).toHaveLength(2);
  });

  it("한 연결·여러 연결에서 sub_id를 재사용하지 않는다", async () => {
    const { client, resets } = await connected();
    last().receive({ type: "reset", sub_id: "runs#1", reason: "backpressure" });
    resets[0]!.resume("120");
    last().serverClose(4000);
    await flush();
    last().open();
    last().receive(hello());
    client.setSubs([{ name: "runs", topic: "dagster.run", filter: { job_key: "map:sync" }, since: "130" }]);
    const ids = FakeSocket.all.flatMap((socket) => subscribeFrames(socket).flatMap((frame) => frame.subs.map((s) => s.sub_id)));
    expect(new Set(ids).size).toBe(ids.length);
    expect(last().sent.filter((frame) => frame.type === "unsubscribe").map((frame) => frame.sub_ids))
      .toEqual([["host#5"], ["runs#4"]]);
  });

  it("ledger_id가 바뀌면 원장 구독을 모두 reset으로 다루고 dedupe 기억을 버린다", async () => {
    const { events, resets } = await connected();
    last().receive(event("runs#1", "k1", "500"));
    last().serverClose(1006); // 프레임을 받은 연결의 1006 = 서버 재시작 → jitter(random .5 → 2.5초) 뒤
    await advance(5_000);
    last().open();
    last().receive(hello("L2"));
    expect(resets.map(({ name, reason }) => [name, reason])).toEqual([["runs", "ledger_changed"]]);
    expect(lastSubscribe(last())).toEqual([{ sub_id: "host#3", topic: "metrics.host" }]);
    resets[0]!.resume("3");
    expect(lastSubscribe(last())).toEqual([{ sub_id: "runs#4", topic: "dagster.run", since: "3" }]);
    last().receive(event("runs#4", "k1", "4"));
    expect(events).toEqual([["runs", "500", "k1"], ["runs", "4", "k1"]]);
  });

  it("재연결 since는 max(마지막 받은 seq, hb.delivered_through)", async () => {
    await connected();
    last().receive(event("runs#1", "k1", "105"));
    last().receive({ type: "hb", server_time: "", delivered_through: { "runs#1": "120", "ghost#7": "999" } });
    last().serverClose(1006);  // 연결 뒤 비정상 끊김 = 서버 재시작 취급(jitter 0.5 × 5초)
    await advance(2500);
    last().open();
    last().receive(hello());
    expect(lastSubscribe(last())).toEqual([{ sub_id: "runs#3", topic: "dagster.run", since: "120" }, { sub_id: "host#4", topic: "metrics.host" }]);
    last().receive(event("runs#3", "k9", "130"));
    last().receive({ type: "hb", server_time: "", delivered_through: { "runs#3": "125" } });
    last().serverClose(4000);
    await flush();
    last().open();
    last().receive(hello());
    expect(lastSubscribe(last())[0]).toEqual({ sub_id: "runs#5", topic: "dagster.run", since: "130" });
  });
});

describe("구독 거절·원장 구독 대기·원장 식별", () => {
  it("구독 요청이 error로 거절되면 그 요청의 구독을 끝내고 error:<code>로 알린다", async () => {
    const { events, resets } = await connected();
    const ws = last();
    ws.receive({ type: "error", id: "r1", code: "SCOPE_DENIED" });
    expect(resets.map(({ name, reason }) => [name, reason])).toEqual([["runs", "error:SCOPE_DENIED"], ["host", "error:SCOPE_DENIED"]]);
    ws.receive(event("runs#1", "k1", "101"));
    expect(events).toEqual([]);
    ws.receive({ type: "error", id: "r1", code: "SCOPE_DENIED" });
    ws.receive({ type: "error", code: "RATE_LIMITED" });
    expect(resets).toHaveLength(2);
  });

  it("subscribed로 확인된 요청의 늦은 error는 구독을 끝내지 않는다", async () => {
    const { resets } = await connected();
    last().receive({ type: "subscribed", id: "r1", subs: [] });
    last().receive({ type: "error", id: "r1", code: "UNAVAILABLE" });
    expect(resets).toEqual([]);
  });

  it("since 없는 원장 구독은 기다렸다가 since가 오면 구독하고, 휘발 지정 구독은 since 없이 보낸다", async () => {
    const { client } = await connected({ subs: [
      { name: "runs", topic: "dagster.run" },
      { name: "imports", topic: "x.map.import_progress", durable: false },
    ] });
    expect(subscribeFrames(last())).toEqual([{ type: "subscribe", id: "r1", subs: [{ sub_id: "imports#1", topic: "x.map.import_progress" }] }]);
    client.setSubs([{ name: "runs", topic: "dagster.run", since: null }, { name: "imports", topic: "x.map.import_progress", durable: false }]);
    expect(subscribeFrames(last())).toHaveLength(1);
    client.setSubs([{ name: "runs", topic: "dagster.run", since: "50" }, { name: "imports", topic: "x.map.import_progress", durable: false }]);
    expect(lastSubscribe(last())).toEqual([{ sub_id: "runs#2", topic: "dagster.run", since: "50" }]);
    client.setSubs([{ name: "runs", topic: "dagster.run", since: "70" }, { name: "imports", topic: "x.map.import_progress", durable: false }]);
    expect(subscribeFrames(last())).toHaveLength(2);
  });

  it("스냅샷 ledger_id가 연결 원장과 다르면 reset, resume(since, ledger)로 잇는다", async () => {
    const { resets } = await connected({ subs: [{ name: "runs", topic: "dagster.run", since: "100", ledgerId: "L0" }] }, "L1");
    expect(resets.map(({ name, reason }) => [name, reason])).toEqual([["runs", "ledger_changed"]]);
    expect(subscribeFrames(last())).toEqual([]);
    resets[0]!.resume("5", "L1");
    expect(lastSubscribe(last())).toEqual([{ sub_id: "runs#1", topic: "dagster.run", since: "5" }]);
  });

  it("live 중 다른 원장의 스냅샷으로 구독하면 곧바로 reset이다", async () => {
    const { client, resets } = await connected({ subs: [] }, "L1");
    client.setSubs([{ name: "runs", topic: "dagster.run", since: "9", ledgerId: "L9" }]);
    expect(resets.map(({ name, reason }) => [name, reason])).toEqual([["runs", "ledger_changed"]]);
    expect(subscribeFrames(last())).toEqual([]);
  });

  it("poll 응답의 ledger_id가 바뀌면 그 응답의 이벤트를 버리고 reset으로 다룬다", async () => {
    const replies: OpsLivePollData[] = [];
    const poll = vi.fn(async () => replies.shift() ?? { events: [], resets: [], delivered_through: {}, ledger_id: "L2" });
    const { client, events, resets } = setup({ poll });
    client.start();
    await flush();
    last().serverClose(1006);
    await advance(500);
    last().serverClose(1006);
    await advance(1000);
    replies.push({ events: [event("runs#1", "k1", "101") as never], resets: [], delivered_through: {}, ledger_id: "L1" });
    last().serverClose(1006);
    await flush();
    expect(events).toEqual([["runs", "101", "k1"]]);
    replies.push({ events: [event("runs#1", "k1", "3") as never], resets: [], delivered_through: { "runs#1": "3" }, ledger_id: "L2" });
    await advance(5000);
    expect(events).toEqual([["runs", "101", "k1"]]);
    expect(resets.map(({ name, reason }) => [name, reason])).toEqual([["runs", "ledger_changed"]]);
    resets[0]!.resume("3", "L2");
    replies.push({ events: [event("runs#2", "k1", "4") as never], resets: [], delivered_through: {}, ledger_id: "L2" });
    await advance(5000);
    expect(events).toEqual([["runs", "101", "k1"], ["runs", "4", "k1"]]);
  });
});

describe("정상 종료 협상", () => {
  async function negotiated() {
    const ctx = setup();
    ctx.client.start();
    await flush();
    last().open();
    last().receive({ ...hello(), disconnect_supported: true });
    return ctx;
  }

  it("즉시 구독을 떼고 disconnect 한 번만 보낸다. 서버 종료 뒤 대기 타이머나 재연결은 없다", async () => {
    const { client, events, resets, states } = await negotiated();
    const ws = last();
    const queued = ws.onmessage!;
    client.stop();
    client.stop();
    expect(ws.sent.slice(1)).toEqual([{ type: "disconnect", id: "r2" }]);
    expect(ws.closed).toBeNull();
    expect(client.state).toBe("idle");
    expect(ws.onmessage).toBeNull();
    expect(vi.getTimerCount()).toBe(1);
    queued({ data: JSON.stringify(event("runs#1", "late", "140")) });
    queued({ data: JSON.stringify({ type: "reset", sub_id: "runs#1", reason: "late" }) });
    queued({ data: JSON.stringify({ type: "hb", delivered_through: { "runs#1": "150" } }) });
    expect([events, resets, client.lastEventAt]).toEqual([[], [], null]);
    await advance(1_499);
    expect(ws.closed).toBeNull();
    ws.serverClose(1000);
    expect(vi.getTimerCount()).toBe(0);
    await advance(120_000);
    expect(ws.closed).toBeNull();
    expect(FakeSocket.all).toHaveLength(1);
    expect(states).toEqual(["connecting", "live", "idle"]);
  });

  it.each([
    { state: 2, close: false },
    { state: 3, close: false },
    { state: 1, close: true },
    { state: undefined, close: true },
  ])("1.5초 만료 시 readyState=$state — 종료 진행 여부에 따라 닫고 핸들러를 정리한다", async ({ state, close }) => {
    const { client } = await negotiated();
    const ws = last();
    const closeSocket = vi.spyOn(ws, "close");
    let readyState: number | undefined = 1;
    Object.defineProperty(ws, "readyState", { get: () => readyState });
    client.stop();
    await advance(1_499);
    expect(closeSocket).not.toHaveBeenCalled();
    expect(ws.onclose).not.toBeNull();
    readyState = state;
    await advance(1);
    expect(closeSocket.mock.calls).toEqual(close ? [[1000, "client"]] : []);
    expect(ws.onclose).toBeNull();
    expect(vi.getTimerCount()).toBe(0);
    expect(client.state).toBe("idle");
  });

  it("재시작해도 이전 소켓만 1.5초 뒤 닫고 새 연결의 구독과 협상은 독립적이다", async () => {
    const { client, events } = await negotiated();
    const old = last();
    const queued = old.onmessage!;
    const lateClose = old.onclose!;
    old.receive(event("runs#1", "before", "110"));
    client.restart();
    await flush();
    const next = last();
    next.open();
    next.receive(hello());
    expect(lastSubscribe(next)[0]!.since).toBe("110");
    queued({ data: JSON.stringify({ ...hello("old"), disconnect_supported: true }) });
    queued({ data: JSON.stringify(event("runs#3", "late", "150")) });
    lateClose({ code: 4403 });
    queued({ data: JSON.stringify({ type: "bye", code: 1000, reason: "client" }) });
    await advance(1_499);
    expect(old.closed).toBeNull();
    await advance(1);
    expect(old.closed).toEqual({ code: 1000, reason: "client" });
    expect(next.closed).toBeNull();
    expect(client.state).toBe("live");
    next.receive(event("runs#3", "after", "120"));
    expect(events).toEqual([["runs", "110", "before"], ["runs", "120", "after"]]);
    client.stop();
    expect(next.closed).toEqual({ code: 1000, reason: "client" });
    expect(next.sent.map(frame => frame.type)).toEqual(["subscribe"]);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("종료 소켓의 늦은 hb는 새 연결의 활동 시각과 다음 재개 커서를 바꾸지 않는다", async () => {
    const { client, events } = await negotiated();
    const old = last();
    const queued = old.onmessage!;
    old.receive({ type: "hb", delivered_through: { "runs#1": "110" } });
    client.restart();
    await flush();
    const next = last();
    next.open();
    next.receive(hello());
    expect(lastSubscribe(next)[0]).toMatchObject({ sub_id: "runs#3", since: "110" });
    next.receive({ type: "hb", delivered_through: { "runs#3": "120" } });
    const at = client.lastEventAt;
    await advance(500);
    queued({ data: JSON.stringify({ type: "hb", delivered_through: { "runs#1": "900", "runs#3": "999" } }) });
    old.serverClose(1000);
    expect(client.lastEventAt).toBe(at);
    expect(client.state).toBe("live");
    expect(next.closed).toBeNull();
    next.receive(event("runs#3", "current", "121"));
    expect(events).toEqual([["runs", "121", "current"]]);
    next.serverClose(4000);
    await flush();
    last().open();
    last().receive(hello());
    expect(lastSubscribe(last())[0]!.since).toBe("121");
    client.stop();
  });

  it("연속 종료 중 한 소켓의 close는 다른 소켓의 대기를 취소하지 않는다", async () => {
    const { client } = await negotiated();
    const old = last();
    client.restart();
    await flush();
    const next = last();
    next.open();
    next.receive({ ...hello(), disconnect_supported: true });
    client.stop();
    old.serverClose(4401);
    expect(vi.getTimerCount()).toBe(1);
    await advance(1_500);
    expect(old.closed).toBeNull();
    expect(next.closed).toEqual({ code: 1000, reason: "client" });
    expect(FakeSocket.all).toHaveLength(2);
    expect(client.state).toBe("idle");
  });

  it("전송이 실패하면 기다리지 않고 한 번만 닫는다", async () => {
    const { client } = await negotiated();
    const ws = last();
    const close = vi.spyOn(ws, "close");
    const send = vi.spyOn(ws, "send").mockImplementation(() => { throw new Error("전송 실패"); });
    client.stop();
    expect(send).toHaveBeenCalledTimes(1);
    expect(close).toHaveBeenCalledWith(1000, "client");
    expect(vi.getTimerCount()).toBe(0);
    await advance(1_500);
    expect(close).toHaveBeenCalledTimes(1);
  });

  it.each([undefined, false, "true", 1])("명시적 true가 아닌 hello(%s)는 바로 닫는다", async flag => {
    const { client } = setup();
    client.start();
    await flush();
    last().open();
    last().receive({ ...hello(), disconnect_supported: flag });
    last().receive({ ...hello(), disconnect_supported: true });
    client.stop();
    expect(last().sent.map(frame => frame.type)).toEqual(["subscribe"]);
    expect(last().closed).toEqual({ code: 1000, reason: "client" });
  });

  it("첫 hello 전에는 이전 연결의 협상을 이어받지 않는다", async () => {
    const { client } = await negotiated();
    last().serverClose(4000);
    await flush();
    last().open();
    client.stop();
    expect(last().sent).toEqual([]);
    expect(last().closed).toEqual({ code: 1000, reason: "client" });
  });

  it("지원 서버도 무응답이면 4000으로 즉시 닫고 권한 거절 뒤에는 재연결하지 않는다", async () => {
    const { client } = await negotiated();
    const old = last();
    await advance(45_000);
    expect(old.closed).toEqual({ code: 4000, reason: "stale" });
    expect(old.sent.map(frame => frame.type)).toEqual(["subscribe"]);
    last().open();
    last().receive({ ...hello(), disconnect_supported: true });
    last().serverClose(4403);
    expect(client.state).toBe("unauthorized");
    client.stop();
    expect(last().sent.map(frame => frame.type)).toEqual(["subscribe"]);
    expect(vi.getTimerCount()).toBe(0);
  });
});

describe("close code", () => {
  it("4401은 새 ticket으로 한 번만 즉시 다시 시도하고 다시 실패하면 unauthorized로 멈춘다", async () => {
    const { client } = setup();
    client.start();
    await flush();
    last().serverClose(4401);
    await flush();
    expect(FakeSocket.all).toHaveLength(2);
    expect(last().protocols[1]).toBe("kt1.t2.sig");
    last().serverClose(4408);
    await advance(120_000);
    expect(FakeSocket.all).toHaveLength(2);
    expect(client.state).toBe("unauthorized");
  });

  it("hello를 받으면 4401 재시도 기회가 다시 생긴다", async () => {
    await connected();
    last().serverClose(4401);
    await flush();
    last().open();
    last().receive(hello());
    last().serverClose(4401);
    await flush();
    expect(FakeSocket.all).toHaveLength(3);
  });

  it("4403은 다시 시도하지 않는다", async () => {
    const { client } = await connected();
    last().serverClose(4403);
    await advance(120_000);
    expect(FakeSocket.all).toHaveLength(1);
    expect(client.state).toBe("unauthorized");
  });

  it("4000은 즉시, 1001은 bye.reconnect_after_ms 뒤 다시 연결한다", async () => {
    await connected();
    last().serverClose(4000);
    await flush();
    expect(FakeSocket.all).toHaveLength(2);
    last().open();
    last().receive(hello());
    last().receive({ type: "bye", code: 1001, reason: "deploy", reconnect_after_ms: 2000 });
    last().serverClose(1001);
    await advance(1999);
    expect(FakeSocket.all).toHaveLength(2);
    await advance(1);
    expect(FakeSocket.all).toHaveLength(3);
  });

  it("1012·연결 뒤 1006은 서버 재시작처럼 jitter 뒤 재연결하고 since로 이어 받는다", async () => {
    const { client } = await connected();
    last().receive(event("runs#1", "k1", "140"));
    last().serverClose(1012);  // uvicorn이 lifespan 종료 전에 닫아 bye가 오지 않는다
    expect(client.state).toBe("reconnecting");
    await advance(5000);
    expect(FakeSocket.all).toHaveLength(2);
    last().open();
    last().receive(hello());
    expect(lastSubscribe(last())[0]).toEqual({ sub_id: "runs#3", topic: "dagster.run", since: "140" });
    last().serverClose(1006);
    expect(client.state).toBe("reconnecting");
    await advance(5000);
    expect(FakeSocket.all).toHaveLength(3);
  });

  it("프레임 없이 닫힌 1012는 재시작 루프일 수 있어 실패로 센다(polling 전환)", async () => {
    const { client } = setup({ poll: async () => ({ ledger_id: "L1", events: [], resets: [], delivered_through: {} }) });
    client.start();
    for (let i = 0; i < 3; i += 1) {
      await flush();
      last().open();
      last().serverClose(1012);
      await advance(30_000);
    }
    expect(client.state).toBe("polling");
  });

  it("1001에 힌트가 없으면 0~5초 jitter", async () => {
    await connected({ random: () => 0.2 });
    last().serverClose(1001);
    await advance(999);
    expect(FakeSocket.all).toHaveLength(1);
    await advance(1);
    expect(FakeSocket.all).toHaveLength(2);
  });

  it("일반 실패는 full-jitter 지수 backoff(상한 30초)", async () => {
    const { client } = setup({ random: () => 0.999 });
    client.start();
    await flush();
    last().serverClose(1006);
    expect(client.state).toBe("reconnecting");
    await advance(998);
    expect(FakeSocket.all).toHaveLength(1);
    await advance(2);
    expect(FakeSocket.all).toHaveLength(2);
    last().serverClose(1006);
    await advance(1997);
    expect(FakeSocket.all).toHaveLength(2);
    await advance(3);
    expect(FakeSocket.all).toHaveLength(3);
  });
});

describe("polling 대체", () => {
  function decode(param: string) {
    return JSON.parse(Buffer.from(param, "base64url").toString("utf8")) as Array<Record<string, unknown>>;
  }

  it("연속 3회 실패하면 poll()로 같은 규칙을 적용하고 30초마다 WS를 다시 시도한다", async () => {
    const params: string[] = [];
    const replies: OpsLivePollData[] = [];
    const poll = vi.fn(async (param: string) => {
      params.push(param);
      return replies.shift() ?? { events: [], resets: [], delivered_through: {}, ledger_id: "L1" };
    });
    const { client, events, resets } = setup({ poll });
    client.start();
    await flush();
    last().serverClose(1006);
    await advance(500);
    last().serverClose(1006);
    await advance(1000);
    replies.push({
      events: [event("runs#1", "k1", "101") as never, event("runs#1", "k1", "101") as never],
      resets: [], delivered_through: { "runs#1": "140" }, ledger_id: "L1",
    });
    last().serverClose(1006);
    await flush();
    expect(client.state).toBe("polling");
    expect(decode(params[0]!)).toEqual([{ sub_id: "runs#1", topic: "dagster.run", filter: null, since: "100" }]);
    expect(events).toEqual([["runs", "101", "k1"]]);

    replies.push({ events: [], resets: [{ sub_id: "runs#1", reason: "window_exceeded" }], delivered_through: { "runs#1": "999" }, ledger_id: "L1" });
    await advance(5000);
    expect(decode(params[1]!)[0]!.since).toBe("140");
    expect(resets.map(({ name, reason }) => [name, reason])).toEqual([["runs", "window_exceeded"]]);
    await advance(5000);
    expect(poll).toHaveBeenCalledTimes(2);
    resets[0]!.resume("150");
    await advance(5000);
    expect(decode(params[2]!)).toEqual([{ sub_id: "runs#2", topic: "dagster.run", filter: null, since: "150" }]);

    const socketsBefore = FakeSocket.all.length;
    await advance(15_000);
    expect(FakeSocket.all.length).toBe(socketsBefore + 1);
    last().open();
    last().receive(hello());
    expect(client.state).toBe("live");
    expect(lastSubscribe(last())[0]).toEqual({ sub_id: "runs#3", topic: "dagster.run", since: "150" });
    const calls = poll.mock.calls.length;
    await advance(20_000);
    expect(poll).toHaveBeenCalledTimes(calls);
  });

  it("poll이 실패하면 offline이고 계속 다시 부른다", async () => {
    const poll = vi.fn(async () => { throw new Error("down"); });
    const { client } = setup({ poll });
    client.start();
    await flush();
    last().serverClose(1006);
    await advance(500);
    last().serverClose(1006);
    await advance(1000);
    last().serverClose(1006);
    await flush();
    expect(client.state).toBe("offline");
    await advance(5000);
    expect(poll).toHaveBeenCalledTimes(2);
  });
});

describe("liveness·탭 숨김", () => {
  it("열린 뒤 10초 안에 프레임이 없으면 4000으로 닫고 backoff 뒤 다시 연결한다", async () => {
    const { client } = setup();
    client.start();
    await flush();
    last().open();
    await advance(10_000);
    expect(FakeSocket.all[0]!.closed?.code).toBe(4000);
    await advance(500);
    expect(FakeSocket.all).toHaveLength(2);
  });

  it("hello 뒤 45초 무수신이면 4000으로 닫고 즉시 since로 재개한다", async () => {
    await connected();
    last().receive(event("runs#1", "k1", "110"));
    await advance(44_999);
    expect(FakeSocket.all).toHaveLength(1);
    await advance(1);
    expect(FakeSocket.all[0]!.closed?.code).toBe(4000);
    await flush();
    expect(FakeSocket.all).toHaveLength(2);
    last().open();
    last().receive(hello());
    expect(lastSubscribe(last())[0]!.since).toBe("110");
  });

  it.each([false, true])("탭이 5분 숨겨지면 즉시 닫고, 다시 보이면 since로 재개한다(종료 지원 %s)", async supported => {
    const listeners = new Set<() => void>();
    const doc = {
      visibilityState: "visible",
      addEventListener: (_: string, fn: () => void) => listeners.add(fn),
      removeEventListener: (_: string, fn: () => void) => listeners.delete(fn),
    };
    const setVisibility = (value: string) => { doc.visibilityState = value; for (const fn of listeners) fn(); };
    const { client } = setup({ document: doc as OpsLiveDocument });
    client.start();
    await flush();
    last().open();
    last().receive({ ...hello(), disconnect_supported: supported });
    last().receive(event("runs#1", "k1", "120"));
    setVisibility("hidden");
    await withHeartbeats(4 * 60_000);
    expect(FakeSocket.all[0]!.closed).toBeNull();
    await withHeartbeats(60_000);
    expect(FakeSocket.all[0]!.closed?.code).toBe(1000);
    expect(client.state).toBe("idle");
    await advance(10 * 60_000);
    expect(FakeSocket.all).toHaveLength(1);
    setVisibility("visible");
    await flush();
    expect(FakeSocket.all).toHaveLength(2);
    last().open();
    last().receive(hello());
    expect(lastSubscribe(last())[0]!.since).toBe("120");
    client.stop();
    expect(listeners.size).toBe(0);
  });

  it("5분 안에 다시 보이면 연결을 유지한다", async () => {
    const listeners = new Set<() => void>();
    const doc = {
      visibilityState: "visible",
      addEventListener: (_: string, fn: () => void) => listeners.add(fn),
      removeEventListener: (_: string, fn: () => void) => listeners.delete(fn),
    };
    await connected({ document: doc as OpsLiveDocument });
    doc.visibilityState = "hidden";
    for (const fn of listeners) fn();
    await withHeartbeats(30_000);
    doc.visibilityState = "visible";
    for (const fn of listeners) fn();
    await withHeartbeats(5 * 60_000);
    expect(FakeSocket.all).toHaveLength(1);
    expect(FakeSocket.all[0]!.closed).toBeNull();
  });

  it("stop은 소켓을 닫고 더 연결하지 않는다", async () => {
    const { client } = await connected();
    client.stop();
    expect(FakeSocket.all[0]!.closed?.code).toBe(1000);
    await advance(120_000);
    expect(FakeSocket.all).toHaveLength(1);
    expect(client.state).toBe("idle");
  });
});

describe("polling 전용(transport: polling)", () => {
  it("WS를 열지 않고 poll()만 쓰며 WS 재시도도 하지 않는다", async () => {
    const poll = vi.fn(async () => ({ events: [], resets: [], delivered_through: {}, ledger_id: "L1" }));
    const client = new OpsLiveClient({
      transport: "polling", subs: [{ name: "runs", topic: "dagster.run", since: "100" }],
      onEvent: vi.fn(), onReset: vi.fn(), poll, WebSocket: FakeSocket, random: () => 0.5, document: null,
    });
    client.start();
    await flush();
    expect(client.state).toBe("polling");
    expect(poll).toHaveBeenCalledTimes(1);
    await advance(60_000);
    expect(FakeSocket.all).toHaveLength(0);
    expect(poll.mock.calls.length).toBeGreaterThan(5);
    client.stop();
    expect(client.state).toBe("idle");
  });

  it("polling 중 새로 준비된 원장 구독은 다음 주기를 기다리지 않고 바로 읽는다", async () => {
    const poll = vi.fn(async () => ({ events: [], resets: [], delivered_through: {}, ledger_id: "L1" }));
    const client = new OpsLiveClient({
      transport: "polling", subs: [], onEvent: vi.fn(), onReset: vi.fn(), poll, random: () => 0.5, document: null,
    });
    client.start();
    await flush();
    const before = poll.mock.calls.length;
    client.setSubs([{ name: "runs", topic: "dagster.run", since: "100" }]);
    await flush();
    expect(poll.mock.calls.length).toBe(before + 1);
    client.stop();
  });

  it("polling 전용에 poll이 없거나, WS에 url·getTicket이 없으면 만들 때 거절한다", () => {
    // 타입은 판별 합집합이 막는다 — JS 호출자를 위한 실행 시 검사
    expect(() => new OpsLiveClient({ transport: "polling", onEvent: vi.fn(), onReset: vi.fn() } as never)).toThrow(TypeError);
    expect(() => new OpsLiveClient({ onEvent: vi.fn(), onReset: vi.fn(), poll: vi.fn() } as never)).toThrow(TypeError);
  });
});
