# ADR-026: 1.x의 파괴 변경은 rc 없이 minor로 낸다

- 상태: accepted
- 날짜: 2026-12-22
- 근거 문서: [#295](https://github.com/digitie/kor-travel-common/pull/295) 계약·호환 리뷰, [packages §2.2](../architecture/packages.md#22-공개-계약semver-대상)
- Supersedes: ADR-005 4항의 rc 요구 중 1.x 부분, ADR-007 6항의 "1.x major"

## 컨텍스트

ADR-005와 ADR-007은 1.0 전에 정했다. 0.x는 rc와 소비자 PR 검증을 거친 minor로, 1.x는 major로 파괴 변경을 내기로 했다. 1.0 뒤에는 파괴 변경도 minor로 냈고 rc는 만들지 않았다. 소비자는 버전 범위가 아니라 정확한 파일과 integrity를 고정하므로 minor가 저절로 들어가지 않는다.

## 결정

1. 1.x의 파괴 변경은 minor로 낸다. CHANGELOG의 해당 판에 `### Breaking`과 이관 절을 둔다. patch에는 넣지 않는다.
2. rc는 요구하지 않는다. 대신 파괴 변경이 있으면 태그와 Release를 만들기 전에 앱 하나의 적용 PR에서 시험한다. 병합하지 않은 그 PR에 main 제작본을 설치하고 바뀐 화면과 기존 시험을 돌린다. 결과는 그 PR과 제작 기록에 남긴다. 문제가 나오면 태그를 만들지 않고 고친다. 1.8.0은 PinVi가 맡는다.
3. 이 규칙은 UI·tokens·toast에 적용한다. Python 패키지와 파괴 항목의 목록, 태그 불변, 같은 버전 재발행 금지는 그대로다.

## 대안 검토

- **1.x major**: 정확한 파일을 고정하는 소비자에게 추가로 알려 주는 것이 없고, 세 패키지의 번호만 자주 오른다.
- **rc 유지**: 태그와 배포 파일을 두 번 만들고 소비자 잠금 파일도 두 번 바꾼다. 앱 하나의 발행 전 시험으로 같은 문제를 찾을 수 있다.

## 결과

소비자는 minor를 올릴 때도 이관 절을 읽어야 한다. 발행 전에 시험하지 않은 앱의 문제는 그 앱의 적용 PR에서 드러난다.

## 후속·적용 위치

[release runbook](../runbooks/release.md) §1, [ui-contract](../standards/ui-contract.md) §9, [packages](../architecture/packages.md) §2.2, [아키텍처 개요](../architecture/README.md) §4.
