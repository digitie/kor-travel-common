// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 운영 실시간 채널 클라이언트(설계 §5.3~§5.10, ADR-022). React와 무관한 프로토콜 상태 기계이며
// WebSocket 생성자·timer·난수·document를 주입받아 단위 시험한다. React hook(`useOpsLive`)은 얇은 껍질이다.
//
// 불변 조건
// - 하위 프로토콜 `["kt-ops-live.v1", ticket]`. ticket은 연결마다 새로 받는다(1회용).
// - `hello.ledger_id`가 기억한 값과 다르면 원장 구독 전체를 reset으로 취급한다.
// - `sub_id = "<이름>#<세대>"`. 세대는 클라이언트 수명 동안 단조 증가라 한 연결에서 재사용하지 않는다.
// - 원장 구독의 재개 위치(`since`)는 max(호출자 스냅샷 `live_cursor`, 마지막 받은 seq, hb·poll `delivered_through`).
// - `(구독, topic, key)`별로 이미 받은 seq 이하 이벤트, 끝난 sub_id로만 온 이벤트는 버린다(seq는 BigInt 비교).
// - `reset`을 받은 구독은 끝난다. 호출자가 스냅샷을 다시 읽고 `resume(live_cursor, ledger_id)`(또는 `resubscribe`)로 잇는다.
// - 구독 요청이 `error`로 거절되면 그 구독은 끝나고 `onReset(name, "error:<code>")`로 알린다(조용히 죽은 구독 없음).
// - 원장(durable) 구독은 `since` 없이 보내지 않는다. `since`가 올 때까지 기다렸다가 그때 구독한다.
// - 원장 식별(`ledger_id`)은 hello·poll 응답이 정본이다. 구독의 스냅샷 `ledger_id`와 다르면 그 구독은 reset이다.
// - 빈틈 판정은 서버 몫이다. 클라이언트는 seq 연속성을 검사하지 않는다(§5.6).
import type {
  OpsByeMessage, OpsHeartbeatMessage, OpsHelloMessage, OpsLiveErrorMessage, OpsLiveEvent, OpsLivePollData, OpsResetMessage,
} from "./ops-contract.gen.js";
import type { OpsLiveState } from "./ops-status.js";

export const OPS_LIVE_SUBPROTOCOL = "kt-ops-live.v1";
export const OPS_LIVE_TIMING = {
  firstFrameMs: 10_000,
  disconnectTimeoutMs: 1_500,
  idleMs: 45_000,
  backoffBaseMs: 1_000,
  backoffMaxMs: 30_000,
  failuresBeforePolling: 3,
  pollIntervalMs: 5_000,
  wsRetryWhilePollingMs: 30_000,
  hiddenCloseMs: 5 * 60_000,
  byeJitterMaxMs: 5_000,
} as const;
/** polling 권장 `max_events`. 응답이 이만큼 차면 기다리지 않고 바로 다시 부른다(§5.10). */
export const OPS_LIVE_POLL_MAX_EVENTS = 500;

/** 휘발 topic(seq 없음·재개 없음·polling 대상 아님, 설계 §5.4). 나머지는 원장 topic으로 본다. */
export const OPS_VOLATILE_TOPICS: ReadonlySet<string> = new Set([
  "dagster.run_log", "metrics.host", "metrics.container", "metrics.run", "db.pressure",
]);

/** 구독 하나. 원장 구독은 `since`(스냅샷 `meta.live_cursor`)가 올 때까지 기다린다. */
export type OpsLiveSubscription = {
  /** 연결 사이에서 안정적인 이름(48자 이하). */
  name: string;
  topic: string;
  filter?: Readonly<Record<string, string>> | null;
  since?: string | null;
  /** 스냅샷 `meta.ledger_id`. 주면 연결의 원장과 다를 때 reset으로 다룬다. */
  ledgerId?: string | null;
  /** 원장 구독인가. 기본은 topic으로 정한다(`OPS_VOLATILE_TOPICS`가 아니면 원장). 앱 휘발 topic은 false로 준다. */
  durable?: boolean;
};

export type OpsLiveResume = (since: string, ledgerId?: string | null) => void;

