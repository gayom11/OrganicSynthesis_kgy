# 수율 예측 모델 조사 (Phase 4 §3, §7)

## 왜 다시 조사했는가

Phase 1 에서 Yield-BERT(Buchwald-Hartwig 전용)와 DRFP 를 실행했고, 두 모델 모두
대상 반응에 대해 `not_applicable` 로 판정했다. Phase 4 의 과제는 그 판정이
옳았는지 다시 확인하고, 적용 범위 문제를 풀 수 있는 다른 공개 모델이 있는지
찾는 것이다.

대상 반응의 유형은 다음과 같다.

| 경로 | 역할 | 단계 | 반응 유형 |
|---|---|---|---|
| R004 | 대표 | X004 | 아릴 C-S 결합 형성 |
| R017 | 대안 | X019, X020 | 피페라진 고리 형성, 아릴 C-S 결합 형성 |
| R005 | 연구용 | X005, X006 | 아릴 C-S 결합 형성, 피페라진 고리 형성 |

Buchwald-Hartwig 전용 모델이 맞지 않는 이유는 분명하다. 대상 반응에 C-N
교차결합이 아닌 반응이 섞여 있고, BH 모델은 단일 기판 집합(4-메틸아닐린 고정,
아릴 할로젠화물 15종)만 학습했다.

## 조사한 후보

표 전체는 `results/vortioxetine_full/yield_prediction/manifests/model_candidates.csv` 에 있다.

| 모델 | 체크포인트 공개 | 라이선스 | 선정 |
|---|---|---|---|
| ReactionT5v2-yield | 예 (HuggingFace) | MIT | **주 모델** |
| Yield-BERT USPTO (8종) | 예 (저장소 동봉) | MIT | 보조 |
| Yield-BERT Buchwald-Hartwig | 예 | MIT | 아니오 (Phase 1 판정 유지) |
| ReactionT5v1-yield | 예 | MIT | 아니오 (v2 의 이전 판) |
| ReaMVP | 확인 못 함 | 확인 못 함 | 아니오 |
| DRFP + 직접 학습 회귀 | 해당 없음 | MIT | 아니오 (학습 데이터 부족) |

## 주 모델: ReactionT5v2-yield

- 체크포인트: `sagawa/ReactionT5v2-yield`
- 저장소: https://github.com/sagawatatsuya/ReactionT5v2
- 논문 DOI: 10.1186/s13321-025-01075-4
- 라이선스: MIT
- 파라미터 200,424,961개, CPU 추론 건당 약 0.22초
- 학습 데이터: ORD 전처리본 (`all_ord_reaction_uniq_with_attr20240506_v3`)

선정 이유는 다음 다섯 가지를 모두 만족했기 때문이다. 체크포인트가 실재하고,
라이선스가 명확하고, 대상 반응을 입력 형식으로 표현할 수 있고, CPU 로 끝나고,
학습 데이터를 내려받아 적용 범위를 직접 확인할 수 있었다.

### 입력 형식에서 주의할 점

공식 입력은 `REACTANT:{...}REAGENT:{...}PRODUCT:{...}` 이다. 촉매는 REAGENT 앞에
`.` 으로 붙인다. **용매 자리가 없다.** Phase 3 가 예측한 solvent1/solvent2 는 이
모델에 전달되지 않으며, 따라서 이 모델의 예측은 용매 선택을 반영하지 못한다.

또 하나. 이 구현의 디코더 교차주의는 패딩을 마스킹하지 않는다. 같은 반응이라도
`max_length` 가 다르면 출력이 조금 달라진다(측정값: 110 토큰 무패딩 64.08%,
400 패딩 65.92%). 그래서 모든 결과에 추론 설정을 함께 기록했다.

### 모델 카드 예시값 불일치

모델 카드의 예시 코드가 주석으로 적어 둔 출력은 `tensor([[19.1666]])` 인데,
같은 입력에서 64.08% 가 나왔다. 숨기지 않고 조사해 기록했다
(`manifests/smoke_test_results.json`).

