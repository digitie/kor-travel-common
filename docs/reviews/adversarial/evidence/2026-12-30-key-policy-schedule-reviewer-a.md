# Common 외부 키·일정 편집 독립 적대 리뷰

검토자 A · hook31-keys32-20261230-220119 · 알고리즘 동등성, 권한 전환, UI 계약과 회귀. 2026-12-30 22:01:19~22:04:42 KST. 다른 검토 결과는 읽지 않았다.

Ubuntu-26.04 WSL2 ext4. `review-keys32.manifest` 기준 공통 base `9cc2902c0d8eb3f15f148e09b9aed5fdad452b30`. 세 작업트리 모두 시작·종료 HEAD 일치, porcelain 0행. 각각 `git -C <작업트리> diff <base>..<head>` 전체 검토, --name-only와 manifest 일치, --check 통과. Common AGENTS, agent-workflow §5, api-callers와 변경 근거를 읽었다. 저장소 변경·운영 작업 없음.

| PR | 작업트리 및 고정 head | 범위 | 판정 |
|---|---|---|---|
| #392 | opt527 `4ba5c453c5c6eddbf16a13cf18ff1fe7ce92d4cf` | 3파일 | PASS |
| #393 | keys524 `ad84948a2a413402efea2c8802e24cc1bc8d355e` | 8파일 | BLOCK |
| #394 | key-policy32 `05bab3cc36835aa3548791632e230e6c4c813a26` | 4파일 | CONDITIONAL |

## #392 · PASS

P0~P3 발견 없음. `packages/py/kor-travel-common/src/kortravelcommon/overlap_forecast.py:405–486,537–545,584–586,606–667`에서 FIFO 조건, 동일 작업 예약 중 다음 회차 제외, 동시 인계, 60초 경계, 재합류 때 실행 집합·종료시각 일치, 자정 전후 지연 일수, 편집별 복사와 취소 시점을 대조했다. 서로 다른 우선순위·pool·전체 자리와 임계 불일치는 일반 경로로 남는다.

고정 head에서 Python 3.14 -B, 난수 seed 392로 500개 조합을 구성했다. 2026-12-20부터 2일, 2회 반복, total=limit 2~4, 고정·표본 시간 1~7201초, 동시·분 경계·자정 cron. FIFO가 실제 선택된 351개에서 각 2개 작업의 cron을 독립 편집했다. `World.change`의 편집 대상 Forecast 전체와 나머지 작업별 late를 새 목록의 `forecast`와 비교해 **702/702 일치**. 코드의 병렬·취소 회귀도 검토했다. `docs/evidence/releases/transport-preview-odroid.md:3–16`은 개선 전 측정이다. 전달받은 개선 후 1/7의 2초 초과와 첫 열기 지연은 별도 추적하며 성능 AC 완주로 판정하지 않았다.

## #393 · BLOCK

**A-P1-01 · OPEN** — `packages/ui/src/public-api-keys.tsx:193–202,235,254`. 권한을 잃으면 Dialogs만 null을 반환한다. 부모의 open에 발급 원문이 남고 편집 권한이 돌아오면 같은 원문이 자동으로 다시 표시된다. 발급 중 권한이 사라져도 늦은 응답이 부모에 저장될 수 있다. 같은 컴포넌트를 유지하는 계정 전환에서는 이전 계정의 결과가 다음 관리자에게 보일 수 있다. 운영 유출 여부는 조사하지 않았다.

로컬 설치 dist와 jsdom, React Testing Library에서 합성 발급 1회 후 같은 루트에 canEdit=true → false → true를 rerender했다. external-key-value 존재가 **있음 → 없음 → 있음**, onIssue 호출 1회로 재현됐다. 닫힌 후 한 번만 보이는 약속과 충돌한다. 권한 소실 시 발급 결과를 소유한 하위 컴포넌트를 언마운트하거나 상태를 폐기하고 이전 세대의 완료 콜백을 무효화한다. 계정 교체 시 세션별 remount도 명시한다. 이미 표시 중인 경우와 미완료 Promise가 뒤늦게 resolve하는 경우 모두 재허용 후 원문·이전 작업이 돌아오지 않는 회귀가 필요하다.

**A-P2-01 · OPEN** — `packages/ui/src/public-api-key-model.ts:86–89`, `packages/ui/test/public-api-keys.test.tsx:184–192`와 #394의 `external_keys/runtime.py:227–233`을 함께 적용하면 sites=null 기존 키를 브라우저 지원 화면에서 ‘제한 없음’으로 표시해 주소 사용이 가능하다고 오인시킨다. 새 정책은 헤더 전용이다. 기존 호환 모드를 보존할 필요가 있으면 외부 읽기 정책을 적용한 앱에서만 문구를 분리하고 실제 거절과 함께 검증한다.

승인된 3브라우저 갤러리는 레이아웃 근거로 수용한다. 390×440 키보드 조작, 44px 조작 영역, 비활성 사이트 전송 차단, 서버 한도 복원, 포털과 취소 초점 시험을 검토했다. 위 상태 전환은 정지 화면 비교로 확인할 수 없다.

## #394 · CONDITIONAL

P0/P1 발견 없음. `packages/py/kor-travel-common/src/kortravelcommon/web/external_keys.py:59–129` 및 `external_keys/runtime.py:167–182,215–236`의 기본 호환성, 별칭·혼용·중복, 정확한 route template, Origin 우선과 Referer 대체, sites가 없는 기존 키·fallback의 query 차단, 만료·권한·한도 순서를 검토했다. 고정 소스로 `python -B -m pytest -p no:cacheprovider -q packages/py/kor-travel-common/tests/web/test_web_external_keys.py`에 해당하는 모듈 실행 **31 passed**. 인증 우선순위는 소비 앱도 직접 검증해야 한다.

**A-P2-02 · OPEN** — `docs/runbooks/api-callers.md:192,223–228,232–238`. 앞 절의 Map 헤더 전용, Geo 동일 키 두 위치 허용 지시가 새 전환 절의 브라우저 발급·혼용 거부와 공존한다. 235행 GET·HEAD 전용과 238행 본문 조회 POST의 범위도 분리해야 한다. 107–111행 코드는 header_read_posts를 명시하면 어느 앱이든 해당 POST를 열 수 있다. 기본은 빈 목록이므로 자동 노출은 없다. 과거 절에 적용 버전을 표시하고 새 채택의 우선 규칙, 예외를 승인한 정확한 앱·경로와 헤더 한정 조건을 명시한다. GET·HEAD만 승인된 소비자는 POST 목록을 비운다.

위 P2는 수정 검증 또는 owner·상세 task·gate·기한이 있는 명시적 이관이 필요하다. P1은 수정 뒤 양쪽 재검토 전 병합 보류. 전체 패키지 빌드·브라우저 재촬영·Odroid 재실측·소비자 배포는 NOT_RUN(이번 독립 검토 범위 밖).
