# 운영 콘솔 UI 1.7.0과 Python 1.9.0 제작 기록

[통합 PR #272](https://github.com/digitie/kor-travel-common/pull/272)의 병합 커밋 `bb84a156bec1303ebc87a3ed6e4f478e58dcb6bb`을 사용한다. Python 패키지 트리는 `56bf136adc3494f26258e7d92ab9d976a100b5a2`이다. [갱신 절차](frontend-artifact-update.md)에 따라 [카탈로그 #279](https://github.com/digitie/kor-travel-common/pull/279)에서 CI 검사 기준과 제작 커밋을 구분한다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/50639089689/artifacts/17372105029) 커밋 bb84a156bec1303ebc87a3ed6e4f478e58dcb6bb · ZIP sha256:a3b81a54ff842171dce1f08f6dd487d85b3825eeb8435859209117ddf53edbf4

GitHub Actions main push의 제작 파일을 내려받아 ZIP의 SHA-256, 제작 커밋, 패키지별 SRI와 SHA-256을 검사했다. 세 npm 파일이 WSL Ubuntu-26.04의 별도 Git 아카이브로 만든 결과와 일치했다. Python wheel과 sdist는 두 독립 폴더에서 제작해 대조했고 wheel을 설치해 주요 모듈을 불러왔다. 다섯 파일 모두 검토한 후보와 바이트 단위로 같다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.7.0.tgz` | 19520 | `3a0e634c79c6e609e8f80f164203d5451b9aa195ebfb699586aa74f9b43dcda8` |
| `kor-travel-tokens-1.7.0.tgz` | 36203 | `0c195972bd15fc4162d3f33a634817122623a8f2b755c521dd2ece74418042ba` |
| `kor-travel-ui-1.7.0.tgz` | 528867 | `aba22be0869495ede8675b03bce7d1f7959875b5821a04163c823f8391dde46d` |
| `kor_travel_common-1.9.0-py3-none-any.whl` | 625219 | `bc440620a1cca4f8d12a0f41e629522ae3da25326b24e91df9c0a55ee52bd066` |
| `kor_travel_common-1.9.0.tar.gz` | 1064447 | `487454294e15fdedd73162978204b1ea7484f0e2d7a69f345a4c7de77728663e` |

카탈로그 병합 후 제작 커밋에 `tokens-v1.7.0`, `ui-v1.7.0`, `toast-v1.7.0`, `py-v1.9.0` 태그를 만들고 릴리스 자산을 내려받아 다시 비교한다. [7개 저장소의 채택 계획](../../plan/admin-adoption-272.md)에 따라 설치와 브라우저 검사를 수행한다. 백업 v2 전환 시 기존 백업과 이전 복구 도구를 보존한다. 복원된 DB를 공개했다면 자동으로 이전 DB로 되돌리지 않는다.
