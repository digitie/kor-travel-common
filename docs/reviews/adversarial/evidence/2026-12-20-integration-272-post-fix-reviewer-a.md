# 2026-12-20-integration-272-post-fix · 검토자 A

- 실행 01a2939a-7692-74b3-9427-a3d8264a3cbd · 운영 안전성·보존·권한
- 기록 파일 갱신 2026-12-20 22:21:55 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 요약 · 지정된 커밋의 변경과 기존 지적 및 회귀 가능성을 독립 검토하고 판정과 근거를 기록한다.
- 결과 원문 SHA-256 0f7d0a5b3111aa8a61dd5707dbd70d02f71d5b480776f744d3402a98f9ee8d5a

---

# Security and operational review

## BLOCK Manager cdfb7e7

Paths below relative to backend/src/kor_travel_docker_manager/services. Static reproduction traces, no live restore. The swap implementation is newly imported in Manager and pre-existing in Common. Fix upstream and refresh both code and tests.

- **P1 — Restore can strand stopped writers and report success.** backup_engine.py:336–361 stops running containers and returns a failed HookResult on restart failure. _common_backup/db_restore_swap.py:987–994,1127–1137 ignores that result on both successful swap and manual rollback. Simulate one running writer, successful stop, successful smoke and failed start. State becomes done and ../cli_db_restore.py:104–105 returns zero. Worse, with smoke failure and unchanged counters, lines 1002–1005,1016–1019,1054–1067 skip restart entirely even after successful automatic rollback. Check restart before terminal success, persist failed writer names and latch for recovery. Test both branches.
- **P1 — Automatic rollback can hide acknowledged writes.** _common_backup/db_restore_swap.py:785–797,983–1005,1054–1063 opens the restored DB, samples activity after failed smoke, then closes connections. Pause after the last clean sample at 995, let an independent client commit and disconnect, resume. The restored DB becomes closed staging with state rolled_back. There is no further check. Lines 1381–1397 even make that copy eligible for later explicit database GC. Keep external writers fenced throughout validation or latch for manual reconciliation once exposed. This requires a client outside the stopped writer set.
- **P1 — Unset writer inventory fails open on manual rollback.** backup_engine.py:409–424,470–471,518–525 and _common_backup/db_restore_swap.py:1110–1122. After a completed swap invoke rollback with the correct confirmation in a fresh root CLI environment missing the role writer variable. None becomes an empty hook list and the engine proceeds to disconnect active clients and switch databases. Apply the swap gate before rollback and distinguish explicit empty from absent in tests.

**Reproduction evidence.** Ran the pinned Manager _execute and _auto_rollback functions in memory using Python AST extraction and simulated DB and hook responses. With successful smoke and undrain.ok false, finish('done') and one restart call. With failed smoke, unchanged counters, successful rollback, finish('rolled_back') and zero restart calls. No Docker or database changes. The other two P1s are control-flow traces.

## Other findings

- **P2 Transport e3e5222** — backend/app/services/mobility_collection.py:138–139,182–185,192–202 and backend/app/mobility.py:33–52. Starting with two vessels, a successful specs --vessel query returning one replaces the entire specs dataset with that one vessel. docs/design/2026-12-20-mobility.md:29 warns to use only in isolation, but the same CLI opens the configured service DB. Make filtered queries preview-only or require an explicit isolated destination. Recoverable by full recollection.
- **P2 Transport** — scripts/align-runtime-volume-ownership.sh:48–66,70–78 silently skips absent directories. With a nocopy Dagster state mount containing only the generation marker and a root-owned 0755 parent, both child directories are hidden despite image provisioning. The helper can exit 0 while UID 10001 cannot create artifacts or compute_logs. Refuse missing required paths on mounted state or provision only the intended children, preserving the root and marker. Check writability as the runtime UID. Conditional on mount contents, no host inspection.
- **P3 Common** — packages/py/kor-travel-common/src/kortravelcommon/rotation.py:101–115 accepts twelve spaces as a password with an ordinary exact verifier and encoder. packages/ui/src/admin-password-rotation.ts:194–201 rejects blank replacements. Align policies and add a Python regression if shared policy is intended. Python callers must still implement identity, rate limits and transactional storage.

## Verdicts against local origin/main

