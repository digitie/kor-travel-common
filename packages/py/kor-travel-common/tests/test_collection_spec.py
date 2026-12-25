# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""수집 설명의 형식, 검사, 주소 점검 시험."""

from __future__ import annotations

import subprocess
import sys
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from kortravelcommon import collection_links, collection_spec
from kortravelcommon.collection_spec import (
    INTERNAL,
    NOT_REQUIRED,
    TO_CONFIRM,
    Cadence,
    CollectionCatalog,
    CollectionSpec,
    EditRule,
    LoopCollection,
    LoopRun,
    LoopState,
    Quota,
    Recommendation,
    SensorCollection,
    check_collections,
    collections_markdown,
    cron_view,
    spec_payload,
    url_problem,
)
from kortravelcommon.cron_period import cron_fires, cron_period, cron_season, max_daily_runs
from kortravelcommon.cron_text import describe_cron

FERRY = CollectionSpec(
    schedule="ferry_timetable",
    label="여객선 시간표",
    kind="timetable",
    provides="항로와 출발 시각",
    source="보기용 기관",
    source_update="하루 한 번",
    terms="출처 표시",
    quota=Quota(daily_limit=lambda: 1000, daily_share=300),
    apply_url="https://www.data.go.kr/data/15000001/openapi.do",
    docs_url="https://www.data.go.kr/data/15000001/openapi.do",
    recommended=Recommendation(cron="45 2-22/4 * * *", reason="하루 한 번 바뀌고 12분 걸린다"),
    edit=EditRule(
        editable=frozenset({"interval", "time"}),
        min_interval=timedelta(hours=4), max_interval=timedelta(days=1),
        calls_per_run=30, budget_group="ferry",
    ),
)
PURGE = CollectionSpec(
    schedule="purge", label="오래된 기록 정리", kind=INTERNAL,
    provides="보존 기간이 지난 기록 삭제",
    recommended=Recommendation(cron="20 4 * * *", reason="수집이 적은 때"),
    edit=EditRule(locked_reason="운영 작업"),
)
CATALOG = CollectionCatalog(
    (FERRY, PURGE), {"ferry_timetable": "45 */4 * * *", "purge": "20 4 * * *"}
)


def _broken() -> CollectionCatalog:
    return replace(CATALOG, specs=(FERRY,))


def _without_links() -> CollectionCatalog:
    return replace(CATALOG, specs=(PURGE,), schedules={"purge": "20 4 * * *"})


def _fields(spec: CollectionSpec, **catalog: object) -> set[str]:
    found = check_collections(replace(CATALOG, specs=(spec, PURGE), **catalog))
    return {problem.field for problem in found}


def test_complete_catalog_passes() -> None:
    assert check_collections(CATALOG) == []


def test_every_schedule_needs_exactly_one_spec() -> None:
    missing = check_collections(replace(CATALOG, specs=(FERRY,)))
    assert [(p.schedule, p.message) for p in missing] == [("purge", "설명이 없습니다.")]
    twice = check_collections(replace(CATALOG, specs=(FERRY, FERRY, PURGE)))
    assert [p.message for p in twice] == ["설명이 두 개입니다."]
    gone = check_collections(replace(CATALOG, schedules={"purge": "20 4 * * *"}))
    assert [p.message for p in gone] == ["코드에 없는 일정입니다."]


@pytest.mark.parametrize(
    "name",
    ["label", "provides", "source", "source_update", "terms", "quota", "apply_url", "docs_url"],
)
def test_empty_field_fails(name: str) -> None:
    empty = " " if name in {"label", "provides", "source"} else None
    assert _fields(replace(FERRY, **{name: empty})) == {name}


def test_apply_page_may_be_not_required_but_docs_page_may_not() -> None:
    assert _fields(replace(FERRY, apply_url=NOT_REQUIRED)) == set()
    assert _fields(replace(FERRY, docs_url=NOT_REQUIRED)) == {"docs_url"}
    assert _fields(replace(FERRY, quota=Quota(daily_limit=NOT_REQUIRED))) == set()


def test_to_confirm_list_only_shrinks() -> None:
    unknown = replace(FERRY, docs_url=TO_CONFIRM, quota=Quota(daily_limit=TO_CONFIRM))
    listed = frozenset({("ferry_timetable", "docs_url"), ("ferry_timetable", "quota")})
    assert _fields(unknown) == {"docs_url", "quota"}
    assert _fields(unknown, to_confirm=listed) == set()
    assert _fields(FERRY, to_confirm=listed) == {"docs_url", "quota"}


