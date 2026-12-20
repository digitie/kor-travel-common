# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""페이지 메타데이터를 제외한 연속 본문 지문과 순회 상한을 검사한다."""

from typing import NamedTuple


class PageProgress(NamedTuple):
    repeated: bool
    limit_exceeded: bool


def check_page_progress(
    previous: str | bytes | None,
    current: str | bytes,
    *,
    page_number: int,
    max_pages: int,
    has_next: bool,
) -> PageProgress:
    """page_number는 응답의 쪽 번호가 아니라 1부터 센 실제 요청 순서다.

    상한에서 끝나는 정상 응답은 허용한다. 다음 쪽이 필요하면 요청 전에 초과를 알린다.
    첫 지문은 previous=None으로 비교한다. 행 키 선정과 중단 정책은 호출자가 맡는다.
    """
    if any(type(n) is not int or n < 1 for n in (page_number, max_pages)):
        raise ValueError("페이지 순서와 상한은 양의 정수여야 합니다.")
    if not isinstance(has_next, bool):
        raise ValueError("다음 페이지 유무는 불리언이어야 합니다.")
    if type(current) not in (str, bytes) or not current:
        raise ValueError("비어 있지 않은 문자열 또는 바이트 지문이 필요합니다.")
    if previous is not None and (type(previous) is not type(current) or not previous):
        raise ValueError("직전 지문은 같은 형식이며 비어 있지 않아야 합니다.")
    return PageProgress(
        previous == current, page_number > max_pages or (page_number == max_pages and has_next)
    )
