# 운영 콘솔 1.0.0 제작 기록

[Common #190](https://github.com/digitie/kor-travel-common/pull/190) 병합본 `a1ae470acbaa1909016bfd644fac368c77e33688`에 #177과 #179–189의 공용 변경을 포함했다. [개별 기능과 여섯 소비자 검증](ops-console-1.0-verification.md)을 함께 확인한다. 이 문서의 해시는 후보 검증에 사용한 파일을 식별한다. 발행 결과는 별도로 기록한다.

## 제작 조건

- [main 제작본](https://github.com/digitie/kor-travel-common/actions/runs/49266602990/artifacts/16741652569)의 ZIP 해시는 `sha256:40c8de02d957fb92dd5274ec15bf2afc1856a2c203be69904bd06c5ab3a2b27a`이다. SOURCE_SHA, SHA256SUMS와 SHA-512 SRI를 대조했다. 로컬 WSL ext4의 npm pack과 여섯 앱의 설치 시험에 쓴 세 파일이 바이트 단위로 일치했다.
- Python 패키지 트리는 `44933b06339457c04ecf2dc3cc59a5d9e02da913`다. 커밋 시각을 SOURCE_DATE_EPOCH로 설정하고 Python 3.13과 uv build로 두 번 제작했다. wheel과 sdist가 각각 일치했다. 선행 후보의 wheel과 압축을 푼 파일 79개가 모두 일치했다. 이 커밋과 패키지 트리를 versions.json에 함께 등록한다.
- 세 프런트 패키지와 Python 배포본의 라이선스·고지를 확인했다. npm과 PyPI에는 게시하지 않는다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.0.0.tgz` | 19519 | `2c616ae1f4c480429809f1d5e71b9fcb89376487861d18486a40aaeaf7361f15` |
| `kor-travel-tokens-1.0.0.tgz` | 34597 | `e6d304bcac06d85cc23acff9702d41fc2b545c937d1dcdd2cebaae057c8af452` |
| `kor-travel-ui-1.0.0.tgz` | 286798 | `310e5eac9ac4577a68b05d102e03604ee19551a7d0fbfb0d3994bcd55c2ac675` |
| `kor_travel_common-1.0.0-py3-none-any.whl` | 279185 | `5dfadb22ce464251f78ddeb5dc6ac5aeb0e0fa7da51a8a0ac26e8a19e50c23dc` |
| `kor_travel_common-1.0.0.tar.gz` | 563335 | `1e68676a237b07e3e87e613c4810be04dfa8862fe17fafbdcee5d2cee30be2a3` |

## 적용 방법

[갱신 절차](frontend-artifact-update.md)에 따라 제작 커밋과 카탈로그 커밋을 구분한다. Git Python 의존성은 위 제작 커밋에, 프런트 정책과 CI의 Common 참조는 카탈로그가 포함된 커밋에 고정한다. 공유 vendor를 쓰는 앱은 워크스페이스의 lock과 원장을 동시에 변경한다. 같은 입력으로 재실행해 변경이 없는지 확인한다.
