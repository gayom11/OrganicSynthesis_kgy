# 모델별 추론 가능성과 해석 규칙

Phase 2 에서 참고할 기술 문서다. 모델마다 **무엇을 넣으면 무엇이 나오는지**, 그 출력을
**어디까지 믿을 수 있는지**, **언제 적용 불가로 판정해야 하는지**를 적는다.

판정 결과 자체는 `docs/phase1_summary.md` 에 있다. 여기서는 규칙을 적는다.

---

## 1. AiZynthFinder 4.4.1 — 합성 경로

| 항목 | 값 |
|---|---|
| 실행 스크립트 | `run_aizynthfinder.py` |
| 환경 | `aizynth` (Python 3.11, onnxruntime 1.19.2, pyarrow 16.1.0, rdkit 2023.9.6) |
| 입력 | 목표 물질 SMILES 하나 |
| 출력 | 역합성 경로 트리, 경로 점수, 단계별 정책 확률, 템플릿 라벨 |
| 장치 | CPU |

### 반드시 지킬 것

1. **탐색 전에 목표 물질이 재고에 있는지 확인한다.** 재고에 있으면 "0단계로 이미 완성"
   이라는 무의미한 결과가 나온다. `target_in_selected_stock_before_search` 에 기록하고
   `exclude_target_from_stock` 을 켠다.
2. **설정을 건드리지 않은 실행을 먼저 하고 따로 저장한다**(`plain`). 템플릿을 더하거나
   재고를 보충했다면 그 전후를 비교할 수 있어야 한다. `plain` 결과는 덮어쓰지 않는다.
3. **경로 선택 기준을 파일에 글자 그대로 적는다.** 점수가 가장 높은 경로가 1단계인데
   2단계 경로를 골랐다면, 왜 골랐는지가 결과 파일에 남아야 한다.
4. **재고 보충을 썼으면 출처를 적는다.** 재고에 있다는 것이 구매 가능이나 실험 검증을
   뜻하지 않는다.

### 해석 규칙

- **경로 점수와 정책 확률은 수율이 아니다.** 합성 성공 확률도 아니다.
- 템플릿 분류 라벨이 `0.0 Unrecognized` 로 나오는 일이 흔하다. 이때 **반응 이름을 지어내면
  안 된다.** `verify_route.py` 로 결합 변화를 계산해 정하고, 근거를 함께 적는다.
- 판 4 의 `routes.scores` 는 채점기별 **사전**을 돌려준다. 숫자 하나로 가정하면 깨진다.

### 알려진 문제

- `AiZynthFinder(configdict=...)` 가 넘긴 사전에서 키를 소비한다. 깊은 복사를 넘긴다.
- onnxruntime 1.23 이상에서 DLL 적재 실패. 1.19.2 를 쓴다.
- pyarrow 17 이상은 NumPy 2.0 이상을 요구한다. 16.1.0 을 쓴다.

---

## 2. SynthEx — 합성 경로

| 항목 | 값 |
|---|---|
| 실행 스크립트 | `run_synthex.py` |
| 가지 / 커밋 | `submission` / `e4ff392` |
| 외부 의존 | **Google Gemini API** (`GEMINI_API_KEY` 또는 `GOOGLE_API_KEY`) |

### 반드시 지킬 것

- **오프라인 데모의 응답을 목표 물질의 예측으로 쓰지 않는다.** `demo/replay-responses.json`
  은 저장소가 들고 있는 모의 응답 다섯 개다.
- 설치 확인(`installation_check`)과 목표 물질 추론(`target_inference`)을 **나눠서 기록**한다.
  데모가 통과해도 목표 물질 추론은 `not_run` 일 수 있다.
- 유료 API 를 부르기 전에 사용자 승인을 받는다.
- API 키는 **존재 여부만** 기록한다. 값을 파일에 적지 않는다.

### 알려진 문제

- Windows 에서 `checkpoint digest mismatch`. digest 는 `\n` 문자열에서 구하는데 저장은
  줄바꿈을 변환하는 기본값으로 한다. 실행 중 `Path.write_text` 의 변환만 끄면 넘어간다.

---

## 3. ASKCOS v2 context_recommender — 합성 조건

| 항목 | 값 |
|---|---|
| 실행 스크립트 | `run_askcos.py` |
| 실행 방식 | Docker 컨테이너, CPU 이미지 직접 빌드 |
| 끝점 | `POST http://localhost:9901/api/v2/condition/FP` |
| 요청 항목 | `smiles`, `reagents`, `n_conditions` |
| 출력 | 후보별 성분 SMILES 목록, 온도, 점수, `amt` |