| Repository | Verdict and scope |
|---|---|
| Common 5807587 | Previous blockers fixed. Conditional on upstream swap repair for Manager use. Reviewed SQLite provisioning, version checks, pending attempts, audit, Python rotation, scope checks and fixed probe registry. |
| Manager cdfb7e7 | BLOCK restore rollout. Keep writer configuration disabled pending fixes. |
| Geo 844f17d | Pass reviewed changes. Password route requires session and POST origin. Admin checks inherit role guard at src/kortravelgeo/api/routers/admin.py:218. Preserve the private SQLite mount and path across deployments. Removing the path reactivates bootstrap mode. |
| Pinvi 372fbc2 | Pass reviewed changes. apps/api/app/api/v1/transport.py:882–889 requires current user and bounded pagination. Reviewed extras, mobile and web source links and transport integration. |
| Transport e3e5222 | Conditional on safeguards above. |
| Weather 6b590a2 | Pass reviewed changes. Production middleware guards boundary BFF, fixed upstream path, server role header, redirects refused and backend viewer guard. |
| Concierge 028a0a5 | Pass reviewed changes. No new permission or destructive operation identified in geocoding, shell and image changes. |
| Map d371028 plus slice-mapdata 007ca455f34974e95a42807f9f10fd4dfc79567c | Pass reviewed changes separately. Domain commits a17e278, 36c2119, 007ca45. Reviewed migration 481, fixed provider registrations, source ingestion and public collection visibility. Both touch pyproject.toml. Verify combined dependencies before rollout. |

Common packages/py/kor-travel-common/src/kortravelcommon/db_backup.py:1687–1696 now verifies at least one kept artifact under lock even with historical verification. tests/test_db_backup.py:1471–1482 covers corruption in dry and destructive modes. Quick integrity does not prove restore viability. packages/ui/src/map-basemap.tsx:64–89 retires replaced and disposed retry functions and matches identity before clearing an outage. test/map-basemap.test.tsx:57–85 sends delayed degraded, ok and disposed for retired A after B starts. Reviewed source and assertions.

Read-only review on Ubuntu-26.04 WSL ext4. No worktree edits, pushes, deployment, full builds, live E2E or secret values in report. Local notes describe isolated Manager mocked UI, Geo loopback SQLite and signed-session checks, partial Common run with one failure and 151 skips, missing mobile device coverage, skipped keyed Transport cases, isolated boundary components and partial Map provider coverage. These are prior evidence, not fresh integrated acceptance. No findings on temporary draft package pins.

---

## 기존 판정의 재검증 · SHA-256 72338237786eb127ea9e14b65c04211a4d3baf43ed2fca3e5d032063a25a2050

# Independent review 3a recheck

**BLOCK Common and Manager restore rollout.** All six original cases are addressed as exercised. Two additional paths still compromise recovery or report false success. No deployment or change to any project.

2026-12-20 UTC, start 14:21:09. Ubuntu-26.04 WSL2, roll272 verified ext4. I used only my original review3a.md, review7.list, the four named logs and project sources. Verified base ancestry and head tree equality for all eight rows. Used Git objects at the listed commits, including Pinvi 76899cf despite a newer checkout. List SHA-256 6ea45a2d7cf3b8b42fdf4abfa4d334e753d0e5943c24535cf22469fad0316c2e.

## Remaining blockers

**P1 R7-GC — Artifact GC can prevent resolution and rollback.** Manager backend/src/kor_travel_docker_manager/cli_db_restore.py:148–153 and services/backup_engine.py:600–607 call Common db_backup.py:1666–1696,1717–1728 without protecting unresolved runs. The role lock serializes operations but releases after a latch or process death. Database deletion has a separate guard in db_restore_swap.py:1355–1360.

1. Keep two valid default backups for one instance. Restore the older one. Fail smoke after switch or interrupt after commit. The restored OID serves and the run remains failed_latched or running.
2. After the executor exits, root artifact GC with keep 1 selects the older backup. Applying this removes its manifest too. In-memory dry run returned ('old',) with failed_latched pointing to old.
3. With writers running and OIDs matching, resolve requires that manifest at db_restore_swap.py:1307–1319 and db_backup.py:1106–1115. Simulated missing manifest stopped resolve before clearing the latch. New plans block at 728–730 and manual rollback at 1144–1152. Both DBs can still exist. The normal recovery commands cannot proceed without recovering the artifact or changing the engine.

