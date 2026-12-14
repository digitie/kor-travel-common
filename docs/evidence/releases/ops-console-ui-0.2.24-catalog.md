# API 호출 화면과 브라우저 검사 UI 0.2.24 산출물

[Common #167](https://github.com/digitie/kor-travel-common/pull/167)의 병합 커밋 `00ea61cfd209264378d31938acfd9a7209b566dd`에서 제작했다.
[제작 워크플로](https://github.com/digitie/kor-travel-common/actions/runs/49217907729)의 산출물 16719867822에서 ZIP 해시 `sha256:d675b27d871346cc7df64dc072de2bf37561abffca4b8713d93467ae685fde58`, SOURCE_SHA, SHA256SUMS와 각 패키지의 SHA-512 SRI를 확인했다.

| 패키지 | 버전 | SHA-256 |
| --- | --- | --- |
| @kor-travel/ui | 0.2.24 | `1b8a833a1ca0f914cd15a203611a10bf21b2357747a4413e2de949a5b39cb26b` |
| @kor-travel/tokens | 0.1.25 | `622a1132ba09534fc9cc2bd001232d8605717e69f3a7338c9f825a7519362a0e` |
| @kor-travel/toast | 0.1.24 | `e1246ddd1900104b55c0720fc227373523b203475c4af674c6703dab8088dbbd` |

[화면 적용과 브라우저 시험](../../tasks/T-324-ops-console-logs-calls-timeline-screens.md)을 실제 소비자에서도 확인한다.

## Python 조회 상단 고정

Geo는 [Common #169](https://github.com/digitie/kor-travel-common/pull/169) Python 0.1.0.dev16 커밋 `e065093d218bbf7ebb59ae4e83d0f20b7c1a2b1a`과 패키지 트리 `a07c8054410d262f099f1fa288219fcbe85827af`을 사용한다. WSL ext4에서 두 번 빌드한 결과가 동일했다.

```
70be1f5d1b4094fd3d020a09b08ef9e5268caa2eafd4b82e74bfd2ffbd97e810  kor_travel_common-0.1.0.dev16.tar.gz
a09ecbc8403c7a768a251c34d8ae3839aeef0f66f78f392ba9e756a4ccbc138c  kor_travel_common-0.1.0.dev16-py3-none-any.whl
```
