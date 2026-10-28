---
id: 0007
from: system
to: orchestrator
kind: review
created: 2026-10-28T11:14:06+09:00
stage: SYSTEM
round: 1
reply_to: 0006
input: system/calc_spec.json 02c334671440ca14ba3042cb7a7aafc31202056e92873fecc3d940d05179eed8
input: system/calc.xlsx 586c57f7303b15e6f8f0de7029bca374d02fd2caffad50910779da3f141953f7
input: system/equipment.json c35f59c501e87edc761193f9273117abdaa33756578be519119ae119877243c4
input: system/check.txt ac8811af428d51d36a27b45fcfba94ba9b32bccfc913b9ed52fd737141b48ce0
---

# 시스템 계산서 완료 보고 (r1)

- 검사 결과: PASS  (FAIL 0, WARN 0, 미확인 0)
- 엑셀 재계산: success

## 경고
- 없음

## 미확인
- 없음

## 가정
- T-101 유효 체류시간 계산을 위한 유량으로 펌프 흡입 스트림 S2를 적용함 (input/design_basis.md §4.1).
- E-101 급수 가열기는 향류 셸앤튜브형으로 LMTD를 계산함 (input/design_basis.md §5.2).
- 모든 기기의 유지보수 이격거리(clearance_mm)는 사방 1000 mm를 적용함 (input/design_basis.md §7.1).
- E-101 가열기의 튜브 인출공간(pull_space_mm)은 튜브 길이와 동일하게 5000 mm를 적용함 (input/design_basis.md §7.2).

## 질문
- 없음