def test_internal_job_has_no_source_and_cannot_be_edited() -> None:
    wrong = replace(PURGE, source="x", edit=EditRule(editable=frozenset({"switch"})))
    found = {p.field for p in check_collections(replace(CATALOG, specs=(FERRY, wrong)))}
    assert found == {"source", "edit"}


def test_regular_times_are_part_of_the_code_cron() -> None:
    def fields(regular: object, default: str = "0,15 0,8,16 * * *") -> set[str]:
        spec = replace(FERRY, regular_cron=regular)
        schedules = {**CATALOG.schedules, FERRY.schedule: default}
        catalog = replace(CATALOG, specs=(spec, PURGE), schedules=schedules)
        return {problem.field for problem in check_collections(catalog)}

    assert fields("0 0,8,16 * * *") == set()
    assert fields("5 0 * * *") == {"regular_cron"}
    assert fields("0 25 * * *") == {"regular_cron"}
    # 모두 정기면 적을 필요가 없다.
    assert fields("0,15 0,8,16 * * *") == {"regular_cron"}


def test_edit_rule_and_recommendation() -> None:
    owner = replace(FERRY, recommended=replace(FERRY.recommended, decided_by_owner=True))
    assert _fields(owner) == {"edit"}
    assert _fields(replace(FERRY, edit=EditRule())) == {"edit"}
    assert _fields(replace(FERRY, edit=replace(FERRY.edit, max_interval=None))) == {"edit"}
    often = replace(FERRY, recommended=Recommendation(cron="0 * * * *", reason="x"))
    assert _fields(often) == {"recommended"}
    broken = replace(FERRY, recommended=Recommendation(cron="0 25 * * *", reason=" "))
    assert _fields(broken) == {"recommended"}
    retry = Recommendation(cron="0 8 1 * 1", reason="x")
    locked = replace(FERRY, recommended=retry, edit=EditRule(locked_reason="재시도 시각"))
    assert _fields(locked) == {"recommended"}
    said = replace(locked, recommended=replace(retry, text="하루 2번, 실패하면 15분 뒤 다시"))
    assert _fields(said) == set()
    assert collection_spec.cron_text(said, "0 8 1 * 1") == "하루 2번, 실패하면 15분 뒤 다시"
    assert collection_spec.cron_text(said, "0 8 * * *") == "매일 08:00"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.data.go.kr/data/15044967/fileData.do",
        "https://data.kric.go.kr/rips/M_01_02/detail.do?id=182&service=trainUseInfo",
    ],
)
def test_public_urls_pass(url: str) -> None:
    assert url_problem(url) is None


@pytest.mark.parametrize(
    "url",
    [
        "http://www.data.go.kr/x",
        "https://someone@www.data.go.kr/x",
        "https://www.data.go.kr:8443/x",
        "https://203.0.113.7/x",
        "https://localhost/x",
        "https://www.data.go.kr/x?serviceKey=abc",
        "https://www.data.go.kr/x?a=" + "A1" * 20,
        "https://www.data.go.kr/x#access_token=abc",
        "https://www.data.go.kr/x y",
        "https://www.data.go.kr/가",
        "https://[broken",
        "",
    ],
)
def test_unsafe_urls_fail(url: str) -> None:
    assert url_problem(url) is not None


def test_payload_reads_the_quota_setting_and_marks_links() -> None:
    body = spec_payload(replace(FERRY, apply_url=NOT_REQUIRED))
    assert body["quota"] == {"state": "known", "daily_limit": 1000, "daily_share": 300}
    assert body["apply"] == {"state": "not_required", "url": None}
    assert body["docs"] == {"state": "url", "url": FERRY.docs_url}
    assert spec_payload(PURGE)["quota"]["state"] == "none"  # type: ignore[index]


LANDSLIDE = ("20 * * 5-10 *", "20 1,5,9,13,17,21 * 1-4,11-12 *")


def test_seasonal_schedule_shows_the_current_season_first() -> None:
    spec = replace(FERRY, edit=EditRule(), recommended=Recommendation(
        cron=LANDSLIDE, reason="여름에는 한 시간 안에 받는다", decided_by_owner=True))
    assert _fields(spec) == set()
    winter = cron_view(spec, LANDSLIDE, today=date(2026, 12, 23))
    assert winter["text"] == "11~4월 1시부터 4시간마다, 20분"
    assert winter["notes"] == ["5~10월 매시 20분"]
    summer = cron_view(spec, str(list(LANDSLIDE)), today=date(2027, 7, 1))
    assert summer["text"] == "5~10월 매시 20분"
    assert summer["cron"] == winter["cron"]
    raw = str(winter["cron"])
    assert cron_season(raw, datetime(2027, 7, 1)).max_gap_seconds == 3600  # type: ignore[union-attr]
    assert cron_period(raw).max_gap_seconds == 4 * 3600  # type: ignore[union-attr]
    # 달이 겹치면 계절별 주기가 아니다.
    assert describe_cron('["0 1 * * *", "0 2 * * *"]').startswith("cron")


