# 2026-12-20-integration-272 · 검토자 B

- 실행 01a29377-1a18-7e92-a55a-044f8a7d47e0 · 기능·API·화면과 장애 복구
- 기록 파일 갱신 2026-12-20 21:43:21 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 요약 · 지정된 커밋의 변경과 기존 지적 및 회귀 가능성을 독립 검토하고 판정과 근거를 기록한다.
- 결과 원문 SHA-256 ed4fe47ff9b3e96ee888dddad9691f5a43c06b6f559a6865d446c03851bc24b7

---

# Independent adversarial review B

The bases below are the local origin/main commits and merge bases at review time. Findings refer to the requested heads. BLOCK indicates an open P1. CONDITIONAL requires disposition of P2 findings and completion of outstanding checks. No release verdict.

| Repository | Base → head | Verdict | Local tests | Live provider checks |
|---|---|---|---|---|
| python-datagokr-api | 4af6300 → 123f52b | BLOCK | 38 passed | 5 CSV passed, 9 ODcloud and 3 parking skipped |
| python-enckc-api | d1bf679 → b046ce0 | BLOCK | 25 passed | CSV index passed, AKS article skipped |
| python-krex-api | 452b034 → 70d6258 | CONDITIONAL | 15 passed | nationwide download passed |
| python-kric-api | 9caef0f → b00f489 | BLOCK | 17 passed | 4 KOMSA skipped |
| common | 8126768 → 017f1b7 | BLOCK | 53 backup and 17 UI passed | database restore and browser E2E NOT_RUN |

## python-datagokr-api

- **B1 P1 — Silent holes in parking pages.** src/datagokr/services/parking_info.py:115–121 accepts any positive length below the expected page length. Reproduced using tests/unit/test_parking_info.py:21–29 with totalCount 21, pageNo 1, numOfRows 10 and one valid row. The client returned one item and three pages. A caller advancing to page 2 misses nine records. Require exactly max(0, min(size, remaining)) for fixed-offset pages or raise a retriable incomplete-page error. Extend tests/unit/test_parking_info.py:106–129 with short middle and final pages, valid partial final page and beyond-end empty page.
- **B2 P2 — Cancellation stalls during CSV consumption.** src/datagokr/services/file_data.py:284–290 offloads validation, then parses the whole file again without a suspension point. In a live async-for count, a call_soon callback queued on row one was still pending after 222,709 rows (1.86 seconds). This delays timeouts and unrelated requests. Process bounded chunks with cooperative checkpoints, preserving validation before the first yield. Cancellation of to_thread also leaves validation running, so provide a stop signal checked between batches. Test heartbeat progress, early aclose and cancellation during both passes with a generated fixture.

## python-enckc-api

- **B3 P1 — Explicit province resolves to the wrong city.** src/enckc/references.py:26–46,108–126,258–277 collapses 광주광역시 and 경기도 광주시 into the same untyped token. Using make_index from tests/test_references.py:9–17 with article 가상산,지리/자연지리 and media 가상산,경기도 광주시에 있는 산.,산 returned E0000001 for region 광주광역시. Preserve administrative level and parent in normalized addresses and hints. Require explicit province names to match the province slot. Add both directions, ambiguous bare 광주, parent-qualified 경기 광주시 and parenthetical qualifiers. The live eight-place sample in tests/test_reference_csv.py does not exercise this collision.

## python-krex-api

- **B4 P2 — Structured values leak into displayed text.** src/krex/client.py:825–827 calls src/krex/_convert.py:10–14, which stringifies arbitrary JSON. Reproduced with the download helper in tests/test_drowsy_shelters.py and an object in ETC_CVNTL. The returned amenities string was "{'error': 'missing'}". Restrict these three fields locally to strings or null, retaining blank-to-None behavior. Extend tests/test_drowsy_shelters.py:85–102 with nested objects, arrays and booleans in one row of a two-row snapshot. Keep direction-specific rows and zero-padded route numbers intact. No change needed to the existing singular endpoint.

## python-kric-api

