# 2026-12-20-integration-272 · 검토자 A

- 실행 01a29376-d144-7ee1-98a9-d7e1be680396 · 운영 안전성·보존·권한
- 기록 파일 갱신 2026-12-20 21:43:22 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 요약 · 지정된 커밋의 변경과 기존 지적 및 회귀 가능성을 독립 검토하고 판정과 근거를 기록한다.
- 결과 원문 SHA-256 c45c58e9c2176a536377a1abbe03d7c1ef92d1594c06015ea64d006a89d68e2c

---

# 독립 적대적 검토 A

Ubuntu-26.04 WSL2, roll272, findmnt 결과 ext4. 각 origin/main이 해당 HEAD의 merge-base임을 확인했다. 아래 위치는 고정 HEAD 기준이고 공통 저장소는 #273을 포함한 통합본이다. GitHub에서 #31, #7, #25, #19 및 공통 #273을 읽고 로컬 소스와 시험을 기준으로 판정했다. 검토 범위는 보안, 개인정보, 자원 한도, 제공자 계약, 데이터 보존이다. 모든 지적은 미해결이며 P1은 수정 후 재검토가 필요하다. 실제 자격증명 유출이나 운영 데이터 삭제를 관측한 것은 아니다.

| 저장소 | origin/main → HEAD | 판정 | 지적 |
|---|---|---|---|
| python-datagokr-api | 4af63009e → 123f52b | BLOCK | A1 P1, A2 P2 |
| python-enckc-api | d1bf679a3 → b046ce0 | BLOCK | A3 P1, A4 P2 |
| python-krex-api | 452b034ad → 70d6258 | BLOCK | A5 P1, A6 P2 |
| python-kric-api | 9caef0f40 → b00f489 | BLOCK | A7 P1, A8 P2 |
| kor-travel-common | 81267688a → 017f1b7 | BLOCK | A9 P1 기존 위험, A10 P2, A11 P3 |

## python-datagokr-api

- **A1 P1 — 인증 오류가 키를 그대로 출력한다.** src/datagokr/services/parking_info.py:88-102, src/datagokr/exceptions.py:92-93. MockTransport로 HTTP 200, resultCode 30, resultMsg에 요청 URL을 돌려주자 realtime()의 ApiErrorResponse 문자열에 합성 키가 포함됐다. HTTP 오류 URL 정제는 이 경로를 거치지 않는다. gateway 코드도 원문을 문자열화한다. 코드 길이와 형식을 제한하고 알려진 코드와 고정 안내만 예외에 싣는다. tests/unit/test_parking_info.py:132-150에 URL 반사, 인코딩된 키, 비정상 코드에 대해 str, repr, args와 공개 속성 모두 검사한다.
- **A2 P2 — 공개 파일 검증 전에 전체 본문을 적재한다.** src/datagokr/services/file_data.py:255-290,401-425, src/datagokr/transport.py:91-111. 기존 전송기를 대형 CSV에도 사용한다. 행 수 검증과 스레드 분리는 압축 해제된 과대 응답의 메모리 사용을 제한하지 못한다. 메타데이터와 각 파일에 별도 바이트 상한을 설정하고 스트림을 제한된 임시 파일에 받아 전체 검증 후 순회한다. 길이 헤더 없는 초과 응답에서 첫 행을 내보내지 않고 연결을 닫는지 시험한다.

tests/unit/test_file_data_service.py 및 test_parking_info.py 38개 통과. tests/integration/test_live_file_data.py의 test_live_public_csv 실서버 5개 통과. 주차 API 실서버 3개는 키 미설정으로 건너뜀. datagokr.contract의 선행 기록은 주차 403, odcloud 401로 성공 계약을 입증하지 않는다.

## python-enckc-api

- **A3 P1 — 광역시와 다른 도의 동명 시를 혼동한다.** src/enckc/references.py:31,45,108-127,258-274. 합성 항목 가상박물관과 설명 ‘경기도 광주시 소재’를 from_csv로 읽은 뒤 region='광주광역시'로 조회해도 EID가 반환됐다. 두 광주가 같은 토큰이 되고 지역 단서의 집합 포함 여부만 본다. 시도와 시군구의 계층을 유지하고 명시한 시도는 시도 위치에서만 비교한다. tests/test_references.py:98-113에 경기 광주시와 광주광역시 양방향 거부, 정확한 시도·시군구 일치, 모호한 약칭 사례를 추가한다.
- **A4 P2 — 배포본 해시 검사 이전에 메모리가 소진될 수 있다.** src/enckc/_reference_csv.py:69-89,95-102. 첫 파일을 보관한 채 두 번째 전체 응답을 받고, 경로 입력도 read_bytes와 전체 디코딩, StringIO를 거친다. 고정 배포본의 바이트 길이와 해시를 함께 명시하고 해제된 청크 누계가 초과하면 즉시 중단한다. 경로는 파일 크기를 제한하고 스트리밍 디코딩한다. tests/test_reference_csv.py에 초과 스트림과 해시 불일치 회귀를 추가한다.

