# 프런트 산출물 핀 갱신

[갱신 도구](../../../tools/update_frontend_artifacts.py)는 Python 3.11 이상과 로컬 Git을 사용한다.
신뢰하는 Common 체크아웃의 고정 커밋을 `CATALOG_SHA`로 준비한다. 이 값은 카탈로그를 포함한 HEAD이며,
CI 패키지를 만든 `SOURCE_SHA`는 카탈로그의 제작 커밋과 대조한다.
`PACKS`에는 미리 받은 CI 산출물의 `SOURCE_SHA`, `SHA256SUMS`, `SRI`, 해당 tgz를 함께 둔다.

```bash
python3 -B tools/update_frontend_artifacts.py \
  --common "$COMMON" --catalog-sha "$CATALOG_SHA" --packs "$PACKS" \
  --consumer "$GEO" --frontend kor-travel-geo-ui \
  --workflow .github/workflows/ci.yml --checkout-job psycopg-policy --old-ref "$OLD_REF"
```

기본 실행은 변경 계획만 보여 준다. 검토 후 같은 명령에 `--apply`를 붙인다.
Map처럼 루트 lock을 쓰면 `--consumer "$MAP" --workspace packages/kor-travel-map-admin/frontend`를 사용한다.
`--frontend`는 소비자 기준 lock 디렉터리, `--workspace`는 lock 기준 앱 경로이며 기본값은 모두 `.`이다.
워크플로 옵션 두 개를 생략하면 정책 파일을 건드리지 않는다. 지정하면 같은 작업의
`frontend-consumer-guard.yml@<SHA>` 호출과 `with.common-ref`가 모두 `--old-ref`의 40자리 SHA와
일치해야 한다. 별도로 고정한 Common checkout도 갱신하려면 `--checkout-job`으로 작업을 지정한다.
다른 파일이면 `--checkout-job .github/workflows/psycopg-policy.yml:psycopg-policy`처럼 파일명과 작업을 함께 적는다.
추가 정책 파일에는 `--workflow`를 반복한다. checkout 경로를 검사하는 지원 형식의 HEAD 검증식도 함께 바뀐다.
다른 저장소나 다른 경로의 검증식은 자동 대체하지 않는다. 기존 핀이 섞이면 중단한다.

앱의 `dependencies` 또는 `devDependencies`에 있는 `@kor-travel/ui`·`tokens`·`toast` 중
`file:vendor/` 직접 설치만 다룬다. 기존 파일·원장·npm v3 lock, 제작본의 해시·이름·버전과 의존성을 확인한다.
UI의 tokens 피어 외에 의존성이 달라지거나 이전 파일 참조가 남으면 중단한다.
CI 산출물을 받은 main push `docs` run에서는 `packages`와 함께 `tools (windows-2025)`도 성공했는지 확인한다([CI 규약 §9](../../standards/ci-deploy.md#9-common-자체-ci)).
적용 뒤에는 소비자에서 변경 내역과 [프런트 정책 검사](../../standards/frontend-libraries.md)를 확인한다.
설치·다운로드·커밋은 수행하지 않는다.

## 웹과 모바일이 파일을 공유할 때

Pinvi는 웹이 소유한 vendor를 모바일에서 참조한다. 공용 원장과 앱별 원장, 루트 lock, 두 정책 작업과 API·ETL 검사를 한 번에 대조한다.

```bash
python3 tools/update_frontend_artifacts.py --catalog-sha "$CATALOG_SHA" --packs "$PACKS" \
  --consumer "$PINVI" --workspace apps/web --shared-workspace apps/mobile \
  --workflow .github/workflows/common-frontend-policy.yml --old-ref "$OLD_REF" \
  --guard-job common-policy-web --guard-job common-policy-mobile \
  --checkout-job .github/workflows/api.yml:lint-typecheck-test \
  --checkout-job .github/workflows/etl.yml:sanity
```

계획 검토 후 `--apply`를 추가한다. 적용 후 같은 명령으로 변경 없음과 설치·검사 결과를 확인한다.
동일 파일명에 해시가 다른 제작본을 덮어쓰지 않는다. 미발행 후보를 교체할 때는 원래 패키지 고정 커밋의 변경만 되돌린 격리 사본에서 시작한다.

## 제작본 다운로드와 안내문

```bash
python3 tools/prepare_frontend_release.py --source "$SOURCE_SHA" --run "$RUN" --output "$PACKS" --apply
# 카탈로그를 검토하고 커밋한 다음 다시 실행한다.
python3 tools/prepare_frontend_release.py --source "$SOURCE_SHA" --run "$RUN" --announcement "$NOTICE"
```

`PACKS`와 `NOTICE`에는 저장소 밖의 새 경로를 쓴다. 같은 내용의 안내 파일은 재사용한다.
main 워크플로의 제작 SHA, ZIP, SRI와 패키지 해시를 검증한다. Python 참조가 바뀌었다면 검증한 커밋이 조상이고 패키지 트리가 같은지 확인한다.
이 명령은 안내문을 생성한다. 정식 발행 여부와 적용 승인은 최종 PR에서 확인한다.

## 저장소 안의 로컬 패키지

Transport 관리자는 `install-links=true`로 공개 웹의 주차장 UI를 복사한다.
이때 관리자 쪽 파일 세 개만 바꾸면 주차장 UI의 원본 선언과 관리자 lock에 이전 버전이 남는다.
#170 적용 중 npm이 이전 tokens를 공개 레지스트리에서 찾다가 404로 실패한 사례다.

직접 설치한 로컬 패키지도 바꿀 때는 `--local-package frontend/src`처럼 소비 저장소 기준 경로를 지정한다.
도구는 해당 경로와 일치하는 `file:` 선언, 패키지 이름과 버전, lock의 복사본을 대조한 뒤
UI·tokens·toast 중 양쪽에 같은 이전 버전으로 고정된 일반 의존성만 바꾼다.
루트의 일반·개발·선택 의존성으로 직접 복사한 패키지만 갱신한다. workspace는 이전 핀을 탐지하면 중단한다.
버전 범위와 정확한 버전이 섞인 로컬 패키지는 지원하지 않는다. 원본 선언과 lock을 확인한 뒤 다시 실행한다.
미리 보기에서 원본 `package.json`과 앱 lock을 확인하고 적용 뒤 각 앱의 `npm ci`를 실행한다.
