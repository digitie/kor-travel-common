# 버전 변경 검토 보완 B

원문 SHA-256은 `f60a4c70e36c2630d532df52bc418cce510d1b70fce8b29adb65d772d2bef3c9`이다.

````text
# Common #377 T-507 독립 재검토 B

**POST_FIX_REVIEW · PASS.** B-P2-01과 B-P3-01 모두 FIXED. 새 차단 사항은 없다. 사용자가 지정한 **정기 재평가의 실질 수용 기준은 충족했다.** 미확인 항목은 보류한 채 종료 가능하다. 지정 SHA의 상태는 아직 IN_PROGRESS이며 아래 마감 기록은 추가해야 한다.

- 실행 ID `20261230-377-T507-B-112455` · 호환성·문서·증거 검토
- 요청 및 검토 SHA `957cd6545593ea06746962b690301271f9da6f83`, 최초 기준 `0feda86cfdf19853cf2bf7d02d100c41f708f23a`. Forest 승격 `64b906129e665f566717703cf5c08dabd7f34929`과 검토본의 레지스트리·검사기 동일. 최초 대비 레지스트리는 Forest enforce만 warn에서 fail로 바뀌었다. 공용 하한·권고·예외 변경 없음.
- Ubuntu-26.04 WSL2에서 루트·record30·출력 폴더 ext4를 확인했다. Git 객체를 별도 추출하고 bwrap으로 네트워크 차단·검사기 읽기 전용, Python 3.14.4로 재실행했다. 두 아카이브 원문 블록의 SHA-256이 기재값과 일치하고 B는 최초 보고와 바이트 단위로 일치한다.

## 이전 지적 재현

**B-P2-01 FIXED.** 상세 115–117행에서 `docs/reviews/adversarial/2026-12-30-version-audit.md:3–21` 및 A 원문으로 연결된다. 각 표의 앱 커밋에서 manifest·선언·잠금·소비자 정책·workflow를 추출했다. 앞 두 묶음에는 최초 레지스트리, 마지막은 승격본을 적용했다. 검사기 코드는 동일하다. 표의 24개 행과 JSON 판정을 모두 대조했다.

| 독립 실행 표본 | 앱 | OK | NOT_RECOMMENDED | 그 외 8종 각각 |
|---|---:|---:|---:|---:|
| A 원문 문서 기준 | 8 | 727 | 163 | 0 |
| A 원문 로컬 기준 | 8 | 755 | 141 | 0 |
| Forest 승격 후 PR 표 | 8 | 755 | 141 | 0 |

마지막 두 집계는 Concierge·Geo·Pinvi 커밋이 다르지만 숫자가 같다. 모든 행에서 BELOW_FLOOR·EXEMPT_EXPIRED 0을 확인했다. 최초 별도 실행과 A의 로컬 입력이 동일했는지는 미확인이며 독립 재현으로 근거가 충분하다. 첫 추출은 Concierge 정책 TOML 누락으로 불일치했다. `constraint_pins`가 사용하는 `kor-travel-common.policy.toml`을 포함해 모두 재실행한 최종값이다.

**B-P3-01 FIXED.** `tests/test_check_versions.py:2001–2026`에서 여섯 축의 승인값을 별도로 고정했다. 이전에는 통과한 Node 하한 22.13, Vitest 권고 5.1.1, mypy 권고 2.5 가상 변경을 각각 assertion 실패로 탐지했다. TS 6.1.0·7.0.2·7.1.2는 ABOVE_MAX이며 공용 예외는 비어 있다.

## 판정과 마감

- 7개 판정과 공식 자료·조회일, Renovate 개인·조직별 절차가 있다. 권한 부족은 미확인·보류로 처리했다. TS 7 조합, 새 패치, strict mypy도 보류한다. 운영·외부 조회·설치·실제 앱 CI는 재검토하지 않았다.
- 최초 리뷰 두 건은 리뷰 색인 23–24행에 연결됐고 CHANGELOG 1–5행에 정책 변경과 권고 유지가 기록됐다. `test_check_versions` 129/129, `test_version_freshness` 6/6, 링크 1,269문서·5,668대상 및 계획 190개 오류 0.
- **남은 것은 마감 기록이다.** 상세 104행의 도구 버전·결과·NOT_RUN은 예고한 journal에 남긴다. 원문은 유지하고 별도 post-fix 기록에 지적별 disposition과 양측 판정을 연결한다. PR 본문의 승격 후 표와 판정 반영은 로컬 검토 밖이다. 기록 반영 후 상세와 원장 상태를 함께 갱신할 수 있다. 추가 숫자나 권한 실증은 이번 종결에 필요하지 않다.

재현 위치는 `metrics30/r507b/recheck-957cd65`다. `python3 -B collect.py`로 앱별 `--mode report --today 2026-12-30 --no-step-summary --json`을 실행했다. 최종 근거는 `verified.log`, `tmp/{doc,local,promoted}/<앱>/report.json`과 `bash run - < boundary.py`의 `boundary.log`다.

검토 시각(KST) 2026-12-30T11:24:55+09:00 ~ 2026-12-30T11:27:25+09:00
````
