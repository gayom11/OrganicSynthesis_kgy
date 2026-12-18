# Phase 10 요약 — 전체 통합과 보고서 근거 패키지

이 문서의 모든 수치는 `results/vortioxetine_full/integrated_analysis/` 의
결과 파일에서 읽어 온 것이다. 손으로 적은 값은 없다.

Phase 10 은 새 모델을 돌리거나 새 결과를 만드는 단계가 아니다.
Phase 1~9 의 실제 결과를 하나의 검증 가능한 구조로 묶고, Solar Pro4 가
보고서를 쓸 때 쓸 근거·표·그림·구성 계획을 만든다. 보고서 본문은 쓰지 않았다.

## 1. 단계별 판정

| Phase | 기술적 구현 | 목표 달성 | 판정 출처 |
| --- | --- | --- | --- |
| 1 | GO | GO | docs/phase1_summary.md · 본문 표기 |
| 2 | not_recorded | not_recorded | 판정이 문서에 명시돼 있지 않다 |
| 3 | not_recorded | not_recorded | 판정이 문서에 명시돼 있지 않다 |
| 4 | GO | CONDITIONAL GO | phase4_summary.json · verdict |
| 5 | CONDITIONAL GO | CONDITIONAL GO | phase5_summary.json · verdict |
| 6 | GO | CONDITIONAL GO | docs/phase6_summary.md · 본문 표기 |
| 7 | GO | GO | phase7_summary.json · verdict |
| 8 | GO | GO | phase8_summary.json · verdict |
| 9 | GO | GO | phase9_summary.json · verdict + technical_implementation |

Phase 2 와 Phase 3 은 작업을 마쳤으나 GO / CONDITIONAL GO 판정을 요약
문서에 따로 적지 않았다. 없는 판정을 지어내지 않고 `not_recorded` 로 적었다.

## 2. 자료 점검

단계 9개의 요약 파일, 요약 문서, 근거 파일, 한계 문서를 확인하고 각각의
SHA-256 해시를 `integrated_results.json` 의 `data_audit` 에 남겼다.

발견한 문제: **0건**

## 3. 공통 식별자

| 식별자 | 개수 |
| --- | ---: |
| `route_id` | 359 |
| `reaction_id` | 357 |
| `molecule_id` | 13 |
| `conformer_id` | 24 |
| `representative_conformer_id` | 13 |
| `property_prediction_id` | 11 |
| `visualization_id` | 10 |
| `literature_evidence_id` | 11 |
| `literature_example_id` | 18 |

경로 식별자와 반응 식별자는 서로 다른 수다. 경로는 359개, 고유 반응은 357종이다.

## 4. 모델별 실행 현황

| 모델 | 단계 | 실행 성공 | 유효 결과 확보 | 실험 검증 |
| --- | ---: | --- | --- | --- |
| AiZynthFinder | 2 | 예 | 예 | 아니오 |
| SynthEx | 6 | 예 | 예 | 아니오 |
| ASKCOS Context Recommender | 1 | 예 | 예 | 아니오 |
| Parrot | 3 | 예 | 예 | 아니오 |
| Yield-BERT | 4 | 예 | 아니오 | 아니오 |
| DRFP | 4 | 예 | 아니오 | 아니오 |
| ReactionT5v2-yield | 4 | 예 | 아니오 | 아니오 |
| MOPAC | 7 | 예 | 예 | 아니오 |
| EPI Suite | 8 | 예 | 예 | 아니오 |
| Discovery Studio Visualizer | 9 | 예 | 예 | 아니오 |

실행 성공, 유효 결과 확보, 실험 검증은 서로 다른 것이다. 모델 10종 가운데
프로그램이 실제로 돌아간 것은 10종, 쓸 수 있는 결과를 얻은 것은 7종,
실험으로 검증된 것은 0종이다.

## 5. 핵심 반응 3건

비교한 반응과 고른 이유는 이렇다.

- **X004** — 대표 경로가 쓰는 반응
- **X009** — 다른 모델과 공통으로 나온 반응
- **X019** — 다른 모델과 공통으로 나온 반응

자료에서 골랐다: 대표 경로가 쓰는 반응, 다른 모델과 공통인 반응, 문헌 근거가 있는 반응 순.