export interface OpsLiveSocket {
  readonly readyState?: number;
  onopen: ((event: unknown) => void) | null;
  onmessage: ((event: { data: unknown }) => void) | null;
  onclose: ((event: { code: number; reason?: string }) => void) | null;
  onerror: ((event: unknown) => void) | null;
  send(data: string): void;
  close(code?: number, reason?: string): void;
}
export type OpsLiveSocketConstructor = new (url: string, protocols: string[]) => OpsLiveSocket;

export type OpsLiveTimers = {
  setTimeout: (callback: () => void, ms: number) => unknown;
  clearTimeout: (handle: unknown) => void;
};

export type OpsLiveDocument = {
  readonly visibilityState: string;
  addEventListener: (type: "visibilitychange", listener: () => void) => void;
  removeEventListener: (type: "visibilitychange", listener: () => void) => void;
};

/**
 * 전송 방식:
 * - `websocket`(기본): WS로 받고 실패가 쌓이면 polling으로 대체했다가 WS를 다시 시도한다. `url`·`getTicket` 필수.
 * - `polling`: WS를 쓰지 않는다(WS를 열 수 없는 앱·환경). `poll` 필수이고 원장(durable) 구독만 받는다 —
 *   휘발 topic(`metrics.*` 등)은 오지 않는다.
 */
export type OpsLiveTransportOptions =
  | { transport?: "websocket"; url: string; getTicket: () => Promise<string> }
  | { transport: "polling"; url?: undefined; getTicket?: undefined; poll: (subsParam: string) => Promise<OpsLivePollData> };

export type OpsLiveClientOptions = OpsLiveTransportOptions & OpsLiveClientCommonOptions;

export type OpsLiveClientCommonOptions = {
  subs?: readonly OpsLiveSubscription[];
  onEvent: (name: string, event: OpsLiveEvent) => void;
  /** 구독이 끝났다. 스냅샷을 다시 읽고 `resume(새 live_cursor)`를 부른다. */
  onReset: (name: string, reason: string, resume: OpsLiveResume) => void;
  onStateChange?: (state: OpsLiveState) => void;
  /** 이벤트·hb·poll 성공 때(마지막 갱신 시각). */
  onActivity?: (at: number) => void;
  /** `GET {ops}/live/events?subs=<인자>` 호출. 없으면 polling 대체 없이 `offline`으로 재시도만 한다. */
  poll?: (subsParam: string) => Promise<OpsLivePollData>;
  WebSocket?: OpsLiveSocketConstructor;
  timers?: OpsLiveTimers;
  random?: () => number;
  now?: () => number;
  document?: OpsLiveDocument | null;
};

type SubRecord = {
  name: string;
  topic: string;
  filter: Readonly<Record<string, string>> | null;
  since: string | null;
  durable: boolean;
  /** `since`가 속한 원장. 모르면 null(연결 hello의 원장으로 묶는다). */
  ledgerId: string | null;
  subId: string | null;
  ended: boolean;
  /** reset마다 증가. 늦게 온 옛 resume이 이미 이어진 구독을 되돌리지 않게 한다. */
  epoch: number;
  /** `topic + key`별 마지막으로 넘긴 seq(중복 제거). */
  seen: Map<string, bigint>;
  /** 이 seq 이하는 모두 버린다. 기억이 커지면 since까지 접어 두는 경계(구독 안 seq 오름차순 보장, §5.6). */
  floor: bigint | null;
};

type TimerName = "reconnect" | "liveness" | "poll" | "wsRetry" | "hidden";

const MAX_NAME_LENGTH = 48;
/** 구독당 중복 제거 기억 상한. 넘으면 since 이하를 floor로 접는다(오래 열린 탭의 메모리 상한). */
const MAX_SEEN_PER_SUB = 10_000;

export function isOpsAccessDenied(error: unknown) {
  return !!error && typeof error === "object" && "status" in error && (error.status === 401 || error.status === 403);
}

function isDurable(spec: OpsLiveSubscription): boolean {
  return spec.durable ?? !OPS_VOLATILE_TOPICS.has(spec.topic);
}

function maxSeq(a: string | null, b: string | null | undefined): string | null {
  if (b === null || b === undefined) return a;
  if (a === null) return b;
  try {
    return BigInt(b) > BigInt(a) ? b : a;
  } catch {
    return a;
  }
}

