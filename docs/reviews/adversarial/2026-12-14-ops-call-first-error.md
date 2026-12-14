# 개별 호출의 오류 표시

PR-173 · FULL · COMPLETE · 2026-12-14 15:00–15:01 KST

[검토 기준](evidence/2026-12-14-ops-call-first-error-manifest.md) · [계약 검토](evidence/2026-12-14-ops-call-first-error-reviewer-a.md) · [실행 검토](evidence/2026-12-14-ops-call-first-error-reviewer-b.md)

[재현 시험](https://github.com/digitie/kor-travel-common/commit/3061f6b78140504960441544da52a2d212bd1bdd)에서 개별 호출만 실패했다. 수정 후 packages/ui에서 `vitest run test/ops-explorer.test.tsx` 23건이 통과했다. 개별 호출에서 같은 쪽의 기존 행 유지 조건은 코드로 검토했다. 차단 사항 없음.

판정은 GO다.