| 항목 | X004 | X009 | X019 |
| --- | --- | --- | --- |
| 합성 전략 | C-S 결합 형성 | C-N 결합 형성 | 고리 형성 (C-N 2개) |
| AiZynthFinder 경로 | R004 (이 반응을 쓰는 경로 1개) | R008 (이 반응을 쓰는 경로 16개) | R017 (이 반응을 쓰는 경로 16개) |
| 대표 경로 여부 | 대표 | 문헌 검증 대상 아님 | 대안 |
| ASKCOS 조건 | not_run_for_this_reaction (모델 자체는 Phase 1 에서 실행 성공) | real_inference, 후보 3개, 1위: Cc1ccccc1, [Pd], c1ccc(P(c2ccccc2)c2ccc3ccccc3c2c2c(P(c3ccccc3)c3ccccc3)ccc3ccccc32 | not_run_for_this_reaction (모델 자체는 Phase 1 에서 실행 성공) |
| Parrot 조건 | predicted, 후보 15개, 1위: 용매 CN1CCCC1=O, 시약 Cl (score -1.7756) | reused, 후보 15개, 1위: 용매 O (score -2.2461) | predicted, 후보 15개, 1위: 용매 Clc1ccccc1, 시약 Cl (score -0.6831) |
| AI 수율 원시 출력 | 원시 출력 no_reagent=63.91251; phase3_top1=64.256294 / 적용 범위 판정 not_applicable | 원시 출력 no_reagent=73.918221; phase3_top1=73.918221 / 적용 범위 판정 not_applicable | 원시 출력 no_reagent=59.859581; phase3_top1=60.401917 / 적용 범위 판정 uncertain |
| 채택 AI 수율 | null (채택된 수율 없음) | null (채택된 수율 없음) | null (채택된 수율 없음) |
| 문헌 일치 수준 | C | not_available | A |
| 문헌 실험 수율 | not_available | not_available | 50.0% (isolated, 분리 형태 4-chlorobenzoate salt, 기준 4-클로로벤조산염 기준, US9920021B2) |
| SynthEx 전략 | 전략 1: Palladium- or copper-catalyzed C-S cross-coupling between 2,4-dimethylbenzenethiol and 1-( | 전략 2: Palladium-catalyzed Buchwald-Hartwig amination between piperazine and (2-bromophenyl)(2,4- | 전략 3: Piperazine ring construction via double nucleophilic displacement of bis(2-chloroethyl)ami |
| SynthEx 실제 경로 | AiZynthFinder 경로 1개에서 사용 | AiZynthFinder 경로 16개에서 사용 | AiZynthFinder 경로 16개에서 사용 |
| 형식 반응 엔탈피 | -4.979 kcal/mol | -2.810 kcal/mol | 2.180 kcal/mol |
| 주요 원자 전하 | M02 S6 -0.144 e; M01 C2 -0.049 e | M05 C12 -0.030 e; M04 N3 -0.508 e | M07 C2 -0.183 e; M06 N13 -0.621 e |
| BP/MP (반응물) | M01 BP 313.2 / MP 106.1 C; M02 BP 216.2 / MP 3.6 C | M04 BP 163.8 / MP 7.3 C; M05 BP 357.8 / MP 116.5 C | M06 BP 369.7 / MP 122.3 C; M07 BP 190.2 / MP -14.2 C |
| BP/MP (생성물) | M03 BP 425.9 / MP 174.6 C | M03 BP 425.9 / MP 174.6 C | M03 BP 425.9 / MP 174.6 C |
| 3D 접근성 (반응물) | M01 C2 4A내 6개; M02 S6 4A내 3개 | M04 N3 4A내 3개; M05 C12 4A내 6개 | M06 N13 4A내 5개; M07 C2 4A내 2개 |
| 주요 한계 | 실험으로 확인하지 않았다. 채택된 AI 수율이 없다. | 실험으로 확인하지 않았다. 채택된 AI 수율이 없다. | 실험으로 확인하지 않았다. 채택된 AI 수율이 없다. |

빈 항목은 `not_available` / `not_run` / `not_applicable` 로 두었다.
다른 반응의 값으로 채우지 않았다.

## 6. 근거 종류

| 근거 종류 | 건수 |
| --- | ---: |
| `ai_retrosynthesis_prediction` | 39 |
| `ai_condition_prediction` | 8 |
| `raw_ai_yield_output` | 12 |
| `validated_ai_yield_prediction` | 0 |
| `literature_reported_experimental_result` | 8 |
| `semiempirical_quantum_chemistry_calculation` | 85 |
| `estimated_physicochemical_property` | 55 |
| `structural_visualization` | 26 |
| `qualitative_interpretation` | 6 |
| **합계** | **239** |

`validated_ai_yield_prediction` 이 0 건인 것은 작업이 덜 끝나서가 아니라
Phase 4 에서 채택 기준을 통과한 수율이 하나도 없었기 때문이다.
AI 예측 수율과 문헌 실험 수율을 하나의 수치 종류로 합치지 않았다.

## 7. 보고서용 그림과 표

그림 9개 가운데 새로 만든 것은 1개(F1)이고 나머지 7개는 기존 단계의 그림을
그대로 쓴다. 이미 쓸 만한 그림을 다시 만들지 않았다.

| 그림 | 제목 | 실제 도구 | 재사용 |
| --- | --- | --- | --- |
| F1 | 전체 파이프라인과 모델별 실행 결과 | matplotlib (작도). 내용은 Phase 1~9 실행 기록. | 아니오 (새로 생성) |
| F2 | 대표 경로와 비교 경로의 2D 구조 | RDKit | 예 |
| F3 | AiZynthFinder 경로 분석 — 길이, 전략, 반응 분류 | AiZynthFinder 출력 + matplotlib | 예 |
| F4 | 조건 예측 검토와 수율 모델 적용 범위 판정 | Parrot 출력 + ReactionT5v2-yield 출력 + matplotlib | 예 |
| F5 | AI 예측과 문헌 실험 결과의 비교 | 문헌 조사 결과 + RDKit 구조 비교 + matplotlib | 예 |
| F6 | MOPAC PM7 전자 구조 — 궤도 에너지와 반응 부위 전하 | MOPAC 23.2.6 (PM7) + matplotlib | 예 |
| F7 | EPI Suite 추정 물성 — 끓는점과 녹는점 | US EPA EPI Suite v4.11 (MPBPWIN) + matplotlib | 예 |
| F8 | 반응 부위의 3D 입체 환경 | BIOVIA Discovery Studio Visualizer (수치 계산) + matplotlib (작도) | 예 |
| F9 | Discovery Studio 로 본 3D 구조 | BIOVIA Discovery Studio Visualizer 2025 Client v25.1.0 (화면 캡처) + matplotlib (배치) | 아니오 (새로 생성) |

뺀 그림:
- **P9-F3-labels** 반응 자리 원자 이름표를 붙인 3D 화면 이미지 — 3D 구조 이미지는 F9 로 확보했으나 원자 이름표는 붙이지 않았다. 이름표 없는 그림을 이름표가 있는 것처럼 쓰지 않는다. 반응 자리 수치는 표 T5 에 있다.

| 표 | 제목 | 행 수 |
| --- | --- | ---: |
| T1 | 모델별 실행 현황 | 10 |
| T2 | 핵심 반응 세 건의 통합 비교 | 3 |
| T3 | 분자별 계산·추정 물성 | 13 |
| T4 | 문헌·특허 근거 목록 | 11 |
| T5 | 반응 부위 접근성 | 12 |

## 8. 보고서 구성 계획

목표 20쪽, 계획 19쪽. 본문은 Solar Pro4 가 쓴다.

| 순서 | 절 | 쪽 | 그림·표 |
| ---: | --- | ---: | --- |
| 1 | 표지 및 요약 | 1 | - |
| 2 | 연구 목적과 범위 | 1 | - |
| 3 | 모델과 방법 | 2 | T1, F1 |
| 4 | 역합성 경로 예측 | 3 | F2, F3 |
| 5 | 반응 조건 예측 | 2 | F4 |
| 6 | 수율 예측 시도와 결과 | 2 | F4 |
| 7 | 문헌 검증과 모델 간 비교 | 2 | F5 |
| 8 | 양자화학·물성·3D 구조 분석 | 3 | F6, F7, F8, F9 |
| 9 | 통합 논의 | 1 | T2, T3 |
| 10 | Skill 재현성 | 1 | - |
| 11 | 한계와 참고문헌 | 1 | T4 |

## 9. 보고서가 인용할 핵심 수치

`report_evidence.json` 에 26건을 담았고, 값을 찾지 못한 항목은 0건이다.
각 항목은 원본 파일과 그 안의 위치를 함께 적어 두었다.

## 10. 남은 한계와 미해결 항목

한계 9건을 중복 없이 모았다.

| ID | 주제 | 관련 단계 |
| --- | --- | --- |
| L1 | 역합성 경로 | 2, 6 |
| L2 | 조건 예측 모델 | 3 |
| L3 | 수율 예측 | 4 |
| L4 | 문헌 일치 | 5 |
| L5 | 모델 간 비교 | 6 |
| L6 | 양자화학 계산 | 7 |
| L7 | 물성 추정 | 8 |
| L8 | 3D 구조 분석 | 9 |
| L9 | 실험 검증의 부재 | 1, 2, 3, 4, 5, 6, 7, 8, 9 |

미해결 항목 6건 가운데 보고서 작성을 막는 것은 0건이다.

| ID | 주제 | 상태 | 보고서를 막는가 |
| --- | --- | --- | --- |
| U1 | Discovery Studio 3D 화면 이미지 | `resolved` | 아니오 |
| U2 | SynthEx 전체 경로 검증 | `blocked_by_external_service` | 아니오 |
| U3 | ASKCOS 조건 예측의 적용 범위 | `partial_coverage` | 아니오 |
| U4 | 유효한 AI 수율 예측값 | `negative_result` | 아니오 |
| U5 | 원문 접근 실패 문헌 2건 | `access_failed` | 아니오 |
| U6 | Phase 2·3 의 명시적 판정 미기재 | `documentation_gap` | 아니오 |

## 11. 기존 결과 보존

- Phase 2 의 경로 순위: 바꾸지 않음
- Phase 4 의 수율 적용 범위 판정: 바꾸지 않음
- Phase 5 의 문헌 일치 등급: 바꾸지 않음
- `accepted_yield_percent`: null 로 유지

MOPAC 이나 물성 결과를 기존 다기준 평가에 새 점수로 더해 순위를 다시 매기지
않았다. Phase 8 과 Phase 9 의 원본 파일도 바꾸지 않았다.

