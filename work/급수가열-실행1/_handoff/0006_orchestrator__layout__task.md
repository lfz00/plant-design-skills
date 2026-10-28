---
id: 0006
from: orchestrator
to: layout
kind: task
created: 2026-10-28T10:40:51+09:00
stage: LAYOUT
round: 1
reply_to: 0005
input: input/design_basis.md 41a198ccde4683bac54187464efdaa92a64844c1d4d9d6fb5f75fdc1ec9925c5
input: input/equipment_data.md 46e1c9f8015a77893aac4e714216de05232ce1b4cb58759199a2db8372f5e996
input: input/process_description.md 90ee7728de2efcfe9bff463d81c43ddc190c396d19e883afc336c09666daa39d
input: system/equipment.json 21363566cbb9f92f7f7c18935c3dd8c98826108fdb2d5767df09952f887815e6
---

SYSTEM 가 ACCEPT 되었습니다. 이 산출물로 LAYOUT 를 작성한다.

# 브리프

- 요청: input 문서로 100% 부하 급수가열 계통 설계 패키지(HMB → 계산서 → 배치도)를 만들어줘. 검토는 공정팀, 승인은 설계 리드.
- 범위: 급수 공급(FEED)부터 보일러 입구(BLR)까지의 급수가열 계통 기본설계 (주요 기기: T-101 급수 탱크, P-101 급수 펌프, E-101 급수 가열기)
- 운전 케이스: 100% 부하 (정격 운전)
- 검토·승인: 검토: 공정팀 / 승인: 설계 리드

## 단계별 완료 기준
- HMB: IAPWS-IF97 물성 기반 노드별 질량수지 오차 ±0.1% 이내, 에너지수지 오차 ±0.5% 이내 만족 및 hmb_check.py 통과
- SYSTEM: T-101 유효 체류시간 10분 이상, P-101 소요동력 산출, E-101 총괄전열계수 U=1500 W/m²K 및 향류 LMTD 전열면적 산출, 토출배관(ID 80mm) 유속 3.0 m/s 이하 검증 및 calc_check.py 통과
- LAYOUT: 가용 부지(24000×12000 mm) 내 기기 배치(T-101→P-101→E-101 흐름 순서), 기기 사방 1000 mm 정비공간 및 E-101 길이방향 5000 mm 튜브 인출공간 확보, layout_check.py 통과

## 질문
- 비교 검증에 활용할 과거 정답 사례(golden) 데이터가 있습니까? (추천: 없음으로 진행 후 필요 시 추후 등록)