- **B5 P1 — Forecast join codes can silently lose padding.** src/kric/maritime.py:642–650,717–733 validates required keys and names ending in _cd. Forecast identifiers mhcd, uhcd and chjc use a different naming convention. Replayed the forecast fixture from tests/test_komsa.py:93–126 with numeric mhcd=1 and uhcd=3. The parser accepted operating_route_code "3", which cannot reliably join "03" on a schedule. Specify the identifier fields for each protocol, reject non-string values when present and keep optional omissions. Exercise both forecast operations with numeric and padded string codes. Do not guess widths.
- **B6 P2 — Contradictory totals accepted.** src/kric/maritime.py:482–515,636–639 checks totalCount only for empty results. A successful dataList with one valid forecast and totalCount 0 returns a record. Validate supplied totals as nonnegative integers at least as large as the page length for new KOMSA methods. Preserve the existing TAGO exceptions and missing-total behavior where documented. Add the inverse of the empty-list/positive-total case in tests/test_komsa.py:132–147.

## common

GitHub PR #273 head 281a379 was confirmed as an ancestor of 017f1b7. The checkout advanced to 8fbba13 during review. Its only difference at that point was admin-roles-issue-report.ts. Backup, rail and map sources and targeted tests were unchanged. No later head is approved here. Paths below use PY = packages/py/kor-travel-common and UI = packages/ui.

- **B7 P1 — Adapter leftovers can publish an unusable backup.** PY/src/kortravelcommon/db_backup.py:1330–1354,1395–1414,1626–1639. Residual gap in the hook boundary addressed by #273, also possible before this change. In a temporary root, subclassing FakeTools to leave adapter.log in partial during prepare_output made create_backup succeed and list_backups report available. Immediate verify_backup(level="toc") failed CHECKSUM_MISMATCH. Retention counts readable manifests, so the failed artifact can occupy a keep_count slot ahead of a good one. The new chmod repairs permissions but does not reconcile the published tree. After adoption restore parent mode before enumeration, enforce the exact expected entries including metadata before rename, and fail with cleanup on extras. Extend PY/tests/test_db_backup.py:976–1002 with leftovers from either hook and assert no publication and unchanged retention decisions.
- **B8 P2 — Outage state survives a replacement map.** UI/src/map-basemap.tsx:61–90, UI/test/map-basemap.test.tsx:8–43. Static lifecycle trace against sibling maplibre-vworld-react/packages/vworld-map-web/src/VWorldMapView.web.tsx:768–774 and basemapMonitor.ts:46–48,66–77,99–106. Keep the hook mounted, degrade map A, then recreate the monitor for map B. Cleanup disables A's retry and sends no recovery. A healthy B sends no initial transition. The stale notice can remain with a dead retry, or dismissal on A suppresses B's first outage. Bind state to a monitor generation, clear on disposal without reporting recovery, and ignore old callbacks. Test visible and dismissed replacements, delayed A events and B retry. Keying the hook owner to the monitor lifetime is a consumer workaround.
- **B9 P2 — Invalid endpoint echoed in errors.** UI/src/admin-roles-issue-report.ts:32–39 at 017f1b7 includes the supplied endpoint in the exception. An invalid configured URL with query parameters can enter logs. Use a constant validation message and test with a synthetic query marker. The later 8fbba13 diff removes interpolation. Verify separately before closing.
- **Compatibility checks.** PY/src/kortravelcommon/db_backup.py:546–569,772–805 keeps the digest algorithm and missing-duration default. Numeric strings formerly converted by int now make a v2 manifest unreadable. Inventory third-party writers before rollout and regenerate invalid metadata and checksums through a trusted process. Ambiguous whitespace skips table presence checks. UI/src/admin-shell.tsx:388–390,435–438,488,516,529 applies service identity on desktop and portalled drawer and retains surface by default without a service. UI/src/app-menu.tsx:99–103 tags both icon layouts. No separate rail blocker found. Browser contrast, responsive layout and consumer package migration remain unverified.

## Evidence and limits

Ubuntu-26.04 WSL under ~/dev/wsl-builds/roll272, findmnt returned ext4. Used project virtual environments, PYTHONPATH=src, bytecode disabled, pytest with addopts cleared and cacheprovider disabled. Selected test_file_data_service, test_parking_info, test_reference_csv, test_references, test_drowsy_shelters, test_komsa and test_db_backup. Ran live/integration markers separately including test_live_file_data, test_live_parking_info and test_live_komsa. KEX_LIVE and DATA_GO_KR_LIVE_MARITIME enabled. Authenticated cases skipped for missing keys. Synthetic probes cover failure modes only. Vitest ran map-basemap and admin-menu-identity with --no-cache --configLoader runner. No full builds, deployments, remote mutations or repository edits. Recheck fixes on pinned successor commits.

