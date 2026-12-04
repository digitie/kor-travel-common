# 칩 해제 터치 영역·토글 눌림 표시 UI 0.2.9의 main pack catalog 동결

## 고정 출처

- 제품 PR: [Common #102](https://github.com/digitie/kor-travel-common/pull/102)(지도 필터 칩 해제 버튼 coarse 터치 영역 44px), [Common #104](https://github.com/digitie/kor-travel-common/pull/104)(issue #103 — `Button` outline·ghost `aria-pressed` 눌림 표시: 굵기 단서·hover·forced-colors, 지도 종류 필터 forced-colors). #104는 정확성·접근성 리뷰 2인을 거쳤고 접근성 재리뷰 지적(forced-colors 포커스 outline)까지 같은 PR에서 반영했다.
- #104 최종 head: 67f6aa7. 이 head의 PR CI 9개 job(docs·packages·tools ubuntu/windows·check-versions·secret-scan·frontend·recovery 3.11/3.13)이 모두 SUCCESS다(packages job에 새 `pressed-browser.spec.ts` 16건 포함).
- main merge/pack source R: 6aacddb4c5622a87a7c6be0761166491e2358084
- main push CI: [docs 47231857361](https://github.com/digitie/kor-travel-common/actions/runs/47231857361), [common frontend 47231857637](https://github.com/digitie/kor-travel-common/actions/runs/47231857637), [python-package 47231857550](https://github.com/digitie/kor-travel-common/actions/runs/47231857550) 모두 SUCCESS.
- main artifact 15787600427: common-release-packs-6aacddb4c5622a87a7c6be0761166491e2358084, ZIP 141864 bytes, digest sha256:88f319ea16d8a8c86e80edfe9f508c892cf9492c79d4066a6fff6269138e83df, 만료 2027-01-03T00:02:07Z. PR artifact나 로컬 재pack을 정본으로 쓰지 않았다.

## 원본 pack

artifact의 [SOURCE_SHA](pressed-toggle-ui-0.2.9/SOURCE_SHA)·[SHA256SUMS](pressed-toggle-ui-0.2.9/SHA256SUMS)·[SRI](pressed-toggle-ui-0.2.9/SRI)를 그대로 보존한다. tgz는 CI artifact에 있고 이 PR에서 재생성하지 않는다.

| 패키지 | 버전 | SHA256 |
| --- | --- | --- |
| @kor-travel/ui | 0.2.9 | a03651cea33123ccbf87cc5795ccf0cd932f9b307c78a0232edc071bb7a39940 |
| @kor-travel/tokens | 0.1.10 | 49bfdae175392cbb266ab8313c9d7d612a245e4eaa423f087e50d8770fc1167f |
| @kor-travel/toast | 0.1.9 | 522b90cfe3088db5321fc682262e84beb1caa82fb489c2e77cdb9d5985ff273b |

확인한 것: 내려받은 ZIP의 sha256이 artifact digest와 일치, 세 tgz의 `sha256sum -c SHA256SUMS` OK, 세 tgz의 sha512를 다시 계산해 SRI와 일치, SOURCE_SHA = R, ui `package/package.json`의 name·version 0.2.9와 peer `@kor-travel/tokens` 0.1.10, ui `dist/button-variants.js`에 forced-colors 눌림 포커스 class, ui `map-controls.css`에 칩 해제 coarse 규칙과 `.kt-map-kinds` forced-colors 블록, tokens 0.1.10·toast 0.1.9 package version, 세 tgz의 LICENSE·NOTICE·THIRD_PARTY_NOTICES.md.

## catalog 동결

[frontend-artifacts.json](../../../frontend-artifacts.json)의 UI/tokens/toast 세 entry·candidate·sources.common/kor-travel-toast만 R bytes로 바꾼다. 상태 `CANDIDATE_NOT_RELEASED`, 다른 asset entry·출처, 버전축·package metadata/lock·정책은 그대로다. npm에는 게시하지 않는다. 소비자는 이 catalog를 포함한 main commit을 `common-ref`로 고정하고 version·filename·integrity를 그대로 옮긴다.

소비자 편집·빌드·배포는 이 PR 범위 밖이다(각 저장소의 이관 PR). 이관 항목은 [CHANGELOG](../../../CHANGELOG.md) ui 0.2.9 절의 "이관"을 따른다.
