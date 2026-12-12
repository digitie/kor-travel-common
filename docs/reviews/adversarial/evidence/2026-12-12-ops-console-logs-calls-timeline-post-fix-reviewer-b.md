<!-- Reviewer B post-fix 원본 결과: 서브에이전트 보고의 전사. finding ID·심각도·위치·근거·verdict는 그대로이고 문장은 일부 축약했다. 수정하지 않는다. -->

# Reviewer B post-fix — 2026-12-12 ops-console logs·calls·timeline (PR #120)

- Role: Reviewer B (post-fix). Start 17:19, end 17:23 KST. HEAD `963c8180d2cf777d7cc76630b0bbd44051022065`, status clean start/end. Delta `0137358..13fcac0` (963c818 docs only).
- Checks: scratch vitest outside repo (session scratchpad `reviewB/probe2.test.tsx`), 6 probes, `--maxWorkers=1`, all executed.

## Original findings

- B-P1-01: mostly fixed; narrower window remains (B-PF-P1-01). PF-B: seq-12 event during pending reload, snapshot liveCursor 11 → rows ["msg late","msg a"]; seq-9 replay dropped.
- B-P2-01 FIXED (PF-A: A→B→A cursor null). B-P2-02 FIXED (PF-C: 다음 disabled, old rows hidden). B-P2-03 FIXED (PF-D: omitted note + reload). B-P2-04 FIXED.
- B-P3-01 fixed. B-P3-03: only clear-immediate addressed; introduced regression (B-PF-P3-01). B-P3-04 acceptable. B-P3-05 fixed. B-P3-06 improved but misses windows below. B-P3-02 partial deferral acceptable.

## New findings

**B-PF-P1-01 — tail line can still be lost after the snapshot resolves but before React commits.** `ops-log-viewer.tsx:128-138` (accept branches on committed list.status), `:147-163` (onLoaded drains loading once); `ops-explorer-parts.tsx:204-205`. PF-B2: resolve reload (liveCursor 11), flush microtasks, push seq 12 "gap" → rows ["msg a"]; after seq 13 → ["msg next","msg a"]; "gap" stuck in `loading`. Browser: render scheduled as separate task, queued WS message runs first; useEffectEvent sees committed "loading". Same class at reload start: events before the gen-N+1 render commits are stored under gen N and discarded. Recommendation: keep snapshot boundary in the tail store (set in onLoaded inside setLive), decide loading vs ready from prevStore in the updater, open the gen-N+1 buffer synchronously (ref written in effect before load()); test pushing between resolve and commit.

**B-PF-P2-01 — while paused, new lines delete the rows being read.** `ops-log-viewer.tsx:90-101` (capLive drops rows before pending), `:141`. Existing test lines 103-110: rows [3,2] → [] while paused; test asserts only after resume; comment at :89 says the opposite. Recommendation: while paused evict oldest pending (count omitted), leave rows; assert paused view.

**B-PF-P3-01 — debounce regression: clear then type re-fires previous query.** `ops-log-viewer.tsx:61-70`; `debounced` not reset on empty. PF-E: "alpha", clear, "b" → q sequence [null,"alpha",null,"alpha"]. Recommendation: reset on empty; clear-then-type test.

**B-PF-P3-02 — loading-buffer overflow can raise a false gap note.** `ops-log-viewer.tsx:137`: omitted incremented for lines that may be seq ≤ liveCursor.

## Attacked with no finding

Render-time setState converges, pageSize sync; viewKey semantics; stale/aborted responses; StrictMode; onLoaded/setResult batching and onSnapshot ordering (apart from PF-P1-01); `tail` closure TDZ never hit; merge order; compareSeq BigInt; CallExplorer forceMount+visited; timeline keys, native meter, optional retry.

## Remaining uncertainty

Real-browser width of PF-P1-01 window (simulated via act microtasks); VirtualTable re-measure in display:none panel not exercised; full suite not re-run.

## Verdict: BLOCK

Fix B-PF-P1-01 and B-PF-P2-01 with a test each; P3s may follow. Expect PASS after.