@pytest.mark.parametrize(
    ("cadence", "cron", "note"),
    [
        (Cadence(every="6개월에 한 번", mode="retry"), "20 4 2-8 1,7 *",
         "해마다 1월·7월 2~8일 04:20, 받으면 남은 날은 건너뜀"),
        (Cadence(every="역마다 7일에 한 번", mode="check"), "0 * * * *",
         "매시 정각, 확인해 때가 된 것만 받음"),
    ],
)
def test_cadence_is_what_the_screen_shows_first(cadence: Cadence, cron: str, note: str) -> None:
    spec = replace(FERRY, cadence=cadence, edit=EditRule(),
                   recommended=Recommendation(cron=cron, reason="x", decided_by_owner=True))
    assert _fields(spec) == set()
    assert cron_view(spec, cron) == {"cron": cron, "text": cadence.every, "notes": [note]}
    assert _fields(replace(spec, cadence=replace(cadence, mode="x"))) == {"cadence"}


def test_markdown_has_no_quota_numbers() -> None:
    table = collections_markdown(CATALOG)
    assert "여객선 시간표" in table and "[설명](https://www.data.go.kr" in table
    assert "1000" not in table and "300" not in table


def test_work_job_must_exist() -> None:
    spec = replace(PURGE, work_job="purge_work", cadence=Cadence(every="달마다", mode="check"))
    catalog = replace(CATALOG, specs=(FERRY, spec))
    assert [(p.schedule, p.field) for p in check_collections(catalog)] == [("purge", "work_job")]
    assert check_collections(replace(catalog, jobs=frozenset({"purge_work"}))) == []
    # 밖에서 받지 않는 작업은 "받음"이라고 하지 않는다.
    assert cron_view(spec, "20 4 * * *")["notes"] == ["매일 04:20, 확인해 때가 되면 함"]


def test_sensor_collection_is_checked_against_the_code_location() -> None:
    def scan(**changes: object) -> SensorCollection:
        return SensorCollection(**({
            "name": "channel_scan", "sensor": "dispatch", "job": "scan_job", "label": "새 글",
            "kind": "place", "provides": "새 글의 제목", "source": "보기용 기관",
            "source_update": "대상마다 다름", "terms": TO_CONFIRM,
            "quota": Quota(daily_limit=NOT_REQUIRED),
            "apply_url": NOT_REQUIRED, "docs_url": FERRY.docs_url,
        } | changes))  # type: ignore[arg-type]

    good = replace(
        CATALOG, sensors=(scan(),),
        sensor_names=frozenset({"dispatch"}), jobs=frozenset({"scan_job"}),
        to_confirm=frozenset({("channel_scan", "terms")}),
    )
    assert check_collections(good) == []

    def fields(*sensors: SensorCollection, **changes: object) -> set[str]:
        catalog = replace(good, sensors=sensors, **changes)
        return {problem.field for problem in check_collections(catalog)}

    [spec] = good.sensors
    assert fields(replace(spec, sensor="gone")) == {"sensor"}
    assert fields(replace(spec, job="gone")) == {"job"}
    assert fields(spec, spec) == {"name"}
    assert fields(replace(spec, name=PURGE.schedule)) == {"name", "terms"}
    assert fields(replace(spec, label=" ", docs_url=None)) == {"label", "docs_url"}
    assert fields(spec, to_confirm=frozenset()) == {"terms"}
    assert "대상마다 다름 | 대상마다 다름" in collections_markdown(good)
    fixed = replace(spec, interval=timedelta(minutes=10))
    assert fields(fixed) == set() and fields(replace(spec, interval=timedelta(0))) == {"interval"}
    assert [collection_spec.span_text(timedelta(seconds=s)) for s in (30, 60, 90, 5400, 86400)] == [
        "30초", "1분", "1분 30초", "90분", "1일",
    ]
    assert "10분마다 | 10분마다" in collections_markdown(replace(good, sensors=(fixed,)))
    opened: list[str] = []
    [link] = collection_links.check_links(
        good, fetch=lambda url: opened.append(url) or 200, sleep=lambda _: None,
    )
    assert link.schedules == ("channel_scan", "ferry_timetable") and len(opened) == 1
    assert spec_payload(spec)["to_confirm"] == ["terms"]


