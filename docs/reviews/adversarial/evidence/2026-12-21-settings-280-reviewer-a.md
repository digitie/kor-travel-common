# 2026-12-21-settings-280 · A

실행 01a2955d-2556-7d40-8381-22537f3c7547 · 36f51d7f19c547426aa7a9840c77281c1c26f9c4 · 독립 읽기 전용 검토 · 06:37 KST 기록 · 원문 SHA-256 b6620bea7454a2b2670f7b18d0549ed1a345d0a7042bafd02b210b376d44aa93

PASS — Common #280 read-only adversarial review

Compared 36f51d7f19c547426aa7a9840c77281c1c26f9c4 against origin/main 6bb9d09412436f67277fe1faaaff0caf5b673f43 (also merge base). No blocking findings in the requested scope.

- Package policy passed node tools/sync_frontend_policy.mjs --check and git diff --check. UI, tokens and toast 1.7.1 share identical policy bytes in source and the three existing packs59 tarballs. UI requires tokens 1.7.1 exactly. Upgrade together. The Next smoke lock SHA512 matches the UI and tokens tarballs. Toast is outside that fixture. No Python changes.
- The existing ./settings entry and individual exports remain available. The packed UI includes settings-query JS and declarations. The wrappers reuse the existing section and controls. Session identity and state remount the boundary, and useOpsQuery hides previous results on key change and aborts prior work. Callers own permission decisions and must rotate sessionKey on account, role and login changes. Keep section title and description public because they remain rendered with non-null fallbacks.
- Ran Vitest without cache on settings, settings-management and settings-boundary. All 30 tests passed, including retry, denied access, session replacement and late resolution. No fresh pack, full Next build or consumer run in this review. Common git status remained clean.
- LOW, optional regression coverage. packages/ui/src/settings-query.ts:24 serializes queryKey via JSON.stringify. [NaN], [Infinity] and [null] share an identity. Use finite page/filter numbers or reject nonfinite inputs and test that changing to an invalid filter cannot reuse prior results. This edge does not cross session keys.
- LOW, optional test improvement. packages/ui/test/settings-boundary.test.tsx checks the original input reference after same-key rerender. A detached original retains its value. Requery the mounted textbox and assert identity and value before testing the numeric-to-string key change.
