# 2026-12-20-integration-272-post-fix-04 · 검토자 A

- 실행 01a293b7-cdd3-74c2-ad62-3d99c9592ec1 · 운영 안전성·보존·권한
- 기록 파일 갱신 2026-12-20 23:12:47 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 요약 · 지정된 커밋의 변경과 기존 지적 및 회귀 가능성을 독립 검토하고 판정과 근거를 기록한다.
- 결과 원문 SHA-256 a1097a2eb68594955ac5b81d298de978c9af4d59e9e19b9b7c4877c76a287b5a

---

# 독립 사후 검토 6A
최초 관측 2026-12-20 23:09:22 KST
검증 2026-12-20 23:10:34 KST
Ubuntu-26.04 WSL roll272. 순서 repo, 공통 base, 5차 head·tree, 6차 head·tree, 증분 파일 수. 두 목록의 고정 객체를 검증했다.
~~~
common 81267688af7143e84248f677bc82c71edf207236 0a6cc2edf39caad492dcf96e1d3a59a1e16c8e14 3d1a922dff333a78f5a431929329fac51a3b5342 48a3f918d400ad63222be2d9cb32495a429f7ebf e34adce328e9f5c2bb8859e27599339704c23b8f 3 OK
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc 0 OK
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a 0 OK
map b3368302adaed15f216844e751c3533daa203f11 bb7200da9a5f84897a4fd79e723c261f95e62d58 a63803d7db7320348eb20a1c108fd49b766e9005 bb7200da9a5f84897a4fd79e723c261f95e62d58 a63803d7db7320348eb20a1c108fd49b766e9005 0 OK
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 cee4b5f0b7ee3eec239faaba466c66988a308557 1b47cc65fce71e0ddf201c74999eaade8ca4f01a d7c0408066463116853ddbdddf77f5ddab7b7aa4 af522a3a9323209e4eea74089940bbc00f38d500 3 OK
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 0f51f645dec95219afbc5936d92044ad7e717da5 72a663b60ad0dc71bfb94a06176e8b193caa99df 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d 66c2096e139316dd7dcc17744fcc9b990b98fbc7 34 OK
transport 30913216c51840fc364e583e871ad46fc28faa98 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6 0 OK
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd 0 OK
~~~

## Common #272 48a3f91 — 복원 보류

기준 packages/py/kor-travel-common/src/kortravelcommon/db_restore_swap.py. 아래 두 건은 Manager의 같은 파일에도 해당하며 각각 한 번만 집계한다.

### 5A P1 해소

819–843,1033–1052,1182–1194,1231–1239,1290–1308. 재허용 명령의 응답을 잃어도 최종 카탈로그의 서비스 OID와 datallowconn을 함께 확인한다. 교체 전 restore_swap과 전환 후 rollback의 resolve에서 ALTER 실패를 주입했다. 연결 닫힘, 카탈로그 조회 오류, OID 변경은 양쪽 모두 failed_latched였다. 응답 유실 후 기대 OID와 연결 허용이 확인되면 각각 failed/not_swapped, done/rollback_completed로 끝났다. 정상 rollback의 현재 OID 42(이전본)는 부모 rolled_back_by 갱신, 77(복원본)은 not_swapped, 미상 88은 RUN_STATE와 잠금 유지를 재확인했다. Manager services/backup_engine.py:567–571은 failed_latched를 오류로 올리므로 5A의 CLI 성공 경로가 차단된다.

### P1 · 5B 정상 기록 사례 해소, 자식 기록 읽기 오류 시 이전 DB 삭제 가능

279–305,309–311,1311–1339,1463–1498. 명시 삭제와 GC가 역할·인스턴스 잠금 안에서 미해결 자식을 확인한다. running과 failed_latched 모두 정상적으로 읽히면 두 경로 모두 False였다. 그러나 _read_run의 OSError가 RUN_MISSING으로 변환되고 list_runs가 이를 건너뛴다. 파일 하나의 일시 오류만으로도 잠금 판단에서 자식이 사라진다.

