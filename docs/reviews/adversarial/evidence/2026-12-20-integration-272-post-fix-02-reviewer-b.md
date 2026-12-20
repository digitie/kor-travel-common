# 2026-12-20-integration-272-post-fix-02 · 검토자 B

- 실행 01a293b7-ce6e-7271-ba01-1fbf7caf8ba9 · 기능·API·화면과 장애 복구
- 기록 파일 갱신 2026-12-20 22:55:44 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 요약 · 지정된 커밋의 변경과 기존 지적 및 회귀 가능성을 독립 검토하고 판정과 근거를 기록한다.
- 결과 원문 SHA-256 0269a631794501b0585230ebc839049e76053ff544e34b5d47bd68d13df11da4

---

# 독립 적대적 재검토 4B
2026-12-20 22:55:12 KST

Ubuntu-26.04 WSL2 ~/dev/wsl-builds/roll272. findmnt 결과 ext4. 지정 PATH, Node v26.13.1. 대상별 AGENTS.md 관련 지침, scope.json, 지정된 review3a.md와 review3b.md의 이전 지적만 참조했다. 동시 검토 보고서는 열지 않았다. 로컬 객체로 한정해 PR 최신 상태나 다른 작업 트리의 변경은 판정에 넣지 않았다. 아래는 git rev-parse로 다시 읽은 base commit, head commit, head tree다. review4.list와 세 값 모두 일치하고 8개 git diff --check 성공.

~~~
common 81267688af7143e84248f677bc82c71edf207236 77955f0280a5f8d042164e6323259c94c934b927 85f158bcd2716f9afdbfa279b5a46d578ce78329
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
map b3368302adaed15f216844e751c3533daa203f11 4fae6b517f5cf46c4832852e2f57214d88a54bbf 1bd0b0729808a40fffef221c335ceec06a857384
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 f9c40beaa79fcd15dd1147bbd448bf26785513b4 fafa964e92d79c94353c2efcb7b3cd0ecf4d8fa1
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 94cbac8c779954bbae69236c71bbdf3f16f7256f 170e90c948e57ef1ec48a6f5fbe9ed9b30f8fc6c
transport 30913216c51840fc364e583e871ad46fc28faa98 38b2ebad3931c177f33bebc5929d34d00ce15303 905b96fc812fd7e71ceffd5cf6d06a3e47c429ac
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 0f7e5585c893f4cd2f1f7c1510733de93f7d4aa6 82a9b9746f68a1165183b21d464e6157fede38d3
~~~

## 판정과 열린 문제

P0 발견 없음. 통과는 표본으로 추적한 기능에 한정한다. 동일한 공용 코드 문제는 한 번만 집계했다.

### Common #272 조건부

- P2 packages/py/kor-travel-common/src/kortravelcommon/db_restore_swap.py:990–1001,1084–1088,1193–1204,1219–1222. 교체 뒤 smoke 실패, RESOLVE에서도 실패하면 복원본을 서비스하며 failed/kept_restored로 종료한다. 이때 이전 DB 삭제의 상태 검사는 통과하지만 명시적 수동 롤백도 done 전용 검사에서 거부된다. 쓰기 없는 경우에도 동일하다. tests/test_db_restore_swap_pg.py:151–159는 복원본 보존까지만 확인한다. Python AST로 고정본 rollback_restore_swap을 추출해 앞단 확인 함수와 기록 읽기를 대체하고 해당 상태를 주입하자 RUN_STATE를 반환했다. DB 복구가 전혀 불가능하다는 뜻은 아니다. 기존 명령으로 복구할 수 없는 구간이다. 자동 전환 금지를 유지하고 양쪽 OID·쓰기 대사·writer 확인과 명시적 승인을 거친 별도 수동 복구 절차를 제공하거나 지원되는 대체 절차와 삭제 전 조건을 검증할 것.
- P3 docs/architecture/backup-restore.md:190,195. 쓰기가 없는 smoke 실패에서 자동 복귀를 기대하게 한다. 현재 990–1001행은 통계를 진단에만 쓰므로 운영자가 실패한 DB를 계속 서비스할 수 있다. docs/plan/admin-adoption-272.md:37과 일치하도록 latch, 현재 OID 확인과 수동 조정 절차로 변경할 것.

3A·3B 재판정. 자동 전환 경쟁과 일반 재시작 실패 무시는 해소됐다(위 파일 998–1022,1057–1064,1128–1149). db_backup.py:1687–1696의 삭제 전 보존본 재검증 유지. rotation.py:107,141 및 packages/ui/src/admin-password-rotation.ts:195 공백 거부. 같은 UI 경로 settings-management.tsx:147,195–217은 409에 재조회하고 버전별 폼 재생성, mcp_tokens.py:24–41,50–56은 발급과 사용 시 만료 확인. map-basemap.tsx:67–101은 폐기한 retry와 이전 장애 알림을 구별한다. 실제 타일 재시도 주기는 미측정.

### Geo #709 통과

