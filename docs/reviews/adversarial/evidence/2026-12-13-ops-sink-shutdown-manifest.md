# 운영 기록 큐 종료 독립 리뷰 기준선

- 기준선 `417715142e0cabbabb6b2a795bc44c00667ce1e2`
- 검토 커밋 `f9d0c3d36a769cc876f8521aa4b6f1d4ddf3202c`
- 요청은 Map·PinVi P1 이관에서 재현된 공용 큐의 종료 지연 수정이다.
- 범위는 `QueueCallSink.stop`의 종료 시간·손실 계수·취소 전파, 회귀 시험과 관련 문서다. Python 릴리스·UI·소비자 핀은 이번 변경 범위 밖이다.
- 두 검토자는 커밋 객체를 기준으로 검토한다. A는 비동기 종료와 장애 전파, B는 소비자 계약과 취소·손실 결과를 독립 검토한다.

작업자 유무 각각에서 DB writer가 멈추면 기존 코드는 외부 1초 제한에 걸렸다. 수정 후에는 하나의 종료 시간 예산에 작업자 대기와 마지막 저장을 포함한다. 외부 취소는 호출자에게 전파하고, 제한 시간에 저장하지 못한 기록은 `dropped`로 센다.

```bash
cd packages/py/kor-travel-common
uv run --no-sync pytest -q tests/ops/test_ops_calllog.py
```
