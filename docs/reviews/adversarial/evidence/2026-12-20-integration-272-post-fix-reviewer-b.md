# 2026-12-20-integration-272-post-fix · 검토자 B

- 실행 01a2939a-76ff-7880-a4f7-6c4e80afe727 · 기능·API·화면과 장애 복구
- 기록 파일 갱신 2026-12-20 22:22:26 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 요약 · 지정된 커밋의 변경과 기존 지적 및 회귀 가능성을 독립 검토하고 판정과 근거를 기록한다.
- 결과 원문 SHA-256 e1805383a86423b79fc510f95104a0e640672e67a0082f1bfc9c9cc3d6d0aa15

---

# Independent functional review 3B

## Transport e3e5222 — CONDITIONAL

**P2 · A single-vessel refresh discards every other vessel.** backend/app/services/mobility_collection.py:138–146,183–185,191–202 and backend/app/mobility.py:33–52. Start with specs for A and B. Run the supported specs --vessel A path with one nonempty A response. It returns just A to the normal publish transaction which deletes all specs and commits only A. B disappears from exports until another complete refresh. docs/design/2026-12-20-mobility.md:29 explicitly limits this behavior to isolated testing, so this is an operational risk. The CLI does not enforce isolation. Reject scoped publication or isolate it from the complete snapshot. Test A+B followed by A and verify B remains.

## Manager cdfb7e7 — CONDITIONAL

**P2 · Misleading drill status and endless polling.** frontend/src/components/BackupHistoryPanel.tsx:301, BackupRestoreSection.tsx:90–105,118–130,177,206 and backend/src/kor_travel_docker_manager/api/backup_restore.py:234–241. Complete a drill on role A then filter to role B. The same mounted hook displays A's unlabelled success above B. Start a drill and return 404 on job fetch. The hook drops the error and polls every 3s indefinitely with absent or running data. Show role and backup ID, scope results to the selected role and surface terminal polling errors.

## Additional Transport findings

**P2 · Older EV status wins within one delta.** backend/app/services/ev_collection.py:72–78,119–130. Replayed the pinned stations function in memory with a synthetic fetch and intercepted apply_delta input. Charger A/1 arrived at 12:10 status 3 then 12:05 status 2. The index retained only 12:05 status 2. With a stored 12:00 row this passes the timestamp guard and reports availability during charging. Keep the greatest valid statUpdDt per pair, handle equal-time conflicts and test both orders. No claim that a live provider returned duplicates.

**P2 · A parked browser keeps expired space counts.** backend/app/mobility.py:55–59 suppresses counts after ten minutes only at read time. packages/kor-travel-transport-admin/frontend/components/mobility-panel.tsx:28–31,54–66,76–85 reads once per request. Open parking-live at age 9m59s and leave it open. The count persists indefinitely despite the next API read returning null. Expire locally and refresh on focus.

## Common 5807587 — CONDITIONAL

**P2 · Concurrent password change leaves the other tab stuck.** packages/ui/src/settings-management.tsx:96–124,188–205 and admin-password-rotation.ts:164–167,204–212. Open two forms at v0. Change in A then submit the current credentials in B. Every attempt in B still sends v0. HTTP 409 is collapsed into generic failure, only success advances the ref and the retry control exists only for failed GET. Offer a version refresh on conflict, clear fields and require re-entry. TS transaction correctly checks version again after hashing.

**P2 · Token expiry contract gap.** packages/ui/src/settings-management.tsx:149–165 offers finite expiry by default. packages/py/kor-travel-common/src/kortravelcommon/mcp_tokens.py:14–54 stores no expiry and authorize has no clock check for it. A caller persisting just the issued record has no way to distinguish expired from active. Require an app expiry check in the transaction or carry expiry in the record and test the deadline. No deployed consumer bypass established.

