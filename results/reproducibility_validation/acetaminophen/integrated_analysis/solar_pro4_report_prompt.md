# 보고서 작성 지시

당신은 이 보고서의 **본문을 쓰는 사람**이다. 아래 자료는 이미 수행한
분석의 결과다. 새로 분석하거나 값을 만들어 내지 않는다.

## 1. 대상

- 물질: **아세트아미노펜**
- SMILES: `CC(=O)NC1=CC=C(C=C1)O`
- 분자식: `C8H9NO2`
- 분자량: `151.16`
- InChIKey: `RZVAJINKPMORJF-UHFFFAOYSA-N`
- 염 형태: `single_component`

## 2. 분량과 언어

- 한국어로 쓴다.
- **20쪽을 넘기지 않는다.** 계획된 분량은 19쪽이다.
- 목표 범위는 **17~19쪽**이다. 뒤에 하네스 비교 결과를 넣을 자리를 남겨 둔다.
- 글자 크기나 여백을 줄여 분량을 맞추지 않는다. 내용을 줄인다.
- 쪽수는 변환한 뒤에 센다. 분량이 넘치면 중복 설명부터 줄인다.

## 3. 구성

| 순서 | 절 | 쪽 | 그림·표 |
|---:|---|---:|---|
| 1 | 표지 및 요약 | 1 | — |
| 2 | 연구 목적과 범위 | 1 | — |
| 3 | 모델과 방법 | 2 | T1, F1 |
| 4 | 역합성 경로 예측 | 3 | F2, F3 |
| 5 | 반응 조건 예측 | 2 | F4 |
| 6 | 수율 예측 시도와 결과 | 2 | F4 |
| 7 | 문헌 검증과 모델 간 비교 | 2 | F5 |
| 8 | MOPAC 양자화학 분석 | 1 | F6 |
| 9 | EPI Suite 물성 분석 | 1 | F7 |
| 10 | Discovery Studio 구조 및 접근성 분석 | 1 | F8, F9 |
| 11 | 종합 논의 및 결론 | 1 | T2, T3 |
| 12 | Skill 및 연구 재현성 | 1 | — |
| 13 | 참고문헌 | 1 | T4 |

절마다 지켜야 할 것:

**1. 표지 및 요약**
- 대상 물질, 수행한 분석, 전체 판정을 한 쪽에 담는다.
- '최적 경로를 찾았다'로 쓰지 않는다. AI 예측 경로다.

**2. 연구 목적과 범위**
- 무엇을 했고 무엇을 하지 않았는지 먼저 적는다.
- 실험 수행은 이 과제의 범위가 아니다.

**3. 모델과 방법**
- 모델 10종의 공식 출처와 버전을 적는다.
- 실행 성공과 유효 결과 확보를 구분해 쓴다.

**4. 역합성 경로 예측**
- 경로 359개, 고유 반응 357개, 전략군 59개.
- 359개 경로와 357개 반응을 전부 나열하지 않는다.
- 대표 경로는 R004, 단일 단계 X004.

**5. 반응 조건 예측**
- Parrot 조건 357/357, 후보 5,355개, 서로 다른 조합 1,432개.
- 모순 없음 73건, 검토 필요 284건, 문헌 확인 0건.
- AI 제안 조건이며 실험 조건이 아니다.

**6. 수율 예측 시도와 결과**
- 모델 호출 5,910회, 대상 714행, 채택된 수율 0건.
- 원시 출력을 수율로 쓰지 않는다.
- 기술적 구현은 GO, 유효한 수율 예측 목표 달성은 CONDITIONAL GO.

**7. 문헌 검증과 모델 간 비교**
- 출처 11건, 식별자 11/11 실존 확인, 날조 0건.
- Level A 정확 일치는 X019 한 건.
- SynthEx 전략 3건이 AiZynthFinder 반응에 모두 대응했다.
- SynthEx 는 API 503 오류로 일부만 실행했다.

**8. MOPAC 양자화학 분석**
- MOPAC PM7: 분자 13종, 입체구조 24개, 24/24 수렴.
- 분자 13종과 입체구조 24개를 전부 나열하지 않는다. 핵심 결과만 고르고 전체는 저장소에서 보게 한다.
- HOMO-LUMO gap 을 활성화 에너지로 쓰지 않는다.
- 기체상 단일 구조 계산이다. 용매 효과를 넣지 않았다.
- 궤도 공간 분포 그림은 만들지 않았다. 원자 전하 색칠과 isosurface 는 다른 것이다.

