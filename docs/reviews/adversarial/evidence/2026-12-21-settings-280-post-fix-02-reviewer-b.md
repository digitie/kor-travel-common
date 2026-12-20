# 2026-12-21-settings-280-post-fix-02 · B

실행 01a2943e-0d60-7c62-8131-2e4f9e2056e9 · ab72548ca5b9a251f701205b5ef4ba5b5e856aab · 독립 읽기 전용 검토 · 06:51 KST 기록 · 원문 SHA-256 493b5097a331191b01f302b1d85b748df7085cc31078b13ae34c13d8699767bf

# PASS — Common #280 at ab72548c

No remaining blocker found. Reviewed against origin/main 6bb9d094 with focused comparison to b9e53a84.

- Previous P2 resolved. packages/ui/src/settings-query.ts:27–50 binds retry and refresh to the committed session, query identity and permission generation. Layout cleanup clears the active reference on replacement or unmount. Returning to the same key after a committed invalidation creates a distinct generation. Retained controls cannot start a new read or reset the new draft.
- packages/ui/test/settings-boundary.test.tsx:217–252 covers both controls across account change, same-account re-login, permission restoration and query restoration. It checks draft node, value, loading and read count, and verifies that current controls still work.
- The only other delta since b9e53a84 is the smoke lockfile UI tarball integrity entry. No shared useOpsQuery, public export or dependency version change in this fix.

Keep using a session key that distinguishes login generations when logout and login can batch into one render. Static review only. git diff --check passed. Tests and packed installation were not rerun.
