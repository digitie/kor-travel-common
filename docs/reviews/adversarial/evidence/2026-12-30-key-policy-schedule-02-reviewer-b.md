# Common 독립 재검토 A · r507a-keys32-20261230-2208 · POST_FIX_REVIEW

2026-12-30 22:08:14 KST 시작. 인증·권한 경계와 구현·배포 계약을 담당했다. 다른 리뷰 원문이나 결과를 열지 않았다.

요청 원문 “WSL ext4 ~/dev/wsl-builds/common-32/review-keys32.manifest now updated #393 2002c3eb and #394 0bda35f1. Re-review independently both immutable revisions and all previous findings now incl tests, no repo edits, record decision in review-keys32-r507a-second.md per Common runbook. Then resume your app implementation, commit your changes frequently on your assigned app branch (r507a PinVi assigned integration test path only, hook31 weather-keys32, no push). Don't wait. Notify when ready.”

Ubuntu-26.04 WSL2 ext4. AGENTS.md와 docs/runbooks/agent-workflow.md §5에 맞춰 git -C <tree> diff base..head와 git show, 이전 검토 SHA..head 대조. 시작·종료 모두 manifest HEAD와 일치하고 status --porcelain 0줄, diff --check 성공. 아래 8개·4개 경로와 실제 diff 목록이 일치했다. 실행은 고정 SHA의 git archive만 별도 bwrap 임시 메모리 파일시스템에 풀고 기존 의존성을 읽기 전용으로 사용했다. 저장소·실서비스 수정, 외부 인증, 배포·발행 없음.

## #393 · PASS

A-P1-01 **FIXED**. 이전 ad84948a2a413402efea2c8802e24cc1bc8d355e. packages/ui/src/public-api-keys.tsx 231–240에서 편집·열람 상태에 따라 키가 달라지는 ExternalKeysSession이 open 상태를 소유한다. 권한 회수 시 원문과 창 상태는 기존 트리와 함께 제거된다. 이전 요청의 완료도 새 트리의 창을 열지 못한다. packages/ui/test/public-api-keys.test.tsx 100–124에서 즉시 성공과 지연 응답 모두 회수·재승인 후 창과 원문 부재, 새 발급만 표시하는 것을 확인한다. vitest run --no-cache --maxWorkers=1 test/public-api-keys.test.tsx 25건 통과. 사용처 제한과 발급 한도 전환도 포함한다.

같은 편집 권한인 계정끼리 교체하면 소비자가 세션별 React key를 줘야 한다. 옛 키 헤더 표기는 #394 정책을 적용하는 소비자 기준이다. 이 조건과 승인된 갤러리 범위에서 추가 차단 건 없음. 세 브라우저 전체 화면 비교는 직접 재실행하지 않았다.

## #394 · PASS

A-P2-01 **FIXED**. 이전 05bab3cc36835aa3548791632e230e6c4c813a26. packages/py/kor-travel-common/src/kortravelcommon/web/external_keys.py 115–125에서 정규화에 앞서 빈 포트가 붙은 Origin과 Referer를 거절한다. tests/web/test_web_external_keys.py 370–378은 두 형태를 여섯 서비스에서 403으로 결박한다. 기존 헤더·별칭 중복, 주소 혼용, 경로·동사·사이트 제한, 대체 키와 옛 키도 확인했다. docs/runbooks/api-callers.md 179, 231–240의 이전 정책 구분과 Geo 전용 본문 조회 6개 명시는 앱 채택 시 확인할 조건이다. 공용 라이브러리가 앱의 관리자·서비스 선행 인증까지 대신하지 않는다.

pytest --noconftest -q -p no:cacheprovider --tb=line tests/web/test_web_external_keys.py tests/test_external_key_runtime.py 82건 통과, 경고 1건. 최초 일반 수집은 Dagster 미설치로 실패했다. 공통 conftest가 Dagster 실패 이벤트 대기 시간만 조정함을 원본에서 확인하고 제외했다. 저장소 대역을 쓰는 범위이며 운영 호출자·실제 DB·전체 CI 미실행. 신규 finding 없음.

## 갱신된 매니페스트 중 이번 대상
keys524 9cc2902c0d8eb3f15f148e09b9aed5fdad452b30 2002c3eb718e69829418a81957707ae4a006c480
docs/evidence/releases/public-key-layout.md
packages/ui/smoke/external-keys-browser.spec.ts
packages/ui/smoke/next-app/app/external-keys-contracts/page.tsx
packages/ui/src/public-api-key-dialogs.tsx
packages/ui/src/public-api-key-layout.ts
packages/ui/src/public-api-key-model.ts
packages/ui/src/public-api-keys.tsx
packages/ui/test/public-api-keys.test.tsx
key-policy32 9cc2902c0d8eb3f15f148e09b9aed5fdad452b30 0bda35f1ff4d870371be7b9febdbc5ff03863e54
docs/runbooks/api-callers.md
packages/py/kor-travel-common/src/kortravelcommon/external_keys/runtime.py
packages/py/kor-travel-common/src/kortravelcommon/web/external_keys.py
packages/py/kor-travel-common/tests/web/test_web_external_keys.py

종료 2026-12-30 22:10:24 KST. #392는 이전 판정 유지, 재검토 대상 외.

PASS