tests/test_reference*.py 26개 통과에 실서버 원본 73,587 / 71,418행 및 대표 장소 검증 포함. AKS 상세 1개는 키가 없어 건너뜀. enc.contract에 별도 선행 실측 불국사 200, 경복궁 204가 있다. 공개 다운로드는 AKS 인증 세션과 분리하고 EID URL을 제한한다.

## python-krex-api

- **A5 P1 — 주입한 세션의 인증 정보가 공개 포털 요청에 합쳐진다.** src/krex/_http.py:168-189,236-245,271-275, src/krex/_httpx.py:26-30. 합성 BasicAuth와 기본 serviceKey 쿼리를 가진 AsyncClient를 주입하자 MockTransport에서 첫 www.data.go.kr 요청에 Authorization과 serviceKey 모두 관찰됐다. 생성자 키만 설정한 기본 세션에서는 이 문제가 재현되지 않는다. tests/test_drowsy_shelters.py:19-41은 세션 기본값이 비어 있다. 공개 요청은 인증·기본 쿼리·쿠키를 상속하지 않는 전송 경로로 격리하고 TPS 예산을 유지한다. 두 단계와 리디렉션에 대해 자격증명 부재를 검사한다.
- **A6 P2 — 10,000행 제한이 전송 한도가 아니다.** src/krex/_http.py:174-189,242-245,367-392. 표 정의가 소량이어도 실제 응답은 무제한으로 버퍼링하고 JSON 변환과 진단용 복제를 한 뒤 건수를 확인한다. 두 단계 모두 해제된 바이트를 제한하고 형식·건수 검사 뒤에만 제한된 진단 요약을 생성한다. 초과 본문과 깊은 중첩은 라이브러리 예외로 종료하는 시험을 추가한다.

tests/test_drowsy_shelters.py 단위 15개, KEX_LIVE=1 실서버 1개 통과. 방향별 행 보존과 표 이름·총수 대조를 확인했다.

## python-kric-api

- **A7 P1 — 예보의 선택적 식별자에서 선행 0 손실을 감지하지 못한다.** src/kric/maritime.py:642-652,716-730. 필수 필드와 _cd 접미사만 문자열을 강제한다. 합성 예보에서 숫자 uhcd=3, mhcd=1을 넣자 operating_route_code가 문자열 '3'으로 반환됐다. '03'을 복구할 근거가 없어 상태·일정과 잘못 연결될 수 있다. 예보별 식별자 목록에 jbcd, mhcd, uhcd, chjc 등을 명시하고 null 외 숫자는 정규화 전에 거부한다. tests/test_komsa.py:93-127에 정상 선행 0과 숫자 거부를 함께 검증한다.
- **A8 P2 — 비어 있지 않은 페이지의 모순된 건수를 허용한다.** src/kric/maritime.py:242-249,273-276,482-502,618-639. SC000, totalCount=0, dataList 한 행으로 예보 변환과 추출을 호출하면 한 행을 반환했다. tests/test_komsa.py:130-163은 반대 방향만 검사한다. 제공된 총수는 음수·비정수·반환 행 미만을 거부하고 요청 페이지 크기도 검사한다. 총수가 생략 가능한 계약은 별도로 유지한다.

tests/test_komsa.py 17개 통과. 리디렉션 거부, 10 MiB 검사, 오류 원문 제거를 확인했다. 실서버 NOT_RUN(현재 셸 서비스키 없음). sea.contract의 이전 54fdd63 실측은 항로·상태·일정 성공, 제원·두 예보 403이다. b00f489의 실서버 성공으로 집계하지 않았다.

## kor-travel-common

아래 백업 파일은 packages/py/kor-travel-common/src/kortravelcommon/db_backup.py다.

