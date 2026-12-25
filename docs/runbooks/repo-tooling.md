# 저장소 공용 도구 채택

소비 저장소가 각자 복사해 쓰던 문서 조각 도구, 운영 정보 가림 검사, common 모듈 사본 대조, task 원장·alembic 규약·Prometheus 경보 규칙 검사를 common `tools/`와 재사용 workflow로 옮기는 절차다. 도구 목록은 [tools README](../../tools/README.md), 소비자 목록은 [consumers](../architecture/consumers.md) §8이 정본이다.

## 1. 공통 원칙

- workflow는 `common-ref`에 40자 commit SHA 또는 semver release tag만 받는다. 브랜치 이름은 거절한다.
- 도구는 Python 3.12+ 표준 라이브러리와 `git`만 쓴다. 소비자 의존성을 설치하지 않는다.
- 로컬 실행은 형제 checkout(`F:\dev\kor-travel-common`, WSL `~/dev/kor-travel-common`)의 같은 ref를 쓴다. 예: `python ../kor-travel-common/tools/fragments.py --root . check`.
- 채택 PR은 소비자 저장소의 기존 스크립트·시험을 지우고 workflow 호출로 바꾼다. common 작업 중에는 소비자 저장소를 고치지 않는다.

## 2. 문서 조각 — `tools/fragments.py`

PR은 정본(`docs/journal.md`·`CHANGELOG.md`)을 직접 고치지 않고 조각 디렉터리에 새 파일 하나를 더한다. 접기 PR이 머지 순서대로 정본에 접는다.

| 명령 | 동작 | 종료 코드 |
|---|---|---|
| `status` (기본) | 대상별로 접힐 조각을 새것부터 나열 | 0 / 1 형식 오류 |
| `check` | 작업 트리의 조각 형식만 검사 | 0 / 1 |
| `print <target>` | 접힐 블록을 stdout으로 | 0 / 1 |
| `policy --base <ref>` | `merge-base(base, HEAD)..HEAD` diff 규칙 | 0 / 1 |
| `apply [--base <ref>]` | 정본에 접고 조각 삭제 | 0 / 1 |

설정 오류와 명시한 `--config` 파일 부재는 exit 2다. `--config`를 생략하면 `docs/fragments.toml`을 읽고, 없으면 기본값(journal 대상 하나 + `docs/resume.md` 자유 편집)을 쓴다.

### 2.1 판정 규칙

