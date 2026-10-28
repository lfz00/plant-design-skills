---
id: 0006
from: orchestrator
to: layout
kind: task
created: 2026-10-28T10:55:35+09:00
stage: LAYOUT
round: 1
reply_to: 0005
input: input/design_basis.md 41a198ccde4683bac54187464efdaa92a64844c1d4d9d6fb5f75fdc1ec9925c5
input: input/equipment_data.md 15aba28a1ec6c17cac4e6fbf40fbb5a5a7babcc0911e3a64dafca9e5e1fc6b2c
input: input/process_description.md fbd77466662d46d7e7bf1dc8b132f873b1d53e7e1a3bf11b3629523a88d5bfe3
input: system/equipment.json d60068344b2f7f5aa7399e46f6cc50ab8749596872f9b945108c87432f596ea5
---

SYSTEM 가 ACCEPT 되었습니다. 이 산출물로 LAYOUT 를 작성한다.

# 브리프

- 요청: input 문서로 100% 부하 급수가열 계통 설계 패키지(HMB → 계산서 → 배치도)를 만들어줘. 검토는 공정팀, 승인은 설계 리드.
- 범위: 급수 공급(FEED)에서 보일러 입구(BLR)까지의 급수가열 계통 (기기: T-101 급수 탱크, P-101 급수 펌프, E-101 급수 가열기)
- 운전 케이스: 100% 부하
- 검토·승인: 검토: 공정팀 / 승인: 설계 리드

## 단계별 완료 기준
- HMB: IAPWS-IF97 물성 기준 노드별 질량수지 오차 ±0.1% 이내, 에너지수지 오차 ±0.5% 이내 충족 및 hmb_check.py 무결성 통과
- SYSTEM: T-101 체류시간 10분 이상, E-101 전열면적(U=1500 W/m²K, LMTD) 산정, P-101 토출배관(ID 80mm) 유속 3.0 m/s 이하 충족 및 calc_check.py 무결성 통과
- LAYOUT: 가용 부지(24000×12000 mm) 내 흐름 순서(T-101→P-101→E-101) 좌→우 배치, 기기 정비공간(사방 1000 mm) 및 E-101 튜브 인출공간(5000 mm) 간섭 없음 검증 및 layout_check.py 무결성 통과
