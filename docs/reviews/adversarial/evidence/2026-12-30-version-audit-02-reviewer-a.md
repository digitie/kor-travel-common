# 버전 변경 검토 보완 A

원문 SHA-256은 `4a9685794fb4a4547db27a191a34dea4c43871ce80bd63b64705ef1c3f3ec66d`이다.

````text
# #377 T-507 정기 재평가 · 독립 재검토 A

**PASS. 정기 재평가의 기술적 종료 요건을 충족했다.** 미확인을 보류로 남기는 범위에서 추가로 필요한 소비자 수치나 차단 결함은 없다. 예정된 일지와 두 재검토 판정을 기록한 뒤 DONE 전환 가능하다. 지정 커밋의 task 상태는 아직 IN_PROGRESS다.

- 실행 ID `r507a-20261230T112452+0900` · 정책·도구·앱 채택 · 2026-12-30 11:24:52 KST 시작
- 요청 `record30@957cd65` · 확인 SHA `957cd6545593ea06746962b690301271f9da6f83` · 최초 검토 `0feda86cfdf19853cf2bf7d02d100c41f708f23a`
- Ubuntu-26.04 WSL2에서 루트·record30·격리 경로를 findmnt로 ext4 확인했다. `again/common`에 Git archive로 추출해 계획·task·레지스트리·검사기·회귀 시험·통합 검토 파일을 커밋과 바이트 대조했다. 아카이브의 A·B 원문 SHA-256은 각 표기값과 일치했다. 최초 A 결과 파일도 원래 해시를 유지한다.

## 이전 지적 판정

- **A-P3-01 · 근거 연결 해소, 일지 기록만 남음. B-P2-01 · FIXED.** task 115–117행에서 `docs/reviews/adversarial/2026-12-30-version-audit.md`와 두 원문을 추적할 수 있다. 원본 A의 각 앱 SHA·건수를 기존 JSON 16개와 재대조했다. 문서 표본 727/163, 당시 로컬 표본 755/141이 일치했다(OK/NOT_RECOMMENDED 순). 초기 127건과 checkout 회귀 추가 후 129건의 시점도 구분했다.
- **B-P3-01 · FIXED.** `tests/test_check_versions.py:2001`의 고정 기대값 시험을 별도 복제본에서 실행했다. 원본은 통과했고 Node 하한 22.13, Vitest 권고 5.1.1, mypy 권고 2.5, Table 하한 8.20, Lucide 하한 1.0, TS 권고 6.0.2를 한 번에 하나씩 대입하자 각각 assertion 실패로 탐지했다. TS 6.1·7 거절도 유지한다.

## Forest 승격 후 독립 실측

승격본 `64b906129e665f566717703cf5c08dabd7f34929`과 검토본의 tools와 versions.json은 동일하다. 레지스트리 SHA-256은 `acee66088f88d74e17a6be989cc156aa8a009f590f3db589fab1106b5ddfb519`다. 최초 검토 대비 Forest enforce만 warn에서 fail로 바뀌었다. CHANGELOG 3–4행은 승격과 권장값 유지를 구분한다.

통합 검토 9–21행의 8개 커밋에서 manifest·선언·잠금·workflow를 별도로 추출했다. Python 3.14.6에서 `check_versions.py --registry versions.json --manifest <파일> --mode report --today 2026-12-30 --no-step-summary --json <결과>`로 실행하고 findings를 직접 세어 summary와 문서 전 행을 대조했다.

| 앱 | 검토 SHA 앞 10자 | OK | NOT_RECOMMENDED |
|---|---|---:|---:|
| Concierge | 4386f1a231 | 70 | 39 |
| Docker Manager | e133993b1d | 75 | 15 |
| Forest | f4b2fa3208 | 97 | 12 |
| Geo | a0582eaa89 | 70 | 13 |
| Map | 681e5b3ffa | 111 | 9 |
| Pinvi | caa0294753 | 143 | 27 |
| Transport | 9ac8e25923 | 117 | 12 |
| Weather | 8c41e16945 | 72 | 14 |
| 합계 | 8곳 | 755 | 141 |

나머지 8종은 각 앱 모두 0건이다. 이전 로컬 표본과 합계가 같아도 Concierge·Geo·Pinvi의 SHA는 다르다. Forest는 모드 인자를 빼도 레지스트리에서 fail을 선택했고 차단 0건, 종료 0이었다. 전체 SHA와 JSON은 `again/final/`, 별도 실행은 `again/forest-default.json`에 있다.

버전 검사 129건, 월간 도구 6건, Dependabot 3건 통과. 링크 1,269문서·5,668대상, 계획 190개 task 모두 오류 0건이다.

## 종료 기록에 남길 사항

- task 103–104행의 journal 실행 환경·결과·NOT_RUN은 지정 SHA에 아직 없다. 정기 재평가 7개 판정은 유지한다. Renovate 설치 권한은 미확인으로 보류하고 TS 7은 lint peer로 보류한다. 외부 재조회·새 패치 설치·strict mypy·앱 전체 CI·운영은 이번 재검토에서 실행하지 않았다. Forest의 실제 정책 채택 후 CI는 별도 확인 대상이다.
- 리뷰 규칙 8에 따라 이번 A와 B의 재검토 판정을 새 기록과 PR에 남긴다. task가 요구하는 PR 본문 집계표는 위 표 또는 해당 내용을 반영하면 된다. 외부 PR 본문과 B의 재검토 결과는 이번 SHA 검토로 확인할 수 없다.
검토 종료 2026-12-30 11:26:52 KST
````