- 조각 이름은 `[A-Za-z0-9][A-Za-z0-9._-]*.md`이다. `README.md`·`.gitkeep`만 건너뛰고, 그 밖의 숨김 파일·링크·디렉터리·대소문자만 다른 이름은 오류다.
- 조각은 BOM·CR·NUL 없는 UTF-8이다. 충돌 마커는 어디에 있어도 오류다. `entries` 조각은 첫 비어 있지 않은 줄이 `first_line`과 맞아야 하고, 코드 fence 밖의 `# ` 제목을 쓸 수 없다. 닫히지 않은 fence도 오류다.
- `bullets` 조각은 `- ` 불릿으로 시작하고 빈 줄과 제목을 쓸 수 없다.
- 순서는 기준 ref의 first-parent 이력에서 조각을 더한 커밋의 순번이다. 커밋 시각은 쓰지 않는다. 같은 커밋이면 이름 순, 미커밋 조각이 가장 새것이다.
- 접기 PR은 조각을 하나 이상 지운 PR이다. 정본·동반 문서·지운 조각 밖의 변경이 있으면 거절한다. `verify_fold`(기본 켬)는 지운 조각이 기준 시점의 가장 오래된 조각들인지, 정본이 그 조각을 머지 순서대로 접은 결과와 같은지 본다. 접은 조각이 없는 대상의 정본은 바뀌면 안 된다.
- 일반 PR에서 이미 머지된 조각의 수정(`M`·`T`)과 삭제는 오류다. 정본·동반 문서는 삭제할 수 없고 HEAD에서 일반 파일(mode `100644`·`100755`)이어야 한다(링크 교체 금지).
- `policy`는 merge-base 시점의 설정 파일을 쓰고(그 시점에 없으면 HEAD 설정), 그 설정으로도 HEAD 조각 형식을 다시 본다. 이미 있던 설정 파일을 바꾸는 PR은 그 파일만 담아야 하고, 그런 단독 PR은 `require_fragment`에서 면제된다. shallow clone이면 거절한다.
- 제목 판정은 들여쓰기 3칸까지의 `## `와 setext 2단계 제목(더한 `---` 밑줄의 윗줄을 HEAD 파일에서 확인)이다. 문서 제목 `# `은 항목이 아니므로 보지 않는다. 목록 판정은 들여쓰기 1칸까지의 `-`·`*`·`+`·`1.`·`1)`이다(더 깊은 하위 항목은 기존 항목 보강으로 본다).
- archive 분리 예외(`archive_prefix`)는 다음을 모두 만족할 때만 성립한다: 그 접두의 새 파일이 있고, 정본이 순감소하고, PR에 정본·새 archive·동반 문서·새 조각 밖의 변경이 없고, 정본에 더한 줄은 같은 PR에서 지운 줄의 재배치이거나 새 archive 파일을 링크하는 제목 아닌 인덱스 줄뿐이고, 나머지 지운 줄은 모두 새 archive 파일에 있으며, archive의 항목 제목(`## `)은 전부 옮긴 줄이다. archive 머리말 산문은 허용한다. 인덱스 줄의 문구까지는 판정하지 않으므로 archive 분리 PR은 리뷰어가 정본 diff를 직접 확인한다.
- `apply`는 shallow clone, 더러운 작업 트리, 추적되지 않은 조각, 보호 브랜치에서 거절한다. 모든 대상을 먼저 계산하고 하나라도 실패하면 아무 파일도 바꾸지 않는다.

### 2.2 설정 키

```toml
version = 1

[apply]
base = "origin/main"            # apply·policy 기본 기준
require_head_at_base = true     # false면 기준 이후 merge 커밋만 거절
require_branch = true
protected_branches = ["main", "master"]

[policy]
verify_fold = true
require_fragment = ["journal"]  # 일반 PR마다 조각을 요구할 target 이름
fragment_exempt = [".github/dependabot.yml"]  # 모든 변경 경로가 이 glob이면 요구 면제

[[target]]
name = "journal"                # 소문자·숫자·-
directory = "docs/journal.d"
document = "docs/journal.md"
kind = "entries"                # entries | bullets
first_line = '^## \S'           # entries 첫 줄 정규식
date = false                    # 첫 줄에 유효한 YYYY-MM-DD 필수
insert = "after-h1"             # after-h1 | top | section(bullets는 top·section)
section = ""                    # insert=section일 때 첫 `## ` 절이 맞아야 할 정규식
max_bytes = 0                   # 접은 결과 상한(0 = 없음)
direct_edit = "headings"        # forbid | headings | bullets | allow
archive_prefix = ""             # archive 분리 예외(§2.1) 접두. 빈 값이면 예외 없음

[[companion]]
path = "docs/resume.md"
rule = "free"                   # free | no-new-headings | standalone
non_empty = false
```

`direct_edit`: `forbid`는 일반 PR의 정본 변경 전부, `headings`는 제목 줄 추가, `bullets`는 최상위 불릿 순증가를 거절한다. 문서 경로는 조각 디렉터리 안에 둘 수 없고 조각 디렉터리끼리 겹칠 수 없다. `standalone` 동반 문서는 그 문서만 바꾸는 PR에서만 고칠 수 있고(처음 만드는 `A`는 예외), 그런 PR은 `require_fragment`에서 면제된다. 접기 PR에서는 동반 문서를 자유롭게 고친다.

### 2.3 workflow

```yaml
jobs:
  fragments:
    uses: digitie/kor-travel-common/.github/workflows/fragments-check.yml@<40자 SHA>
    with:
      name: fragments
      common-ref: <같은 40자 SHA>
      config: docs/fragments.toml
