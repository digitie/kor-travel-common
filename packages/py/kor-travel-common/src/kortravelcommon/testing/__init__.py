# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""앱 시험을 돕는 helper 모음. 운영 코드가 import하지 않는다.

| 모듈 | 내용 |
|---|---|
| ``prometheus`` | 경보 규칙이 고르는 지표·``le`` 리터럴이 실제 ``/metrics`` 노출에 있는지, 닫힌 라벨 child가 0으로 있는지, 운영 이미지 promtool 실행(없으면 skip) |
| ``api_callers`` | 외부에 발급한 키로 앱의 내부 경로에 들어갈 수 없는지 모든 경로에서 확인 |
| ``provider_keys`` | 외부 API 키 저장을 앱의 DB와 감사 기록으로 돌리는 계약 시험 |

이 패키지 자체는 아무것도 import하지 않는다.
"""
