---
id: 0003
from: hmb
to: orchestrator
kind: review
created: 2026-10-28T10:37:23+09:00
stage: HMB
round: 1
reply_to: 0002
input: hmb/hmb.json d8cd02336eefa1aeb92890c66c6a6d097a3bd1c9fd4e29d3d726df89e6693082
input: hmb/hmb.drawio 3f59739e8d77c193be8369d3cbfd70e90aea14406161c8723deccbdb570bc323
input: hmb/check.txt 64ec73541cf703d041ede409410418ab4d8228b222c94f4bc1ad1fcc86247352
---

# HMB 완료 보고 (r1)

- 검사 결과: PASS  (FAIL 0, WARN 0, 미확인 0)
- drawio validate: score: 0 (0 through-vertex, 0 crossings, 0 overlaps)
- hmb.png 내보냄

## 미확인
- 없음

## 가정
- 운전 케이스는 100% 부하 정격 운전 1개 케이스를 기준으로 작성함 (출처: input/process_description.md §1).
- 물 및 증기 물성은 IAPWS-IF97을 적용하며 압력 단위는 절대압 bar(a) 기준임 (출처: input/design_basis.md §3.3).
- 노드별 질량수지 허용오차는 ±0.1 %, 에너지수지 허용오차는 ±0.5 %를 적용함 (출처: input/design_basis.md §3.2).
- FEED, BLR, STM, COND는 계통 경계 노드로 설정함 (출처: input/process_description.md §3).
- 비경계 노드(T-101, P-101, E-101)의 duty_kW는 입력 문서에 수치가 직접 명시되어 있지 않아 null로 두었으며 규칙 단계에서 에너지수지로 산출되도록 함.

## 질문
- STM(S5) 및 COND(S6)의 운전 온도는 입력 문서에 직접 명시되어 있지 않아 null로 설정하였으며, 5.0 bar(a) 포화조건(sat_V, sat_L)에 따라 IAPWS-IF97 포화온도로 계산 반영하는 것이 맞습니까?
- 비교 검증에 활용할 과거 정답 사례(golden) 데이터가 있습니까? (추천: 없음으로 진행 후 필요 시 추후 등록)

## 물성 채우기
```
[OK] S1: h=167.62 kJ/kg, rho=992.224 kg/m³
[OK] S2: h=167.62 kJ/kg, rho=992.224 kg/m³
[OK] S3: h=170.22 kJ/kg, rho=992.969 kg/m³
[OK] S4: h=505.02 kJ/kg, rho=943.98 kg/m³
[OK] S5: h=2748.11 kJ/kg, rho=2.668 kg/m³
[OK] S6: h=640.19 kJ/kg, rho=915.284 kg/m³
[산출] T-101: duty=0.0 kW
[산출] P-101: duty=26.0 kW
```
