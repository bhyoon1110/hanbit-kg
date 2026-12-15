# 적재 지연
1. `ops/metrics/freshness.py`의 원천별 최종 기록 시각을 본다. 예산을 넘은 원천을 특정한다.
2. 답변에는 이미 `partial`과 지연 문구가 붙는다(apply_freshness). 사용자 공지는 필요 없다.
3. 원천 담당(설비관리·생산관리·L2)에게 연락하고, 복구 후 재적재 → 회귀 테스트(`python -m queries.run`).
