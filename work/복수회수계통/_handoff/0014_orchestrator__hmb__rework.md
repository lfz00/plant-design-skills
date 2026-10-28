---
id: 0014
from: orchestrator
to: hmb
kind: rework
created: 2026-10-28T11:20:52+09:00
stage: HMB
round: 2
reply_to: 0013
input: input/design_basis.md 41a198ccde4683bac54187464efdaa92a64844c1d4d9d6fb5f75fdc1ec9925c5
input: input/equipment_data.md 15aba28a1ec6c17cac4e6fbf40fbb5a5a7babcc0911e3a64dafca9e5e1fc6b2c
input: input/process_description.md fbd77466662d46d7e7bf1dc8b132f873b1d53e7e1a3bf11b3629523a88d5bfe3
---

아래 수용 결함만 고친다. 결함과 관계없는 줄은 그대로 둔다.

| ID | 심각도 | 위치 | 주장 | 증거 | 기대 결과 |
|---|---|---|---|---|---|
| R1 | Critical | hmb/hmb.json:nodes[id='LP-DRUM'] 및 streams[id='S4'].to | 입력 문서에 정의된 경계 노드 'BLR(보일러 입구)'을 'LP-DRUM(LP Drum)'으로 날조하고, 존재하지 않는 근거를 'input/process_description.md §3'으로 허위 인용함 | input/process_description.md §1: '급수 공급(FEED)에서 보일러 입구(BLR)까지의 급수가열 계통.', §2.4: '출구 급수는 보일러 입구(BLR)로 간다.', §3: 'FEED, BLR, STM, COND 는 계통 경계다.' 원문 문서 어디에도 'LP-DRUM' 또는 'LP Drum'이라는 기재가 없음. | 노드 ID를 'BLR', 라벨을 '보일러 입구'로 지정하고 S4의 to 필드를 'BLR'로 수정해야 함. |
| R2 | Major | hmb/hmb.json:nodes[id='T-101','P-101','E-101'].label | 기기 명칭(라벨)이 입력 문서와 불일치하며 타 프로젝트/임의 명칭을 사용함 | input/equipment_data.md: §1 'T-101 급수 탱크', §2 'P-101 급수 펌프', §3 'E-101 급수 가열기'. hmb.json에는 각각 '복수회수탱크', '복수펌프', 'CPH Preheater'로 기재됨. | 기기 라벨을 설계 문서와 동일하게 '급수 탱크', '급수 펌프', '급수 가열기'로 일치시켜야 함. |
