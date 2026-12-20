# 2026-12-20-integration-272-post-fix-05 · 검토자 A

- 실행 01a293b7-cdd3-74c2-ad62-3d99c9592ec1 · 운영 안전성·보존·권한
- 기록 파일 갱신 2026-12-20 23:20:41 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 · Independent original reviewer post-fix review 7A now review7.list vs review6.list (all 8 repos). Verify all 6A/6B open findings P1 P2 P3, with read errors, changed ordering and preservation, new Map commits. Include timestamps, commands, clean and immutable git hash evidence. Results review7a.md. Do not read other reviewer #7 files. Parent execution evidence swap21.log, swap21v.log, mtest21.log, mgkill21.log within minute. No repo changes. Please prioritize and report verdicts.
- 결과 원문 SHA-256 b613eadd5be6508bbeb82496b80108270b9dcd6b92da342e7383952c22a44363

---

# 독립 사후 검토 7A
시작 2026-12-20 23:16:42 KST, Ubuntu-26.04 WSL roll272 ext4
검증 2026-12-20 23:17:03 KST
repo, 공통 base, 6차 head·tree, 7차 head·tree, 증분 파일 수, 실제 HEAD, status 출력 행 수. OK는 고정 해시 검증과 두 diff --check 통과를 뜻한다.
~~~
common 81267688af7143e84248f677bc82c71edf207236 48a3f918d400ad63222be2d9cb32495a429f7ebf e34adce328e9f5c2bb8859e27599339704c23b8f 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 ede053dda0c28b5ea77444fec493047b0532c4bb 3 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 0 OK
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc 0 902f77c431f407398f32e29ef80f32aba46e5fb9 0 OK
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a 0 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 0 OK
map b3368302adaed15f216844e751c3533daa203f11 bb7200da9a5f84897a4fd79e723c261f95e62d58 a63803d7db7320348eb20a1c108fd49b766e9005 24645478d4c4f3c57f8ea0cdb5be6f3a21bb60bf 72ec76f55f7a6bbcb9493f7a8e70db8e52740d30 5 24645478d4c4f3c57f8ea0cdb5be6f3a21bb60bf 0 OK
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 d7c0408066463116853ddbdddf77f5ddab7b7aa4 af522a3a9323209e4eea74089940bbc00f38d500 6cfc04c4290495a89421236e131f28856c52a16f 999b2bf2a891e30f78553fc36856c8c4a568c02c 5 6cfc04c4290495a89421236e131f28856c52a16f 0 OK
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d 66c2096e139316dd7dcc17744fcc9b990b98fbc7 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d 66c2096e139316dd7dcc17744fcc9b990b98fbc7 0 76899cfe1a137a7f1cc007d8f94db6ae9b1f213d 0 OK
transport 30913216c51840fc364e583e871ad46fc28faa98 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6 0 c9c68351625573cd346eabc4cf97b655d39c51bb 0 OK
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd 0 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 0 OK
~~~

## 판정

6A·6B의 공통 P1과 P2, Manager P3는 이 고정본에서 해소됐다. 검토한 증분에서 새 P0–P3를 확인하지 못했다. 아래 통과는 독립 검토 범위에 한정한다. 병합·릴리스 승인은 별개다.

## Common #272 6da7fff — 통과

기준 packages/py/kor-travel-common/src/kortravelcommon/db_restore_swap.py.

**P1 기록 읽기 오류와 보존 해소.** 279–330의 _read_run과 _scan_runs는 정규 파일, 크기, 역할·DB, 실행 ID, 상태·종류와 rollback 부모 ID를 검사한다. 파일 열기·파싱 실패를 전파하고 디렉터리 열거 오류도 중단한다. 화면 목록과 비파괴 GC 보고는 부분 결과를 허용한다. 728–734의 신규 계획은 오류를 차단 사유로 올리고 1151,1359,1394,1491 이하의 롤백, 명시 삭제, 상태 확인, 파괴적 GC는 엄격히 읽는다. 삭제 직전 역할 및 DB 잠금 안에서 전체 미해결 실행을 다시 검사한다.

