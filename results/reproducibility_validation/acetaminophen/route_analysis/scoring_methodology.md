# 경로 종합 평가 방법 (MCDA)

생성 시각: 2026-12-17T10:52:34Z

> 이 가중치는 실험적으로 검증된 최적 가중치가 아니라 프로젝트 목적에 따라 연구자가 정의한 분석 기준이다.

## 사전 통과 기준

| 기준 | 설명 |
|---|---|
| `target_matches_input` | 목표 분자 일치 |
| `route_connectivity` | 경로 연결성 검증 |
| `structurally_valid` | 구조적으로 유효 |
| `stock_status_known` | Stock 기준 해결 상태 확인 |
| `no_major_data_defect` | 중대한 데이터 결함 없음 |

통과 50개 / 제외 0개

## 평가 기준과 가중치

| 기준 | 가중치 | 근거 | 한계 |
|---|---:|---|---|
| 반응 단계 수 및 LLS | 25% | 짧은 경로는 조작·정제 횟수와 누적 손실이 적다 | 단계 수만으로 실제 수율이나 난이도를 알 수 없다. 짧은 경로가 복잡한 출발물질에 의존할 수 있어 출발물질 기준과 함께 보아야 한다 |
| 출발물질의 복잡성과 Stock 근거 | 20% | 단순하고 재고에서 확인되는 출발물질은 확보가 쉬울 가능성이 크다 | ZINC 재고 등재는 실제 구매 가능 여부·가격·재고를 뜻하지 않는다. 가격을 확인하지 않았다 |
| 반응 분류 근거 및 화학적 타당성 | 25% | 결합 변화 근거가 분명하고 검토 요인이 적을수록 구조적 신뢰도가 높다 | 검토 요인은 구조적 근거에 따른 의견이며 실험 결과가 아니다. 어느 경로도 실험으로 검증되지 않았다 |
| 합성 전략 및 불필요한 변환 최소화 | 15% | 핵심 골격 형성에 직접 기여하는 단계의 비중이 높고 보호기·중복 변환이 적을수록 효율적이다 | 보호기 집계는 구조 motif 추정이다. 이번 데이터에서는 보호기 단계가 없어 이 지표가 경로를 구분하지 못한다 |
| AiZynthFinder 원본 경로 점수 | 10% | 모델이 자체 기준으로 매긴 경로 평가를 참고로 반영한다 | 이 점수는 합성 성공 확률이나 수율이 아니다. 재고 해결 여부와 단계 수를 이미 반영하므로 다른 기준과 정보가 겹칠 수 있다 |
| 데이터 완전성 및 검증 가능성 | 5% | 근거 데이터가 갖추어진 경로일수록 보고서에서 검증하기 쉽다 | 데이터가 갖추어졌다는 것이 화학적 타당성을 뜻하지 않는다 |
| **합계** | **100%** | | |

## 지표별 정의와 처리

| 지표 | 기준 | 방향 | 상태 | 결측 | 서로 다른 값 | 순위 기여 |
|---|---|---|---|---:|---:|---|
| `total_reaction_count` | route_length | lower_better | ok | 0 | 5 | 예 |
| `longest_linear_sequence` | route_length | lower_better | ok | 0 | 5 | 예 |
| `sm_sa_score_max` | starting_materials | lower_better | ok | 0 | 26 | 예 |
| `sm_bertz_mean` | starting_materials | lower_better | ok | 0 | 41 | 예 |
| `largest_sm_heavy_atom_fraction_of_target` | starting_materials | lower_better | ok | 0 | 11 | 예 |
| `available_sm_fraction` | starting_materials | higher_better | ok | 0 | 3 | 예 |
| `severity_weighted_findings` | chemical_feasibility | lower_better | ok | 0 | 3 | 예 |
| `high_severity_finding_count` | chemical_feasibility | lower_better | no_variation | 0 | 1 | 아니오 |
| `severity_weighted_findings_per_step` | chemical_feasibility | lower_better | ok | 0 | 6 | 예 |
| `high_severity_findings_per_step` | chemical_feasibility | lower_better | no_variation | 0 | 1 | 아니오 |
| `high_confidence_class_fraction` | chemical_feasibility | higher_better | ok | 0 | 8 | 예 |
| `atom_mapped_fraction` | chemical_feasibility | higher_better | no_variation | 0 | 1 | 아니오 |
| `core_step_fraction` | synthetic_strategy | higher_better | ok | 0 | 8 | 예 |
| `protecting_group_step_count` | synthetic_strategy | lower_better | ok | 0 | 5 | 예 |
| `repeated_reaction_class_step_count` | synthetic_strategy | lower_better | ok | 0 | 3 | 예 |
| `original_route_score` | model_score | higher_better | ok | 0 | 10 | 예 |
| `data_completeness_fraction` | data_completeness | higher_better | ok | 0 | 2 | 예 |

