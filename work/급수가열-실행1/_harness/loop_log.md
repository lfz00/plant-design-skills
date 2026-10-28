# 루프 기록

### 브리프 — 트리거 0001
- 입력 문서 3개 · 게이트 잠금

### HMB r1 — ACCEPT
- 게이트: check 0 · same_twice 0 · integrity 0
- 레드: 공격 12개, 결함 0건, 관찰 3건


### SYSTEM r1 — ACCEPT
- 게이트: check 0 · same_twice 0 · integrity 0
- 레드: 공격 13개, 결함 1건, 관찰 2건
- R1 reject (Major): 입력 문서(설계기준서 §6 등)에 NPSH 적합성 평가나 배관 마찰 압력손실 계산에 대한 요구사항이 없으며, 규정된 배관 유속 검토(§6.3)는 정상 수행되었으므로 미정의 항목 미기재를 결함으로 볼 수 없다.


### LAYOUT r1 — ACCEPT
- 게이트: check 0 · same_twice 0 · integrity 0
- 레드: 공격 13개, 결함 1건, 관찰 2건
- R1 reject (Minor): 입력 문서 어디에도 표제란의 AI DRAFT, CHECKED/APPROVED 필드 필수 요구나 배치도 고유 도면번호 체계에 대한 규정이 없습니다.

