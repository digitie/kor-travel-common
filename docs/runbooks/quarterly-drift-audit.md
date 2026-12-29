# 소비 저장소 분기 감사

Common과 각 앱의 차이를 측정하고 [분기 감사 기록](../reports/README.md)에 남긴다. [T-503](../tasks/T-503-adoption-report-2026-q4.md)은 이 수치와 채택 비용으로 공용화의 효과를 판단한다. 감사 규칙의 근거는 [설계 브리프](../plan/design-brief.md)의 D-07·D-14·D-19다.

## 1. 기준 커밋과 승인 핀

Common과 소비자의 깨끗한 체크아웃에서 `git rev-parse HEAD`와 `git status --short`를 확인한다. 결과는 작업 트리 밖 `$OUT`에 둔다. 아래 명령은 Common 루트에서 실행한다. `$ROOT`는 소비자별 디렉터리의 부모, `$DAY`는 감사일(YYYY-MM-DD)이다.

```bash
apps=(concierge docker-manager forest geo map pinvi transport weather)
mkdir -p "$OUT"
for app in "${apps[@]}"; do
  git -C "$ROOT/$app" rev-parse HEAD > "$OUT/$app.sha"
done
```

[승인 핀](../../consumers.pins.json)은 패키지별 smoke 역할 목록이다. 각 역할의 저장소와 검증한 main SHA를 대조한다. SHA 갱신은 역할과 라이선스 승인을 유지한 별도 PR로 진행한다. [consumer-smoke](../../.github/workflows/consumer-smoke.yml)에 역할, 후보 자산 URL과 SHA-256, 불변 Common 참조를 지정한다. 성공 URL을 감사 기록에 넣는다. 실패하면 해당 핀을 기존 값으로 되돌리고 원인을 후속 작업으로 남긴다. 핀이 없는 앱이나 원격 확인을 하지 않은 로컬 SHA도 표에 구분해 남긴다.

## 2. 매니페스트와 통합 지도

```bash
python3 -B tools/collect_manifests.py --input templates/manifests --write
python3 -B tools/collect_manifests.py --input templates/manifests --check
args=()
for app in "${apps[@]}"; do
  args+=(--consumer "$app=$ROOT/$app")
done
python3 -B tools/collect_manifests.py "${args[@]}" --out "$OUT/integration-map.md"
```

[통합 지도](../integration-map.md)와 [채택 준비 표](../architecture/adoption-readiness.md)는 예시로 재현한다. 실측 지도는 별도 보관한다. 입력 오류가 나면 해당 앱의 `kor-travel-common.lock.json`을 `tools/validate_manifest.py`로 확인한다. 각 잠금 파일과 선언 버전을 대조한다. 공용 호스트 등 별개로 고정하는 범위는 차이를 따로 적는다.

## 3. 버전 차이

각 앱에 아래 명령을 실행한다. [버전 규칙](../standards/versions.md)에 따라 보고 모드에서도 JSON의 `summary`와 `findings`를 확인한다. 실행 실패와 규칙 위반을 구분한다.

```bash
for app in "${apps[@]}"; do
  root="$ROOT/$app"
  python3 -B tools/check_versions.py "$root" --registry versions.json \
    --manifest "$root/kor-travel-common.lock.json" --mode report --today "$DAY" \
    --no-step-summary --json "$OUT/$app.versions.json"
done
```

## 4. 예외 만료와 재검토

```bash
python3 -c 'import json; print(json.load(open("versions.json", encoding="utf-8"))["exceptions"])'
rg '^(  - app:|    (rule|review|sunset):)' docs/standards/openapi-exceptions.yaml
git -C "$root" ls-files '*contrast-baseline*.json' '*ux-baseline*.json'
```

