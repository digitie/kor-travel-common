<!-- 2차 post-fix 확인 원본 결과(Reviewer A·B): 서브에이전트 보고의 전사. finding ID·심각도·위치·근거·verdict는 그대로이고 문장은 일부 축약했다. 수정하지 않는다. -->

# 2차 post-fix 확인 — PR #120 a9d1026

## Reviewer B — PASS

- 17:32–17:35 KST, HEAD `a9d10269d664c07c7e20436566ad6e433d21a6aa`, status clean start/end, delta `963c818..a9d1026`. Scratch probe (session scratchpad `reviewB/probe3.test.tsx`), 5 probes, `--maxWorkers=1`.
- B-PF-P1-01 FIXED: PF-B2 rows ["msg next","msg gap","msg a"]; PF-B3 (start-of-reload window) ["msg during","msg before","msg a"], no duplicate/loss. B-PF-P2-01 FIXED: paused view ["msg n3","msg n2","msg s1"], 2 pending, 1 omitted; resume ["msg n6","msg n5","msg s1"], 3 omitted. B-PF-P3-01 FIXED (q [null,"alpha",null,"b"]). B-PF-P3-02 FIXED.
- **B-PF2-P3-01** — `droppedLoading` unbounded while the list stays in error/long load (accept loading branch). PF-G: 18, 30, 32, 42 ms per 2000 events (linear per event). Recommendation: count + max seq, cap, or stop buffering in error.
- **B-PF2-P3-02** — `maxLiveRows` doc (ops-log-viewer.tsx:54) says the cap includes pending; while paused the code keeps rows + pending up to 2×max. Recommendation: update doc.
- No finding: requestRef vs committed render; onLoaded fresh store for generation with no events; resume generation guard; debounce render-time reset converges; unpaused trim order; onSnapshot request filters; new tests prove claims.
- Uncertainty: full suite not re-run; browser interleaving simulated with act().

## Reviewer A — PASS

- 17:32:59–17:37:28 KST, HEAD `a9d10269d664c07c7e20436566ad6e433d21a6aa`, status clean start/end. vitest 37/37 (`--maxWorkers=1`). gen-ops-contract.mjs not run.
- A-PF-P3-01 FIXED (T-324 후속 F-1/F-2 with owner·gate, line 16 qualified, report rows point to F-1/F-2; satisfies §5.3-5). A-PF-P3-02 FIXED. A-PF-P3-03 FIXED.
- **A-PF2-P3-01** — `droppedLoading` grows without bound after a fetch error (phase stays loading; ~180k small objects/hour at 50 lines/s). Recommendation: count + max seq, cap, or stop buffering once failed.
- **A-PF2-P3-02** — LogOmittedNote fixed text says the gap is between live rows and the list below; while paused the dropped lines are oldest pending, so after resume the gap is elsewhere. Recommendation: neutral wording.
- No finding: tail-state boundary + currentRequest; request filters; null filters before first effect; paused capLive; resume guard; useDebounced pattern; additive generic/member; a11y of paused/omitted UI.
- Uncertainty: no live browser/screen reader; pytest not rerun (Python unchanged).