- **A9 P1 — 검증 불가능한 링크 manifest가 정상 백업의 보존 자리를 차지한다.** db_backup.py:1073-1083,1105-1113,1470-1478,1595,1626-1648. 기존 읽기 경로에 남은 위험으로 #273의 예외 보강만으로 해결되지 않는다. 임시 디렉터리에서 tests/test_db_backup.py:145-161의 두 artifact를 만들고 최신 manifest만 동일 바이트의 별도 임시 파일을 가리키는 심볼릭 링크로 대체했다. 목록은 둘 다 available, 최신 verify_backup.ok는 False였다. keep_count=1, verified 기본값, dry_run=True에서 이전 백업이 delete에 들어갔다. 실제 삭제는 실행하지 않았다. 최신 검증본 ID를 제공하면 해당 보호가 작동한다. 디렉터리 기준으로 링크를 따르지 않고 열어 일반 파일임을 확인하고 비정상 항목은 unreadable로 분리한다. 검증된 보존본이 하나도 없을 때 마지막 복구 가능본을 지우지 않는 방어도 추가한다. 동일 조건에서 이전본 유지와 최신본 격리를 시험한다.
- **A10 P2 — 손상된 manifest 읽기에 크기·파일 종류 제한이 없다.** db_backup.py:1077-1082,1111-1118,1626. read_bytes가 파싱보다 앞서므로 FIFO는 대기하고 대용량 파일은 메모리를 소진할 수 있다. 역할 잠금 중 정리와 새 백업도 지연된다. A9와 함께 비차단 열기, fstat, 디렉터리 덤프 파일 목록을 수용하는 명시적 상한과 상한+1 읽기를 적용한다. tests/test_db_backup.py:834-878의 중첩 JSON 외에 FIFO와 한도 초과 파일도 시간 제한 안에 unreadable인지 검사한다.
- **A11 P3 — 경과시간이 시스템 시계 역행에 영향을 받는다.** db_backup.py:772,1377,1395. duration_ms에 새 음수 거부 규칙이 적용됐지만 작성자는 UTC 시각 차이를 쓴다. 덤프 도중 시계가 시작 전으로 보정되면 자기 검증에서 정상 덤프 공개까지 실패한다. 생성 시각은 UTC로 유지하고 소요 시간만 monotonic_ns 차이로 계산한다. 가짜 시계 역행 시험을 추가한다.

tests/test_db_backup.py 53개 통과. 권한 재설정과 실패 정리, 모호한 TOC 공백 제외, 비정상 duration과 중첩 manifest 시험을 확인했다. packages/ui/src/map-basemap.tsx:33-55,66-90은 레이어 자체 키 검사, 고정 공지 URL과 noreferrer, 장애 종류·기간만 전달한다. packages/ui/test/map-basemap.test.tsx:18-55의 닫기·재시도·복구·제어 모드와 packages/ui/src/admin-roles-issue-report.ts:32-49의 제어문자 거부 및 관련 시험을 정적으로 검토했다. 지도와 보고기 변경에서 추가 차단 사유는 발견하지 않았다. UI 실행·실제 PostgreSQL 복원·배포는 NOT_RUN(읽기 전용 범위에서 소스 검토와 임시 파일 시험에 한정).

## 검증 범위

각 저장소의 기존 .venv를 사용하고 bytecode 및 pytest cache 쓰기를 껐다. 합성 입력은 실패 경로의 회귀 확인용이며 실서버 성공으로 세지 않았다. 저장소 소스·시험 변경, 커밋, 푸시, 외부 게시, 병합, 릴리스는 없다.

---

## 1차 재확인 · SHA-256 85ba9536195b28e5cdfbc092d27402d987939b23bb9720872dfc32b1c76ade4d

# 독립 검토 A 재확인

2026-12-20 14:12:25 UTC 시작. PowerShell → wsl -d Ubuntu-26.04 -- bash, ~/dev/wsl-builds/roll272. 원 검토 review-a.md A1–A11 기준. 판정은 아래 동결본과 검토 범위에 한한다. **전체 BLOCK**. A1–A7, A9–A11 FIXED, A8 원 재현은 수정됐으나 인접 경로 P2 OPEN. 별도 A12 P1 OPEN.

## 동결본 및 청결성

14:12:34 UTC 최초 7개 HEAD·tree 확인, git status --porcelain=v1 -uall 모두 0행. 아래는 종료 시점 재검사다. review6.list는 3·4열, heads.list는 2열과 대조했다. 순서는 저장소, HEAD, tree, 상태 행 수, 대조 결과다.

