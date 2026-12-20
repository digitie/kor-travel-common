# 2026-12-20-integration-272-post-fix-05 · 검토자 B

- 실행 01a293b7-ce6e-7271-ba01-1fbf7caf8ba9 · 기능·API·화면과 장애 복구
- 기록 파일 갱신 2026-12-20 23:20:27 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 · Independent original reviewer post-fix review 7B now review7.list vs review6.list (all 8 repos). Verify all 6A/6B open findings P1 P2 P3, with read errors, changed ordering and preservation, new Map commits. Include timestamps, commands, clean and immutable git hash evidence. Results review7b.md. Do not read other reviewer #7 files. Parent execution evidence swap21.log, swap21v.log, mtest21.log, mgkill21.log within minute. No repo changes. Please prioritize and report verdicts.
- 결과 원문 SHA-256 441f152962de17148bca76d833de84f127ad2099aff3897316d9c59699b81cb2

---

# 독립 기능·API·장애 재검토 7B
2026-12-20 23:16:42 KST 시작. Ubuntu-26.04 WSL2, /home/digitie/dev/wsl-builds/roll272, ext4 확인.

**판정** Common #272, Manager #732, Map #1691 변경 범위 통과. 6A·6B 공통 P1·P2와 6B Manager P3 해소. 신규 P0–P3 발견 없음. 이는 병합이나 릴리스 승인이 아니다.

## 격리·명령·관측값

PowerShell에서 wsl -d Ubuntu-26.04 -- bash로 지정 PATH를 적용했다. 두 이전 검토의 재현 조건과 지정한 부모 실행 로그만 대조했다. 다른 7차 보고서는 열지 않았다. 코드·테스트·아카이브는 고정 Git 객체에서 읽고 실험은 메모리에서 했다. 작업 트리는 청결 확인에만 사용했다. AGENTS.md 변경 없음. 저장소 수정, Git 변경, 서버 변경, 푸시, 병합·배포 없음. 유일한 작성 파일은 review7b.md다.

~~~sh
cd ~/dev/wsl-builds/roll272
export PATH=$HOME/.local/bin:$HOME/opt/node-v26.13.1-linux-x64/bin:$PATH
findmnt -n -o FSTYPE -T .
TZ=Asia/Seoul date
git --no-replace-objects -C "$r" rev-parse "$b^{commit}" "$h^{commit}" "$h^{tree}" "$o^{commit}" "$o^{tree}"
git -C "$r" merge-base --is-ancestor "$o" "$h"
git --no-replace-objects -C "$r" diff --check "$b" "$h"
git --no-replace-objects -C "$r" diff --check "$o" "$h"
git -C "$r" diff -U1 "$o" "$h" -- "$path"
git -C "$r" show "$h:$path" | cat -n
git --no-optional-locks -C "$r" -c core.fsmonitor=false status --porcelain=v1 -uall
~~~

각 행은 저장소, 공통 base b, 7차 head h와 tree, 6차 head o와 tree, 관측 HEAD, 상태 출력 행 수다. 두 목록과 모두 일치했다. 이전 head 조상 확인 8건, diff --check 16건 통과. 23:17:03 KST 첫 확인 후 아래 시각에 재확인했다.

~~~
Sun Dec 20 23:20:14 KST 2026
common 81267688af7143e84248f677bc82c71edf207236 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 ede053dda0c28b5ea77444fec493047b0532c4bb 48a3f918d400ad63222be2d9cb32495a429f7ebf e34adce328e9f5c2bb8859e27599339704c23b8f 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 0
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc 902f77c431f407398f32e29ef80f32aba46e5fb9 0
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 0
map b3368302adaed15f216844e751c3533daa203f11 24645478d4c4f3c57f8ea0cdb5be6f3a21bb60bf 72ec76f55f7a6bbcb9493f7a8e70db8e52740d30 bb7200da9a5f84897a4fd79e723c261f95e62d58 a63803d7db7320348eb20a1c108fd49b766e9005 24645478d4c4f3c57f8ea0cdb5be6f3a21bb60bf 0
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 6cfc04c4290495a89421236e131f28856c52a16f 999b2bf2a891e30f78553fc36856c8c4a568c02c d7c0408066463116853ddbdddf77f5ddab7b7aa4 af522a3a9323209e4eea74089940bbc00f38d500 6cfc04c4290495a89421236e131f28856c52a16f 0
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d 66c2096e139316dd7dcc17744fcc9b990b98fbc7 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d 66c2096e139316dd7dcc17744fcc9b990b98fbc7 a50ec4d632a28455a94cbfdd3090f03db0da43b7 0
transport 30913216c51840fc364e583e871ad46fc28faa98 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6 c9c68351625573cd346eabc4cf97b655d39c51bb 0
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd cf9c2af5ad470802a78a8747ddf3fc8d222b7073 0
~~~