1. 12월 1일 완료한 부모, 12월 19일 이름 전환 전 중단된 running 롤백 자식, 12월 20일 기준 7일 보존, 닫힌 prod__prev_20261201000000 OID 42를 구성했다. 두 삭제 경로는 각각 초기화했다.
2. GC 첫 열거는 성공시키고 잠금 내 두 번째 자식 open에만 EIO를 주입했다. 명시 삭제에서는 올바른 확인 문구를 주고 첫 자식 open에만 EIO를 주입했다. 정상 대조군은 두 경로 모두 DROP 호출 0회였다. 오류 주입군은 각각 dropped=True와 DROP DATABASE 호출 1회였다. 바로 다음 _latched에는 양쪽 모두 해당 자식이 다시 나타났다. 실제 DB 삭제는 하지 않았다.
3. 삭제가 실행되면 1225–1230의 상대 DB OID 확인을 충족하지 못해 되돌림 수단과 정상 해소 경로를 잃는다. 명시적 삭제 또는 삭제 옵션을 켠 GC가 필요하며 자동 실행 여부는 입증하지 않았다.
4. 삭제와 새 교체·롤백 승인에는 오류를 전파하는 기록 열거를 사용한다. 디렉터리 열거 실패, 유효한 실행명에 대한 읽기·파싱 실패에는 변경을 거부하고 운영자에게 해당 기록 점검을 요구한다. 불완전한 목록 허용은 조회용에 국한한다. 일회성 EIO 후 재시도 시 미해결 자식이 계속 양쪽 삭제를 차단하는 회귀 시험을 권고한다.

### P2 · 오래된 롤백 요청이 검증 전에 중단되면 해소 불가

314–322,1134–1149,1182–1186,1225–1230,1275–1276. 이전 부모의 OID가 42/77이고 더 최근 복원이 88을 서비스 중일 때 오래된 부모의 수동 롤백을 요청한다. 정상 진행하면 사전 검사에서 failed로 종료한다. 그러나 running 기록 작성 직후 _locks 진입에서 프로세스 중단을 모사하면 단계 목록이 빈 자식이 남는다. 같은 고정본 resolve는 RUN_STATE, _latched는 [child]였다. 새 DB는 보호되지만 후속 복원도 막힌다. 역할·DB 잠금 아래 OID 선검증 후 실행을 영속화하거나, 중지 의도와 변경 단계가 전혀 없다는 증거가 있는 실행에 한해 감사 가능한 취소 경로를 둔다. 일반 OID 불일치 거부는 유지한다.

## Manager #732 d7c0408 — 동일 P1로 복원 보류

backend/src/kor_travel_docker_manager/services/_common_backup/db_restore_swap.py와 db_backup.py가 Common과 바이트 단위로 동일하다. kor-travel-common.backup.vendored.json의 원본 커밋, __init__.py의 고정값과 일치한다. 순서대로 SHA256은 f2cd27c39eeec68614c8d28b9fb7886f5626e5964d4e883c0a626d5c8661e9e3 및 e9fecfc86c62b8c5eace746b4d2cdc3b4fddb6cb4e339125341b036이다. cli_db_restore.py:136–141 → services/backup_engine.py:576–580 명시 삭제가 영향받는다. writer 의도 기록·새 CLI 재검사 코드는 5차와 같다. Common 수정 후 복사본과 검증 해시 갱신 및 main 조상 검증이 필요하다.

## Pinvi #923 76899cf — 만료 및 공급자 계약 검토 통과

- 5B P2 해소. packages/hooks/src/mobility.ts:23–58,84,101–112,200에서 행별 시각으로 수신·타이머·렌더 시 잔여 수를 가린다. apps/web/lib/mobility.ts:18 이하 focus/pageshow/visibilitychange와 apps/mobile/lib/mobility.ts:19–30 active 복귀를 검색과 상세에 연결했다. Node에서 9분 50초, 9분 45초, 잘못된 시각, null의 잔여 3을 넣었다. 결과는 [3,3,null,null], 정확히 10초 뒤 [null,3,null,null], 60초 정지 뒤 복귀 신호에서 모두 null이었다. 타이머 지연 10000ms와 구독 해제도 확인했다.
- 고정 Map·Weather 원본 git show 바이트와 Pinvi apps/api/tests/contract 복사본 6개를 직접 비교했다. Map 세 표면은 contracts/kor-travel-map-m05-pair-provenance-v1.json의 openapi_sha256, Weather는 _kor_travel_weather_snapshot.py의 SHA와 일치한다. repin_openapi.py는 실행하지 않았다.
~~~
admin d7485371aa07da398dce5807af1cc71d3c0ff447aad3919e31812aeb94fe470e
service 829a06b4e263bc9111907e130a4dd5fcab369f4bff4a56f814f470d0b677a73b
user 590d5b21306edc643de5c04dac347881f8ab19596ce27546fc59250df3c1f163
weather a75e4023d3dc595d996279c52ce647b9c5ccb12549a9c03b965a0242b4d7f29b
feature-alias-map-v1-golden dc0a659500549061a98a2390bf8e225a122ec1639cc99d7a18b18a2f1c4984bc
cache-target-source-v1-golden 4408ea19ab4853e91ff2c3e2d62920369f01f35e5b262955ab354909702b94a5
common 2
manager 2
pinvi 14
~~~

