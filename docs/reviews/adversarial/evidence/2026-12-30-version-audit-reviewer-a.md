# 재평가 검토 A 원본

격리 시험의 파일명은 당시 작업 폴더 기준이다. 원문의 SHA-256은 `69e88dc9283c445257f7eff69ac83ff85edd522a16501f9d78e3ff46ef4ee5d2`다.

````text
# Common #377 · T-507 독립 적대리뷰 A

- 실행 ID `r507a-20261230T111727+0900` · 정책·도구 및 앱 채택 · 2026-12-30 11:17:27 KST 시작
- 요청 SHA와 실검토 SHA 모두 `0feda86cfdf19853cf2bf7d02d100c41f708f23a`. Ubuntu-26.04 WSL2에서 루트·record30·격리 경로의 ext4를 findmnt로 확인했다. Git archive로 분리하고 지정 문서 2개, versions.json, check_versions.py를 커밋 원본과 바이트 대조했다. 다른 리뷰 결과는 참조하지 않았다.

**PASS — #377의 현행 기준 재평가 및 확인 기록 범위. P0~P2 없음. T-507 전체는 IN_PROGRESS 유지.** #376 병합본 27b878a 대비 지정 문서·레지스트리와 검사기·회귀 시험 중 task 끝 4줄만 추가됐다. 이번 범위에 고정값·정책 변경은 없다.

## 근거와 반례

- `docs/plan/reevaluation-2026-12.md:9–24,42–59`에 7개 판정과 공식 URL·버전·조회일이 있다. §3.9의 하한 상향 사유를 새 패치 출시만으로 충족하지 않는다. Node 26 유지·24 전환 거부, Vitest 5·Table 9·Lucide 1 유지가 앱 8곳과 맞는다. mypy 2.5.0은 양쪽 모두 5앱 6범위에서 exact와 일치하고 권고 2.3과 달라 경고 6건이다. strict 호환성은 미확인이다.
- TS 7은 두 lint peer의 상한 <6.1.0 때문에 보류한다. Next CLI 지원만으로 상한을 풀 수 없다. 실제 exceptions는 비었고 옛 airport의 7.0.2도 ABOVE_MAX다. Renovate는 개인·조직별 확인 방법만 확보했다. 의뢰자 제공 정보상 `/user/installations` 조회 권한 부족으로 설치 가능성은 **미확인·보류**다. 재조회하지 않았다. preset은 없고 Dependabot 템플릿 및 앱 8곳의 정기 PR 한도 0을 확인했다.
- Python 3.14.6으로 test_check_versions 129건, test_version_freshness 6건, test_dependabot_template 3건 통과. 두 validator 오류 0. 별도 반례에서 여러 줄 checkout 뒤의 floating ref와 Node 18 하한 미달을 report 종료 0에서도 탐지했다. 동적 경로·타 액션·상위 경로는 각각 종료 2였다. 기존 의존성을 읽기 전용으로 연결한 격리 Vitest 5.1.2에서 VirtualTable 16건 통과(Node 26.15.1).
- 문서의 8개 앱 SHA와 독립적으로 고정한 로컬 8개 HEAD에서 선언·lock·workflow·Dockerfile을 추출했다. 지정 SHA의 check_versions.py에 각 manifest와 `--mode report --today 2026-12-30 --no-step-summary --json`을 적용해 모든 판정 수를 확인했다. SHA와 원자료는 doc/shas, local/shas 및 각 폴더의 앱별 JSON, 요약은 compare.log에 있다.

| 앱 | 문서 SHA · OK/권고 불일치 | 로컬 SHA · OK/권고 불일치 |
|---|---|---|
| Concierge | b2689b4bf9 · 67/42 | 0710976e73 · 70/39 |
| Docker Manager | eba57c66b3 · 69/18 | e133993b1d · 75/15 |
| Forest | 160c2dba24 · 92/15 | f4b2fa3208 · 97/12 |
| Geo | 67ce6aaa81 · 67/16 | 65572af34e · 70/13 |
| Map | 9eb41158a5 · 109/11 | 681e5b3ffa · 111/9 |
| Pinvi | e4fed877ca · 140/29 | 18eceb1f29 · 143/27 |
| Transport | e366a4b736 · 114/15 | 9ac8e25923 · 117/12 |
| Weather | ec39671a49 · 69/17 | 8c41e16945 · 72/14 |
| 합계 | 727/163 | 755/141 |

16회 모두 BELOW_FLOOR·EXEMPT_EXPIRED 등 나머지 8종은 각각 0건이다. 문서 표 전 행을 재현했다. 로컬 8곳 manifest는 UI·tokens 1.18.0, Python 1.19.0이다. 양쪽 모두 Node FROM 7앱 11파일 21건이 문서 digest와 일치했다. Manager는 해당 FROM이 없다. 외부 최신값·실제 설치·전체 앱 CI와 운영 상태는 재검증하지 않았다.

## 수용 기준과 잔여

**A-P3-01 · OPEN** — `docs/tasks/T-507*:103–104,115`의 16회 보고에 두 묶음의 SHA·집계 연결이 빠졌고 최신 journal에 T-507 전용 도구 버전·NOT_RUN 기록이 없다. 문서 82행의 과거 127건과 현재 129건도 혼동하기 쉽다. 아카이브에 위 독립 재현 표와 실행 범위를 연결하고 journal을 보완할 것을 권고한다. 앞선 실행의 두 번째 묶음이 이 로컬 SHA와 동일했는지는 미확인이다.

수용 기준 81–86행 중 조사·TS 예외·두 validator는 충족한다. 계정 권한 실증은 보류한다. 향후 기준선 변경 시 변경본 시험·앱별 재보고와 PR 표, 2인 리뷰 아카이브 및 CHANGELOG가 남는다. 이번 검토로 기준선 변경이나 작업 종료를 승인하지 않는다.
검토 종료 2026-12-30 11:20:51 KST
````