- 재현은 12월 1일 완료 부모, 닫힌 이전 DB OID 42, 12월 19일 자식, 12월 20일 기준 보존 7일로 구성했다. _read_run, _scan_runs, _latched, _drop_candidate, _drop_by_oid, drop_previous, gc_databases를 고정 AST에서 실행했다. GC 두 번째 자식 open과 명시 삭제 첫 번째 자식 open에 한 번만 EIO를 각각 주입했다.
- running과 failed_latched는 정상 읽기 시 양쪽 모두 False, EIO 시 RUN_MISSING이었다. DROP 호출은 모두 0회였다. 일반 failed로 종료한 대조군은 정상 읽기 시 경로별 1회 삭제, EIO 시 0회였다. 손상 JSON, FIFO 모드, 5000000바이트, 무효 상태도 모두 삭제 0회였다. 7조건 × 2경로 × 오류 설정 2가지에서 호출 수를 단언했다. 일부 손상 조건은 오류 주입 순번 전에 먼저 거부됐다.
- 디렉터리 iterdir 오류 및 자식 읽기 오류에서 _latched는 RUN_MISSING, 자식 읽기 오류에서 check_serving도 RUN_MISSING, list_runs는 읽히는 부모 1건을 반환했다. 시험은 파일이 열거됐으나 읽히지 않는 경우를 다룬다. 기록 자체의 외부 삭제를 탐지하는 시험은 아니다.

**P2 오래된 롤백 중단 해소.** 1153–1180,1206–1211. _Run.resume은 메모리에서만 실행을 준비한다. 잠금 진입, 이전 DB·서비스 DB·staging 조회, 잠금 소유자 조회에서 각각 SystemExit(137)을 주입하면 기록 쓰기 0회였다. 현재 OID 88과 과거 부모 42/77이 불일치하면 최초 저장부터 failed였다. 정상 대상은 잠금 소유자 PID 123 포함 running → writer_intent [api] 기록 → stop 순이었다. 각 단계 직후 중단도 재생했다. _Run.set 및 _write_run의 기존 파일·디렉터리 동기화 경로는 유지된다. 이전 버전에 이미 남은 잘못된 기록의 소급 복구는 검증하지 않았다.

**기존 복구 동작 유지.** 5A 사례를 재생해 restore_swap과 rollback 양쪽 모두 연결 닫힘, 카탈로그 조회 오류, OID 교체에서 failed_latched를 확인했다. ALTER 응답 유실 뒤 올바른 OID와 접속 허용 확인 시만 해소됐다. rollback 현재 OID 42는 rollback_completed와 부모 기록 갱신, 77은 not_swapped, 88은 RUN_STATE와 잠금 유지였다.

## Manager #732 6cfc04c — 통과

backend/src/kor_travel_docker_manager/services/_common_backup/ 두 파일은 kor-travel-common.backup.vendored.json의 common_commit과 7차 Common을 대조하고 바이트 및 SHA256이 모두 일치함을 확인했다.

- db_restore_swap.py 8d52b8f7e94b70d244a11e9a7f77627c35f6646021705aded8cdc8d627a42d30
- db_backup.py e9fecfc86c62b8c5eace746b4d2cdc3b4c090132b4fddb6cb4e339125341b036

6B P3 해소. services/backup_engine.py:555–571의 resolve를 실행했다. writer 없음 또는 api 실행 중이고 엔진이 failed_latched이면 RESTORE_UNRESOLVED, 기록된 api가 exited이면 UNDRAIN_FAILED였다. DB 미확인을 writer 재시작 실패로 오인하지 않는다. 공통 P1·P2의 수정은 동일 복사본에 적용된다.

## Map #1691 2464547 — 통과

- 81ca9f227e06ffd9c6b4619cbb00ec937b08bbf9 및 77047a276eeb27fefeab57846bd6cf936e29ab14에서 관리자 메뉴 전체 href 대조와 역할별 링크 수, API 점검 링크 검증을 확인했다. 메뉴 노출과 POST 권한은 별개다.
- 24645478d4c4f3c57f8ea0cdb5be6f3a21bb60bf의 packages/kor-travel-map-api/src/kortravelmap/api/routers/admin_auth.py:356–376은 명시적인 Pydantic 응답 모델을 선언하고 Common 반환 형식과 고정 database 점검을 유지한다. admin_roles.py:77 및 auth.py:266–303의 실제 역할 판정으로 POST /v1/admin/api-checks/database를 확인했다.
- Python 3.11.15와 3.13.14에서 각각 FastAPI TestClient 결과는 운영 모드 역할 헤더 없음·viewer·operator 모두 403, admin 200이었다. 두 환경 모두 생성한 CheckResult 전체와 200 응답이 고정 openapi.json과 일치했다. Common 역할 모듈과 Map 권한·경로·라우터 선언은 고정 객체에서 가져왔고 프록시 인증 이후의 역할 검사만 실행했다. DB 세션과 점검 결과는 대체했다. 실제 BFF 로그인 및 브라우저 메뉴는 직접 실행하지 않았다.

## 나머지 저장소와 게이트

