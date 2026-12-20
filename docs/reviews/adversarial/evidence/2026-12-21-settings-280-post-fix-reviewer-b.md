# 2026-12-21-settings-280-post-fix · B

실행 01a2943e-0d60-7c62-8131-2e4f9e2056e9 · b9e53a84aa18f9f986a192fb3872913ccfe6f64b · 독립 읽기 전용 검토 · 06:44 KST 기록 · 원문 SHA-256 0e8b1117f1709c230a373326bb8e0fda4db40a914057f3968143fa4418f24775

# HOLD — Common #280 at b9e53a84

Static review against local origin/main 6bb9d094. No Common edits, builds, browser runs or tests.

## P2 — A retained settings callback can reset a later session

In packages/ui/src/settings-query.ts:22–30, useSettingsQuery exposes both controls from useOpsQuery unchanged. In packages/ui/src/ops-query.ts:9–15,45, retry is the mounted hook's stable reducer dispatch and refresh calls the current queue. Request identity filters late results, but neither control checks its originating generation.

Keep the hook owner mounted and capture A's retry and refresh in a pending save. Invalidate to null, sign in as B, wait for ready and type into B's form. If A's completion now calls retry, B's attempt increments and the hook returns loading. SettingsBoundary removes B's editor (packages/ui/src/settings.tsx:781–786), losing the draft. A's refresh can independently issue another B read. This does not demonstrate disclosure of A's data. Remounting the hook owner on logout avoids this case. Keying only the boundary below the hook does not.

Bind both returned controls to a committed generation for session, query identity and enabled state. Invalidate it during layout cleanup including unmount. Reject calls from inactive generations, including after the same key is re-enabled. Extend packages/ui/test/settings-boundary.test.tsx:69–93 beyond late responses. Invoke both retained callbacks separately after A → null → B and A → null → A. Assert no new read, no loading and preserved draft, then check current callbacks still work.

## Other checks

No further blocker identified in password cancellation and late conflict handling, audit row/action gating, or mobile table markup. Existing settings subpath remains available. UI, tokens and toast versions and smoke app UI/tokens references align at 1.7.1. Consumers need the matching exact tokens peer. Runtime layout and packed installation were not exercised in this review.
