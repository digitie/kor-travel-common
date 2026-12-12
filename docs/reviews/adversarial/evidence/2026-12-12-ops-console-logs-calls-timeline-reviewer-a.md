<!-- Reviewer A 원본 결과: 서브에이전트 최종 보고의 전사. finding ID·심각도·위치·근거·verdict는 그대로이고 문장은 일부 축약했다(원 transcript 파일은 남지 않았다). 수정하지 않는다. -->

# Reviewer A — 2026-12-12 ops-console logs·calls·timeline (PR #120)

- Role: Reviewer A. Lens: consumer contract and frontend correctness (contract fidelity, status registry, accessibility, markup, security).
- Start / end: 2026-12-12 16:44:01 KST to 16:47:48 KST.
- Commit and tree: `git rev-parse HEAD` = `01373589d3e45c9d6af10a578b01b3955085c3bc` at start and end; `git status --porcelain=v1` empty at start and end. Base 02d08af.
- Read-only disclosure: ran `node scripts/gen-ops-contract.mjs --check`; the script has no check mode and rewrote `ops-contract.gen.ts` byte-identically (status stayed clean) — confirms gen.ts in sync. Only mtime changed.

## Files reviewed

models.py (new models), test_ops_primitives.py, ops-contract.schema.json·gen.ts (additive diff), ops-explorer-parts.tsx, ops-log-viewer.tsx, ops-call-tables.tsx, ops-dependency-health.tsx, ops-request-explorer.tsx, ops-request-timeline.tsx, ops.ts, CHANGELOG, T-324; producers/primitives store.py, log_handler.py, request_log.py, request_id.py, ops-status.ts, ops-badges.tsx, ops-time.tsx, ops-json.tsx, ops-cursor-pager.tsx, ops-filter-bar.tsx, tabs.tsx, virtual-table.tsx; spec §2.2, §2.3, §3.2, §4.2, §4.3, §4.8, §5.4, §9.1–9.4, §10.

## Checks run

- vitest `ops-log-viewer.test.tsx`·`ops-explorer.test.tsx` 29/29 pass.
- Schema drift: `python3 -m kortravelcommon.ops.models` (pydantic 2.12.5) identical to committed schema. gen.ts regen no change.
- Diff additive only (single deletion in docs/tasks.md).
- ErrorCode probe: Python `re` matches `TIMEOUT\n` but `InboundRequestRecord` rejects it (A-P3-10).

## Findings

**A-P2-01 — After a filter/tab change, the list keeps showing the old filter's rows and next-page cursor.** `ops-explorer-parts.tsx:159,162,167-173`; `ops-log-viewer.tsx:288-293`; `ops-call-tables.tsx:325-327`. On filterKey change `useOpsCursorList` sets `{status:"loading", page: prev.page}` and keeps `prev.page` on error; `items`/`nextCursor` belong to the previous filter; LogExplorer skeleton only when rows empty; CursorPager stays enabled with old nextCursor. Scenarios: tab 시스템→감사 fetch fails → system logs under 감사 tab with error banner; clicking 다음 while loading sends new filters with old-fingerprint cursor → 422 `CURSOR_TAMPERED`. Affects LogExplorer, CallsSection, InboundSection. Recommendation: clear or key the page by filterKey; expose nextCursor only when ready / disable pager while loading or error; tests.

**A-P2-02 — Live tail drops `log.tail` lines arriving while the snapshot is loading; page type cannot carry `meta.live_cursor`.** `ops-log-viewer.tsx:198-202`; `OpsPage` `ops-explorer-parts.tsx:113-117`. `accept` returns early when status ≠ ready; `OpsPage` lacks `liveCursor`; §3.2/§5.6 require gap-free handoff. Lines committed after the snapshot read and delivered before the HTTP response are discarded and absent from the snapshot. Recommendation: buffer during loading and merge on resolve deduped by log_id, or add `liveCursor` to `OpsPage` and expose it; document the contract.

**A-P2-03 — Above `maxLiveRows`, oldest live rows are dropped without indication, leaving a gap above snapshot rows.** `ops-log-viewer.tsx:210-211, 218, 281`. Unpaused path discards `dropped`; resume resets `dropped`; notice only while paused; contradicts T-324 fixed decision ("그 사실을 보인다"). Recommendation: count drops in every mode and show a persistent notice, or drop the snapshot tail and force a first-page re-read.

**A-P3-04 — LogExplorer tabs have no tabpanel; `aria-controls` dangling.** `ops-log-viewer.tsx:256-263`. Recommendation: wrap the table in one `TabsContent` or use a segmented control.

**A-P3-05 — `OpsRefLink` doc comment wrong; "상세" links share the same name.** `ops-explorer-parts.tsx:38-39,47`; `ops-call-tables.tsx:196`. With `label`, name is the label; every row's link is "상세"; unsafe href renders inert "상세" span. Recommendation: aria-label including id; render nothing when unsafe and labelled.

**A-P3-06 — Every quota meter has the identical accessible name "quota 사용량".** `ops-call-tables.tsx:73`. Recommendation: include target.

**A-P3-07 — Live region re-announces on every incoming line while paused.** `ops-log-viewer.tsx:277-282`. Recommendation: announce transitions only, counter outside live region or throttled.

**A-P3-08 — Status-like labels/codes bypass the registry.** `ops-call-tables.tsx:143` ("응답 없음"), `:81` ("한도 임박"), raw `사유 {reason}` in `ops-explorer-parts.tsx:80`, `ops-dependency-health.tsx:76`. Recommendation: registry entries and a reason-label map with generic fallback.

**A-P3-09 — `RequestTimeline` renders nothing on error without `onRetry`.** `ops-request-timeline.tsx:81, 91`. Recommendation: always render the error; retry button only with `onRetry`.

**A-P3-10 — Producer vs model disagree on `ErrorCode` with trailing newline.** `request_log.py:37,45` (`re.match` with `$`) vs `models.py:55`. One such row breaks a `/calls/inbound` page serialization; same `$` pattern in `request_id.py` `_VALID` (older code). Recommendation: `re.fullmatch`/`\Z` in producers.

**A-P3-11 — `DependencyStatus` is a field-for-field copy of `SourceStatus`.** Recommendation: alias/subclass or document why separate.

## Scenarios attacked with no finding

HTML/script injection (all text rendering, no dangerouslySetInnerHTML); href scheme (`javascript:`, `data:`, leading whitespace rejected; `https://` allowed by design); JSON modal double redaction; contract vs producers (`ops_log`/`log.tail` fields fit `LogRecord` under extra=forbid; `ops_request_log` maps 1:1; level CHECK = `LogLevel`; KST serialization tested); generation additive, snapshot current; registry (log_level labels, http tones UX-G5.4, source badges, unknown/unparseable/aged never ok, quota_exhausted warning, consistent label tones); RequestExplorer regex = Python, label/aria wiring; `mergeDependencyStatus` out-of-order; quota maths clamped; live dedupe by log_id.

## Remaining uncertainty

Python pytest not run (no venv; schema drift checked manually). No Playwright/screen reader. JsonModal/ops-redaction internals not reviewed. useEffectEvent timing not render-tested.

## Verdict: CONDITIONAL

No P0/P1. Fix A-P2-01, A-P2-02, A-P2-03 (or explicit disposition with tests) before merge; P3 fix or deferred with disposition.