```

`pull_request`·`pull_request_target`에서는 PR base SHA, `merge_group`에서는 merge group base SHA로 `check`와 `policy`를 실행하고, 그 밖의 이벤트에서는 `check`만 실행한다. `policy: false`로 PR 규칙을 끌 수 있다. job summary에 접힐 조각 목록을 남긴다.

### 2.4 저장소별 채택 메모

템플릿은 [templates/fragments](../../templates/fragments)에 있고 소비자 `docs/fragments.toml`로 그대로 복사한다. 아래 차이는 2026-12-17 기준 각 origin/main 사본과의 비교다.

| 저장소 | 템플릿 | 기존 동작과 달라지는 점 |
|---|---|---|
| Map | `map.toml` | 순서를 커밋 시각 대신 first-parent 순번으로 정한다(2026-12-17 실측 결과 블록은 바이트 동일). 접기 PR 내용을 대조한다(기존은 형식만). `apply`가 HEAD=base와 깨끗한 작업 트리를 요구한다. archive 분리 예외가 지운 줄의 이동까지 확인한다. 들여쓴 제목도 막는다. 현재 조각 40개를 접으면 264,365 bytes로 상한을 넘으므로 첫 접기 전에 archive 분리가 필요하다(기존 도구도 같은 이유로 거절한다). `tests/unit/test_assemble_fragments.py`·`test_check_fragment_policy.py`는 common 시험으로 대체된다 |
| PinVi | `pinvi.toml` | 접기 PR 내용 대조와 가장 오래된 조각부터 접기 검사가 추가된다. resume·CHANGELOG 판정이 들여쓴 제목과 `*`·`+` 불릿까지 넓어진다. `scripts/tests/test_*fragment*.py`는 common 시험으로 대체된다 |
| transport·weather | `transport.toml`·`weather.toml` | 동일 규칙이다. `.md`가 아닌 파일은 조각 디렉터리에서 오류로 본다 |
| geo·Manager | `geo.toml`·`docker-manager.toml` | 동일 규칙이다(resume 링크 교체 거절 포함). geo `verify_journal.py`는 이 도구 범위 밖이라 유지한다 |
| concierge | `concierge.toml` | workflow가 PR마다 `policy`를 실행한다(기존은 `--check --base`일 때만). 접기는 가장 오래된 조각부터 연속이어야 한다(기존은 일부만 골라 접기 가능). 첫 줄 날짜의 유효성을 본다. 첫 줄 앞 빈 줄과 fence 안 `# `를 허용한다. 조각 끝 공백을 지우던 `.strip()` 대신 앞뒤 빈 줄만 지운다. archive 분리 예외가 글자 수 감소 대신 §2.1 조건(지운 줄 이동 확인)을 쓴다 |

필수 검사 이름: 재사용 workflow의 check 이름은 호출 job의 `name` 입력이다(위 예시는 `fragments`). 옛 조각 검사 job(`journal`·`journal-fragments` 등)이 branch protection·ruleset의 필수 검사로 등록돼 있으면, 이름이 바뀌는 순간 그 검사가 영원히 "대기"로 남아 PR이 머지되지 않는다. 채택 PR에서 ① 옛 이름을 `name`에 그대로 주거나 ② ruleset의 필수 검사를 새 이름으로 바꾸고 그 사실을 PR 본문에 적는다(Manager 2단계에서 확인, 2026-12-18). 현재 필수 목록은 `gh api repos/<owner>/<repo>/rules/branches/main`으로 본다.

채택 PR 순서: ① `docs/fragments.toml` 추가와 workflow 호출 → ② 같은 PR에서 기존 `scripts/assemble_fragments.py`·`check_fragment_policy.py`·시험·workflow 삭제 → ③ `docs/tasks-rule.md`(또는 journal-guide)의 명령 예시를 `python ../kor-travel-common/tools/fragments.py …`로 교체. 이 PR 자체는 `fragment_exempt` 밖이면 조각을 하나 더한다.

## 3. 운영 정보 가림 — `redaction-check.yml`

[`check_prod_redaction.py`](../../tools/check_prod_redaction.py)를 단독으로 호출한다. 링크 검사까지 함께 쓰려면 기존 `docs-check.yml`을 쓴다.

