# Common 독립 적대리뷰 A · r507a-keys32-20261230-2201

- 2026-12-30 22:01:18 KST 시작. 인증·권한 경계, 배포 계약, 구현 정합성을 검토했다. 다른 리뷰 결과는 열지 않았다.
- 요청 원문 “At next suitable checkpoint pause previous app task briefly for independent adversarial review required by Common, then resume it. WSL Ubuntu-26.04 ext4 common-32/review-keys32.manifest, full immutable diffs PRs 392/393/394, use git -C <worktree> diff base..head. Do not see other reviews. Read common AGENTS and docs runbook. Review all, focus auth boundaries, security, deployment contract and implementation correctness. Write review-keys32-r507a.md outside repos (Korean, SHAs, per PR verdict, severity+disposition, concrete file/line, no raw secrets) ASAP. No edits in repos. Approval only if justified. T524 new 3-browser gallery approved by user, T527 optimization 1/7 over 2s and cold opening tracked separately. No deployment or publication.”
- Ubuntu-26.04 WSL2 ext4, Common AGENTS.md와 docs/runbooks/agent-workflow.md §5의 commit object-only 방식. 아래 매니페스트의 공통 base에서 각 head까지 git -C <tree> diff --no-ext-diff --no-textconv base..head 및 git show SHA:path, diff --check. 지정 파일 목록과 실제 3·8·4개 일치. 세 트리 모두 시작·종료 HEAD 일치, status --porcelain 0줄. 저장소 수정·빌드·운영·외부 인증·발행 없음.

## #393 · keys524 · BLOCK

**A-P1-01 · 미해결, 수정 후 재검토 필요.** packages/ui/src/public-api-keys.tsx 37–40, 193–202, 235, 254. 발급 원문은 한 번만 보이고 버린다는 계약이다. 발급 성공 후 같은 ExternalKeysScreen에서 canEdit을 true → false → true로 바꾸면 Dialogs의 null 반환 동안에도 부모의 open.issued에 원문이 남아 있다. 다시 권한이 생기면 새 발급 없이 과거 원문 창이 다시 열린다. 요청 중에 권한이 사라져도 이전 비동기 응답이 부모에 원문을 채울 수 있다. 관리자 전환에서 이전 세션의 값이 다시 노출될 수 있다. 읽기 전용인 동안 직접 화면에 보인다는 주장은 아니다.

권한 경계에서 상태 소유 컴포넌트를 제거하거나 원문·열린 작업 상태를 버리고 이전 요청의 완료도 무시할 것. rerender로 표시 후 권한 왕복, 권한 회수 중 지연 응답, 재승인 후 새 발급만 표시를 검증할 것. 기존 test/public-api-keys.test.tsx 96, 166–185는 최초 읽기 전용 렌더와 places 제한을 확인한다. 이 권한 왕복을 검증하지 않는다. 코드 흐름으로 판정했고 React 실행은 하지 않았다. 사이트 전송 제한과 헤더 전용 선택, 포털 배치·초점·형상 비교를 검토했다. 사용자 승인 갤러리는 차단 사유에서 제외했다.

## #394 · key-policy32 · CONDITIONAL

**A-P2-01 · 수정 권고, 연기 시 명시적 추적 필요.** packages/py/kor-travel-common/src/kortravelcommon/web/external_keys.py 115–125, external_keys/runtime.py 530–540, external_keys/store.py 324–339. Origin의 포트 구분자만 남은 형태(시험 사이트 https://map.example 뒤에 콜론 하나)를 정규식이 수락한다. URL 분해에서 포트가 None이 되고 허용 사이트와 같아진다. 해당 SHA의 정규식과 두 함수를 메모리에 직접 읽어 Python 3.14에서 양쪽 참을 확인했다. 잘못된 Origin을 정규화 전에 거절한다는 조건의 누락이다. 다른 호스트 권한을 얻었다는 증거는 없다. 빈 포트를 거절하고 기본 포트 명시·IPv6 정상 사례와 함께 403 회귀를 추가할 것.

헤더 중복·별칭과 주소 혼용, 공개 경로 템플릿·POST 예외, 사이트 없는 옛 키·대체 키의 주소 거절, 기존 authenticate 호출의 기본 동작을 확인했다. 정책은 선택 적용이다. 관리자·서비스 자격 실패 우선 차단과 기존 호출자 전환은 각 앱의 적용 전 검증 범위다. 이번 변경만으로 여섯 앱 적용이나 운영 호환을 승인하지 않는다.

## #392 · opt527 · PASS

변경분에서 별도 finding 없음. packages/py/kor-travel-common/src/kortravelcommon/overlap_forecast.py 405–485, 537–545, 584–586, 606–673. 동일 우선순위·풀 제약 없음·전체 한도와 겹침 기준 일치 시의 분기, 동시 교대·건너뜀·다른 작업 지연일·중단·캐시 공유를 대조했다. SHA에서 cron_period, schedule_overlap, overlap_forecast를 메모리로만 로드했다. 표준 random 시드 517, 현지 시각 2026-12-01부터 2일, 한도 2–4, 85개 합성 일정군 중 FIFO에 들어간 편집 342건에서 World.change의 대상 예측과 나머지 지연율이 전체 forecast와 모두 일치했다. 운영 성능 재측정은 하지 않았다. 증거 문서는 수정 전 0/7 통과이며 사용자 인계의 수정 후 1/7 초과와 첫 열기는 별도 추적이다. 성능 목표 달성 판정은 유보한다.

## 검토 매니페스트 원문
opt527 9cc2902c0d8eb3f15f148e09b9aed5fdad452b30 4ba5c453c5c6eddbf16a13cf18ff1fe7ce92d4cf
docs/evidence/releases/transport-preview-odroid.md
packages/py/kor-travel-common/src/kortravelcommon/overlap_forecast.py
packages/py/kor-travel-common/tests/test_overlap_forecast.py
keys524 9cc2902c0d8eb3f15f148e09b9aed5fdad452b30 ad84948a2a413402efea2c8802e24cc1bc8d355e
docs/evidence/releases/public-key-layout.md
packages/ui/smoke/external-keys-browser.spec.ts
packages/ui/smoke/next-app/app/external-keys-contracts/page.tsx
packages/ui/src/public-api-key-dialogs.tsx
packages/ui/src/public-api-key-layout.ts
packages/ui/src/public-api-key-model.ts
packages/ui/src/public-api-keys.tsx
packages/ui/test/public-api-keys.test.tsx
key-policy32 9cc2902c0d8eb3f15f148e09b9aed5fdad452b30 05bab3cc36835aa3548791632e230e6c4c813a26
docs/runbooks/api-callers.md
packages/py/kor-travel-common/src/kortravelcommon/external_keys/runtime.py
packages/py/kor-travel-common/src/kortravelcommon/web/external_keys.py
packages/py/kor-travel-common/tests/web/test_web_external_keys.py

종료 2026-12-30 22:04:32 KST · 종합 BLOCK (#393 수정 전)
