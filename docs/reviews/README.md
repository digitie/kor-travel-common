# kor-travel-common 리뷰 아카이브

이 디렉터리는 특정 commit 또는 diff를 대상으로 수행한 리뷰를 누적 보존한다. review report는 역사적 evidence이며 현재 설계의 정본은 아니다. finding을 반영한 결과는 architecture, standards, ADR, task와 코드에 남긴다.

## 기록 규칙

1. 적대적 리뷰 요청마다 `adversarial/YYYY-MM-DD-<scope>.md` 파일을 새로 만든다. 같은 날 같은 범위가 반복되면 `-02`, `-03` suffix를 붙인다.
2. 과거 report에 새 review 결과를 덧붙이지 않는다. 오탈자나 깨진 링크를 고친 경우에만 correction note를 남긴다.
3. report는 review ID, 종류, 기준 commit과 base, 범위 밖, reviewer 전문 영역, 검증 방법, 시작·종료 시각을 기록한다.
4. 전문 리뷰어 서브에이전트 2명은 같은 manifest와 immutable 기준선을 서로 독립적으로 검토한다. 두 원본 결과가 확정되기 전에는 어느 reviewer에게도 상대 결과를 보여 주지 않는다.
5. reviewer별 실행 ID, 전달 입력, 실제 관찰 hash, 격리·clean 검증, 원본 결과는 `adversarial/evidence/YYYY-MM-DD-<scope>-reviewer-{a,b}.md`에 따로 보존하고 통합 report에서 연결한다.
6. finding ID는 report 안에서 고유하게 유지하고 심각도 `P0`~`P3`, 근거·위치, 재현 또는 실패 형태, 영향, 권고와 disposition을 포함한다.
7. 심각도와 disposition 상태의 정본은 [agent workflow §5](../runbooks/agent-workflow.md#5-전문-리뷰어-서브에이전트-2인-적대적-리뷰)다. `P0`/`P1`은 단순 risk acceptance나 release 차단으로 닫지 않는다.
8. review 반영 뒤 관련 검증을 다시 실행하고 post-fix commit을 두 reviewer가 재검토한다. report와 PR에 두 verdict를 기록한다.
9. review 원본·통합 disposition·재검증 결과와 archive index만 기록하는 closure commit은 같은 review를 재귀적으로 시작하지 않는다. 규범 문구를 함께 바꾸면 새 기준선 리뷰가 필요하다.

## 리뷰 목록

최신 항목을 위에 추가한다.

| 날짜 | 종류 | 기준선·범위 | 리뷰어 | 결과 |
|---|---|---|---|---|
| 2026-12-30 | POST_FIX_REVIEW | [외부 키 권한 및 출처 재검토](adversarial/2026-12-30-key-policy-schedule-02.md) | 일정·권한 / 인증·배포 | 두 검토 통과 |
| 2026-12-30 | FULL | [수집 일정 편집과 여섯 앱 외부 키](adversarial/2026-12-30-key-policy-schedule.md) | 일정·권한 / 인증·배포 | 일정 통과, 키 수정 필요 |
| 2026-12-30 | POST_FIX_REVIEW | [버전 재평가 보완](adversarial/2026-12-30-version-audit-02.md) | 정책 / 호환성 | 두 검토 통과 |
| 2026-12-30 | FULL | [버전 재평가](adversarial/2026-12-30-version-audit.md) | A 정책과 소비 앱 / B 호환성 | 집계와 회귀 시험 보강, 버전 유지 |
| 2026-12-30 | FULL | [Forest 의존성 승격](adversarial/2026-12-30-forest-gate.md) | A 정책과 오류 대조군 / B 호환성과 실행 이력 | 한 줄 일치, 기록 지적 2건 반영 |
| 2026-12-26 | FULL | [UI·tokens·toast 1.16.0 #366 후속](adversarial/2026-12-26-ui-1160-366-02.md) `a1201ded` | A 동작 계약 / B 단추 노출·접근성 | A PASS / B PASS · 잔여 차단 없음 |
| 2026-12-26 | FULL | [UI·tokens·toast 1.16.0 #366](adversarial/2026-12-26-ui-1160-366.md) | A 승인 / B P2 승인 보류 | `7b99b2c0` · B-1 수정 후 재검토 |
| 2026-12-26 | FULL | [UI·tokens·toast 1.15.1 #363](adversarial/2026-12-26-ui-1151-363.md) | A 약속·손짓·버전 / B 화면·접근성 | PASS |
| 2026-12-26 | FULL | [UI·tokens·toast 1.15.0과 Python 1.17.0 #360](adversarial/2026-12-26-ui-1150-py-1170-360.md) | A 약속·손짓·API / B 화면·접근성 | PASS |
| 2026-12-26 | FULL | [forest의 의존성 검사를 warn으로 #361](adversarial/2026-12-26-gate-promotion-361.md) | A 판정·도구 / B 절차 문서 | PASS |
| 2026-12-21 | FULL | [T-510 베이스와 배포 검증 #285](adversarial/2026-12-21-container-bases-285.md) | A 핀·출처 / B 운영 대조 | PASS |
| 2026-12-21 | FULL | [창 복귀 시 재인증 #281](adversarial/2026-12-21-settings-281.md) | A 계약 / B 격리 | PASS |
| 2026-12-21 | FULL | [관리자 설정 #280 · 3차](adversarial/2026-12-21-settings-280-post-fix-02.md) | A 계약 / B 권한 | PASS |
| 2026-12-21 | FULL | [관리자 설정 #280 · 2차](adversarial/2026-12-21-settings-280-post-fix.md) | A 계약 / B 권한 | BLOCK |
| 2026-12-21 | FULL | [관리자 설정 #280 · 1차](adversarial/2026-12-21-settings-280.md) | A 계약 / B 권한 | BLOCK |
| 2026-12-20 | FULL | [파일 보존과 상태 표시 #272](adversarial/2026-12-20-integration-272-post-fix-06.md) | A 운영 / B 기능 | 공용 변경 통과, 두 소비자 후속 |
| 2026-12-20 | FULL | [실행 이력 보호 재검토 #272](adversarial/2026-12-20-integration-272-post-fix-05.md) | A 운영·권한 / B 기능·계약 | 해당 범위 통과, 교차 검증에서 추가 수정 요청 |
| 2026-12-20 | FULL | [읽기 실패와 잠금 #272](adversarial/2026-12-20-integration-272-post-fix-04.md) | A 운영·권한 / B 기능·계약 | 수정 요청 |
| 2026-12-20 | FULL | [복원 중단과 보존 #272](adversarial/2026-12-20-integration-272-post-fix-03.md) | A 운영·권한 / B 기능·계약 | 수정 요청 |
| 2026-12-20 | FULL | [변경 후 전체 검토 #272](adversarial/2026-12-20-integration-272-post-fix-02.md) | A 운영·권한 / B 기능·계약 | 수정 요청 |
| 2026-12-20 | FULL | [운영·화면·서비스 통합 #272](adversarial/2026-12-20-integration-272-post-fix.md) | A 운영·권한 / B 기능·계약 | 수정 요청 |
| 2026-12-20 | FULL | [기반 SDK 및 백업 #272](adversarial/2026-12-20-integration-272.md) | A 운영·권한 / B 기능·계약 | 수정 요청 |
| 2026-12-17 | 코드 FULL | [공용 설정·메뉴·역할](adversarial/2026-12-17-t223.md) → [재검토](adversarial/2026-12-17-t223-post-fix.md), 0528d9e → 0353cf4 → b5386b3 → 4040e2c | A 소비자 계약·프런트 / B 백엔드·릴리스·정본 | 최초 A·B BLOCK → 수정 후 A·B PASS |
| 2026-12-17 | CI FULL | [공통 CI 속도 개선](adversarial/2026-12-17-ci-speed.md) → [재검토](adversarial/2026-12-17-ci-speed-post-fix.md), edbc1d5b → 2e953934 → 6c7aaf8c → c2841181 | A 워크플로 의미론 / B gate 정합 | 수정 후 GO |
| 2026-12-14 | 코드 FULL | [개별 호출의 오류 표시](adversarial/2026-12-14-ops-call-first-error.md), 7a2a3ab2 | A 계약 / B 렌더링 | GO |
| 2026-12-14 | 문서 FULL | [공유 토큰 갱신 안내](adversarial/2026-12-14-shared-vendor.md) → [공유 토큰 절차 재검토](adversarial/2026-12-14-shared-vendor-post-fix.md), 6227e4d4 → 57681fb1 | A 원장 / B 재현성 | P2 수정 후 GO |
| 2026-12-14 | 코드 FULL | [복사 설치 핀](adversarial/2026-12-14-local-pins.md), 1e89a18 | A 경로·정합성 / B 설치·회귀 | 수정 후 GO |
| 2026-12-13 | 코드 FULL | [원천 상태 확대](adversarial/2026-12-13-source-notice.md), 25516411 | A 호환성 / B 접근성 | GO |
| 2026-12-13 | 코드 FULL | [운영 콘솔 개요](adversarial/2026-12-13-ops-dashboard.md), 5c793ee | A 탐색·접근성 / B 데이터·권한 | 수정 후 GO |
| 2026-12-13 | 코드 FULL | [운영 콘솔 메뉴](adversarial/2026-12-13-ops-nav.md), 3041a08d | A 호환성 / B 접근성 | GO |
| 2026-12-13 | 코드 FULL | [자원 용량과 확대](adversarial/2026-12-13-resource-units.md), 16bbcf7 → 9a8b7ff | A 배포·정책 / B 확대·접근성 | P2·P3 수정 후 GO |
| 2026-12-13 | 코드 FULL | [dev13과 UI 0.2.15](adversarial/2026-12-13-dev13.md), 348627e → 48dd73a → e8bcc54 | A 무결성 / B 소비자 정책 | 고지 수정 후 GO |
| 2026-12-13 | 코드 FULL | [운영 콘솔 자원 화면](adversarial/2026-12-13-resources.md), ee97809 → 8431295 | A 지표 수집 / B 화면과 계약 | 변경 요청 → GO |
| 2026-12-13 | 코드 FULL | [dev12 버전 정책](adversarial/2026-12-13-dev12.md), d99322d | A 패키지 무결성 / B 소비자 정책 | GO |
| 2026-12-13 | 코드 FULL | [실패 집계 순서](adversarial/2026-12-13-ops-order.md), bf953b9 | A PostgreSQL / B 전달 계약 | GO |
| 2026-12-13 | 코드 FULL·post-fix(T-325) | [실패 저장소](adversarial/2026-12-13-t325.md) e5161db → [수정](adversarial/2026-12-13-t325-post-fix.md) 5edf1a8 | A PostgreSQL / B Dagster·보안 | BLOCK → GO_WITH_FOLLOW_UP·PASS |
| 2026-12-13 | 코드 FULL | [운영 기록 큐 종료](adversarial/2026-12-13-ops-sink-shutdown.md), f9d0c3d | A 비동기 런타임 / B 소비자 계약 | 두 PASS, 열린 지적 없음 |
| 2026-12-12 | 코드 FULL·post-fix(T-324) | [운영 콘솔 로그·호출·타임라인 화면](adversarial/2026-12-12-ops-console-logs-calls-timeline.md), 0137358 | A 계약·접근성·보안 / B React 상태·실시간·소비자 API | 최초 CONDITIONAL·BLOCK(P1 1) → [post-fix](adversarial/2026-12-12-ops-console-logs-calls-timeline-post-fix.md) 1차 CONDITIONAL·BLOCK(P1 1) → 2차 두 PASS, 남은 P3 반영 |
| 2026-12-12 | 코드 FULL·post-fix(T-322) | [운영 콘솔 P0b](adversarial/2026-12-12-ops-console-p0b.md), 50c8d45/d3dadfd | A PostgreSQL·동시성 / B 보안·계약·규칙 | 최초 FAIL·PASS-with-fixes → 재검토 두 PASS-with-fixes, 차단 지적 반영 |
| 2026-12-12 | 코드 FULL·post-fix(T-320) | [운영 콘솔 P0 공용 프리미티브](adversarial/2026-12-12-ops-console-p0.md), 5bc58d6·360f4ae/0f0c1f8 | A 분산·PostgreSQL·WS / B 보안·계약·UI | 최초 PASS-with-fixes·FAIL → A 재검토 PASS-with-fixes·B 재검토 FAIL(N-1 ReDoS) → 모두 수정 반영 |
| 2026-12-12 | 문서 FULL·post-fix(설계 초안) | [운영 콘솔 설계·ADR-022·023](adversarial/2026-12-12-ops-console-design.md), c74bab1/88718b5 | A 분산·PostgreSQL / B 보안·계약·경계 | 최초 FAIL·PASS-with-fixes → 재검토 두 PASS-with-fixes, 승인 전 수정 2차 반영 |
| 2026-11-18 | FULL 원본·종료 보존 | [VirtualTable overflow PR68](adversarial/2026-11-18-common-virtual-table-overflow.md), f571767/merge706aaa | 원 A 컴포넌트·반응형 / 원 B 불변 artifact·소비자 | 두 PASS·P0~P3 각 0, 원본·manifest bytes 보존; 실제 main pack/catalog는 후속 evidence |
| 2026-11-17 | 문서 FULL(결정 기록·task DAG) | [ADR-019·ADR-020·T-416](adversarial/2026-11-17-adr-019-020-owner-decisions.md), aa3e0bc | A 문서·원장 / B workflow·검사기 사실 | 두 PASS-with-fixes·BLOCKER 0, P1 7건 FIXED, post-fix 재검토 NOT_RUN |
| 2026-11-13 | FULL 반복·원문/closure 정산 | [도구 선택 guard](adversarial/2026-11-13-build-toolchain-closure.md), 제품941d | 동일 원 A 입력·계약 / 원 B 실행·출처 | 최종 두 SOURCE PASS·신규/미해결0, 과거 BLOCK/CONDITIONAL 보존·제품CI4/15 SUCCESS; closure exactCI 별도 |
| 2026-11-12 | 최종 사실 입력5 문서 정산 | [원문·판정](adversarial/2026-11-12-consumer-sdk-final.md#입력5-최종-사실출처-검토-정산), 37a264b | 동일 원 A UI·수용 / 원 B 출처·보존 | 두 PASS·신규0, 원문 pending 보존·정확 후보 CI3/9 SUCCESS; 최종 closure head CI 별도 |
| 2026-11-12 | Transport184~186 메뉴·지도·최신 운영 정산 | [현재 정산](adversarial/2026-11-12-consumer-sdk-final.md#최종-운영-수용-6개-정산), bd08/mergef30 | 동일 원 A UI·계약 / 원 B 출처·배포 | source2·helper3·실행4 두 PASS, 이전 실패 보존·실제 정상9 PASS; 현재 출판 후보의 원2검토·CI는 별도 |
| 2026-11-12 | Transport183 모바일 메뉴 원문·정산 | [기록](adversarial/2026-11-12-consumer-sdk-final.md#transport183-모바일-메뉴-원문과-머지-정산), cd4/merge47a | 원 A UI·스크롤 / 원 B 격리·출처 | 원 두 BLOCK 보존 → 자기 지적 FIXED·소스/실행/CI종료 PASS·신규0, 실제 새 키 운영 수용 별도 |
| 2026-11-12 | Transport182 기존 관리자 기능 보존 원문·정산 | [기록](adversarial/2026-11-12-consumer-sdk-final.md#transport182-기존-관리자-기능-보존의-원-검토머지-정산), c3/merge6b75 | 원 A UI·계약 / 원 B 기능·출처 | 원 두 입력1 BLOCK → 자기 지적 FIXED·소스/실행 PASS, merged tree 일치, 실제 관리자 수용 별도 |
| 2026-11-12 | SDK 원문·머지 정산 | [Transport 두 UI 선택](adversarial/2026-11-12-consumer-sdk-final.md), e533/merge508b | 원 A 계약·격리 / 원 B 출처·배포 | 두 COMBINED SOURCE PASS·신규0·정확 CI 성공·실제 Transport 수용 후속 |
| 2026-11-12 | 문서 출판·사실 정산 | [소비자·SDK와 배포 원문 정산](adversarial/2026-11-12-consumer-sdk-final.md), 입력1/1742·입력2/79ed | 원 A 문서·계약 / 원 B 출처·배포 | 두 입력 모두 두 PASS·신규0, 정확 CI 성공·실제 완료5·Transport 후속 |
| 2026-11-12 | FULL·원문 정산 | [Common7·Scope2](adversarial/2026-11-12-common7-scope2-final.md), [소비자·SDK](adversarial/2026-11-12-consumer-sdk-final.md) | 원 A UI·계약 / 원 B 패키징·CI | 범위별 SOURCE PASS·자기 지적 FIXED, 이전 BLOCK 보존·실제 배포 별도 |
| 2026-11-11 | FULL·1차 | [Radix 공통화](adversarial/2026-11-11-radix-unification.md), 789e6d2/7402214 | A UI·접근성 / B 패키징·CI·고지 | 두 BLOCK·수정 및 재검토 중 |
| 2026-10-23 | FULL·소스 정산 | [workspace metadata 갱신 주기](adversarial/2026-10-23-workspace-refresh-closure.md), 89ea368 | A 실행·복구 / B SDK·패키징 | 두 SOURCE PASS·OPEN0·CI8SUCCESS·소비자/운영 별도 |
| 2026-10-18 | FULL·통합 delta | [daemon 풀·영속 webserver 합집합](adversarial/2026-10-18-daemon-pool-union-closure.md), ff849ea | A 계약·의존성 / B 설치·패키징 | 두 SOURCE PASS·P3 FIXED·CI14SUCCESS·운영 별도 |
| 2026-10-18 | FULL·반복 post-fix | [영속 Dagster 제출·PG 연결 정책](adversarial/2026-10-18-native-submit-closure.md), 제품89291f3 / 문서7d46df6 | B PG·패키징 / C native 계약·경합 | 두 SOURCE PASS·P1/P2 FIXED·CI14SUCCESS·운영 별도 |
| 2026-10-18 | FULL·집계 후속 | [현재 원천 주소 확인 시각](adversarial/2026-10-18-address-summary-closure.md), 제품522525a / base33a3382 | A 계약·소비자 / B SQL·정합 | 두 독립 SOURCE PASS·OPEN0·제품CI8SUCCESS·소비자/운영 별도 |
| 2026-10-18 | FULL4·post-fix | [주소 갱신 커서·backoff](adversarial/2026-10-18-reverse-address-refresh-r4-post-fix.md), 제품c067a7f / basec485958 | A source·신뢰 / B DB·누락 | 두 독립 SOURCE PASS·r3 P1/P2 FIXED·소비자/운영 별도 |
| 2026-10-18 | FULL·post-fix | [VWorld·Kakao 주소 갱신](adversarial/2026-10-18-reverse-address-refresh-post-fix.md), 제품0f768a1 / basec485958 | A 신뢰 경계 / B 복구·DB | 두 독립 Common SOURCE PASS·4 finding와 자체 기아 반례 FIXED·소비자 운영 별도 |
| 2026-10-16 | FULL5·최종 소스 | [stdlib bytecode 빌드 CLI](adversarial/2026-10-16-stdlib-bytecode-closure.md), 제품0845857 / 검토344d91c | A 빌드·계약 / D 범위·패키징 | 두 독립 SOURCE_PASS·OPEN0·실제 이미지/CPU 효과 별도 |
| 2026-10-16 | FULL8·최종 문서 보존 | [Common36 docs200](adversarial/2026-10-16-common36-docs200-closure.md), 200a350 / base60b252e | A 실제 계약 / C gate·시간순서 | 두 독립 PASS·원문 byte 보존·제품/규범 변경0 |
| 2026-10-16 | 실제 native 격리 통합 | [Common36 전체 시나리오](adversarial/2026-10-16-common36-native-live-closure.md), 제품5d2·SDK1.13.24 | source root·A / 실행 D | 15 gate PASS·control2 동시 보호·센서별2tick·정상종료·운영 효과 별도 |
| 2026-10-16 | 실제 격리 lab·역사 부분 검증 | [Common36 composite 증거](adversarial/2026-10-16-common36-historical-partial-closure.md), 제품5d2ad2b·r2 보존 DB | 실행 D / 독립 root·C | child1/두 센서 postchild2tick 양성·controls 동시 보호 순서 HOLD·원 실패 유지 |
| 2026-10-16 | FULL4·최종 소스 | [PID1 leader clock](adversarial/2026-10-16-pid1-leader-clock-closure.md), 제품a34cbd8 / 검토5d2ad2b | A proc·SDK / C clock·가드 | 두 독립 SOURCE PASS·OPEN0·실제 재드릴 별도 |
| 2026-10-16 | FULL9·최종 소스 | [다중 job 인프라 재시도](adversarial/2026-10-16-multi-job-retry-closure.md), 제품1b599c4 / 검토03396709 | A SDK·인계 / B(팀 D) 귀속·SQLite·회귀 | 두 독립 PASS·열린0·소비자 운영 별도 |
| 2026-10-16 | FULL·post-fix·활성화 전제 | [Native incarnation 복구](adversarial/2026-10-16-native-incarnation-closure.md), 제품d1aa4bb / 문서7f915e5 | A launcher·SDK / B(팀 C) 소유권·활성화 | 두 독립 PASS·P1/P2 FIXED·정정 BLOCK 보존·소비자 운영 별도 |
| 2026-10-16 | FULL·post-fix | [Dagster gRPC 조회·복구 분리](adversarial/2026-10-16-grpc-health-closure.md), 제품1511e3d / 검토d247d19 | A RPC·예산·target / B 패키징·CLI·소비자 | 두 독립 PASS·proxy P2 FIXED·새 열린0·운영 채택 별도 |
| 2026-10-16 | FULL·post-fix | [경량 HTTP 생존 점검](adversarial/2026-10-16-http-health-closure.md), 제품001b03e / 검토b483f5f | A HTTP·예산·CLI / B core-only·소비자·패키징 | 두 독립 PASS·P2 2건 FIXED·새 열린0·소비자 운영 별도 |
| 2026-10-15 | FULL·최종 immutable | [Dagster RPC·복구 가이드](adversarial/2026-10-15-dagster-rpc-recovery-guide.md), `61f93d98` | A SDK·복구 / B 정본·운영 | 두 독립 PASS·P3 2건 FIXED·운영 검증 별도 |
| 2026-10-15 | FULL·post-fix | [Geo 이전·중지 복구 가이드](adversarial/2026-10-15-geo-dagster-cutover-guide-post-fix.md), `7594a717` | A SDK·복구 / B 정본·검증 | 두 독립 PASS·4 finding FIXED·운영 검증은 별도 |
| 2026-10-06 | FULL113·반복 post-fix | [Map 경량 health·bounded tick 소비 검증](adversarial/2026-10-05-map-health-closure.md), Common `a960` / Map `1a3c` / PinVi `0058` | A 복구·DB·메모리 / B UI·인증·빌드 | 두 독립 FULL 리뷰 PASS·실제 재구축/UI4/D1 11/D2 PASS·운영 증거는 report 현재 절 참조 |
| 2026-10-05 | FULL·반복 post-fix | [Geo 시각 구성·복구](adversarial/2026-10-05-geo-common.md), `73e3ff8` | A UI·계약 / B 정합·예산 | 두 최종 PASS·열린0·69 Python/48 UI·Geo 실환경13항목×2브라우저 |
| 2026-10-04 | full·반복 post-fix·handoff | [Transport 공통 채택](adversarial/2026-10-04-transport-adoption-closure.md), `430a9e9` | James 공개 계약 / Popper 복구·예산 | 두 판정 PASS·기존 finding FIXED·56 tests 양 버전·CI·격리 live PASS |
| 2026-10-04 | full·post-fix·final delta | [Dagster 복구·메모리·공용 UI](adversarial/2026-10-04-dagster-recovery.md), common ed47e9a/weather74882e1 | A UI·artifact / B recovery·memory | 8 finding FIXED·최종 코드 PASS·live/회귀/코드 CI PASS |
| 2026-09-29 | full WSL post-fix | [T-215 최종 판정](adversarial/2026-09-29-t215-wsl-post-fix.md), `b4a3a77` | A 인증·신뢰 경계 / B UI·패키징·CI | **A/B 코드 PASS, 설치·후보 CI 통과, 열린 finding 0** |
| 2026-09-29 | full WSL | [T-215 WSL 정식 리뷰](adversarial/2026-09-29-t215-wsl.md), `dd084f1` | A 인증·라우트 / B UI·패키징·CI | 코드 A/B PASS, merge BLOCK: 동적 tarball CI integrity 수정 필요 |
| 2026-09-29 | 파일 스냅샷 보조·delta | [T-215 로그인·메뉴](adversarial/2026-09-29-t215.md), SHA256 고정 | A 보안·라우팅 / B React·접근성·배포 | 코드 finding FIXED, **A/B merge BLOCK**, 최신 런타임·lock·정식 commit gate 미완료 |
| 2026-09-09 | full post-fix | [T-010 최종 통합 판정](adversarial/2026-09-09-t010-post-fix.md), `5b77390` | A 입력·계약·재현성 / B CI·보안·배포 경계 | **A PASS / B PASS, 신규·잔여 P0/P1/P2 0건** |
| 2026-09-08 | full MDX 파서 전환·post-fix | [T-103 근본 수정 최종 판정](adversarial/2026-09-08-t103-parser-post-fix.md), `49d3867` | A AST·Unicode·계약 / B 의존·CLI·실패·CI | **A PASS / B PASS, 신규·잔여 finding 0** |
| 2026-09-08 | full post-fix 04 | [T-104·T-020·T-021 최종 통합 판정](adversarial/2026-09-08-t104-t020-t021.md), `2ca6b0c` | A 토큰/WCAG/CSS / B GPL/evidence/DAG | **A PASS / B PASS, 누적 finding 모두 FIXED** |
| 2026-09-08 | full post-fix 01 | [T-102 최종 통합 판정](adversarial/2026-09-08-t102-post-fix-01.md), `ded1631` | A 토큰 의미·CSS 적용 범위 / B parser·경로·redaction·CI | **A PASS / B PASS, 신규 finding 0** |
| 2026-09-07 | docs post-fix | [T-101 CI 표준 문서 후속 판정](adversarial/2026-09-07-t101-ci-docs-post-fix.md), `6ab650d` | A 표준·workflow / B CI 순서·소유 경계 | **A PASS / B PASS, 신규 finding 0** |
| 2026-09-07 | full post-fix 01 | [T-101 토큰 패키지 최종 판정](adversarial/2026-09-07-t101-post-fix-01.md), `4c33a5d` | A DTCG·Tailwind·브라우저 / B CI·drift·CSS·이관 | **A PASS / B PASS, 누적 finding 모두 FIXED** |
| 2026-09-07 | full post-fix 07 | [T-011 최종 판정](adversarial/2026-09-07-t011-post-fix-07.md), `4680bac` | A 입력·경계 / B redaction·교차 OS | **A PASS / B PASS, 누적 finding 모두 FIXED** |
| 2026-09-07 | full post-fix 06 | [T-011 재검토](adversarial/2026-09-07-t011-post-fix-06.md), `56d6ae1` | A 경계·입력 / B redaction·교차 OS | A BLOCK / B BLOCK, registry 원문 노출 수정 후 재검토 |
| 2026-09-07 | full post-fix 05 | [T-011 재검토](adversarial/2026-09-07-t011-post-fix-05.md), `94c445e` | A 경계·입력 / B redaction·교차 OS | A BLOCK / B BLOCK, app·validator 경계 수정 후 재검토 |
| 2026-09-07 | full post-fix 04 | [T-011 재검토](adversarial/2026-09-07-t011-post-fix-04.md), `22f9333` | A 경계·입력 / B redaction·교차 OS | A BLOCK / B BLOCK, 중간 symlink 경계 수정 후 재검토 |
| 2026-09-07 | full post-fix | [T-016 공용 범위 재점검 최종 판정](adversarial/2026-09-07-t016-common-scope-post-fix.md), `a9fc2f5` | A 정본·task DAG / B 외부 gate·tag/source | **A PASS / B PASS, 누적 finding 모두 FIXED** |
| 2026-09-07 | full post-fix 01 | [T-005c post-fix 판정](adversarial/2026-09-07-t005c-post-fix.md), `03f2cae` | A parser·YAML·Node / B CI·redaction·path | A BLOCK / B BLOCK, 누적 8개 고유 finding 재수정 후 재검토 |
| 2026-09-07 | full post-fix 03 | [T-005c 최종 판정](adversarial/2026-09-07-t005c-post-fix-03.md), `5807e53` | A parser·YAML·구조 / B redaction·정책·Docker | **A PASS / B PASS, 누적 finding 모두 FIXED** |
| 2026-09-07 | docs post-fix | [T-005c 문서 최종 판정](adversarial/2026-09-07-t005c-docs-post-fix.md), `7b35ff0` | A/B 문서·evidence·정합성·공백 | **A PASS / B PASS, docs finding 모두 FIXED** |
| 2026-09-07 | full post-fix 02 | [T-005c post-fix 02](adversarial/2026-09-07-t005c-post-fix-02.md), `ae6d257` | A parser·구조·출력 / B CI·redaction·정책·Docker | A BLOCK / B BLOCK, 잔여 OPEN 6개 |
| 2026-09-07 | full | [T-005c workflow 정적 보고](adversarial/2026-09-07-t005c.md), `5526c01` | A parser·YAML·Node / B CI·정합·redaction | A BLOCK / B BLOCK, 8개 고유 finding 수정 후 post-fix 재검토 |
| 2026-09-07 | full post-fix 04 | [T-005b 최종 판정](adversarial/2026-09-07-t005b-post4.md), `5b68758` | A marker·requirements / B Poetry·URL | **A PASS / B PASS, 누적 finding 모두 FIXED** |
| 2026-09-07 | full post-fix 03 | [T-005b 세 번째 재검토](adversarial/2026-09-07-t005b-post3.md), `1863721` | A marker·입력 / B URL·정본 | A BLOCK / B BLOCK, marker 경계 수정 후 재검토 |
| 2026-09-07 | full post-fix 02 | [T-005b 두 번째 재검토](adversarial/2026-09-07-t005b-post2.md), `ca461c4` | A marker·requirements / B URL·Poetry | A BLOCK / B BLOCK, 잔여 marker·URL 수정 후 재검토 |
| 2026-09-07 | full post-fix | [T-005b 재검토](adversarial/2026-09-07-t005b-post-fix.md), `cdf7ba0` | A requirements·범위 / B Poetry·Git | A BLOCK / B BLOCK, 잔여 6개 finding 수정 후 재검토 |
| 2026-09-07 | full | [T-005b 최초 통합](adversarial/2026-09-07-t005b.md), `12570cc` | A requirements·범위 / B Poetry·정본 | A BLOCK / B BLOCK, finding 수정 후 재검토 |
| 2026-09-07 | full post-fix 03 | [T-005a 최종 판정](adversarial/2026-09-07-t005a-post3.md), `3c5801f` | A 입력·PEP 735 / B git ref·정본 | **A PASS / B PASS, 8 finding FIXED** |
| 2026-09-07 | full 통합 | [T-005a 최초·수정 통합](adversarial/2026-09-07-t005a.md), `3bc0f47` → `3c5801f` | A uv 입력·workspace / B lock·Python 축 | 최초 BLOCK 후 **최종 PASS / PASS** |
| 2026-09-07 | full post-fix | [T-009 최종 판정](adversarial/2026-09-07-t009-post-fix.md), f15072f | A 검사기·입력 / B CI·정본 | **A PASS / B PASS, 8 finding FIXED** |
| 2026-09-07 | full | [T-009 CI·정보 검사](adversarial/2026-09-07-t009.md), 45c2388 | A 검사기·입력 / B CI·정본 | A BLOCK / B BLOCK, 8 finding 수정 후 재검토 대기 |
| 2026-09-07 | full post-fix 03 | [T-015 최종 판정](adversarial/2026-09-07-t015-post-fix-03.md), 95c139f | A 정본·실행 / B source·발행 | **A PASS / B PASS, 누적 9 finding FIXED** |
| 2026-09-07 | full post-fix 02 | [T-015 재검토](adversarial/2026-09-07-t015-post-fix-02.md), d1c7263 | A 정본·DAG / B 발행·CI | A BLOCK / B BLOCK, 기존 7건 FIXED·잔여 발행 경로 2개 ID 수정 후 재검토 |
| 2026-09-07 | full post-fix | [T-015 재검토](adversarial/2026-09-07-t015-post-fix.md), ae86185 | A 정본·DAG / B 발행·CI | A PASS / B BLOCK, 기존 5건 FIXED·새 2건 수정 후 재검토 |
| 2026-09-07 | full | [T-015 미게시·구현 선행](adversarial/2026-09-07-t015.md), a28c2a7 | A 정본·DAG / B 소스·릴리스 | A BLOCK / B BLOCK, 5 finding 수정 후 재검토 |
| 2026-09-07 | full post-fix | [T-005 최종 판정](adversarial/2026-09-07-t005-post-fix.md), f050997 | A npm·수치 / B 정책·evidence | **A PASS / B PASS, 9 finding FIXED** |
| 2026-09-07 | full | [T-005 버전 판정](adversarial/2026-09-07-t005.md), 409b95c | A npm·수치 / B 정책·evidence | A BLOCK / B BLOCK, 9 finding 수정 후 재검토 |
| 2026-09-07 | full post-fix 02 | [T-003 최종 판정](adversarial/2026-09-07-t003-post-fix-02.md), a2c1891 | A 검사기 / B 출처·전달 | **A PASS / B PASS, 6 finding FIXED** |
| 2026-09-07 | full post-fix | [T-003 재검토](adversarial/2026-09-07-t003-post-fix.md), 951b443 | A 검사기 / B 출처·전달 | A BLOCK / B PASS, 확장자 별칭 P1 잔여 |
| 2026-09-07 | full | [T-003 고지·SPDX](adversarial/2026-09-07-t003.md), 017fef1 | A 검사기 / B 출처·전달 | A BLOCK / B BLOCK, 6 finding 수정 후 재검토 대기 |
| 2026-09-06 | full 종료 post-fix | [Phase 0 최종 판정](adversarial/2026-09-06-phase0-closure-post-fix.md), fafb3f6 | A 도구·CI / B 계획·계약 | **A PASS / B PASS, 모든 finding FIXED** |
| 2026-09-06 | full 종료 delta | [Phase 0 종료 대조](adversarial/2026-09-06-phase0-closure.md), 8fb1334 | A 도구·CI / B 계획·계약 | A BLOCK / B CONDITIONAL, T-009 숨은 선행 |
| 2026-09-06 | full post-fix 03 | [Phase 0 세 번째 재검토](adversarial/2026-09-06-phase0-post-fix-03.md), 5670642 | A 도구·CI / B 계획·계약 | A PASS / B PASS, 15 finding FIXED |
| 2026-09-06 | full post-fix 02 | [Phase 0 두 번째 재검토](adversarial/2026-09-06-phase0-post-fix-02.md), 84759b6 | A 도구·CI / B 계획·계약 | A PASS / B CONDITIONAL(B-P2-09) |
| 2026-09-06 | full post-fix | [Phase 0 재검토](adversarial/2026-09-06-phase0-post-fix.md), 12fb3a8 | A 도구·CI / B 계획·계약 | A BLOCK(A-P1-05) / B PASS |
| 2026-09-06 | full | [Phase 0](adversarial/2026-09-06-phase0.md), d3712a8 → post-fix 대기 | A 도구·CI / B 계획·계약 | 최초 BLOCK·수정 재확인 대기 |

## 새 리뷰 시작

[적대적 리뷰 템플릿](adversarial/TEMPLATE.md)을 복사해 새 파일을 만들고, [agent workflow](../runbooks/agent-workflow.md)의 2인 리뷰 gate를 따른다. 일반 작업 시작 시 이 아카이브 전체를 읽지 않는다.

- [2026-10-05 PinVi 채택 후속](adversarial/2026-10-05-pinvi-common.md): runtime cap 미확인·nullable migration, 두 독립 post-fix PASS와 소비자 live 4PASS.

- [2026-11-11 Radix 수정 후 재리뷰2차](adversarial/2026-11-11-radix-unification-postfix-2.md): A/B CONDITIONAL, 최초21건 FIXED·새P2/P3각1건 OPEN.