---

## 1차 재확인 · SHA-256 f45e773c9495afffd1bf58f22b35c7529f9f1478289008b1b142f51b0c6aa780

# Original reviewer B confirmation

2026-12-20 14:15:28 UTC start, Ubuntu-26.04 WSL2, ~/dev/wsl-builds/roll272, findmnt -n -o FSTYPE -T . returned ext4. Scope is my original findings and related restore lifecycle. No release approval.

**Eight original findings FIXED. B6 P2 PARTIAL, CONDITIONAL for KRIC.** All original P1s closed. Separately BLOCK the frozen Common/Manager restore pair on B10 below. The newer pair fixes that reproducer.

## Findings and executable evidence

- B1 P1 FIXED. datagokr services/parking_info.py:117–119 now requires exact remaining page length. tests/unit/test_parking_info.py:211 covers fixed offsets.
- B2 P2 FIXED. services/file_data.py:297–320,431–457 shields the validation worker, signals cancellation, waits for exit and yields control every 128 rows. tests/unit/test_file_data_service.py:245–310 covers cancellation, heartbeat and early close.
- B3 P1 FIXED. enckc/references.py:114–149,289–306 reserves province slot and rejects ambiguous bare 광주. tests/test_references.py:129 exercises both directions, prefixes and parentheticals.
- B4 P2 FIXED. krex/client.py:807–812,831–833 validates optional text before conversion. tests/test_drowsy_shelters.py:145 rejects structured fields in mixed snapshots.
- B5 P1 FIXED. kric/maritime.py:670–675,745–748 checks explicit forecast codes as strings. tests/test_komsa.py:191 covers both forecast variants and padding.
- B6 P2 PARTIAL. maritime.py:629–667 rejects the original populated zero-total forecast, oversize pages and contradictory SC001. tests/test_komsa.py:210 passes. However :335–336,468–469 replace code 153 with an empty zero-total page before validation. Reproduced via PYTHONPATH=src:tests .venv/bin/python using test_komsa.reply(ROUTE, {"items":{"item":[{"lcns_seawy_cd":"001","nvg_seawy_cd":"002","nvg_seawy_nm":"A-B"}]},"totalCount":1},"153") under respx.mock. get_coastal_ferry_routes() returned (). Validate the original strict KOMSA no-data body as for SC001. Reject positive counts or rows, preserve absent body at tests/test_komsa.py:134 and TAGO compatibility.
- B7 P1 FIXED. Common db_backup.py:1387–1390,1444–1454 checks the partial root after adoption and reconciles the full published file set before rename. tests/test_db_backup.py:1442,1472 exercise both hook leftovers and retention. Manager carries identical engine code.
- B8 P2 FIXED for paired versions. Common packages/ui/src/map-basemap.tsx:64–92 retires retry identities and clears disposed instances without false recovery. SDK packages/vworld-map-web/src/basemapMonitor.ts:120–128 publishes disposal once. UI test/map-basemap.test.tsx:57 covers dismissed and visible replacement, stale callbacks and new retry. Older engines lacking disposal still need remount.
- B9 P2 FIXED. Common packages/ui/src/admin-roles-issue-report.ts:32–52 uses constant errors. test/admin-roles-issue-report.test.ts:130 checks marker absence.

## Common and Manager regression

B10 P1 frozen BLOCK, successor FIXED in targeted probe. Common db_restore_swap.py:297–311,1329–1332 silently skips unreadable rollback history, allowing cleanup past an unresolved run. Loaded each frozen/successor source via git show and Python exec in separate module namespaces. Temporary SwapTarget with valid run filename containing a single opening brace. Stubbed _closed and _drop_by_oid to return True without database access. Frozen _latched returned [] and _drop_candidate reached stub. Successor :311–330,1359 raises RUN_MISSING for both while list_runs still allows partial UI results. Rollback now records progress after locked OID checks. Manager services/backup_engine.py:342–386,555–570 persists intent before stop, checks attempted writers on resolve and distinguishes RESTORE_UNRESOLVED from UNDRAIN_FAILED in successor.

