# 대표 경로 선정 결과

생성 시각: 2026-12-15T09:37:50Z

## A. 대표 경로 (Primary Route)

- **경로 ID**: R002 (원본 순위 2위)
- **종합 순위**: 1위 (점수 0.8333)
- **전략군**: C03 — 1단계 — 고도로 관능화된 출발물질 직접 결합
- **단계 수 / LLS**: 1 / 1
- **Pareto 상태**: optimal
- **순위 안정성**: 매우 안정적 (Top-1 비율 1.0)
- **타당성 상태**: requires_review
- **선정 규칙**: 모든 조건을 충족하는 경로가 없어 종합 점수 1위를 선정했다

정방향 합성 단계:

1. `Brc1ccccc1N1CCNCC1.Cc1ccc(S)c(C)c1>>Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1`
   - 반응 유형: C-S 결합 형성 / 후보 반응명: Ullmann 형 Cu 촉매 아릴 싸이오에터 형성 (C-S 교차결합) / 이탈기: Br / 정책 확률: 0.0005

출발물질: `Cc1ccc(S)c(C)c1`, `Brc1ccccc1N1CCNCC1`

## B. 대안 경로 (Alternative Route)

- **경로 ID**: R014 (원본 순위 14위)
- **종합 순위**: 5위 (점수 0.4308)
- **전략군**: C02 — C-S 먼저 — 티오에터 연결 후 피페라진 고리 구축
- **단계 수 / LLS**: 2 / 2
- **Pareto 상태**: optimal_in_alternative_objective_set
- **순위 안정성**: 매우 안정적 (Top-1 비율 0.0)
- **타당성 상태**: requires_review
- **선정 규칙**: 대표 경로와 구조·전략군이 다르면서 Pareto 상태와 출발물질 대비에서 비교 가치가 가장 큰 경로. 종합 순위 2위라는 이유만으로 고르지 않았다.

선정 근거:

- 어떤 목적 변수 집합에서는 Pareto 최적이다
- 가장 큰 출발물질이 목표에서 차지하는 비율이 대표 경로보다 낮다 (0.429 < 0.619)

정방향 합성 단계:

1. `Cc1ccc(I)c(C)c1.Nc1ccccc1S>>Cc1ccc(Sc2ccccc2N)c(C)c1`
   - 반응 유형: C-S 결합 형성 / 후보 반응명: Ullmann 형 Cu 촉매 아릴 싸이오에터 형성 (C-S 교차결합) / 이탈기: I / 정책 확률: 0.1607
2. `Cc1ccc(Sc2ccccc2N)c(C)c1.ClCCNCCCl>>Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1`
   - 반응 유형: 고리 형성 (C-N 2개) / 후보 반응명: 이중 N-알킬화에 의한 피페라진 고리 형성 / 이탈기: Cl,Cl / 정책 확률: 0.0862

출발물질: `ClCCNCCCl`, `Nc1ccccc1S`, `Cc1ccc(I)c(C)c1`

## C. 연구용 경로 (Research-Oriented Route)

- **경로 ID**: R005 (원본 순위 5위)
- **종합 순위**: 12위 (점수 0.3990)
- **전략군**: C01 — C-S 먼저 — 티오에터 연결 후 피페라진 도입
- **단계 수 / LLS**: 2 / 2
- **Pareto 상태**: optimal_in_alternative_objective_set
- **순위 안정성**: 안정적 (Top-1 비율 0.0)
- **타당성 상태**: requires_review
- **선정 규칙**: 후속 조건·수율 모델 분석에 쓸 근거가 이미 있거나 모델의 적용 범위 한계를 설명하기에 적합한 경로

선정 근거:

- Phase 1 에서 이미 조건 예측을 실행한 반응 2개를 포함한다
- 수율 모델 학습 반응 유형에 해당하는 반응 1개를 포함해 적용 범위 한계를 설명하기에 적합하다
- 학습 기질과의 최대 Tanimoto 유사도가 0.222 로 후보 중 비교적 높다
- 대표·대안 경로와 전략군이 다르다

정방향 합성 단계:

1. `Cc1ccc(I)c(C)c1.Sc1ccccc1Br>>Cc1ccc(Sc2ccccc2Br)c(C)c1`
   - 반응 유형: C-S 결합 형성 / 후보 반응명: Ullmann 형 Cu 촉매 아릴 싸이오에터 형성 (C-S 교차결합) / 이탈기: I / 정책 확률: 0.9335
2. `C1CNCCN1.Cc1ccc(Sc2ccccc2Br)c(C)c1>>Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1`
   - 반응 유형: C-N 결합 형성 / 후보 반응명: Buchwald-Hartwig amination (Pd 촉매 C-N 교차결합) / 이탈기: Br / 정책 확률: 0.0932

출발물질: `C1CNCCN1`, `Sc1ccccc1Br`, `Cc1ccc(I)c(C)c1`

## Phase 1 대표 경로와의 관계

- Phase 1 채택 경로: R005 (원본 index 4)
- Phase 2 대표 경로와 동일한가: **아니오**
- Phase 1 경로의 Phase 2 종합 순위: 12위
- Phase 1 경로의 Phase 2 역할: research

## 해석상 주의

- 연구용 경로는 실제 최적 합성 경로와 다를 수 있다.
- 대표 경로 선정은 연구자가 정의한 가중치에 따른 결과이며 실험적 우수성을 뜻하지 않는다.
- Stock 등재는 실제 구매 가능성을 뜻하지 않는다.
