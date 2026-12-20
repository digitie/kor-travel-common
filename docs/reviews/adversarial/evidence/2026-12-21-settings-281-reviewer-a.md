# 2026-12-21-settings-281 · A

실행 01a2955d-2556-7d40-8381-22537f3c7547 · 2026-12-21 KST · 통합 검토 중 공용 저장소 발췌 · 전체 SHA-256 b8dc2d4ea54b46abc832caf4b7fe803fe8774b7aead9b89647693bbd3e09049e

## Common #281 — PASS
852195a7b6e47735e97c4107de35ca7ab0ad6338 to 5f0b2a52a0c43be707388bc81cc51afcf3a0c9fa. packages/ui/src/ops-session.tsx:34–79,95–121 clears pending verification, revision and the prior subtree on opted-in focus. Aborted checks cannot restore stale children. Same revision remounts fresh. Default false preserves existing consumers. 68 tests passed across five session and settings suites, including delayed success and denial. Frontend policy check passed. frontend-artifacts.json is byte-identical to base (1.7.0), removing the interim catalogue update. Journal, resume and candidate evidence explicitly retire the #280 build. Changed local documentation links resolved. Smoke lock UI and tokens integrity matched packs62. Both consumers' dist/ops-session.js matched that tarball. No release or pin verification against a registry.
