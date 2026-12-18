# 교수님 제공 예제 분석 (`ai_synthesis_final_project_example/`)

분석일 2026-12-15. 원본은 읽기만 했고 수정·삭제하지 않았다. 실행 검증은 스크래치 디렉터리에
복사한 사본에서만 했다.

예제 폴더는 압축 없이 이미 풀려 있었고, 과제 설명과 달리 한 단계 더 들어가 있다.

```
ai_synthesis_final_project_example/ai_synthesis_final_project_example/
```

내용 구성은 과제 설명과 같다(README, skill/, results/propranolol/, report/).

## 0. 가장 중요한 발견

예제 README가 직접 밝힌 내용이다. 보티옥세틴 작업의 기대치를 여기에 맞춰야 한다.

> 기본 설정(USPTO 정책, ZINC 재고)의 최상위 경로는 1단계였고 재고에서 완성되는 다단계 경로가
> 없었다. 이 예시의 2단계 경로는 RDKit 반응 템플릿을 섞은 혼합 정책과 에피클로로히드린 재고
> 기록 1건을 추가한 탐색의 결과다.

`raw/aizynth_plain_summary.json`이 이를 뒷받침한다.

| 항목 | 기본 설정 실행값 |
|---|---|
| `number_of_routes` | 106 |
| `number_of_solved_routes` | 49 |
| `number_of_steps`(최상위) | 1 |
| `multistep_solved_route_indices` | `[]` (빈 배열) |
| `maximum_solved_depth` | 0 |

즉 **교수님 예제조차 기본 설정으로는 다단계 경로를 얻지 못했다.** 프로프라놀롤처럼 잘 알려진
약물에서도 그랬으므로, 보티옥세틴에서도 같은 상황이 나올 수 있다고 보고 기본 실행 결과를
`aizynth_plain_summary.json`에 그대로 보존하는 설계가 필수다.

또 기본 실행의 최상위 1단계 경로가 제시한 전구체는
`CC(C)N1CC(O)C1`(1-이소프로필아제티딘-3-올) + `Oc1cccc2ccccc12`(1-나프톨)이다. 두 전구체 모두
ZINC에 있다고 기록되었으나, 이는 템플릿이 제안한 형식적 분해이며 구매 가능이나 실험적 타당성을
뜻하지 않는다. 예제는 이 경로를 채택하지 않고 별도 탐색 결과를 채택했다.

## 1. 파일별 분석

### `README.md`

- **역할** 예제의 출처와 범위를 밝히는 문서. 평가 기준이 아니라 "형식 예시"임을 명시한다.
- **재활용** 후처리 실행 명령 4줄을 그대로 쓸 수 있다.
- **재현성 영향** 모델 실행 코드는 예제에 들어 있지 않다고 명시한다. 즉 `run_aizynthfinder.py`
  등 6개 모델 실행 스크립트는 **전부 새로 구현해야 한다.** 후처리 4개만 제공된다.

### `skill/synthesis-report/SKILL.md`

- **역할** 입력 규칙, 작업 폴더 구조, 10단계 절차, 모델 6종의 입력·실행·출력·해석 주의,
  수율 적용 판정, 보고서 7절 구성, 문체 규칙, 실패 처리, 완료 점검을 담은 지침.
- **그대로 재활용** 절차 뼈대, 보고서 절 구성, 문체 규칙, 수율 적용 판정 2조건, 모델 저장소 표.
- **수정 필요** 작업 폴더 설명에 `failures.md`, `logs/`, `extra/`가 빠져 있다(본문 "실패했을 때"와
  8절에는 등장하는데 폴더 그림에는 없다). 환경 진단, 모델 설치 방법, 하네스별 실행 원칙,
  재현성 검증 절차 항목이 없다.
- **하드코딩** 없음. 입력 예시로 프로프라놀롤을 들 뿐 규칙 자체는 물질에 무관하다.
- **중요 해석 규칙(반드시 승계)**
  - ASKCOS `temperature`는 켈빈. °C = K − 273.15.
  - ASKCOS `amt`는 단위 미정의 → 쓰지 않는다.
  - ASKCOS `score`는 시약 점수의 곱이며 수율 아님.
  - Parrot `scores`는 빔 서치 순위 점수이며 수율·확률 아님. 공개 USPTO 설정은 온도 예측 없음.
  - AiZynthFinder 정책 확률·경로 점수는 수율 아님. 템플릿 분류 라벨은 실제 반응과 다를 수 있음.
  - 단계 수율을 곱한 전체 수율이나 수율 기반 경로 순위를 만들지 않는다.

### `skill/synthesis-report/scripts/collect_results.py` (15,566 B)