kor-travel-geo-ui/app/admin/{api-test,audit,credentials}/page.tsx:11 → components/admin/SecurityPanel.tsx:31–50 → 공용 설정과 점검. app/api/auth/password/route.ts:7–17 세션과 POST 출처 검사. 3B의 호출부 부재 해소. CoordinateMap 공용 지도 사용 확인. 운영 저장소 구성과 실제 암호 변경은 미시험.

### Weather #394 통과

packages/kor-travel-weather-admin/frontend/components/weather-region-boundary.tsx:8–18,24–61. 선택 키 교체와 abort, 수동 이동 뒤 자동 맞춤 생략, 좁고 낮은 화면에서 패널 축소 제한, 해제 시 리스너 제거. admin-settings와 vworld-map-view의 공용 구성 확인. 3차 통과 유지.

### Map #1691 통과

이번 head에서 도메인과 UI를 함께 확인했다. src/kortravelmap/providers/travel_content.py:154–165 주소 변경 시 키는 바뀐다. packages/kor-travel-map-dagster/src/kortravelmap/dagster/provider_fetchers.py:3793–3800 전체 파일 순회 후 src/kortravelmap/client/__init__.py:1910–1953가 배치 전체 ID를 모아 같은 트랜잭션에서 infra/travel_collections.py:92–117로 시스템 연결만 숨김·복원한다. 3B의 이전 주소 잔존은 정상 전체 갱신에서 해소. 운영자 편집 및 빈 결과 제외. 임시 파일로 수집과 DB 잠금을 분리하며 양조장 ID 집합은 건수에 비례한다. 일부만 정상 반환한 원천, 481 마이그레이션과 공급자별 실데이터 재처리는 미시험.

### Manager #732 복원 보류

- P1 backend/src/kor_travel_docker_manager/services/backup_engine.py:334–361,531–547 및 같은 디렉터리 _common_backup/db_restore_swap.py:1057–1064,1181–1204. 실행 중 W를 정지하고 교체 commit 직후 undrain 전에 프로세스가 강제 종료되면 _stopped 목록이 사라진다. failed_writers는 재시도 실패를 기록할 때만 생긴다. 새 CLI의 resolve는 빈 목록을 통과하며 DB smoke 성공 시 W가 내려간 채 done이 가능하다. Python AST로 ContainerWriterHooks를 추출하고 Docker 응답만 모의해 첫 인스턴스 drain 뒤 새 인스턴스 undrain을 호출했다. 호출열 inspect, stop, 양쪽 성공, start 없음. 전체 장애는 코드 경로 추적이다. 정지 전에 실행별 가동 목록과 의도를 영속화하고 resolve에서 구성과 실제 상태를 대조해 미복귀 시 latch 유지. 원래 정지된 서비스는 자동 기동하지 말 것.

3A 일반 재시작 실패와 자동 롤백은 Common 수정 반영. 미설정 수동 rollback은 backup_engine.py:519–525에서 차단. 3B frontend/src/components/BackupRestoreSection.tsx:104–122,180,218에서 오류 시 polling 종료, 역할별 재마운트, 역할과 백업 표시 확인. Common P2도 해당한다. 두 저장소 git show 바이트 SHA-256 일치.

- db_restore_swap.py 0b96e1596f65892b1bbad775903c5a774673eab2a3ecf2c3f14cb3375b49c400
- db_backup.py e9fecfc86c62b8c5eace746b4d2cdc3b4c090132b4fddb6cb4e339125341b036

### Pinvi #923 조건부

- P2 packages/hooks/src/mobility.ts:35–63,68–77,116–153. 주차 여유 검색과 장소 상세 모두 9분 50초 된 응답을 받으면 10초 후 만료되어도 다음 60초 조회까지 값을 유지한다. 지연·백그라운드 복귀 시 더 길어진다. Node에서 해당 파일 130–155행의 타입만 제거해 610초 된 2면을 전달하면 ‘여유 2면’과 수집 시각을 출력한다. 시각은 보이지만 만차·잔여 판단에 낡은 값을 쓴다. 양 클라이언트 공용 훅에서 만료 타이머와 화면 복귀 재검사를 적용하고 만료 후 숫자를 가릴 것.

3B 페이지 혼합은 위 훅 79–98행의 수집 시각 비교와 첫 페이지 복귀로 해소. packages/schemas/src/mobility.ts:70–85는 불완전하거나 동명·동주소 중복인 검색 연결을 거부한다. apps/web/components/trips/TripDetail.tsx:715–729와 apps/mobile/app/(app)/trips/[tripId]/index.tsx:80–101에서 일정 순번과 날씨 재사용 확인. 모바일 ChipStrip.tsx:6–47, scheduleDrop.ts:5–12 및 편집 화면의 포인터 이동과 놓기 연동 확인. 웹 사용자 지도는 notice, 관리자 일정은 controls를 쓴다. 실기기 터치와 이동 저장은 미확인.

### Transport #427 통과

