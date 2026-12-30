# Forest 의존성 검사 승격 검토

독립 검토 기준은 Common `0feda86cfdf19853cf2bf7d02d100c41f708f23a`이고, 대상은 Forest enforce 한 값이다. `64b906129e665f566717703cf5c08dabd7f34929`에서 한 줄만 바뀌었고 실제 versions.json SHA-256이 두 검토의 `acee66088f88d74e17a6be989cc156aa8a009f590f3db589fab1106b5ddfb519`와 일치한다.

Forest의 Python 잠금 검사를 warn → fail로 올린다. [#62](https://github.com/digitie/kor-travel-forest/actions/runs/51911781974/job/160498505402)와 [#63](https://github.com/digitie/kor-travel-forest/actions/runs/52654867278/job/162948779231)는 서로 다른 트리이며 각 실행에서 차단 대상과 만료 예외가 0건이다. 병합본은 중복으로 세지 않았다. 관리자 npm, 공개 웹 npm, Python 잠금은 각각 강제 모드에서 종료 0이다. npm은 이미 fail이다. 승격 후 CI는 Forest에서 새 정책을 채택한 뒤 확인한다.

[검토 A](evidence/2026-12-30-forest-gate-reviewer-a.md)와 [검토 B](evidence/2026-12-30-forest-gate-reviewer-b.md) 모두 차단 로직의 미해결 결함은 없었다. 강제 모드에서 하한을 낮춘 시험용 잠금이 차단되는 것도 확인했다.

A-P3-01과 B-P2-01은 [승격표](../../tasks/T-502-gate-promotion-enforce-fail.md#승격-기록)의 누락이다. 첫 승격 뒤 성공과 두 번째 승격의 두 근거를 추가하고, [#377](https://github.com/digitie/kor-travel-common/pull/377) 본문과 변경 기록에 반영한다. Forest가 차단 모드를 쓰는지는 소비 앱 CI에서 확인할 별도 항목이다. 문제 발생 시 먼저 위반을 해소하고 급하면 앱의 정책 고정을 복원한다.
