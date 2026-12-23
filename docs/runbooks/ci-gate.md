# 앱의 PR 검사를 policy와 gate로 옮기기

앱의 짧은 정책 검사를 job 하나로 묶고, 필수 검사를 `gate` 하나로 바꾸는 절차다. 규칙은 [CI 규약 §4.2](../standards/ci-deploy.md), 이유는 [ADR-027](../adr/027-single-gate-required-check.md)에 있다. 두 단계는 다른 PR로 해도 된다. `gate`를 더하는 PR은 먼저 병합해도 되지만, **저장소 설정의 필수 검사는 그 앱의 `policy`가 통과한 뒤에 바꾼다.** 그 앞에 필요한 일(발행, 공용 Dagster host)은 [CI 조사 §6](../reports/2026-12-22-ci-survey.md#필수-검사를-gate로-바꾸는-순서)에 순서대로 있다.

## 1단계: policy

`policy`는 앱의 의존성이 common의 지금 기준과 맞아야 통과한다. 그래서 common Python 1.11.0이 발행된 뒤 **의존성 기준을 맞추는 PR에서 함께 켠다.** `gate`와 시험 나누기는 기다리지 않고 먼저 쓸 수 있다. 아래 `<커밋>`은 이 문서가 들어 있는 common main 커밋이다.

1. [templates/policy](../../templates/policy/)의 앱 파일을 앱 루트에 `kor-travel-common.policy.toml`로 복사한다. 지금 workflow의 경로와 색 이름을 옮겨 둔 것이다. 그 뒤 바뀐 경로가 있으면 고친다.
2. `ci.yml`에 job을 더한다. common 커밋을 적는 다른 곳(`gate`, 준비 action, 도구를 쓰려고 받는 checkout)과 같은 값이어야 한다. 다르면 `policy`가 실패한다.

   ```yaml
   policy:
     uses: digitie/kor-travel-common/.github/workflows/policy-check.yml@<커밋>
   ```

3. 같은 PR에서 대신한 것을 지운다: `common-adoption`, `common-frontend-policy`, 작업 기록·할 일·사본·migration·운영 정보·경보 규칙을 부르던 workflow와 job, 버전 검사만 하던 job과 step. 지운 job을 `needs`로 기다리던 job이 있으면 그 줄도 지운다. 앱의 자체 검사는 `[[own]]`으로 옮긴다.
4. push 전에 돌린다. common checkout이 옆에 있으면 된다.

   ```bash
   python ../kor-travel-common/tools/policy.py
   ```

   workflow에 적은 커밋의 검사기를 내려받아 쓰므로 CI와 결과가 같다. docker나 Node가 없으면 그 검사만 "못 돌림"으로 알리고 CI에 맡긴다. 아직 병합하지 않은 common을 시험할 때만 `--this-common`을 준다.

지우려는 이름이 아직 필수 검사라면 지우지 않는다. 2단계로 필수 검사를 `gate`로 바꾼 뒤에 지운다.

## 2단계: gate

1. PR에서 도는 job을 `ci.yml`에 모은다. 큰 workflow는 `on: workflow_call`로 바꾸고 `ci.yml`에서 `uses: ./.github/workflows/<파일>`로 부르면 내용을 옮기지 않아도 된다. 이때 **부르는 쪽과 불리는 쪽의 `concurrency` group이 같으면 서로 취소한다.** `github.workflow`는 불린 파일에서도 부른 workflow의 이름이다. 불리는 파일의 `concurrency`는 지우거나 파일마다 다른 이름을 적는다(CI-8).
2. `on.pull_request.paths`를 지우고 `changes` job이 정하게 한다. 출력은 `true`나 `false`다. 비교할 수 없거나 모르는 경로면 `true`다. 범위나 통과를 정하는 스크립트가 바뀌어도 모두 `true`다.

   **범위는 base가 기본 branch일 때만 줄인다.** 아니면 `BASE`를 비워 모두 돌린다. 다른 branch에 쌓은 PR에서 건너뛴 결과는 base를 main으로 바꾼 뒤에도 성공으로 남는다.

   ```yaml
   env:
     BASE: ${{ github.base_ref == github.event.repository.default_branch && 'HEAD^1' || '' }}
   run: python3 <범위 스크립트> --base "$BASE"
   ```

   **불린 파일 안의 job `if`는 `ci.yml`의 `changes`로 옮긴다.** 안에서 건너뛴 job은 `gate`에 성공으로 보인다. 매일 도는 시험처럼 PR과 관계없는 job만 정책 파일의 `exceptions`에 `[파일, job, if, 이유]`로 적는다. step의 `if`는 검사하지 않으므로 직접 본다.
3. 마지막에 `gate`를 더한다. 다른 job을 모두 `needs`에 적는다.

   ```yaml
   gate:
     needs: [changes, policy, backend, frontend]
     if: ${{ !cancelled() }}
     runs-on: ubuntu-24.04
     timeout-minutes: 5
     steps:
       - uses: digitie/kor-travel-common/.github/actions/gate@<커밋>
         with:
           needs: ${{ toJSON(needs) }}
           skippable: |
             backend: backend
             frontend: frontend
   ```

   `skippable`의 왼쪽은 job, 오른쪽은 `changes`의 출력이다. 출력이 `false`일 때만 건너뛴 것을 인정한다. 출력을 여러 개 적으면 모두 `false`여야 한다. 적지 않은 job이 건너뛰어지면 막는다.

   `if`는 꼭 `!cancelled()`로 쓴다. 앞 job이 실패하거나, 하나만 취소되거나(시간 초과 등), 건너뛰어져도 `gate`는 돌고 그 결과로 막는다. 새 push로 실행 전체가 취소됐을 때만 돌지 않는다. 그때 `gate`는 `cancelled`로 남아 필수 검사를 통과시키지 않는다. `always()`를 쓰면 취소된 실행의 `gate`가 runner를 기다려 새 실행을 늦춘다. 확인한 기록은 [ADR-027](../adr/027-single-gate-required-check.md#always를-쓰지-않는-이유)에 있다.
4. 정책 파일의 `[gate]` 주석을 푼다. 그때부터 `policy`가 다음을 확인한다: `gate`가 모든 job을 기다리는지, `if: ${{ !cancelled() }}`인지, `gate`의 step이 위 모양과 똑같은지, `skippable`과 그 job의 `if`가 같은 출력을 보는지, 경로 필터나 `continue-on-error`가 없는지, 불린 파일에 job `if`가 없는지, 이름이 `gate`인 다른 job이 없는지, `gate`가 있는 파일의 최상위에 `env`나 `defaults`가 없는지. PR과 관계없이 손으로 돌리는 job은 `outside`에 적는다.
   **표준 모양이 아니면 거절한다.** 검사기는 의존성 없이 돌아야 해서 YAML을 다 읽지 않는다. 최상위 키는 들여쓰지 않고, job 이름은 두 칸, job의 설정은 네 칸이며 `키: 값`으로 적는다. job의 설정에 따옴표, 콜론 앞 공백, 한 줄 표기를 쓰면 실패한다. 2026-12-23의 앱 8곳 workflow에는 그런 표기가 없었다. `needs`나 `steps`의 목록을 키와 같은 네 칸에 두는 표기(여섯 칸으로 쓴다), 첫 줄의 `---`, BOM이 붙은 파일도 거절한다.

   앱의 범위 스크립트가 base를 제대로 가리는지는 확인하지 못한다. 앱의 시험으로 고정한다.

   **쌓은 PR은 main과도 비교하므로 아래 PR의 잘못으로도 막힌다.** 예를 들어 아래 PR에 작업 기록 조각이 없으면 위 PR도 실패한다. 아래 PR을 고친 뒤 위 PR에 반영한다. base가 기본 branch가 아니면 `codex/release-*`로 보내는 PR도 쌓은 PR로 본다. 시험을 모두 돌릴 뿐, 그 이유만으로 막지는 않는다.

   **`[own]` 검사가 비교 기준을 쓰면 명령에 `{base}`를 적는다.** 쌓은 PR에서 바로 아래 branch와 main에 대해 한 번씩 돈다. 환경 변수 `KT_POLICY_BASE`에는 main만 들어 있어, 그것만 읽으면 이 PR이 빠뜨린 것을 놓칠 수 있다.

   ```toml
   [[own]]
   name = "조각 규칙"
   run = ["python3", "scripts/check_fragment_policy.py", "{base}"]
   ```

   **`.github/`나 정책 파일을 바꾼 PR은 사람이 확인한다.** PR은 자기가 바꾼 workflow와 정책 파일로 검사받는다. 표를 지우거나 `outside`, `exceptions`를 늘려도 그 PR에서는 통과할 수 있다. `policy`는 바뀌거나 빠진 설정을 경고로만 알린다.

   **`ci.yml`의 `push`는 기본 branch만 둔다.** `push` 실행의 `gate`도 같은 커밋을 head로 하는 PR의 필수 검사로 쓰이는데, 그 실행은 PR에서만 도는 검사를 하지 않는다. 손으로 돌린 실행(`workflow_dispatch`)의 `gate`는 필수 검사로 쓰이지 않으므로 이름을 바꿀 필요가 없다. GitHub가 [그렇게 정했고](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks), 2026-12-23에 앱 PR 3건에서 같은 head의 수동 실행이 PR의 검사 목록에 없는 것을 확인했다.
5. 필수 검사를 바꾼다. 순서가 어긋나면 PR이 모두 막힌다.
   1. 옛 이름의 job을 그대로 둔 채 `gate`를 더한 PR을 main에 병합한다.
   2. 그 main을 반영한 다른 PR에서 `gate`가 성공하는지 보고 유지자에게 알린다.
   3. `policy`가 통과한 뒤 유지자가 저장소 설정에서 `gate`를 넣고 옛 이름을 뺀다. 출처는 **GitHub Actions**로 고른다. 그래야 다른 앱이나 토큰이 올린 같은 이름의 결과를 받지 않는다.
   4. 열린 PR에 main을 반영해 새로 push한다. 그래야 `gate`가 생긴다.
   5. 다른 PR에서 옛 job을 지운다.

## 시험 나누기

`tools/shard_tests.py`가 파일별 시간으로 조각을 정하고, 조각의 합이 전체 목록과 같은지 확인한다. 쓰는 법은 파일 머리말에 있다. `setup-python-app`을 쓰면 경로가 `KT_COMMON_TOOLS`에 들어 있다.

## Python과 Node 준비

```yaml
- uses: digitie/kor-travel-common/.github/actions/setup-python-app@<커밋>
  with:
    uv-version: 0.14.0
    dependency-files: backend/uv.lock
    working-directory: backend
    install: uv sync --locked --extra dev
- uses: digitie/kor-travel-common/.github/actions/setup-node-app@<커밋>
  with:
    working-directory: frontend
```

버전은 `.python-version`, `.nvmrc`, `packageManager`에서 읽는다. `.python-version`이 없는 저장소는 같은 PR에서 저장소 루트에 만들고 운영 이미지와 같은 버전 한 줄(예: `3.12`)만 적는다. 다른 곳에 두면 `python-version-file`로 경로를 준다. 캐시는 main에서만 저장한다. 처음 적용한 PR은 캐시가 없어 한 번 느리다.

## 되돌리기

1단계는 PR을 되돌리면 된다. 2단계는 다음 순서로 한다.

1. `gate`를 둔 채 옛 job을 되살리는 PR을 병합한다.
2. 유지자가 저장소 설정을 옛 이름으로 바꾼다.
3. `gate`를 지운다.