**Earlier blockers closed by inspection.** packages/py/kor-travel-common/src/kortravelcommon/db_backup.py:1687–1696,1715–1728 and Manager services/_common_backup/db_backup.py same lines use historical IDs only for extra retention. Both modes suppress deletion unless a kept artifact verifies now. See tests/test_db_backup.py:1472 onward. packages/ui/src/map-basemap.tsx:64–85 retires replaced and disposed retry callbacks, clears only the matching outage and ignores unrelated recovery. Checked Concierge's packaged vworld-map-web 1.2.0 package/src/basemapMonitor.ts:46–49,92–94,121–128 for stable identity and disposal, and Common test/map-basemap.test.tsx:74–80. No outstanding reproduction of either original case.

## Geo 844f17d — CONDITIONAL

**P2 · Settings integration incomplete.** kor-travel-geo-ui/app/api/auth/password/route.ts:7–17 and lib/auth.ts:87–111 expose a Node adapter. No production Geo caller of the route or Common AdminPasswordSettings found. src/kortravelgeo/api/routers/admin.py:1786–1805 registers only database. With the DB path absent bootstrap login remains possible while rotation returns 503. Mount the authorized form, document provisioning and exercise change followed by fresh login. Treat as adapter-only until then. The other pinned consumers likewise do not demonstrate a rollout of the new shared form.

## Pinvi 372fbc2 — CONDITIONAL

**P2 · Pages can silently cross snapshots in both clients.** apps/{web,mobile}/lib/mobility.ts:22–60,74–99 and Transport backend/app/mobility.py:33–52,75–88. Read 20 rows, replace the dataset with a row inserted at ordinal zero, then advance. Old row 20 repeats and a removal instead skips a row. Polling also keeps nonzero offsets. Compare collected_at and reset with notice when it changes, per Transport docs/design/2026-12-20-mobility.md under 조회. Transport admin mobility-panel.tsx:82–85 has the same problem. Read-only SQLite check found 91,809 distinct parking IDs and 253 distinct shelters, so duplicates in that evidence are not the cause.

## Map d371028 plus slice-mapdata 007ca455f34974e95a42807f9f10fd4dfc79567c — CONDITIONAL

**P2 · Corrected brewery addresses can leave obsolete collection members.** Domain src/kortravelmap/providers/travel_content.py:144–156 derives identity from name and address. src/kortravelmap/infra/travel_collections.py:14–28,39–57,80–89 uses that identity as external ID and refreshes only matching entities. Import one brewery, then correct only its address and import again. The seed SQL adds a second included ID and never retires the first. Check both IDs after full refresh, reconcile missing system-owned memberships separately from operator edits. Static seed-path finding, no full PostGIS replay. Reviewed the two diffs separately.

## Weather 6b590a2 and Concierge 028a0a5 — PASS for reviewed changes

Weather keys boundary state by selection and aborts obsolete fetches. Concierge consumes the SDK monitor lifecycle described above. No new blocking issue identified in these changes.

## Evidence and limits

Local origin/main bases in repo order Common 8126768, Pinvi 0a35a2b, Geo dc03493, Manager 7c974d6, Transport 3091321, Weather 9f27360, Concierge 208602f, Map b336830. Static review except the replay, DB inspection and supplied screenshots. Draft Common hashes excluded. No new builds, live E2E, remote changes or deployment. No confirmed P1 remaining.

Reviewed screens/ Pinvi extras 390 before/after, parking search, mobile extras, native chips/schedule, explore/trip, all four Transport 375 panels, Weather/fuel boundary, Common status and Manager rail. No clear overlap in the sampled controls. Pinvi explore shows a uniform blue field, native chips and mobile extras are isolated fragments. These do not establish working map tiles or native dragging. Manager rail does not exercise drill results.