**9. EPI Suite 물성 분석**
- EPI Suite: 분자 11종, BP/MP 포함 4개 모듈 성공.
- 추정값이며 실험 측정값이 아니다.
- 유리 염기 기준이다. 염 형태의 실험값과 직접 비교하지 않는다.
- log Kow 와 log D 를 섞어 쓰지 않는다.
- 추정 끓는점을 실제 증류 온도로 읽지 않는다.

**10. Discovery Studio 구조 및 접근성 분석**
- 구조 7종 검증 통과, MOPAC 좌표와 최대 차이 0.00 Å.
- 반응 부위 12곳을 분석했다.
- F9 의 3D 화면 이미지는 사용자가 직접 캡처한 것이다. SaveImage 자동 저장은 실패했고 원인은 밝히지 못했다.
- 프로그램이 계산한 값과 그 뒤 산술로 얻은 값의 출처를 구분한다.
- 접근성이 좋다고 수율이 높다고 쓰지 않는다. 정성 비교다.

**11. 종합 논의 및 결론**
- 핵심 반응 세 건을 같은 항목으로 비교한다 — X004 는 AI 대표 경로, X009 는 모델 간 비교가 되는 반응, X019 는 문헌 근거가 있는 반응.
- 세 반응의 강점을 각각 다르게 해석한다.
- 새 종합 점수를 만들어 기존 경로 순위를 바꾸지 않는다.
- 양자화학·물성·접근성 분석으로 실험 수율이 확정되지 않는다는 점을 명시한다.
- 반응 메커니즘을 증명했다고 쓰지 않는다.
- 연구 한계를 이 절 안에서 함께 정리한다. 숨기지도 부풀리지도 않는다.
- 유효한 AI 수율 0건은 기록된 연구 한계다. 미완의 작업이 아니다.

**12. Skill 및 연구 재현성**
- Skill 입력과 실행 순서, 재실행 방법을 적는다.
- 새 물질은 입력 검증까지 확인했고 전체 실행은 아직 하지 않았다.
- 하네스 비교는 아직 수행하지 않았다. 했다고 쓰지 않는다.
- GUI 프로그램의 이미지 재현 한계를 함께 적는다.

**13. 참고문헌**
- 실제 확인한 출처 11건만 적는다. 없는 문헌을 만들지 않는다.
- 모델과 프로그램의 공식 저장소 주소를 빠뜨리지 않는다.
- 원문을 확인하지 못한 2건은 그 사실을 적는다.

## 4. 쓸 수 있는 수치

아래 26개 항목만 본문의 수치로 쓴다. **여기 없는 숫자를 쓰지 않는다.**
각 항목의 해석 한계를 함께 지킨다.

### P10-E01 — 분석 대상이 된 고유 합성 경로 수

- 값: **50 개**
- 출처: `results/reproducibility_validation/acetaminophen/route_analysis/phase2_summary.json` → `route_counts.unique_route_count`
- 이렇게 읽는다: 중복을 뺀, Phase 2 가 분석한 경로의 수
- 이렇게 읽지 않는다: 실제로 합성에 성공한 경로의 수
- 한계: AI 역합성 예측이며 실험으로 확인하지 않았다.
- 한계: 탐색 중 만들어진 전체 경로 수와 다른 값이다.

### P10-E02 — MCTS 탐색 중 만들어진 전체 경로 수

- 값: **221 개**
- 출처: `results/reproducibility_validation/acetaminophen/route_analysis/phase2_summary.json` → `route_counts.mcts_routes_explored`
- 이렇게 읽는다: 탐색 트리에서 생성된 경로의 총수
- 이렇게 읽지 않는다: 보고서가 분석한 경로의 수 (그 값은 따로 있다)
- 한계: 탐색 과정의 숫자다. 분석 대상 경로 수와 섞어 쓰지 않는다.

### P10-E03 — 중복을 뺀 고유 반응 수