```yaml
  redaction:
    uses: digitie/kor-travel-common/.github/workflows/redaction-check.yml@<40자 SHA>
    with:
      name: redaction
      common-ref: <같은 40자 SHA>
      patterns-file: .prod-redaction-patterns
      scope: .
      changed-only: false
```

`changed-only: true`면 PR에서 merge-base 이후 추가·수정된 scope 안 파일만 본다. 그런 파일이 없으면 검사 없이 통과하고, 정책 파일이 바뀐 PR은 기존 파일까지 새 규칙으로 전체를 본다. push와 그 밖의 이벤트는 항상 전체를 본다. 정책 파일 형식은 common 루트 `.prod-redaction-patterns`와 같다. 원문은 출력하지 않는다.

Map 채택 메모: `scripts/check_prod_redaction.py`의 운영 도메인 규칙은 Map 자신의 `.prod-redaction-patterns`에 `[[patterns]]`로 옮긴다(값은 Map 저장소에만 둔다). 사설 IPv4 규칙은 common 기본 정책에 이미 있다. 기존 도구는 `docs/`만 보았으므로 첫 채택은 `scope: docs`로 시작하고, 전체 트리 전환은 기존 위반을 정리한 뒤 별도 PR로 한다. pre-commit 훅은 `--staged`로 바꾼다.

## 4. common 모듈 사본 — `tools/check_vendored_copies.py`

런타임에 common을 import할 수 없는 소비자 코드(transport·weather `scripts/_common/`, Manager `services/_common/`)는 common 파일을 바이트 그대로 복사한다. 저장소 루트 `kor-travel-common.vendored.json`이 사본을 선언한다.

```json
{
  "schema": "kor-travel-common.vendored.v1",
  "common_commit": "<40자 common commit>",
  "copies": [
    {
      "path": "scripts/_common/build_inputs.py",
      "source": "packages/py/kor-travel-common/src/kortravelcommon/build_inputs.py",
      "sha256": "<64자 hex>",
      "referenced_by": ["scripts/build-images.py"]
    }
  ]
}
```

검사 내용: 매니페스트 형식(미지 키·경로·중복), 사본이 링크 아닌 일반 파일이고 `sha256`과 같음(줄끝만 다르면 따로 알린다), `--common-root`가 주어지면 `common_commit:source`도 같은 `sha256`, `--common-branch`가 주어지면 `common_commit`이 그 브랜치의 조상, `referenced_by` 파일에 그 SHA-256 리터럴이 있음. 내용은 출력하지 않는다. exit 0 통과, 1 불일치, 2 입력 오류.

`referenced_by`는 리터럴이 파일 어딘가에 있는지만 본다(주석이어도 통과). 런타임 자기 검증 상수가 있는 사본은 이 필드를 반드시 적는다. 사본 경로는 소비자 `.gitattributes`에 `-text`로 두어 Windows `core.autocrlf` checkout에서도 바이트가 같게 한다.

```yaml
  vendored:
    uses: digitie/kor-travel-common/.github/workflows/vendored-copies-check.yml@<40자 SHA>
    with:
      name: common copies
      common-ref: <같은 40자 SHA>
      manifest: kor-travel-common.vendored.json
```

workflow는 매니페스트의 `common_commit`을 받고 `common-repository`의 main 이력(blob 제외)을 받아 그 커밋이 main에 머지된 것인지 확인한다. 리뷰되지 않은 PR head나 브랜치 커밋은 거절된다. 검사기 ref(`common-ref`)와 사본 원본 ref(`common_commit`)는 서로 독립이다.

갱신 절차: ① common에서 원본을 고쳐 머지한다 → ② 소비자에서 bash로 `git -C ../kor-travel-common cat-file blob <새 commit>:<source> > <path>`를 실행해 바이트 그대로 복사한다(PowerShell 리디렉션은 인코딩·줄끝을 바꾼다) → ③ 매니페스트의 `common_commit`·`sha256`과 `referenced_by` 파일의 상수를 함께 바꾼다 → ④ 로컬에서 `python ../kor-travel-common/tools/check_vendored_copies.py --root . --common-root ../kor-travel-common --common-branch origin/main`.

