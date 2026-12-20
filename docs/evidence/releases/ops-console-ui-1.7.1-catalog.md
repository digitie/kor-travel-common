# 관리자 설정 UI 1.7.1 첫 후보 제작 기록

이 후보는 배포하지 않는다. #281에서 설정 세션 보호를 추가해 다시 제작한다.

[구현 #280](https://github.com/digitie/kor-travel-common/pull/280) 병합 커밋 `852195a7b6e47735e97c4107de35ca7ab0ad6338`의 [main 제작 실행](https://github.com/digitie/kor-travel-common/actions/runs/50685473872)을 사용했다. [배포 절차](frontend-artifact-update.md)에 따라 CI의 원본, ZIP, 세 파일의 SHA-256과 SRI를 확인했다. WSL ext4에서 별도로 제작한 후보와 바이트 단위로 같다. Python 1.9.0은 기존 제작본과 핀을 유지한다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/50685473872/artifacts/17389649399) 커밋 852195a7b6e47735e97c4107de35ca7ab0ad6338 · ZIP sha256:fb7163bdf3a23afeb43ce7e350183b15a928af9ed12dc4f287731f64b6e01e4f

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-tokens-1.7.1.tgz` | 36203 | `ccaff4a2810c25b83a516cb58ecfadbc4728f24b732629c923de3566077507dd` |
| `kor-travel-toast-1.7.1.tgz` | 19519 | `ec27c6b1a1f74b746f2d6ae42e85fe2a3a2ec3252ea4466c50f43183c1773267` |
| `kor-travel-ui-1.7.1.tgz` | 531823 | `59a39590a7457868ac4bf2700cf00a5459e8bcbbbd493a9174c150b0c029b430` |
