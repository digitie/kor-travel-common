# 감지기로 도는 수집을 수집 화면에 보이기

- 상태: 구현함. Python 1.13.0과 UI 1.11.0에 들어간다. 할 일은 [T-528](../tasks/T-528-sensor-collections.md)에 있다.

Dagster 일정(cron) 없이 감지기(sensor)가 실행하는 수집도 공용 수집 화면에 보인다. 대상마다 간격이 다른 수집이 이렇게 돈다. 감지기가 자주 확인해 때가 된 대상을 골라 job을 띄운다.

## 정한 것

- **보기만 한다.** 대상별 간격의 정본은 앱의 DB다. Dagster나 공용 표에 옮겨 적지 않고, 바꾸는 곳은 앱의 화면이다.
- **대상의 이름과 주소는 받지 않는다.** 수와 간격의 범위, 다음 확인 때만 받는다.
- **시간표와 겹침 계산에는 넣지 않는다.** 언제 시작할지 미리 알 수 없다. 지금 도는 실행에는 보인다.

## 앱이 적는 것

```python
CATALOG = CollectionCatalog(
    specs=(…), schedules=DEFAULT_CRONS,
    sensors=(
        SensorCollection(
            name="channel_scan", sensor="dispatch_due_sources", job="source_scan",
            label="새 글 확인", kind="place", provides="…", source="…", source_update="대상마다 다름",
            terms="…", quota=Quota(daily_limit=read_limit), apply_url="https://…", docs_url="https://…",
        ),
    ),
    sensor_names=frozenset(…),  # 코드 위치에 있는 감지기 이름
    jobs=frozenset(…),          # 코드 위치에 있는 job 이름
)

async def channel_targets() -> CollectionTargets:
    """켜진 대상을 한 번에 세는 쿼리 하나."""
    return CollectionTargets(count=…, due=…, min_interval=…, max_interval=…, next_check_at=…)

CollectionConsole(CATALOG, …, targets={"channel_scan": channel_targets})
```

`name`은 감지기의 이름과 따로 둔다. 감지기 하나가 여러 수집을 띄울 수 있기 때문이다. 화면 주소에 쓰이므로 정한 뒤에는 바꾸지 않는다.

| 값 | 뜻 |
|---|---|
| `count` | 켜진 대상의 수 |
| `due` | 이미 확인할 때가 된 대상의 수 |
| `min_interval`, `max_interval` | 켜진 대상의 가장 짧은 간격과 긴 간격 |
| `next_check_at` | 아직 때가 되지 않은 대상 가운데 가장 이른 확인 시각. 시간대를 함께 준다 |

| `none_reason` | 대상이 없는 까닭. 예: "인증키를 넣지 않음", "설정에서 꺼 둠". `count`가 0일 때만 적고, 화면은 "대상 없음" 대신 보인다. 운영자도 보므로 키의 이름과 값, 주소를 적지 않는다 |

### 간격이 하나로 정해진 감지기

간격이 코드나 설정에 하나로 정해져 있으면 `SensorCollection(interval=timedelta(minutes=10))`으로 적는다. 화면에 "대상마다 다름" 대신 "10분마다"로 보인다. 이런 수집은 `targets`에 읽는 함수를 주지 않아도 되고, 그러면 다음 확인 자리에 "정해진 시각 없음"이 나온다. 대상 수나 까닭도 보이려면 함수를 함께 준다.

`interval`은 보이는 값일 뿐 감지기를 바꾸지 않는다. 감지기가 쓰는 설정값을 그대로 넘긴다.

## 화면

- **목록:** 간격 자리에 "대상마다 다름"과 "6시간~7일마다"를, 다음 실행 자리에 대상의 수와 다음 확인 때를 보인다. 최근 실행과 메모리는 job의 이름으로 읽는다. 켜짐은 감지기의 상태다.
- **상세:** 수집 설명, 대상의 요약, 최근 실행의 부하를 보인다. 주기를 바꾸는 단추가 없고 앱에서 바꾼다고 적는다.
- **서버:** 주기를 바꾸는 요청과 미리 보기는 거절한다.

job 하나가 다른 일도 하면 그 실행도 최근 실행과 부하에 섞인다. 나눠 보려면 앱이 job을 나눈다.

## 부하와 실패

- 읽기 함수는 수집마다 많아야 15초에 한 번 부른다. 켜진 대상을 세는 쿼리 하나면 된다. 앱 화면에서 바꾼 간격은 다음에 읽을 때 보인다.
- 읽기 함수가 2초 안에 답하지 않거나 실패하면 1분까지는 마지막 숫자를, 그 뒤에는 그 수집의 숫자만 비워 보인다. 10초가 지나도 끝나지 않으면 그만두고 다시 부른다. `CollectionTargets`가 받지 않는 값(숫자로 준 간격, 음수)도 실패다. 확인 시각에 시간대가 없으면 그 시각만 "확인 시각 모름"으로 보인다. 다른 수집과 최근 실행은 그대로 보인다.
- 감지기의 켜짐을 읽는 Dagster 요청이 하나 늘어난다. 감지기 수집을 적지 않은 앱은 보내지 않는다.

## CI 검사

`python -m kortravelcommon.collection_spec <모듈>:CATALOG`가 다음을 실패로 알린다.

- 코드 위치에 없는 감지기나 job
- 일정이나 다른 감지기 수집과 같은 이름
- 빈 설명 칸. 일정과 같은 규칙이다

읽기 함수의 이름이 `sensors`의 `name`과 다르거나, `interval`이 없는 수집에 함수가 없으면 API가 뜰 때 실패한다.

## 일정만 쓰는 앱

바뀌는 것이 없다. 목록 응답에 `targets`가 `null`로 더해질 뿐이다. OpenAPI를 커밋한 앱은 다시 만든다. 이 칸을 모르는 옛 화면도 그대로 동작한다.
