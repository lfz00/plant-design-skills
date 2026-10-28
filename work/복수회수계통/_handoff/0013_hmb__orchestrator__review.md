---
id: 0013
from: hmb
to: orchestrator
kind: review
created: 2026-10-28T11:20:00+09:00
stage: HMB
round: 1
reply_to: 0012
input: hmb/hmb.json 5abef80d3975815a4cce0fba031fb0a7d910d051f518ea8975d159e984c2de94
input: hmb/hmb.drawio 036250721623a35680052eb68e043bd17ea3779c9c2d29fb8bdfabd491ff84b0
input: hmb/check.txt d0e124fb0b191554275f51ef1a2aef7d8326829d496125c450d1498093e3531b
---

# HMB 완료 보고 (r1)

- 검사 결과: PASS  (FAIL 0, WARN 0, 미확인 0)
- drawio validate: score: 0 (0 through-vertex, 0 crossings, 0 overlaps)
- hmb.png 내보냄

## 미확인
- 없음

## 가정
- 운전 케이스는 100% 부하 단일 운전 케이스를 적용한다 (input/process_description.md §1).
- 경계(Boundary)는 FEED(급수 공급), LP-DRUM(브리프의 LP Drum 반영), STM(LP 증기 공급), COND(응축수 회수)로 설정한다 (input/process_description.md §3).
- 브리프 요청에 따라 기기 명칭을 T-101: 복수회수탱크, P-101: 복수펌프, E-101: CPH Preheater, 경계 노드를 LP Drum으로 명명한다.
- 물 및 증기 물성은 IAPWS-IF97 표준을 적용하며 규칙 단계(CoolProp)를 통해 계산한다 (input/design_basis.md §3.3).
- 문서에 duty 수치가 명시되지 않은 비경계 노드의 duty_kW는 null로 두고 규칙 단계에서 에너지수지로 산출한다.

## 질문
- input/process_description.md §2.5에 LP 증기(S5)와 응축수(S6)의 압력 5.0 bar(a) 포화상태만 명시되어 있고 포화온도 값이 직접 기재되어 있지 않아 T를 null로 두었습니다. 규칙 단계(CoolProp 포화온도 계산) 적용으로 충분한지 확인 바랍니다.
- P-101(복수펌프)의 축동력(duty_kW) 명시값이 문서에 없어 null로 두었습니다. 벤더 데이터(equipment_data.md §2)의 효율 0.75 및 엔탈피 차로 역산된 값을 그대로 사용할지 확인 바랍니다.

## 물성 채우기
```
[OK] S1: h=167.62 kJ/kg, rho=992.224 kg/m³
[OK] S2: h=167.62 kJ/kg, rho=992.224 kg/m³
[OK] S3: h=170.18 kJ/kg, rho=992.973 kg/m³
[OK] S4: h=505.02 kJ/kg, rho=943.98 kg/m³
[OK] S5: h=2748.11 kJ/kg, rho=2.668 kg/m³
[OK] S6: h=640.19 kJ/kg, rho=915.284 kg/m³
[산출] T-101: duty=0.0 kW
[산출] P-101: duty=25.6 kW
```
