---
id: 0003
from: hmb
to: orchestrator
kind: review
created: 2026-10-28T11:10:52+09:00
stage: HMB
round: 1
reply_to: 0002
input: hmb/hmb.json 6c29f4ad3f7f0d638a4257b582e378646899595f96c323190909f93591f39eac
input: hmb/hmb.drawio ab88651910e433a37687c86705973c12d2b56f33d6ce8a0e919a5b96369446c6
input: hmb/check.txt 6fab863b8068577bf4e12e2683c675c330ec860f2077e116ada9e39b927258e2
---

# HMB 완료 보고 (r1)

- 검사 결과: PASS  (FAIL 0, WARN 0, 미확인 9)
- drawio validate: score: 0 (0 through-vertex, 0 crossings, 0 overlaps)
- hmb.png 내보냄

## 미확인
- S2.T
- S2.P
- S2.h
- S2.rho
- S3.P
- S3.h
- S3.rho
- CEP: duty_kW 미확인 → 에너지수지 계산 불가
- CPH: 에너지수지 계산 불가(h 미확인)

## 가정
- 운전 케이스는 브리프에 지정된 100% Normal Operation Case(500 t/h = 138.89 kg/s) 단일 케이스를 적용함.
- 계통 경계는 복수기 핫웰(HOTWELL) 및 저압 드럼 입구(LP_DRUM) 2개소로 설정함.
- 물성 계산 기준은 IAPWS-IF97을 적용함 (출처: input/design_basis.md §3.3).
- 수지 검사 허용오차는 노드별 질량수지 ±0.1 %, 에너지수지 ±0.5 %를 적용함 (출처: input/design_basis.md §3.2).
- 입력 문서(input/*.md)는 급수가열 계통 예시 템플릿으로 유지되어 있어, 공정 계통 구성 및 수치는 브리프의 복수회수 계통 지시사항을 최우선 기준으로 작성함.
- CEP 토출 압력 및 LP Drum 공급 압력 수치가 명시되지 않아 S2, S3의 압력(P) 및 CEP 토출온도(T)는 null로 유지하고 질문으로 등록함.
- 기기 duty(kW) 및 물성값(h, rho)은 임의 추정하지 않고 null로 두어 CoolProp 물성 계산 및 규칙 검사 단계에서 산출하도록 함.

## 질문
- CEP 정격 토출 압력 또는 LP Drum 운전 압력 설계값은 얼마입니까? (추천: LP Drum 운전 압력 약 5.0 bar(a) 및 CPH 차압 10.0 bar, 배관 마찰손실을 고려하여 CEP 토출 압력 약 16~18 bar(a) 설정 권장)
- CEP(복수추출펌프)의 정격 효율(또는 설계 토출 온도) 사양 데이터가 필요합니다. (추천: 원심형 복수펌프 정격 효율 0.78 적용 권장)
- HRSG CPH 가열원 측(배가스 유량 및 입출구 온도 등) 스트림을 HMB 범위에 포함할 것인지, 아니면 급수측 튜브 단독 열흡수 duty 모델로 유지할 것인지 확인이 필요합니다.

## 물성 채우기
```
[OK] S1: h=188.44 kJ/kg, rho=990.183 kg/m³
[미확인] S2: P 미확인
[미확인] S3: P 미확인
[미확인] CEP: duty 산출 불가(m 또는 h 미확인)
```