- 값: **71 종**
- 출처: `results/reproducibility_validation/acetaminophen/route_analysis/phase2_summary.json` → `unique_reaction_count`
- 이렇게 읽는다: 서로 다른 반응의 가짓수
- 이렇게 읽지 않는다: 경로의 수 (그 값은 따로 있다)
- 한계: 경로 수와 반응 수는 다른 값이다.

### P10-E04 — 합성 전략군 수

- 값: **16 군**
- 출처: `results/reproducibility_validation/acetaminophen/route_analysis/phase2_summary.json` → `strategy_cluster_count`
- 한계: 군집은 구조 서명 기준이며 화학자의 전략 분류와 다를 수 있다.

### P10-E05 — Parrot 조건 후보 총수

- 값: **1065 건**
- 출처: `results/reproducibility_validation/acetaminophen/condition_prediction/phase3_summary.json` → `conditions.total_condition_candidates`
- 이렇게 읽는다: 모델이 내놓은 조건 조합 후보의 총 개수
- 이렇게 읽지 않는다: 검증된 반응 조건의 수
- 한계: AI 제안 조건이며 실험 조건이 아니다.

### P10-E06 — 서로 다른 조건 조합 수

- 값: **395 건**
- 출처: `results/reproducibility_validation/acetaminophen/condition_prediction/phase3_summary.json` → `conditions.distinct_combinations`
- 한계: 중복을 뺀 조합 수다.

### P10-E07 — 모순이 발견되지 않은 조건 수

- 값: **7 건**
- 출처: `results/reproducibility_validation/acetaminophen/condition_prediction/phase3_summary.json` → `plausibility.verdict_counts.not_contradicted`
- 이렇게 읽는다: 규칙 검토에서 모순이 드러나지 않은 조건의 수
- 이렇게 읽지 않는다: 타당하다고 확인된 조건의 수
- 한계: 규칙 기반 검토 결과다.

### P10-E08 — 검토가 더 필요한 조건 수

- 값: **64 건**
- 출처: `results/reproducibility_validation/acetaminophen/condition_prediction/phase3_summary.json` → `plausibility.verdict_counts.requires_review`

### P10-E09 — 문헌으로 확인한 조건 수

- 값: **0 건**
- 출처: `results/reproducibility_validation/acetaminophen/condition_prediction/phase3_summary.json` → `plausibility.literature_verified_count`
- 한계: 0 건이다. 조건은 어느 것도 문헌으로 확인되지 않았다.

### P10-E10 — 수율 모델 호출 횟수

- 값: **3303 회**
- 출처: `results/reproducibility_validation/acetaminophen/yield_prediction/phase4_summary.json` → `total_model_calls`
- 한계: 호출 횟수는 유효한 결과의 수가 아니다.

### P10-E11 — 수율 예측 대상 행 수

- 값: **142 행**
- 출처: `results/reproducibility_validation/acetaminophen/yield_prediction/phase4_summary.json` → `prediction_rows`

### P10-E12 — 채택된 AI 수율 예측값 수

- 값: **0 건**
- 출처: `results/reproducibility_validation/acetaminophen/yield_prediction/phase4_summary.json` → `accepted_yield_count`
- 이렇게 읽는다: 검증을 통과해 쓸 수 있다고 판단한 수율 예측값의 수
- 이렇게 읽지 않는다: 모델이 내놓은 숫자의 수 (그것은 원시 출력이다)
- 한계: 0 건이다. 714행 전부 accepted_yield_percent 가 null 이다.
- 한계: 모델의 원시 출력은 있으나 적용 범위 판정을 통과하지 못했다.

### P10-E13 — 조사한 문헌·특허 수

- 값: **None 건**
- 출처: `results/reproducibility_validation/acetaminophen/literature_validation/phase5_summary.json` → `sources_investigated`

### P10-E14 — 실존을 확인한 식별자 수

- 값: **None 건**
- 출처: `results/reproducibility_validation/acetaminophen/literature_validation/phase5_summary.json` → `identifiers_verified_existing`
- 한계: 식별자의 실존 확인이며 내용의 재현 확인이 아니다.

### P10-E15 — 날조된 식별자 수

- 값: **None 건**
- 출처: `results/reproducibility_validation/acetaminophen/literature_validation/phase5_summary.json` → `fabricated_identifiers`
- 한계: 0 건이다.

