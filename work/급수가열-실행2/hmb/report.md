# HMB 완료 보고 (r1)

- 검사 결과: PASS  (FAIL 0, WARN 0, 미확인 0)
- drawio validate: score: 0 (0 through-vertex, 0 crossings, 0 overlaps)
- hmb.png 내보냄

## 미확인
- 없음

## 가정
- 운전 케이스는 100% 부하 단일 케이스 기준임 (input/process_description.md §1).
- 경계 스트림은 FEED, BLR, STM, COND 4개소임 (input/process_description.md §3).
- T-101 급수 탱크는 대기압 단열 탱크로 입출구 물성 변화 및 외부 열교환이 없음 (duty_kW = 0) (input/process_description.md §2.2).
- E-101 급수 가열기는 외부 방열 손실이 없는 총괄 단열 열교환기로 취급함 (duty_kW = 0) (SKILL.md §3).
- P-101 펌프의 duty_kW는 문서에 직접 수치로 주어지지 않아 null로 두고 규칙 단계(CoolProp 엔탈피 수지)에서 자동 산출함 (input/equipment_data.md §2, input/process_description.md §2.3).
- S5(STM) 및 S6(COND) 스트림 온도는 5.0 bar(a) 포화조건으로 명시되어 있어 T는 null로 두고 규칙 단계(CoolProp IF97 포화온도)에서 산출함 (input/process_description.md §2.5, input/design_basis.md §3.3).

## 질문
- 없음

## 물성 채우기
```
[OK] S1: h=167.62 kJ/kg, rho=992.224 kg/m³
[OK] S2: h=167.62 kJ/kg, rho=992.224 kg/m³
[OK] S3: h=170.18 kJ/kg, rho=992.973 kg/m³
[OK] S4: h=505.02 kJ/kg, rho=943.98 kg/m³
[OK] S5: h=2748.11 kJ/kg, rho=2.668 kg/m³
[OK] S6: h=640.19 kJ/kg, rho=915.284 kg/m³
[산출] P-101: duty=25.6 kW
```
