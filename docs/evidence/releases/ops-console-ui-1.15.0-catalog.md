# UI·tokens·toast 1.15.0 후보 제작 기록

이 후보는 정식으로 발행하지 않는다. 글자를 키운 좁은 화면의 상세를 고친 [UI 1.15.1](ops-console-ui-1.15.1-catalog.md)로 대신한다. Python 1.17.0은 그대로 쓴다.

main `0f6a57c7c04ab7e2afd30380aafa5a2bf91f8ddf`([#360](https://github.com/digitie/kor-travel-common/pull/360) 병합본)에서 제작했다. 소비 앱의 정책과 gate 기준은 이 카탈로그의 병합 커밋이다. 태그와 Release는 아직 없다. Python은 같은 커밋에서 만든 [1.17.0](py-1.17.0.md)을 함께 쓴다.

[CI 제작본](https://github.com/digitie/kor-travel-common/actions/runs/51894641704/artifacts/17892027037)이다. ZIP SHA-256은 `63201b6b5f0f67bd29e05d90e17fbb85203010b637513485ec245aebd250e790`이고, 같은 이미지에서 이 커밋을 새로 받아 만든 세 파일과 바이트까지 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.15.0.tgz` | 19566 | `90b4bfff20163d5c571fff2f9d1d2e576aad88789931850d15f25c0c76c2f2ad` |
| `kor-travel-tokens-1.15.0.tgz` | 41176 | `29da90b126d57b7100686fd2988ab067784df991bf63536cd85bb1fbb329e7b3` |
| `kor-travel-ui-1.15.0.tgz` | 695601 | `3c8e934852c0cd3367941e8b94e0ffc551931dc42b9f4e54f7d3a5092dda3764` |

- `SOURCE_SHA`, `SHA256SUMS`, `SRI`가 카탈로그와 맞는다.

## 발행 전 시험

앱의 채택 PR에서 이 제작본과 Python 1.17.0을 함께 시험한다. 앱 시험은 모두 NOT_RUN이다. 여덟 앱의 시험과 배포가 끝난 뒤 태그와 Release를 만든다.

고칠 일이 나오면 버전을 올려 새 커밋에서 묶음과 카탈로그를 다시 만든다.

## 적용 전 확인

- UI·tokens·toast와 Python을 한 번에 올린다. 바뀐 점은 [변경 기록](../../../CHANGELOG.md)의 1.15.0 절을, 앱이 할 일은 [소비자 문서](../../architecture/consumers.md#ui-1150에서-더할-것)를 따른다.