Notes distinguish real local boundary and public CSV evidence from fixture UI. Missing provider-key coverage includes live EV/KOMSA, linked parking and authenticated Map providers. Pinvi web fixtures and Expo web cannot establish device behavior or authenticated journeys. Map notes report local PostGIS imports, geocoding and production UI still unverified. Common settings notes record a prior full-suite failure and partial targeted checks. Require integrated evidence before release.

---

## 기존 판정의 재검증 · SHA-256 1ba3a1758e9a1bdfbe7e8d1cf062dbccacf9828b32a7bdd96fedd34adac84c97

# Independent 3B regression review against review7.list

**HOLD Common 6da7fff and Manager 6cfc04c. New P1 R7-GC.** The original historical-verification defect is fixed. A separate interaction between artifact retention and incomplete restore recovery remains.

1. Take two valid, unpinned backups A then B of the same instance. Restore A. Interrupt after the rename commits or fail the smoke check, leaving a running or failed_latched restore. Ensure writer checks can pass. Service OID now matches staging and the previous OID matches the recorded original.
2. After the process releases its locks, Manager cli_db_restore.py:148–152 and services/backup_engine.py:600–607 permit artifact GC with keep 1. Common db_backup.py:1665–1696,1718–1728 verifies B and selects A for deletion. No run-history exclusion. The latch guard at db_restore_swap.py:1355–1363 applies to database drops only.
3. Resolve requires A's manifest at db_restore_swap.py:1307–1319 before it can clear the latch. Without A, this fails even when both database OIDs are correct. The running/failed_latched record still blocks subsequent swap and rollback at lines 328–330,728–733,1151–1152. This can strand recovery without losing either database.

**Independent reproduction.** Executed the frozen Python function bodies via AST in WSL with in-memory records, simulated locks, catalog and artifact storage. Real gc_backups dry-run returned ('A',) with latch ['r']. Removed A only from the simulated set. Real resolve_latched_run reached the missing manifest lookup with latch ['r'] still present. No disk deletion or live database mutation. Common and Manager engine files match byte for byte. Protect in-use artifacts under the role lock or block artifact GC on unresolved or unreadable restore history. Test both dry-run and apply after a committed swap, then resolve and verify normal retention resumes.

For a PostgreSQL regression, extend tests/test_db_restore_swap_pg.py:319–340 by creating B before restoring A and inserting GC between the crash and resolve. Current test proceeds straight to resolve.

## Additional restore regressions requiring disposition

- **P2 R7-POLL. A dead worker can lock the restore dialog indefinitely.** After the -9 case in mgkill21.log, leave the dialog open while the API serves the persisted running record. Manager api/backup_restore.py:186–198 returns the record unchanged. Common db_restore_swap.py:1385–1400 correctly recognizes an abandoned run in check_serving, but this endpoint never uses that result. Common packages/ui/src/backup-restore.tsx:852–868,933–939 treats every successful poll as progress for unlock purposes, resetting failures to zero and disabling close. Reproduces by repeatedly returning HTTP 200 with the same running row after worker death. Expose abandoned status with operator guidance and allow closing without resubmission.
- **P2 R7-RESULT. The dialog can describe a committed swap as stopped before switching.** Resolve a post-commit crash while the dialog is polling, with a persistent smoke failure but serving OID and connection checks passing. db_restore_swap.py:1318–1332 returns failed with resolution kept_restored. backup-restore.tsx:754–759,824–838 uses state alone and says the swap stopped before switching. Give kept_restored its own warning. Both UI findings verified in Manager's frozen frontend/vendor/kor-travel-ui-1.7.0.tgz, package/dist/backup-restore.js:383,391,400–412,466. Static traces, no browser replay.

## Original findings and verdicts

The original findings had descriptive titles. IDs below identify them for follow-up. All nine original P2 cases have a code fix. HOLD reflects the new shared P1. PASS is limited to this regression scope.