### 반드시 지킬 것

1. **`/health` → 공식 시험 입력 → 경로 단계** 순서로 부른다. 공식 입력이 안 되면 경로
   결과도 믿을 수 없다.
2. 원본 응답을 **그대로** 저장한다. 온도는 켈빈 그대로 둔다.
3. 서비스가 꺼져 있으면 상태 파일만 쓰고 끝낸다. **후보를 지어내지 않는다.**

### 해석 규칙

- **온도 단위는 켈빈이다.** 섭씨 = 켈빈 − 273.15. 바꾼 값을 쓰더라도 켈빈을 함께 남긴다.
  보고서에서 가장 자주 나오는 실수다.
- **`score` 는 성분별 점수의 곱이다. 수율이 아니다.**
- **`amt` 는 단위가 정의되어 있지 않다. 쓰지 않는다.**
- 성분 표기가 Parrot 과 다를 수 있다(예: 공유 결합형 `O=C(O[Cs])O[Cs]`). 같은 PubChem
  CID 로 묶되 표기 차이를 적는다.

---

## 4. Parrot — 합성 조건

| 항목 | 값 |
|---|---|
| 실행 스크립트 | `run_parrot.py` + `parrot_windows_adapter.py` |
| 환경 | `parrot39` (Python 3.9, torch 1.13.1+cpu, transformers 4.18.0) |
| 체크포인트 | `Parrot_train_in_USPTO_Condition_enhance` |
| 설정 | `configs/config_inference_use_uspto.yaml` |
| 입력 | 반응 SMILES 한 줄씩 (`반응물.반응물>>생성물`) |
| 출력 | CSV. 반응마다 15개 후보, 칸은 `catalyst1, solvent1, solvent2, reagent1, reagent2`, `scores` |

### 반드시 지킬 것

1. **성공 여부를 종료 코드가 아니라 출력 CSV 의 완성도로 판단한다.** Windows 에서 정상
   종료 뒤 죽는 일이 있다.
2. **출력의 반응 SMILES 표기가 입력과 다르다.** Parrot 이 정규화하고 반응물 순서를 바꾼다.
   단계 ↔ 출력 표기 대응을 `parrot_step_map.json` 에 남긴다.
3. 환경에 `sentencepiece` 가 있으면 import 중 죽는다. 넣지 않는다.
4. `pandarallel` 은 Windows 에서 저장소의 전역 함수를 찾지 못한다. 어댑터가 직렬 `apply`
   로 바꾼다. 저장소는 고치지 않는다.

### 해석 규칙

- **공개 USPTO 설정은 온도를 예측하지 않는다**(`use_temperature: false`). 설정값을 읽어
  기록하고, 온도 칸이 보이더라도 온도 예측으로 쓰지 않는다.
- **`scores` 는 빔 탐색의 순위 점수다.** 음수이고 수율이 아니다.
- **1위를 그대로 믿지 않는다.** 보티옥세틴 2단계에서 1위가 용매 물 하나였고, 화학적으로
  타당한 조합은 3위에 있었다. 최소 3위까지 보고 화학적으로 검토한다.
- 빈 칸은 "그 자리에 성분이 없다"는 뜻이지 결측이 아니다.

---

## 5. Yield-BERT (rxn_yields) — 산출율

| 항목 | 값 |
|---|---|
| 실행 스크립트 | `run_yieldbert.py` |
| 환경 | `yieldbert` (Python 3.10, transformers 4.46.3, setuptools 80.10.2) |
| 체크포인트 | `trained_models/buchwald_hartwig/FullCV_01_split_2768/` |
| 학습 데이터 | Dreher–Doyle Buchwald–Hartwig (`Dreher_and_Doyle_input_data.xlsx`) |
| 학습 반응 종류 | **C–N 짝지음 (Buchwald–Hartwig) 한 가지** |
| 학습 입력 형식 | 아민은 **4-메틸아닐린 하나로 고정**. Pd 전구체·리간드·염기·첨가제가 항상 포함. 성분 6개 이상 |

### 반드시 지킬 것

1. **저자들의 분할을 그대로 쓴다**(`FullCV_01`, 2768 지점, 학습 `iloc[:2767]`,
   평가 `iloc[2767:]`). 행이 겹치지 않음을 확인하고 기록한다.
2. 라벨 정규화를 되돌린다: `예측 % = 출력 × 학습표준편차 + 학습평균`. 학습 집합에서 구한
   평균·표준편차를 쓴다.