### 정규화

지표별 min-max 정규화 후 방향에 따라 반전. 기준 점수는 그 기준에 속한 지표 점수의 단순 평균. 종합 점수는 계산 가능한 기준만 가중 평균한 뒤 유효 가중치 합으로 나눈다.

### 경로 길이 혼입 보정

검토 요인 총합은 단계 수가 많을수록 자연히 커지므로 경로 길이 정보가 타당성 기준에 섞인다. 이를 줄이려고 단계당 값(per_step)을 같은 기준에 함께 넣었다. 특정 경로를 유리하게 만들려는 조정이 아니라 기준 사이의 정보 혼입을 줄이기 위한 것이다.

### 결측값 처리

- 결측 지표에 0점이나 최대 점수를 주지 않는다
- 결측 지표는 해당 기준의 평균에서 빼고 남은 지표로 계산한다
- 기준 전체가 결측이면 그 기준을 빼고 유효 가중치를 다시 정규화한다
- 정규화 분모가 0이 되는(모든 경로가 같은 값인) 지표는 순위에 기여하지 않는다
- 보수적 결측 처리(결측에 최저점 부여) 결과를 함께 계산해 비교한다

### 순위에 기여하지 못하는 지표

아래 지표는 모든 경로에서 값이 같거나 전부 결측이라 순위를 바꾸지 못한다.

- `high_severity_finding_count` (no_variation)
- `high_severity_findings_per_step` (no_variation)
- `atom_mapped_fraction` (no_variation)

## 평가 기준 사이의 정보 중복

기준 점수끼리의 Spearman 순위 상관이다. 상관이 높으면 두 기준이 같은 정보를 중복해서 반영한다는 뜻이다.

| 기준 A | 기준 B | rho | p | 해석 |
|---|---|---:|---:|---|
| route_length | model_score | 0.828 | 0.0000 | 정보가 크게 겹친다 |
| model_score | data_completeness | 0.738 | 0.0000 | 어느 정도 겹친다 |
| starting_materials | data_completeness | 0.718 | 0.0000 | 어느 정도 겹친다 |
| starting_materials | model_score | 0.672 | 0.0000 | 어느 정도 겹친다 |
| route_length | synthetic_strategy | 0.601 | 0.0000 | 어느 정도 겹친다 |
| starting_materials | chemical_feasibility | 0.428 | 0.0019 | 대체로 독립적이다 |
| chemical_feasibility | data_completeness | 0.425 | 0.0021 | 대체로 독립적이다 |
| route_length | starting_materials | 0.394 | 0.0047 | 대체로 독립적이다 |
| synthetic_strategy | model_score | 0.337 | 0.0168 | 대체로 독립적이다 |
| route_length | data_completeness | 0.334 | 0.0177 | 대체로 독립적이다 |
| starting_materials | synthetic_strategy | 0.320 | 0.0237 | 대체로 독립적이다 |
| chemical_feasibility | model_score | 0.264 | 0.0642 | 대체로 독립적이다 |
| chemical_feasibility | synthetic_strategy | 0.191 | 0.1845 | 대체로 독립적이다 |
| route_length | chemical_feasibility | 0.062 | 0.6709 | 대체로 독립적이다 |
| synthetic_strategy | data_completeness | 0.059 | 0.6825 | 대체로 독립적이다 |

## 산출율 관련 원칙

- 유효한 수율 예측값이 없으므로 전체 수율을 계산하지 않았다
- AiZynthFinder 점수를 수율로 대체하지 않았다
- 수율 모델 적용 가능성을 수율 점수로 쓰지 않았다
- 문헌의 다른 반응 수율을 경로에 대입하지 않았다