- **역할** `raw/`의 모델 원본 출력을 읽어 `summary.json`과 `tables/*.csv` 4개를 만든다.
- **입력** `input.json`, `names.json`, `raw/` 11개 파일 중 10개
  (`model_versions.json`은 없으면 빈 dict).
- **출력** `summary.json`, `tables/{route_steps,conditions_top3,yields,model_checks}.csv`.
- **그대로 재활용 가능** 온도 K→°C 변환, 수소화물+물 충돌 검사, 정책 확률 반올림,
  중간체/재고 표기 로직, 이름 누락 추적(`names_missing`), Yield-BERT 대조군 순위 역전 검사,
  표 4종 생성 로직. **검증 완료: 교수님 원본과 바이트 단위로 동일한 출력을 재현했다.**
- **수정이 필요한 부분**
  1. `raw/` 파일이 하나라도 없으면 `FileNotFoundError`로 죽는다. Phase 1처럼 일부 모델이
     실패한 상태를 표현할 수 없다. → 모델별 누락을 `not_run`/`failed` 상태로 받아들이도록
     범용화가 필요하다.
  2. `names.classes[st["supported_reaction_class"]]`는 `names.json`에 반응 유형이 없으면
     `KeyError`. 화합물은 누락을 허용(`names.missing`)하는데 반응 유형은 허용하지 않아
     비대칭이다.
  3. `zip("ABC", yb["held_out_in_domain_controls"])`는 대조군이 4개 이상이면 조용히 잘린다.
  4. `reasons`는 `route_step_results[0]`의 사유만 가져온다. 단계마다 적용 판정 사유가 다르면
     첫 단계 것만 보고된다.
  5. `assert ask["status"] == "real_inference"`는 좋은 무결성 장치다(유지). 다만 ASKCOS를
     실행하지 못한 경우를 표현할 길이 없다.
  6. `reported_yield_percent`는 Yield-BERT → DRFP 순으로 우선한다. 두 모델이 모두 적용
     가능할 때 어느 쪽을 쓰는지 근거가 코드에만 있다.
- **하드코딩** 물질별 하드코딩은 없다. 다만 `HYDRIDES = {"[NaH]", "[Li][AlH4]"}`는 수소화물
  목록이 2종으로 고정이고, `WATER = "O"` 표기 한 가지만 본다.
- **재현성** 좋음. 표준 라이브러리만 쓰고 난수를 쓰지 않아 결정적이다.

### `skill/synthesis-report/scripts/make_figures.py` (8,293 B)

- **역할** `summary.json`으로 그림 3개 생성(경로 구조, 조건 성분 구조, Yield-BERT 대조 막대).
- **입력** `summary.json`. **출력** `fig1_route.png`, `fig2_conditions.png`, `fig3_yieldbert.png`.
- **그대로 재활용 가능** 한글 글꼴 탐색, `wrap`/`centered_lines` 텍스트 배치, 화살표 그리기,
  색상 팔레트(TEAL/NAVY/GRAY/PURPLE/RED), RDKit `Draw.MolToImage` 호출 방식.
- **수정이 필요한 부분(가장 많다)**
  1. **`fig_conditions`에 프로프라놀롤 전용 하드코딩이 있다.** `review_flags`가 있으면
     플래그 내용과 무관하게 `"충돌: 물 + 수소화나트륨"` 문자열을 찍는다(136행). 다른 물질에서
     다른 충돌이 나와도 이 문구가 나온다. → 실제 플래그 텍스트를 쓰도록 고쳐야 한다.
  2. `fig_route`의 캔버스 폭이 `3 * cw + plus_w + arrow_w`로 **반응물 2개를 전제**한다.
     반응물이 3개 이상이면 그림 밖으로 넘친다.
  3. `mol_image`는 SMILES 파싱 실패 시 `SystemExit`으로 **그림 생성 전체를 중단**한다.
     과제 요구("파싱하지 못한 성분은 사실을 기록하고 이미지를 임의로 생성하지 않는다")를
     만족하려면 해당 칸만 비우고 계속 진행해야 한다.
  4. `fig_conditions`는 `r["name_ko"]`를 직접 `join`한다. `names.json`에 없는 화합물이면
     `name_ko`가 `None`이라 `TypeError`. (`fig_route`는 `or comp["smiles"]` 처리가 있어 안전.)
  5. `st["products"][0]`만 그린다. 생성물이 2개 이상인 단계를 표현하지 못한다.
  6. `fig_yieldbert`는 `in_domain_controls`가 비면 빈 그래프를 만든다. Yield-BERT를 실행하지
     못한 경우 그림 자체를 만들지 않아야 한다.
  7. `plt.rcParams["font.family"] = "Malgun Gothic"` 고정. 비Windows에서 깨진다.
  8. `step_h = 430` 고정이라 성분 수가 많으면 다음 단계와 겹친다.
