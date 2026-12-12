# 운영 콘솔 UI 0.2.11의 main pack catalog 동결

## 고정 출처

- 제품 PR:
  - [Common #123](https://github.com/digitie/kor-travel-common/pull/123): TS 가림 구조 유지, `useOpsLive` 1012/1006 재연결, 계약 타입 `Ops*`. 2인 적대 리뷰는 최종 PASS다.
  - [Common #122](https://github.com/digitie/kor-travel-common/pull/122): T-323 파이프라인 화면.
  - [Common #120](https://github.com/digitie/kor-travel-common/pull/120): T-324 로그·호출·타임라인 화면.
  - tokens 0.1.12·toast 0.1.11은 내장 정책 bytes가 바뀌어 patch로 올렸다.
- main merge/pack source R: 16f3c426e2dacef901b9181ea3673dc2085b801b(PR123 머지). py 0.1.0.dev9와 같은 소스다.
- main push CI는 모두 SUCCESS다: [docs 48983523058](https://github.com/digitie/kor-travel-common/actions/runs/48983523058), [common frontend 48983523064](https://github.com/digitie/kor-travel-common/actions/runs/48983523064), [python-package 48983523080](https://github.com/digitie/kor-travel-common/actions/runs/48983523080).
- main artifact 16621478017: common-release-packs-16f3c426e2dacef901b9181ea3673dc2085b801b, ZIP 245971 bytes, digest sha256:f9d317a761d46d0d7cc98c3b08511a4345c98451a18221f99f1fad6959bc6910, 만료 2027-01-11T14:40:18Z. PR artifact나 로컬 재pack을 정본으로 쓰지 않았다.

## 원본 pack

artifact의 [SOURCE_SHA](ops-console-ui-0.2.11/SOURCE_SHA)·[SHA256SUMS](ops-console-ui-0.2.11/SHA256SUMS)·[SRI](ops-console-ui-0.2.11/SRI)를 그대로 보존한다. tgz는 CI artifact에 있으며 이 PR에서 다시 만들지 않는다. 소비자는 만료 전에 tgz를 자기 저장소에 vendor한다.

| 패키지 | 버전 | SHA256 |
| --- | --- | --- |
| @kor-travel/ui | 0.2.11 | abe6c4ba416f0c52a9abb8fbd71684ecc39f5452f8fd3c8f7a0f8832fc021e04 |
| @kor-travel/tokens | 0.1.12 | df8db857ed7f7b9cf5493f6457ddca5763884fd477fd54a4acf705eb1246cd50 |
| @kor-travel/toast | 0.1.11 | 4ffdec16260a06bcd26eb50e42264464611f4fceff27e8dd0d124d968dab8569 |

확인한 것:

- 내려받은 ZIP의 sha256이 artifact digest와 같다.
- 세 tgz 모두 `sha256sum -c SHA256SUMS`가 OK다.
- 세 tgz의 sha512를 다시 계산했고 SRI와 같다.
- SOURCE_SHA는 R이다.
- ui `package/package.json`: name·version은 0.2.11, peer `@kor-travel/tokens`는 0.1.12, `exports`에 `./ops`·`./ops-ticket`이 있다.
- `dist/ops-contract.gen.d.ts`에 `Ops*` 타입이 37개 있고, `dist/ops-redaction.gen.js`가 있다.
- tokens 0.1.12·toast 0.1.11의 package version이 맞다.
- 세 tgz 모두 LICENSE·NOTICE·THIRD_PARTY_NOTICES.md를 담고 있다.

## catalog 동결

[frontend-artifacts.json](../../../frontend-artifacts.json)에서 바꾼 것은 UI/tokens/toast 세 entry, candidate, sources.common/kor-travel-toast뿐이며 모두 R의 bytes를 따른다. 그대로 둔 것:

- 상태 `CANDIDATE_NOT_RELEASED`
- 다른 asset entry와 출처
- 버전축, package metadata/lock, 정책

npm에는 게시하지 않는다. 소비자는 이 catalog가 들어간 main commit을 `common-ref`로 고정하고 version·filename·integrity를 그대로 옮긴다.

소비자 편집·빌드·배포는 이 PR의 범위가 아니며 각 저장소의 이관 PR에서 한다. 이관 항목은 [CHANGELOG](../../../CHANGELOG.md) dev9 절의 "이관"을 따른다.
