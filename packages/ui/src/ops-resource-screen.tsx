// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"use client";

import { useEffect, useState, type ReactNode } from "react";
import { z } from "zod";
import type { OpsEnvelope, OpsResources } from "./ops-contract.js";
import { isOpsAccessDenied } from "./ops-live-client.js";
import { useOpsQuery } from "./ops-query.js";
import { ResourceBoard } from "./ops-resource-board.js";

const metric = z.number().nullable();
const text = z.string().nullable();
const scope = z.enum(["app", "instance", "unknown"]).optional();
const pressure = z.object({
  cpu_some_avg10: metric.optional(), mem_some_avg10: metric.optional(),
  io_some_avg10: metric.optional(), io_full_avg10: metric.optional(),
  cpu_some_pct_2m: metric.optional(), mem_some_pct_2m: metric.optional(),
  io_some_pct_2m: metric.optional(), io_full_pct_2m: metric.optional(),
});

// 리소스 원천별 결측은 null로 보존한다. 화면에 쓰지 않는 서버 확장 필드는 버린다(화면이 쓰는 선택 필드는 모두 둔다).
export const opsResourcesSchema: z.ZodType<OpsResources> = z.object({
  hosts: z.array(z.object({
    host: z.string(), sampled_at: z.string(), cpu_pct: metric, load1: metric,
    mem_total_bytes: metric, mem_used_bytes: metric, psi: pressure.nullable(),
    disks: z.array(z.object({
      mount: z.string(), total_bytes: metric, used_bytes: metric, avail_bytes: metric.optional(),
    })).nullable(),
  })).nullable(),
  containers: z.array(z.object({
    name: z.string(), host: z.string(), cpu_pct: metric, mem_bytes: metric, mem_limit_bytes: metric,
    net_rx_bps: metric, net_tx_bps: metric, state: text, health: text,
    sampled: z.boolean().optional(), shared_network: z.boolean().optional(),
    // Docker socket 메타데이터(Prometheus 표본 밖 컨테이너 포함). 화면이 쓰므로 버리지 않는다.
    container_id: text.optional(), image: text.optional(), service: text.optional(), status_text: text.optional(),
  })).nullable(),
  db: z.object({
    size_bytes: z.number(), lock_waits: z.number(),
    dead_tuple_top: z.array(z.object({ table: z.string(), n_dead_tup: z.number(), last_autovacuum: text })),
    long_transactions: z.array(z.object({
      pid: z.number(), state: text, xact_age_ms: z.number(), application_name: text, query_fingerprint: text,
    })),
  }).nullable(),
  valkey: z.object({ connected_clients: metric, used_memory: metric }).nullable(),
  concurrency: z.array(z.object({
    key: z.string(), active: z.number(), pending_steps: z.number(), slots: metric, scope,
    kind: z.enum(["pool", "tag", "unknown"]).optional(),
  })).nullable(),
  run_queue: z.object({
    queued: metric, in_progress: metric, max_concurrent: metric, counts_scope: scope, limit_scope: scope,
  }).nullable(),
});

const snapshot = z.object({
  data: opsResourcesSchema,
  meta: z.object({
    request_id: z.string().min(1), duration_ms: z.number(), generated_at: text.optional(),
    sources: z.array(z.object({
      name: z.string(), status: z.enum(["ok", "stale", "unavailable"]),
      reason: text.optional(), checked_at: z.string(),
    })).nullish(),
  }),
}) satisfies z.ZodType<OpsEnvelope<OpsResources>>;

export type OpsResourceScreenProps = {
  /** 상위 화면이 역할만 확인하는 앱에서는 세션이 열릴 때 서버의 제공 목록도 확인한다. */
  loadCapabilities?: (signal: AbortSignal) => Promise<{ data: { capabilities: string[] } }>;
  loadResources: (signal: AbortSignal) => Promise<OpsEnvelope<OpsResources>>;
  /** 자동 조회 대신 수동으로 갱신하는 화면은 false를 전달한다. */
  intervalMs?: number | false;
  errorMessage?: (error: unknown) => string | null;
  renderRefresh?: (refresh: () => void, loading: boolean) => ReactNode;
};

function deniedRead(error: unknown) {
  // 개별 ID가 없는 고정 경로다. 권한 거부를 404로 숨기는 앱에서도 재조회를 멈춘다.
  return isOpsAccessDenied(error) || (!!error && typeof error === "object" && "status" in error && error.status === 404);
}

/** OpsSessionBoundary 안에서만 마운트한다. 세션 간에 표본을 캐시하지 않는다. */
export function OpsResourceScreen({ loadCapabilities, ...props }: OpsResourceScreenProps) {
  const access = useOpsQuery("resource-access", async signal => {
    const names = (await loadCapabilities?.(signal))?.data?.capabilities;
    return Array.isArray(names) && names.includes("resources");
  }, { enabled: !!loadCapabilities });
  if (loadCapabilities && !access.data) {
    return <ResourceBoard loading={access.loading}
      error={access.loading ? null : "자원 조회 권한을 확인해 주세요."}
      onRetry={access.failed && !deniedRead(access.error) ? access.retry : undefined} />;
  }
  return <ResourceSnapshot {...props} />;
}

function ResourceSnapshot({
  loadResources, intervalMs = 30_000, errorMessage, renderRefresh,
}: OpsResourceScreenProps) {
  const [refreshing, setRefreshing] = useState(false);
  const { data, failed, error, loading, refresh, retry } = useOpsQuery("resources", async signal => {
    try {
      const result = await loadResources(signal);
      signal.throwIfAborted();
      return snapshot.parse(result);
    } finally {
      if (!signal.aborted) setRefreshing(false);
    }
  });
  const denied = failed && deniedRead(error);
  useEffect(() => {
    if (denied || !intervalMs || !Number.isFinite(intervalMs) || intervalMs < 0) return;
    const timer = setInterval(refresh, intervalMs);
    return () => clearInterval(timer);
  }, [denied, intervalMs, refresh]);

  const message = denied ? "자원 조회 권한을 확인해 주세요." : "운영 정보를 읽지 못했습니다.";
  return <>
    {data && renderRefresh?.(() => { setRefreshing(true); refresh(); }, refreshing)}
    <ResourceBoard data={data?.data} meta={data?.meta} loading={loading}
      error={failed ? errorMessage?.(error) || message : null} onRetry={denied ? undefined : retry} />
  </>;
}