### P10-E16 — 독립 특허 패밀리 수

- 값: **None 건**
- 출처: `results/reproducibility_validation/acetaminophen/literature_validation/phase5_summary.json` → `independent_patent_families`

### P10-E17 — 문헌 예시 수

- 값: **None 건**
- 출처: `results/reproducibility_validation/acetaminophen/literature_validation/phase5_summary.json` → `literature_examples`

### P10-E18 — Level A 정확 구조 일치 반응

- 값: **없음 반응 ID**
- 출처: `results/reproducibility_validation/acetaminophen/literature_validation/analysis/reaction_literature_match.json` → `per_reaction[].best_structural_match_level`
- 한계: 대표 경로 X004 는 Level A 일치 사례를 찾지 못했다.
- 한계: 이 과제에서 실험으로 재현하지 않았다.

### P10-E19 — SynthEx 가 제시한 전략 수

- 값: **0 건**
- 출처: `results/reproducibility_validation/acetaminophen/synthex_comparison/analysis/strategy_to_reaction_mapping.json` → `strategies`
- 이렇게 읽는다: SynthEx 가 글로 설명한 합성 전략의 가짓수
- 이렇게 읽지 않는다: SynthEx 가 만들어 낸 완전한 경로의 수
- 한계: 전략 수는 경로 수가 아니다.
- 한계: 제공자 쪽 503 오류로 전체 경로 검증까지 가지 못했다.

### P10-E20 — MOPAC 계산 성공 수

- 값: **None/7 건**
- 출처: `results/reproducibility_validation/acetaminophen/quantum_chemistry/phase7_summary.json` → `calculations`
- 한계: PM7 반준경험적 계산이다.
- 한계: 전이 상태와 활성화 에너지를 계산하지 않았다.

### P10-E21 — EPI Suite 물성 분석 분자 수

- 값: **7 종**
- 출처: `results/reproducibility_validation/acetaminophen/physicochemical_properties/phase8_summary.json` → `scope.molecules_analyzed`
- 한계: 추정값이며 측정값이 아니다.

### P10-E22 — N-(2-bromo-4-hydroxyphenyl)acetamide 추정 끓는점

- 값: **371.48 °C**
- 출처: `results/reproducibility_validation/acetaminophen/physicochemical_properties/property_registry.json` → `molecules[M07].bp_estimated_c`
- 한계: 760 mmHg 기준 추정값이다.
- 한계: 열분해하는 물질의 추정 끓는점을 실제 증류 온도로 읽지 않는다.
- 한계: 유리 염기 기준이며 염 형태가 아니다.

### P10-E23 — N-(2-bromo-4-hydroxyphenyl)acetamide 추정 녹는점

- 값: **148.78 °C**
- 출처: `results/reproducibility_validation/acetaminophen/physicochemical_properties/property_registry.json` → `molecules[M07].mp_estimated_c`
- 한계: 추정 방법 간 차이가 크다. 방법별 값을 함께 본다.
- 한계: 유리 염기 기준이며 염 형태의 실험 녹는점과 직접 비교하지 않는다.

### P10-E24 — Discovery Studio 구조 검증 통과

- 값: **3/3 건**
- 출처: `results/reproducibility_validation/acetaminophen/structure_visualization/phase9_summary.json` → `structure_validation`
- 한계: 좌표·원자 수·결합을 MOPAC 원본과 대조한 결과다.
- 한계: 구조를 불러 검증한 결과이며 화면 이미지와는 다른 항목이다.

### P10-E25 — 반응 부위 접근성 분석 행 수

- 값: **4 행**
- 출처: `results/reproducibility_validation/acetaminophen/structure_visualization/reaction_site_accessibility.csv` → `전체 행`
- 한계: 정성적 비교다. 접근성이 높다고 수율이 높은 것이 아니다.

### P10-E26 — 통합 근거 항목 수

- 값: **119 건**
- 출처: `results/reproducibility_validation/acetaminophen/integrated_analysis/integrated_evidence.json` → `total`
- 한계: 아홉 가지 근거 종류로 나누어 저장했다.
- 한계: AI 예측 수율과 문헌 실험 수율은 서로 다른 종류다.