def test_loop_collection_is_checked_like_the_others() -> None:
    beat = LoopCollection(
        name="charger_status", interval=timedelta(minutes=5), label="충전기 상태",
        kind="realtime", provides="충전기 상태", source="보기용 기관", source_update="5분",
        terms="출처 표시", quota=Quota(daily_limit=1000), apply_url=NOT_REQUIRED,
        docs_url=FERRY.docs_url,
    )

    def fields(*loops: LoopCollection) -> set[str]:
        return {p.field for p in check_collections(replace(CATALOG, loops=loops))}

    assert fields(beat) == set()
    assert fields(beat, beat) == {"name"} and fields(replace(beat, name=PURGE.schedule)) == {"name"}
    assert fields(replace(beat, interval=timedelta(0), docs_url=None)) == {"interval", "docs_url"}
    assert fields(replace(beat, terms=TO_CONFIRM)) == {"terms"}
    assert "5분마다 | 5분마다" in collections_markdown(replace(CATALOG, loops=(beat,)))


def test_loop_state_refuses_values_the_screen_cannot_show() -> None:
    at = datetime(2026, 12, 25, tzinfo=UTC)
    LoopState(enabled=True, runs=[LoopRun(started_at=at, result="skipped", note="하루 한도")])
    for wrong in (
        {"started_at": at.replace(tzinfo=None)}, {"result": "SUCCESS"}, {"seconds": -1},
        {"seconds": float("nan")}, {"note": " "}, {"note": "가" * 61}, {"note": "두\n줄"},
    ):
        with pytest.raises(ValueError):
            LoopRun(**({"started_at": at, "result": "failure"} | wrong))
    for wrong in (
        {"enabled": None}, {"calls_today": -1}, {"calls_limit": 1.5},
        {"interval": timedelta(0)}, {"interval": 300},
        {"next_run_at": at.replace(tzinfo=None)},
    ):
        with pytest.raises(ValueError):
            LoopState(**({"enabled": True} | wrong))


def test_command_line(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    target = f"{__name__}:CATALOG"
    monkeypatch.setitem(__import__("sys").modules, __name__, __import__("types").SimpleNamespace(
        CATALOG=CATALOG, BROKEN=replace(CATALOG, specs=(FERRY,)), OTHER=1,
    ))
    assert collection_spec.main([target]) == 0
    assert collection_spec.main([target, "--markdown"]) == 0
    assert "| 수집 |" in capsys.readouterr().out
    assert collection_spec.main([f"{__name__}:BROKEN"]) == 1
    assert "purge: schedule" in capsys.readouterr().err
    assert collection_spec.main([]) == 2
    with pytest.raises(SystemExit):
        collection_spec.main([f"{__name__}:OTHER"])


def _run(module: str, *args: str) -> subprocess.CompletedProcess[str]:
    """앱의 CI처럼 새 프로세스에서 `python -m`으로 실행한다."""
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-m", f"kortravelcommon.{module}", *args],
        cwd=Path(__file__).parent, capture_output=True, text=True, encoding="utf-8",
        check=False, timeout=60,
    )


def test_python_m_reads_the_catalog_an_app_made() -> None:
    good = _run("collection_spec", "test_collection_spec:CATALOG")
    assert (good.returncode, good.stderr) == (0, "")
    assert good.stdout.startswith("수집 설명 2개")
    broken = _run("collection_spec", "test_collection_spec:_broken")
    assert (broken.returncode, broken.stdout) == (1, "")
    assert "purge: schedule: 설명이 없습니다." in broken.stderr
    other = _run("collection_spec", "test_collection_spec:INTERNAL")
    assert (other.returncode, other.stderr.strip()) == (1, "대상이 CollectionCatalog가 아닙니다.")
    assert _run("collection_spec").returncode == 2


def test_python_m_link_check_reads_the_catalog_an_app_made() -> None:
    checked = _run("collection_links", "test_collection_spec:_without_links")
    assert (checked.returncode, checked.stderr) == (0, "")
    assert checked.stdout.startswith("주소 0개")
    assert _run("collection_links", "test_collection_spec:INTERNAL").returncode == 1


