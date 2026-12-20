# Review 9a — KRIC #21, Manager and Common

2026-12-20 UTC, started 14:35:43. Ubuntu-26.04 WSL, roll272 ext4. Independent verification of the named objects. Only this report was written. No deployment, source edits, remote mutations or other round-nine reports.

**Verdict.** R7-GC and R7-START remain closed. R7-POLL and R7-RESULT now pass in Manager's actual package. R8-PAGE is fixed in KRIC for a short page with a known total. Transport rollout remains conditional on the consumer change and a separate cross-page consistency issue. No new P1 found.

## P2 R8-PAGE — provider fixed, consumer pending

GitHub read confirmed open Draft digitie/python-kric-api#21 at the stated base and head. The only library change is src/kric/maritime.py:680–684. It now requires exactly the available number of rows, capped at the requested limit. Schedule, routes, status, specs and both forecast formats reach that check at lines 200, 249 and 276. New tests at tests/test_komsa.py:252–277 exercise both route and forecast envelopes. Verified the imported maritime.py against the frozen blob. SHA-256 4357d286727302927b7a9f0485625c9171a4993fce1f470772c1fcc7b7982527.

Ran .venv/bin/python -B -m pytest -p no:cacheprovider -q -m 'not live' tests/test_komsa.py after comparing checkout sources and test with the commit. **80 passed in 0.88s.** Also ran the real KRIC client through respx with frozen Transport 8029685 functions pages, maritime and collect extracted in memory. Simulated HTTP responses and observed transaction and publish calls with test doubles. Switched only _komsa_page to the base implementation for comparison.

| Forecast response at limit 100 | Base | #21 |
|---|---|---|
| Total 200, one row on page 1 | Published 1 | KricServerError, zero transactions and publishes |
| Total 200, 100 rows then one | Published 101 | Same rejection before transaction |
| Total 101, 100 rows then one, last total as string | Published 101 | Published 101 |

Published counts above mean rows passed to the publish spy. No database writes. Transport backend/pyproject.toml:29 at review8 still pins dc5daf57, whose src tree equals b320e40. No uncommitted Transport regression or repin is credited.

**P2 R9-TOTAL — separate pre-existing data-loss risk.** First page reports 200 and returns 100 rows. Page two returns SC001 with zero, or changes total to 101 and returns one row. Both revisions reached publish with 100 or 101 rows respectively. KRIC maritime.py:651–653,667–685 validates each page independently and returns only rows. Transport backend/app/services/mobility_collection.py:113–128,182–189 stops on a short page, then backend/app/mobility.py:33–52 replaces the whole dataset. Preserve the first known total through collection and reject inconsistent or incomplete results before publication. Add both response sequences to consumer coverage. Missing totals still permit short nonempty pages by design. Neither case demonstrates a new regression introduced by #21.

## Restore closure and integrity

- **R7-POLL / R7-RESULT P2 closed.** Manager frontend/vendor/kor-travel-ui-1.7.0.tgz matches the rebuilt 397f569f artifact byte for byte. Recomputed SHA-512 SRI agrees with frontend/common-artifacts.json, frontend/package-lock.json and Common packages/ui/smoke/next-app/package-lock.json. Only dist/backup-restore.js and the two restore declaration files changed among 368 archive members. Node VM replay of packaged JS lines 380–396 and 408–438 with simulated effects and timers stopped on abandoned, warned for kept_restored and unknown states, and expired a hung pending poll at 300000 ms. Initial execute POST remains outside the polling deadline. No authenticated browser restore performed.
- **R7-GC / R7-START P1 closed.** Manager backend tree ec9d4da3ee4b79c53f00de93c83e3ae93a7817b3 unchanged. Both vendored Python files match Common and the backup SHA-256 manifest. Replayed frozen functions using simulated filesystem, DB and Docker. Common db_backup.py:1658–1678,1718 blocked running and latched restores and running rollback in dry and apply paths. Corrupt history failed closed. Completed control allowed retention. Manager backup_engine.py:333–350,395–412,595–610 latched start failure, immediate or second-sample exit, restarting and inspect error. Healthy writer passed, exited writer blocked resolve. Failed smoke caused one switch only. Absent rollback inventory remained blocked.
- Common 397f569f and c587776e have identical packages tree 5dbb33bcc57a07555f223142bf3d5e8569929d5a. UI src tree unchanged since review8. The Manager source reference thus covers the reviewed package. No other runtime regression found in these deltas.

## Evidence and frozen inputs

Supplied logs by UTC mtime. kric21tests.log 14:34:51 reported 429 passed, 13 deselected, 5 warnings, 94.63% coverage. kric21live.log 14:34:58 reported 4 passed and 2 skipped, including both maritime tests at tests/test_live_maritime.py:23,50 for missing DATA_GO_KR_SERVICE_KEY. No live KOMSA short-page verification. mui24.log 14:32:23 reported 7 passed in two files. rebuild24.log 14:30:53 reports UI SHA-256 aba22be0869495ede8675b03bce7d1f7959875b5821a04163c823f8391dde46d, independently matched. Logs predate some commits and alone do not establish final-head CI.

Commands included findmnt, git merge-base --is-ancestor, git diff --check, git show, git rev-parse, Python -B hashlib/tarfile comparisons and Node VM checks. All three ancestry and diff checks passed. Commit pairs followed by candidate tree, then evidence SHA-256.

~~~
python-kric-api b320e40005e9531f98567430e24d1d013ea7a831 5fbf909aeef75b2e200db81d8a088a310384dd9d 1f2c925c3525c6d9dd42d430f4887fb812d29bca
manager 5037cb62d78c13713de12ddfc3f0f641f56663ae 6853e477b3c2c729e8758c40cb392b2fee44af56 1caac4bfd3ca8ef36ac83beca74db27d989af3c9
common b47740e6b2a3f62ad9b45a3ae8be5da5b7e0f80f c587776e112abb2f7d36081e46eda8c7432c0a33 7efaeffb73bad75bd0355961a0fe08fb2839608f
f05825671fe149c1aed761e9815b68912828a50f35659561aadd8e47469b8890  review8.list
6f069b5d8f3d56d4bff8fbc3fe20eb938c89f353e3210da8b9a86d4b90050794  kric21tests.log
2f58487def131ce1e3776d86553f0adcb35f5f8f8a2cbd08877751a20015fe67  kric21live.log
65887cbb1ae065ed43e9abd41446e4f48b6c3cee67666f0468a27ef9018899fc  mui24.log
d4a28f8722800b9ef1bfe030bb73967a715c13cd34a81535242d99b3a4399a5c  rebuild24.log
~~~

## CI gate outstanding

GitHub Actions read by exact head at approximately 14:38 UTC. Manager common frontend policy run 50638231473 failed, job 156252228421. Guard compared against COMMON_REF 16147592bdc30fef2ced74b69162579edeb1498e and reported UI vendor reference, ledger versions and installed bytes mismatches including toast. This differs from the 397f569f candidate verified here. Keep the release gate open for the coordinated Common policy and consumer pin refresh. Manager CI 50638231462 was running. KRIC #21 CI 50638197242 was queued. Common 50638171914 and 50638171973 were queued, 50638171857 and 50638171868 running. No full CI pass claimed.
Finished 2026-12-20 14:38:43 UTC.
