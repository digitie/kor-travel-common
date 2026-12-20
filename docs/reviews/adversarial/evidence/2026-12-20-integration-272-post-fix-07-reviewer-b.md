# Independent 9B verification

**Verdict. R7-GC P1, R7-POLL P2 and R7-RESULT P2 closed. R8-PAGE P2 (R8B-FERRY) closed in KRIC #21 for inconsistent reported page length. Transport adoption remains pending.** No new P1 or introduced regression reproduced. A separate pre-existing cross-page consistency risk remains.

## Inputs and integrity

2026-12-20 UTC, started 14:35:45. Local Ubuntu-26.04 WSL, ext4 verified with findmnt. Frozen base → candidate, then candidate tree.

- python-kric-api #21 b320e40005e9531f98567430e24d1d013ea7a831 → 5fbf909aeef75b2e200db81d8a088a310384dd9d, tree 1f2c925c3525c6d9dd42d430f4887fb812d29bca. GitHub PR metadata matched both commits. src/kric/maritime.py SHA-256 4357d286727302927b7a9f0485625c9171a4993fce1f470772c1fcc7b7982527 matched the tested checkout.
- Manager 5037cb62d78c13713de12ddfc3f0f641f56663ae → 6853e477b3c2c729e8758c40cb392b2fee44af56, tree 1caac4bfd3ca8ef36ac83beca74db27d989af3c9. Backend tree ec9d4da3ee4b79c53f00de93c83e3ae93a7817b3 unchanged.
- Common b47740e6b2a3f62ad9b45a3ae8be5da5b7e0f80f → c587776e112abb2f7d36081e46eda8c7432c0a33, tree 7efaeffb73bad75bd0355961a0fe08fb2839608f. UI source tree fff4657be8faede55e05d7e5d42842a498746702 unchanged. Manager's recorded build source 397f569f2c12e7a8de6f20812f534f4531c13c61 has identical packages to c587776e. The later change is documentation only.

## KRIC and Transport

**R8-PAGE fixed.** src/kric/maritime.py:667–685 checks actual rows against expected remaining rows when totalCount is supplied. Independently ran the public route and status client methods with intercepted HTTP, swapping only the frozen _komsa_page function between revisions. Used the actual pages function extracted in memory from Transport 8029685423f4e7c78e1da28da8778b91c6f76883 backend/app/services/mobility_collection.py:113–128. Both methods produced the same results.

| Input (rows / total, limit 100) | b320e40 | 5fbf909 |
|---|---|---|
| 1/2 | returned 1 | KricServerError |
| 100/102 then 1/102 | returned 101 | KricServerError |
| 100/102 then 2/"102" | returned 102 | returned 102 |
| 100/102 then 1/101 | returned 101 | returned 101 |
| 100/102 then 0/0 | returned 100 | returned 100 |
| 100/102 then 1/no total | returned 101 | returned 101 |

**P2 R9-CROSS-PAGE, pre-existing.** The last three cases can end a collection short of the first reported total. Tuple results lose the original count, and Transport accepts the first short page. Status rows can then reach wholesale replacement at mobility_collection.py:140–154,184–189 and backend/app/mobility.py:33–36. Preserve the first advertised count through pagination and fail before publish on inconsistent totals or premature termination. Test that the prior database snapshot survives. Exact multiples also depend on provider behavior. Both revisions rejected 100/100 followed by 0/100 at maritime.py:510–522, while 0/0 ended normally. Synthetic responses only. No evidence of these sequences live. Frozen Transport still pins dc5daf57, whose src matches b320e40. No credit assumed for uncommitted Transport changes.

## Common and Manager

**R7-GC closed.** Repeated the in-memory two-artifact keep-one probe against c587776e db_backup.py:1632–1678,1715–1719. Both dry and apply branches refused running and failed_latched with RUN_LATCHED and broken JSON with RUN_MISSING. Completed history allowed normal dry-run selection. No actual deletion. Common db_backup.py and db_restore_swap.py still byte-match Manager's vendored copies (SHA-256 prefixes de1cd3bce8b7 and f52d4b769390).

**R7-POLL and R7-RESULT closed in the installed consumer.** Computed UI tarball SHA-256 aba22be0869495ede8675b03bce7d1f7959875b5821a04163c823f8391dde46d. Bytes matched the rebuild output. Recomputed SHA-512 integrity matched Manager common-artifacts.json, package-lock.json and Common Next smoke lock. All 368 packaged files matched the installation. Only dist/backup-restore.js and two restore declarations changed inside the archive.

Rendered installed RestoreSwapDialog using Node 26, jsdom and Testing Library with simulated plan, execution and status callbacks. Abandoned running showed the ID and stop warning. Failed with kept_restored explicitly reported retention of the restored DB. Both allowed closing after one submission and one poll. Accelerated the five-minute timer for repeated HTTP-success pending and unresolved polling promises. Both stopped polling, showed the ID and closed with one submission. See bundle dist/backup-restore.js:380–396,411–436,485–487. No authenticated production swap exercised.

## Commands and evidence

Used git show, git merge-base --is-ancestor, git diff --check and git diff --stat per pair. All ancestry and whitespace checks passed. Used python3 -B with ast, tarfile, hashlib and JSON for frozen probes and integrity comparisons. Independently ran PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -o addopts='' -q tests/test_komsa.py --disable-warnings after verifying tracked src and tests. 80 passed in 0.76s.

Supplied log mtimes UTC. rebuild24.log 14:30:53 recorded the matching package digest. mui24.log 14:32:23 reported 7 passed across two suites. kric21tests.log 14:34:51 reported 429 passed, 13 deselected, 5 warnings, 94.63% coverage. kric21live.log 14:34:58 reported 4 passed and both keyed maritime tests skipped for missing DATA_GO_KR_SERVICE_KEY. Logs alone do not attest to a commit. GitHub Actions run 50638197242 was in progress at final check. No source edits, external writes or other round-nine reviews used.
Finished 14:38:29 UTC.
CI rechecked 14:38:37 UTC.