```
2026-12-20T14:15:12Z
ext4
93ff31354ba5925d6438a5119a06516c2f42c7c0cc67b282aae943888933de73  review6.list
509165f5ef50ff571d1330489b7e1dcdc62a1398bf68c9c746c3d6402751dc53  heads.list
common 48a3f918d400ad63222be2d9cb32495a429f7ebf e34adce328e9f5c2bb8859e27599339704c23b8f 2 MATCH
manager d7c0408066463116853ddbdddf77f5ddab7b7aa4 af522a3a9323209e4eea74089940bbc00f38d500 0 MATCH
python-datagokr-api 15663cd1d3db64ddd52d0ba6776b4aeeb72a127e 47ba76094ed5d80d8a8abb25023c15f5d7f136e9 0 MATCH
python-enckc-api 2fb889f0048ee1179babeb8cc8b12b463e0b042b 11f6ebfbb0e43fde0dd7cccd052043290ed051e4 0 MATCH
python-krex-api 9ef46801ecff3009082bbddf4037130820a1ab94 0644b5771feadb318246270f5c682ef8cf991028 0 MATCH
python-kric-api ed4279ec903b6f7a0b52f5a36137e5b62e2ec327 0da2dfed9c825d6d3504d9316d966a1ff666d7ca 0 MATCH
maplibre-vworld-react 579d692dc94140829d1c025744f3418cb25284e6 003aacf828c1a0ff2f5a2e516bd0cabda137cdc9 0 MATCH
```

## 판정과 재현 근거

- **python-datagokr-api PASS**. A1 P1 FIXED. src/datagokr/services/parking_info.py:92-104,137-163은 허용 코드 또는 UNKNOWN과 고정 오류만 반환한다. tests/unit/test_parking_info.py:185의 본문·게이트웨이 반사 검사 통과. A2 P2 FIXED. services/file_data.py:29-39,268-320 및 transport.py:102-118은 메타데이터 256 KiB, CSV별 1–48 MiB, 임시 파일, 재시도 초기화 및 종료를 적용한다. test_file_data_service.py:212-310 초과·취소·조기 종료 통과. 사용자 정의 get 전송기는 반환 후 크기 검사만 가능하다.
- **python-enckc-api PASS**. A3 P1 FIXED. src/enckc/references.py:114-148,289-306 시도 위치를 고정하고 경기 광주시와 광주광역시를 양방향 구분한다. tests/test_references.py:121-145 모호한 약칭도 거부한다. A4 P2 FIXED. src/enckc/_reference_csv.py:67-104,111-141 배포본별 길이와 SHA-256을 청크별 검사하고 로컬 파일 16 MiB 제한과 순차 해독을 적용했다. tests/test_reference_csv.py:82-123 초과·단축·해시 오류와 닫기 통과. A2/A4 모두 HTTPX 해제 후 청크 누계 상한이며 단일 압축 청크의 순간 메모리까지 보장하지 않는다.
- **python-krex-api PASS**. A5 P1 FIXED. src/krex/_http.py:217-235,269-278 독립 Request, auth=None, redirect·이벤트 훅 차단. tests/test_drowsy_shelters.py:22-55의 두 단계에서 기본 쿼리·BasicAuth·쿠키·키 미전송 및 토큰 2회 확인. A6 P2 FIXED. _http.py:43,236-251,409-439 압축 거부, 512 KiB/10 MiB 원문 제한, 중첩 파싱 오류 변환, 건수만 진단. 같은 시험 :160 이후 한도·닫기 통과.
- **python-kric-api CONDITIONAL**. A7 P1 FIXED. src/kric/maritime.py:670-677,745-748 선택 코드 10종의 숫자 변환 차단. tests/test_komsa.py:183-224 기본·상세의 '003'/None/3 및 총수 검사 통과. **A8 P2 PARTIAL**. :652-667은 원래 0건+1행을 거부하나 페이지 위치를 받지 않는다. 추가 respx 가상 응답으로 get_coastal_ferry_routes(num_of_rows=1)에서 (코드,총수,페이지)=(200,0,1)은 KricServerError, (200,1,2)는 1행, (153,1,1)은 0행이었다. 세 경우 모두 정상 형식 항로 1행을 넣었다. :335-336,468-469가 153 본문을 검사 전에 지워 데이터 누락을 숨긴다. 153도 SC001처럼 모순을 거부하고 고정 페이지 계약에서는 offset+행 수를 총수와 비교한다.
- **Common 및 Manager BLOCK**. A9 P1 FIXED. Common packages/py/kor-travel-common/src/kortravelcommon/db_backup.py:1076-1119,1690-1696 링크를 거부하고 잠금 안에서 현재 보존본 quick 검증이 전부 실패하면 삭제하지 않는다. A10 P2 FIXED. :101,1076-1103,1434-1441,1485 manifest와 SHA256SUMS 모두 POSIX 비차단·일반 파일·32 MiB 제한. A11 P3 FIXED. :1343,1413 monotonic_ns 사용. tests/test_db_backup.py:1416-1483 링크·FIFO·초과·손상·기존 검증 ID·시계 회귀 통과.
- **A12 P1 OPEN — 손상된 실행 기록이 미완료 롤백 보호를 해제한다.** 같은 경로 db_restore_swap.py:278-311,1325-1337,1492-1498 및 Manager backend/src/kor_travel_docker_manager/services/_common_backup/db_restore_swap.py 동일 행. list_runs가 읽기 실패를 생략하므로 _latched와 _drop_candidate가 위험을 보지 못한다. 임시 SwapTarget에서 부모 ID를 가리키는 running rollback JSON을 쓴 뒤 _closed=True, _drop_by_oid=False 모의 함수로 _drop_candidate(previous)를 호출했다. 정상 기록은 latch 1개·삭제 함수 0회, 같은 파일을 여는 중괄호 하나로 바꾸자 latch 0개·삭제 함수 1회였다. 실제 DB 호출·삭제 없음. 중단 후 닫힌 이전 DB가 남은 상태에서 기록까지 손상되면 수동 삭제나 보존 기간 경과 GC가 복구본을 잃을 수 있다. 변경 작업은 읽을 수 없는 유효 ID 기록이 하나라도 있으면 차단하고 운영자 확인을 요구한다. 실행 기록에도 비차단·크기 제한을 적용하고 손상·링크·FIFO 자식의 GC와 수동 삭제 회귀를 추가한다.

