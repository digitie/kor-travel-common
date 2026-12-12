# 운영 콘솔 UI 0.2.12의 main pack catalog 동결

## 고정 출처

- 제품 PR: [Common #129](https://github.com/digitie/kor-travel-common/pull/129). 담긴 변경은 다음과 같다.
  - 운영 콘솔 후속: `FailureSignatureDetail`, 이벤트 서버 step 필터, heading level, `useOpsLive` polling 전용, 센서 범위, RunStrip hit target
  - 파이프라인 계약 생성 타입
  - TS 가림 확장
  - 2인 적대 리뷰는 최종 PASS다.
  - tokens 0.1.13·toast 0.1.12는 내장 정책 bytes가 바뀌어서 patch로 올렸다.
- main merge/pack source R: f874eaff1dcfaf83de19c7a1f7668450ad0258bf(PR129 머지). py 0.1.0.dev10과 같은 소스다.
- main push CI는 모두 SUCCESS다: [docs 48995379606](https://github.com/digitie/kor-travel-common/actions/runs/48995379606), [common frontend 48995379689](https://github.com/digitie/kor-travel-common/actions/runs/48995379689), [python-package 48995379653](https://github.com/digitie/kor-travel-common/actions/runs/48995379653).
- main artifact 16625253641: common-release-packs-f874eaff1dcfaf83de19c7a1f7668450ad0258bf, ZIP 249596 bytes, digest sha256:241c75b7ae4fdb814906c911303286f41528e474ab70d5b48d96bb822b5d758f, 만료 2027-01-11T16:11:18Z. PR artifact나 로컬 재pack은 정본으로 쓰지 않았다.

## 원본 pack

artifact에 든 [SOURCE_SHA](ops-console-ui-0.2.12/SOURCE_SHA)·[SHA256SUMS](ops-console-ui-0.2.12/SHA256SUMS)·[SRI](ops-console-ui-0.2.12/SRI)를 그대로 보존한다. tgz는 CI artifact에 있고 이 PR에서 다시 만들지 않는다. 소비자는 만료 전에 tgz를 자기 저장소에 vendor한다.

| 패키지 | 버전 | SHA256 |
| --- | --- | --- |
| @kor-travel/ui | 0.2.12 | a4782196b418d47463d00ada70819c38a852120eaf24e0a0c696f58fb85f194d |
| @kor-travel/tokens | 0.1.13 | 4f5e380ab865c3dbe739b261aa33500b3636f53d44e0c7ba5de65403d7d0709d |
| @kor-travel/toast | 0.1.12 | fa8ca29eb3f3f136984198cdab0c83ce27640f4fb20245715dc4db18b3590b7a |

확인한 것:

- 내려받은 ZIP의 sha256이 artifact digest와 같다.
- 세 tgz 모두 `sha256sum -c SHA256SUMS`가 OK다.
- 세 tgz의 sha512를 다시 계산했고 SRI와 같다.
- SOURCE_SHA가 R과 같다.
- ui `package/package.json`의 name·version은 0.2.12, peer `@kor-travel/tokens`는 0.1.13이고, `exports`에 `./ops`·`./ops-ticket`이 있다.
- `dist/ops-contract.gen.d.ts`에 `Ops*` 타입이 92개 있다.
- tokens 0.1.13·toast 0.1.12의 package version이 맞다.
- 세 tgz 모두 LICENSE·NOTICE·THIRD_PARTY_NOTICES.md를 담고 있다.

## catalog 동결

[frontend-artifacts.json](../../../frontend-artifacts.json)에서는 UI·tokens·toast 세 entry, candidate, sources.common/kor-travel-toast만 R의 bytes로 바꾼다. 다음은 그대로다:

- 상태 `CANDIDATE_NOT_RELEASED`
- 다른 asset entry와 출처
- 버전축, package metadata/lock, 정책

npm에는 게시하지 않는다. 소비자는 이 catalog를 포함한 main commit을 `common-ref`로 고정하고, version·filename·integrity를 그대로 옮긴다. 이관 항목은 [CHANGELOG](../../../CHANGELOG.md) dev10 절의 "이관"을 따른다.
