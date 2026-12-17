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
  const text = (
    <span>
      <span className="whitespace-nowrap">{formatBytes(used)}</span>
      {" / "}
      <span className="whitespace-nowrap">{formatBytes(total)}</span>
    </span>
  );
  if (used == null || !total) return text;
  return <OpsMeter label={label} ratio={used / total} text={text} />;
}

function Pressure({ psi }: { psi: OpsHost["psi"] }) {
  const averages = [psi?.cpu_some_avg10, psi?.mem_some_avg10, psi?.io_some_avg10, psi?.io_full_avg10];
  const rates = [psi?.cpu_some_pct_2m, psi?.mem_some_pct_2m, psi?.io_some_pct_2m, psi?.io_full_pct_2m];
  const windows = [
    { label: "10초", values: averages }, { label: "2분", values: rates },
  ].filter(({ values }) => values.some((value) => value != null));
  if (!windows.length) return <p className="text-sm">자원 대기율(PSI) 확인 불가</p>;
  return windows.map(({ label, values }) => (
    <div key={label} className="space-y-2">
      <p className="text-sm font-medium">자원 대기율(PSI · {label})</p>
      <OpsFacts className="@max-[16rem]/resource-board:grid-cols-1" items={[
        ["CPU 일부", percent(values[0])], ["메모리 일부", percent(values[1])],
        ["입출력 일부", percent(values[2])], ["입출력 전체", percent(values[3])],
      ]} />
    </div>
  ));
}

function Host({ host }: { host: OpsHost }) {
  return (
    <OpsSection slot="resource-host" title={host.host} actions={<KstTime value={host.sampled_at} />}>
      <OpsFacts className="@max-[16rem]/resource-board:grid-cols-1" items={[
        ["CPU 사용률", percent(host.cpu_pct)],
        ["부하 평균(1분)", host.load1?.toFixed(2)],
        ["메모리", capacity(host.host + " 메모리", host.mem_used_bytes, host.mem_total_bytes)],
      ]} />
      {host.disks?.length ? host.disks.map((disk) => (
        <div key={disk.mount} className="flex flex-wrap items-center gap-2 break-all text-sm">
          디스크 {disk.mount}
          {disk.total_bytes == null ? <span>최근 표본 없음</span> : <>
            {capacity(host.host + " 디스크 " + disk.mount, disk.used_bytes, disk.total_bytes)}
            <span>사용 가능 <span className="whitespace-nowrap">{formatBytes(disk.avail_bytes)}</span></span>
          </>}
        </div>
      )) : <p className="text-sm">디스크 확인 불가</p>}
      <Pressure psi={host.psi} />
    </OpsSection>
  );
}

const grid = "grid min-w-0 gap-3 lg:grid-cols-2";
const unavailable = "확인 불가";