git show REV:path | sha256sum matched Common and Manager db_restore_swap.py pairwise, frozen f2cd27c39eeec68614c8d28b9fb7886f5626e5964d4e883c0a626d5c8661e9e3 and successor 8d52b8f7e94b70d244a11e9a7f77627c35f6646021705aded8cdc8d627a42d30. Same db_backup.py blob 06279bde3c05dafbd6ee6854f2472ef4e03b3d22. Supplied swap18.log 91 passed, swap18v.log 29 passed, mgkill18.log lost stop latched, SIGKILL and rollback blocked until operator verification. Logs lack SHA and predate successor. No fresh PG, kill, live provider or deployment run.

## Reproduction and pins

14:15:52–14:15:59 UTC. PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 PYTHONPATH=src .venv/bin/python -m pytest -o addopts= -p no:cacheprovider -q --tb=no -m 'not live and not integration' with datagokr tests/unit/test_{file_data_service,parking_info}.py 57, enckc tests/test_reference*.py 33, krex tests/test_drowsy_shelters.py 36, kric tests/test_komsa.py 58, common/packages/py/kor-travel-common tests/test_db_backup.py 62 passed. Common packages/ui ../../node_modules/.bin/vitest run --no-cache --configLoader runner test/{map-basemap.test.tsx,admin-menu-identity.test.tsx,admin-roles-issue-report.test.ts} 32 passed. Around 14:16:42 UTC Manager successor backend PYTHONPATH=src ../../mgrwork/.venv/bin/python -m pytest -p no:cacheprovider -o addopts= -q --tb=no tests/test_backup_engine.py 21 passed. SDK packages/vworld-map-web node --import ./test/support/register.mjs --test test/basemapStatus.test.mjs 5 passed using existing dist. Source checked separately.

14:15:35 UTC git rev-parse HEAD and git status --porcelain=v1 -uall. All heads.list exact and clean. review6.list trees all matched git rev-parse SHA^{tree}. Manager clean. Common had concurrent db_restore_swap.py and test_db_restore_swap_pg.py edits, so frozen restore reviewed via git show. Backup/UI files unchanged across successor. Map checkout had advanced to 2464547, outside original IDs. Both successors clean at 14:16:42 UTC. No edits to repositories.

    review6.list SHA256 93ff31354ba5925d6438a5119a06516c2f42c7c0cc67b282aae943888933de73
    heads.list SHA256 509165f5ef50ff571d1330489b7e1dcdc62a1398bf68c9c746c3d6402751dc53
    Common 48a3f918d400ad63222be2d9cb32495a429f7ebf -> 6da7fffd2db95f3f25e9a9ada46aa1deea885c61
    Manager d7c0408066463116853ddbdddf77f5ddab7b7aa4 -> 6cfc04c4290495a89421236e131f28856c52a16f
    datagokr 15663cd1d3db64ddd52d0ba6776b4aeeb72a127e
    enckc 2fb889f0048ee1179babeb8cc8b12b463e0b042b
    krex 9ef46801ecff3009082bbddf4037130820a1ab94
    kric ed4279ec903b6f7a0b52f5a36137e5b62e2ec327
    maplibre-vworld-react 579d692dc94140829d1c025744f3418cb25284e6

14:17:51–54 UTC clean successor rerun with the above commands confirmed Common 62 and Manager 21 passed. KRIC later advanced to 2ba48f9192039b38d2ed75c2d35d31c62fd78f57 with no committed maritime.py delta from the frozen SDK at that SHA. At 14:18:42 concurrent maritime.py and test_komsa.py worktree edits yielded 68 passes, excluded from frozen evidence. B6 remains partial on ed4279e.

---

## 추가 검증 · SHA-256 4622f03f1521af5e1622563ed6b7df09046322508a0f08c575fb4adf0ef583b7

# Independent reviewer B final confirmation

**PASS on A8, B6 and B10 at the pins below.** No remaining blocker found in the reviewed paths. This is source and regression confirmation, with no release or deployment decision.

## Immutable inputs