def test_link_check_opens_each_url_once_and_never_fails() -> None:
    opened: list[str] = []

    def fetch(url: str) -> int | None:
        opened.append(url)
        return None

    results = collection_links.check_links(CATALOG, fetch=fetch, sleep=lambda _: None)
    assert opened == [FERRY.docs_url]
    assert not results[0].ok and results[0].schedules == ("ferry_timetable",)


@pytest.mark.parametrize(
    ("cron", "text"),
    [
        ("0 4 1 JAN *", "해마다 1월 1일 04:00"),
        ("0 4 * 1-12 *", "매일 04:00"),
        ("0 4 1 */1 *", "매월 1일 04:00"), ("0 4 * JUN-AUG *", "6~8월 매일 04:00"),
        ("5 4 * * MON,thu", "매주 월·목요일 04:05"),
        ("0 * * * *", "매시 정각"),
        ("10 * * * *", "매시 10분"),
        ("*/5 * * * *", "5분마다"),
        ("1-59/5 * * * *", "5분마다, 1분부터"),
        ("30 3 * * *", "매일 03:30"),
        ("0 0,8,16 * * *", "하루 3번, 0시·8시·16시"),
        ("45 2-22/4 * * *", "2시부터 4시간마다, 45분"),
        ("10 22 * * 0", "매주 일요일 22:10"),
        ("0 4 * * 1,7", "매주 월·일요일 04:00"),
        ("25 2 7 * *", "매월 7일 02:25"),
        ("10 2 9-15 * *", "매월 9~15일 02:10"),
        ("0 3 */3 * *", "매월 1일부터 3일 간격 03:00"),
        ("20 4 2-8 1,7 *", "해마다 1월·7월 2~8일 04:20"),
        ("2,17 0,8,16 * * *", "매일 0시, 8시, 16시의 2분과 17분"),
        ("0,15 0,1,3 * * *", "매일 0시, 1시, 3시의 정각과 15분"),
        ("0,20,45 7 * * *", "매일 7시의 정각, 20분, 45분"),
        ("*/10 8-20 * * *", "매일 8~20시에 10분마다"),
        ("0,30 8,9 1 * *", "매월 1일 8시, 9시의 정각과 30분"),
        ("2-59/5,59 * * * *", "5분마다, 2분부터, 59분에 한 번 더"),
        ("0 4 * * 1-5", "매주 월·화·수·목·금요일 04:00"),
        ("20 * * 5-10 *", "5~10월 매시 20분"),
        ("0 3 * 11,12,1 *", "11~1월 매일 03:00"),
        ("0 4 */1 * *", "매일 04:00"), ("0 4 1-31 * *", "매일 04:00"),
        ("0 4 * * 0-6", "매일 04:00"), ("0 4 * * */1", "매일 04:00"),
        ("0 4 1-31 5 *", "5월 매일 04:00"),
        # 둘 다 적으면 둘 중 하나만 맞아도 도는지, 둘 다 맞아야 도는지 식마다 다르다.
        ("0 4 */1 * 1", "cron 0 4 */1 * 1"),
        ("0 4 29 2 *", "윤년의 2월 29일 04:00"), ("0 4 29 feb *", "윤년의 2월 29일 04:00"),
        ("99 4 29 2 *", "cron 99 4 29 2 *"), ("0 4 30 2 *", "cron 0 4 30 2 *"),
        ("0 3 1 * 1", "cron 0 3 1 * 1"),
        ("nope", "cron nope"),
    ],
)
def test_describe_cron(cron: str, text: str) -> None:
    assert describe_cron(cron) == text


def test_cron_fires_and_daily_runs() -> None:
    start = datetime(2026, 12, 23, 8, 45)
    assert cron_fires("45 */4 * * *", start, datetime(2026, 12, 23, 17)) == [
        start, datetime(2026, 12, 23, 12, 45), datetime(2026, 12, 23, 16, 45),
    ]
    assert cron_fires('["0 9 * * *", "0 9,10 * * *"]', start, datetime(2026, 12, 23, 12)) == [
        datetime(2026, 12, 23, 9), datetime(2026, 12, 23, 10),
    ]
    assert cron_fires("0 0 * * *", start, start) == []
    assert (max_daily_runs("*/5 * * * *"), max_daily_runs("0 3 31 4 *")) == (288, 0)
    assert max_daily_runs("0 1,2 1 * *") == 2
    for bad in ("x", "", "0 25 * * *"):
        with pytest.raises(ValueError):
            cron_fires(bad, start, start + timedelta(days=1))
    with pytest.raises(ValueError):
        cron_fires("0 0 * * *", start, start + timedelta(days=500))