## Common 6da7fff 통과

대상은 packages/py/kor-travel-common/src/kortravelcommon/db_restore_swap.py다. python3 -B에서 git show 바이트를 ast.parse해 실제 함수와 _Run을 추출했다. 디렉터리·파일·SQL·잠금·프로세스는 메모리 대역이다.

**P1 읽기 실패와 보존** 279–330,1353–1367,1393–1399,1491–1527. 일반 목록만 개별 오류 행을 건너뛴다. 변경·상태 확인은 전체 열거를 요구하며 삭제 직전 잠금 안에서 미해결 실행을 재확인한다. GC 적용은 대상 기록도 다시 읽어 최초 관측과 다르면 건너뛴다. 조회용 GC는 부분 결과가 가능하다.

- 12월 1일 완료한 부모, 이전 OID 1, 현재 OID 2, 12월 20일 기준 7일 보존으로 설정했다. running·failed_latched 각각에 명시 삭제와 적용 GC를 실행했다. 정상, 일회성 자식 EIO, 깨진 JSON, 디렉터리 열거 오류, FIFO, 크기 초과의 6조건을 교차했다. 명시 삭제는 첫 열거, GC는 잠금 안 두 번째 열거에 장애를 주입했다.
- 총 24건 모두 이전 OID 보존. 정상 4건은 False, 장애 20건은 RUN_MISSING이었다. 재조회 때마다 _latched에 같은 자식이 나타났다. 해소 상태로 전환한 별도 양성 대조군에서는 올바른 확인 문구로 삭제 대역까지 도달했다. 실제 DROP은 수행하지 않았다.
- tests/test_db_restore_swap_pg.py:671–739는 실제 자식 프로세스 중단과 자식 open 오류, 해소 전후 GC를 검증한다. 이 시험의 실행 증거는 아래 부모 로그와 구분한다.

**P2 롤백 순서** 344–361,1140–1186,1205–1212. 첫 교체 1→2 뒤 최신 서비스 OID 3에서 오래된 부모의 롤백을 요청했다. _locks 진입 시 SystemExit(137)을 주입해도 자식 기록·잠금이 남지 않았다. 정상 사전 거부 시 최초 기록부터 failed/NAME_TAKEN이며 OID 3은 그대로였다. 유효한 OID 2로 바꾼 대조군에서는 drain_recorded 진입 직전 이미 lock_session과 draining/running 기록이 있었다. 이 시점 중단 후 미해결 자식이 남아 보호됐다. 즉 이름·OID 확인 전의 잘못된 잠금만 제거하고 실제 정지 단계의 복구 근거는 보존한다.

## Manager 6cfc04c 통과

**P3 오류 구분** backend/src/kor_travel_docker_manager/services/backup_engine.py:555–573. 고정 resolve와 BackupEngineError를 추출했다. writer가 없고 DB 확인이 끝나지 않아 failed_latched인 경우 RESTORE_UNRESOLVED, 정지 의도에 있는 api 컨테이너가 exited인 경우 UNDRAIN_FAILED를 확인했다. 두 경우 모두 성공 반환이 없다. 6차 P1·P2 수정은 같은 공용본에 반영됐다.

kor-travel-common.backup.vendored.json의 원본 커밋이 7차 Common head와 같고 두 복사본은 원본 바이트, manifest 및 _common_backup/__init__.py의 SHA-256과 모두 일치한다.

- db_restore_swap.py 8d52b8f7e94b70d244a11e9a7f77627c35f6646021705aded8cdc8d627a42d30
- db_backup.py e9fecfc86c62b8c5eace746b4d2cdc3b4c090132b4fddb6cb4e339125341b036

