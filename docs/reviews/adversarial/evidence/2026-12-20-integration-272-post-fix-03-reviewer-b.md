# 2026-12-20-integration-272-post-fix-03 · 검토자 B

- 실행 01a293b7-ce6e-7271-ba01-1fbf7caf8ba9 · 기능·API·화면과 장애 복구
- 기록 파일 갱신 2026-12-20 23:04:05 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 요약 · 지정된 커밋의 변경과 기존 지적 및 회귀 가능성을 독립 검토하고 판정과 근거를 기록한다.
- 결과 원문 SHA-256 17f57b70a3d1d0d927862873bec8aaa95c3c759db6e247e21a10ff5a2d94792b

---

# 독립 적대적 재검토 5B
2026-12-20 23:01:30 KST 시작, 2026-12-20 23:04:05 KST 기록

Ubuntu-26.04 WSL2 /home/digitie/dev/wsl-builds/roll272, findmnt 결과 ext4, 지정 PATH. 4B에서 확인한 각 저장소 AGENTS.md 변경 없음. 다른 검토 보고서를 열지 않았다. review4.list와 review5.list의 고정 객체만 비교했다. 아래 순서는 저장소, base, 5차 head, 5차 tree, 4차 head, 4차 tree. 두 목록 모두 실제 commit·tree를 다시 읽어 대조했고 base는 동일하다. 두 구간 모두 git diff --check 성공.

~~~
common 81267688af7143e84248f677bc82c71edf207236 0a6cc2edf39caad492dcf96e1d3a59a1e16c8e14 3d1a922dff333a78f5a431929329fac51a3b5342 77955f0280a5f8d042164e6323259c94c934b927 85f158bcd2716f9afdbfa279b5a46d578ce78329
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
map b3368302adaed15f216844e751c3533daa203f11 bb7200da9a5f84897a4fd79e723c261f95e62d58 a63803d7db7320348eb20a1c108fd49b766e9005 4fae6b517f5cf46c4832852e2f57214d88a54bbf 1bd0b0729808a40fffef221c335ceec06a857384
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 cee4b5f0b7ee3eec239faaba466c66988a308557 1b47cc65fce71e0ddf201c74999eaade8ca4f01a f9c40beaa79fcd15dd1147bbd448bf26785513b4 fafa964e92d79c94353c2efcb7b3cd0ecf4d8fa1
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 0f51f645dec95219afbc5936d92044ad7e717da5 72a663b60ad0dc71bfb94a06176e8b193caa99df 94cbac8c779954bbae69236c71bbdf3f16f7256f 170e90c948e57ef1ec48a6f5fbe9ed9b30f8fc6c
transport 30913216c51840fc364e583e871ad46fc28faa98 c9c68351625573cd346eabc4cf97b655d39c51bb bb591f2da9abbdce57c4ee751bb80d74a11bbbc6 38b2ebad3931c177f33bebc5929d34d00ce15303 905b96fc812fd7e71ceffd5cf6d06a3e47c429ac
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 cf9c2af5ad470802a78a8747ddf3fc8d222b7073 13d0c9db90d14eae3f8e150131ddfd45a94fc4dd 0f7e5585c893f4cd2f1f7c1510733de93f7d4aa6 82a9b9746f68a1165183b21d464e6157fede38d3
~~~

## Common #272 복원 보류

P0 없음. **P1 미해결 롤백 도중 부모의 이전 DB를 삭제할 수 있다.** packages/py/kor-travel-common/src/kortravelcommon/db_restore_swap.py:309–311,1112–1141,1194–1204,1285–1302,1425–1462. 4차에도 삭제 경로가 있었고 5차 복구가 양쪽 OID를 요구하면서 충돌한다.

1. 정상 완료한 부모 P의 서비스 OID 2, 이전 DB OID 1(연결 닫힘). 수동 롤백 C를 시작하고 이름 변경 전 SIGKILL로 실행 잠금이 풀린다. C는 running이고 부모는 done이다.
2. 기한이 지난 P에 gc_databases(drop_databases=True)를 실행하거나 P의 이름을 정확히 확인해 drop_previous를 호출한다. 둘 다 자식의 미해결 상태를 검사하지 않는다. 단순 조회나 SIGKILL만으로 삭제되지는 않는다. Manager에 자동 GC가 예약됐다는 근거도 없다.
3. 이전 DB가 사라져 C의 RESOLVE는 RUN_STATE가 된다. 서비스 DB 자체는 남지만 이전 DB로의 복귀 수단이 사라지고 후속 복원도 차단된다.

고정 Python AST에서 _latched, gc_databases, drop_previous, _drop_by_oid, 이름 파생·확인 함수, _resolve_rollback을 실행했다. 기록, DB 카탈로그·명령, 잠금과 식별자 검사는 메모리 대역이다. 12월 1일 완료, 12월 20일 기준 보존 7일. _latched는 [c], GC는 prod__prev_20261201000000에 dropped=True, 별도 초기화한 명시 삭제도 True. 두 경우 모두 이후 RUN_STATE 재현. 실제 DB 작업 없음.

