# 공통 CI 속도 개선 post-fix 재검토 B — gate 정합

- 실행: Reviewer B(같은 서브에이전트 재개), 2026-12-17T21:29:37+09:00–21:31:32+09:00, 읽기 전용
- 확인 commit: `2e953934f95f8c5c74bfba1605711512b432a36e`(parent `edbc1d5bc16e…`, worktree HEAD·PR headRefOid 일치). `git diff edbc1d5 2e95393` 17개 파일과 Reviewer A 원본을 읽었다.
- 검증(오류 0): `validate_document_links`(1075), `validate_plan`(157), `git diff --check edbc1d5 2e95393`, `scan_secrets`·`check_prod_redaction --base edbc1d5`(17개 파일, 발견 0). NOT_RUN: 실제 CI(pending), actionlint, 실제 경로 필터 평가, journal 측정 수치 재검증
- verdict: `PASS`(P0·P1·P2 미해결 없음, B-P3-11~14는 같은 PR 반영 권고)

## 기존 finding 재확인

| ID | 결과 | 비고 |
|---|---|---|
| B-P1-01 | 해결 | 6개 문서 정정. job 배치만 바꾼 것은 결정 번복이 아니므로 ADR 색인 규칙 4(본문·규칙 문서 동기화)가 적용되고, 원문 보존 + 하위 불릿 + 상태줄 보충 방식이 규칙에 맞다. 색인 행은 원래 보충 문구를 싣지 않는다. design-brief D-03·D-18, T-009:21, T-102:24는 결정 레지스터·완료 task 기록이라 수용 |
| B-P2-01 | 핵심 해결, 일부 잔여 | 트리거·release `NOT_RUN`·발행 차단 명시. 내용 칸 "starlette 0.4x/1.6 매트릭스"는 남음 → B-P3-11 |
| B-P2-02 | 해결 | journal에 측정 근거·`rulesets=[]`·`NOT_RUN(ruleset 없음, 문서만 갱신)`·bd308c4 사유 |
| B-P3-01 | 해결 | 실제 check 이름, 낡은 문장 정리 |
| B-P3-02 | 해결 | §9에 기록 위치·merge 비차단, agent workflow가 §9로 연결. CI 목록의 `common frontend` 누락은 기존 문제이며 §9 링크로 보완되어 수용 |
| B-P3-03 | 해결 | §9 잔여 위험, `::notice::` 병행 |

## 새 finding

| ID | 심각도 | 위치·근거 | 권고 |
|---|---|---|---|
| B-P3-11 | P3 | §9 python-package 내용 칸, `architecture/packages.md:120`, dev-environment 3' 행의 "starlette 0.4x/1.6 매트릭스". 실제 job은 `recovery`(3.11/3.13)·`ops-postgres`. 기존 문제이며 report가 B-P2-01을 FIXED로 표시해 놓쳤다 | 실제 job으로 고치거나 "트리거 FIXED / 내용 칸 DEFERRED"로 분리 |
| B-P3-12 | P3 | 통합 report: A-P2-02 FIXED의 근거(PR 본문 실측)는 아직 미수행. 재검증 열에 실행 결과(오류 0, 문서 수)가 없다. "Post-fix commit: 이 report를 포함한 다음 commit"은 부정확(report는 2e95393에 포함) | 측정 전까지 NOT_RUN(CI pending)으로 표기, 결과 수치 기재, 문구 정정 |
| B-P3-13 | P3 | manifest에 base 오기 정정 표기가 없다. B evidence 표 B-P1-01 행이 "7행만 수정"과 "4행과 8행이 반대"를 함께 적어 모순(원문의 "4행"은 hunk 위치 오독, 실제 7행) | manifest에 "작성 당시 `f3342f8bf`, 2026-12-17 정정" 한 줄, evidence는 7행으로 통일 |
| B-P3-14 | P3 | §9 표 python-package·common frontend 트리거 칸에 `workflow_dispatch`가 없다(아래 문단에는 있음) | 트리거 칸에 추가 |

## delta 회귀

`workflow_dispatch`는 읽기 권한·concurrency 충돌이 없고 실행에 쓰기 권한이 필요하다. 300파일 설명은 GitHub 문서와 일치한다. docs.yml 주석은 `_scan.policy()`와 일치한다. 다만 Windows PR `--base`의 이득이 작을 수 있고(A 측정 `--base` 36초 중 policy 34.5초) 대가로 PR 단계 Windows working-tree 검증을 잃으므로 실측으로 재평가해야 한다(B-P3-12 연결). `::notice::`는 성공을 위장하지 않는다. ADR-014 문단과 표의 NOT_RUN 서술이 일치한다. journal 위치와 index 행이 규칙에 맞다.

## 잔여 위험

실제 CI 결과 미확인, Windows `--base` 단축 미측정, python-package의 release push `NOT_RUN`(기존 문제, 별도 변경).
