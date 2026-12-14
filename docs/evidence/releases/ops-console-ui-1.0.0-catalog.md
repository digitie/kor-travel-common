# 운영 콘솔 1.0.0 제작 기록

[Common #195](https://github.com/digitie/kor-travel-common/pull/195) 병합본 `fbd3a3fad16520a5db4648a6e9c3e157a7a6951e`에 #177과 #179–194의 공용 변경을 포함했다. [개별 기능과 여섯 소비자 검증](ops-console-1.0-verification.md)을 함께 확인한다. 이 문서의 해시는 후보 검증에 사용한 파일을 식별한다. 발행 결과는 별도로 기록한다.

## 제작 조건

- [main 제작본](https://github.com/digitie/kor-travel-common/actions/runs/49315139941/artifacts/16767831394)의 ZIP 해시는 `sha256:472eb9a6736d98465e55b6e33343d7a07251bf7faac3cc6336e9be35350f2905`이다. SOURCE_SHA, SHA256SUMS와 SHA-512 SRI를 대조했다. 로컬 WSL ext4의 npm pack과 GitHub Actions 제작본이 바이트 단위로 일치했다.
- Python 패키지 트리는 `83ea8d94de3bff80e6da7b059a90099f8adbec15`다. 커밋 시각을 SOURCE_DATE_EPOCH로 설정하고 Python 3.13과 uv build로 두 번 제작했다. wheel과 sdist가 각각 일치했다. Python 제작 커밋은 `c0001652f24c51ab06c81183c116f28db0c7470e`이다. 이 커밋과 패키지 트리를 versions.json에 함께 등록했다. 프런트 제작 커밋의 Python 트리도 일치한다.
- 세 프런트 패키지와 Python 배포본의 라이선스·고지를 확인했다. npm과 PyPI에는 게시하지 않는다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.0.0.tgz` | 19519 | `2c616ae1f4c480429809f1d5e71b9fcb89376487861d18486a40aaeaf7361f15` |
| `kor-travel-tokens-1.0.0.tgz` | 34597 | `e6d304bcac06d85cc23acff9702d41fc2b545c937d1dcdd2cebaae057c8af452` |
| `kor-travel-ui-1.0.0.tgz` | 289759 | `5625c71a93b6977fc708c1c1e547633eff55364e8e2aa2b0211a960f75fd65ad` |
| `kor_travel_common-1.0.0-py3-none-any.whl` | 280111 | `c1196ad2294f927bcddaa7a0c0c5b836a0b6dbfd001db7cdd9a25dd9a76ca883` |
| `kor_travel_common-1.0.0.tar.gz` | 566503 | `c6f298b819fb0cab0a95015a7894ee5751c51b6a7c36953bebb225d0bcfd5ebc` |

## 적용 방법

[갱신 절차](frontend-artifact-update.md)에 따라 제작 커밋과 카탈로그 커밋을 구분한다. Git Python 의존성은 위 Python 제작 커밋에, 프런트 정책과 CI의 Common 참조는 카탈로그가 포함된 커밋에 고정한다. 공유 vendor를 쓰는 앱은 워크스페이스의 lock과 원장을 동시에 변경한다. 같은 입력으로 재실행해 변경이 없는지 확인한다.
