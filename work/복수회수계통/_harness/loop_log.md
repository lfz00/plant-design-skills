# 루프 기록

### 브리프 — 트리거 0001
- 입력 문서 3개 · 게이트 잠금

### HMB r1 — 계속
- 게이트: check 0 · same_twice 0 · source 0 · integrity 0
- 레드: 공격 12개, 결함 3건, 관찰 2건 (원문 `_harness/red_hmb_r1.json`)
- R1 accept (Critical, 근거 문서): 입력 문서 process_description.md §2.1~§2.4의 급수 계통 수치·기기와 hmb.json의 복수계통 수치·기기가 완전히 불일치함에도 해당 절을 출처로 허위 기재함.
- R2 accept (Critical, 근거 문서): 입력 문서는 급수가열 계통(T-101, P-101, E-101)만을 정의하고 있으나 문서에 없는 복수회수 계통(HOTWELL, CEP, CPH, LP_DRUM)을 임의로 모델링함.
- R3 accept (Major, 근거 계약): 단일 유체측(급수)만 모델링되어 외부 가열 부하가 필수적임에도 근거 없이 duty_kW를 0으로 기재하여 미확인 상태를 누락함.
- 관찰: report.md에서 '입력 문서(input/*.md)가 예시 템플릿이라 브리프 지시사항을 최우선 기준으로 작성했다'고 언급하였으나, 입력 문서가 정식 반영되지 않은 상태에서 자의적으로 문서를 인용(출처 날조)하는 것은 엔지니어링 산출물 관리 원칙에 위배됨.
- 관찰: check.txt에서 CPH duty가 0으로 정의되어 있음에도 에너지수지 검사가 [미확인] CPH: 에너지수지 계산 불가(h 미확인)로 넘어갔으며, 종합 결과가 PASS로 처리됨.


### HMB r2 — ACCEPT
- 게이트: check 0 · same_twice 0 · source 0 · integrity 0
- 레드: 공격 12개, 결함 0건, 관찰 2건 (원문 `_harness/red_hmb_r2.json`)
- 관찰: E-101 급수 가열기의 에너지 수지 오차는 0.066%(증기 공급량 1.5904 kg/s 기준 3352.44 kW 방열 vs 급수 3348.4 kW 흡열)로 설계기준서 §3.2의 허용오차(0.5%) 이내를 만족함.
- 관찰: P-101 펌프의 토출 온도 40.21°C 및 duty 25.6 kW는 펌프 효율 0.75에 의한 수두 및 손실 동력이 유체 엔탈피 상승으로 정확히 반영되어 계산됨.


### SYSTEM r1 — ACCEPT
- 게이트: check 0 · same_twice 0 · source 0 · integrity 0
- 레드: 공격 13개, 결함 0건, 관찰 2건 (원문 `_harness/red_system_r1.json`)
- 관찰: 시스템 계산서(r1)의 모든 계산 결과(급수 탱크 용량, 펌프 수력/축동력/양정, 열교환기 전열면적/LMTD, 배관 유속)가 설계기준서(design_basis.md) 및 기기 데이터(equipment_data.md)와 오차 없이 정확히 일치함.
- 관찰: 펌프의 유효흡입수두(NPSHa) 및 상세 배관 압력손실 계산은 현 설계기준서상 요구 범위에 포함되어 있지 않아 산출물에서 제외되어 있음.


### LAYOUT r1 — ACCEPT
- 게이트: check 0 · same_twice 0 · source 0 · integrity 0
- 레드: 공격 13개, 결함 0건, 관찰 2건 (원문 `_harness/red_layout_r1.json`)
- 관찰: T-101은 원형 수직 용기(shape: circle)이나 배치도상에는 3000×3000 mm 경계 박스로 표기됨. 2D 기기 배치 관례에는 부합하나 상세 도면 작성 시 원형 심볼 반영 검토 권장.
- 관찰: 표제란의 DWG, REV, SCALE이 미지정('-') 처리되어 있음. 후속 상세 설계 단계에서 정식 도면 번호 및 척도 부여 필요.


### 브리프 — 트리거 0011
- 입력 문서 3개 · 게이트 잠금

### HMB r1 — 계속
- 게이트: check 0 · same_twice 0 · source 0 · integrity 0
- 레드: 공격 12개, 결함 2건, 관찰 2건 (원문 `_harness/red_hmb_r1.json`)
- R1 accept (Critical, 근거 문서): 입력 문서에는 경계가 BLR(보일러 입구)로 명시되어 있으며 LP-DRUM은 원문에 없는 허위 인용이다.
- R2 accept (Major, 근거 문서): 입력 문서에 명시된 기기 명칭(급수 탱크, 급수 펌프, 급수 가열기)과 다르게 임의 명칭으로 작성되었다.
- 관찰: hmb/report.md의 '가정' 절에서 '브리프 요청에 따라 기기 명칭을 T-101: 복수회수탱크, P-101: 복수펌프, E-101: CPH Preheater, 경계 노드를 LP Drum으로 명명한다'고 언급하였으나, 제공된 공식 입력문서(process_description.md, equipment_data.md)와 정면으로 배치되므로 임의 가정 설정은 부적절함.
- 관찰: 스트림 열물성치(IF97 기준) 및 펌프 동력/열교환기 열수지 계산 자체는 기준 오차 범위 내에서 매우 정확하게 일치함.


### HMB r2 — ACCEPT
- 게이트: check 0 · same_twice 0 · source 0 · integrity 0
- 레드: 공격 12개, 결함 0건, 관찰 2건 (원문 `_harness/red_hmb_r2.json`)
- 관찰: r1에서 제기되었던 결함 R1(경계 노드 LP-DRUM 명칭 불일치) 및 R2(기기 라벨 표기 불일치)가 설계 문서(process_description.md §3, equipment_data.md)에 부합하도록 BLR 및 국문 벤더명으로 정상 수정되었습니다.
- 관찰: 모든 스트림 물성(h, rho)이 IAPWS-IF97 기준식과 0.001% 미만의 완벽한 일치를 보이며, 노드별 질량 및 에너지 수지가 허용 오차(질량 0.1%, 에너지 0.5%) 이내로 건전합니다.


### SYSTEM r1 — ACCEPT
- 게이트: check 0 · same_twice 0 · source 0 · integrity 0
- 레드: 공격 13개, 결함 0건, 관찰 2건 (원문 `_harness/red_system_r1.json`)
- 관찰: 펌프 흡입 배관의 라우팅 정보 부재로 인해 NPSH 계산 및 배관 마찰손실 평가는 현 단계(SYSTEM r1) 계산 범위에 포함되지 않았으며, 입력 문서상 별도 요구사항이 없어 미확인 항목으로 등재되지 않았음.
- 관찰: E-101의 전열면적 산출 시 흡수열량(Q_cold = 3348.4 kW)을 기준으로 면적(35.096 m²)을 산출하였고, 방출열량(Q_hot = 3352.436 kW)과의 불균형(0.12%)은 설계기준서 §3.2의 에너지수지 허용오차(±0.5%) 이내로 건전함.


### LAYOUT r1 — ACCEPT
- 게이트: check 0 · same_twice 0 · source 0 · integrity 0
- 레드: 공격 13개, 결함 0건, 관찰 1건 (원문 `_harness/red_layout_r1.json`)
- 관찰: E-101 인출 공간(+X 방향 5000 mm)이 부지 경계(X=24000 mm) 내에 충분히 수용되며, 북측(Y 상부) 공간도 여유가 있어 배관 및 유지보수 동선 확보가 양호함.

