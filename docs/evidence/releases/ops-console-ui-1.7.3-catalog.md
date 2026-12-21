# UI·토큰·토스트 1.7.3과 Python 1.9.2 제작 기록

[구현 #286](https://github.com/digitie/kor-travel-common/pull/286) 및 [설정 #288](https://github.com/digitie/kor-travel-common/pull/288)의 최종 병합본 `83dbe7af6904a31036fdcffad8e2b9b2ec825bf3`에서 제작했다. Python 패키지 트리는 `f8f90ce96054bc987381013d20140b10cf64f47a`이다. [카탈로그 #287](https://github.com/digitie/kor-travel-common/pull/287)는 CI와 소비 앱이 참조할 정렬 기준이다.

[제작본](https://github.com/digitie/kor-travel-common/actions/runs/50728916477/artifacts/17407753638) 커밋 83dbe7af6904a31036fdcffad8e2b9b2ec825bf3 · ZIP sha256:6bd4a52b0cdfd2036c829aaec3af0e484baa0e6c0de1854338448a265b5fee96

별도 작업 공간에서 빌드한 UI 파일 세 개와 CI 제작본의 바이트가 일치한다. Python 배포 파일은 두 번 독립 제작하고 새 가상 환경에서 설치와 새 모듈 가져오기를 확인했다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `kor-travel-toast-1.7.3.tgz` | 19520 | `097404189991a194dc02eaff5834a153d630d944a5bf7c5d91149ce5f7db0a1e` |
| `kor-travel-tokens-1.7.3.tgz` | 36203 | `11ea6704f28d07d8899cc1b67ee41ef0b6cf48369173f90bccb0535e238108c3` |
| `kor-travel-ui-1.7.3.tgz` | 541303 | `b43205478ff5536db2658169423baf61df316a8807c2825f97c6e608d7053c50` |
| `kor_travel_common-1.9.2-py3-none-any.whl` | 632745 | `8018bb392f3fec2d994200a9b725f33392828b3edf64fa00e30a2617ca964dc6` |
| `kor_travel_common-1.9.2.tar.gz` | 1073564 | `aa9c9a1fcb91735f0b14bbe8cbbb6cefc156ab92eab234604c54ffc836064584` |

## 적용 전 확인

- [UI 연결](../../../packages/ui/README.md)에서 설정 구역 이동, 세션 변경, 지도 확대 안내와 차트 시각 선택기를 확인한다. 세션이나 요청이 바뀌면 이전 응답을 버린다.
- [소비자 판단 가이드](../../standards/consumer-decision-guide.md)의 여섯 가지 사례에서 프로젝트의 원천 조건과 적용 범위를 확인한다.
- Dagster의 중단 예산과 재시도 정책, 계측 인증과 노출 범위는 각 앱에서 결정한다. 이 릴리스는 수집 예약을 시작하거나 권한을 바꾸지 않는다.
