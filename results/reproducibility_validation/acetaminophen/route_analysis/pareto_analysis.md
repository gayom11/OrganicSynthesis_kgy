# Pareto 최적 경로 분석

생성 시각: 2026-12-17T10:52:36Z

## 목적 변수 선별

| 변수 | 채택 | 사유 |
|---|---|---|
| `total_reaction_count` | 예 | 독립적인 목적 변수로 채택 |
| `longest_linear_sequence` | 아니오 | `total_reaction_count` 와 Spearman rho=1.000 로 거의 같은 정보를 담아 기본 목적 집합에서는 중복 사용하지 않았다. 대신 이 변수를 맞바꾼 대안 목적 집합을 따로 평가했다. |
| `largest_sm_heavy_atom_fraction_of_target` | 예 | 독립적인 목적 변수로 채택 |
| `sm_sa_score_max` | 예 | 독립적인 목적 변수로 채택 |
| `severity_weighted_findings_per_step` | 예 | 독립적인 목적 변수로 채택 |
| `non_core_step_count` | 예 | 독립적인 목적 변수로 채택 |

채택한 목적 변수 5개:

- `total_reaction_count` (minimize) — 반응 단계 수
- `largest_sm_heavy_atom_fraction_of_target` (minimize) — 가장 큰 출발물질이 목표 분자에서 차지하는 비율 (출발물질 복잡성)
- `sm_sa_score_max` (minimize) — 출발물질 합성 접근성 점수 최대값
- `severity_weighted_findings_per_step` (minimize) — 단계당 검토 요인 심각도 가중 합 (낮을수록 타당성 근거가 깨끗하다)
- `non_core_step_count` (minimize) — 핵심 골격 형성과 무관한 단계 수

서로 Spearman |rho| >= 0.90 인 변수는 하나만 남겼다.

## Pareto front

- 분석 대상 경로: 50개
- Pareto 최적(non-dominated) 경로: **2개**
- 경로 ID: R003, R009

## 주요 질문

**가장 짧은 경로가 다른 기준에서도 우수한가?**

가장 짧은 경로는 R001, R002, R003, R004, R005, R006, R007, R008, R009, R010, R011, R012, R013, R014, R015, R016, R017, R018 (1단계) 이다. 이 경로들이 Pareto 최적인지: 아니오

**단계가 길지만 다른 기준에서 유리한 경로가 있는가?**

채택한 목적 변수 기준으로는 확인되지 않았다.

**종합 점수 1위와 Pareto 최적이 일치하는가?**

종합 점수 1위는 R009 이고, Pareto 최적 여부는 예 이다.

## Pareto 최적 경로 상세

| 경로 | 종합 순위 | 전략군 | `total_reaction_count` | `largest_sm_heavy_atom_fraction_of_target` | `sm_sa_score_max` | `severity_weighted_findings_per_step` | `non_core_step_count` |
|---|---:|---|---:|---:|---:|---:|---:|
| R009 | 1 | C01 | 1.0 | 0.7273 | 1.5976 | 0.0 | 0.0 |
| R003 | 13 | C02 | 1.0 | 1.0909 | 1.2193 | 0.0 | 1.0 |

## 목적 변수를 맞바꾼 경우의 front

아래 변수들은 기본 목적 집합의 다른 변수와 거의 완전히 겹쳐 함께 쓰지 않았다. 어느 쪽을 쓰느냐에 따라 front 가 달라지므로 맞바꾼 결과도 함께 싣는다.

| 넣은 변수 | 뺀 변수 | rho | front 크기 | front 경로 |
|---|---|---:|---:|---|
| `longest_linear_sequence` | `total_reaction_count` | 1.000 | 2 | R003, R009 |

- 모든 목적 집합의 front 합집합: R003, R009
- 모든 목적 집합에서 공통으로 Pareto 최적: R003, R009


## 해석상 주의

- Pareto front 는 쓰인 목적 변수에 의존한다. 목적 변수를 바꾸면 front 도 달라진다.
- 지배 관계는 비교 가능한 목적 변수가 모두 갖춰진 경로끼리만 판정했다.
- Pareto 최적은 '다른 경로에 모든 면에서 밀리지 않는다'는 뜻이며 실험적 우수성을 뜻하지 않는다.