## 5. 그림

본문에 그림을 넣을 때는 아래 문법을 그대로 쓴다. `width` 는 cm 다.

```
![그림 N. 설명](<파일 경로>){width=14}
```

경로는 보고서 파일이 있는 폴더를 기준으로 읽는다. 아래 경로는 저장소 최상위 기준이므로, 보고서를 `report/` 에 쓸 때는 앞에 `../` 를 붙인다.

### F1 — 전체 파이프라인과 모델별 실행 결과

- 파일: `results/reproducibility_validation/acetaminophen/integrated_analysis/figures/F1_pipeline_overview.png`
- 만든 도구: matplotlib (작도). 내용은 Phase 1~9 실행 기록.
- 설명에 꼭 넣을 것: Phase 1~9 에서 쓴 모델 10종과 각 단계의 실행 성공 여부, 유효 결과 확보 여부를 함께 보여 준다. 실행 성공과 유효 결과 확보는 다른 것이다.
- 해석 한계: 실행 성공이 예측의 정확성을 뜻하지 않는다.
- 해석 한계: 어떤 모델도 실험으로 검증되지 않았다.

### F2 — 대표 경로와 비교 경로의 2D 구조

- 파일: `results/reproducibility_validation/acetaminophen/route_analysis/figures/fig17_representative_route_comparison.png`
- 만든 도구: RDKit
- 설명에 꼭 넣을 것: AiZynthFinder 가 내놓은 대표 경로 R004 와 비교 경로의 구조식이다. AI 예측 경로이며 실험으로 확인한 합성 경로가 아니다.
- 해석 한계: AI 역합성 예측이다. 실험으로 확인하지 않았다.
- 해석 한계: 경로 순위는 Phase 2 의 MCDA 결과 그대로이며 이후 단계 결과를 점수로 더하지 않았다.

### F3 — AiZynthFinder 경로 분석 — 길이, 전략, 반응 분류

- 파일: `results/reproducibility_validation/acetaminophen/route_analysis/figures/fig06_reaction_class_distribution.png`
- 만든 도구: AiZynthFinder 출력 + matplotlib
- 설명에 꼭 넣을 것: 경로 359개와 고유 반응 357개의 분포다. 359 는 경로 수이고 357 은 반응 수다. 두 숫자를 섞어 쓰지 않는다.
- 해석 한계: 경로 수와 반응 수는 다른 값이다.
- 해석 한계: 모델 점수를 합성 성공 확률로 읽지 않는다.

### F4 — 조건 예측 검토와 수율 모델 적용 범위 판정

- 파일: `results/reproducibility_validation/acetaminophen/condition_prediction/figures/p3_fig10_plausibility.png`
- 만든 도구: Parrot 출력 + ReactionT5v2-yield 출력 + matplotlib
- 설명에 꼭 넣을 것: 조건 후보 5,355개 중 모순이 발견되지 않은 73건과 검토가 필요한 284건을 보여 준다. '모순 없음'은 '맞다'가 아니다.
- 해석 한계: AI 제안 조건이며 실험 조건이 아니다.
- 해석 한계: 문헌으로 확인된 조건은 0건이다.
- 해석 한계: 수율 모델은 적용 범위 밖으로 판정됐고 채택된 수율은 없다.

### F5 — AI 예측과 문헌 실험 결과의 비교

- 파일: `results/reproducibility_validation/acetaminophen/literature_validation/figures/p5_fig03_three_values.png`
- 만든 도구: 문헌 조사 결과 + RDKit 구조 비교 + matplotlib
- 설명에 꼭 넣을 것: AI 원시 출력, 채택 수율(없음), 문헌 실험 수율을 서로 다른 종류의 값으로 나란히 둔다. 하나의 수치로 합치지 않는다.
- 해석 한계: AI 예측 수율과 문헌 실험 수율은 다른 종류의 값이다.
- 해석 한계: Level A 정확 일치는 X019 한 건뿐이다.
- 해석 한계: 문헌 수율 50% 는 4-클로로벤조산염 기준 분리 수율이며 유리 염기 기준이 아니다.
- 해석 한계: 이 과제에서 실험으로 재현하지 않았다.

