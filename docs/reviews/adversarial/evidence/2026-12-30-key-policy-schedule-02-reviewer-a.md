# Common #393·#394 독립 수정 후 검토

A · hook31-keys32-20261230-220808 · POST_FIX_REVIEW · 2026-12-30 22:08:08~22:09:35 KST. 소비자 인증·발급 화면·지연 응답·이관 계약. 다른 리뷰는 보지 않았다.

Ubuntu-26.04 WSL2, findmnt ext4. 갱신된 `review-keys32.manifest`의 공통 base `9cc2902c0d8eb3f15f148e09b9aed5fdad452b30`. 두 HEAD 시작·종료 일치, porcelain 각각 0행. 두 전체 `git -C <tree> diff base..head`의 파일 목록과 manifest 일치, --check 통과. 1차 전체 검토와 각 직전 head 이후의 모든 변경을 합쳐 대조했다.

## #393 · PASS

keys524 · `2002c3eb718e69829418a81957707ae4a006c480` · 8개 파일. 직전 ad84948a 이후 모델·화면·회귀 시험 세 파일 변경.

- **A-P1-01 FIXED**. `packages/ui/src/public-api-keys.tsx:231–241`에서 권한의 두 상태에 다른 React key를 주어 발급 응답과 창 상태를 소유한 트리를 교체한다. `packages/ui/test/public-api-keys.test.tsx:100–125`의 이미 발급된 경우와 뒤늦은 완료, 재발급까지 대조했다. 로컬 React Testing Library·jsdom에서 합성 자료로 ① 이미 표시 ② 회수 중 완료 ③ 재허용 뒤 완료 세 순서를 확인했다. 모두 회수·재허용 때 원문 없음, 새로 발급해야만 표시, 총 발급 호출 2회. **3/3 통과**. 같은 권한의 다른 계정으로 바꿀 때는 호출자가 세션별 key를 써야 한다.
- **A-P2-01 FIXED**. `packages/ui/src/public-api-key-model.ts:86–89`, 시험 54, 214행. 고정 Git 소스를 메모리에서 변환해 sites=null을 두 사용처와 서버 전용 각각에 적용했다. 모두 ‘헤더 (예전 키)’다. #394의 엄격한 주소 판정과 맞는다. 승인된 레이아웃이나 사용처 선택 조작을 바꾸지 않는다.

## #394 · PASS

key-policy32 · `0bda35f1ff4d870371be7b9febdbc5ff03863e54` · 4개 파일. 직전 05bab3cc 이후 runbook과 웹 판정·시험 세 파일 변경.

- **A-P2-02 FIXED**. `docs/runbooks/api-callers.md:179,232–240`에서 이전 예시와 새 규칙의 우선순위, Map 브라우저 허용, Geo 혼용 거부, 기본 GET·HEAD와 Geo 본문 조회 6개 헤더 전용 예외가 구분된다. 나머지 앱의 POST 목록은 비워야 한다. 실제 목록 설정은 소비자 채택 검토 항목이다.
- `packages/py/kor-travel-common/src/kortravelcommon/web/external_keys.py:103–127`과 `tests/web/test_web_external_keys.py:369–380`에서 Origin과 Referer의 빈 포트 거부가 정규화에 앞선다. 고정 src의 Python 3.14로 `python -B -m pytest -p no:cacheprovider -q tests/web/test_web_external_keys.py tests/test_external_key_runtime.py` 두 모듈 **82 passed**. 중복·경로·사이트·기존 키·대체 키·한도 경계 포함.

두 PR 신규 P0~P3 없음. 기존 A 지적 세 건 모두 해소, **양쪽 PASS**. 전체 Vitest·패키지 빌드·갤러리 재촬영·소비 앱 검증은 NOT_RUN(개별 수정 검토 범위 밖). 저장소 편집, 공개 및 배포 없음.
