# 2026-12-20-integration-272-post-fix-03 · 검토자 A

- 실행 01a293b7-cdd3-74c2-ad62-3d99c9592ec1 · 운영 안전성·보존·권한
- 기록 파일 갱신 2026-12-20 23:03:53 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 요약 · 지정된 커밋의 변경과 기존 지적 및 회귀 가능성을 독립 검토하고 판정과 근거를 기록한다.
- 결과 원문 SHA-256 04f0a5209faaebeb346b117bfdf735ee05f4bf45fc5dbc528742c2abcf25bed1

---

# 독립 사후 검토 5A
2026-12-20 23:02:15 KST
Ubuntu-26.04 WSL ext4. 순서 repo, base, 4차 head, 5차 head, 5차 tree, 증분 파일 수. 양 목록의 base·head·tree 대조 및 base→5, 4→5 diff --check.
~~~
common 81267688af7143e84248f677bc82c71edf207236 77955f0280a5f8d042164e6323259c94c934b927 0a6cc2edf39caad492dcf96e1d3a59a1e16c8e14 3d1a922dff333a78f5a431929329fac51a3b5342 3 OK
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc 0 OK
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a 0 OK
map b3368302adaed15f216844e751c3533daa203f11 4fae6b517f5cf46c4832852e2f57214d88a54bbf bb7200da9a5f84897a4fd79e723c261f95e62d58 a63803d7db7320348eb20a1c108fd49b766e9005 1 OK
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 f9c40beaa79fcd15dd1147bbd448bf26785513b4 cee4b5f0b7ee3eec239faaba466c66988a308557 1b47cc65fce71e0ddf201c74999eaade8ca4f01a 7 OK
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 94cbac8c779954bbae69236c71bbdf3f16f7256f 0f51f645dec95219afbc5936d92044ad7e717da5 72a663b60ad0dc71bfb94a06176e8b193caa99df 6 OK
transport 30913216c51840fc364e583e871ad46fc28faa98 38b2ebad3931c177f33bebc5929d34d00ce15303 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6 2 OK
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 0f7e5585c893f4cd2f1f7c1510733de93f7d4aa6 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd 1 OK
~~~

## Common #272 — 4A P2 해소, 복원 보류

기준 packages/py/kor-travel-common/src/kortravelcommon/db_restore_swap.py. 같은 파일이 Manager의 backend/src/kor_travel_docker_manager/services/_common_backup/db_restore_swap.py에 포함된다. 양쪽 git show 결과 SHA256은 8a4561bd0e184cbc29cd2141a872a2439830abc4f7f04d319cfdf1d016dbe7e1로 같다.

**P1 · 교체 전 중단 후 DB 연결 허용에 실패해도 복구 잠금이 풀린다.** 980–983, 820–825, 1264–1282, 309–311. 이번 점검에서 확인한 기존 실패 경로다. 새 rollback 전용 분기에는 해당하지 않는다.

1. restore_swap에서 서비스 DB의 ALLOW_CONNECTIONS false가 커밋된 뒤 이름 전환 전에 SIGKILL을 가정한다. 기록은 running이고 원래 DB OID는 42다. writer가 없거나 운영자가 확인한 상태에서 RESOLVE한다.
2. 유지보수 DB의 OID 조회는 정상이고 재허용 ALTER만 적용 전 BackupError로 실패하도록 했다. 고정본 resolve_latched_run, _ensure_serving, _set_connections, _undrain, _latched를 메모리에서 실행했다. 실제 생성 SQL은 ALTER DATABASE :"n" ALLOW_CONNECTIONS true였다. 예외를 무시한 뒤 결과는 failed / not_swapped, 잠금 목록 []였다. 마지막 조회는 OID만 읽으므로 접속 허용을 증명하지 못한다.
3. 서비스 DB가 연결을 거부하는 동안 복구 완료로 처리되고 같은 실행을 다시 resolve할 수 없다. 별도 check_serving(1320–1335)은 장애를 감지한다. Manager services/backup_engine.py:567–571은 failed_latched만 오류로 처리하므로 cli_db_restore.py:131–135에서 종료 코드 0을 반환한다. CLI 부분은 정적 추적이다.
4. 복구 확정 전에 서비스 OID 및 datallowconn=true를 재조회하고 실패·불명 시 failed_latched 유지와 비정상 종료를 보장한다. 1024–1041의 일반 실패 처리도 같은 조건을 적용한다. ALTER 미적용 및 적용 후 응답 유실을 분리해 재시도 테스트한다.