마지막 명령은 앱마다 실행한다. 매니페스트가 지정한 별도 경로도 읽는다. 버전·대비·UX의 `until`과 [OpenAPI 예외](../standards/openapi-exceptions.yaml)의 `review`, 날짜가 있는 `sunset`을 감사일 및 30일 뒤와 대조한다. 경과·30일 이내·이후로 나눠 앱, 규칙, 기한, 후속을 표에 적는다. 날짜 누락은 [OpenAPI 규약](../standards/openapi.md)과 [버전 규칙](../standards/versions.md)으로 확인한다.

## 5. UX 기준선과 전체 지적

```bash
for app in "${apps[@]}"; do
  python3 -B tools/ux_lint.py --root "$ROOT/$app" --json > "$OUT/$app.ux.json"
done
```

같은 범위를 유지하려면 전체 트리를 읽고 변경분 필터를 쓰지 않는다. 앱 기준선이 있으면 `--baseline`을 추가하고 `expired`도 확인한다. 기준선 등록 수, `findings`와 `warnings` 길이를 따로 기록한다. 보고 모드의 `fail_count`로 지적 수를 대체하지 않는다.

## 6. UI 우회 패치

[T-211](../tasks/T-211-ui-registry-channel-drift.md)에서 `ui_drift.py` 구현을 종료했다. 앱별 추적 파일에서 패치와 설치 시 변경 스크립트를 찾는다.

```bash
git -C "$root" ls-files '*patches/*kor-travel*ui*.patch' > "$OUT/$app.patches.txt"
git -C "$root" grep -lE 'patch-package|patchedDependencies|patch:@kor-travel/ui' \
  -- '*package.json' '*lock.yaml' > "$OUT/$app.patch-candidates.txt"
```

`git grep` 종료 코드 1은 일치 없음이다. 후보를 확인해 실제 UI 변경 파일만 센다. 설치본 해시나 과거 조치 횟수를 확인하지 못하면 그 범위는 `NOT_RUN`으로 적는다.

## 7. Provider SHA

```bash
git -C "$root" grep -hoE 'digitie/python-[a-z0-9-]+-api(\.git)?(@|\?rev=|#)[a-f0-9]{40}' \
  -- '*pyproject.toml' '*uv.lock' '*poetry.lock' '*.txt' '*.in' | sort -u > "$OUT/$app.providers.txt"
```

저장소별 전체 SHA를 [versions.json](../../versions.json)의 `providers.packages.*.ref` 및 지난 분기의 같은 입력과 대조한다. ref가 없으면 앱 간 차이만 표시한다. 같은 Git 의존성이 여러 범위에 나온 경우 이름과 SHA로 중복을 제거한다.

## 8. 판정과 후속

`python3 -m json.tool "$OUT/$app.versions.json"`으로 원본 수치를 확인한다. 앱별로 버전·매니페스트·버전 예외·OpenAPI·대비·UX·패치를 한 행에 적고 provider 차이는 별도 표에 적는다. 만료 또는 30일 이내 항목마다 연장 PR이나 소비자 이관 task를 연결한다. 근거 없는 0은 쓰지 않는다. 미실행 축은 사유를 적고 종합 판정은 비워 둔다.

## 9. 조사 기준 갱신

`cat "$OUT"/*.sha`로 확인한 SHA를 [조사 색인](../survey/README.md) 새 절에 추가한다. 기존 절과 조사 본문을 유지하고 `git diff --stat -- docs/survey/`로 색인 하나만 바뀌었는지 확인한다.

## 10. 분기 기록과 재검증

`docs/reports/drift-audit-YYYY-QN.md`에 감사일, 기준 커밋, 도구 버전, 범위, 집계표, 명령, 파일명과 후속을 남긴다. 원시 JSON은 저장소 밖에 보관한다. 아래 세 명령에서 오류가 없어야 한다. 원격 smoke 등 미실행 항목은 상세 task에 외부 선행으로 남긴다.

```bash
python3 -B tools/collect_manifests.py --check
python3 -B tools/validate_document_links.py
python3 -B tools/validate_plan.py
```
