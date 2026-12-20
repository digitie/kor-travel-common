# 2026-12-20-integration-272-post-fix-02 · 검토자 A

- 실행 01a293b7-cdd3-74c2-ad62-3d99c9592ec1 · 운영 안전성·보존·권한
- 기록 파일 갱신 2026-12-20 22:54:31 KST. 개별 시작·종료 시각과 격리 확인은 원문에 명시된 범위만 확인 가능하다.
- 요청 요약 · 지정된 커밋의 변경과 기존 지적 및 회귀 가능성을 독립 검토하고 판정과 근거를 기록한다.
- 결과 원문 SHA-256 5353ca58b53e6e5cf65845b1b6847c3d9a7e121f5003557c54d709616f69540b

---

# 독립 재검토 4A
2026-12-20 22:51:40 KST
Ubuntu-26.04 WSL roll272, findmnt 결과 ext4. review4.list 고정 객체만 사용. 이전 3a·3b 처분 외 타 리뷰 미열람. 보안·데이터·운영·API 위험 중심 표본 검토. 아래는 repo/base/head/tree 및 diff --check 결과.
~~~
common 81267688af7143e84248f677bc82c71edf207236 77955f0280a5f8d042164e6323259c94c934b927 85f158bcd2716f9afdbfa279b5a46d578ce78329
OK
 76 files changed, 3918 insertions(+), 236 deletions(-)
geo dc034937113e815aa71221b37afa71d4d53a3af4 902f77c431f407398f32e29ef80f32aba46e5fb9 f572671b0a3c3903f052e37b679097cff15d67dc
OK
 57 files changed, 747 insertions(+), 215 deletions(-)
weather 9f273601ed261fb7b9b9c23afd77011a0d16eda2 f139abb4ee7f4b5cc87fc8a2fdfa60843472cd13 aeca36fd48ba532121c762a615a4b9c434a49d9a
OK
 63 files changed, 831 insertions(+), 371 deletions(-)
map b3368302adaed15f216844e751c3533daa203f11 4fae6b517f5cf46c4832852e2f57214d88a54bbf 1bd0b0729808a40fffef221c335ceec06a857384
OK
 122 files changed, 3416 insertions(+), 252 deletions(-)
manager 7c974d6ca754a4ba421547ffcb8ebebca5303ce5 f9c40beaa79fcd15dd1147bbd448bf26785513b4 fafa964e92d79c94353c2efcb7b3cd0ecf4d8fa1
OK
 58 files changed, 6148 insertions(+), 132 deletions(-)
pinvi 0a35a2bd08a334bc3701379a8338d49a1fd57429 94cbac8c779954bbae69236c71bbdf3f16f7256f 170e90c948e57ef1ec48a6f5fbe9ed9b30f8fc6c
OK
 127 files changed, 4098 insertions(+), 1006 deletions(-)
transport 30913216c51840fc364e583e871ad46fc28faa98 38b2ebad3931c177f33bebc5929d34d00ce15303 905b96fc812fd7e71ceffd5cf6d06a3e47c429ac
OK
 117 files changed, 2760 insertions(+), 425 deletions(-)
concierge 208602faeda533b8f2f6b1c7afa72a9bc19dc2c4 0f7e5585c893f4cd2f1f7c1510733de93f7d4aa6 82a9b9746f68a1165183b21d464e6157fede38d3
OK
 40 files changed, 411 insertions(+), 97 deletions(-)
~~~

## Common #272 조건부
경로 기준 packages/py/kor-travel-common/src/kortravelcommon.

