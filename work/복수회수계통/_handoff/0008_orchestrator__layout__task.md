---
id: 0008
from: orchestrator
to: layout
kind: task
created: 2026-10-28T11:15:13+09:00
stage: LAYOUT
round: 1
reply_to: 0007
input: input/design_basis.md 41a198ccde4683bac54187464efdaa92a64844c1d4d9d6fb5f75fdc1ec9925c5
input: input/equipment_data.md 15aba28a1ec6c17cac4e6fbf40fbb5a5a7babcc0911e3a64dafca9e5e1fc6b2c
input: input/process_description.md fbd77466662d46d7e7bf1dc8b132f873b1d53e7e1a3bf11b3629523a88d5bfe3
input: system/equipment.json c35f59c501e87edc761193f9273117abdaa33756578be519119ae119877243c4
---

SYSTEM 가 ACCEPT 되었습니다. 이 산출물로 LAYOUT 를 작성한다.

# 브리프

- 요청: input 문서로 100% 부하 복수회수 계통 설계 패키지(HMB → 계산서 → 배치도)를 만들어줘. 
검토는 공정팀, 승인은 설계 리드.
HMB 는 니가 생성하는데, 500톤/시간 의 용량이 복수기에서 회수되어서 그걸 컨덴싱 했는데 배압이 0.1 bara 로 낮음 그걸 추출해내서 펌핑해서 HRSG CPH Preheater 를 지나 LP Drum 에 보내야 함. 그 과정에서 45도의 물이 약 150도까지 상승했음. 그를 위해 HRSG Tube 에 지나면서 약 압력강하가 거의 10 bard 정도 일어나거든? 풀부하기준임. 이거 hmb 만들어내고 후속 업무 모두 진행해줘 부지 배치까지!
- 범위: 복수기 핫웰(0.1 bara, 45°C)에서 복수추출펌프(CEP)를 통해 500 t/h 복수를 추출하여 HRSG CPH(압력강하 약 10 bard)를 통과시켜 150°C 상태로 LP Drum에 공급하는 복수회수 계통 100% 부하 기본설계 패키지(HMB, 시스템 계산서, 배치도)
- 운전 케이스: 100% Normal Operation Case (500 t/h, 45°C -> 150°C)
- 검토·승인: 검토: 공정팀, 승인: 설계 리드

## 단계별 완료 기준
- HMB: IAPWS-IF97 기준 노드별 질량수지 오차 ±0.1% 이내, 에너지수지 오차 ±0.5% 이내 충족 및 hmb.json/hmb.drawio 정합성 exit 0
- SYSTEM: 500 t/h 유량 기준 복수추출펌프 양정/동력 계산, CPH 열정산 및 배관 유속 기준(3.0 m/s 이하) 충족, calc_check.py 검증 exit 0
- LAYOUT: CPH 및 CEP 기기 유지보수 이격거리(최소 1000 mm 이상) 준수 및 부지 경계 내 배치 검증, layout_check.py exit 0