## 실행 증거

git rev-parse HEAD HEAD^{tree}, git status --porcelain=v1 -uall, git diff, sha256sum 사용. Common은 시험 직후 14:14:08까지 clean, 이후 동시 변경 2행으로 종료 시 clean 판정 제외. 동결 SHA에만 적용한다.

- 각 .venv/bin/python -B -m pytest -o addopts= -p no:cacheprovider -q --tb=no -m 'not live and not integration' 실행. datagokr tests/unit/test_{adversarial_fixes,file_data_service,parking_info}.py 79, enckc tests/test_reference*.py 33, krex tests/test_drowsy_shelters.py 36, kric tests/test_komsa.py 58, Common tests/test_db_backup.py 62 통과.
- PYTHONPATH=$PWD/manager/backend/src mgrpin/.venv/bin/python -B -m pytest -o addopts= -p no:cacheprovider -q --tb=no manager/backend/tests/test_backup_engine.py 20 통과. 두 엔진 sha256sum 및 vendored.json 일치. backup_engine.py:555-571 재개 확인, :600-607 GC 위임, Common :832-840 OID·datallowconn 확인. 기존 swap18.log 91, swap18v.log 29 통과, mgkill18.log 강제 종료 뒤 운영자 확인 전 차단 기록은 별도 증거이며 직접 재실행하지 않았다.
- maplibre-vworld-react/packages/vworld-map-web에서 단독 실행은 HTMLElement 미정의, 지정된 node --import ./test/support/register.mjs --test test/{basemapStatus,vworldTileRequest,errorFallback}.test.mjs 37 통과(기존 빌드). basemapMonitor.ts:128 disposed와 Common map-basemap.tsx:67-92 폐기 상태 처리 호환. 총 325 통과. 외부 호출·배포 없음.

---

## 추가 검증 · SHA-256 a1a9458b481a2cf7ade316aa5c9140fcb8968a5cbf64aebb94b0bf31035b8400

