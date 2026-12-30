# 재평가 검토 B 원본

격리 시험의 파일명은 당시 작업 폴더 기준이다. 원문의 SHA-256은 `7c077f7feda8649f074e5d2518d5440553ef5d7c2393c89cb3e291dbd7929d6b`다.

````text
# Common #377 T-507 독립 적대리뷰 B

- Review ID 및 실행 ID `20261230-377-T507-B-111729` · 지정 범위 독립 검토 · 전문 영역은 호환성 판정, 수용 기준, 문서와 증거 추적성이다.
- 요청 SHA와 실제 검토 SHA 모두 `0feda86cfdf19853cf2bf7d02d100c41f708f23a`. 비교 기준은 #376 `27b878aba72911037e67d093e4f17a7f1b2ff7be`.
- 대상은 `docs/plan/reevaluation-2026-12.md`(재평가), `docs/tasks/T-507-reevaluate-publishing-and-baselines.md`(상세), `versions.json`이다. #376 대비 이 세 파일에서는 상세 113–115행 추가만 확인했다. 고정 변경은 없다.

**Merge verdict — CONDITIONAL.** P0·P1 없음. 일곱 항목의 현행 유지·보류 판단은 대체로 타당하다. 아래 16회 근거를 보완하거나 검증 주장의 범위를 좁혀야 한다. T-507 전체는 IN_PROGRESS 유지가 맞다.

## 발견 사항

**B-P2-01 · OPEN · 소비자 보고 16회의 근거가 연결되지 않는다.** 상세 115행은 8개씩 두 묶음에서 하한 미달·만료 예외 0을 기록했다. 재평가 46–59, 72–82행에는 Common `b6682f94bd` 기반 작업 트리의 8행과 127건 시험만 있다. 127과 129는 시점이 달라 모순으로 볼 수 없다. 그러나 당시 기준 커밋과 검토 SHA의 레지스트리 blob은 `738dbf0`과 `11d8193`으로 다르다. UI·tokens·toast 권고가 1.16.0에서 1.18.0으로 바뀌었고 Python 참조와 workflow 검사기도 달라졌다. 과거 표를 두 묶음의 결과로 전용할 수 없다. report 종료 코드 0만으로도 위 두 판정의 부재를 입증하지 못한다. 두 묶음의 의미·소비자 SHA/추가 변경·검사기와 레지스트리 SHA·앱별 판정 건수와 실행 명령을 연결하거나 확인 가능한 표본으로 한정한다. 16회가 실패했다는 판정은 아니다.

**B-P3-01 · OPEN · 숫자 고정 회귀의 한계.** 상세 13·33–34행, `tests/test_check_versions.py:2001–2016`. 해당 시험은 레지스트리에서 기대값까지 읽는다. 격리 fixture에서 Node 하한 22.13, Vitest 권고 5.1.1, mypy 권고 2.5를 각각 대입해도 해당 시험은 3회 모두 통과했다. 비교 규칙·TS 상한 시험으로는 유효하다. 향후 기준 변경 시 승인값과 직전 경계에 독립 기대값을 두고 변경 전후 결과를 명시한다.

## 호환성과 수용 기준

- 상세 81·83–84행. 재평가 9–24행에 7개 판정·공식 링크·버전·공통 조회일이 있다. Renovate 개인·조직 확인 방법이 있고 실제 권한은 미확인이다. 요청자가 제공한 `/user/installations` 권한 부족은 설치 불가의 증거가 아니다. **보류**, Dependabot 유지, preset 없음이 적절하다. 해당 권한 부족은 검토 SHA의 본문에는 없다.
- TS 7 보류가 타당하다. 최신 조회 8.79.0과 실제 `package-lock.json:8670–8691`의 typescript-eslint 8.77.0을 구분했다. 잠금본 역시 TS `>=4.8.4 <6.1.0`이다. Next CLI 지원은 조합 빌드 성공을 보장하지 않는다. `versions.json:51–56,2179`의 옛 airport 설명은 남지만 실제 예외는 비었다. 옛 이름으로 6.0.3 OK, 6.1.0·7.0.2·7.1.2 모두 ABOVE_MAX를 재현했다.
- Vitest 5.1.2와 Vite 8.4.5, Node 26.15.1은 잠금본 범위와 맞는다. Node 하한 22.12만으로 npm 12·jsdom 31 조합은 보장되지 않는다. 이미지 7앱 21개 FROM은 문서 집계다. React Table 9.3.5 서버·클라이언트·제어 정렬은 VirtualTable 시험 소스로 대조했다. Lucide 1.95.0은 현 UI의 직접 의존성이므로 소비자만 고려하던 옛 가정보다 재평가가 정확하다. 새 패치 채택 근거는 아니다.
- mypy 2.5.0은 exact에 맞지만 권고 2.3과 달라 NOT_RECOMMENDED를 재현했다. 현행 유지에 한정한다. strict 호환은 미확인으로 보류한다.
- 상세 82·85–86·102–105행. 두 validator 통과. 고정 변경이 없어 변경 후 소비자 검사·기준선 CHANGELOG는 이번 조사에서 미발동이다. 종결 전 변경 여부의 확정, 변경 시 신규 위반·만료 예외 대조 및 PR 표, 두 원본 리뷰 아카이브와 일지의 도구·미실행 범위 연결이 남는다.

## 방법과 한계

Ubuntu-26.04 WSL2에서 루트·record30·출력 위치를 findmnt로 ext4 확인했다. 지정 Git 객체를 읽고 설정·인증 관련 경로를 제외해 metrics30/r507b에만 추출했다. bwrap으로 외부망을 분리하고 소스를 읽기 전용으로 마운트했다. Python 3.14.4로 아래 명령을 실행했다.

```bash
bash run -m unittest discover -s tests -p test_check_versions.py
bash run -m unittest discover -s tests -p test_version_freshness.py
bash run tools/validate_document_links.py
bash run tools/validate_plan.py
bash run - < boundary.py
```

각각 129/129, 6/6, 문서 1,263개·대상 5,652개 오류 0, task 190개 오류 0, 경계와 변형 시험 결과는 boundary.log에 있다. 공개 최신값 재조회·계정 호출·앱 보고 16회 재실행·Vitest와 strict mypy 실행·설치·운영 검증은 하지 않았다.

검토 시각(KST) 2026-12-30T11:17:29+09:00 ~ 2026-12-30T11:20:41+09:00
````