백업 엔진 `db_backup.py`와 `db_restore_swap.py`는 상대 import로 묶여 있어 **한 쌍**이다. 매니페스트에 둘 다 있어야 하고(같은 `common_commit`) 사본은 한 디렉터리에 둔다. 한쪽만 있거나 디렉터리가 다르면 검사기가 실패한다.

템플릿은 [templates/vendored](../../templates/vendored)에 있다(2026-12-17 common `51a7a81`과 세 저장소 origin/main의 사본이 모두 일치함을 확인). Manager는 backend가 common에 의존할 수 없으므로(`test_application_stack_install.py`) 이 방식이 유일한 공용화 경로다.

## 5. task 원장 — `tools/task_ledger.py`

Markdown 체크박스 원장(`docs/tasks.md`·`docs/tasks-done.md`·해제 조건 원장)의 규약과 조용한 삭제를 검사하고, 닫힌 절을 archive로 안전하게 옮긴다. Map의 `task_ledger_lint.py`·`check_task_ledger_deletions.py`·`archive_task_ledger_section.py`를 일반화했다.

| 명령 | 동작 | 종료 코드 |
|---|---|---|
| `lint` | 원장 파일 존재(링크 금지), malformed 체크박스(`- [y]`, `-[ ]` 등), 활성 원장의 허용 외 마커, 활성 원장에 체크박스가 있는데 ID가 0개인 경우. 원장별 체크박스·ID 수를 출력 | 0 / 1 |
| `deletions --base <ref> [--base <ref>]` | 활성 원장에서 사라진 task는 완료 원장에 실질 `[x]` 엔트리가 있어야 하고, 감시 원장과 그 archive 분리본에서 사라진 ID는 같은 변경의 체크박스가 근거여야 한다. 첫 해석 가능한 base와 HEAD의 merge-base를 기준으로 비교하고, 그 시점의 설정을 쓴다(PR이 자기 설정을 느슨하게 고쳐 통과할 수 없다). 원장이 링크·삭제되면 실패. 기준 시점에 설정 파일이 없으면 HEAD 설정을 쓰므로 도입 PR에서는 원장 항목을 지우지 않는다 | 0 / 1 / 2 |
| `report` | `archive.ledger`의 절별 fence·주석 경계 진단 | 0 |
| `archive "<절 제목>" --to <파일> [--label] [--date] [--apply]` | 검산(경계가 fence 밖, 상대 링크 없음, 체크박스 다중집합 보존) 후에만 옮긴다. 기본은 검산만 | 0 / 1 / 2 |

파싱 규약: fence·HTML 주석 안은 내용이 아니다. 체크박스 마커는 `-` 또는 `1.`이다. 번호 조문은 자기 `## ` 절의 task ID를 물려받아 `ID#번호` 조문 식별자를 갖는다. fence 안에 근거를 적어 위조할 수 없다.

```toml
version = 1

[ids]
task = 'T-[A-Z0-9][A-Z0-9-]*'    # 캡처 그룹·앵커·인라인 플래그 없이. transport 예: '[A-Z]+(?:-[A-Z0-9]+)+'
criterion = '[A-Z]\d{1,2}'       # 빈 값이면 끈다

[ledger]
active = "docs/tasks.md"
done = "docs/tasks-done.md"
active_markers = [" ", "~", "/"]  # 활성 원장에 허용하는 마커
done_min_chars = 40
watched = ["docs/tasks-acceptance.md"]  # 삭제 감시 원장(+ <archive_dir>/<stem>-*.md). 여러 개면 ID 공간이 겹치지 않아야 한다
archive_dir = "docs/archive"

[archive]
ledger = "docs/tasks-acceptance.md"   # 기본: watched 첫 항목
index_anchor = "과거 기록 아카이브"   # 이 줄 아래 `> |` 표 끝에 행을 더한다
max_bytes = 225280
header = "..."      # 필드: ledger_name label ledger_link today fence_markers parity
stub = "..."        # 필드: archive_name today
index_row = "..."   # 필드: label archive_name kib
```

