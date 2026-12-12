<!-- Reviewer B 원본 결과: 서브에이전트 최종 보고의 전사. finding ID·심각도·위치·근거·verdict는 그대로이고 문장은 일부 축약했다(원 transcript 파일은 남지 않았다). 수정하지 않는다. -->

# Reviewer B — 2026-12-12 ops-console logs·calls·timeline (PR #120)

- Role: Reviewer B. Lens: React state and live-tail correctness, performance, consumer API.
- Started / ended: 2026-12-12 16:44 / 16:50 KST.
- Commit: `01373589d3e45c9d6af10a578b01b3955085c3bc`; HEAD matched at start and end; `git status --porcelain=v1` empty both times; no repo changes. Diff `02d08af..0137358`.

## Files reviewed

ops-explorer-parts.tsx, ops-log-viewer.tsx, ops-call-tables.tsx, ops-dependency-health.tsx, ops-request-explorer.tsx, ops-request-timeline.tsx, ops.ts; context ops-live.ts, ops-live-client.ts (dedupe 109–118, 480–483), ops-cursor-pager.tsx, ops-contract.gen.ts, vitest.config.ts; tests ops-log-viewer.test.tsx, ops-explorer.test.tsx; spec §2.2, §3.2, §4.2, §4.8, §5.4–5.6, §5.9, §5.10, §9.3, §12.

## Checks run

Scratch vitest file outside the repo (session scratchpad `reviewB/probe.test.tsx`, vitest 5.1.0, jsdom, WSL) with 4 probes P-A..P-D; each confirmed its target bug. PR's own tests read, not re-run.

## Findings

**B-P1-01 — Live tail permanently loses lines arriving while the snapshot is reloading.** `ops-log-viewer.tsx:202` (`if (!onFirstPage || list.status !== "ready" || …) return;`), `:198-199` (live rows cleared on every status change). Probe P-B: first page `[a]`, `refreshKey` bump, push `late` while second fetch pending, second snapshot resolves `[a]` → rows `["msg a"]`. `OpsLiveClient` drops re-delivery per `(topic,key)` seq (`ops-live-client.ts:480-483`, §5.5) and log.tail keys are unique log_ids, so even `resume(newCursor)` cannot bring it back. Triggers: typing in q, refreshKey bump, 처음 from page 2, page size change, retry. Breaks §3.2/§5.6 gap-free promise. Recommendation: buffer while loading (bounded), merge on ready deduped by log_id; better keep `seq` in feed records and drop `seq <= liveCursor`; test with deferred fetch.

**B-P2-01 — `useOpsCursorList` resurrects an old page-2 cursor on filter A → B → A.** `ops-explorer-parts.tsx:149,153`. Probe P-A: page 1 → 다음 (c2) → min_level=ERROR → back to all → last request `{"cursor":"c2",…,"filters":{"source":"system"}}`, screen page 2. Live tail off there. Contradicts hook doc. Recommendation: reset stored state on filterKey change; A→B→A test.

**B-P2-02 — While a filter change is loading, old filter's `nextCursor` and rows stay live.** `ops-explorer-parts.tsx:159,162,173`; pager wiring `ops-log-viewer.tsx:292`, `ops-call-tables.tsx:326,344`. Probe P-C: 다음 enabled during load; click sent `{"cursor":"A-c2","filters":{…,"min_level":"ERROR"}}`; error banner over old rows. → 422 `CURSOR_TAMPERED`; stale `sources` too. Recommendation: expose page only when it belongs to current filterKey; disable pager while loading; drop previous rows on error after filter change.

**B-P2-03 — Live rows capped from the old end leave a hidden gap above snapshot rows.** `ops-log-viewer.tsx:170-172,210,218`. Probe P-D: maxLiveRows=2, snapshot `[s1]`, lines 1,2,3 unpaused → `["msg 3","msg 2","msg s1"]`, status "실시간 tail 중"; line 1 vanished. Resume after paused overflow resets `dropped`. Recommendation: on overflow refetch first page or truncate snapshot tail, or render explicit "N건 생략 — 새로 읽기" separator.

**B-P2-04 — No way to get `live_cursor`/`ledger_id` out of the snapshot; §5.6/§5.9 flow can't be wired cleanly.** `ops-explorer-parts.tsx:113-117`; no snapshot callback in props. useOpsLive subscribes durable topics only once `since` exists; server rejects without since (`SINCE_REQUIRED`); log.tail is durable. Consumers would grab live_cursor as a side effect in fetchPage; uncontrolled mode hides current filters; TanStack invalidation does nothing. Recommendation: `liveCursor?`, `ledgerId?` on `OpsPage`; `onSnapshot({filters, liveCursor, ledgerId})` prop or accept resubscribe; document a TanStack recipe.

**B-P3-01 — Pure helpers live in "use client" modules, against the barrel's server-safe promise.** isValidRequestId, logTailFilter, matchesLogFilters, logRecordFromLiveEvent, createOpsLogTailFeed, OPS_LOG_*, quotaLevel, formatErrorRate, sortTimelineItems, effectiveDependencyStatus, mergeDependencyStatus, dependencyStatusFromLiveEvent, isSafeOpsHref, isPartialSources. Server page calling isValidRequestId errors. Recommendation: move to non-directive modules (ops-time-format pattern).

**B-P3-02 — Each live event re-renders the whole explorer, no batching.** `ops-log-viewer.tsx:203-212,221`. Three linear scans, two array copies, full render per event. Recommendation: Set of seen ids; coalesce per frame/~100 ms.

**B-P3-03 — Debounce splits one action into two fetches.** `ops-log-viewer.tsx:184-191,267`. 초기화 clears min_level immediately but q after 300 ms; tab switch similar. Debounce untested (all tests use 0). Recommendation: flush on reset/tab change.

**B-P3-04 — CallExplorer loses state on tab switch and refetches on every `call.outbound` event.** `ops-call-tables.tsx:358-393, 264`. Recommendation: lift state or forceMount, coalesce refreshes, apply call.outbound to target table.

**B-P3-05 — Minor.** RequestTimeline isError without onRetry shows nothing; mergeDependencyStatus returns new array when unchanged; live rows ordered by arrival not `at`; options.pageSize read only initially; new fetchPage identity doesn't refetch (undocumented); `paused` survives filter changes.

**B-P3-06 — Tests don't cover risky paths.** Stale/out-of-order responses, abort, events during loading, A→B→A, controlled filters, real debounce, 처음 button, refreshKey clearing, unpaused overflow, StrictMode; overflow test uses empty snapshot.

## Scenarios attacked with no finding

StrictMode double effects; late response after abort; useEffectEvent usage (React 19.3.1); replayed log_id dedupe; non-matching events cause no setState; page 2 ignore; controlled filters fresh object no loop; SSR (DependencyHealthList defers when clock 0; no Date.now in render); XSS; QuotaBar clamps; isValidRequestId anchors/trim; stable timeline sort.

## Remaining uncertainty

Whether React commits `ready` before WS replay frames after a resume called from fetchPage (consumer wiring; part of B-P2-04). Python models not reviewed in depth. PR's own tests/full suite not run.

## Verdict: BLOCK

B-P1-01 silently loses tail lines during normal reloads and seq dedupe makes it permanent. Fix with B-P2-01..04 before PinVi/Map adoption. P3s can follow.