- P2 db_restore_swap.py:1118–1134,1190–1209. 수동 rollback에서 rename 성공 후 smoke 또는 재시작 실패로 failed_latched가 된다. 정상화 후 RESOLVE하면 restore_swap만 swapped로 판정해 rollback은 이전 DB가 실제 서비스 중이어도 not_swapped로 기록하고 잠금을 푼다. 기존 판정 결함이 이번 재시작 실패 분기에도 적용된다. 운영자에게 전환 결과가 반대로 표시되고 부모 rolled_back_by 표시도 누락된다. rollback은 previous.oid로 완료를 구별하고 smoke 및 부모 기록 갱신 후 해제하며 미상 OID는 잠금 유지 권고. 메모리에서 고정본 resolve_latched_run과 _undrain을 AST로 추출해 잠금·저장·DB를 대체했다. kind=rollback, failed_latched, previous=42, staging=77, 현재=42, 재개 성공 입력에서 state=failed, resolution=not_swapped, serving_oid=42 확인.
- 3A/3B 재확인. db_restore_swap.py:988–1022,1057–1064에서 자동 원복 제거, 재시작 실패 기록 및 잠금 확인. db_backup.py:1687–1696 보존본 재검증 유지. rotation.py:106–109 공백 거절, mcp_tokens.py:14–61 만료·폐기·범위 확인. 발급 시 유한 만료 변환은 호출자 책임이다. packages/ui/src/admin-password-rotation.ts:164–166,204–213의 409 두 경로를 settings-management.tsx:194–218에서 재조회한다. geoio ZIP 경로·용량 제한도 표본 확인.

## Geo 통과
kor-travel-geo-ui/app/admin/credentials/page.tsx:11 → components/admin/SecurityPanel.tsx:31–45에서 폼 연결로 3B 누락 해소. app/api/auth/password/route.ts:7–17 세션 및 POST 출처 검사, lib/auth.ts:87–111 로그인 저장소 연동. DB 경로 제거 시 bootstrap 복귀 주의. src/kortravelgeo/api/routers/admin.py:1786 이하 database 단일 등록으로 UI와 일치. 실제 변경 후 재로그인은 미검증.

## Weather 통과
packages/kor-travel-weather-admin/frontend/app/api/auth/password/route.ts의 서명·fresh 세션·admin·출처 검사와 lib/origin.ts:12 이하 운영 허용 목록 확인. middleware와 로그인에서 DB 단독 구성을 허용하고 강한 세션 키 요구. API admin_settings.py는 관리자 전용 SELECT 1. 이전 지도 복구는 브라우저 재현 제외.

## Map 통과
alembic/versions/481_travel_content.py의 480 연결, 등록 SQL과 역할 전환, 단방향 downgrade 확인. src/kortravelmap/client/__init__.py:1920–1959에서 동일 잠금·트랜잭션 내 전체 배치 ID를 모은다. infra/travel_collections.py:92–116은 비어 있지 않은 명단 기준 시스템 결정만 source_present 조정, 운영자 변경 제외. infra/curation_repo.py:703,960 공개 조회 필터 확인. 3B 주소 정정 중복 건 해소. 실제 PostGIS 권한·DDL 실행 미검증.

## Manager 복원 보류
기준 backend/src/kor_travel_docker_manager/services.

- P1 backup_engine.py:191–201,334–361,534–546. running 확인 후 Docker가 stop을 적용했으나 CLI 응답이 시간 초과하면 _stopped 추가 전 반환한다. _common_backup/db_restore_swap.py:957–960,1007–1017에서 drain 실패 후 재개 성공으로 일반 failed가 되어 writer가 꺼진 채 잠금과 실패 목록이 남지 않을 수 있다. 강제 종료 시에도 메모리 목록은 사라진다. 실제 drain/undrain 메서드를 AST 추출하고 inspect=running, stop=BackupError로 재생했다. WRITER_STOP_FAILED:w 뒤 재개 (True,None,()), 호출은 inspect,stop뿐이었다. 데몬에서 중지 완료 여부는 가정이다. stop 전 실행 중이던 대상과 시도를 영속화하고 불명확한 결과는 상태 재확인 및 실패 잠금 후 운영자가 확인하도록 권고.
- P2 _common_backup/db_restore_swap.py:1190–1209는 위 Common과 같은 문제. 양쪽 파일 SHA256 0b96e1596f65892b1bbad775903c5a774673eab2a3ecf2c3f14cb3375b49c400. 상류 수정 후 동기화 필요.
- 3A의 명시적 start 실패는 failed_writers 확인, 자동 원복 제거, rollback 미설정은 backup_engine.py:519–525에서 거절한다. 명시적 빈 목록과 구분한다. api/backup_restore.py:140,212,238 교체 admin, 검증 operator, 조회 role/job 구분. frontend/src/components/BackupRestoreSection.tsx:108,180,218 오류 시 폴링 중단, 역할별 초기화, 대상 표시로 3B 해소.