### F6 — MOPAC PM7 전자 구조 — 궤도 에너지와 반응 부위 전하

- 파일: `results/reproducibility_validation/acetaminophen/quantum_chemistry/figures/fig3_reaction_site_charges.png`
- 만든 도구: MOPAC 23.2.6 (PM7) + matplotlib
- 설명에 꼭 넣을 것: PM7 로 구한 HOMO/LUMO 와 반응 부위 원자의 부분 전하다. 반준경험적 계산값이며 활성화 에너지가 아니다.
- 해석 한계: PM7 반준경험적 계산값이다.
- 해석 한계: 전이 상태와 활성화 에너지를 계산하지 않았다.
- 해석 한계: 전하 값으로 반응 속도나 수율을 말하지 않는다.

### F7 — EPI Suite 추정 물성 — 끓는점과 녹는점

- 파일: `results/reproducibility_validation/acetaminophen/physicochemical_properties/figures/fig1_bp_mp_comparison.png`
- 만든 도구: US EPA EPI Suite v4.11 (MPBPWIN) + matplotlib
- 설명에 꼭 넣을 것: 분자 11종의 끓는점·녹는점 추정값이다. 추정값이며 측정값이 아니다. 유리 염기 기준이고 브로민화수소산염이 아니다.
- 해석 한계: EPI Suite 추정값이며 측정값이 아니다.
- 해석 한계: 끓는점은 760 mmHg 기준 추정이며 실제 증류 온도가 아니다.
- 해석 한계: 녹는점은 방법 간 차이가 크다 (M03 은 198 °C 범위).
- 해석 한계: 유리 염기 기준이며 염 형태의 실험값과 직접 비교하지 않는다.

### F8 — 반응 부위의 3D 입체 환경

- 파일: `results/reproducibility_validation/acetaminophen/structure_visualization/figures/fig1_reaction_site_accessibility.png`
- 만든 도구: BIOVIA Discovery Studio Visualizer (수치 계산) + matplotlib (작도)
- 설명에 꼭 넣을 것: Discovery Studio 가 MOPAC 최적화 좌표에서 직접 읽은 원자 사이 거리와 분자 표면적이다. 정성적 비교이며 반응성 예측이 아니다.
- 해석 한계: 입체 환경의 정성적 비교다.
- 해석 한계: 표면 노출이 많다고 반응이 잘 되는 것이 아니다.
- 해석 한계: 접근성이 높다고 수율이 높은 것이 아니다.
- 해석 한계: 거리가 짧다고 활성화 에너지가 낮은 것이 아니다.

### F9 — Discovery Studio 로 본 3D 구조

- 파일: `results/reproducibility_validation/acetaminophen/structure_visualization/figures/fig3_dsv_3d_structures.png`
- 만든 도구: BIOVIA Discovery Studio Visualizer 2025 Client v25.1.0 (화면 캡처) + matplotlib (배치)
- 설명에 꼭 넣을 것: Discovery Studio Visualizer 가 Phase 7 MOPAC PM7 최적화 좌표로 그린 3D 구조다. 공-막대 모형이며 구조를 다시 최적화하지 않았다. 사용자가 클라이언트 화면을 직접 캡처한 것이고 SaveImage 출력이 아니다.
- 해석 한계: 구조를 보여 줄 뿐이며 반응성이나 수율의 근거가 아니다.
- 해석 한계: 원자 이름표는 붙이지 않았다. 반응 자리 수치는 표에 있다.
- 해석 한계: 유리 염기 구조이며 염 형태가 아니다.
- 해석 한계: 기체상 계산 구조이며 용매 안의 구조가 아니다.
- 해석 한계: 전역 최저 에너지 구조라고 단정하지 않는다.

> **주의**: 그림 설명과 한계 문구는 results/vortioxetine_full 의 결과를 보고 쓴 글이다. 지금 분석하는 results/reproducibility_validation/acetaminophen 에는 맞지 않을 수 있다. 본문을 쓰기 전에 설명을 다시 확인한다.

## 6. 표

표는 아래 파일의 내용을 Markdown 표로 옮겨 쓴다. 값을 바꾸지 않는다.

