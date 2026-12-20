# 2026-12-21-settings-281 · B

실행 01a2943d-fba8-73b0-b1eb-4be9393e63eb · 2026-12-21 KST · 통합 검토 중 공용 저장소 발췌 · 전체 SHA-256 dfa0ac164706a4531aeff19ede7255268ebc6b2be0f38feec855aafd43cdb3f9

## PASS · Common #281

852195a7b6e47735e97c4107de35ca7ab0ad6338 to 5f0b2a52a0c43be707388bc81cc51afcf3a0c9fa. packages/ui/src/ops-session.tsx:34–67,93–127 clears the revision and pending request before focus verification when opted in. Aborted responses cannot restore content. Even identical verified revisions receive a new keyed subtree. Rejection shows the retry path. Listener cleanup matches registration and existing callers keep the default focus behavior. packages/ui/test/ops-session.test.tsx:112–126 covers pending, same-account blank remount and denial. The reset clears unsaved drafts and issued values by design. It cannot cancel a server write already received.

frontend-artifacts.json has identical Git blob ab2369c35991cde8dc022305c0ec7810ce88ea64 at both revisions. The smoke lock change is local to the UI test package. docs/evidence/releases/ops-console-ui-1.7.1-catalog.md, docs/journal.md and docs/resume.md explicitly retire the first candidate and defer pinning until a fresh build. The earlier artifact and release-helper review applies only to the previous source. release60.py as previously reviewed pins 852195a7 and requires unchanged packages, so cannot publish this revision as-is. No release clearance inferred.