| Frozen repo | Verdict | Finding, fixing commits and frozen evidence |
|---|---|---|
| Common 6da7fff | HOLD | C1 and C2 fixed in 1ab920e. settings-management.tsx:195–217 retries GET on 409 and remounts the form. mcp_tokens.py:19–41,50–68 persists and checks finite expiry. Earlier retention f36b3b6 still rechecks current integrity under lock at db_backup.py:1687–1696. Earlier basemap 8b475cc and 70e1991 still retire disposed and superseded callbacks at map-basemap.tsx:64–85. |
| Manager 6cfc04c | HOLD | M1 drill fixed in 3b1637a. BackupRestoreSection.tsx:90–123,179–180,218 resets on role change, labels the target and stops interval polling on errors. Separate restore risks above. |
| Transport c9c6835 | PASS | T1 and T2 fixed in cddbc50 and c9c6835. mobility_collection.py:185–189 returns a preview before publish. ev_collection.py:70–126 selects newest valid status. Replayed frozen merge_status in both orders. 12:10 busy beat 12:05 available twice. Equal-time conflict returned unknown. T3 fixed in d000be5. use-parking-freshness.ts:3–19 expires at ten minutes and refreshes on focus. mobility-panel.tsx:64–78,95–97 resets changed snapshots. |
| Pinvi 76899cf | PASS | P1-page fixed in 34963f3. Shared packages/hooks/src/mobility.ts:138–153 resets changed pages before render. 06444b2 and 76899cf address parking expiry and resume coverage, lines 23–56,101–113. |
| Geo 902f77c | PASS | G1 fixed in bbe27d6. app/admin/credentials/page.tsx:11 and api-test/page.tsx:11 mount SecurityPanel.tsx:31–42 for password and database checks. Persistent store provisioning still required. |
| Map 2464547 | PASS | B1 fixed in 42a50f3. client/__init__.py:1934–1953 collects IDs across the full import. infra/travel_collections.py:92–116 marks missing system memberships absent, excluding operator changes. |
| Weather f139abb | PASS | No prior finding reopened. SelectedBoundary still keyed by request, vworld-map-view.tsx:89 uses the shared basemap hook. Admin settings wired at admin-settings.tsx:107. |
| Concierge cf9c2af | PASS | No prior finding reopened. VWorldMap.tsx:74 uses the shared hook. SettingsPanel.tsx:86 and ApiTestPanel.tsx:133 mount the shared controls. |

## Restore fixes checked and supplied evidence

Common 0633db9, 0a6cc2e, 48a3f91, 6da7fff and Manager 54ff933, cee4b5f, d7c0408, 6cfc04c cover directory sync, intent before writer stop, recorded writer checks at resolve, interrupted rollback OID reconciliation, connection proof, database-drop gating and strict history scanning. Traced db_restore_swap.py:258–330,851–859,1151–1177,1245–1276,1355–1366 and services/backup_engine.py:346–386,555–571. Raw SHA-256 values matched across both sources for db_backup.py (e9fecfc86c62) and db_restore_swap.py (8d52b8f7e94b).

Supplied logs dated 2026-12-20 UTC, using file modification times. mtest21.log 14:16:20 reports 25 passed in 0.58s. mgkill21.log 14:16:27 records failed_latched, interrupted running and interrupted rollback with operator verification. swap21v.log 14:16:50 reports 33 passed in 27.00s using the vendored file. swap21.log 14:16:51 reports 95 passed in 27.21s using Common. These logs do not embed commit IDs or demonstrate the intervening artifact GC scenario. No independent rerun of the PostgreSQL suites.

## Method and timing

Ubuntu-26.04 WSL, verified ext4. Verified all eight exact head trees and base ancestry from review7.list. Read frozen Git objects, my original review3b.md and the four requested logs. Used in-memory Python probes for GC, recovery and EV ordering. No other reviewer reports, worktree edits, live service calls, deployment or external writes. No fresh browser, native-device or provider E2E.

Review window on the WSL clock, 2026-12-20 14:21:09 to 14:23:57 UTC.
