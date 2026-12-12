# 운영 콘솔 UI 0.2.10의 main pack catalog 동결

## 고정 출처

- 제품 PR: [Common #114](https://github.com/digitie/kor-travel-common/pull/114)(운영 콘솔 P0 — `@kor-travel/ui/ops`·`ops-ticket`, ui 0.2.10·tokens 0.1.11·toast 0.1.10 — 내장 정책 bytes 변화로 tokens·toast patch). 2인 적대 리뷰 [기록](../../reviews/adversarial/2026-12-12-ops-console-p0.md). 뒤이은 [Common #116](https://github.com/digitie/kor-travel-common/pull/116)은 UI를 바꾸지 않았다.
- main merge/pack source R: 060ee844b6e57db68b17a32344201e41b9316315(PR116 머지 — py 0.1.0.dev8과 같은 소스).
- main push CI: [docs 48943277256](https://github.com/digitie/kor-travel-common/actions/runs/48943277256), [common frontend 48943277284](https://github.com/digitie/kor-travel-common/actions/runs/48943277284), [python-package 48943277245](https://github.com/digitie/kor-travel-common/actions/runs/48943277245) 모두 SUCCESS.
- main artifact 16603492602: common-release-packs-060ee844b6e57db68b17a32344201e41b9316315, ZIP 176270 bytes, digest sha256:852da6a7e5e0f9e6ea11417f193f55e04cd5db94782b1095e463a9987e61e130, 만료 2027-01-11T06:57:11Z. PR artifact나 로컬 재pack을 정본으로 쓰지 않았다.

## 원본 pack

artifact의 [SOURCE_SHA](ops-console-ui-0.2.10/SOURCE_SHA)·[SHA256SUMS](ops-console-ui-0.2.10/SHA256SUMS)·[SRI](ops-console-ui-0.2.10/SRI)를 그대로 보존한다. tgz는 CI artifact에 있고 이 PR에서 재생성하지 않는다.

| 패키지 | 버전 | SHA256 |
| --- | --- | --- |
| @kor-travel/ui | 0.2.10 | 9e9b3c1c0d9bcfd1008054e5b2f8f3cc352903eda479fe8681c4774ae765c38d |
| @kor-travel/tokens | 0.1.11 | 64ac29430cb4157089acd738a892f38f5310792b02d09b862978ea364b48d269 |
| @kor-travel/toast | 0.1.10 | 946acbd500e639231fced1f077fb7728a52e4c12f3d72db61c88688467cd17a1 |

확인한 것: 내려받은 ZIP의 sha256이 artifact digest와 일치, 세 tgz의 `sha256sum -c SHA256SUMS` OK, 세 tgz의 sha512를 다시 계산해 SRI와 일치, SOURCE_SHA = R, ui `package/package.json`의 name·version 0.2.10과 peer `@kor-travel/tokens` 0.1.11, `exports`의 `./ops`·`./ops-ticket`, `dist`의 `ops*` 산출물, tokens 0.1.11·toast 0.1.10 package version, 세 tgz의 LICENSE·NOTICE·THIRD_PARTY_NOTICES.md.

## catalog 동결

[frontend-artifacts.json](../../../frontend-artifacts.json)의 UI/tokens/toast 세 entry·candidate·sources.common/kor-travel-toast만 R bytes로 바꾼다. 상태 `CANDIDATE_NOT_RELEASED`, 다른 asset entry·출처, 버전축·package metadata/lock·정책은 그대로다. npm에는 게시하지 않는다. 소비자는 이 catalog를 포함한 main commit을 `common-ref`로 고정하고 version·filename·integrity를 그대로 옮긴다.

소비자 편집·빌드·배포는 이 PR 범위 밖이다(각 저장소의 이관 PR). 이관 항목은 [CHANGELOG](../../../CHANGELOG.md) py 0.1.0.dev7 · ui 0.2.10 절의 "이관"을 따른다.