- **T1** 모델별 실행 현황
  - 파일: `results/reproducibility_validation/acetaminophen/integrated_analysis/cross_model_comparison.csv`
  - 모델 10종의 공식 출처, 입력 형식, 실행 성공 여부, 유효 결과 확보 여부, 한계를 적는다.
- **T2** 핵심 반응 세 건의 통합 비교
  - 파일: `results/reproducibility_validation/acetaminophen/integrated_analysis/key_reaction_comparison.csv`
  - X004(대표 경로), X009(모델 간 공통 반응), X019(문헌 근거 확보)를 같은 항목으로 비교한다.
- **T3** 분자별 계산·추정 물성
  - 파일: `results/reproducibility_validation/acetaminophen/integrated_analysis/molecule_properties_comparison.csv`
  - MOPAC 전자 구조, EPI Suite 추정 물성, Discovery Studio 표면적을 분자별로 모았다.
- **T4** 문헌·특허 근거 목록
  - 파일: `results/reproducibility_validation/acetaminophen/literature_validation/evidence/literature_registry.csv`
  - 특허 9건과 논문 2건의 식별자, 출원인, 연도, URL 이다. 식별자 11건의 실존을 모두 확인했다.
- **T5** 반응 부위 접근성
  - 파일: `results/reproducibility_validation/acetaminophen/structure_visualization/reaction_site_accessibility.csv`
  - Discovery Studio 가 읽은 좌표에서 구한 원자 사이 거리와, 그 값에서 산술로 센 이웃 원자 수다.

## 7. 모델 실행 상태

본문에 적을 때 **실행 성공과 유효 결과를 구분한다.**

| 모델 | 실행 | 유효 결과 | 실험 검증 |
|---|:---:|:---:|:---:|
| AiZynthFinder | ○ | ○ | × |
| SynthEx | × | × | × |
| ASKCOS Context Recommender | ○ | ○ | × |
| Parrot | ○ | ○ | × |
| Yield-BERT | ○ | × | × |
| DRFP | ○ | × | × |
| ReactionT5v2-yield | ○ | × | × |
| MOPAC | ○ | ○ | × |
| EPI Suite | ○ | ○ | × |
| Discovery Studio Visualizer | ○ | ○ | × |

실험 검증이 전부 비어 있는 것은 정상이다. 이 과제는 실험을 하지 않았다.

## 8. 반드시 적을 한계

- **L1** (역합성 경로) AiZynthFinder 가 제안한 경로 359개 가운데 어느 것도 이 과제에서 실험으로 수행되지 않았다.
  - 이렇게 쓰지 않는다: '합성에 성공한 경로' 또는 '최적 경로'
- **L2** (조건 예측 모델) Parrot 은 온도를 예측하지 않으며, 조건 후보 5,355개 중 문헌으로 확인된 것은 0건이다. 284건은 추가 검토가 필요하다는 판정이다.
  - 이렇게 쓰지 않는다: '검증된 반응 조건'
- **L3** (수율 예측) 수율 모델 3종을 실제로 돌렸으나 적용 범위 판정을 통과한 값이 없어 채택된 수율은 0건이다. 모델의 원시 출력은 보존했으나 수율로 쓰지 않는다. ReactionT5 모델 카드 재현 실패의 근본 원인은 끝내 밝히지 못했다.
  - 이렇게 쓰지 않는다: 원시 출력 숫자를 '예측 수율'로
- **L4** (문헌 일치) 대표 경로 X004 와 정확히 일치하는 실험 사례를 찾지 못했다. Level A 일치는 X019 한 건이고, 원문 접근에 실패한 출처가 2건 있다.
  - 이렇게 쓰지 않는다: '문헌으로 뒷받침된 대표 경로'
- **L5** (모델 간 비교) SynthEx 는 제공자 쪽 503 오류가 반복되어 전략 비교까지만 수행했고 전체 경로 검증 단계로 넘어가지 못했다.
  - 이렇게 쓰지 않는다: '두 모델의 전체 경로를 비교했다'
- **L6** (양자화학 계산) PM7 반준경험적 방법이며 기체상 단일 구조 기준이다. 입체구조 탐색이 제한적이어서 전역 최저 에너지 구조라고 단정하지 않는다. 전이 상태와 활성화 에너지를 계산하지 않았다.
  - 이렇게 쓰지 않는다: 계산한 반응 엔탈피를 '활성화 에너지'로