위 마지막 3개 숫자는 변경 Python AST 검사 파일 수다. apps/api/app/schemas/feature.py:97–132는 geometry_source를 선택 필드로 보존한다. packages/schemas/src/feature.ts:80–93의 클라이언트 모델에는 해당 필드가 없어 화면 전달까지 보장하지 않는다. 이번 검토에서 필수 사용처를 확인하지 못해 차단 사유로 분류하지 않았다. Weather 공개·상세는 같은 명세를 사용한다. clients/kor_travel_weather.py:562–615에서 alert_scope_unverified를 알려진 필드로 받되 기존 공개 투영에는 추가하지 않는다.

## 5차와 동일한 5개 저장소

| 저장소 | 판정 | 비교 근거 |
|---|---|---|
| Geo #709 | 검토 통과 유지 | head·tree 불변 |
| Weather #394 | 검토 통과 유지 | head·tree 불변, Pinvi 명세 일치 |
| Map #1691 | 검토 통과 유지 | head·tree 불변, Pinvi 명세·golden 일치 |
| Transport #427 | 검토 통과 유지 | head·tree 불변, EV 수정 유지 |
| Concierge #348 | 검토 통과 유지 | head·tree 불변 |

## 검증 명령과 한계

PowerShell에서 wsl -d Ubuntu-26.04 -- bash를 호출했다. 고정 Git 객체와 지정 목록·5차 처분·지정 로그만 검토했다. 타 6차 보고서는 열람하지 않았다. 아래는 반복한 명령의 형식이다. b는 공통 base, o와 h는 각각 5차와 6차 head다.

~~~sh
cd ~/dev/wsl-builds/roll272
export PATH=$HOME/.local/bin:$HOME/opt/node-v26.13.1-linux-x64/bin:$PATH
findmnt -n -o FSTYPE -T .  # ext4
TZ=Asia/Seoul date
git show -s --format=%H "$b"
git show -s --format='%H %T' "$o"
git show -s --format='%H %T' "$h"
git diff --check "$b" "$h"
git diff --check "$o" "$h"
git diff --name-only "$o" "$h"
git diff -U2 "$o" "$h" -- "$f"
git show "$h:$f" | nl -ba
git show "$h:$f" | sha256sum
~~~

두 diff --check 모두 8곳 통과. git show 출력을 python3 -B -c로 받아 AST에서 고정 함수 본문을 추출했다. 삭제 실험은 _read_run, list_runs, _latched, gc_databases, drop_previous, _drop_candidate, _drop_by_oid, 이름 파생과 연결 확인 코드를 실행했다. 파일·DB·잠금·확인 문구 검증 등 외부 의존은 메모리 대역이다. 복구 실험은 resolve_latched_run, _resolve_rollback, _ensure_serving, _serving_matches, _set_connections 및 _undrain을 실행했다. P2 중단은 실제 프로세스 종료 대신 SystemExit로 제어 흐름을 중단했다. Node v26.13.1의 node --input-type=module-typescript로 고정본 만료 함수와 가상 시계·타이머를 실행했다.

처음 진행 중이던 재실행 로그를 완료 후 다시 확인했다. tail과 sha256sum 결과 swap18.log 91 passed(27.14초), swap18v.log 29 passed(25.34초). mgkill18.log는 stop 실패 잠금과 운영자 확인, -9 직후 running 및 api 의도 보존, rollback -9 후 운영자 확인 전 차단과 해소를 기록한다. 세 로그 모두 server stopped로 끝났다. 제공 로그는 고정 해시에 대한 독립 실행 증명이 아니다.
~~~
9b942a8fb7b61e4f20d7999f39e75766d509644769a29b416674738b964645a1  swap18.log
69d72b414d6f78baa8b82574b876bf9de24be44966a6e503f10b7f54d00c5f49  swap18v.log
2cf9d031fd77063f9b21cb8c1f3b45f0708068c500fee779b54a0b3406603517  mgkill18.log
~~~
7개 소비자는 병합 카탈로그 의존성 정책 대기 유지. 우회 없음. P0·P3 추가 발견 없음. 실제 PostgreSQL·Docker·SIGKILL·기기·live E2E·전체 테스트는 직접 실행하지 않았다. 저장소·Git·서버 변경 및 푸시 없이 이 증거 파일만 작성했다. 통과는 검토 범위 한정이며 병합·릴리스 승인이 아니다.
종료 2026-12-20 23:12:47 KST
