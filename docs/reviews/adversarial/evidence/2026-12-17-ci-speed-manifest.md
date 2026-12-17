# 공통 CI 속도 개선 독립 검토 기준

> 정정(2026-12-17): reviewer에게 전달한 판의 base는 오기 `f3342f8bf`였다. 아래는 실제 parent로 정정한 값이다.

- 기준 commit `edbc1d5bc16e41f2256a5f658a3efe3d6a4e4911`(PR #247, branch `claude/ci-speed`), base `f3342f84d6a68a74c3b7f043539b74d2a221caf6`(`origin/main`)
- 요청: 사용자 요청 "kor-travel-common GitHub Actions CI 속도 개선". 재사용 워크플로 인터페이스와 `packages/*`·`tools/*` 소스는 범위 밖이다.
- 변경 파일: `.github/workflows/docs.yml`·`frontend.yml`·`python-package.yml`, `docs/standards/ci-deploy.md` §9, `docs/runbooks/branch-protection.md`·`agent-workflow.md`, `docs/dev-environment.md`
- 측정 근거: 최근 성공 run의 job·step 시간(GitHub API). 큰 지연(27–42분)은 계정 동시 실행 한도로 인한 job queue(1,400–2,000초)였다. docs의 실제 critical path는 secret-scan(60–110초) → `tools (windows-2025)`(7–11분)였다. 전체 트리 비밀·운영 정보 검사의 시간은 vendor lightningcss tgz 재귀 해제가 대부분이다(텍스트 정규식 합계 약 9초).
- 수용 기준: main·release push 경로와 `packages` artifact gate 보존, 필수 검사 이름 변경의 문서 반영, 경로 필터의 기본 실행(deny-by-default)과 교차 입력 재포함, 실행하지 않은 검사를 통과로 표시하지 않음.
- 격리: commit object-only(`git show`·`git diff f3342f84d6a6 edbc1d5`). 로컬 미커밋 파일은 근거로 삼지 않는다.
- 실행 가능한 검증: `git diff --check f3342f84d6a6 edbc1d5`, `python -B -X utf8 tools/validate_document_links.py`, `tools/validate_plan.py`, `tools/check_spdx.py`. CI 결과는 PR #247 check에서 확인한다.
- 전문 영역: A 워크플로 의미론(GitHub Actions 경로 필터·needs·matrix·캐시·이벤트별 동작과 누락 범위), B gate 정합(정본 문서·필수 검사·NOT_RUN 표기·release 경로·보안 검사 범위 축소의 위험).