## Map 2464547 통과

- 2464547, packages/kor-travel-map-api/src/kortravelmap/api/routers/admin_auth.py:355–376. mapci-env/bin/python -IB의 Python 3.11.15와 FastAPI 0.163.2에서 고정 응답 모델·라우트와 Common admin_checks.py 및 health.py를 조합했다. TestClient의 인증과 DB만 대체했다. 생성한 CheckResult가 저장된 OpenAPI와 동일했다. SELECT 결과 1과 0, 일반 예외, 시간 초과는 각각 200 ok·failed·failed·timeout이었다. 예외 원문 노출 없음. 미등록 ID 404, 거부 의존성 403 확인. 전체 앱 인증 시험은 아니다.
- 81ca9f2, 77047a2. node --input-type=module에서 고정 admin-nav.ts의 메뉴 구성과 vendor/kor-travel-ui-1.7.0.tgz 내부 실제 navigation·ops-navigation·admin-menu 함수를 실행했다. 표시 제목 상수는 대체했다. 운영 권한 없음 23개, calls만 24개, 전체 30개다. API 점검은 모두 있고 로그 링크는 전체에서만 보였다. 전체 href 집합은 ADMIN_NAV_GROUPS와 일치했다. 브라우저 레이아웃 시험은 미실행이다.
- Pinvi의 Map 소스 핀은 여전히 bb7200d다. 7차 Map admin·user·service OpenAPI와 Pinvi 스냅샷은 각각 바이트 동일하다. 최종 커밋 재고정은 별도 게이트다.

## 나머지 판정 및 한계

Geo #709, Weather #394, Pinvi #923, Transport #427, Concierge #348은 각각 6차와 동일한 head·tree로 통과 유지. Pinvi 만료 처리는 변경 없다. 7개 Draft의 병합 카탈로그 의존성 정책은 대기 유지. Common 임시 핀을 최종 원본과 대조하고 CI·라이브 E2E 및 배포 전 검증을 별도로 완료해야 한다. 정책 우회 없음.

23:16:42 KST에 진행 중이던 부모 실행을 23:17:03 이후 재확인했다. swap21.log 95 passed, swap21v.log 33 passed, mtest21.log 25 passed. mgkill21.log는 stop 실패 잠금, -9 직후 api 의도 보존 및 운영자 확인, 롤백 -9 후 확인 전 차단과 해소를 기록했다. 세 서버 시험 로그 모두 server stopped로 종료했다. 로그 자체에 고정 해시 귀속 증명은 없다. 실제 PostgreSQL·Docker·SIGKILL, 전체 빌드 및 실기기 E2E는 직접 실행하지 않았다.

~~~
93ff31354ba5925d6438a5119a06516c2f42c7c0cc67b282aae943888933de73  review6.list
6ea45a2d7cf3b8b42fdf4abfa4d334e753d0e5943c24535cf22469fad0316c2e  review7.list
0de664c577199d9bf758cc9839e8035b9201d4e9339b710db1773f4c536c102b  swap21.log
bc83c49ec42b5de749cf02b84310672498fd6aa1504e5ff647b5007db0eb49e8  swap21v.log
f089d879096bee8fa0f55574364f9106c0164ab4aef3407798b57fa9dd8cf3bd  mtest21.log
2cf9d031fd77063f9b21cb8c1f3b45f0708068c500fee779b54a0b3406603517  mgkill21.log
~~~
완료 2026-12-20 23:20:15 KST

### 동시 작업에 따른 HEAD 변동

23:17:03 첫 확인 시 8개 HEAD가 모두 7차 고정본과 같았다. 23:20:15 재확인 시 8개 모두 상태 출력 0행이지만 Pinvi만 HEAD가 a50ec4d632a28455a94cbfdd3090f03db0da43b7로 이동했다. review7.list와 고정 객체 자체의 일치 여부는 변하지 않았다. Pinvi 판정은 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d에 한정하며 새 HEAD의 변경은 검토 범위 밖이다. 동시 작업을 수정하거나 되돌리지 않았다.
최종 확인 2026-12-20 23:20:27 KST