3. `max_seq_length` 를 체크포인트의 `model_args.json` 에서 읽는다(300).
4. **토크나이저를 다른 것으로 바꾸지 않는다.** `rxnfp.tokenization.SmilesTokenizer` 를
   못 쓰면 **거부하고 멈춘다**. 조용히 바꾸면 결과가 달라진다.
5. 학습 범위 안 대조군을 함께 돌려 모델이 제대로 작동하는지 보인다.

### 적용 판정 기준 (셋 다 본다)

| 기준 | 내용 |
|---|---|
| `reaction_type_in_domain` | 형식적 결합 변화가 C–N 생성 + C–할로젠 절단인가 |
| `input_schema_match` | `[Pd]` 가 있는가, 학습의 고정 아민이 있는가, 성분이 6개 이상인가 |
| 유사도 | 학습 데이터와의 최대 Morgan/Tanimoto |

`applicable = reaction_type_in_domain and input_schema_match`.
적용 불가면 `accepted_yield_percent` 는 비우고 `result_source` 를 `diagnostic_only` 로 둔다.

**반응 종류가 맞아도 입력 구성이 다르면 적용 불가다.** 보티옥세틴 2단계가 그 경우다.
이것을 "반응이 달라서 못 쓴다"로 적으면 틀린 설명이 된다.

---

## 6. DRFP + 랜덤 포레스트 — 산출율

| 항목 | 값 |
|---|---|
| 실행 스크립트 | `run_drfp.py` |
| 입력 형식 | `반응물 . 용매 . 염기 >> 생성물` |
| 지문 | `DrfpEncoder.encode(n_folded_length=2048, radius=3, rings=True, include_hydrogens=True)` |
| 회귀 | `RandomForestRegressor(n_estimators=1000, random_state=42)`, train+valid 로 학습 |

**DRFP 자체는 지문을 만드는 도구다. 수율을 내는 것은 함께 학습시킨 랜덤 포레스트다.**
보고서에서 "DRFP 가 수율을 예측했다"로 적지 않는다.

### 반드시 지킬 것

1. 저장소의 공식 스크립트와 **같은 설정**을 쓴다. 지문 길이, 반지름, 고리·수소 포함 여부가
   달라지면 수치가 달라진다.
2. 트리별 표준편차는 **모델 내부의 흔들림**이지 신뢰구간이 아니다. 그렇게 적는다.
3. 경로 입력에 용매와 염기가 없으면 입력 형식이 맞지 않는다. **적용 불가**로 둔다.

### 학습 데이터에 대해 반드시 함께 적을 것

`dataset_audit()` 가 `az_no_rdkit.csv` 를 직접 읽어 확인한 것이다.

- 750행 중 고유 반응 551개. 199행이 중복. 한 반응이 최대 10회까지 나온다.
- 같은 반응이 서로 다른 수율로 기록되어 있다(표준편차 평균 11.54 %p, 최대 차이 84.63 %p).
- 공식 분할은 행 번호로는 겹치지 않지만 **반응 SMILES 58개가 train 과 test 양쪽에** 있다.
  test 225행 중 74행(32.9 %)이 그렇다.
- `encode_az_reactions.py` 는 validation 을 train 에서 다시 뽑는다.

같은 지문이 크게 다른 수율에 대응하므로 **데이터가 샜는데도 R² 가 0.23 에 머문다**.
낮은 성능을 모델 탓으로만 적으면 틀린 설명이 된다. 분할은 **바꾸지 않았다**. 공식 분할을
그대로 쓰고 문제를 기록만 한다.

---

## 7. 모든 모델에 공통으로 적용할 것

1. **실행 상태와 적용 상태를 나눈다.**
   실행: `success / partial / failed / not_run`
   적용: `applicable / uncertain / not_applicable / not_evaluated`
   돌아갔다는 것과 쓸 수 있다는 것은 다르다.
2. **모든 출력에 `result_source` 를 붙인다.** `model_inference` 와 `diagnostic_only` 를
   구분한다.
3. **체크포인트와 학습 데이터의 SHA256 을 기록한다.** 맞지 않으면 지우지 말고 남긴다.
4. **run_id 와 실행 명령을 남긴다.** 다시 돌릴 수 있어야 한다.
5. **점수를 수율로 바꾸지 않는다.** 어떤 모델의 어떤 점수도 수율이 아니다.
6. **모델이 이름을 주지 않으면 이름을 지어내지 않는다.** 계산으로 정하고 근거를 적는다.
7. **API 키는 존재 여부만 기록한다.** 값을 파일에 쓰지 않는다.