workflow는 `task-ledger-check.yml`(입력 `config`, 기본 `docs/task-ledger.toml`)이다. `lint`와 `deletions --base <PR base 또는 push before> --base origin/<default>`를 실행한다. Map 템플릿은 [templates/task-ledger/map.toml](../../templates/task-ledger/map.toml)이다. 2026-12-17 Map origin/main에서 `lint` 통과, `report`가 기존 도구와 같은 결과(156개 절 중 8개 차단)를 냈다. 다른 저장소도 체크박스 원장이 있다. concierge(`**T-N**`)는 기본 정규식이 맞을 수 있고, transport(`PARKING-…`)·weather(`` `W-KMA-…` ``)는 `ids.task`를 먼저 맞춘다. PinVi·Manager·concierge에는 ID가 없는 항목도 많다 — ID가 없는 항목은 `deletions`가 감시하지 못한다. `lint`가 원장별 체크박스·ID 수를 출력하므로 그 값으로 실측한 뒤 채택한다. Map `tests/lint/test_task_ledger_conventions.py`의 acceptance 기록 존재·본문 길이 검사는 Map 고유 규약이라 Map에 남긴다.

## 6. alembic 규약 — `tools/alembic_lint.py`

DB 없이 migration 규약을 본다. alembic을 import하지 않고 AST로 `revision`·`down_revision`(문자열·None·튜플, 주석 대입 포함)을 읽는다.

- 모든 모듈에서 선언을 읽어야 한다(읽지 못한 모듈이 있으면 실패).
- revision id 길이 ≤ `width`(기본 32, `alembic_version.version_num`). 넘으면 DDL이 다 성공한 뒤 stamp에서 죽는다.
- revision 중복, 없는 `down_revision`, `single_head = true`면 head 수 ≠ 1.
- 읽지 못한 선언: 두 번 이상 대입, 증강 대입, 조건문·함수 안 대입은 실패다.
- `scan` 경로의 `.py`·`.sh`(설정 가능)에서 `alembic/<path_dirs>/<file>.{py,sql}` 리터럴(문자열·Path 연산자·따옴표 없는 형태)이 실제 파일을 가리키는지. f-string 보간·glob은 건너뛴다. 없는 scan 경로와 UTF-8이 아닌 파일은 실패다. `require_path_literals = true`(또는 `--require-path-literals`)면 하나도 못 찾을 때 실패.

```toml
version = 1
alembic_root = "alembic"
versions = ["alembic/versions"]
width = 32
single_head = false
require_path_literals = false
scan = ["src", "tests", "scripts"]
suffixes = [".py", ".sh"]
path_dirs = ["versions"]
```

workflow는 `alembic-check.yml`(입력 `config`, 기본 `alembic-lint.toml`, `require-path-literals`)이다. Map 템플릿 [templates/alembic-lint/map.toml](../../templates/alembic-lint/map.toml)은 2026-12-17 Map origin/main에서 통과(경로 리터럴 75건 확인)했다. Map의 두 `tests/lint/` 시험은 이 workflow로 대체한다. 폭은 alembic 소스에서 읽지 않고 설정값을 쓴다 — `alembic_version`을 다른 폭으로 만든 저장소는 `width`를 바꾼다.

## 7. 소스 변경의 journal 조각 요구 — `tools/check_journal_update.py`

`--staged`(pre-commit)나 `--base <sha>`(PR)에서 감시 경로(`--watch` glob, 기본 `src/*`·`tests/*`·`*/src/*`·`*/tests/*`)를 바꾼 변경에 `--fragment-dir`(기본 `docs/journal.d`) 바로 아래 새로 만든 조각(`README.md` 제외, 공백이 아닌 줄 1개 이상)이 없으면 실패한다. 기존 조각의 이름 변경·빈 줄 추가는 기록이 아니다. `BYPASS=1`은 일회성 우회다. 모든 PR에 조각을 요구하려면 `fragments.py`의 `require_fragment`를 쓰고, 이 도구는 pre-commit 훅으로 쓴다.

