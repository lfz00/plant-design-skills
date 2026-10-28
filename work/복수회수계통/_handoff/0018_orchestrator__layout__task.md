---
id: 0018
from: orchestrator
to: layout
kind: task
created: 2026-10-28T11:24:31+09:00
stage: LAYOUT
round: 1
reply_to: 0017
input: input/design_basis.md 41a198ccde4683bac54187464efdaa92a64844c1d4d9d6fb5f75fdc1ec9925c5
input: input/equipment_data.md 15aba28a1ec6c17cac4e6fbf40fbb5a5a7babcc0911e3a64dafca9e5e1fc6b2c
input: input/process_description.md fbd77466662d46d7e7bf1dc8b132f873b1d53e7e1a3bf11b3629523a88d5bfe3
input: system/equipment.json 7e1abf6e5683c5fb73089f873f6185bc271e3087084d4cd542147f2d0080bc53
---

SYSTEM 가 ACCEPT 되었습니다. 이 산출물로 LAYOUT 를 작성한다.

# 브리프

- 요청: 레이아웃이라든지 각종 설비 이름이 안바뀌었네, 복수회수탱크 그리고 복수펌프 그리고 CPH Preheater 그리고 LP Drum 이런거 반영해줘!
- 범위: 기존 급수가열 계통 기기 명칭을 사용자 요청(복수회수탱크, 복수펌프, CPH Preheater, LP Drum)에 맞추어 반영한 기본설계 3단계(HMB, 시스템 계산서, Layout)
- 운전 케이스: 100% 부하 운전 케이스
- 검토·승인: 미확인

## 단계별 완료 기준
- HMB: 질량수지 ±0.1%, 에너지수지 ±0.5% 허용오차 이내 및 IAPWS-IF97 기반 물성 일치 (hmb_check.py 통과)
- SYSTEM: 용기 체류시간(10분 이상), 가열기 전열면적(U=1500 W/m²K, 향류 LMTD), 배관 유속(3.0 m/s 이하) 만족 (calc_check.py 통과)
- LAYOUT: 정비공간 1000 mm, 튜브 인출공간 5000 mm 확보 및 부지(24m x 12m) 내 공정 순서 배치 준수 (layout_check.py 통과)
