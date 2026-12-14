# 운영 콘솔 1.0.0 제작 기록

[Common #192](https://github.com/digitie/kor-travel-common/pull/192) 병합본 `63d28add0daaac53ea8d0a176ea3b08c068536ea`에 #177과 #179–191의 공용 변경을 포함했다. [개별 기능과 여섯 소비자 검증](ops-console-1.0-verification.md)을 함께 확인한다. 이 문서의 해시는 후보 검증에 사용한 파일을 식별한다. 발행 결과는 별도로 기록한다.

## 제작 조건

- [main 제작본](https://github.com/digitie/kor-travel-common/actions/runs/49276334371/artifacts/16745622330)의 ZIP 해시는 `sha256:8fd491a2c0ea3c37d72709938b2cb3cd6212f89ce85cdeb7d1abfcb4dbb3e2ba`이다. SOURCE_SHA, SHA256SUMS와 SHA-512 SRI를 대조했다. 로컬 WSL ext4의 npm pack과 GitHub Actions 제작본이 바이트 단위로 일치했다.
- Python 패키지 트리는 `5ad9e705c4c372d0b078aad0779fe48b02933496`다. 커밋 시각을 SOURCE_DATE_EPOCH로 설정하고 Python 3.13과 uv build로 두 번 제작했다. wheel과 sdist가 각각 일치했다. Python 제작 커밋은 `459a50724984e2c7e5df5d9cabded11d997f8abd`이다. 이 커밋과 패키지 트리를 versions.json에 함께 등록했다. 프런트 제작 커밋의 Python 트리도 일치한다.
- 세 프런트 패키지와 Python 배포본의 라이선스·고지를 확인했다. npm과 PyPI에는 게시하지 않는다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.0.0.tgz` | 19519 | `2c616ae1f4c480429809f1d5e71b9fcb89376487861d18486a40aaeaf7361f15` |
| `kor-travel-tokens-1.0.0.tgz` | 34597 | `e6d304bcac06d85cc23acff9702d41fc2b545c937d1dcdd2cebaae057c8af452` |
| `kor-travel-ui-1.0.0.tgz` | 288259 | `ca41bc1c6d1cc7af7a75e9068d007b1df6872038475dd49bc591fda72dfa5bef` |
| `kor_travel_common-1.0.0-py3-none-any.whl` | 279344 | `ccf8ac66b7ce19bb7cacff5099d1e3fa230836e0739017700b673bd4f89f0212` |
| `kor_travel_common-1.0.0.tar.gz` | 563678 | `ac1849dd55d6efe20837098065c3f00bd196412c5738af41ecc7c0d66662dade` |

## 적용 방법

[갱신 절차](frontend-artifact-update.md)에 따라 제작 커밋과 카탈로그 커밋을 구분한다. Git Python 의존성은 위 Python 제작 커밋에, 프런트 정책과 CI의 Common 참조는 카탈로그가 포함된 커밋에 고정한다. 공유 vendor를 쓰는 앱은 워크스페이스의 lock과 원장을 동시에 변경한다. 같은 입력으로 재실행해 변경이 없는지 확인한다.