**4A 처분과 내구성 확인**
- 1189–1220,1240–1267에서 잠금 안에 기록을 다시 읽고 부모, 양측 이름과 OID를 대조한다. 메모리 실험에서 previous=42, staging=77일 때 현재 42는 done / rollback_completed 및 부모 rolled_back_by 기록, 77은 failed / not_swapped, 88은 RUN_STATE 및 잠금 유지였다. 전환 직후 이전 OID 기록이 누락된 restore_swap은 기존 DB OID 대조 후 보완한다. 1106–1114,1291–1293에서 kept_restored는 수동 되돌림 허용, 이전본 삭제 거부를 확인했다.
- 257–276,349–356의 임시 파일 flush·fsync → replace → .runs → 역할 폴더 → root 순서와 POSIX _fsync_dir 오류 전파 확인. 동기화 실패 시 교체 기록을 지우지 않는다. 138–146,977,1132에서는 중지 전 intent 기록을 호출한다. tests/test_db_restore_swap_pg.py의 디렉터리 동기화 실패 및 rename 응답 유실 테스트를 읽었다. 실제 정전은 시험하지 않았다.

## Manager — 4A P1·P2 해소, 위 공통 P1로 복원 보류

services/backup_engine.py:342–386,555–571. 기록 기능 없는 엔진의 중지 거부, 실행 중인 대상만 누적 기록, 응답 불명 시 재조회 결과가 running이어도 잠금, 새 CLI에서 intent와 실패 목록의 합집합 대조를 확인했다. 고정본 drain_with_intent와 undrain에 두 writer a,b를 넣고 b의 stop 응답만 유실시켰다. 기록(a) → stop a → 기록(a,b) → stop b → start a 순서였고 재개 결과는 false, WRITER_STOP_UNCERTAIN:b, 실패 목록 b였다. 4A의 재개 성공 오판은 재현되지 않았다. 지연된 중지 처리 완료는 운영자가 확인해야 한다.

## Transport — 통과

backend/app/services/ev_collection.py:70–90,100–131. 전체 수집도 valid_stamp와 merge_status를 사용한다. 고정 stations와 summary를 포함한 메모리 재생에서 동일 ID 12시 상태 3 및 11시 상태 2를 양순서로 주면 모두 상태 3, 대기 0이었다. 12시 상태 2와 3 충돌은 양순서 모두 None, 대기 0이었다. 99시와 정상 12시는 정상 값만 남았다. 4A P2 해소. backend/tests/test_mobility.py의 전체·증분 매개변수 추가도 확인했다.

## 나머지 소비자

- Geo 통과. 4차와 base·head·tree 동일, 이전 판정 유지.
- Weather 통과. 4차와 base·head·tree 동일, 이전 판정 유지.
- Map 통과. packages/kor-travel-map-api/src/kortravelmap/api/routers/admin_auth.py:363의 SELECT 1 비교 결과 bool 변환만 변경됐다.
- Concierge 통과. frontend/src/components/ApiTestPanel.tsx:127–167의 DatabaseCheck 분리 후에도 actor·역할·고정 POST 대상과 렌더 연결이 유지된다.
- Pinvi 대기. packages/hooks/src/useUserLocation.ts:72의 커밋 후 옵션 반영과 테스트 관련 변경을 확인했다. 만료 작업은 진행 중이며 이 고정본으로 완료 판정하지 않는다.

## 격리와 검증 한계

4A 자신의 검토 범위에서 review4.list와 review5.list를 직접 비교했다. 타 검토 보고서는 열지 않았다. 8개 양쪽 객체 대조와 두 구간 diff --check 모두 일치·통과했다. 변경 Python 9개 AST 구문 통과. 함수 실험은 git show로 읽은 Python AST를 사용했고 DB·잠금·파일 저장·Docker·공급자 응답은 메모리 대역이었다. 실서비스 실행 증거와 구분한다.

제공 로그에서 swap16.log 86 passed, swap16v.log 24 passed, mtest16.log 20 passed 확인. mgkill17.log에서 응답 유실 failed_latched, -9 이후 running과 intent 보존, 운영자 확인 후 done, rollback -9 후 확인 전 차단 및 done 확인. 이 로그는 직접 재실행하거나 현재 해시에 귀속을 독립 입증한 결과가 아니다. 확인한 로그 SHA256은 아래와 같다.
~~~
129f9c8492f967aace10d2593a7060f746ef89f90fbc801d74a7ff0bddee1e37  swap16.log
4c1446350f262882bb003881e90a919c7f0336c582cf9a7ebda0f6a9f71276b0  swap16v.log
d37d1368e679a7b3b8ed0802cd3acaf09a97c59fd02a56628f9bf5ec96df31b9  mtest16.log
2cf9d031fd77063f9b21cb8c1f3b45f0708068c500fee779b54a0b3406603517  mgkill17.log
~~~
7개 소비자의 병합 카탈로그 의존성 정책 대기 유지. 우회·저장소 변경·Git 변경·서버 변경·외부 전송 없음. 실 DB·강제 종료·Docker·live E2E·전체 빌드 및 테스트는 직접 수행하지 않았다. 통과는 증분 검토 범위에 한정하며 병합·배포 승인이 아니다. 별도 P0·P2·P3 신규 발견 없음.
종료 2026-12-20 23:03:53 KST
