# 자원 화면 검토 B

- 실행 ID `/root/geo`, 2026-12-13 06:44~06:46 UTC(분 단위)
- [검토 요청과 기준선](2026-12-13-resources-manifest.md)
- Ubuntu-26.04 WSL2 ext4의 공용 작업 사본에서 깨끗한 상태를 확인했다. Node 26.13.1과 npm 12.0.1을 썼다.
  실제 본 커밋은 `ee97809a627627238eed2e54aa64f6529a616514`이며 트리와 변경 SHA-256도 요청과 일치했다.
  전용 분리 사본 검증은 후속 검토에 남긴다.

## 결과

공통 요청의 Python 44건과 UI 6건, `npm run check`, `npm run doctor`, `npm run check:policy`가 통과했다.
`node --input-type=module`에서 ReactDOM의 `renderToStaticMarkup`으로 확인했다. 판정은 `CHANGES REQUESTED`다.

- **B-P2-01**. `ops-resource-board.tsx:119–136`에서 미제공(null이고 원천 미선언)과 실제 실패를 모두
  확인 불가로 표시한다. PostgreSQL만 제공하면 다른 원천은 숨긴다.
- **B-P2-02**. 같은 파일 30–50행에서 `io_some_avg10=77.7`과 `cpu_some_pct_2m=1.1`을 섞으면 77.7이
  사라진다. 전부 비어 있어도 10초로 표시된다. 두 시간 창을 따로 그린다.
- **B-P2-03**. 119·128행에서 오래된 상태일 때 비웠다는 안내와 89.0% 수치가 함께 보인다.
  `INCOMPLETE_SAMPLES`는 미수집 사실을 알리고 일반적인 오래된 표본과 구분한다.
- **B-P3-04**. 68행에서 동명 컨테이너에 붙은 메모리 계기의 접근성 이름이 모두 `k 메모리`다.
  호스트 이름을 붙여 구별한다.

릴리스 정책, 동료 의존성과 잠금 파일에서는 문제를 찾지 못했다.

## 수정 후 검토 B 원문

실행 ID는 `/root/geo`다.

```text
#147 B post-fix 재검토 2026-12-13T06:57:26Z~06:58:42Z PASS B1~B4 closed. 84312951a6db90a4db48125772aa878ff0e3e327 tree 4aafaec968bd3a6ac4e886193bc00f2d756baddc diff SHA-256 166f8ae9f5d571f2c4e1fa6af91e6f3892ce2b912c853ef9d63e371f7b9e3338 일치. WSL Ubuntu-26.04 ext4 임시 git archive Node 26.13.1 npm 12.0.1. pytest -m 'not pg' test_ops_resources + test_resource_snapshot 30 passed, 1 deselected in 0.32s (primitives 포함 68 passed, 1 deselected), vitest run test/ops-resource-board.test.tsx 11 passed, ops-contract 포함 14 passed. npm run build, check, check:policy 성공, doctor No issues found! 공개 @kor-travel/ui/ops SSR B1 PASS, B2 PASS, B3 PASS, B4 PASS, queue scopes PASS. 미제공 원천, PSI 혼합·빈 창, stale/INCOMPLETE_SAMPLES, 동명 meter, 앱·공유 인스턴스·태그 구분 확인. 신규 필드 optional로 호환.
```
