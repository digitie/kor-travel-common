# T-516 고정한 버전과 최신 버전을 비교하는 읽기 전용 도구

- 상태: READY
- 우선순위: P3
- Gate: 도구 시험·문서 검사
- 선행: 없음

## 배경

Docker 기반 이미지와 SHA로 고정한 GitHub Actions에는 자동 보안 PR이 오지 않는다. [versions §3.9](../standards/versions.md)에 따라 매달 사람이 확인하는데, 저장소마다 고정값을 찾아 비교하는 일이 번거롭다.

## 범위

- 저장소의 Dockerfile·compose와 `.github/workflows`에서 이미지 태그·digest와 Actions SHA를 읽어 고정한 버전, 최신 버전, 차이를 표로 출력한다.
- 읽기 전용이다. 파일 수정, PR·이슈 생성, 로그인은 하지 않는다. 필수 CI 검사로도 쓰지 않는다.
- 최신 버전을 조회하지 못한 항목은 최신이라고 하지 않고 `확인하지 못함`으로 표시한다.

## 수용 기준

- [ ] fixture로 이미지 태그, digest 고정, Actions SHA와 주석 버전, 조회 실패를 시험한다.
- [ ] common과 앱 하나 이상에서 실행한 결과를 [T-507](T-507-reevaluate-publishing-and-baselines.md)의 확인 절차에 연결한다.