3A·3B backend/app/services/mobility_collection.py:185–190은 선박 지정 시 publish 전 반환. scripts/align-runtime-volume-ownership.sh:61–81은 누락·링크·쓰기 불가를 실패 처리하며 bash -n 성공. backend/app/services/ev_collection.py:70–103,148–155의 valid_stamp와 merge_status를 메모리 실행해 12시 상태 2 뒤 11시 상태 3 거부, 12시 충돌은 None 확인. packages/kor-travel-transport-admin/frontend/components/use-parking-freshness.ts:3–19와 mobility-panel.tsx:31,64–78은 10분 만료와 포커스 갱신 적용. fuel-region-boundary.tsx:14–28 선택별 취소. backend/app/mobility.py:73–88은 요청 내 일관성을 확보하나 선박 조회마다 제원 전체를 읽고 문자열 포함 검색과 깊은 offset 비용이 남는다. 부하 측정 전 성능 회귀로 단정하지 않는다.

### Concierge #348 통과

frontend/src/components/VWorldMap.tsx:74,123–145,175 지도 준비 상태와 공용 제어, SettingsPanel.tsx:82–98 역할별 비밀번호·감사, ApiTestPanel.tsx:141–151 기존 조회와 공용 점검 확인. backend/ktc/etl/geocoding.py:795 상위 본문 우선, 기존 결과 대체 경로 유지. 3차 통과 유지. #305 운영 시험은 재실행하지 않았다.

## 범위와 화면 증거

원 요청 1–13의 번호별 원문은 제공된 검토 지시에서 확인되지 않아 scope.json의 기능을 다음 13개 항목으로 나누어 대조했다. 원문 번호와의 대응이나 전 항목 완료를 보증하지 않는다. screens/ 기존 PNG를 메모리에서 축소해 육안 확인했다. 캡처와 현재 head의 동일성은 입증되지 않았다.

1. 지도 장애·복구는 공용 상태 전이와 앱 연결을 추적했다. 실제 장애와 회복 영상은 확인하지 못했다.
2. 관리자 색상과 배치는 rail 7종 390·1440 after에서 선택 행과 본문 분리를 확인했다. rail.html 기반 화면에서 전체 앱 메뉴 밀도와 대비 수치까지 판단할 수 없다.
3. 설정·인증·점검은 위 페이지별 연결, common-status 390·1440 전후에서 상태 요약과 좁은 폭 목록을 확인했다.
4. 파일·백업은 file-geo/map/pinvi after와 복구 경로를 확인했다. file-pinvi.txt는 401 안내이며 인증 성공이나 삭제 증거가 아니다. 공간 파일 대용량 처리 미검증.
5. Weather 지역과 6. Transport 유가 지역은 각각 weather-boundary와 fuel-boundary after에서 경계 채움을 확인했다. 동명 txt는 강남구 실시간 경계와 타일을 쓴 격리 화면으로 설명한다.
7. 교통 시설·여객선은 transport-ev/ferry/parking/shelters 375 after에서 세로 정보 배치를 확인했다. 외부 응답 정합성을 증명하지 않는다.
8. Map 여행 콘텐츠·출처는 mapui-after와 양조장 적재 경로 중심이다. 두루누비·숲길·명산·복지·지질·강문화관·농어촌 전수 대조는 남았다.
9. Pinvi 분류·전체 해제는 explore 및 native-chips after와 MapFilterChips 변경을 확인했다. 가로 스크롤 끝까지의 조작성은 미확인.
10. 주유소는 fuel·stations 390 전후에서 필터와 가격 마커 배치를 확인했다. 한도 초과 경계값은 미실행.
11. 일정은 day·trip 390 전후와 native-schedule after에서 지도와 목록, 이동 제어를 확인했다. 정지 화면은 카메라 전환을 입증하지 않는다.
12. 상세는 saved·memo·empty·normal 390 전후, place·extras·extras-parking 390 및 extras-mobile after에서 카드와 검색 목록을 확인했다. 외부 지도앱 실행, 메모 저장, 백과사전 출처 정확성은 미확인.
13. 공용 채택과 배포 복귀는 7개 소비자의 1.7.0 UI·tokens Git blob 접두사 6c082309·ed954e2d 일치, toast 포함본 d491e427 확인. Geo UI 압축본 dist/settings-management.js에 409와 retry() 존재. Common frontend-artifacts.json은 기존 후보, frontend-dependencies.json은 1.7.0 지정이다. 병합 카탈로그 대기 중인 7개 Draft 정책은 우회하지 않았다. 복귀 시 UI·잠금 파일을 함께 되돌리고 변경한 암호 저장소와 v2 백업 판독 호환성을 유지해야 한다.

## 검증 한계와 변경

고정 객체의 차이·선택 경로·직전 지적 중심 표본 검토다. 외부 PR 조회, 다른 4차 검토 열람, 저장소 수정, Git 변경, 커밋·푸시, 서버 변경, 빌드, 배포, 병합·릴리스 없음. 라이브 E2E 신규 실행 없음. 메모리 단위 재현은 E2E 실적으로 세지 않았다. EV·KOMSA·연계 주차장·인증 Map의 실제 키 유무를 조사하거나 대체 응답으로 통과 처리하지 않았다. 실제 PostgreSQL·Docker 강제 종료 복구, 전체 테스트, #424·#1690·#921·#731 호환 게이트 및 성능 수치 검증은 남았다. 유일한 작성 파일은 이 경로의 review4b.md다.
완료 2026-12-20 22:55:44 KST