```yaml
# .pre-commit-config.yaml (Map 현행 훅의 entry만 바꾼 예)
- id: kor-travel-map-journal-required
  name: journal fragment (docs/journal.d/*.md) required for staged src/tests changes
  entry: python ../kor-travel-common/tools/check_journal_update.py --staged
  language: python
  pass_filenames: false
  always_run: true
```

## 8. Prometheus 경보 규칙 — `tools/prometheus_rules_lint.py`

앱 저장소의 `deploy/prometheus/alerts.yml`을 [prometheus-alerting](../standards/prometheus-alerting.md) 계약(PA-n)에 비춰 DB·Prometheus 없이 정적으로 본다. 표준 라이브러리만 쓴다 — PyYAML 없이 규칙 파일이 쓰는 YAML 부분집합(블록 매핑·시퀀스, 따옴표·블록 스칼라, 한 줄 flow 매핑)만 읽고, 앵커·태그·탭·여러 줄 일반 스칼라 같은 모르는 구문은 **읽지 않고 실패**한다(fail-closed). YAML 의미 검증은 이어지는 `promtool`이 한다.

| 코드 | 검사 | PA |
|---|---|---|
| PRL001 | 구조: 최상위 `groups`, 그룹 `name`·`rules`, 규칙 `alert`·`expr`. 같은 키 중복·모르는 구문 | PA-1 |
| PRL002 | 규칙 이름이 `alert_prefix`로 시작하고 `[A-Za-z0-9]`뿐이며 파일에서 유일 | PA-3 |
| PRL003 | `labels.severity`가 `warning`·`critical` | PA-6 |
| PRL004 | `annotations.summary`·`description`이 비어 있지 않음 | PA-8 |
| PRL005 | `for`·`keep_firing_for`가 Prometheus duration | PA-9 |
| PRL006 | description·summary의 `$labels.x`가 `expr`에서 살아남는 라벨(집계가 있으면 `by`·`on`·`group_*`에 든 것만 — `ignoring`은 지우는 쪽이라 제외, `absent(...)`는 인자의 동등 matcher 라벨만 남김, `without`은 증명할 수 없어 실패) | PA-8 |
| PRL007 | `by`·`on`·`group_*`의 라벨이 닫힌 목록(+`by_labels`)에 있음 | PA-24 |
| PRL008 | `job="…"`·`job=~"…"`(`"`·`'`·백틱 모두)가 설정 `jobs`와 맞고, 부정(`job!=`·`job!~`)은 쓰지 않으며, `up`은 양(positive) `job` 선택자로 `job`을 고름 | PA-4 |
| PRL009 | `computed_gauges` 지표를 쓰는 규칙에 `keep_firing_for`가 있고, 그 지표의 짝 `absent(<짝>)` 규칙이 있음 | PA-9·17 |
| PRL010 | `increase(X[…])`·`rate(X[…])`의 `*_total` 지표가 `preinitialized_counters`·`traffic_counters`에 선언됨 | PA-12 |
| PRL011 | 시험 파일이 YAML 부분집합으로 읽히고 모든 규칙 이름이 `alert_rule_test`의 `alertname:`으로 시험되며, 규칙마다 `exp_alerts`가 한 개 이상인(울리는) 사례가 하나는 있음(`exp_alerts: []`만으로는 시험이 아님) | PA-1·28 |
| PRL012 | Dagster run 실패를 세는 규칙 금지(`dagster…(fail|error)`·`run_failure`) | PA-10 |

```toml
version = 1
rules = "deploy/prometheus/alerts.yml"        # 기본값
tests = "tests/prometheus/alerts_test.yml"    # 기본값
alert_prefix = "KorTravelMap"
jobs = ["kor-travel-map-api"]
by_labels = []                                # 닫힌 목록에 더할 앱 라벨
traffic_counters = ["kor_travel_map_http_requests_total"]
preinitialized_counters = []

[computed_gauges]                             # 계산 gauge = 그것이 사라졌음을 말하는 짝 지표
```

