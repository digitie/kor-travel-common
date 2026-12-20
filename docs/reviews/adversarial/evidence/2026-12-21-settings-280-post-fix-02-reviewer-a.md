# 2026-12-21-settings-280-post-fix-02 · A

실행 01a2943d-fba8-73b0-b1eb-4be9393e63eb · ab72548ca5b9a251f701205b5ef4ba5b5e856aab · 독립 읽기 전용 검토 · 06:51 KST 기록 · 원문 SHA-256 3c35ef21b568424c097f3169da14302f93e14c05df1b097818af8a8e983eeaca

PASS

Common #280 ab72548c against origin/main 6bb9d094, with the incremental changes since b9e53a84 reviewed separately. No blocking regression found.

- packages/ui/src/settings-query.ts:26–48 binds retry and refresh to the active committed session, query and permission generation. Returning to the same key after a committed change does not reactivate an old callback. The shared useOpsQuery implementation is unchanged.
- packages/ui/test/settings-boundary.test.tsx:217–252 covers both controls across account replacement, relogin, permission restoration and query return. It checks request counts, draft identity and current controls.
- Nonblocking coverage gap. The account replacement test passes through null. Add direct A to B replacement and a retained callback after unmount to cover those paths explicitly. Callers still need a distinct session generation for a relogin with no committed invalidation.

Read-only static review. Diff whitespace check passed. No tests run or Common edits.
