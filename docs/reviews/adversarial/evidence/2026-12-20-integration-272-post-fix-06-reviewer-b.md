# 2026-12-20-integration-272-post-fix-06 · B

실행 01a2939a-76ff-7880-a4f7-6c4e80afe727 · 기능·API · SHA-256 b6ec909b7b234163320db29f11d1289855d8831dae4567b5679ef861748f3f49

## 요청

Reconfirm your original R7 findings on review8.list frozen hashes vs review7.list, check whole delta (Common b47740e backup, GC and UI, Manager 5037cb6, Map 2b15e7b, Transport 8029685 Pinvi f210527), independently. Check execution evidence swap22.log swap22v.log mtest23.log writer8-retest.log mgkill23.log restoreui.notes and pinmap22b.log. No other review8 files. Record commands hashes time verdict by scope + IDs in review8b.md. Read-only, no external writes, no repo edits. Prioritize within 3 minutes.

## 판정 원문

# 8B independent functional regression review

**R7-GC closed in both frozen engines. No remaining R7 P1. R7-POLL and R7-RESULT fixed in Common source, still reproducible in Manager’s frozen UI.** Hold end-to-end UI signoff until the planned Common repack and consumer verification. One additional Transport P2 below.

## Findings and verdict by scope

- **Common b47740e and Manager 5037cb6 backend — PASS R7-GC.** Fixes bc055b2 and ca01c76. Common packages/py/kor-travel-common/src/kortravelcommon/db_backup.py:1632–1678,1715–1719 scans role history under lock before selecting artifacts. db_restore_swap.py:281–285 shares the reader and checks the target database. Compared both raw modules to Manager services/_common_backup. SHA-256 matched for db_backup.py de1cd3bce8b7258bace0417eb0a60c2833a66256b5478e97a166ab5f9854b522 and db_restore_swap.py f52d4b7693900c1a4806be0aa5e5f69457164338eb2aba6811a4528ecf5dd631.
- **Independent GC replay.** Used two valid unpinned same-instance records B newer than A, keep 1, restore A. R7 dry-run selected A for running, failed_latched and corrupt JSON. R8 dry-run and apply branches both refused running and failed_latched with RUN_LATCHED, corrupt JSON with RUN_MISSING. Done again selected A in dry-run. Executed actual frozen function bodies with simulated storage, locks and verification. No real deletions. tests/test_db_restore_swap_pg.py:777–813 covers real resolve followed by deletion.
- **Manager writer handling — PASS scoped.** services/backup_engine.py:333–350,395–412,599–611 checks all restarted writers twice, preserves uncertain starts and blocks resolve on failed observations. This detects early exits within the observation window. Long-term readiness is outside these checks.
- **R7-POLL P2 — Common PASS, Manager consumer OPEN.** Manager services/backup_engine.py:533–553 rereads a running record under an available role lock and returns abandoned without persisting it. Common packages/ui/src/backup-restore.tsx:764–767,859–890,955–960 stops on abandonment or a five-minute polling deadline. But Manager frontend/package.json:25 and frontend/src/components/BackupRestoreSection.tsx:9,238–249 import the local kor-travel-ui-1.7.0.tgz. Its package/dist/backup-restore.js:400,412,464–466 still ignores abandoned and resets failures on HTTP success. Node replay of the bundle with running, abandoned=true, failures=0 returned finished=false and locked=true.
- **R7-RESULT P2 — Common PASS, Manager consumer OPEN.** Common backup-restore.tsx:768–772,837–850 warns that the restored DB was kept. The same bundle at lines 383,391 still states that the swap stopped before switching for failed plus kept_restored. Reproduced with its actual result lookup. Bundle SHA-256 c4f2961394c61be4c8b44d10f8482d5dc5b0b3bd2a4540a16c4a1a9e985aef57. This is a pending integration step, not a request for a second source fix. After repacking, exercise abandoned, pending, hanging and kept_restored through the installed Manager dialog.
- **Map 2b15e7b — PASS scoped.** Checked admin query policy, nullable village raw input, schema 481 test updates, pipeline popstate query restoration and backup API fields. admin_backups.py:266–290,1169,1215 aligns with Common BackupRecord.to_json including the Map-pinned 8b67a15. use-owned-search-params.ts:84–94 reads the actual URL and clears pending writes. No new browser or PostGIS run.
- **Pinvi f210527 — PASS contract.** Verified all three OpenAPI files and both golden fixtures byte-identical to Map. Admin SHA-256 7e766123af3db68c5aa88beaf56411dd84f8418f983dcfd1b1ae254db0fbc79e. Service provenance SHA-256 cc68cad628bade8ac1eae891b2235453988616d38279415f412929d31d9e4055 appears exactly once in the API workflow. Reviewed scripts/repin_openapi.py:69–85 without running its writes.
- **Transport 8029685 — layout PASS by inspection, collection CONDITIONAL.** Ferry, fuel and highway panels now follow the primary workspace. Export error tests use concrete route parameters. map-workspace.spec.ts:54–59,116–133 forces WebGL failure on fuel, so those cases cannot demonstrate successful WebGL layout. Dependency and lock agree on KRIC dc5daf57.
- **R8B-FERRY P2 — incomplete ferry snapshot, pre-existing gap still present in the updated dependency.** Replayed KRIC src/kric/maritime.py:667–682 and Transport backend/app/services/mobility_collection.py:113–128 with a synthetic first page of one valid row A, totalCount=2, requested size 100. Only page 1 was requested and A returned as complete. The new lower-bound check permits this. A nonempty partial result can replace the last full snapshot via mobility_collection.py:185–189 and backend/app/mobility.py:33–52. Check reported totals before publishing, test a truncated non-final page and retain the previous snapshot on inconsistency. No claim of observed live provider truncation.
- **Geo, Weather, Concierge — unchanged.** Same commits and trees, prior scoped verdicts carry forward.

