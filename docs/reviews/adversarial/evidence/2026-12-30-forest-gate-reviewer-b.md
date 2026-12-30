# Forest 정책 검토 B 원본

원문에 적힌 파일명은 격리 시험에서만 쓰인 상대 경로다. 원문의 SHA-256은 `a7e04132d336dae3d58fbce0c30489efc5d8ef97408b3afa5c3375be5569488f`다.

````text
# T-502 · Common #377 · Forest 의존성 승격 독립 적대 리뷰 B

**한 값 변경은 PASS. #377에 승격을 포함해 병합하는 판정은 기록 보완 조건부(CONDITIONAL)다.** 실제 두 번의 무위반 근거와 로컬 차단 동작을 확인했다. 승인 대상은 아래 SHA-256의 한 줄 패치다. 승격 후 Forest의 fail 모드 CI는 아직 NOT_RUN이다.

## 리뷰 식별과 격리

- Review ID `2026-12-30-forest-gate-fail-377`, 실행 ID `T502-377-B-20261230T111226+0900`, FULL 독립 원본 B. 담당은 의존성 판정·소비자 CI·릴리스 절차다. 다른 리뷰어의 결과는 읽지 않았다.
- 시간은 2026-12-30 11:12:26 ~ 11:19:14 KST이다. [공통 PR 기준](pr377.json)은 base `27b878aba72911037e67d093e4f17a7f1b2ff7be`, record30 HEAD `0feda86cfdf19853cf2bf7d02d100c41f708f23a`다. 제안은 커밋 전 가상 diff로 별도 commit SHA가 없다.
- 전달 범위는 `versions.json:2258–2264`의 `consumers.kor-travel-forest.enforce`만 warn → fail로 바꾸고 Forest #62·#63의 조건과 실제 효과를 검증하는 것이다. [관찰한 diff](proposal.diff)에서 변경은 2259행뿐이다. clean_runs 없음. 별칭 forest, 다른 소비자, 예외, 기준 버전, 스키마는 그대로다.
- [실제 SHA-256](versions.sha256) 변경 전 `e78c9f4b15cc55dcbb0da20de3ed5dbce4fabb61c41f1daf3c355ea3624f13bd`. 제안 후 `acee66088f88d74e17a6be989cc156aa8a009f590f3db589fab1106b5ddfb519`. PR base와 기준 HEAD의 원본도 동일하다.
- [격리 검증](identity.log)에서 Ubuntu-26.04 WSL2, 작업·소스·Node·의존성 경로가 모두 ext4다. git archive로 HEAD 및 두 Forest PR head를 이 폴더에 추출했다. Common 사본을 대조하고 JSON 한 필드 외의 변경이 없음을 확인했다. #63의 실제 diff 기반 채택 검사는 HEAD 일치와 추적 파일 변경 없음 확인 후 원본을 읽기 전용 마운트했다. bwrap의 별도 네트워크·PID에서 이 폴더와 그 안의 임시 공간만 쓰기 허용했다. GitHub 메타데이터와 해당 job 로그의 필요한 줄은 WSL gh api GET으로만 확인했다. 원본·Git·CI·배포 변경 없음.
- 범위 밖은 #377의 다른 코드, 새 패키지 발행, 실서비스·다른 앱의 승격, 별도 화면 게이트 승격이다. 이 문서는 독립 B 원본이며 통합 보고서나 다른 리뷰어의 판정을 대신하지 않는다.

## 실제 승격 조건

[승격 절차 18–50행](base/docs/runbooks/gate-promotion.md)과 [versions §3.4–3.5](base/docs/standards/versions.md)에 따라 CI 성공 표시 외에 설치본·실패 후보와 서로 다른 트리를 확인했다.

