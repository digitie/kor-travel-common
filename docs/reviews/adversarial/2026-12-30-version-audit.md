# 12월 버전 재평가 검토

[재평가](../../plan/reevaluation-2026-12.md)와 변경 전 레지스트리의 공통 기준은 `0feda86cfdf19853cf2bf7d02d100c41f708f23a`다. [검토 A](evidence/2026-12-30-version-audit-reviewer-a.md)는 당시 두 묶음의 전체 주소와 집계 대신 비교에 필요한 커밋 약어와 앱별 수를 기록했다. 문서 표본은 OK 727건, 권장값과 다름 163건이다. 두 번째 표본은 각각 755건과 141건이다. [검토 B](evidence/2026-12-30-version-audit-reviewer-b.md)는 두 묶음의 연결 누락과 기대값을 레지스트리에서 다시 읽는 시험의 한계를 확인했다.

## A-P3-01과 B-P2-01 조치

검사기 127건은 초기 기록이다. checkout 경로 회귀를 포함해 검토 시점에는 129건이다. 검토 A에 있는 16회와 별도로 Forest 검사 승격 커밋 `64b906129e665f566717703cf5c08dabd7f34929`에서 소비 앱의 최종 PR 8건을 다시 읽었다. 같은 앱이라도 표본이 다르면 커밋이 다르다. 아래 표를 이전 표본과 합산하지 않는다.

| 앱 | 소비자 PR head | 기준 충족 | 권장값과 다름 |
|---|---|---:|---:|
| concierge | `4386f1a231` | 70 | 39 |
| docker-manager | `e133993b1d` | 75 | 15 |
| forest | `f4b2fa3208` | 97 | 12 |
| geo | `a0582eaa89` | 70 | 13 |
| map | `681e5b3ffa` | 111 | 9 |
| pinvi | `caa0294753` | 143 | 27 |
| transport | `9ac8e25923` | 117 | 12 |
| weather | `8c41e16945` | 72 | 14 |
| 합계 | 8곳 | 755 | 141 |

Python 3.14.4에서 각 소비자 커밋의 kor-travel-common.lock.json을 `tools/check_versions.py --registry versions.json --manifest <파일> --mode report --today 2026-12-30 --no-step-summary --json <결과>`로 확인했다. 두 판정 외에는 0건이었다.

## B-P3-01 조치

Node, Vitest, React Table, Lucide, mypy, TypeScript의 12월 호환 하한과 권장값을 독립 기대값과 대조한다. TypeScript 7과 6.1의 상한 거절 시험도 유지한다. 이 판정으로 도구를 올리거나 권장 버전과 다른 앱을 차단하지 않는다.

Renovate 설치 권한 조회는 GitHub 앱 권한 부족으로 확인하지 못했다. TypeScript 7과 린트 도구 조합, 새 패치 설치, strict mypy 전환은 보류한다.
