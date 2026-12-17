# 공통 CI 속도 개선 2차 post-fix 재검토 B — gate 정합

- 실행: Reviewer B(같은 서브에이전트 재개), 2026-12-17T23:01:14+09:00–23:03:14+09:00, 읽기 전용, GitHub API 미호출
- 확인 commit: `6c7aaf8c75f407b9bd976e1c36da92a884e4e6bc`(parent `2e953934f95f…`, 로컬 HEAD 일치, 미push). `git diff 2e95393 6c7aaf8` 15개 파일
- 검증(오류 0): `validate_document_links`(1077), `validate_plan`(157), `git diff --check`, `scan_secrets`·`check_prod_redaction --base 2e95393`(15개 파일, 발견 0). NOT_RUN: 실제 CI, actionlint, concurrency 실제 관찰
- verdict: `PASS`(남은 finding 모두 P3, B-P3-21은 merge 전 완료 필요)

## B-P3-11~14 반영 확인

| ID | 결과 |
|---|---|
| B-P3-11 | 해결 — §9 행, `packages.md`, dev-environment 3' 행이 실제 job(`recovery` 3.11/3.13, `ops-postgres` PG18)과 일치 |
| B-P3-12 | 대부분 해결 — post-fix hash, 재검증 수치, A-P2-02 `FIXED(주석)` 한정. 잔여는 B-P3-21 |
| B-P3-13 | 해결 — manifest 정정 표기. 원 B evidence의 정정 주석은 사실·주체가 적혀 있어 수용. post-fix B evidence는 충실 |
| B-P3-14 | 해결 — 두 행 트리거 칸에 `workflow_dispatch` |
| 기타 | ADR 색인 상태 칸·design-brief D-03·D-18 포인터는 원문 보존, 색인 규칙 3에 맞음 |

## 조정자 요청 변경의 gate 영향

1. PR 전용 취소·push commit별 group: PR `<workflow>-<PR>-latest` cancel=true, push `<workflow>-refs/heads/main-<sha>` cancel=false, dispatch `<workflow>-<ref>-latest` cancel=false. main commit마다 결과가 남아 gate 무결성은 좋아진다. 대가는 main push 실행 누적에 따른 대기 증가다. 식 사용은 지원되고 dispatch·PR group은 서로 다르다.
2. guard npm 캐시: CI-14가 허용, checkout 뒤 setup-node라 lock 존재, guard 판 = `common-ref`, 오염 캐시는 `npm ci` sha512 검증에서 막힘, 호출 저장소 범위 격리, 입력·출력·실패 조건 불변. CHANGELOG 불필요 판단은 경계 사례 → B-P3-23.
3. §9 동시 실행: 실제 설정과 일치. docs의 `codex/release-*` branch별 최신은 ADR-014와 충돌하지 않는다(취소 run은 green이 아니므로 fail-closed). 연속 push 시 evidence 지연 → B-P3-22.

## 새 finding

| ID | 심각도 | 근거 | 권고 |
|---|---|---|---|
| B-P3-21 | P3 | post-fix report 결과 표·candidate hash 공란, 2차 finding disposition 부재, 통합 report가 약속한 Windows 실측 미기록 | merge 전 모두 채우고 index 결과 갱신. 실측 불가 시 `NOT_RUN(사유)` |
| B-P3-22 | P3 | commit별 group 근거는 release evidence가 중요한 `codex/release-*` push에 더 강한데 docs.yml만 release push를 branch-latest로 취소 | 모든 push를 commit별로 하거나 §9에 "취소 시 해당 SHA 재실행" |
| B-P3-23 | P3 | guard 캐시는 소비자 Actions cache 용량·post-job step이라는 가시 변화가 있고 CHANGELOG 선례(ADR-019 guard 항목)가 있다. 설명이 §9(common 자체 CI)에 있다 | 미릴리스 절에 한 줄, 재사용 워크플로 설명은 해당 절로 |
| B-P3-24 | P3 | "같은 run의 `tools (windows-2025)` 성공 확인"이 §9에만 있고 `docs/evidence/releases/frontend-artifact-update.md` 절차에는 없다 | 절차 문서에 한 줄 또는 §9 링크(A 판단 우선) |

## 잔여 위험

실제 CI·concurrency 미관찰, Windows `--base` 단축 미측정, 300파일 초과 PR·tools(windows) 확인은 운영 규칙 의존, python-package release push `NOT_RUN`(기존).
