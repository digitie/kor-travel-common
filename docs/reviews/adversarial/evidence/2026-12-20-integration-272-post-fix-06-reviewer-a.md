# 2026-12-20-integration-272-post-fix-06 · A

실행 01a2939a-7692-74b3-9427-a3d8264a3cbd · 운영·무결성 · SHA-256 a75dd93f11a3419928d74a2dadbc8cbc118a460dd840b5e2cac2ad7a8b6342df

## 요청

Reconfirm your original R7 findings on review8.list frozen hashes vs review7.list, check whole delta (Common b47740e backup, GC and UI, Manager 5037cb6, Map 2b15e7b, Transport 8029685 Pinvi f210527), independently. Check execution evidence swap22.log swap22v.log mtest23.log writer8-retest.log mgkill23.log restoreui.notes and pinmap22b.log. No other review8 files. Record commands hashes time verdict by scope + IDs in review8a.md. Read-only, no external writes, no repo edits. Prioritize within 3 minutes.

## 판정 원문

# Review 8a — independent operational regression check

**Both original P1s fixed.** Common and Manager restore backend PASS for R7-GC and R7-START. Manager packaged UI and Transport snapshot integrity remain conditional. No new P1 confirmed.

2026-12-20 UTC, started 14:30:16. Ubuntu-26.04 WSL, roll272 ext4. Frozen objects only. No other review8 reports, deployments, worktree edits or external writes. Commands and exact refs below.

## Findings and verdicts

- **R7-GC FIXED** Common bc055b2, Manager ca01c76. In packages/py/kor-travel-common/src/kortravelcommon/db_backup.py:1635–1678,1715–1719 the role lock covers the history check before candidate selection. Replayed keep 1 with old and new backups. Both dry and apply branches raised RUN_LATCHED for running restore, failed_latched restore and running rollback. Invalid state and malformed JSON produced RUN_MISSING. No rename attempted. Done control selected old in dry run. The PG regression at tests/test_db_restore_swap_pg.py:777–813 also covers resolution before deletion. Run filename patterns match. Manager copies match both bc055b2 and b47740e byte for byte and both SHA-256 entries in kor-travel-common.backup.vendored.json.
- **R7-START FIXED** Manager 5037cb6, backend/src/kor_travel_docker_manager/services/backup_engine.py:333–350,395–412,599–610. Replayed the frozen Common execution path with Manager hooks. Healthy writer finished done. Start error, acknowledged start then immediate exit, second-sample exit, restarting and inspect failure all latched with api recorded. Resolve rejected exited and reached the simulated resolver for running. Failed smoke still performed only one swap. Missing inventory blocked rollback while explicit empty reached the engine. Two running observations one second apart give bounded evidence only.
- **R7-POLL / R7-RESULT FIXED in Common b47740e, pending Manager package refresh.** packages/ui/src/backup-restore.tsx:754–775,858–891,955–988 handles abandoned, unknown and kept_restored results, five-minute polling expiry and late responses. Manager backup_engine.py:533–552 re-reads under the role lock. Replayed abandoned=true without modifying the saved record. **P2 integration gap** at Manager frontend/package.json:25 and frontend/src/components/BackupRestoreSection.tsx:238–249. The frozen vendor tarball still ships package/dist/backup-restore.js:383,400–416,463–466 with the old pre-switch failure message and no abandoned or deadline handling. Repeated running + abandoned leaves the dialog locked, and failed + kept_restored misstates which DB may serve. Verify those cases after planned repack. The new deadline begins after execute settles, so a hung POST is outside it.
- **P2 R8-PAGE, Transport conditional.** The updated KRIC pin dc5daf5 matches pyproject and lock. Its src/kric/maritime.py:667–682 rejects totals below the offset plus rows but accepts one row on page 1 with totalCount 200 and limit 100. Transport backend/app/services/mobility_collection.py:113–128 treats the short page as complete. Lines 185–189 pass it to backend/app/mobility.py:33–52 which deletes the dataset before insertion. A truncated nonempty forecast can replace a complete snapshot. Simulated SC000 response passed the page checks and reached the mocked delete. Insert simulation was incomplete. No real data touched. This is a residual gap, not established as introduced here. Reject incomplete pages when a larger total is known before publishing. Other changes reorder admin panels and exercise export errors and WebGL failure.
- **Map and Pinvi PASS** for the reviewed delta. Map schema receipt now includes 481. Four nullable v2 backup fields agree with Common serialization. The POST probe query classification retains admin_roles.py:77. Reviewed village null metadata, navigation, contract and test changes. Only DbBackupRecord changed in parsed OpenAPI. Pinvi snapshot equals Map, canonical hash matches pair provenance, release revision matches Map and artifact digest occurs once in CI. Geo, Weather and Concierge unchanged.

