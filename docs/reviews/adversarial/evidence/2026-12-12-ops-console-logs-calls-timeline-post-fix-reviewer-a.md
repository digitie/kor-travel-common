<!-- Reviewer A post-fix 원본 결과: 서브에이전트 보고의 전사. finding ID·심각도·위치·근거·verdict는 그대로이고 문장은 일부 축약했다. 수정하지 않는다. -->

# Reviewer A post-fix — 2026-12-12 ops-console logs·calls·timeline (PR #120)

- Role: Reviewer A (post-fix). Start 17:19:24 KST, end 17:23:19 KST. HEAD `963c8180d2cf777d7cc76630b0bbd44051022065`, status clean start/end. Delta `0137358..13fcac0`; `13fcac0..963c818` only docs (ops-console.md, journal.md). gen-ops-contract.mjs not run.
- Checks: vitest ops-log-viewer·ops-explorer 34/34; `python3 -m kortravelcommon.ops.models` byte-identical to committed schema; DependencyStatus schema still standalone def (4 props, required [name,status,checked_at], additionalProperties false, no allOf/$ref), TS only doc comment change; Python probe `_code("TIMEOUT\n")` None, `is_valid_request_id(uuid+"\n")` False, bare True, `isinstance(DependencyStatus(...), SourceStatus)` True. pytest not run (conftest imports dagster).

## Re-check

- A-P2-01 FIXED (viewKey keyed page, nextCursor/liveCursor/ledgerId only when ready, render-time cursor drop covers A→B→A; same for CallsSection/InboundSection).
- A-P2-02 FIXED (loading buffer merged in onLoaded with seq ≤ liveCursor drop / log_id dedupe; OpsPage liveCursor/ledgerId; onSnapshot). Filter-render→effect window: lines discarded under old generation are committed before the new fetch, so the new snapshot contains them. Ledger-reset handled by onReset → reload → resume.
- A-P2-03 FIXED (capLive counts omitted in every mode; LogOmittedNote role=note with reload).
- A-P3-04 FIXED (TabsContent wraps panel; inactive aria-controls standard Radix).
- A-P3-05 FIXED (ariaLabel contains visible "상세"; null when labelled but unsafe/no id; doc corrected).
- A-P3-06 FIXED. A-P3-07 FIXED. A-P3-09 FIXED. A-P3-10 FIXED. A-P3-11 FIXED.
- A-P3-08 DEFERRED — disposition incomplete (A-PF-P3-01).

## Post-fix findings

**A-PF-P3-01 — A-P3-08 deferral points to a non-existent T-324 follow-up; T-324 line 16 contradicts code.** Report row A-P3-08; T-324 fixed decision line 16 ("enum 원문을 렌더하지 않는다") while `사유 <CODE>`, "응답 없음", "한도 임박" remain outside the registry. Runbook §5.3-5 requires owner·detailed task·gate·target and open-risk marking. Recommendation: concrete follow-up entry naming call/reason-code/near-limit registry entries, owner, gate "앱 채택 P1 첫 PR 전", open risk; qualify T-324 line 16.

**A-PF-P3-02 — loading-buffer drops can raise a false "missing lines" note.** `ops-log-viewer.tsx:137`: oldest buffered lines sliced and counted omitted before onLoaded checks them against the snapshot. Cosmetic; >500 lines in one load. Recommendation: keep dropped seq/log_id and count only if not covered, or document.

**A-PF-P3-03 — QuotaBar screen-reader output doubled.** sr-only `<meter>` aria-valuetext = text plus visible non-hidden text span. Recommendation: aria-hidden the visible text or drop aria-valuetext.

## Attacked with no finding

ops-explorer-model split (no "use client", pure imports, regex = Python fullmatch, barrel order); native meter semantics; OpsRefLink null path; CallExplorer forceMount hidden via data-state class (display:none, out of a11y tree), unvisited tabs never fetch; timeline stable keys, text summary; SAFE_HREF rejects `/\`; fullmatch rejecting trusted id with trailing newline is safe; useOpsCursorList StrictMode; evidence transcription of original record faithful.

## Remaining uncertainty

pytest not run; no live browser/screen reader; B-lens performance deferral not reviewed.

## Verdict: CONDITIONAL

No P0/P1/P2. Merge after A-PF-P3-01 disposition completed; A-PF-P3-02/03 fix or defer with disposition.