function filterKey(filter: Readonly<Record<string, string>> | null | undefined): string {
  if (!filter) return "";
  return JSON.stringify(Object.entries(filter).sort(([x], [y]) => (x < y ? -1 : x > y ? 1 : 0)));
}

function b64urlJson(value: unknown): string {
  let binary = "";
  for (const byte of new TextEncoder().encode(JSON.stringify(value))) binary += String.fromCharCode(byte);
  return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

const defaultTimers: OpsLiveTimers = {
  setTimeout: (callback, ms) => globalThis.setTimeout(callback, ms),
  clearTimeout: (handle) => globalThis.clearTimeout(handle as ReturnType<typeof globalThis.setTimeout>),
};

function closeSocket(ws: OpsLiveSocket, stale = false): void {
  try {
    if (stale) ws.close(4000, "stale");
    else ws.close(1000, "client");
  } catch {
    // 이미 닫힌 소켓
  }
}

// 서버가 먼저 Close를 보내도록 기다린다. 재시작·teardown과 독립적으로 이 소켓만 정리한다.
function disconnect(ws: OpsLiveSocket, id: string, timers: OpsLiveTimers): void {
  const finish = () => {
    if (ws.onclose !== finish) return false;
    ws.onclose = null;
    timers.clearTimeout(handle);
    return true;
  };
  const handle = timers.setTimeout(() => {
    if (!finish()) return;
    // 서버가 이미 종료를 시작했다면 브라우저의 Close 응답을 방해하지 않는다.
    const state = ws.readyState;
    if (state !== 2 && state !== 3) closeSocket(ws);
  }, OPS_LIVE_TIMING.disconnectTimeoutMs);
  ws.onclose = finish;
  try {
    ws.send(JSON.stringify({ type: "disconnect", id }));
  } catch {
    if (finish()) closeSocket(ws);
  }
}

export class OpsLiveClient {
  private readonly opts: OpsLiveClientOptions;
  private readonly timers: OpsLiveTimers;
  private readonly random: () => number;
  private readonly doc: OpsLiveDocument | null;
  private readonly subs = new Map<string, SubRecord>();
  private readonly active = new Map<string, SubRecord>();
  /** 응답(`subscribed`·`error`)을 기다리는 구독 요청 id → sub_id 목록. */
  private readonly requests = new Map<string, string[]>();
  private readonly handles = new Map<TimerName, unknown>();
  private socket: OpsLiveSocket | null = null;
  private socketHadFrame = false;
  private disconnectSupported: boolean | undefined;
  private ledgerId: string | null = null;
  private generation = 0;
  private requestSeq = 0;
  private connectGeneration = 0;
  private pollGeneration = 0;
  private failures = 0;
  private authRetried = false;
  private byeDelayMs: number | null = null;
  private running = false;
  private halted = false;
  private paused = false;
  private polling = false;
  private currentState: OpsLiveState = "idle";
  private lastActivity: number | null = null;

  constructor(options: OpsLiveClientOptions) {
    if (options.transport === "polling") {
      if (!options.poll) throw new TypeError("transport: \"polling\"에는 poll이 필요합니다.");
    } else if (!options.url || !options.getTicket) {
      throw new TypeError("WS 연결에는 url과 getTicket이 필요합니다(WS 없이 쓰려면 transport: \"polling\").");
    }
    this.opts = options;
    this.timers = options.timers ?? defaultTimers;
    this.random = options.random ?? Math.random;
    this.doc = options.document !== undefined ? options.document : typeof document !== "undefined" ? document : null;
    this.setSubs(options.subs ?? []);
  }

  get state(): OpsLiveState {
    return this.currentState;
  }

  /** 마지막 갱신 시각(이벤트·hb·poll 성공). */
  get lastEventAt(): number | null {
    return this.lastActivity;
  }

  start(): void {
    if (this.running) return;
    this.running = true;
    this.halted = false;
    this.paused = false;
    this.failures = 0;
    this.authRetried = false;
    this.doc?.addEventListener("visibilitychange", this.handleVisibility);
    if (this.doc?.visibilityState === "hidden") this.arm("hidden", OPS_LIVE_TIMING.hiddenCloseMs, () => this.pause());
    void this.connect();
  }

  stop(): void {
    this.running = false;
    this.doc?.removeEventListener("visibilitychange", this.handleVisibility);
    this.teardown("stop");
    this.setState("idle");
  }

  /** `unauthorized` 등으로 멈춘 뒤(예: 다시 로그인) 처음부터 다시 연결한다. */
  restart(): void {
    this.stop();
    this.start();
  }

  /**
   * 구독 목록을 바꾼다. 이름 기준으로 비교하며 topic·filter·원장 여부가 바뀐 구독만 새 `since`로 다시 구독한다.
   * `since`를 기다리던 원장 구독은 `since`가 처음 오면 그때 구독한다. 그 밖에 `since`만 바뀐 경우는 무시한다.
   */
  setSubs(specs: readonly OpsLiveSubscription[]): void {
    const names = new Set(specs.map((spec) => spec.name));
    for (const [name, record] of this.subs) {
      if (names.has(name)) continue;
      this.unsubscribe(record);
      this.forget(name);
      this.subs.delete(name);
    }
    const added: SubRecord[] = [];
    for (const spec of specs) {
      if (!spec.name || spec.name.length > MAX_NAME_LENGTH) throw new RangeError(`구독 이름은 1~${MAX_NAME_LENGTH}자여야 합니다: ${spec.name}`);
      const existing = this.subs.get(spec.name);
      const durable = isDurable(spec);
      if (existing && existing.topic === spec.topic && existing.durable === durable
        && filterKey(existing.filter) === filterKey(spec.filter)) {
        if (existing.durable && !existing.ended && existing.since === null && spec.since) {
          existing.since = spec.since;
          existing.ledgerId = spec.ledgerId ?? null;
          added.push(existing);
        }
        continue;
      }
      if (existing) {
        this.unsubscribe(existing);
        this.forget(spec.name);
      }
      const record: SubRecord = {
        name: spec.name,
        topic: spec.topic,
        filter: spec.filter ?? null,
        since: durable ? spec.since ?? null : null,
        durable,
        ledgerId: durable ? spec.ledgerId ?? null : null,
        subId: null,
        ended: false,
        epoch: 0,
        seen: new Map(),
        floor: null,
      };
      this.subs.set(spec.name, record);
      added.push(record);
    }
    this.subscribeReady(added);
  }

  /** 끝난(또는 다시 시작할) 구독을 새 스냅샷의 `live_cursor`(·`ledger_id`)로 다시 구독한다. */
  resubscribe(name: string, since: string, ledgerId?: string | null): void {
    const record = this.subs.get(name);
    if (!record) return;
    this.unsubscribe(record);
    this.forget(name);
    record.since = record.durable ? since : null;
    record.ledgerId = record.durable ? ledgerId ?? null : null;
    record.ended = false;
    this.subscribeReady([record]);
  }

  // 연결 ---------------------------------------------------------------------
  private get pollingOnly(): boolean {
    return this.opts.transport === "polling";
  }

  private async connect(): Promise<void> {
    this.clear("reconnect");
    if (!this.running || this.halted || this.paused) return;
    if (this.pollingOnly) {
      if (!this.polling) this.enterPolling();
      return;
    }
    const generation = ++this.connectGeneration;
    if (!this.polling) this.setState(this.currentState === "idle" ? "connecting" : "reconnecting");
    let ticket: string;
    try {
      ticket = await this.opts.getTicket!();
    } catch (error) {
      if (generation === this.connectGeneration && this.running && !this.halted && !this.paused) {
        if (isOpsAccessDenied(error)) this.halt("unauthorized");
        else this.handleFailure();
      }
      return;
    }
    if (generation !== this.connectGeneration || !this.running || this.halted || this.paused) return;
    const Ctor = this.opts.WebSocket ?? (globalThis.WebSocket as unknown as OpsLiveSocketConstructor);
    let ws: OpsLiveSocket;
    try {
      ws = new Ctor(this.opts.url!, [OPS_LIVE_SUBPROTOCOL, ticket]);
    } catch {
      this.handleFailure();
      return;
    }
    this.socket = ws;
    this.socketHadFrame = false;
    this.disconnectSupported = undefined;
    const current = () => this.socket === ws && this.connectGeneration === generation;
    this.arm("liveness", OPS_LIVE_TIMING.firstFrameMs, () => this.handleStale());
    ws.onopen = () => {
      if (current() && !this.socketHadFrame) this.arm("liveness", OPS_LIVE_TIMING.firstFrameMs, () => this.handleStale());
    };
    ws.onmessage = (event) => {
      if (current()) this.handleFrame(event.data);
    };
    ws.onclose = (event) => {
      if (current()) this.handleClose(event.code);
    };
    ws.onerror = () => {};
  }

  private handleClose(code: number): void {
    this.socket = null;
    this.clear("liveness");
    // polling 중 WS 재시도가 실패해도 polling 구독(sub_id)은 그대로 둔다.
    if (!this.polling) this.deactivateAll();
    if (!this.running || this.halted || this.paused) return;
    if (code === 4401 || code === 4408) {
      // StrictMode 이중 연결·handshake 재시도의 재사용 오판을 피하려 새 ticket으로 한 번만 즉시 다시 시도한다.
      if (!this.authRetried) {
        this.authRetried = true;
        void this.connect();
        return;
      }
      this.halt("unauthorized");
      return;
    }
    if (code === 4403) {
      this.halt("unauthorized");
      return;
    }
    if (code === 4000) {
      void this.connect();
      return;
    }
    // 서버 재시작: 1001(bye 뒤), 1012(uvicorn이 lifespan 종료 전에 닫음 — bye가 오지 않는다),
    // 이미 프레임을 받은 연결의 1006(비정상 끊김). jitter 뒤 다시 연결하고 since로 이어 받는다.
    // 프레임 하나 없이 닫힌 1001·1012는 재시작 루프일 수 있어 실패로 센다(backoff·polling 전환).
    if ((code === 1001 || code === 1012 || code === 1006) && this.socketHadFrame) {
      const delay = this.byeDelayMs ?? this.random() * OPS_LIVE_TIMING.byeJitterMaxMs;
      this.byeDelayMs = null;
      if (!this.polling) this.setState("reconnecting");
      this.arm("reconnect", delay, () => void this.connect());
      return;
    }
    this.handleFailure();
  }

  private handleFailure(): void {
    this.failures += 1;
    if (this.polling) {
      this.arm("wsRetry", OPS_LIVE_TIMING.wsRetryWhilePollingMs, () => void this.connect());
      return;
    }
    if (this.failures >= OPS_LIVE_TIMING.failuresBeforePolling && this.opts.poll) {
      this.enterPolling();
      return;
    }
    this.setState(this.failures >= OPS_LIVE_TIMING.failuresBeforePolling ? "offline" : "reconnecting");
    const cap = Math.min(OPS_LIVE_TIMING.backoffMaxMs, OPS_LIVE_TIMING.backoffBaseMs * 2 ** (this.failures - 1));
    this.arm("reconnect", this.random() * cap, () => void this.connect());
  }

  private handleStale(): void {
    const ws = this.socket;
    if (!ws) return;
    const hadFrame = this.socketHadFrame;
    this.abandon("stale");
    if (!this.polling) this.deactivateAll();
    // 첫 프레임도 못 받은 연결은 실패로 세어 backoff한다(응답 없는 서버에 즉시 재연결을 반복하지 않게).
    if (hadFrame) void this.connect();
    else this.handleFailure();
  }

  private halt(state: OpsLiveState): void {
    this.halted = true;
    this.teardown("halt");
    this.setState(state);
  }

  private pause(): void {
    if (!this.running || this.paused) return;
    this.paused = true;
    this.teardown("pause");
    this.setState("idle");
  }

  private readonly handleVisibility = (): void => {
    if (!this.running || !this.doc) return;
    if (this.doc.visibilityState === "hidden") {
      if (!this.paused && !this.handles.has("hidden")) this.arm("hidden", OPS_LIVE_TIMING.hiddenCloseMs, () => this.pause());
      return;
    }
    this.clear("hidden");
    if (this.paused) {
      this.paused = false;
      if (this.halted) return;
      this.failures = 0;
      void this.connect();
    }
  };

  private teardown(cause: "stop" | "pause" | "halt"): void {
    this.connectGeneration += 1;
    for (const name of [...this.handles.keys()]) this.clear(name);
    this.stopPolling();
    this.deactivateAll();
    this.abandon(cause);
  }

  private abandon(cause: "stop" | "pause" | "halt" | "stale"): void {
    const ws = this.socket;
    this.socket = null;
    this.clear("liveness");
    if (!ws) return;
    ws.onopen = null;
    ws.onmessage = null;
    ws.onclose = null;
    ws.onerror = null;
    if (cause === "stop" && this.disconnectSupported) disconnect(ws, this.nextRequestId(), this.timers);
    else closeSocket(ws, cause === "stale");
  }

  // 프레임 -------------------------------------------------------------------
  private handleFrame(raw: unknown): void {
    if (typeof raw !== "string") return;
    let message: { type?: unknown } & Record<string, unknown>;
    try {
      message = JSON.parse(raw) as typeof message;
    } catch {
      return;
    }
    if (!message || typeof message !== "object") return;
    this.socketHadFrame = true;
    this.arm("liveness", OPS_LIVE_TIMING.idleMs, () => this.handleStale());
    switch (message.type) {
      case "hello": this.handleHello(message as unknown as OpsHelloMessage); break;
      case "event": this.dispatchEvent(message as unknown as OpsLiveEvent); break;
      case "reset": this.handleReset(message as unknown as OpsResetMessage); break;
      case "hb": this.applyDelivered((message as unknown as OpsHeartbeatMessage).delivered_through); this.touch(); break;
      case "bye": this.byeDelayMs = (message as unknown as OpsByeMessage).reconnect_after_ms ?? null; break;
      case "subscribed": if (typeof message.id === "string") this.requests.delete(message.id); break;
      case "error": this.handleError(message as unknown as OpsLiveErrorMessage); break;
      default: break; // pong·모르는 type은 무시(additive 확장)
    }
  }

  private handleHello(hello: OpsHelloMessage): void {
    if (this.disconnectSupported !== undefined) return; // 같은 연결의 첫 hello만 협상한다.
    this.disconnectSupported = hello.disconnect_supported === true;
    const generation = this.connectGeneration;
    this.failures = 0;
    this.authRetried = false;
    this.byeDelayMs = null;
    if (this.polling) this.stopPolling();
    this.setState("live");
    if (generation !== this.connectGeneration) return; // 상태 콜백에서 중지하거나 재시작했다.
    const ended = this.checkLedger(hello.ledger_id);
    const pending = [...this.subs.values()].filter((record) => this.isReady(record));
    if (pending.length) this.sendSubscribe(pending);
    // 구독 프레임을 보낸 뒤 알린다(호출자가 곧바로 resume해도 같은 구독을 두 번 보내지 않게).
    for (const record of ended) this.notifyReset(record, "ledger_changed");
  }

  private dispatchEvent(event: OpsLiveEvent): void {
    if (!event || !Array.isArray(event.sub_ids)) return;
    let delivered = false;
    for (const subId of event.sub_ids) {
      const record = this.active.get(subId);
      if (!record) continue;
      if (event.seq !== null && event.seq !== undefined) {
        let seq: bigint;
        try {
          seq = BigInt(event.seq);
        } catch {
          continue;
        }
        if (record.floor !== null && seq <= record.floor) continue;
        const key = `${event.topic}\u0000${event.key}`;
        const previous = record.seen.get(key);
        if (previous !== undefined && seq <= previous) continue;
        record.seen.set(key, seq);
        record.since = maxSeq(record.since, event.seq);
        if (record.seen.size > MAX_SEEN_PER_SUB) this.compact(record);
      }
      delivered = true;
      this.opts.onEvent(record.name, event);
    }
    if (delivered) this.touch();
  }

  /** 원장이 바뀌었거나(DB 복원·재생성) 구독의 스냅샷 원장과 다르면 그 구독을 끝낸다. 알림은 호출자가 보낸다. */
  private checkLedger(ledgerId: string): SubRecord[] {
    const changed = this.ledgerId !== null && this.ledgerId !== ledgerId;
    this.ledgerId = ledgerId;
    const ended: SubRecord[] = [];
    for (const record of this.subs.values()) {
      if (!record.durable || record.ended || record.since === null) continue;
      const stale = record.ledgerId !== null ? record.ledgerId !== ledgerId : changed;
      if (stale) {
        this.endSub(record, "ledger_changed", false);
        ended.push(record);
      } else {
        record.ledgerId = ledgerId;
      }
    }
    return ended;
  }

  /** 구독 요청이 거절됐다(`SCOPE_DENIED`·`UNAVAILABLE` 등). 그 요청의 구독을 끝내고 알린다. */
  private handleError(message: OpsLiveErrorMessage): void {
    const id = typeof message.id === "string" ? message.id : null;
    const subIds = id ? this.requests.get(id) : undefined;
    if (!id || !subIds) return;
    this.requests.delete(id);
    for (const subId of subIds) {
      const record = this.active.get(subId);
      if (record) this.endSub(record, `error:${message.code}`);
    }
  }

  private handleReset(message: { sub_id: string; reason: string }): void {
    const record = this.active.get(message.sub_id);
    if (record) this.endSub(record, message.reason);
  }

  private applyDelivered(delivered: Readonly<Record<string, string>> | undefined): void {
    if (!delivered) return;
    for (const [subId, seq] of Object.entries(delivered)) {
      const record = this.active.get(subId);
      if (record && record.durable) record.since = maxSeq(record.since, seq);
    }
  }

  private endSub(record: SubRecord, reason: string, notify = true): void {
    if (record.subId) this.active.delete(record.subId);
    record.subId = null;
    record.ended = true;
    record.epoch += 1;
    this.forget(record.name);
    if (notify) this.notifyReset(record, reason);
  }

  private notifyReset(record: SubRecord, reason: string): void {
    const epoch = record.epoch;
    this.opts.onReset(record.name, reason, (since, ledgerId) => {
      if (this.subs.get(record.name) === record && record.ended && record.epoch === epoch) this.resubscribe(record.name, since, ledgerId);
    });
  }

  private isReady(record: SubRecord): boolean {
    return !record.ended && (!record.durable || record.since !== null);
  }

  /** 연결이 live면 준비된 구독을 보낸다. 스냅샷 원장이 연결 원장과 다른 구독은 reset으로 알린다. */
  private subscribeReady(records: readonly SubRecord[]): void {
    if (this.polling && this.running && !this.paused && records.some((record) => record.durable && this.isReady(record))) {
      // polling 중 새로 준비된 원장 구독은 다음 주기를 기다리지 않고 바로 읽는다
      void this.pollOnce();
      return;
    }
    if (this.currentState !== "live" || !this.socket) return;
    const ready: SubRecord[] = [];
    const stale: SubRecord[] = [];
    for (const record of records) {
      if (!this.isReady(record)) continue;
      if (record.durable && this.ledgerId !== null && record.ledgerId !== null && record.ledgerId !== this.ledgerId) stale.push(record);
      else ready.push(record);
    }
    if (ready.length) this.sendSubscribe(ready);
    for (const record of stale) this.endSub(record, "ledger_changed");
  }

  // 구독 프레임 ----------------------------------------------------------------
  private assignSubId(record: SubRecord): string {
    if (record.subId) this.active.delete(record.subId);
    this.generation += 1;
    record.subId = `${record.name}#${this.generation}`;
    this.active.set(record.subId, record);
    return record.subId;
  }

  private sendSubscribe(records: readonly SubRecord[]): void {
    if (!this.socket) return;
    const subs = records.map((record) => {
      const spec: { sub_id: string; topic: string; filter?: Readonly<Record<string, string>>; since?: string } = {
        sub_id: this.assignSubId(record),
        topic: record.topic,
      };
      if (record.filter) spec.filter = record.filter;
      if (record.durable && record.since !== null) spec.since = record.since;
      return spec;
    });
    const id = this.nextRequestId();
    this.requests.set(id, subs.map((spec) => spec.sub_id));
    this.send({ type: "subscribe", id, subs });
  }

  private unsubscribe(record: SubRecord): void {
    if (!record.subId) return;
    const subId = record.subId;
    this.active.delete(subId);
    record.subId = null;
    if (this.socket && this.currentState === "live") this.send({ type: "unsubscribe", id: this.nextRequestId(), sub_ids: [subId] });
  }

  private deactivateAll(): void {
    for (const record of this.subs.values()) record.subId = null;
    this.active.clear();
    this.requests.clear();
  }

  private forget(name: string): void {
    const record = this.subs.get(name);
    if (!record) return;
    record.seen.clear();
    record.floor = null;
  }

  private compact(record: SubRecord): void {
    if (record.since === null) return;
    const floor = BigInt(record.since);
    record.floor = floor;
    for (const [key, seq] of record.seen) if (seq <= floor) record.seen.delete(key);
  }

  private nextRequestId(): string {
    this.requestSeq += 1;
    return `r${this.requestSeq}`;
  }

  private send(frame: unknown): void {
    try {
      this.socket?.send(JSON.stringify(frame));
    } catch {
      // 닫히는 중인 소켓 — close 처리에서 재연결한다
    }
  }

  // polling 대체(§5.10) ----------------------------------------------------------
  private enterPolling(): void {
    this.polling = true;
    this.setState("polling");
    this.deactivateAll();
    void this.pollOnce();
    if (!this.pollingOnly) this.arm("wsRetry", OPS_LIVE_TIMING.wsRetryWhilePollingMs, () => void this.connect());
  }

  private stopPolling(): void {
    this.polling = false;
    this.pollGeneration += 1;
    this.clear("poll");
    this.clear("wsRetry");
  }

  private async pollOnce(): Promise<void> {
    this.clear("poll");
    const poll = this.opts.poll;
    if (!this.polling || !poll) return;
    const records = [...this.subs.values()].filter((record) => record.durable && this.isReady(record));
    if (!records.length) {
      this.arm("poll", OPS_LIVE_TIMING.pollIntervalMs, () => void this.pollOnce());
      return;
    }
    const specs = records.map((record) => ({
      sub_id: record.subId ?? this.assignSubId(record),
      topic: record.topic,
      filter: record.filter,
      since: record.since,
    }));
    const generation = ++this.pollGeneration;
    let data: OpsLivePollData;
    try {
      data = await poll(b64urlJson(specs));
    } catch (error) {
      if (generation !== this.pollGeneration || !this.polling) return;
      if (isOpsAccessDenied(error)) return this.halt("unauthorized");
      this.setState("offline");
      this.arm("poll", OPS_LIVE_TIMING.pollIntervalMs, () => void this.pollOnce());
      return;
    }
    if (generation !== this.pollGeneration || !this.polling) return;
    this.setState("polling");
    // 원장이 바뀌었으면 이 응답의 이벤트는 옛 since 기준이라 버린다(끝난 구독의 sub_id는 active에서 빠진다).
    const ended = typeof data.ledger_id === "string" ? this.checkLedger(data.ledger_id) : [];
    for (const event of data.events ?? []) this.dispatchEvent(event);
    for (const reset of data.resets ?? []) this.handleReset(reset);
    this.applyDelivered(data.delivered_through);
    for (const record of ended) this.notifyReset(record, "ledger_changed");
    this.touch();
    const full = (data.events?.length ?? 0) >= OPS_LIVE_POLL_MAX_EVENTS;
    this.arm("poll", full ? 0 : OPS_LIVE_TIMING.pollIntervalMs, () => void this.pollOnce());
  }

  // 보조 ---------------------------------------------------------------------
  private arm(name: TimerName, ms: number, callback: () => void): void {
    this.clear(name);
    const handle = this.timers.setTimeout(() => {
      this.handles.delete(name);
      callback();
    }, ms);
    this.handles.set(name, handle);
  }

  private clear(name: TimerName): void {
    if (!this.handles.has(name)) return;
    this.timers.clearTimeout(this.handles.get(name));
    this.handles.delete(name);
  }

  private setState(state: OpsLiveState): void {
    if (state === this.currentState) return;
    this.currentState = state;
    this.opts.onStateChange?.(state);
  }

  private touch(): void {
    const at = this.opts.now?.() ?? Date.now();
    this.lastActivity = at;
    this.opts.onActivity?.(at);
  }
}
