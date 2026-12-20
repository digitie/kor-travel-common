# 2026-12-21-settings-280 · B

실행 01a2943d-fba8-73b0-b1eb-4be9393e63eb · 36f51d7f19c547426aa7a9840c77281c1c26f9c4 · 독립 읽기 전용 검토 · 06:36 KST 기록 · 원문 SHA-256 2691d24c32147dca177917e292aaff78c5940d50ce670b89a301b27fac5c18c2

# Common #280 — HOLD for session-sensitive adoption

Static review of origin/main (6bb9d094) through 36f51d7f. No Common edits or execution.

- High, cross-session audit data. packages/ui/src/settings.tsx lines 797–804 pass state="ready" unconditionally for AuthEventSection. AuthEventTable lines 427–442 renders nonempty rows even during loading or error. If session A's rows are retained while session B loads, changing the fragment key remounts the same A rows under B. Section actions and children are also active. This depends on caller state retention. Bind the supplied rows and pagination to their producing session generation and hide them on mismatch, or require a current-session query result and gate the entire card in the caller. Keep same-session refresh behavior. Test A ready → B pending/error with A props retained, then a late A response.
- Medium, authorization transition. settings.tsx lines 757–772 suppress save and actions but still mount title and description React nodes for denied/loading/error. An interactive description or account-specific title remains visible. Restrict these to explicitly public content or withhold the frame until ready. Add a denied render test with a button in the description. A null session plus error can also render onRetry, so callers should supply only safe session recovery there.
- Integration risk, React transitions. settings-query.ts lines 21–26 and ops-query.ts lines 15–45 mask old results by request identity and abort on passive cleanup after commit. During a suspended startTransition the previous committed controls can still run. Invalidate access urgently outside deferred navigation, check the active generation before dispatch and enforce authorization server-side. Password POST at settings-management.tsx lines 207–214 can outlive unmount. No server-side bypass established. Test suspension during expiry and a late completion after logout.

Committed session changes correctly separate numeric and string keys and discard stale query results. Invalid sessions do not start settings reads. The new tests cover ordinary rerenders and late reads, but do not establish the retained-props or suspended-transition cases.