| Forest PR | CI head / 트리 | 고정 Common | 실제 dependencies 증거 |
|---|---|---|---|
| [#62](https://github.com/digitie/kor-travel-forest/pull/62) | `93a8ad7b0d63` / `84b8a287827e` | `265d47d21202` | [51911781974 / 160498505402](https://github.com/digitie/kor-travel-forest/actions/runs/51911781974/job/160498505402) · [로그](51911781974.log) |
| [#63](https://github.com/digitie/kor-travel-forest/pull/63) | `f4b2fa320836` / `795ff3d07f3e` | `27b878aba729` | [52654867278 / 162948779231](https://github.com/digitie/kor-travel-forest/actions/runs/52654867278/job/162948779231) · [로그](52654867278.log) |

- 두 실행 모두 첫 시도 성공이다. 관리자 npm과 웹 npm은 이미 mode=fail이고 backend/uv.lock만 mode=warn이다. 각 잠금의 OK는 46·43·9, NOT_RECOMMENDED는 1·1·11이다. BELOW_FLOOR, ABOVE_MAX, BLOCKED, FLOATING_REF, EXEMPT_EXPIRED, NO_LOCK, NO_ENGINES는 각각 전부 0이다. 권장 버전 차이는 어느 모드에서도 단독 차단 사유가 아니다.
- [연속 실행](runs.tsv), [job](jobs.tsv), [PR](pulls.tsv), [전체 SHA와 트리](forest-refs.log), [자동 대조](validation.log)를 확인했다. 두 PR 사이에는 [#62 병합 실행](https://github.com/digitie/kor-travel-forest/actions/runs/51913193439/job/160502986610) 한 건이 있으며 역시 무위반이고 160c2dba는 #62와 동일 트리다. #63의 02a3eaa0 병합도 같은 트리라 추가 횟수로 세지 않았다. 후속 52656481694·52657076537도 세 잠금의 차단 후보가 0이고 Python은 여전히 warn이다. 잠금 삭제나 검사 비활성으로 성공한 근거는 없었다.

## 검증과 반례

1. [실행 스크립트](checks.sh)와 [종료 코드](cli.tsv)에서 전후 합계 28개 검사가 모두 0이다. 두 Forest head 각각 backend, packages/kor-travel-forest-admin/frontend, packages/kor-travel-forest-web에 `python3 -B -X utf8 tools/check_versions.py <dir> --repo kor-travel-forest --mode fail --no-step-summary`를 적용했다. 각각 20·47·44개 대조, failing=0이다. 3개 잠금 결합, 모드 생략, 전체 매니페스트, 레지스트리 self-check도 확인했다. 제안본의 기본 모드는 fail이다.
2. [실제 #63 채택](proposal-63-adoption.log)은 [원본](base-63-adoption.log)과 달리 Python도 mode=fail로 통과했다. Forest `.github/workflows/common-adoption.yml:26–45`의 인수와 PR base를 사용했다. [policy 검사](policy-probe.py)는 #63의 adoption, Python, 두 frontend 설정을 읽고 실제 명령을 실행했다. [기존](base-policy.log)과 [제안](proposal-policy.log) 모두 생성된 5개 검사 통과. 로컬 도구 검사이며 policy 전체의 원격 fetch·설치 단계나 호스팅 CI 자체를 실행하지 않았다.
3. [격리 반례](negative.py)에서 [warn](base-negative.log)과 [fail](proposal-negative.log)을 비교했다. #63 사본의 FastAPI 설치본만 0.168.4 → 0.100.0으로 바꿔 BELOW_FLOOR 1건을 만들었다. 채택 검사 통과 → 거절, 기본 CLI 0 → 1, 별도 strict Python은 1 → 1이었다. [실패 로그](proposal-probe-below.log)에 다른 차단 후보는 없다. 잠금 제거와 npm React 불일치는 전후 모두 거절했다. npm 반례에는 BELOW_FLOOR와 FLOATING_REF가 함께 검출됐다. 별칭 forest도 fail이고 Transport는 report로 유지됐다. 각 verdict의 exit_code를 단독 대조해 7개 실패 판정만 0 → 1을 확인했다.
4. [#62와 현행 패키지를 섞은 대조](proposal-probe-old.log)는 전후 모두 Common Python version mismatch로 거절됐다. #62는 Python 1.17.0·UI 1.15.1, #63은 Python 1.19.0·UI 1.18.0이다. 이 불일치는 `tools/consumer_adoption.py:69–73`의 패키지 일치 조건이다. #62의 실제 과거 채택 성공과 이번 잠금별 fail 검사는 유효하며 #62 전체가 현재 Common에서 채택 가능하다고 판정하지 않았다.
5. Python 3.14.4, pytest 9.0.2에서 [제안본 회귀](pytest.log) `python3 -B -m pytest -p no:cacheprovider -q tests/test_check_versions.py tests/test_consumer_adoption.py tests/test_policy.py`가 164건과 하위 시험 383건 통과, 실패·생략 0건이다. [검산 코드](validate.py)가 이전 CI 로그와 실제 모드 및 종료 코드를 대조했다.

## 영향과 판정

- `tools/consumer_adoption.py:100–113`은 npm을 fail로 고정하고 Python에만 레지스트리 단계를 쓴다. FLOATING_REF·EXEMPT_EXPIRED와 검증 가능한 의존성이 없는 경우는 별도 차단한다. `tools/check_versions.py:48–52,496–501,3453–3456,3674–3679,3714`에서 직접 CLI는 등록 소비자의 일곱 실패 판정을 막는다. 로컬 모드 override를 CI에 넣지 않는다. `tools/policy.py:369–405` 및 Forest `.github/workflows/ci.yml:126–139`의 strict Python은 기존에도 강제한다. 기존 위반 전체에 대한 UX 검사나 색 대비의 모드는 바뀌지 않는다.
- [release §2.3](base/docs/runbooks/release.md)과 ADR-019에 따라 이 변경은 새 common-ref 채택으로 전달된다. [로컬 8앱 workflow 참조](guard-refs.log)에서 확인한 guard·policy는 27b878ab로 고정됐고 옛 main 추종 guard는 찾지 못했다. 현재 앱의 ref를 일괄 수정하거나 배포할 근거가 없다. 패키지·자산·태그·Node/npm 축·enforce 키 형태가 그대로여서 이 값 변경 자체에 별도 패키지 발행이나 스키마 minor 상향이 필요하지 않다.
- **P0·P1 없음. 한 값 패치 자체의 미해결 코드 결함 없음.** 검증된 승격 요건과 문서 마감 여부를 분리한다.

### B-P2-01 · 승격 기록과 PR 근거 미반영 · OPEN

[기준 원장 102–118행](base/docs/tasks/T-502-gate-promotion-enforce-fail.md)에서 첫 승격 후 CI 칸은 여전히 NOT_RUN이고 마지막 문단은 첫 warn만 확보한 상태다. [#377 본문 조회](pr377.json)에서도 이 시점에 T-502 및 두 run ID가 없었다. 한 줄만 병합하면 [runbook 47–50행](base/docs/runbooks/gate-promotion.md)이 요구하는 판단 근거를 나중에 추적하기 어렵다. 실제 CI 증거는 위에서 독립 확인했으므로 두 실행 미충족은 아니다.

**병합 전 조치**로 조정 담당자가 PR 본문과 승격표에 warn → fail, 두 URL, 잠금별 exit 0, #377을 명시하고 report → warn 후속 칸은 #62로 정정한다. CHANGELOG 한 줄, journal의 실행·미실행 기록, 두 독립 원본·통합 disposition·리뷰 색인을 남긴다. 최종 versions.json 지문을 대조하고 내용 변경 시 재검토한다. 현재 리뷰는 그 반영을 확인하지 않았으므로 OPEN이다.

**병합 후 별도 수용 기준**은 Forest가 새 Common을 고정한 뒤 실제 CI에서 backend/uv.lock mode=fail 및 성공 URL을 기록하는 것이다. 이때까지 T-502 전체 완료나 운영 적용을 선언하지 않는다. 실패 시 위반을 우선 수정하고 긴급 시 앱의 ref 채택 PR을 되돌린다. 강등이 필요하면 Common PR에서 한 단계 내리고 앱이 재채택한다. 검사 비활성·잠금 삭제 우회는 report 강등과 journal 기록 대상이다.
````