수정안은 두 삭제 경로에서 역할 잠금과 인스턴스 잠금 아래 실행 목록을 새로 읽고 미해결 자식이 참조하는 DB의 삭제를 거부하는 것이다. 전환 전 강제 종료 후 두 경로가 모두 거부되고 RESOLVE가 not_swapped로 끝나는 회귀 시험을 추가할 것. OID 검사는 유지한다.

### 4B 지적 재판정

- 수동 복귀 P2와 문서 P3 해소. 같은 파일 1105–1114,1124–1129,1291–1293은 failed/kept_restored의 수동 롤백을 허용하고 삭제를 차단한다. docs/architecture/backup-restore.md:190,195,202–205,229에서 자동 복귀 금지와 수동 대사를 명시했다.
- 139–146,257–275,977,1132에서 정지 전 의도를 기록한다. 파일 fsync, replace, .runs, 역할 디렉터리, root 순서로 동기화한다. 실패는 상위로 전달한다. tests/test_db_restore_swap_pg.py의 디렉터리 동기화 실패와 commit 응답 유실 시험을 확인했다.
- 1031–1034,1167–1168,1189–1219,1239–1267에서 불확실한 전환은 잠금을 유지한다. 복원 commit 직후 중단은 이전 OID를 대조해 보완한다. 롤백은 부모·양쪽 이름과 OID를 확인하고 전환 완료 때 rolled_back_by를 남긴다.

## Manager #732 복원 보류

기존 SIGKILL P1은 새 기록에서 해소. backend/src/kor_travel_docker_manager/services/backup_engine.py:342–386,555–571은 정지 전 누적 의도를 저장하고 새 CLI에서 writer_intent와 failed_writers를 함께 대조한다. 운영자 재개 확인 전 해소를 거부한다. 구버전 기록은 별도 확인 필요. 고정 ContainerWriterHooks를 추출해 Docker 응답을 대체했다. 처음부터 정지한 X 제외, A와 B의 저장이 각각 stop보다 앞섰다. B 정지 응답 유실 때 A만 start, B는 WRITER_STOP_UNCERTAIN. 저장 예외 시 inspect만 호출됐다.

공용 P1은 cli_db_restore.py:136–141 → services/backup_engine.py:576–580의 명시 삭제로 도달한다. 공용본과 services/_common_backup/db_restore_swap.py의 SHA-256은 8a4561bd0e184cbc29cd2141a872a2439830abc4f7f04d319cfdf1d016dbe7e1로 동일하다. 중복 집계하지 않는다.

## 나머지 소비자

- Transport #427 통과. backend/app/services/ev_collection.py:70–90,93–131 전체 수집도 유효한 최신 시각을 적용한다. 고정 stations와 보조 함수를 직접 실행하고 네트워크 입력만 합성했다. 12시 10분 상태 3, 12시 05분 상태 2, 무효 13월의 순열 6개와 최신 동시각 상태 2 충돌 포함 24개 모두 통과. 충돌 시 None, 가용 0. backend/tests/test_mobility.py:174–198의 전체·증분 조합도 확인했다.
- Pinvi #923 **P2 수정 대기**. packages/hooks/src/mobility.ts:35–63,139–154는 4차와 동일하다. 9분 50초 된 잔여 수가 10분 뒤에도 다음 조회까지 남는다. 만료 시 가림과 화면 복귀 재검사 필요. 새 작업자 결과는 미포함. useUserLocation.ts:70–75의 커밋 뒤 옵션 갱신과 칩 순서 등 E2E 변경은 별개다.
- Geo #709와 Weather #394는 동일 head·tree로 4B 통과 유지.
- Map #1691 통과. admin_auth.py:363 SELECT 1 비교 결과의 bool 명시만 변경.
- Concierge #348 통과. frontend/src/components/ApiTestPanel.tsx:127–147,167 점검 분리 뒤에도 관리자 조건, actor 키, POST와 취소 신호 유지.

## 기존 실행 증거와 한계

swap16.log 86 passed, swap16v.log 24 passed, mtest16.log 20 passed. mgkill17.log에 정지 실패 잠금, -9 직후 running과 api 의도 보존, 운영자 확인 및 롤백 재개 확인 전 차단 기록이 있다. 제공 로그에는 커밋 증명이 없어 독립 재실행 결과와 구분했다. 아래는 열람한 로그 SHA-256이다.

~~~
129f9c8492f967aace10d2593a7060f746ef89f90fbc801d74a7ff0bddee1e37  swap16.log
4c1446350f262882bb003881e90a919c7f0336c582cf9a7ebda0f6a9f71276b0  swap16v.log
d37d1368e679a7b3b8ed0802cd3acaf09a97c59fd02a56628f9bf5ec96df31b9  mtest16.log
2cf9d031fd77063f9b21cb8c1f3b45f0708068c500fee779b54a0b3406603517  mgkill17.log
~~~
기존 4B 화면·요구 범위의 변경분 검토다. 실전원 차단, PostgreSQL·Docker 장애 주입, 전체 테스트, 라이브 E2E와 새 화면 캡처는 수행하지 않았다. 7개 Draft 의존성 정책 대기 유지. 저장소·Git·서버 변경, 커밋·푸시·병합·배포 없음. 작성 파일은 review5b.md 하나다.
완료 2026-12-20 23:04:05 KST