| 저장소 | 판정 | 범위 |
|---|---|---|
| Geo #709 | 통과 유지 | 6차와 head·tree 동일 |
| Weather #394 | 통과 유지 | 동일, Pinvi 명세 대조 |
| Transport #427 | 통과 유지 | 동일, EV 수정 유지 |
| Concierge #348 | 통과 유지 | 동일 |
| Pinvi #923 | 통과 유지 | 동일, 6차 주차 만료 판정 유지 |

Pinvi는 기존 Map bb7200da9a5f84897a4fd79e723c261f95e62d58을 가리킨다. 7차 Map admin·service·user OpenAPI 및 golden 2개, Weather 전체 명세와 Pinvi 파일 6개는 바이트 단위로 동일했다. 최종 채택 커밋 핀은 별도 확인 대상이다. 7개 소비자의 병합 카탈로그 의존성 정책은 대기 유지한다. Manager의 임시 Common 핀은 main 조상 및 릴리스 고정 검증이 남는다. 게이트를 우회하지 않았다.

## 명령과 격리

PowerShell에서 wsl -d Ubuntu-26.04 -- bash로 실행했다. review6.list, review7.list, 6A·6B 처분과 지정 로그를 대조했다. 다른 7차 검토 보고서는 열람하지 않았다. 소스는 고정 Git 객체에서만 읽었다. HEAD 및 작업 트리 조회는 상태 증거용이다. o와 h는 각각 6차·7차 head다.

~~~sh
cd ~/dev/wsl-builds/roll272
export GIT_OPTIONAL_LOCKS=0 GIT_NO_REPLACE_OBJECTS=1 PATH=$HOME/.local/bin:$HOME/opt/node-v26.13.1-linux-x64/bin:$PATH
findmnt -n -o FSTYPE -T .
TZ=Asia/Seoul date
git show -s --format=%H "$b"
git show -s --format='%H %T' "$o"
git show -s --format='%H %T' "$h"
git show -s --format=%H HEAD
git --no-optional-locks status --porcelain=v1 -uall
git diff --check "$b" "$h"
git diff --check "$o" "$h"
git diff --name-only "$o" "$h"
git diff -U2 "$o" "$h" -- "$f"
git show "$h:$f" | nl -ba
git show "$h:$f" | sha256sum
~~~

git show 출력에 python3 -B -c로 AST를 추출해 위 고장 조건을 주입했다. 변경 Python 구문 검사 Common 2, Manager 4, Map 2개 통과. Map은 mapci-env/bin/python 및 mapci-313/bin/python의 -I -B 모드로 메모리에서 실행했다. DB, 잠금, 파일 입출력, Docker 등 외부 동작은 대역이다. 실제 PostgreSQL·SIGKILL·Docker·live E2E·전체 CI를 독립 실행하지 않았다.

## 상위 실행 로그

진행 중이던 로그를 완료 뒤 tail로 재확인했다. swap21.log 95 passed(27.21초), swap21v.log 33 passed(27.00초), mtest21.log 25 passed(0.58초). mgkill21.log는 중지 실패 잠금, -9 직후 running과 api 의도 보존, 운영자 확인 뒤 해소, rollback -9 뒤 확인 전 차단과 해소를 기록했다. 제공 로그의 실행 커밋은 독립 증명하지 않았다.
~~~
0de664c577199d9bf758cc9839e8035b9201d4e9339b710db1773f4c536c102b  swap21.log
bc83c49ec42b5de749cf02b84310672498fd6aa1504e5ff647b5007db0eb49e8  swap21v.log
f089d879096bee8fa0f55574364f9106c0164ab4aef3407798b57fa9dd8cf3bd  mtest21.log
2cf9d031fd77063f9b21cb8c1f3b45f0708068c500fee779b54a0b3406603517  mgkill21.log
~~~
종료 2026-12-20 23:20:33 KST
### 종료 시점 상태 재확인
초기에는 8개 전부 고정 HEAD와 일치하고 status 0행이었다. 종료 검사에서 Pinvi의 동시 변경을 감지했다. 아래는 재조회한 repo, HEAD, status 행 수다. 검토는 원래 고정 객체에만 적용된다. 저장소와 Git을 변경하지 않고 이 증거 파일만 작성했다.
~~~
Sun Dec 20 23:20:41 KST 2026
common 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 0
geo 902f77c431f407398f32e29ef80f32aba46e5fb9 0
weather f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 0
map 24645478d4c4f3c57f8ea0cdb5be6f3a21bb60bf 0
manager 6cfc04c4290495a89421236e131f28856c52a16f 0
pinvi a50ec4d632a28455a94cbfdd3090f03db0da43b7 0
transport c9c68351625573cd346eabc4cf97b655d39c51bb 0
concierge cf9c2af5ad470802a78a8747ddf3fc8d222b7073 0
~~~
