# 로그 조회와 세션 재검증 UI 0.2.23 산출물

[Common #166](https://github.com/digitie/kor-travel-common/pull/166)의 병합 커밋 `293a5750026664e80058393563d7068b95cc4b91`에서 제작했다.
[제작 워크플로](https://github.com/digitie/kor-travel-common/actions/runs/49213505848)의 산출물 16718315546에서 ZIP 해시 `sha256:101d3a655d70702d2076e7a7ff348d8493f97661da3bd836e54d5072e99b3ada`, SOURCE_SHA, SHA256SUMS와 각 패키지의 SHA-512 SRI를 확인했다.

| 패키지 | 버전 | SHA-256 |
| --- | --- | --- |
| @kor-travel/ui | 0.2.23 | `2def064922d6174abfd4ac3c14a35ebe8f332eda8e506ea9f87813a671aa247a` |
| @kor-travel/tokens | 0.1.24 | `4413d4e1af252f66011a311d922b397fdb2310ac50d65d3e1b834e9dc6fc7c95` |
| @kor-travel/toast | 0.1.23 | `cc6d524aff4fd8915319ed04a2f38a19ad9895bbcafd4dad504d1b48575ecad5` |

[로그 조회와 세션 수용 기준](../../tasks/T-329-ops-log-console.md)을 실제 소비자에서도 확인한다.

## Python 조회 엔진

Geo는 같은 커밋의 Python 0.1.0.dev15와 패키지 트리 `726f52e794e673c7cfe1a1e9e28437977852263e`를 사용한다. 앱은 기존 서명 키와 공개 원천을 선택한다. WSL ext4에서 uv로 두 번 빌드한 wheel과 sdist의 해시가 같고 이식 고지 및 소스를 확인했다.

```
450b3c68a23ec44c49dbe788dbfbd5b30da71afd6d65df4fb27c9824e8142133  kor_travel_common-0.1.0.dev15.tar.gz
23deb41fe3041e3f3db255c9cc09e46b6e0ea5e48b9c691bdc659b4454547dd1  kor_travel_common-0.1.0.dev15-py3-none-any.whl
```