## Pinvi 통과
apps/api/app/api/v1/transport.py:882 이하 인증·limit 500·응답 모델 검증. apps/{web,mobile}/lib/mobility.ts는 packages/hooks/src/mobility.ts:88–97을 사용한다. 이후 페이지에서 collected_at 변경 시 렌더 중 첫 페이지로 복귀하므로 3B 사례 해소. 시각의 고유성은 공급자에 의존한다. 기기 미실행.

## Transport 조건부
- P2 backend/app/services/ev_collection.py:60–66,100–131. 증분의 3B 역순 문제는 해결됐지만 전체 원장은 같은 station/charger를 마지막 행으로 덮는다. 고정본 stations, summary, valid_stamp, merge_status를 메모리에서 실행하고 fetch를 동일 ID의 20260912120000 상태 3, 20260912110000 상태 2 순으로 대체했다. 증분은 12시 3 유지, 전체는 11시 2와 available=1을 반환했다. 공급자가 중복 행을 줄 경우 오표시된다. 실서비스 중복 빈도는 미확인. 전체에서도 시각 비교와 동시각 충돌 처리를 적용하거나 중복 원장 게시를 거절한다.
- backend/app/services/mobility_collection.py:157–190 선박 지정은 specs 미리보기 후 publish 전에 반환. backend/app/mobility.py:33–58 교체와 만료, 73–88 조회 격리 확인. 관리자 components/mobility-panel.tsx:78 및 public-parking-details.tsx:30 만료 훅 연결. scripts/align-runtime-volume-ownership.sh:48–83 누락·링크 거절과 런타임 쓰기 검사, bash -n 통과. backend/alembic/versions/0072_mobility.py 신규 테이블 및 인덱스 확인. downgrade 시 원장과 예산 삭제 주의.

## Concierge 통과
frontend/src/components/SettingsPanel.tsx:86 폼 연결, app/api/auth/password/route.ts 세션·역할·출처 확인. ApiTestPanel.tsx:155 → app/api/v1/[...path]/route.ts:42–63 서버 역할 전달 → backend/ktc/api/routes.py:3940 관리자 검사와 고정 database 확인. VWorldMap의 지도 설정 연결 표본 확인.

## 검증 경계
고정 객체 git show/diff 및 로컬 메모리 검증만 수행. 각 저장소 AGENTS.md 관련 규칙 확인. AMR Python AST 구문 검사 위 순서 20/15/8/51/20/19/28/6건 성공. 머리 객체의 UI 1.7.0 tgz 8개 SHA256 c4f2961394c61be4c8b44d10f8482d5dc5b0b3bd2a4540a16c4a1a9e985aef57 동일. 소스 재빌드 대조는 제외. 7개 소비자 모두 병합된 카탈로그 의존성 정책 대기 유지. 우회 없음. 통과는 이 검토 범위 한정이며 병합·릴리스 승인이 아니다. P0/P3 추가 발견 없음.
정적 표본 및 부분 함수 실험이다. 실제 서버·Docker·DB·외부 API·실기기·live E2E·전체 테스트·빌드·원격 PR 상태 검증은 수행하지 않았다. 저장소·Git·서버 변경, 커밋·푸시·배포·외부 전송 없음.
검토 종료 2026-12-20 22:54:31 KST
