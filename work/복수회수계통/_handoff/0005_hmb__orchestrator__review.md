---
id: 0005
from: hmb
to: orchestrator
kind: review
created: 2026-10-28T11:12:58+09:00
stage: HMB
round: 2
reply_to: 0004
input: hmb/hmb.json 48ae98076746274419fcc6cfb38fc0847664924cee421787dbe0dff81b3ede58
input: hmb/hmb.drawio 295a9b2889b0838747f8064cf69f2161e260451817bb3313cdf8b06f0b5d4496
input: hmb/check.txt d0e124fb0b191554275f51ef1a2aef7d8326829d496125c450d1498093e3531b
---

# HMB 완료 보고 (r2)

- 검사 결과: PASS  (FAIL 0, WARN 0, 미확인 0)
- drawio validate: score: 0 (0 through-vertex, 0 crossings, 0 overlaps)
- hmb.png 내보냄

## 미확인
- 없음

## 가정
- 계통 범위는 input/process_description.md §1 및 §3에 따라 FEED, BLR, STM, COND를 경계 노드로 하는 급수가열 계통(T-101, P-101, E-101)으로 모델링함.
- 급수 탱크 T-101 및 급수 펌프 P-101은 유체 통과 시 질량 손실이 없는 정상상태 운전으로 가정하여 유량을 10.0 kg/s로 유지함.
- 급수 가열기 E-101은 외부와의 열손실이 없는 밀폐형 열교환기(내부 교환 duty_kW = 0)로 모델링함.
- S5(LP 증기) 및 S6(응축수)의 온도는 5.0 bar(a) 포화상태 기준으로 규칙 단계(CoolProp IF97)에서 산출하도록 null로 설정함.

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
[산출] T-101: duty=0.0 kW
[산출] P-101: duty=25.6 kW
```
