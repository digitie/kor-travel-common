// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import type { OpsHost, OpsMeta, OpsResources } from "./ops-contract.gen.js";
import {
  formatBytes, formatCount, OpsFacts, OpsGeneratedAt, OpsMeter, OpsScreenFallback,
  OpsSection, OpsSourceNotice, rollupSources, type OpsScreenStateProps,
} from "./ops-screen-parts.js";
import { KstTime } from "./ops-time.js";
import { formatDurationMs } from "./ops-time-format.js";

export type ResourceBoardProps = OpsScreenStateProps & {
  data?: OpsResources | null;
  meta?: OpsMeta | null;
};

function percent(value: number | null | undefined) {
  return value == null || !Number.isFinite(value) ? "—" : value.toFixed(1) + "%";
}

function capacity(label: string, used: number | null, total: number | null) {
  const text = formatBytes(used) + " / " + formatBytes(total);
  if (used == null || !total) return text;
  return <OpsMeter label={label} ratio={used / total} text={text} />;
}

function Host({ host }: { host: OpsHost }) {
  const p = host.psi;
  const twoMinutes = p && [p.io_full_pct_2m, p.io_some_pct_2m, p.cpu_some_pct_2m, p.mem_some_pct_2m]
    .some((value) => value != null);
  return (
    <OpsSection slot="resource-host" title={host.host} actions={<KstTime value={host.sampled_at} />}>
      <OpsFacts items={[
        ["CPU 사용률", percent(host.cpu_pct)],
        ["부하 평균(1분)", host.load1?.toFixed(2)],
        ["메모리", capacity(host.host + " 메모리", host.mem_used_bytes, host.mem_total_bytes)],
      ]} />
      {host.disks?.length ? host.disks.map((disk) => (
        <div key={disk.mount} className="flex flex-wrap items-center gap-2 break-all text-sm">
          디스크 {disk.mount} {capacity(host.host + " 디스크 " + disk.mount, disk.used_bytes, disk.total_bytes)}
        </div>
      )) : <p className="text-sm">디스크 확인 불가</p>}
      <p className="text-sm font-medium">자원 대기율(PSI{p ? twoMinutes ? " · 2분" : " · 10초" : ""})</p>
      <OpsFacts items={[
        ["CPU 일부", percent(twoMinutes ? p?.cpu_some_pct_2m : p?.cpu_some_avg10)],
        ["메모리 일부", percent(twoMinutes ? p?.mem_some_pct_2m : p?.mem_some_avg10)],
        ["입출력 일부", percent(twoMinutes ? p?.io_some_pct_2m : p?.io_some_avg10)],
        ["입출력 전체", percent(twoMinutes ? p?.io_full_pct_2m : p?.io_full_avg10)],
      ]} />
    </OpsSection>
  );
}

const grid = "grid min-w-0 gap-3 lg:grid-cols-2";
const unavailable = "확인 불가";

function Containers({ containers }: { containers: OpsResources["containers"] }) {
  return (
    <OpsSection title="컨테이너" slot="resource-containers">
      {!containers?.length && <p>{containers ? "관측된 컨테이너가 없습니다." : unavailable}</p>}
      <div className={grid}>
        {containers?.map((item) => (
          <div key={item.host + "/" + item.name} className="min-w-0 space-y-2">
            <p className="break-all font-medium">{item.host} · {item.name}</p>
            <OpsFacts items={[
              ["CPU(코어 기준)", percent(item.cpu_pct)],
              ["메모리 / 한도", capacity(item.name + " 메모리", item.mem_bytes, item.mem_limit_bytes)],
              ["수신 / 송신", formatCount(item.net_rx_bps) + " / " + formatCount(item.net_tx_bps) + " bit/s"],
              ["상태 / 건강 검사", (item.state ?? "—") + " / " + (item.health ?? "—")],
            ]} />
          </div>
        ))}
      </div>
    </OpsSection>
  );
}

function Database({ db }: { db: OpsResources["db"] }) {
  return (
    <OpsSection title="PostgreSQL" slot="resource-db">
      {db ? <>
        <OpsFacts items={[
          ["크기", formatBytes(db.size_bytes)], ["잠금 대기", formatCount(db.lock_waits)],
          ["장기 트랜잭션", formatCount(db.long_transactions.length)],
        ]} />
        {db.long_transactions.map((tx) => (
          <p key={tx.pid} className="break-all">PID {tx.pid} · {tx.application_name || "—"} · {tx.state ?? "—"} · {formatDurationMs(tx.xact_age_ms)}</p>
        ))}
        <p className="font-medium">삭제 행이 많은 테이블 · 최근 자동 정리</p>
        {!db.dead_tuple_top.length && <p>표시할 테이블이 없습니다.</p>}
        {db.dead_tuple_top.map((table) => (
          <p key={table.table} className="break-all">{table.table} · {formatCount(table.n_dead_tup)}행 · <KstTime value={table.last_autovacuum} /></p>
        ))}
      </> : <p>{unavailable}</p>}
    </OpsSection>
  );
}

function Queue({ queue, pools }: { queue: OpsResources["run_queue"]; pools: OpsResources["concurrency"] }) {
  return (
    <OpsSection title="Dagster 실행 대기열" slot="resource-queue">
      {queue ? <OpsFacts items={[
        ["대기", formatCount(queue.queued)], ["진행 중", formatCount(queue.in_progress)],
        ["최대 동시 실행", formatCount(queue.max_concurrent)],
      ]} /> : <p>{unavailable}</p>}
      <p className="font-medium">동시 실행 풀</p>
      {!pools?.length && <p>{pools ? "등록된 풀이 없습니다." : unavailable}</p>}
      {pools?.map((pool) => (
        <p key={pool.key} className="break-all">{pool.key} · 사용 {formatCount(pool.active)} / {formatCount(pool.slots)}
          {" · 대기 단계 "}{formatCount(pool.pending_steps)}</p>
      ))}
    </OpsSection>
  );
}

export function ResourceBoard({ data, meta, loading, error, onRetry }: ResourceBoardProps) {
  if (!data || error) return <OpsScreenFallback slot="resource-board" loading={loading} error={error} onRetry={onRetry} />;
  const available = (name: string) => rollupSources(meta?.sources, [name]).status !== "unavailable";
  const hosts = available("prometheus") ? data.hosts : null;
  const containers = available("prometheus") ? data.containers : null;
  const queue = available("dagster") ? data.run_queue : null;
  const pools = available("dagster") ? data.concurrency : null;
  const db = available("postgres") ? data.db : null;
  const valkey = available("valkey") ? data.valkey : null;
  return (
    <div data-slot="resource-board" className="min-w-0 space-y-4 text-sm tabular-nums">
      <OpsSourceNotice meta={meta} />
      <OpsGeneratedAt meta={meta} />
      <div className={grid}>
        {hosts?.length ? hosts.map((host) => <Host key={host.host} host={host} />) : <p>호스트 확인 불가</p>}
      </div>
      <Containers containers={containers} />
      <div className={grid}>
        <Queue queue={queue} pools={pools} />
        <Database db={db} />
        {(valkey || meta?.sources?.some((source) => source.name === "valkey")) && (
          <OpsSection title="Valkey" slot="resource-valkey">
            {valkey ? <OpsFacts items={[
              ["메모리", formatBytes(valkey.used_memory)], ["연결 수", formatCount(valkey.connected_clients)],
            ]} /> : <p>{unavailable}</p>}
          </OpsSection>
        )}
      </div>
    </div>
  );
}
