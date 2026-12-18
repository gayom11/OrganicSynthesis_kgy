# 합성 경로 구조 검증 결과

생성 시각: 2026-12-15T09:37:47Z

## 검사 대상

- 경로 수: 50
- 입력 목표 분자(canonical): `Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1`
- 목표 분자 출처: validation.json

## 상태별 집계

| 상태 | 경로 수 |
|---|---:|
| valid | 50 |
| valid_with_warnings | 0 |
| insufficient_data | 0 |
| invalid | 0 |

## 검사 항목별 결과

| 항목 | 설명 | 실패 | 판정 불가 |
|---|---|---:|---:|
| `target_matches_input` | 목표 생성물이 입력 분자와 일치하는가 | 0 | 0 |
| `all_structures_parsable` | 모든 단계의 분자 구조를 해석할 수 있는가 | 0 | 0 |
| `steps_connected` | 각 반응의 생성물이 상위 반응의 반응물과 연결되는가 | 0 | 0 |
| `no_cycle` | 순환 또는 자기 참조가 없는가 | 0 | 0 |
| `no_isolated_node` | 목표 분자까지 연결되지 않는 고립 노드가 없는가 | 0 | 0 |
| `leaf_stock_known` | 모든 말단 물질의 재고 상태를 확인할 수 있는가 | 0 | 0 |
| `repeated_compounds_explained` | 같은 화합물의 반복 등장을 설명할 수 있는가 | 0 | 0 |
| `solved_flag_consistent` | 원본 solved 상태와 저장된 말단 정보가 일관적인가 | 0 | 0 |
| `reactant_product_related` | 반응물과 생성물의 구조적 관계를 확인할 수 있는가 | 0 | 0 |
| `template_or_mapping_present` | 원자 매핑 또는 반응 템플릿 정보가 있는가 | 0 | 0 |

## 해석상 주의

구조적 연결성 확인은 실험적 합성 가능성을 뜻하지 않는다. 시약·염기·촉매·부산물이 생략될 수 있으므로 원자 수 불일치만으로 반응 불가로 판정하지 않았다.

## 구조적 결함이 있는 경로

없음.