Ubuntu-26.04 WSL2, ~/dev/wsl-builds/roll272. 2026-12-20 14:20:12–14:21:22 UTC. findmnt -n -o FSTYPE -T . returned ext4. sha256sum review7.list unchanged at 6ea45a2d7cf3b8b42fdf4abfa4d334e753d0e5943c24535cf22469fad0316c2e. git rev-parse HEAD HEAD^{tree} and git status --porcelain=v1 -uall confirmed expected commits and clean working trees before and after testing. Common and Manager trees match review7.list.

| Repository | Commit | Tree |
|---|---|---|
| python-kric-api #20 | dc5daf57a0d25a7c257589044db0afbe9bafeab4 | cfa516411cac51cbc42180fe044bcce998a5b8be |
| common | 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 | ede053dda0c28b5ea77444fec493047b0532c4bb |
| manager | 6cfc04c4290495a89421236e131f28856c52a16f | 999b2bf2a891e30f78553fc36856c8c4a568c02c |

## Disposition

- **A8 FIXED.** git diff ad37f00a0066803ce54f59e5c3cdb100a6b7e1e5..dc5daf5 and git diff --check. src/kric/maritime.py:200,249,276,667–683 compares the last returned row position with supplied totals and enforces requested size across schedules, routes, statuses, specs and both forecasts. tests/test_komsa.py:232–250 covers page two. Independently verified page three with size two and one row rejects total 4, accepts 5, 6 and absent total. This checks upper bounds, not provider completeness.
- **B6 P2 FIXED.** src/kric/maritime.py:335–341,624–640,651–653 validates 153 and SC001 before normalizing no-data. Original 153 with a real route and total 1 now raises KricServerError. tests/test_komsa.py:134–150 plus 14 flat/wrapped numeric 153 and six basic/detailed SC001 cases via PYTHONPATH=src:tests .venv/bin/python using respx.mock and test_komsa.reply. Checked absent and zero bodies, booleans, nested and alternate row fields. TAGO retains its separate _type path.
- **B10 P1 FIXED in both copies.** Common packages/py/kor-travel-common/src/kortravelcommon/db_restore_swap.py:279–330,728,1151–1176,1355–1363,1394,1491–1526. Only display and dry-run paths tolerate omitted history. Actual cleanup rechecks under locks. Rollback validates identities before persisting running state. Manager backend/src/kor_travel_docker_manager/services/backup_engine.py:555–573 checks writer intent and distinguishes RESTORE_UNRESOLVED. git show REV:path | sha256sum matched both restore modules at 8d52b8f7e94b70d244a11e9a7f77627c35f6646021705aded8cdc8d627a42d30 and backup modules at e9fecfc86c62b8c5eace746b4d2cdc3b4c090132b4fddb6cb4e339125341b036.
- Independent Python probes per engine used TemporaryDirectory, SwapTarget and a valid run filename. Truncated JSON, array, excessive nesting, invalid state, missing rollback parent, invalid database, FIFO, symlink and oversized file all produced RUN_MISSING on _latched, _drop_candidate, check_serving and destructive-mode gc_databases. All 36 checks per copy passed. Mocked catalog queries and made the drop primitive raise on any invocation. No DB operations. Partial listing remained available and valid rollback remained latched. Reviewed tests/test_db_restore_swap_pg.py:672–775 for interruption, stale rollback and locked rereads.

## Evidence

Fresh reruns 14:20:32–46 UTC, 500 passed. PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 PYTHONPATH=src .venv/bin/python -m pytest -p no:cacheprovider -o addopts= -m 'not live' -q --tb=no --disable-warnings with KRIC tests (417 passed, 13 deselected, 5 warnings), Common Python package tests/test_db_backup.py (62), Manager backend tests/test_backup_engine.py (21, interpreter ../../mgrwork/.venv/bin/python).

Supplied logs reviewed separately. kric20final.log 417 passed and 94.62% coverage. kric20live.log 4 passed and 2 skipped for missing service key. Authenticated KOMSA remains unverified. swap21.log 95 and swap21v.log 33 passed with PostgreSQL shutdown recorded. mtest21.log 25 passed. Logs lack embedded commit proof. No new live, PostgreSQL or deployment runs.
