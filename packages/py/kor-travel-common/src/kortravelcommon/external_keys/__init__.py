# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""외부에 발급하는 공개 API 키의 저장, 확인, 한도, 사용량.

키 값을 만들고 저장용 지문을 계산하는 함수는 ``kortravelcommon.public_api_keys``에 있다.
채택 순서와 앱별 할 일은 ``docs/runbooks/api-callers.md``에 있다.

| 모듈 | 내용 |
|---|---|
| ``external_keys.store`` | 표 선언, migration SQL, 발급·바꾸기·폐기·목록·사용량(SQLAlchemy) |
| ``external_keys.runtime`` | 요청을 확인하는 프로세스 안의 저장소, 호출 한도, 모아 쓰는 사용량 |
| ``external_keys.api`` | 관리 API의 요청·응답 모델(pydantic) |
| ``web.external_keys`` | FastAPI 의존성(extra ``web``) |
"""