- 가중치는 정상 적재되었다. `fc5.bias` 가 체크포인트 값 0.5620 과 일치하고,
  예상치 못한 키가 0개다. 빠진 키는 `model.lm_head.weight` 하나인데 이는 T5 의
  묶인 가중치이며 이 추론 경로에서 쓰이지 않는다.
- 토큰화도 정상이다 (미등록 토큰 0개).
- 패딩 길이를 110~512 로 바꿔도 64~66 사이에서만 움직인다.
- 남은 가설은 transformers 버전 차이다. 모델 카드는 4.40.2 를 권장하는데 이
  작업에서는 기존 환경의 4.46.3 을 썼다. 동작 중인 환경의 버전을 바꾸면 Phase
  1~3 의 다른 모델 실행에 영향을 줄 수 있어(§25.13) 버전 변경 대신 아래의 기능
  검증으로 대체했다.

모델이 제대로 적재되었는지는 주석 한 줄보다 **라벨이 있는 데이터에서 예측이
실제 수율을 따라가는가** 가 더 확실한 근거다. 그 결과는 `docs/yield_model_validation.md`
에 있다. 저자들의 train.log 가 기록한 검증 R² 0.17~0.25 와 이 작업에서 측정한
독립 R² 0.31~0.36 이 어긋나지 않는다는 점도 적재가 정상임을 뒷받침한다.

## 보조 모델: Yield-BERT USPTO

저장소 `rxn_yields/trained_models/uspto/` 에 체크포인트 8종이 동봉되어 있다
(각 26 MB). 공개 내려받기 주소는 따로 찾지 못했다.

실제로 추론은 된다. 357개 반응에 대해 미등록 토큰 0개로 출력을 냈다. 그러나
**수율 퍼센트로 변환할 수 없다.** 학습 스크립트가 라벨을
`(y - train_mean) / train_std` 로 정규화하는데, `rxn_yields/data/uspto/` 에는
IBM Box 주소를 가리키는 README 만 있고 `{experiment}_train_{split}.tsv` 가 없다.
`train_mean` 과 `train_std` 를 모르면 정규화를 되돌릴 수 없다. 없는 값을 추정해
채우지 않았다.

덧붙여 저자들이 체크포인트와 함께 남긴 `eval_results.txt` 의 성능 자체가 낮다.

| 체크포인트 | eval_loss | r² |
|---|---|---|
| gram_random | 0.8820 | 0.1166 |
| gram_random_randomized (대조) | 0.9988 | -0.0004 |
| gram_smooth_random | 0.7153 | 0.2771 |
| gram_time | 0.8576 | 0.0953 |
| milligram_random | 0.8006 | 0.1945 |
| milligram_random_randomized (대조) | 0.9938 | 0.0002 |
| milligram_smooth_random | 0.6114 | 0.3883 |
| milligram_time | 0.8739 | 0.1422 |

이 값들은 **저자들이 기록한 값**이며 이 작업에서 측정한 것이 아니다.

저장소 README 에 저자들 자신의 결론이 적혀 있다. "특허에 보고된 수율이 잡음이
많은 이유는 여러 가지다. 따라서 이 데이터는 수율 예측 과제에 이상적이지 않다.
국소적인 반응 이웃이 매우 잡음이 많고, 더 좋은 품질의 데이터가 필요하다."

## 설치하지 않은 모델

ReaMVP 와 ReactionT5v1-yield 는 설치하지 않았다. ReactionT5v2 의 실제 추론과
독립 평가로 적용 범위 문제의 원인이 확인되었고(대상 반응 유형의 수율 학습
데이터 부족), 다른 모델도 같은 ORD/USPTO 계열 데이터에 의존하므로 결론이 바뀔
가능성이 낮다. §24 의 "불필요한 다수 모델 설치" 금지에 따라 중단했다.

판단 근거 전체는 `manifests/model_selection_decision.json` 에 있다.
