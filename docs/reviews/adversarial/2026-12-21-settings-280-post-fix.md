# 관리자 설정과 세션 격리 · 2026-12-21-settings-280-post-fix

FULL · COMPLETE · BLOCK

Common #280 · 6bb9d094..b9e53a84aa18f9f986a192fb3872913ccfe6f64b · 설정 권한·세션 경계·배포 파일 검토. 운영 환경과 소비자 저장소는 범위 밖이다.

[이전 검토](2026-12-21-settings-280.md)

[A 원문](evidence/2026-12-21-settings-280-post-fix-reviewer-a.md) · 06:43 KST · 계약과 회귀 · PASS

[B 원문](evidence/2026-12-21-settings-280-post-fix-reviewer-b.md) · 06:44 KST · 권한과 격리 · HOLD

B-P2-01 FIXED. 이전 계정의 재시도와 새로고침이 새 편집을 초기화할 수 있었다. 95077b02에서 세션·권한·조회 세대별로 콜백을 무효화하고 같은 키 재진입과 다른 계정 재로그인을 시험했다.

검토별 세부 시험과 정적 검토 범위는 원문에 기록했다. 별도의 시작 시각과 각 검토자의 전후 git 상태는 원문에 없는 경우 확인할 수 없다. 최종 설치 후보로 npm run check, lint, doctor, npm test를 통과했다. UI Vitest 1,487건과 Node 시험을 포함한다.