function Containers({ containers }: { containers: OpsResources["containers"] }) {
  return (
    <OpsSection title="컨테이너" slot="resource-containers">
      {!containers?.length && <p>{containers ? "관측된 컨테이너가 없습니다." : unavailable}</p>}
      {containers?.length && containers.every((item) => item.sampled === false)
        ? <p role="status">앱별 표본 확인 불가</p> : null}
      <div className={grid}>
        {containers?.map((item) => (
          <div key={item.host + "/" + item.name} className="min-w-0 space-y-2">
            <p className="break-all font-medium">{item.host} · {item.name}</p>
            {(item.container_id || item.service || item.image || item.status_text) && (
              <p data-slot="resource-container-meta" className="break-all text-xs text-muted-foreground">
                {[item.container_id && `ID ${item.container_id.slice(0, 12)}`, item.service && `서비스 ${item.service}`, item.image && `이미지 ${item.image}`, item.status_text].filter(Boolean).join(" · ")}
              </p>
            )}
            {item.sampled === false ? <>
              <p>최근 표본 없음</p>
              {(item.state || item.health) && <p data-slot="resource-container-state">상태 / 건강 검사 {(item.state ?? "—") + " / " + (item.health ?? "—")}</p>}
            </> : <OpsFacts className="@max-[16rem]/resource-board:grid-cols-1" items={[
              ["CPU(코어 기준)", percent(item.cpu_pct)],
              ["메모리 / 한도", capacity(item.host + " " + item.name + " 메모리", item.mem_bytes, item.mem_limit_bytes)],
              ["수신 / 송신", item.shared_network ? "호스트 공유" : formatCount(item.net_rx_bps) + " / " + formatCount(item.net_tx_bps) + " bit/s"],
              ["상태 / 건강 검사", (item.state ?? "—") + " / " + (item.health ?? "—")],
            ]} />}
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
        <OpsFacts className="@max-[16rem]/resource-board:grid-cols-1" items={[
          ["크기", formatBytes(db.size_bytes)], ["잠금 대기 세션", formatCount(db.lock_waits)],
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

function scopeName(scope?: string) {
  if (scope === "app") return "앱";
  if (scope === "instance") return "공유 인스턴스";
  return "범위 미확인";
}

function Queue({ queue, pools }: { queue: OpsResources["run_queue"]; pools: OpsResources["concurrency"] }) {
  return (
    <OpsSection title="Dagster 실행 대기열" slot="resource-queue">
      {queue ? <OpsFacts className="@max-[16rem]/resource-board:grid-cols-1" items={[
        [scopeName(queue.counts_scope) + " 대기", formatCount(queue.queued)],
        [scopeName(queue.counts_scope) + " 진행 중", formatCount(queue.in_progress)],
        [scopeName(queue.limit_scope) + " 한도", formatCount(queue.max_concurrent)],
      ]} /> : <p>{unavailable}</p>}
      <p className="font-medium">동시 실행 제한</p>
      {!pools?.length && <p>{pools ? "등록된 제한이 없습니다." : unavailable}</p>}
      {pools?.map((pool) => (
        <p key={[pool.scope, pool.kind, pool.key].join(":")} className="break-all">
          {scopeName(pool.scope)} · {pool.kind === "tag" ? "태그" : pool.kind === "pool" ? "풀" : "종류 미확인"}
          {" · "}{pool.key} · 사용 {formatCount(pool.active)} / {formatCount(pool.slots)}
          {" · 대기 단계 "}{formatCount(pool.pending_steps)}</p>
      ))}
    </OpsSection>
  );
}

function SourceNotes({ meta }: { meta?: OpsMeta | null }) {
  const failed = meta?.sources?.filter((source) => source.status === "unavailable");
  return <>
    {meta && failed?.length ? <OpsSourceNotice meta={{ ...meta, sources: failed }} /> : null}
    {meta?.sources?.filter((source) => source.status === "stale").map((source) => (
      <p key={source.name} role="status" className="rounded-lg border border-kt-border p-3">
        {source.name} · {source.reason === "INCOMPLETE_SAMPLES"
          ? "일부 지표만 수집했습니다. 확인할 수 없는 값은 — 로 표시합니다."
          : "오래된 표본입니다. 현재 값과 다를 수 있습니다."}
        {" 확인 "}<KstTime value={source.checked_at} />
      </p>
    ))}
  </>;
}

/**
 * Prometheus가 불가여도 컨테이너 목록(Docker socket 메타데이터)은 따로 올 수 있다. 그때는 목록과 메타데이터만
 * 보이고 지표는 "최근 표본 없음"으로 둔다 — 불가한 원천의 수치를 현재 값처럼 보이지 않는다.
 */
function containersFor(data: OpsResources, metricsEnabled: boolean): OpsResources["containers"] {
  if (metricsEnabled) return data.containers;
  if (!data.containers?.length) return null;
  return data.containers.map((item) => ({ ...item, sampled: false }));
}

function HostGroup({ data, enabled }: { data: OpsResources; enabled: boolean }) {
  const hosts = enabled ? data.hosts : null;
  return <>
    <div className={grid}>
      {hosts?.length ? hosts.map((host) => <Host key={host.host} host={host} />) : <p>호스트 확인 불가</p>}
    </div>
    <Containers containers={containersFor(data, enabled)} />
  </>;
}

function sourceState(meta: OpsMeta | null | undefined, name: string, ...values: unknown[]) {
  return {
    provided: values.some((value) => value != null) || meta?.sources?.some((source) => source.name === name),
    enabled: rollupSources(meta?.sources, [name]).status !== "unavailable",
  };
}

export function ResourceBoard({ data, meta, loading, error, onRetry }: ResourceBoardProps) {
  if (!data || error) return <OpsScreenFallback slot="resource-board" loading={loading} error={error} onRetry={onRetry} />;
  const prometheus = sourceState(meta, "prometheus", data.hosts, data.containers);
  const dagster = sourceState(meta, "dagster", data.run_queue, data.concurrency);
  const postgres = sourceState(meta, "postgres", data.db);
  const cache = sourceState(meta, "valkey", data.valkey);
  const valkey = cache.enabled ? data.valkey : null;
  return (
    <div data-slot="resource-board" className="@container/resource-board min-w-0 [overflow-wrap:anywhere] space-y-4 text-sm tabular-nums [&_[data-slot=ops-meter]]:min-w-0 [&_[data-slot=ops-meter]]:flex-wrap">
      <SourceNotes meta={meta} />
      <OpsGeneratedAt meta={meta} />
      {prometheus.provided && <HostGroup data={data} enabled={prometheus.enabled} />}
      <div className={grid}>
        {dagster.provided && <Queue queue={dagster.enabled ? data.run_queue : null} pools={dagster.enabled ? data.concurrency : null} />}
        {postgres.provided && <Database db={postgres.enabled ? data.db : null} />}
        {cache.provided && (
          <OpsSection title="Valkey" slot="resource-valkey">
            {valkey ? <OpsFacts className="@max-[16rem]/resource-board:grid-cols-1" items={[
              ["메모리", formatBytes(valkey.used_memory)], ["연결 수", formatCount(valkey.connected_clients)],
            ]} /> : <p>{unavailable}</p>}
          </OpsSection>
        )}
      </div>
    </div>
  );
}