## Frozen inputs and commands

2026-12-20 UTC, WSL Ubuntu-26.04, start 14:30:18. Verified ext4 in ~/dev/wsl-builds/roll272. Both lists agreed on bases. Each old head was an ancestor of the new head and all 16 tree checks matched. No diff --check errors. Columns below give repo, R7 head, R8 head, R8 tree.

```
common 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 b47740e6b2a3f62ad9b45a3ae8be5da5b7e0f80f d2841de0bbbe301555cd8d21b2d5b75da08b787f
geo 902f77c431f407398f32e29ef80f32aba46e5fb9 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
weather f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
map 24645478d4c4f3c57f8ea0cdb5be6f3a21bb60bf 2b15e7b6650a7b2bbbcffa2b3ee5b608196575b8 1bcff89b948c2b15f17507febf34ccac72d2e525
manager 6cfc04c4290495a89421236e131f28856c52a16f 5037cb62d78c13713de12ddfc3f0f641f56663ae 057a7b9b8b5bb5fa27e7856c40ec151fb5ee33dc
pinvi 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d f210527f35942e882c89b0621da4378bc115f207 b3e1ecd12e5d1eb27373dae6681cbc5a63ad9234
transport c9c68351625573cd346eabc4cf97b655d39c51bb 8029685423f4e7c78e1da28da8778b91c6f76883 6dca7f0f6a4e47bc0cbe764dfba89b883c6d5374
concierge cf9c2af5ad470802a78a8747ddf3fc8d222b7073 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd
```

Read-only commands used, abbreviated with variables from the lists. Reviewed production and test diffs, inventoried historical review documentation without relying on peer conclusions.

```bash
findmnt -n -o FSTYPE -T .
paste review7.list review8.list
git -C "$repo" rev-parse "$head^{tree}"
git -C "$repo" merge-base --is-ancestor "$old" "$new"
git -C "$repo" log --format='%h %cI %s' "$old..$new"
git -C "$repo" diff --numstat "$old" "$new"
git -C "$repo" diff --check "$old" "$new"
git -C "$repo" diff "$old" "$new" -- "$path"
git -C "$repo" show "$head:$path" | sha256sum
git -C manager show 5037cb6:frontend/vendor/kor-travel-ui-1.7.0.tgz | tar xOz package/dist/backup-restore.js
```

Used python3 -B with ast.parse on git show for GC and ferry probes, hashlib for contract checks and Node 26 for extracted UI predicates. Supplied evidence inspected via TZ=UTC stat and tail, times below are modification times. Logs lack immutable commit attestations.

- 14:24:46 swap22.log Common 96 passed, 14:26:24 swap22v.log vendored 34 passed, 14:28:14 mtest23.log 31 passed.
- 14:28:24 mgkill23.log interrupted swap and rollback required operator verification. 14:28:52 writer8-retest.log both exited writers stayed latched until manual restart.
- 14:29:17 restoreui.notes reports 23 passed and Chromium wrapper reads. Inspected both referenced screenshots. After shows enabled close, interruption ID and retained-copy warning without clipping. Isolated UI, full authenticated Manager swap and consumer pack untested.
- 14:27:20 pinmap22b.log 909 passed, four warnings. No independent suite reruns, deployment, repo edits or external writes.
Finished 14:33:17 UTC.