- **L7** (물성 추정) EPI Suite 값은 추정값이며 측정값이 아니다. 녹는점은 추정 방법 간 차이가 커 분자 6종에서 60 °C 이상 벌어진다. 모두 유리 염기 기준이다.
  - 이렇게 쓰지 않는다: 추정값을 '실험 물성'으로, 유리 염기 값을 염 형태의 값으로
- **L8** (3D 구조 분석) Discovery Studio 는 구조를 불러 좌표·결합·거리·표면적을 읽는 데 썼다. 보고서용 3D 화면 이미지는 SaveImage 가 끝내 실패해 사용자가 화면을 직접 캡처해 얻었다. 원자 이름표는 붙이지 않았다. 무료 Visualizer 가 제공하지 않는 정량 지표는 계산하지 않았다.
  - 이렇게 쓰지 않는다: 대체 그림을 'Discovery Studio 화면'으로
- **L9** (실험 검증의 부재) 이 과제에서 수행한 실험은 없다. 모든 결과는 계산·예측·문헌 조사의 산물이다. 문헌에 실험 결과가 있는 반응도 이 과제에서 재현하지 않았다.
  - 이렇게 쓰지 않는다: 어떤 숫자든 '실험으로 확인했다'로

## 8-2. 합성 경로를 읽기 쉽게 쓰는 법

교수님 평가에서 합성 정보의 다양성과 분자 구조 이미지의 배점이 가장 크다. 대표 경로와 핵심 비교 반응은 다음을 갖춘다.

- 반응물과 생성물의 구조 (그림으로. SMILES 문자열만 길게 늘어놓지 않는다)
- 중간체가 있으면 중간체 구조
- 형성되는 결합이 무엇인지
- 반응 식별자 (X009 처럼)
- 확보한 조건 정보
- 수율의 **출처와 상태**

조건과 수율을 반응 옆에 적을 때는 출처를 반드시 구분해 표시한다.

| 표시 | 뜻 |
|---|---|
| AI 예측 조건 | 모델이 제안한 조건. 실험 조건이 아니다 |
| 문헌 보고 조건 | 논문·특허에 적힌 조건 |
| 모델 원시 출력 | 수율 모델이 뱉은 값. 채택하지 않았다 |
| 문헌 실험 수율 | 논문·특허가 보고한 실험 수율 |
| 채택 AI 수율: 없음 | 적용 범위를 통과한 값이 0건이다 |

이 구분이 본문에서 한눈에 보여야 한다.

## 9. 하지 말 것

- AI 예측, 문헌 실험 결과, 계산값, 정성 해석을 서로 다른 종류로 구분해 쓴다.
- AI 예측 수율과 문헌 실험 수율을 하나의 숫자로 합치지 않는다.
- '최적', '성공', '정확도 100%' 같은 말을 근거 없이 쓰지 않는다.
- 경로 359개와 반응 357개를 섞어 쓰지 않는다.
- 유리 염기와 브로민화수소산염을 같은 물질로 쓰지 않는다.
- RDKit 결과를 EPI Suite 결과로 적지 않는다.
- 대체 그림을 Discovery Studio 화면 이미지로 적지 않는다.
- 실험으로 검증한 결과는 이 과제에 없다고 분명히 적는다.
- 근거 없이 '최적', '성공', '정확도 100%' 로 쓰지 않는다.
- AI 예측 수율과 문헌 실험 수율을 한 칸에 섞지 않는다.
- 모델 점수를 합성 성공 확률이나 수율로 바꾸어 쓰지 않는다.
- 위 4절에 없는 수치를 쓰지 않는다.
- 개발 과정과 오류 수정 기록을 본문에 늘어놓지 않는다.
- 잘 된 것만 쓰지 않는다. 안 된 것도 함께 쓴다.

## 10. 끝낸 뒤

본문을 Markdown 으로 쓴다. 그러면 아래로 변환하고 검사한다.

```
python scripts/md_to_docx.py <보고서.md> <보고서.docx>
python scripts/check_pages.py --docx <보고서.docx> --limit 20
python scripts/check_numbers.py --report <보고서.md> --dir results/reproducibility_validation/acetaminophen
```