- **재현성** RDKit 버전에 따라 좌표 생성이 달라져 픽셀 단위 동일성은 보장되지 않는다.

### `skill/synthesis-report/scripts/check_numbers.py` (3,103 B)

- **역할** 보고서의 수치가 `results/` 파일에 실제로 있는 값인지 확인한다(근거 없는 수치 검출).
- **입력** `report.md`, `results/<이름>/`. **출력** 표준 출력 + 종료 코드(문제 있으면 1).
- **그대로 재활용 가능** 거의 전부. 소수 자릿수별 반올림 대조, 연도·URL·버전·이미지 경로 제외
  규칙이 잘 설계되어 있다. **검증 완료: 원본 보고서에서 "확인한 수치 45개, 근거를 찾지 못한
  수치 0개"를 재현했다.**
- **수정이 필요한 부분** 과제 요구인 "값–항목 연결 검증"은 없다. 지금은 숫자가 `results/`
  **어딘가에** 있기만 하면 통과한다. 예를 들어 1단계 수율을 2단계 수율 자리에 써도 통과한다.
  → 수치와 그 수치가 설명하는 항목(단계·모델·지표)의 연결을 확인하는 검사를 추가해야 한다.
- **하드코딩** 없음. 물질에 완전히 무관하다.
- **재현성** 결정적.

### `skill/synthesis-report/scripts/md_to_docx.py` (9,424 B)

- **역할** `report.md`를 `report.docx`로 변환한다.
- **입력** md 경로, 출력 경로. **출력** docx.
- **그대로 재활용 가능** 거의 전부. A4 여백, 한글 폰트(맑은 고딕) eastAsia 설정, 제목 스타일,
  표 열 너비 자동 계산(`line_width`/`column_widths`), 셀 음영, `cantSplit`,
  `keep_with_next`로 표·그림이 쪽을 넘지 않게 하는 처리까지 완성도가 높다.
- **지원 문법** `#`~`###`, 문단, `-`/`1.` 목록, 파이프 표, `![캡션](경로){width=cm}`,
  `**굵게**`, `` `코드` ``, `<!-- pagebreak -->`, 셀 안 `<br>`.
- **수정이 필요한 부분**
  1. 이미지 파일이 없으면 `python-docx`가 예외를 던지며 변환 전체가 중단된다.
  2. 표의 열 수가 행마다 다르면 `cells[i]`에서 `IndexError`.
  3. `###`까지만 지원한다(`####`는 문단으로 처리된다).
  4. 쪽수를 세지 않는다. SKILL.md의 "20쪽 이하" 점검은 수동이다.
- **하드코딩** 없음. 폰트 이름이 한국어 Windows 전제("맑은 고딕")인 점만 환경 의존적이다.
- **재현성** 결정적.

### `results/propranolol/` 데이터 파일

| 파일 | 역할 | 비고 |
|---|---|---|
| `input.json` | name, name_ko, smiles 3개 키 | 가장 단순한 스키마. `reason`은 없다 |
| `names.json` | `compounds`(SMILES→ko/en), `reaction_classes`(키→한글) | ASKCOS·Parrot의 표기 차이(`O[Na]` 대 `[Na+].[OH-]`)를 같은 한글 이름으로 잇는 설계가 핵심 |
| `step_notes.md` | 단계별 결합 변화 설명 + 검증 범위 | DOI/출처 링크를 단 형식. "미확인" 항목을 명시 |
| `raw/aizynth_summary.json` | 채택 경로 탐색 통계 | 혼합 정책 실행. `target_in_original_stock: false` |
| `raw/aizynth_plain_summary.json` | 기본 설정 실행 통계 | 위 0절 참조. 다단계 해 없음 |
| `raw/aizynth_route.json` | 채택 경로 트리 | `children`에 type=reaction/mol 교대. `metadata`에 policy_name·policy_probability·classification |
| `raw/aizynth_catalog_stock.json` | 추가 재고 기록 1건 | 출처 URL, 조회일, `not_in_original_zinc_snapshot: true`까지 명시 |
| `raw/route_reactions.json` | 정방향 단계 목록 | `forward_step`, `unique_reaction_id`(U1/U2), `forward_reaction_smiles`, `supported_reaction_class`, `retrosynthetic_depth` |
| `raw/askcos_raw.json` | 단계별 조건 후보 원본 | `status: "real_inference"`가 무결성 표식 |
| `raw/parrot_raw.csv` | top-15 조건 후보 | 첫 열은 첫 행에만 채우고 이후 빈칸(그룹 구분) |
| `raw/yieldbert_route_results.json` | 수율 원시 출력 + 적용 판정 | 체크포인트 SHA256, 토큰 수, 미지 토큰 수, 절단 여부까지 기록 |
| `raw/drfp_route_results.json` | 수율 원시 출력 + 최근접 학습 반응 | `nearest_training_binary_tanimoto` 상위 3건이 적용 범위 밖임을 보여 주는 근거 |
| `raw/drfp_heldout_metrics.json` | held-out 성능 | MAE 20.80 %p, R² 0.2315, 평균 기준 MAE 26.36 %p |
| `raw/model_versions.json` | 모델 6종 버전·커밋·체크포인트·실행 여부 | `executed` 불리언 |