## Evidence

UTC file mtimes and supplied outcomes. Logs do not bind themselves to frozen hashes. swap22.log predates the Common commit and restoreui.notes describes slice 3a61627. No fresh full suite or live deployment.

| File | UTC | Observed |
|---|---|---|
| swap22.log | 14:24:46 | 96 passed, 24.37s |
| swap22v.log | 14:26:24 | 34 passed, 25.54s |
| mtest23.log | 14:28:14 | 31 passed, 7.45s |
| writer8-retest.log | 14:28:52 | Swap and rollback latched exited, resolve blocked until restart then done |
| mgkill23.log | 14:28:24 | Initial operator verification ended failed. Killed swap and rollback recovered to done after verification |
| restoreui.notes | 14:29:17 | 23 tests, isolated Chromium reads, no authenticated full swap or packaged consumer run |
| pinmap22b.log | 14:27:20 | 909 passed, four warnings, 9.38s |

## Commands and hashes

Ran findmnt -n -o FSTYPE -T ., paste review7.list review8.list, git merge-base --is-ancestor, git rev-parse HEAD^{tree} with each literal frozen SHA, git diff --check, --numstat and scoped diffs. All eight base, ancestry and tree checks passed. Used git show with tar xOzf - for packaged JS, Python -B AST extraction with mocked Docker, PG, clock and file operations, JSON comparisons, stat and sha256sum. Each row below gives repo, old commit, new commit and new tree.

~~~
common 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 b47740e6b2a3f62ad9b45a3ae8be5da5b7e0f80f d2841de0bbbe301555cd8d21b2d5b75da08b787f
geo 902f77c431f407398f32e29ef80f32aba46e5fb9 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
weather f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
map 24645478d4c4f3c57f8ea0cdb5be6f3a21bb60bf 2b15e7b6650a7b2bbbcffa2b3ee5b608196575b8 1bcff89b948c2b15f17507febf34ccac72d2e525
manager 6cfc04c4290495a89421236e131f28856c52a16f 5037cb62d78c13713de12ddfc3f0f641f56663ae 057a7b9b8b5bb5fa27e7856c40ec151fb5ee33dc
pinvi 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d f210527f35942e882c89b0621da4378bc115f207 b3e1ecd12e5d1eb27373dae6681cbc5a63ad9234
transport c9c68351625573cd346eabc4cf97b655d39c51bb 8029685423f4e7c78e1da28da8778b91c6f76883 6dca7f0f6a4e47bc0cbe764dfba89b883c6d5374
concierge cf9c2af5ad470802a78a8747ddf3fc8d222b7073 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd
6ea45a2d7cf3b8b42fdf4abfa4d334e753d0e5943c24535cf22469fad0316c2e  review7.list
f05825671fe149c1aed761e9815b68912828a50f35659561aadd8e47469b8890  review8.list
37db7ac6a64ef2cbf1f70cc579bef846b74659fdde8c2d403b0125171fe6167c  swap22.log
e5a7c190bc5f9ff62333de8659be94fe0399a8d6723dd917d51cb708d83a6ffa  swap22v.log
4bb6104194a91d614c38a0b060ddf62255cdf127b740228e90fcbc8a23bd9e29  mtest23.log
6489473173bbf8a3ffc83758c29ebad1f01db1703b190d2b4f7d69874e40f859  writer8-retest.log
2cf9d031fd77063f9b21cb8c1f3b45f0708068c500fee779b54a0b3406603517  mgkill23.log
37af1ef4db06fb60ede8502c48e359cfca775f47d253298f597619d190eb4121  restoreui.notes
659a4148e084b18bf56eb0d0eb30d7e8dd5ba669ed69259521e41e04af9f9709  pinmap22b.log
~~~
Finished 2026-12-20 14:33:07 UTC.
