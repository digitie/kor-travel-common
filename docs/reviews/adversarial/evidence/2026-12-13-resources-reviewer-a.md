# 자원 화면 검토 A

- 실행 ID `/root/dagster`, 2026-12-13 06:44~06:45 UTC(분 단위)
- [검토 요청과 기준선](2026-12-13-resources-manifest.md)
- Ubuntu-26.04 WSL2 ext4의 공용 작업 사본에서 `git status --short`는 비어 있었다.
  실제 본 커밋은 `ee97809a627627238eed2e54aa64f6529a616514`이며 트리와 변경 SHA-256도 요청과 일치했다.
  소스를 바꾸지 않았다. 전용 분리 사본 검증은 후속 검토에 남긴다.

## 결과

두 호스트·컨테이너 1개의 정상 응답에 `httpx.MockTransport`로 변형을 가했다.
공통 요청의 Python 명령으로 기존 시험 44건이 통과했다. 판정은 `BLOCK`이다.

- **A-P1-01**. `resources.py:157–176,195–220`에서 CPU 한 행의 `value[0]`만 600초 전으로 바꿔도 원천은
  정상으로 표시된다. 부분 경고 또는 중복 CPU 행을 넣어도 정상이고 마지막 값이 앞의 값을 덮는다.
  평가 시각의 유한성·신선도를 확인하고 중복은 모두 무효화한다. 경고 원문 없이 부분 응답임을 알린다.
- **A-P2-02**. `resources.py:64–76,172–176`, `models.py:909–942`에서 호스트 CPU 888%, 입출력 대기율 1000%,
  총 메모리 0.2바이트와 남은 메모리 0바이트를 넣어도 정상이다. CPU·PSI는 호스트만 0~100으로 제한한다.
  소수 바이트와 총량 0을 제외하되 컨테이너 CPU 123%와 사용량 0은 허용해야 한다.
- **A-P2-03**. `resources.py:204–220`에서 수신·송신 지표가 모두 없는데도 정상이다. §7.1에 명시한 수집 항목이다.
  0과 미수집을 구분해 미수집이면 부분 응답으로 알린다.

고정 POST 한 번, 이름 제한, 4초·256KiB 상한, 무인증과 리디렉션 차단을 확인했다.
실제 Prometheus, 소비자 배포와 UI는 범위 밖이었다.

## 수정 후 검토 A 원문

```text
Common #147 post-fix 독립 검토 A 원본, /root/dagster, 2026-12-13T06:57:16Z~06:58:14Z. 판정 PASS, A1 P1·A2 P2·A3 P2 모두 FIXED, 신규·잔여 finding 0. Ubuntu-26.04 WSL2 ~/dev/wsl-builds/concierge-common-resources에서 immutable head 84312951a6db90a4db48125772aa878ff0e3e327, tree 4aafaec968bd3a6ac4e886193bc00f2d756baddc, base b7543aa, git diff --binary b7543aa $h | sha256sum = 166f8ae9f5d571f2c4e1fa6af91e6f3892ce2b912c853ef9d63e371f7b9e3338 확인. git archive $h packages/py/kor-travel-common 만 ext4 ~/dev/wsl-builds/common147-a.1nkbnY에 격리, 작업 트리·리뷰 문서 미사용. PK=packages/py/kor-travel-common; PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$PWD/$PK/src ../concierge-common-ops-failures/$PK/.venv/bin/python -m pytest -q -p no:cacheprovider $PK/tests/ops/test_{ops_resources,resource_snapshot}.py -m 'not pg' → 30 passed, 1 deselected in 0.37s. 독립 httpx.MockTransport 재현에서 기준 ok, CPU 888·PSI 1000 → stale/null, 분수 메모리 → stale/null, warning → stale, 600초 경과·중복 CPU → stale/null, 비공유 네트워크 누락 → stale/null. 컨테이너 CPU 123% 유지. 호스트별 대상 분리·공유 네트워크 제외, 인코딩한 form 16KiB 경계와 403/413/429 구분, Dagster instance 집계·-1 무제한·오류 격리·취소 전파 확인. DB는 Manager db_activity() 반환 컬럼 대조 및 SQL 정적 검토. 긴 트랜잭션 조건과 독립된 count(DISTINCT pid) FILTER(wait_event_type='Lock'), totals LEFT JOIN, statement_timeout 확인. PG 실실행·실제 업스트림·UI 범위 밖.
```