# 독립 검토 A 최종 판정 PASS
14:20:16 UTC 시작. WSL Ubuntu-26.04 roll272. 세 저장소 최초 clean. 아래 종료 HEAD tree status 행 수 및 동결 기준.
2026-12-20T14:22:13Z
ext4
6ea45a2d7cf3b8b42fdf4abfa4d334e753d0e5943c24535cf22469fad0316c2e  review7.list
common 81267688af7143e84248f677bc82c71edf207236 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 ede053dda0c28b5ea77444fec493047b0532c4bb
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 6cfc04c4290495a89421236e131f28856c52a16f 999b2bf2a891e30f78553fc36856c8c4a568c02c
common 6da7fffd2db95f3f25e9a9ada46aa1deea885c61 ede053dda0c28b5ea77444fec493047b0532c4bb 19
manager 6cfc04c4290495a89421236e131f28856c52a16f 999b2bf2a891e30f78553fc36856c8c4a568c02c 0
python-kric-api dc5daf57a0d25a7c257589044db0afbe9bafeab4 cfa516411cac51cbc42180fe044bcce998a5b8be 0
ad37f00a0066803ce54f59e5c3cdb100a6b7e1e5
e9fecfc86c62b8c5eace746b4d2cdc3b4c090132b4fddb6cb4e339125341b036  common/packages/py/kor-travel-common/src/kortravelcommon/db_backup.py
8d52b8f7e94b70d244a11e9a7f77627c35f6646021705aded8cdc8d627a42d30  common/packages/py/kor-travel-common/src/kortravelcommon/db_restore_swap.py
e9fecfc86c62b8c5eace746b4d2cdc3b4c090132b4fddb6cb4e339125341b036  manager/backend/src/kor_travel_docker_manager/services/_common_backup/db_backup.py
8d52b8f7e94b70d244a11e9a7f77627c35f6646021705aded8cdc8d627a42d30  manager/backend/src/kor_travel_docker_manager/services/_common_backup/db_restore_swap.py

- KRIC #20 A8 FIXED, B6 관련 페이지·자료 없음 동작 독립 PASS. git diff ad37f00 dc5daf5 -- src tests. src/kric/maritime.py:197-200,249,276,335-341,624-681 및 tests/test_komsa.py:132-152,230-250. respx 한 행·요청 크기 1에서 (코드,총수,페이지) (153,1,1),(200,1,2),(200,0,1) 모두 KricServerError, (200,2,2) 정상 한 행. response 래퍼 유무 양쪽과 스케줄 초과 거부 확인. SC001도 모순 검사.
- Common 및 Manager A12 P1 FIXED. git diff 48a3f91 HEAD 및 Manager git diff d7c0408 HEAD. db_restore_swap.py:279-330,728,1151-1178,1359,1394,1491. 임시 SwapTarget에서 잘린 JSON·FIFO·링크·4MiB 초과·부모 ID 누락 각각 부분 목록만 허용, check_serving·실제 정리 경로·_drop_candidate 모두 RUN_MISSING. _drop_by_oid 모의 호출 0회, running 및 failed_latched도 0회, done 대조군 1회. 실제 DB 변경 없음. Manager 사본 해시 일치, backup_engine.py:555-571 재개 오류 구분 확인.

PYTEST_ADDOPTS="-p no:cacheprovider --tb=no -q" 각 .venv/bin/python -B -m pytest -o addopts= 실행. KRIC -m "not live" 417 통과 13 제외 경고 5, Common tests/test_db_backup.py 62, Manager PYTHONPATH=manager/backend/src mgrpin/.venv/bin/python 사용 manager/backend/tests/test_{backup_engine,db_restore_cli}.py 25 통과. 합계 504. 제공 로그 별도 kric20final 417, kric20live 4 통과 키 미설정 2 건너뜀, swap21 95, swap21v 33, mtest21 25 통과. 인증 실측·PG 직접 재실행 없음.
e8d22d2ef256d5122f68950cd4d03145eb3a07233c9b1cec81d69fb42187da7f  kric20final.log
35b80e2a04771afe35ba22e011895b6f24c7b17daa03ac6b07d47f2467f492df  kric20live.log
0de664c577199d9bf758cc9839e8035b9201d4e9339b710db1773f4c536c102b  swap21.log
bc83c49ec42b5de749cf02b84310672498fd6aa1504e5ff647b5007db0eb49e8  swap21v.log
f089d879096bee8fa0f55574364f9106c0164ab4aef3407798b57fa9dd8cf3bd  mtest21.log
Common 종료 시 동시 변경 19행. git diff --quiet 6da7fff 비교 엔진 두 파일 종료 코드 0 (0 동일). 판정은 동결 SHA 한정.
