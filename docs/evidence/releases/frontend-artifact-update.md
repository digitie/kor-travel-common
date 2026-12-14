# 프런트 산출물 핀 갱신

[갱신 도구](../../../tools/update_frontend_artifacts.py)는 Python 3.11 이상과 로컬 Git을 사용한다.
신뢰하는 Common 체크아웃의 고정 커밋을 `CATALOG_SHA`로 준비한다. 이 값은 카탈로그를 포함한 HEAD이며,
CI 패키지를 만든 `SOURCE_SHA`는 카탈로그의 제작 커밋과 대조한다.
`PACKS`에는 미리 받은 CI 산출물의 `SOURCE_SHA`, `SHA256SUMS`, `SRI`, 해당 tgz를 함께 둔다.

```bash
python3 -B tools/update_frontend_artifacts.py \
  --common "$COMMON" --catalog-sha "$CATALOG_SHA" --packs "$PACKS" \
  --consumer "$GEO" --frontend kor-travel-geo-ui \
  --workflow .github/workflows/ci.yml --old-ref "$OLD_REF"
```

기본 실행은 변경 계획만 보여 준다. 검토 후 같은 명령에 `--apply`를 붙인다.
Map처럼 루트 lock을 쓰면 `--consumer "$MAP" --workspace packages/kor-travel-map-admin/frontend`를 사용한다.
`--frontend`는 소비자 기준 lock 디렉터리, `--workspace`는 lock 기준 앱 경로이며 기본값은 모두 `.`이다.
워크플로 옵션 두 개를 생략하면 정책 파일을 건드리지 않는다. 지정하면 같은 작업의
`frontend-consumer-guard.yml@<SHA>` 호출과 `with.common-ref`가 모두 `--old-ref`의 40자리 SHA와
일치할 때 두 값만 카탈로그 SHA로 바꾼다. Geo의 별도 Common `actions/checkout` 단계처럼
독립적으로 고정한 `ref`는 그대로 둔다. 앱 담당자가 해당 핀의 갱신 여부를 확인하고 필요하면 직접 변경한다.

앱의 `dependencies` 또는 `devDependencies`에 있는 `@kor-travel/ui`·`tokens`·`toast` 중
`file:vendor/` 직접 설치만 다룬다. 기존 파일·원장·npm v3 lock, 제작본의 해시·이름·버전과 의존성을 확인한다.
UI의 tokens 피어 외에 의존성이 달라지거나 이전 파일 참조가 남으면 중단한다.
적용 뒤에는 소비자에서 변경 내역과 [프런트 정책 검사](../../standards/frontend-libraries.md)를 확인한다.
설치·다운로드·커밋은 수행하지 않는다.

### 저장소 안의 로컬 패키지

Transport 관리자는 `install-links=true`로 공개 웹의 주차장 UI를 복사한다.
이때 관리자 쪽 파일 세 개만 바꾸면 주차장 UI의 원본 선언과 관리자 lock에 이전 버전이 남는다.
#170 적용 중 npm이 이전 tokens를 공개 레지스트리에서 찾다가 404로 실패한 사례다.

직접 설치한 로컬 패키지도 바꿀 때는 `--local-package frontend/src`처럼 소비 저장소 기준 경로를 지정한다.
도구는 해당 경로와 일치하는 `file:` 선언, 패키지 이름과 버전, lock의 복사본을 대조한 뒤
UI·tokens·toast 중 양쪽에 같은 이전 버전으로 고정된 일반 의존성만 바꾼다.
루트의 일반·개발·선택 의존성으로 직접 복사한 패키지만 갱신한다. workspace는 이전 핀을 탐지하면 중단한다.
버전 범위와 정확한 버전이 섞인 로컬 패키지는 지원하지 않는다. 원본 선언과 lock을 확인한 뒤 다시 실행한다.
미리 보기에서 원본 `package.json`과 앱 lock을 확인하고 적용 뒤 각 앱의 `npm ci`를 실행한다.