Protect referenced artifacts under the same role lock, failing closed on unreadable history, or block artifact GC during unresolved swaps. Test older-source restore, interruption, GC and resolution together. Until fixed, avoid applying artifact GC on affected roles.

**P1 R7-START — A successful start command can mask an exited writer.** Manager services/backup_engine.py:191–203,374–386 treats a zero exit from docker start as a resumed writer. Only explicit resolve checks running state at 560–566. Common db_restore_swap.py:851–859 checks DB identity and connections only. Swap at 1051–1058 and rollback at 1196–1204 can finish done. In the replay a running api stopped, start returned success but the process exited immediately. Result was done, writer exited, no failed_writers. This differs from the fixed nonzero start case. Verify all intended writers after restart with a bounded running-state check, latch on exited, restarting or unknown, and cover both swap and rollback. This was a simulated Docker response, not a live incident.

## Original cases and fix commits

IDs follow original report order. Common Python paths are under packages/py/kor-travel-common/src/kortravelcommon. Manager services paths are under backend/src/kor_travel_docker_manager/services. Manager's vendored db_restore_swap.py and db_backup.py match Common exactly by Git blob ID, and its backup manifest pins 6da7fff.

| ID | Regression result |
|---|---|
| 3A-1 P1 | Original restart failure fixed by Common 9e04bef and Manager eab5b44. Simulated failed start gave failed_latched and failed_writers=['api']. Smoke failure restarted the writer once and latched. Common 0a6cc2e and Manager 54ff933 record stop intent before stopping. See db_restore_swap.py:140–147,1051–1078,1113–1120,1196–1229 and backup_engine.py:346–386. R7-START remains. |
| 3A-2 P1 | Fixed by 9e04bef. Failed smoke with unchanged counters performed one switch only. No automatic rollback. Statistics are diagnostic at 1041–1055. Manual recovery checks serving OIDs and protects previous DBs. Follow-ups 0633db9, 48a3f91, 6da7fff and Manager 6cfc04c strengthen persistence, catalog checks and history handling. R7-GC remains. |
| 3A-3 P1 | Fixed by eab5b44. backup_engine.py:543–550 rejected absent inventory with WRITERS_UNCONFIGURED before calling rollback. Explicit empty tuple reached the engine once. |
| 3A-4 P2 | Transport cddbc50, backend/app/services/mobility_collection.py:157–159,185–189. Simulated single-vessel preview returned one, zero database transactions and zero publishes. |
| 3A-5 P2 | Transport 1d26ed0, scripts/align-runtime-volume-ownership.sh:61–82. bash -n passed, extracted missing-directory guard exited 1. Runtime UID write and traverse checks present. No mounted-volume test. |
| 3A-6 P3 | Common 1ab920e, rotation.py:105–111. Twelve spaces gave invalid_password and zero commits. |
| Prior retention | f36b3b6 intact. db_backup.py:1687–1696 returned no deletes with historical verification and a failed current check. R7-GC concerns a different, valid retained copy. |
| Prior stale callbacks | 70e1991 intact. Node replay of packages/ui/src/map-basemap.tsx:64–89 kept B visible with B retry after degraded A, degraded B, late disposed, ok and degraded A. No false recovery. |

## Other projects and evidence

No additional blocker in the targeted regression checks. Geo 902f77c retained session and POST origin checks. Weather f139abb, Map 2464547, Transport c9c6835 and Concierge cf9c2af were checked for password-route authorization and admin probe restrictions. Map includes the domain work via a923ce9, 44af013 and 62c6ee2. Pinvi 76899cf restricts admin probes to admin/operator. Common 6da7fff and Manager 6cfc04c remain blocked above.

Independent runs used frozen Python functions extracted by AST in memory with simulated database, Docker, filesystem and provider responses, plus Node and shell checks. No suite rerun or live E2E. Supplied logs below are prior evidence by UTC modification time. They do not independently attest commit identity.

| Log | UTC | Observed |
|---|---|---|
| mtest21.log | 14:16:20 | 25 passed in 0.58s |
| mgkill21.log | 14:16:27 | Failed latch, killed swap and rollback, operator verification. First resolution ended failed, interrupted cases ended done. |
| swap21v.log | 14:16:50 | Manager copy, 33 passed in 27.00s |
| swap21.log | 14:16:51 | Common, 95 passed in 27.21s |

Completed 2026-12-20 14:23:58 UTC.
