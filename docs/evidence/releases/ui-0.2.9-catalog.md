# Common UI 0.2.9 정본 산출물

- [#102](https://github.com/digitie/kor-travel-common/pull/102)의 지도 필터 칩 해제 터치 영역과 [#104](https://github.com/digitie/kor-travel-common/pull/104)의 토글 눌림 표시를 포함한 main 제작 커밋은 `6aacddb4c5622a87a7c6be0761166491e2358084`이다.
- [main docs 워크플로](https://github.com/digitie/kor-travel-common/actions/runs/47231857361)의 `packages` 작업에서 Next 설치·빌드·브라우저 검사를 마친 산출물 `15787600427`을 사용했다. ZIP 크기는 141864바이트이고 SHA256은 `88f319ea16d8a8c86e80edfe9f508c892cf9492c79d4066a6fff6269138e83df`다.

산출물의 [SOURCE_SHA](ui-0.2.9/SOURCE_SHA), [SHA256SUMS](ui-0.2.9/SHA256SUMS), [SRI](ui-0.2.9/SRI)를 보존했다. 세 tarball의 SHA256·SRI, 이름·버전, 라이선스·고지 파일을 확인했다. UI의 tokens peer는 0.1.10이며, 설치 산출물에서 44px 칩 해제 영역과 눌림·강제 색상 포커스 규칙을 확인했다.

소비자는 이 [카탈로그](../../../frontend-artifacts.json)가 병합된 main 커밋을 `common-ref`로 고정하고, UI 0.2.9·tokens 0.1.10·toast 0.1.9 중 사용하는 패키지의 파일명과 SRI를 적용한다.
