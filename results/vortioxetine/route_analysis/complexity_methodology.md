# 경로 복잡성 지표 계산 방법

생성 시각: 2026-12-15T09:37:48Z

## 소프트웨어 버전

| 구성 요소 | 버전 |
|---|---|
| python | 3.11.18 |
| platform | Windows |
| rdkit | 2024.09.6 |
| numpy | 2.2.6 |
| scipy | 1.14.1 |
| networkx | 3.4.2 |
| matplotlib | 3.9.4 |
| pandas | 3.1.2 |

## 지표 정의

| 지표 | 수준 | 정의 | 계산 방법 |
|---|---|---|---|
| `total_reaction_count` | 경로 | 경로의 전체 반응 단계 수 | 반응 트리의 반응 노드 수 |
| `longest_linear_sequence` | 경로 | 최장 선형 합성 단계 수(LLS) | 뿌리에서 말단까지 경로 중 반응 노드가 가장 많은 수 |
| `branching_count` | 경로 | 수렴형 분기 지점 수 | 한 반응의 반응물 중 둘 이상이 다시 반응으로 분해되는 지점 |
| `maximum_depth` | 경로 | 트리 최대 깊이 | 분자·반응 노드를 모두 센 깊이 |
| `unique_starting_material_count` | 경로 | 고유 출발물질 수 | 말단 분자의 canonical SMILES 중복 제거 |
| `core_bond_forming_step_count` | 경로 | 핵심 결합 형성 단계 수 | 반응 분류가 C-N/C-S/C-C/C-O/고리 형성인 단계 |
| `non_core_step_count` | 경로 | 그 밖의 단계 수 | 전체 단계 수 - 핵심 결합 형성 단계 수 |
| `data_completeness_fraction` | 경로 | 데이터 완전성 | 점수·원자매핑·분류·재고·정책확률·출발물질 기술자 6개 항목 중 확보 비율 |
| `molecular_weight` | 분자 | 분자량 | RDKit `Descriptors.MolWt` |
| `heavy_atom_count` | 분자 | 중원자 수 | RDKit `GetNumHeavyAtoms` |
| `ring_count` | 분자 | 고리 수 | RDKit `CalcNumRings` |
| `rotatable_bond_count` | 분자 | 회전 가능 결합 수 | RDKit `CalcNumRotatableBonds` |
| `fraction_csp3` | 분자 | sp3 탄소 비율 | RDKit `CalcFractionCSP3` |
| `tpsa` | 분자 | 위상 극성 표면적 | RDKit `CalcTPSA` |
| `clogp` | 분자 | 계산 logP | RDKit `Descriptors.MolLogP` (Wildman-Crippen) |
| `bertz_complexity` | 분자 | Bertz 복잡성 | RDKit `GraphDescriptors.BertzCT` |
| `sa_score` | 분자 | 합성 접근성 점수 | RDKit Contrib `SA_Score/sascorer` (1 쉬움 ~ 10 어려움) |

경로 수준 집계는 출발물질·중간체 각각에 대해 최대값(`_max`), 평균(`_mean`), 합(`_sum`) 을 따로 둔다. 결측값은 집계에서 빼고, 값이 하나도 없으면 None 으로 둔다.

## 해석상 주의

- 전체 반응 단계 수와 LLS 는 다른 지표다. 분기 합성에서는 전체 반응 수가 많아도 LLS 가 더 짧을 수 있다.
- Synthetic Accessibility Score 는 경험적 구조 복잡성 지표이며 실제 합성 성공률이나 수율이 아니다.
- ZINC 재고 등재는 실제 구매 가능 여부, 실시간 재고, 가격을 뜻하지 않는다. 확인하지 않았으므로 purchasability_status 와 price_status 는 unknown 이다.
- 보호기 집계는 구조 motif 의 등장·소멸로 추정한 값이며 확실하지 않은 변환을 보호기 단계로 단정하지 않았다.

## 경로를 구분하지 못하는 지표

아래 지표는 이번 데이터에서 모든 경로의 값이 같아 순위에 기여하지 못한다. 평가에 쓸 때 정규화 분모가 0이 되므로 별도로 처리해야 한다.

| 지표 | 값 |
|---|---|
| `branching_count` | 0 |
| `unavailable_starting_material_count` | 0 |