**예제의 수율 결론**: 두 단계 모두 두 모델의 `applicable_as_yield_prediction`이 `false`이고
`applicable_route_step_count`가 0, `route_ranking_permitted`가 `false`다. 즉 예제는
**수율을 하나도 보고하지 못한 사례**다. 원시 출력(Yield-BERT 12.36 %, 25.03 %; DRFP 39.65 %,
31.81 %)은 진단값으로만 남겼다.

### `report/report.md`

- 7개 절 구성이 SKILL.md 표와 정확히 일치한다.
- 수치는 전부 `summary.json`/`tables/`에서 왔다(`check_numbers.py` 0건 실패로 확인).
- 그림 3개를 `![캡션](figures/figN.png){width=...}` 형식으로 넣는다.
- 면책 문구가 없고 한국어 평서문이며 한 문단이 짧다.

## 2. 회귀 테스트 결과 (Test A)

예제 사본에서 실행했다. 원본은 건드리지 않았다.

| 스크립트 | 결과 | 확인 내용 |
|---|---|---|
| `collect_results.py` | **통과** | 생성한 `summary.json`이 원본과 **바이트 단위 동일**. `tables/` CSV 4개 모두 동일 |
| `check_numbers.py` | **통과** | "확인한 수치 45개, 근거를 찾지 못한 수치 0개", 종료 코드 0 |
| `make_figures.py` | 보류 | RDKit·Pillow·matplotlib 필요. `core` 환경 구축 후 재실행 |
| `md_to_docx.py` | 보류 | python-docx 필요. `core` 환경 구축 후 재실행 |

두 스크립트가 Python 3.14.5(시스템 기본)에서도 그대로 돌아간다. 표준 라이브러리만 쓴다는
설명이 사실임을 확인했다.

## 3. 재현성에 영향을 주는 요소

| 요소 | 영향 | 대응 |
|---|---|---|
| 모델 실행 코드 부재 | 예제만으로는 재현 불가. 6개 모델 실행 스크립트를 새로 써야 함 | `run_*.py` 신규 구현 |
| 기본 설정으로 다단계 경로 없음 | 보티옥세틴도 같을 수 있음 | 기본 실행 결과를 반드시 별도 보존 |
| AiZynthFinder MCTS 확률성 | seed를 줘도 완전한 결정성은 보장되지 않음 | seed·반복수·시간제한을 전부 기록 |
| RDKit 버전별 좌표 생성 | 그림의 픽셀 동일성 미보장 | 버전을 기록하고 수치 동일성만 요구 |
| 한글 글꼴 경로 | 비Windows에서 그림 생성 실패 | 글꼴 후보에 경로 추가 |
| `raw/` 파일 전원 필수 | 모델 1개 실패 시 후처리 전체 중단 | 후처리를 누락 허용으로 범용화 |
| ASKCOS 포트 9901 | 서비스 버전마다 다를 수 있음 | 설정 파일로 빼기 |
| 시스템 Python 3.14 | RDKit·torch·AiZynthFinder 미지원 | 모델별 독립 환경(micromamba) |

## 4. 결론: 재활용 전략

- **그대로 쓴다**: `check_numbers.py`, `md_to_docx.py`, `collect_results.py`의 변환·검사 로직.
- **범용화해서 쓴다**: `collect_results.py`의 파일 필수 전제, `make_figures.py` 전반.
- **반드시 고친다**: `make_figures.py`의 `"충돌: 물 + 수소화나트륨"` 하드코딩,
  반응물 2개 전제, `SystemExit` 중단, `name_ko is None` 처리.
- **새로 만든다**: `check_environment.py`, `validate_input.py`, `run_pipeline.py`,
  `run_aizynthfinder.py`, `run_synthex.py`, `run_askcos.py`, `run_parrot.py`,
  `run_yieldbert.py`, `run_drfp.py`, 그리고 `check_numbers.py`의 값–항목 연결 검증.

변경 내용과 이유는 `docs/reuse_log.md`에 기록한다.