workflow는 `prometheus-rules-check.yml`(입력 `config`, 기본 `prometheus-rules-lint.toml`, `promtool-image`)이다. 같은 job에서 검사기 → 운영 이미지 `promtool check rules` → `promtool test rules`를 실행한다(docker 필요, `ubuntu-24.04`). 이미지 기본값은 Manager `PROMETHEUS_IMAGE`와 같은 `prom/prometheus:v2.53.1`이고 `kortravelcommon.testing.prometheus.PROMTOOL_IMAGE`와 같아야 한다(저장소 시험이 대조). 앱 pytest에서는 같은 모듈의 `run_promtool_check`·`run_promtool_test`(docker·이미지가 없으면 skip)와 `assert_rules_metrics_exposed`(규칙이 고르는 지표·`le` 리터럴이 실제 `/metrics`에 있음)를 쓴다.

## 9. 배포한 migration — `tools/deployed_migrations.py`

운영에 적용한 migration 파일을 나중에 고치면 새로 만든 DB와 운영 DB의 모양이 달라진다. 배포한 파일의 SHA-256을 앱의 목록에 적고, 그 뒤로 내용이 바뀌면 CI가 막는다.

앱의 `kor-travel-common.policy.toml`에 적으면 `policy` 검사가 함께 돈다. 폴더가 여럿이면 `[[deployed]]`와 목록을 폴더마다 둔다.

```toml
[[deployed]]
versions = "alembic/versions"
list = "alembic/deployed.sha256"
suffixes = [".py", ".sql"] # 기본 [".py"]. migration이 읽는 SQL 파일이 같은 폴더에 있으면 적는다
max-pending = 1            # 선택. 목록에 없는 파일의 최대 개수
```

**처음 만들 때.** 목록 파일에 `#` 설명 한 줄만 적어 커밋하고 `record <지금 운영에 배포된 커밋>`을 돌린다. 기준은 늘 운영에 배포된 커밋의 파일이다. 병합한 뒤 고쳤지만 그 내용이 이미 배포된 파일은 지금 배포된 내용을 적고, 목록에 `# 0007_example.py: 처음 적용한 뒤 downgrade를 고쳤다`처럼 까닭을 적는다. 고친 내용이 아직 배포되지 않았으면 `record`가 거절한다. 배포된 내용으로 되돌리고 바꿀 것은 새 migration에 적는다.

**배포한 뒤.** 최신 main에서 `record <배포한 커밋>`을 돌려 더해진 줄을 PR로 올린다. 배포마다 하지 않아도 되지만, 새 migration을 배포했으면 다음 migration을 더하기 전에 한다.

```bash
python3 -B -X utf8 ../kor-travel-common/tools/deployed_migrations.py --root . record <배포한 커밋>
```

**의도한 갱신과 고친 것을 가르는 법.** `record`는 줄을 더하기만 한다. 그래서 `check`는 더해진 줄은 받고, 기준에 있던 줄이 없어지거나 해시가 달라지면 언제나 막는다. 목록이나 `versions`를 다른 자리로 옮기거나, `suffixes`를 줄이거나, `[[deployed]]`를 지워도 막는다. 하나만 예외다. 옛 migration을 하나로 합쳐 파일을 지우는 PR은 그 줄을 `# 지움 <파일>: <까닭>`으로 바꾼다. 파일이 남아 있으면 까닭을 적어도 막는다. 도구는 합친 것과 이름을 바꿔 고친 것을 가르지 못하므로, 지운 줄과 늘린 `max-pending`은 검사 출력에 "사람이 확인할 것"으로 적는다.

**견주는 자리.** branch가 갈라진 커밋과 견준다. 그 뒤에 main의 목록이 늘어도 이 branch가 지웠다고 보지 않는다. 배포한 줄이 main에 더해진 다음 그 파일을 고친 branch는 main을 합쳐야 걸리므로, 병합하기 전에 main을 합친다.

해시는 커밋된 내용으로 잰다. checkout의 줄바꿈이 달라도 같다. 커밋하지 않은 변경은 보지 않는다. 폴더나 목록이 없거나, 링크이거나, 저장소 밖을 가리키면 실패한다. 적은 커밋이 정말 배포된 것인지는 도구가 알 수 없으므로 PR에서 사람이 본다.
