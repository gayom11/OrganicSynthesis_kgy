# 재사용 코드 변경 기록

교수님 예제와 공개 저장소에서 가져온 코드를 어디서 가져와 무엇을 바꿨는지 적는다.
바꾼 이유와, 바꾼 뒤에도 원래 결과가 나오는지 확인한 방법을 함께 남긴다.

원본은 하나도 고치지 않았다. `ai_synthesis_final_project_example/` 아래 파일은 읽기만 했다.
회귀 시험은 임시 폴더에 복사본을 만들어 돌렸다.

---

## 1. 교수님 예제에서 가져온 스크립트

### 1.1 `collect_results.py`

- 원본: `ai_synthesis_final_project_example/.../skill/synthesis-report/scripts/collect_results.py`
- 사본: `skill/synthesis-report/scripts/collect_results.py`
- 표준 라이브러리만 쓰는 점, `summary.json` 과 네 개의 CSV 를 만드는 점, 켈빈을 섭씨로 바꿔
  함께 적는 점, 수소화물과 물이 같이 나오면 충돌로 표시하는 점은 그대로 두었다.

| 바꾼 곳 | 원래 동작 | 바꾼 동작 | 이유 |
|---|---|---|---|
| 원본 파일 읽기 | 10개 파일이 모두 있어야 하고 하나라도 없으면 `FileNotFoundError` 로 멈춘다 | `read_json_or_none` 으로 읽고, 없으면 해당 모델을 `not_run` 으로 적는다 | 모델 하나가 돌지 않아도 나머지 결과를 정리할 수 있어야 한다. 실패를 숨기지 않고 상태로 남긴다 |
| 반응 분류 이름 | `names.classes[...]` 가 없으면 `KeyError` | 없는 분류는 `reaction_classes_missing` 에 모아 적는다 | 물질이 바뀌면 분류 이름이 없을 수 있다. 이름을 지어내지 않는다 |
| 대조군 처리 | `zip("ABC", controls)` 라 네 번째부터 조용히 사라진다 | 개수 제한 없이 `A, B, C, D…` 로 이름을 붙인다 | 대조군 수를 늘려도 값이 사라지면 안 된다 |
| 적용 판정 근거 | `route_step_results[0]` 의 근거만 가져온다 | 단계마다 근거를 따로 적는다 | 단계별로 판정이 다를 수 있다 |
| 수소화물·물 목록 | 좁은 고정 목록 | 표기 변형(`[H-].[Na+]`, `[NaH]` 등)을 넓혔다 | 모델마다 같은 물질을 다르게 적는다 |
| Parrot 결과 대조 | 반응 SMILES 문자열이 똑같아야 찾는다 | `run_parrot.py` 가 남긴 `parrot_step_map.json` 으로 찾는다 | Parrot 이 반응 SMILES 를 정규화하고 반응물 순서를 바꿔 돌려준다 |
| 새로 더한 항목 | — | `reported_yield_available`, `total_route_yield_computed`, `route_validation` 요약, DRFP 데이터 점검 행 | 전체 경로 수율을 계산하지 않았다는 사실을 결과 파일에 명시한다 |

- 회귀 시험: 교수님 프로판올올 원본 입력으로 돌려 `summary.json` 이 **바이트 단위로 같고**
  CSV 네 개가 모두 같음을 확인했다.

### 1.2 `make_figures.py`

- 사본: `skill/synthesis-report/scripts/make_figures.py`
- 레이아웃, 색, 구조 그리기 방식, 켈빈과 섭씨 병기, 점수에 "수율 아님"을 붙이는 방식은 그대로다.

| 바꾼 곳 | 원래 동작 | 바꾼 동작 | 이유 |
|---|---|---|---|
| 조건 검토 문구 | `"충돌: 물 + 수소화나트륨"` 이라는 **고정 문자열**을 플래그 내용과 무관하게 출력한다 | 실제 `review_flags` 의 내용을 그대로 출력한다 | 프로판올올 전용 하드코딩이다. 다른 물질에서는 사실과 다른 문구가 그림에 박힌다 |
| 캔버스 폭 | `3*cw + plus_w + arrow_w` 로 반응물이 정확히 2개라고 가정한다 | 단계마다 칸 수를 세어 가장 넓은 줄에 맞춘다 | 반응물이 1개나 3개인 단계가 있다 |
| 생성물 | `products[0]` 만 그린다 | 생성물을 모두 그린다 | 생성물이 둘 이상인 반응이 있다 |
| SMILES 파싱 실패 | `SystemExit` 로 끝나 그림이 하나도 안 나온다 | 그 칸만 비우고 "구조를 그리지 못함"이라 적은 뒤 `unparsed_smiles.txt` 에 남긴다 | 성분 하나 때문에 전체가 멈추면 안 된다. 구조를 지어내지도 않는다 |
| 이름이 없을 때 | `r["name_ko"]` 를 바로 써서 `None` 이면 `TypeError` | 이름이 없으면 SMILES 로 적는다 | PubChem 에 없는 성분이 있다 |
| 긴 이름 | 띄어쓰기 단위로만 접어서 긴 이름이 그림 밖으로 넘친다 | 한 단어가 칸보다 길면 글자 단위로 쪼갠다 | 화합물 이름에는 띄어쓰기가 없는 긴 이름이 많다 |
| 대조군 그림 | 대조군이 없으면 깨진다 | 결과가 없으면 그 그림을 만들지 않고 몇 개를 건너뛰었는지 알린다 | 모델이 돌지 않은 경우가 있다 |
| 글꼴 | `"Malgun Gothic"` 고정 | 후보를 차례로 찾고 없으면 알려 준다 | 다른 환경에서도 돌아가야 한다 |
| 새 그림 | 3개 | `fig4_yield_applicability.png` 를 더해 4개 | 단계별 적용 판정을 한눈에 보이게 한다 |

- 회귀 시험: 프로판올올 복사본에서 **원본** `make_figures.py` 를 돌려 그림 3개가 나오는 것을
  확인했다. 캔버스 크기는 교수님 그림과 완전히 같고, 다른 픽셀은 1.15 %, 1.13 %, 3.89 %
  였다. 글꼴 래스터화와 RDKit 판 차이에서 오는 차이다.

### 1.3 `check_numbers.py`

- 사본: `skill/synthesis-report/scripts/check_numbers.py`
- 소수 자릿수에 맞춘 반올림 대조, 두 자리 이상 정수 대조, 연도와 URL 건너뛰기는 그대로다.

| 바꾼 곳 | 원래 동작 | 바꾼 동작 | 이유 |
|---|---|---|---|
| 연결 검사 | 없다. 수치가 results 어딘가에 있기만 하면 통과한다 | 문장이 말하는 항목과 수치가 놓인 항목이 맞는지 본다 | 과제가 요구하는 '값과 항목의 연결' 검사다. 온도를 수율 자리에 적어도 원래는 통과한다 |
| 금지 검사 | 없다 | `summary.json` 이 수율 보고 불가인데 본문이 경로 단계의 수율을 숫자로 제시하면 막는다 | 적용 불가 진단값을 수율로 제시하는 것을 막는다 |
| 출력 | 못 찾은 수치만 | 못 찾은 수치, 연결이 어긋난 수치, 금지된 제시를 나눠서 센다 | 어떤 종류의 문제인지 구분해야 고칠 수 있다 |

- 회귀 시험: 교수님 보고서 원본에 대해 **확인한 수치 45개, 문제 0건, 종료 코드 0** 으로
  예제와 같은 결과가 나왔다.
- 새 검사 시험: 일부러 틀린 문장 3줄을 넣은 사본에서 지어낸 수치 3개, 항목이 어긋난 수치
  1개(온도 `56.46` 을 수율로 적은 것), 금지된 수율 제시 1줄을 모두 잡았다. 학습 범위 안
  대조군의 실측·예측 수율을 설명하는 정상 문장은 잘못 잡지 않았다.

### 1.4 `md_to_docx.py`

- 아직 바꾸지 않았다. 원본 그대로 쓴다.
- 회귀 시험: 프로판올올 복사본에서 돌려 문단 52개, 표 7개, 이미지 3개, 표 행 31개로
  교수님 DOCX 와 **구조가 같고 문단 텍스트가 완전히 일치**함을 확인했다.
- 뒤에 고칠 것: 이미지가 없을 때와 표의 열 수가 들쭉날쭉할 때 멈추는 문제, `###` 보다 깊은
  제목을 다루지 못하는 문제.

---

## 2. 공개 저장소 코드

모델 저장소의 파일은 **하나도 고치지 않았다**. Windows 에서 돌지 않는 부분은 저장소 밖에
얇은 어댑터를 두어 해결했다. 어댑터는 모델, 체크포인트, 설정, 빔 설정, 입출력 형식을 바꾸지
않는다.

### 2.1 Parrot — `skill/synthesis-report/scripts/parrot_windows_adapter.py`

저장소의 `inference.py` 를 그대로 부르되 두 가지만 손본다.

1. `pandarallel` 의 `parallel_apply` 를 **같은 함수의 직렬 `apply`** 로 바꾼다.
   Windows 는 spawn 방식으로 작업자를 만들어 저장소의 전역 함수 `caonicalize_rxn_smiles` 를
   찾지 못하고 `NameError` 로 끝난다. 직렬로 돌려도 계산 결과는 같다.
2. 환경에 `sentencepiece` 가 있으면 경고만 한다. 실제 대응은 환경에서 제거하는 것이다
   (아래 2.2).

`rxn_yields` 의 `data.py` 는 파일 경로로 불러 저자들이 쓴 분할과 전처리를 그대로 쓴다.
복사하거나 고쳐 쓰지 않았다.

### 2.2 Parrot 실행 환경에서 `sentencepiece` 제거

`sentencepiece` 를 import 하면 Windows 에서 접근 위반으로 프로세스가 죽는다.
`transformers` 가 T5 토크나이저를 지연 import 할 때 불리고, `bertviz` 의 의존성으로 들어와
있었다. Parrot 은 BERT 토크나이저만 쓰므로 `parrot39` 환경에서 제거했다. 다른 환경은
건드리지 않았다.

### 2.3 SynthEx — `skill/synthesis-report/scripts/run_synthex.py` 안의 줄바꿈 대응

SynthEx 는 체크포인트의 sha256 을 `\n` 으로 끝나는 문자열에서 구하면서 저장은
`Path.write_text` 를 기본값으로 한다. Windows 에서는 `\n` 이 `\r\n` 으로 바뀌어 저장되므로
다시 읽은 digest 가 달라지고 `checkpoint digest mismatch` 로 멈춘다. 실제로 만들어진
`strategies.json` 의 줄바꿈 6개가 모두 CRLF 임을 확인했다.

대응은 실행 중에만 `Path.write_text` 가 줄바꿈을 바꾸지 않도록 돌려놓는 것이다. 저장소
파일은 고치지 않았고 내용도 바꾸지 않는다. 저장소에 보고할 만한 이식성 문제다.

### 2.4 설치 과정에서 내린 판 (환경 안에서만)

시스템 Python 과 PATH 는 건드리지 않았다. 아래는 모두 사용자 로컬 micromamba 환경 안에서만
바꾼 것이다. 자세한 내용은 `docs/installation_log.md` 에 있다.

| 환경 | 꾸러미 | 바꾼 내용 | 이유 |
|---|---|---|---|
| `aizynth` | pyarrow | 26.0.1 → 16.1.0 | pyarrow 가 NumPy 2.0 이상을 요구해 import 가 막혔다 |
| `aizynth` | onnxruntime | 1.26.0 → 1.19.2 | DLL 적재 실패. 1.19.2 에서 ONNX 정책 적재와 추론이 정상이다 |
| `yieldbert` | setuptools | 84.2.1 → 80.10.2 | `pkg_resources` 가 사라져 `rxnfp.tokenization` 이 import 되지 않았다 |
| `parrot39` | torch | 2.5.1 → 1.13.1+cpu | 저장소가 `torch.nn.functional._scaled_dot_product_attention` 을 쓴다 |
| `parrot39` | numpy, pandas | 1.26.4, 1.5.3 로 고정 | simpletransformers 0.63.6 과 맞춘다 |
| `core` | numpy | 2.4.6 → 2.2.6 | matplotlib 이 막대그래프를 그릴 때 C 수준에서 죽었다 |
| `core` | matplotlib | 3.11.2 → 3.9.4 | 위와 같은 문제를 좁히는 과정에서 함께 내렸다 |

`rxnfp` 와 `simpletransformers` 는 의존성 고정이 지나쳐(`scipy==1.4.1` 등) 그대로는 설치가
되지 않아 `--no-deps` 로 넣고 실제로 필요한 꾸러미만 따로 넣었다.

## Phase 2 (경로 분석)

| 재사용한 것 | 출처 | 어디에 썼나 | 바꾼 것 |
| --- | --- | --- | --- |
| `make_figures.py` 의 `font()`, `pick_mpl_font()`, `paste_mol()`, `centered_lines()`, `arrow()` 와 색 상수 | Phase 1 (이 프로젝트) | `make_route_figures.py` | 복사하지 않고 같은 규칙으로 다시 구현했다. 한글 글꼴 선택과 분자 이미지 배치 방식을 그대로 따랐다. |
| `check_numbers.py` | 교수님 예제 → Phase 1 확장 | Phase 2 의미 검사 추가 | 기존 세 검사(존재·연결·금지)는 그대로 두고 네 번째 검사(의미)를 더했다. 기존 동작은 바뀌지 않는다. |
| `route_reactions.json` 의 ASKCOS·Parrot 조건 예측 | Phase 1 실행 결과 | `assess_feasibility.py` 의 조건 연결, `phase3_reaction_list.json` 의 재사용 키 | 읽기만 했다. 모델을 다시 돌리지 않았다. |
| `yieldbert_route_results.json` 의 held-out 성능 | Phase 1 실행 결과 | `screen_yield_domain.py` 의 적용 범위 판정 | 읽기만 했다. |
| Dreher–Doyle Buchwald–Hartwig 학습 데이터 | 외부 저장소 `rxn_yields` | 학습 기질 범위 확인 | 읽기만 했다. 저장소를 바꾸지 않았다. |
| RDKit Contrib 의 SA score | RDKit 설치본 | `routelib.py` 의 합성 접근성 지표 | 읽기만 했다. |

### Phase 2 가 기존 파일에 한 변경

| 파일 | 변경 | 이유 |
| --- | --- | --- |
| `skill/synthesis-report/scripts/check_numbers.py` | Phase 2 의미 검사 추가, CLI 에 `--no-semantic` 추가 | 경로 수·반응 수 혼동, 점수를 수율로 제시 등을 잡기 위해. 기존 검사와 종료 코드 규칙은 유지했다. |
| `core` micromamba 환경 | `scipy`, `networkx`, `openpyxl` 설치 | 군집화·그래프·xlsx 읽기에 필요. 설치할 때마다 `numpy==2.2.6` 을 다시 고정해 Phase 1 의 matplotlib 충돌 수정을 지켰다. |

Phase 1 의 원본 결과 파일(`results/vortioxetine/raw/`)은 하나도 바꾸지 않았다.
해시는 `docs/phase2_baseline.md` 에 기록했다.
교수님 예제 폴더(`ai_synthesis_final_project_example/`, 31개 파일)는 건드리지 않았다.

## Phase 2 확장 (경로 export 제한 보완)

### 기존 파일에 한 변경

| 파일 | 변경 | 이유 |
| --- | --- | --- |
| `skill/synthesis-report/scripts/run_aizynthfinder.py` | `--max-export` 를 `--max-routes` 와 분리하고 기본값을 "자르지 않음"으로 변경. 경로 수를 네 가지 필드로 구분해 기록 | 저장 상한과 모델 설정이 같은 인자를 공유해, 모델이 모아 준 경로가 조용히 잘리고 있었다. 예전 동작은 `--max-export 50` 으로 그대로 재현된다 |
| `skill/synthesis-report/scripts/validate_routes.py` | 목표 분자 조회 경로에 `raw/aizynth_summary.json`, `raw/aizynth_routes_all.json` 추가 | Phase 1 요약 파일이 없는 폴더에서 목표 일치 검사가 조용히 생략되고 있었다. 가장 중요한 검증 항목이라 생략되면 안 된다 |
| `tests/route_analysis/test_route_analysis.py` | K 묶음 8개 추가 (51개 → 59개) | 위 두 수정이 되돌아가지 않도록 지킨다. 돌연변이 시험으로 실제로 잡는 것을 확인했다 |
| `docs/phase2_limitations.md` | 1절의 export 제한 원인 설명을 수정 | 원인을 AiZynthFinder 설정이라고 잘못 적었다. 실제 원인은 우리 실행 스크립트의 export 슬라이스였다 |

### 새로 만든 것

| 파일 | 용도 |
| --- | --- |
| `skill/synthesis-report/scripts/rank_without_redundant.py` | 상수 지표와 단계 수에 겹치는 모델 점수를 뺀 추가 순위. `score_routes.py` 의 계산 함수를 그대로 재사용하며 새 알고리즘을 만들지 않았다 |
| `results/vortioxetine_full/` | 전체 경로(359개) 재실행·재분석 결과. 기존 `results/vortioxetine/` 은 그대로 보존 |
| `docs/phase2_extension_summary.md` | 50개 결과와 전체 경로 결과의 비교 |

기존 Phase 1 원본(`results/vortioxetine/raw/`) 19개와 기존 Phase 2 결과
(`results/vortioxetine/route_analysis/`)는 변경하지 않았다. 검증기 수정 후
50개 분석을 다시 돌려 결과가 같음을 확인했다(대표 경로 R002, 전략군 5개, 고유 반응 47종).

## Phase 3 — 반응 조건 예측

### 그대로 재사용한 것 (변경 없음)

| 대상 | 쓰임 |
|---|---|
| `skill/synthesis-report/scripts/parrot_windows_adapter.py` | Phase 1 에서 만든 Windows 대응 어댑터를 그대로 호출. 모델·체크포인트·설정을 바꾸지 않았다 |
| Parrot 저장소와 체크포인트 | `outputs/Parrot_train_in_USPTO_Condition_enhance`, `configs/config_inference_use_uspto.yaml`. 재설치하지 않았다 |
| micromamba `parrot39` 환경 | Phase 1 구성 그대로. 재설치하지 않았다 |
| `routelib.py` | `setup_console`, `read_json`, `write_json`, `write_csv`, `canonical_reaction_smiles`, `environment_record`, `sha256_file` |
| `run_parrot.py` 의 실행 방식 | staging 폴더 구성, 어댑터 호출 인자, 출력 CSV 파싱 방식(`parse_output`)을 그대로 따랐다 |
| `consolidate_conditions.py` 의 후보 변환 | `run_parrot_batch.candidates_from_rows` 를 import 해 중복 구현을 피했다 |
| `analyze_routes.py` (Phase 2 파이프라인) | §17 사례 A 보조 검증에서 앞 50개 부분집합을 재분석할 때 그대로 사용 |
| `make_figures.py` 의 글꼴·색 규칙 | `pick_mpl_font` 방식과 TEAL/NAVY/GRAY/PURPLE/RED/AMBER 색을 따랐다 |

### 수정한 것

| 파일 | 수정 내용과 이유 |
|---|---|
| `prepare_next_phase.py` | 조건 예측 존재 여부의 근거를 `raw/route_reactions.json` 에서 `raw/parrot_raw.csv` 로 바꿨다. 앞 파일은 AiZynthFinder 가 고른 경로의 단계 목록이지 조건 예측 결과가 아니어서 엉뚱한 반응에 "예측 있음" 이 붙었다 (오류 P3-01) |
| `validate_phase3_inputs.py` | 산출물 경로를 `--output-dir/analysis/` 로 통일 (오류 P3-02) |
| `run_parrot_batch.py` 외 3개 | 재개 시 누적 실행 시간을 유지하도록 `cumulative_elapsed_seconds` 추가 (오류 P3-03) |

### 새로 만든 것

| 파일 | 역할 |
|---|---|
| `validate_phase3_inputs.py` | 입력 검증과 재사용 적합성 판정 |
| `run_parrot_batch.py` | 묶음 추론, 중단 후 재개, 실행 기록 |
| `consolidate_conditions.py` | 표준 스키마 통합, 처리 상태 부여, 반응 유형별 분석 |
| `review_condition_plausibility.py` | 규칙 기반 화학적 타당성 검토 |
| `link_route_conditions.py` | 경로 단위 조건 연결, 대표 경로 분석 |
| `make_phase3_figures.py` | 그림 12장 |
| `build_phase3_package.py` | Phase 4·5 입력, 보고서 근거 패키지 |
| `verify_phase3.py` | 내부 일관성 29개, 재현성 비교 |
| `run_phase3.py` | 8단계 오케스트레이터 |
| `tests/condition_prediction/test_condition_prediction.py` | 테스트 52개 |

### 보존 확인

Phase 1 원본 19개, 기존 Phase 2 결과(50개 분석) 61개, 전체 359개 분석 결과,
교수님 예제 31개를 변경하지 않았다. 작업 전 해시를
`docs/_snapshots/phase3_pre_hashes.json` 에 기록하고 종료 후 대조했다.

`results/vortioxetine_full/raw/` 에 Phase 1 의 `parrot_raw.csv` 와
`parrot_status.json` 을 복사했다. 원본은 `results/vortioxetine/raw/` 에
그대로 있으며 내용을 바꾸지 않았다.

## Phase 4 — 반응 수율 예측과 적용 범위 검증

### 재사용 (수정 없음)

| 대상 | 출처 | 용도 |
|---|---|---|
| `rxn_yields/rxn_yields/data.py` 의 `generate_buchwald_hartwig_rxns` | rxn4chemistry/rxn_yields | BH 평가셋의 반응 SMILES 생성 |
| `rxn_yields/data/Buchwald-Hartwig/Dreher_and_Doyle_input_data.xlsx` | 동일 | BH 평가 데이터 (Test1~4 분할 포함) |
| `rxn_yields/trained_models/uspto/` 체크포인트 8종 | 동일 | USPTO 모델 재확인 |
| `rxnfp.tokenization.SmilesTokenizer` | rxn4chemistry/rxnfp | USPTO 체크포인트 토큰화 |
| ReactionT5v2 모델 카드의 `ReactionT5Yield` 클래스 정의 | sagawa/ReactionT5v2-yield | 모델 구조 (forward 포함) |
| `drfp.DrfpEncoder` | reymond-group/drfp | 반응 유사도 계산 |
| Phase 3 `make_phase3_figures.py` 의 글꼴 설정과 `save()` 규약 | 이 프로젝트 | Phase 4 그림 일관성 |

### 외부 데이터 신규 확보

| 대상 | 출처 | 크기 | 용도 |
|---|---|---|---|
| `ORD.zip` | ReactionT5v2 README 가 가리키는 Google Drive | 233,136,954 바이트 | 학습 범위 감사, 독립 평가셋 추출 |

SHA-256: `05a999637c9e4a94673a6f8914e1b682cb7d90434fbc9678d296aa9285159c8b`
저장 위치: `C:/Users/KKY/AppData/Local/organic_synthesis_kgy/datasets/reactiont5_ord`
(프로젝트 디렉터리 바깥이다)

### 참고하되 그대로 쓰지 않은 것

| 대상 | 왜 그대로 쓰지 않았는가 |
|---|---|
| 모델 카드의 추론 예제 코드 | 패딩을 하지 않아 공식 저장소(`max_length=400`)와 결과가 다르다. 공식 저장소 쪽을 따랐다 |
| 모델 카드의 예시 출력값 19.1666 | 재현되지 않았다. 숨기지 않고 `smoke_test_results.json` 에 기록했다 |
| 모델 카드의 R² 0.947 | BH 미세조정 모델의 값이다. 범용 체크포인트의 성능으로 인용하지 않았다 |
| 공식 `prediction.py` 의 `except: pass` 가중치 적재 | 적재 실패를 삼킨다. `output_loading_info=True` 로 명시적으로 확인했다 |

### 신규 작성

| 파일 | 역할 |
|---|---|
| `scripts/run_reactiont5.py` | ReactionT5v2-yield 추론. 공식 전처리 구현, 원시·클리핑 출력 분리 저장 |
| `scripts/run_yieldbert_uspto.py` | USPTO 체크포인트 재확인. z 값만 저장하고 수율로 변환하지 않음 |
| `scripts/build_yield_inputs.py` | 대상 반응 입력 생성 (tier1/tier2/all x 조건 변형 2가지) |
| `scripts/extract_ord_eval_sets.py` | ORD test 분할에서 반응 유형별 평가셋 추출 |
| `scripts/audit_yield_dataset.py` | 학습 데이터 전수 감사, 중복 검사 |
| `scripts/compute_reaction_similarity.py` | DRFP 기반 최근접 이웃 분석 |
| `scripts/assess_yield_applicability.py` | 적용 범위 판정 (기준 선공개 후 적용) |
| `scripts/consolidate_yields.py` | 결과 정리, 경로 연결, 모델 비교 |
| `scripts/make_phase4_figures.py` | 그림 7개 |
| `scripts/build_phase4_package.py` | 보고서 근거 패키지 |
| `scripts/verify_phase4.py` | 내부 일관성 24항목 |
| `scripts/run_phase4.py` | 11단계 오케스트레이터 |
| `config/yield_prediction.yaml` | 설정 기록 |
| `tests/yield_prediction/test_yield_prediction.py` | 테스트 42개 |

### 기존 파일 수정

없다. Phase 1~3 의 스크립트와 결과를 하나도 고치지 않았다.
`SKILL.md` 에 20·21절을 덧붙이고 이 문서에 이 절을 덧붙인 것이 전부다.

### 보존 확인

| 묶음 | 파일 수 | 결과 |
|---|---|---|
| phase1_raw | 19 | 전부 동일 |
| phase2_50_analysis | 61 | 전부 동일 |
| phase2_full_raw | 13 | 전부 동일 |
| phase2_full_analysis | 62 | 전부 동일 |
| phase3_condition_prediction | 66 | 전부 동일 |
| professor_example | 31 | 전부 동일 |
| **합계** | **252** | **변경 0, 없어짐 0** |

### 환경 변경

없다. ReactionT5v2-yield 를 기존 `yieldbert` 환경에 패키지 추가 설치 없이
올렸다. 이 모델은 `tokenizer.json` 기반 `T5TokenizerFast` 를 쓰므로
sentencepiece 가 필요 없다.

---

# Phase 5 (문헌 및 특허 검증)

## 재사용한 기존 결과 (수정 없이 읽기만 함)

| 출처 | 쓰임 |
|---|---|
| `route_analysis/selected_routes.json` | 대표·대안·연구용 경로 식별 |
| `route_analysis/normalized_routes.json` | 각 경로의 단계와 반응 SMILES |
| `route_analysis/phase3_reaction_list.json` | 반응 ID 유효성 검사 |
| `condition_prediction/predictions/condition_predictions.json` | Parrot 후보 15개 |
| `yield_prediction/predictions/yield_predictions.csv` | ReactionT5 원시 출력, 채택 수율 |
| `yield_prediction/phase4_summary.json` | 적용 불가 판정 보존 확인 |
| `yield_prediction/analysis/dataset_audit.json` | ORD 중복 감사 결과 재사용 (재실행 안 함) |

## 재사용한 코드 규약

| 출처 | 재사용한 것 |
|---|---|
| `make_phase4_figures.py` | `setup_font()`, `save()`, 색상 상수 (TEAL/NAVY/GRAY/PURPLE/RED/AMBER/GREEN) |
| `build_phase4_package.py` | `report_evidence.json` 의 근거 항목 구조와 서술 규칙 패턴 |
| `check_numbers.py` | 의미 검사 함수 구조. Phase 5 검사 10종을 같은 방식으로 추가 |

## 수정한 기존 파일

| 파일 | 수정 내용 |
|---|---|
| `check_numbers.py` | `phase5_semantic_checks()` 추가 (검사 10종). `P4_LIT_ATTRIB` 를 Phase 4 검사 (a) 의 예외로 추가해 정당한 문헌 수율 오탐 제거 |
| `SKILL.md` | §22 문헌 및 특허 검증(실행 지침), §23 금지 사항 (43~56) 추가. 569 → 657줄 |

### SKILL.md 분리 (사용자 지적에 따른 수정)

처음에는 §22 에 상세 방법론을 전부 적어 153줄을 추가했다. SKILL.md 는 연구 기록이
아니라 새 물질이 입력되었을 때 실행할 지침서이므로 다음과 같이 나눴다.

| 내용 | 위치 |
|---|---|
| 실행 시점, 호출 방법, 출처 검증, 결과 해석, 검색 불가 시 처리 | `SKILL.md` §22~23 (87줄) |
| 상세 방법론 (등급 정의, 일치 수준 계산, 수율 종류, 패밀리 중복 등) | `references/literature_validation_methodology.md` (157줄) |
| 보티옥세틴 문헌·실험 결과 | `results/vortioxetine_full/literature_validation/` |
| 개발 과정, 오류 수정, 테스트 | `docs/` |

기존 `references/route_analysis_methodology.md` 와 같은 참조 방식을 따랐다.

### SKILL 이 약속한 동작을 코드에 반영

| 지침 | 구현 |
|---|---|
| 검증된 문헌 데이터가 있으면 재사용하고 검색을 반복하지 않는다 | `verify_sources.py` 가 기존 `source_verification.json` 이 모든 식별자를 덮으면 네트워크 호출을 건너뛴다. `--force` 로 강제 재확인 |
| 문헌 검색을 쓸 수 없으면 미검증 처리하고 보고서 생성을 계속한다 | `verify_sources.py` 는 전체 실패 시 `network_available: false` 와 처리 방침을 기록한다. `build_phase5_package.py` 는 검증 파일이 없어도 미검증으로 두고 계속 진행한다 |
| `docs/validation_and_corrections.md` | Phase 5 사례 P5-01~P5-04 추가 |

## 새로 작성한 코드

| 파일 | 역할 |
|---|---|
| `build_literature_evidence.py` | 조사한 출처와 실험 예시를 구조화. 화합물은 SMILES 로 적어 식별자 계산 |
| `match_literature_to_routes.py` | RDKit 으로 구조 일치 수준(A~U) 계산. 형성 결합 비교 포함 |
| `compare_conditions_to_literature.py` | Parrot 후보 15개와 문헌 조건의 성분 범주 대조 |
| `summarize_yield_evidence.py` | 모델 원시 출력 / 채택 수율 / 문헌 실험 수율을 분리해 종합 |
| `verify_sources.py` | Crossref 와 Google Patents 로 식별자 실존 확인, 패밀리 중복 검사 |
| `make_phase5_figures.py` | 그림 3장 |
| `build_phase5_package.py` | 표 A·B·C, 연구 질문 5개, 근거 8건, 모델 한계 6건, 요약 |

## 새 외부 호출

| 대상 | 용도 | 비고 |
|---|---|---|
| `api.crossref.org` | DOI 2건 실존·서지 확인 | 일반 클라이언트명만 전송. 개인정보 미포함 |
| `patents.google.com` | 특허 9건 원문 열람 및 실존 확인 | 공개 페이지. 우회 없음 |

## 보존 확인

Phase 1~4 결과와 교수님 예제는 Phase 5 시작 시점 해시(288개 파일)와 대조해 확인한다.
Phase 5 는 `results/vortioxetine_full/literature_validation/` 아래에만 쓴다.

---

# Phase 6 — SynthEx 교차 비교

## 새 실행 환경

| 항목 | 내용 |
|---|---|
| env | micromamba 사용자 로컬 `synthex` (신규 생성) |
| Python | 3.11.18 |
| 설치 도구 | uv 0.13.15 (conda-forge, `envs/synthex/Library/bin/uv.exe`) |
| 설치 명령 | `uv sync --python 3.11 --frozen --extra manuscript` |
| 기존 env 영향 | 없음. `core`/`aizynth`/`drfp`/`parrot`/`parrot39`/`yieldbert` 를 건드리지 않았다 |

`--frozen` 으로 `uv.lock` 을 그대로 적용했다. 설치된 버전이 README 기재값과 일치함을
확인했다: synthex 0.1.0, google-genai 1.75.0, aizynthfinder 4.4.1, rdkit 2023.9.6,
pydantic 2.13.4, pyyaml 6.0.3.

uv 자체는 README 가 검증한 범위(0.6.17~0.12.9)보다 최신인 0.13.15 다. `--frozen` 이
패키지 버전을 고정하므로 설치 결과에는 영향이 없었고, 이 편차를
`model_manifest.json` 에 기록했다.

## 재사용한 외부 코드

| 대상 | 출처 | 변경 |
|---|---|---|
| SynthEx 0.1.0 | `schwallergroup/synthex`, `submission` 브랜치, 커밋 `e4ff392e`, MIT | **수정 없음** |
| AiZynthFinder 4.4.1 자산 6종 | Phase 1 에서 내려받은 것 | 변경 없음. 경로만 참조 |

SynthEx 저장소 파일은 한 줄도 고치지 않았다. Windows 줄바꿈 결함(P6-01)은 외부
어댑터로 우회했다.

## 재사용한 Phase 2 코드

`compare_synthex_routes.py` 가 다음을 그대로 쓴다. 원본 수정 없음.

| 함수 | 출처 | 용도 |
|---|---|---|
| `MoleculeRegistry` | `routelib.py` | canonical SMILES 정규화 |
| `route_signature` / `route_hash` | `routelib.py` | 경로 전체 일치 판정 |
| `canonical_reaction_smiles` | `routelib.py` | 반응 단위 일치 판정 |
| `bond_changes_from_mapped_reaction` | `routelib.py` | 형성·절단 결합 계산 |
| `iter_nodes` / `leaf_mol_nodes` / `longest_linear_sequence` | `routelib.py` | 트리 순회와 지표 |
| `classify_bond_level` | `classify_reactions.py` | 두 모델에 같은 반응 분류 적용 |

**방향 인자 주의.** `bond_changes_from_mapped_reaction` 은 AiZynthFinder 표기를
전제해 `retro=True` 가 기본이다. SynthEx 는 정방향 표기라 `retro=False` 로 부른다.
이 구분을 빠뜨리면 반응 분류가 통째로 뒤집힌다. `docs/validation_and_corrections.md`
에 함께 적었다.

## 새로 작성한 코드

| 파일 | 역할 |
|---|---|
| `skill/synthesis-report/scripts/synthex_win_adapter.py` | Windows 줄바꿈 어댑터. 상류 미수정 |
| `skill/synthesis-report/scripts/run_synthex.py` | 범용 실행기. 실패 상태 9종 분류, 기존 결과 재사용, 비밀값 삭제 |
| `skill/synthesis-report/scripts/compare_synthex_routes.py` | 정규화·구조 검증·AiZynthFinder 교차 비교 |
| `config/synthex.yaml` | 실행 설정. 비밀값과 사용자별 절대 경로를 넣지 않는다 |

## 수정한 기존 파일

| 파일 | 변경 |
|---|---|
| `skill/synthesis-report/scripts/check_numbers.py` | Phase 6 의미 검사 (a)~(h) 와 `P6_*` 패턴 추가, `main()` 에 `p6` 로더 연결 |
| `docs/validation_and_corrections.md` | P6-01~P6-04 추가 |
| `docs/reuse_log.md` | 이 절 |

## 새 외부 호출

| 대상 | 용도 | 비고 |
|---|---|---|
| Gemini API (`generativelanguage.googleapis.com`) | SynthEx 의 전략·경로·Critic·Editor·분석 에이전트 | 사용자 승인 아래 `gemini-3.7-flash` 로 1회. 키는 저장소 바깥 `.env` 에만 두고 값은 어디에도 기록하지 않는다 |

사용자 이메일 등 개인 정보를 외부 요청에 넣지 않았다.

## 보존 확인

Phase 6 시작 시점에 Phase 5 기준 해시(288개 파일)와 대조했다.
`results/` 의 Phase 1~4 산출물과 교수님 예제 **259개가 모두 동일**했고 변경은 0건이다.
`docs/` 2건과 `SKILL.md` 1건의 차이는 Phase 5 에서 의도적으로 갱신한 결과다.

Phase 6 는 `results/vortioxetine_full/synthex_comparison/` 아래에만 쓴다.

---

## Phase 7 — MOPAC 양자화학 계산

### 새로 만든 코드

| 파일 | 역할 |
|---|---|
| `scripts/select_quantum_molecules.py` | 반응 레지스트리에서 계산 대상 분자를 고른다 |
| `scripts/prepare_mopac_structures.py` | RDKit ETKDG + MMFF94 로 초기 3D 구조를 만든다 |
| `scripts/run_mopac.py` | MOPAC 실행과 상태 분류 |
| `scripts/parse_mopac_outputs.py` | `.out` / `.aux` 파싱과 구조 검증 |
| `scripts/smoke_test_mopac.py` | 설치 후 smoke test |
| `scripts/build_phase_links.py` | 이전 단계 결과에서 반응별 연결 정보를 모은다 |
| `scripts/analyze_quantum_properties.py` | conformer 비교, 반응 자리 전하, 반응 엔탈피, 통합 표 |
| `scripts/make_quantum_figures.py` | 그림 4종 |
| `scripts/export_structures.py` | Phase 8/9 용 XYZ·SDF 내보내기 |
| `scripts/build_phase7_package.py` | 요약·증거·재현성 기록 |
| `scripts/run_phase7.py` | 전체 파이프라인 오케스트레이터 |
| `tests/quantum_chemistry/test_quantum_chemistry.py` | 검증 테스트 73개 |
| `references/quantum_chemistry_methodology.md` | 방법론 분리 문서 |

### 재사용한 기존 자산

| 재사용 대상 | 용도 |
|---|---|
| `route_analysis/reaction_registry.json` | X004/X009/X019 의 canonical SMILES. 구조를 새로 만들지 않았다 |
| `route_analysis/bond_change_analysis.json` | `mapped_reaction_smiles` 로 반응 자리 원자 대응표 작성 |
| `route_analysis/phase7_9_molecule_list.json` | Phase 2 가 지정해 둔 분자 4종을 Tier 2 로 합쳤다 |
| `literature_validation/.../reaction_literature_match.json` | 문헌 등급 인용 (변경하지 않음) |
| `synthex_comparison/.../strategy_to_reaction_mapping.json` | SynthEx 전략 인용 (변경하지 않음) |
| `literature_validation/baseline_hashes.json` | Phase 1~6 보존 검증 |
| micromamba `core` 환경 | RDKit, matplotlib 후처리. 새 환경을 만들지 않았다 |
| 한글 글꼴 폴백 코드 (`make_phase6_figures.py` 방식) | 그림의 한글 표시에 동일 방식 적용 |

### 수정한 기존 파일

| 파일 | 변경 | 이유 |
|---|---|---|
| `skill/synthesis-report/SKILL.md` | 742 → 850행. §26 양자화학 계산, §27 금지 사항 70~82 추가 | Phase 7 실행 지침 |
| `scripts/check_numbers.py` | Phase 7 의미 검사 12종, 금지 사항 열거 구역 인식 추가 | 보고서 검증 |
| `scripts/check_numbers.py` | `P4_LIT_ATTRIB` 에 `Phase 5`, `문헌 검증`, `Level A/B`, `확인`, `사례`, `확보` 추가 | 문헌 수율을 모델 예측 수율로 오탐하던 **기존 결함** 수정 |
| `docs/reuse_log.md`, `docs/validation_and_corrections.md` | Phase 7 기록 추가 | 기록 유지 |

### 새 환경

`micromamba create -y -n mopac -c conda-forge mopac=23.2.6` — **새 환경에만** 설치했다.
기존 환경(core, aizynth, drfp, parrot, parrot39, synthex, yieldbert)은 변경하지 않았다.

### 설계 결정 기록

- **최적화기를 `EF` 로 명시했다.** 지정하지 않으면 MOPAC 이 분자 크기에 따라
  EF 와 BFGS 를 자동 선택해, 큰 분자만 더 느슨한 기준으로 끝난다.
  비교 대상에 같은 조건을 적용하기 위한 변경이며 이유를 manifest 에 기록했다.
- **반응 엔탈피용 부산물(HBr, HCl)을 Tier 3 으로 분리했다.** 원자 2개 이하 분자는
  단독 전자구조 분석 대상이 아니지만 원자 균형에는 필요하다.
- **균형 반응식을 외부 JSON 으로 분리했다.** 처음에는 스크립트에 넣었으나
  범용 코드에 특정 물질 SMILES 를 하드코딩하지 않는다는 원칙에 어긋나 고쳤다.
- **HOMO/LUMO 공간 isosurface 렌더링 엔진을 만들지 않았다.** `.aux` 에 실제 궤도
  계수가 있지만, 새 렌더링 엔진 개발은 범위 밖이다. 대신 궤도 계수에서 얻은
  원자별 기여도를 제시하고 isosurface 라고 부르지 않았다.

---

## Phase 8 — EPI Suite 물성 추정

### 재사용

| 대상 | 출처 | 변경 |
|---|---|---|
| 분석 대상 분자 | Phase 7 `quantum_chemistry/phase8_input.json` | 없음. 구조를 새로 만들지 않았다 |
| `win32_gui.py` | Phase 8 에서 새로 작성 (Phase 9 에서 재사용) | - |

### 새 파일

| 파일 | 역할 |
|---|---|
| `scripts/win32_gui.py` | Win32 GUI 조작 공통 도우미 (물질에 무관) |
| `scripts/run_episuite.py` | 공식 BatchMode 메뉴로 모듈 4종 실행 |
| `scripts/parse_episuite.py` | `.OUT` 파싱 (실험값/예측값 분리) |
| `scripts/smoke_test_episuite.py` | benzene·toluene 기준 동작 확인 |
| `scripts/analyze_properties.py` | 등록부·비교·적용 범위 생성 |
| `scripts/make_property_figures.py` | 그림 2종 |
| `scripts/build_phase8_package.py` | 판정·요약·근거 묶음 |
| `scripts/render_property_tables.py` | 요약 문서의 물성 표를 결과 파일에서 재생성 |

### 설계 결정 기록

- **없는 CLI 를 만들지 않았다.** EPI Suite v4.11 에는 명령줄 인터페이스가 없다.
  각 모듈이 공식으로 제공하는 `Functions > BatchMode > Batch File Input using
  SMILES Strings` 메뉴(명령 ID 45)를 Win32 메시지로 호출했다.
- **EPI Suite 바이너리를 저장소에 넣지 않았다.** EPA 저작물이며 재배포·수정이
  허용되지 않는다. 설치 방법만 기록했다.
- **ASCII 전용 작업 폴더를 썼다.** 저장소 경로에 한글이 있어 EPI Suite 가 입력
  파일을 찾지 못했다. 입력을 ASCII 경로로 옮겨 실행하고 결과만 가져왔다.
- **구조 왕복 검증을 세 가지로 했다.** EPI Suite 는 입력 SMILES 의 고리 닫기
  번호를 다시 매기고 두 글자 원소 기호를 대문자로 바꿔 돌려준다. 문자열 비교만
  하면 다른 분자로 보인다. 정규화한 SMILES, 분자식, 분자량을 모두 맞췄다.
- **무기 화합물 2종(HBr, HCl)을 제외했다.** EPI Suite 의 유기물 추정 범위 밖이다.

---

## Phase 9 — Discovery Studio Visualizer 3D 구조 분석

### 재사용

| 대상 | 출처 | 변경 |
|---|---|---|
| 최적화 구조 | Phase 7 `quantum_chemistry/structures/export/` SDF | 없음. 좌표를 그대로 썼다 |
| 반응 부위 원자 | Phase 7 `reaction_site_summary.json`, `reaction_site_charge_analysis.csv` | 없음 |
| `win32_gui.py` | Phase 8 | 없음 |

### 새 파일

| 파일 | 역할 |
|---|---|
| `scripts/ds_analyze.pl` | DiscoveryScript 로 구조·결합·거리·표면 읽기 (헤드리스) |
| `scripts/run_ds_analysis.py` | Perl 실행 드라이버, DynaLoader 심 구성 |
| `scripts/analyze_ds_structures.py` | 구조 검증과 접근성 분석 |
| `scripts/ds_render.pl` | 클라이언트 안에서 이미지 저장 |
| `scripts/run_ds_render.py` | GUI 드라이버 |
| `scripts/make_structure_figures.py` | 그림 2종 |
| `scripts/build_phase9_package.py` | 판정·요약·근거 묶음 |

### 설계 결정 기록

- **설치를 고치지 않았다.** `PerlBinding` 등 XS 모듈의 DLL 이
  `auto/<Module>/<Module>.dll` 자리에 없어 DynaLoader 가 찾지 못했다.
  설치 폴더를 건드리는 대신 임시 작업 폴더에 심(shim) 트리를 만들어 해결했다.
- **MOPAC 좌표를 그대로 썼다.** Discovery Studio 가 다시 최적화하지 않도록 했고,
  좌표 최대 차이가 0.00 Å 임을 검증으로 확인했다.
- **방향족 인식 결과를 있는 그대로 적었다.** Discovery Studio 는 SDF 의 Kekulé
  표기를 유지했고 `aromaticBond` 를 0개로 읽었다. "방향족을 인식했다"고 쓰지
  않았다.
- **대체 그림에 실제 도구를 적었다.** 접근성 그림은 Discovery Studio 가 계산한
  수치를 matplotlib 으로 그린 것이다. `actual_tool` 에 둘 다 적었다.
- **얻지 못한 이미지를 얻었다고 쓰지 않았다.** 3D 화면 이미지는 사용자 조작
  항목으로 남기고 `handoff_manifest.json` 과 인계 문서에 절차를 적었다.

---

## Phase 10 — 통합

### 재사용

| 대상 | 출처 | 변경 |
|---|---|---|
| 보고서용 그림 7장 | Phase 2·3·5·7·8·9 의 기존 그림 | 없음. 다시 만들지 않았다 |
| `check_numbers.py` | Phase 2~7 | Phase 8~10 의미 검사 13종 추가, 기존 결함 3건 수정 |
| 전 단계 요약·근거 파일 | Phase 2~9 | 없음. 읽기만 했다 |

### 새 파일

| 파일 | 역할 |
|---|---|
| `scripts/build_integration.py` | 자료 점검·식별자·핵심 반응·모델 현황·근거 통합 |
| `scripts/build_report_package.py` | 그림·표 목록, 보고서 구성 계획, F1 그림 생성 |
| `scripts/build_evidence_package.py` | 핵심 수치, 한계, 미해결 항목 |
| `scripts/check_integrity.py` | 바뀌면 안 되는 원본의 해시 기록·대조 |
| `tests/fixtures/report_{bad,good}_phase*.md` | 검사기 자체 시험용 보고서 |

### 설계 결정 기록

- **새 결과를 만들지 않았다.** 모델 재실행, 재순위, 재계산을 하지 않았다.
  Phase 3 의 조건 예측 근거만 통합 단계에서 처음 만들었는데, 새 추론이 아니라
  이미 저장된 Parrot 출력을 읽어 적은 것이다.
- **판정이 없는 단계를 지어내지 않았다.** Phase 2·3 은 요약 문서에 GO 판정을
  적지 않았다. `not_recorded` 로 두고 사유를 함께 적었다.
- **그림 하나만 새로 만들었다.** F1(전체 파이프라인)은 기존에 없었다. 나머지
  일곱 자리는 기존 그림을 그대로 쓴다.
- **문서만 고쳤다.** `docs/phase8_summary.md` 의 물성 표가 유효숫자 3자리로
  반올림돼 원본과 어긋났다. 표를 결과 파일에서 재생성하는 스크립트를 만들어
  문서를 고쳤다. 원본 계산 결과는 건드리지 않았다.

## Phase 9 보강 — Discovery Studio 3D 화면 이미지 확보 (2026-12-16)

### 다시 쓴 것

| 대상 | 쓴 방법 | 다시 계산했나 |
|---|---|---|
| MOPAC 최적화 SDF 7종 | 그대로 열었다 | 아니다 |
| 반응 자리 원자 번호 | `reaction_site_accessibility.csv` 에서 읽었다 | 아니다 |
| 구조 검증·거리·표면적 | 손대지 않았다 | 아니다 |

**Phase 9 의 계산과 구조 분석은 하나도 다시 하지 않았다.** 새로 생긴 것은
화면 이미지뿐이다.

### 새로 만든 파일

| 파일 | 내용 |
|---|---|
| `skill/synthesis-report/scripts/ds_render.pl` | 분자 여러 개를 한 번에 처리하도록 고친 렌더 스크립트 |
| `skill/synthesis-report/scripts/make_dsv_figure.py` | 캡처 이미지를 보고서용 한 장으로 묶는다 |
| `results/.../structure_visualization/screenshots/M01~M07.png` | 사용자가 캡처한 3D 화면 이미지 7장 |
| `results/.../structure_visualization/figures/fig3_dsv_3d_structures.png` | 위 7장을 묶은 그림 (F9) |

### 고친 파일

| 파일 | 무엇을 |
|---|---|
| `build_integration.py` | 캡처 이미지를 `structural_visualization` 근거로 올린다. `visualization_id` 집계에 포함 |
| `build_report_package.py` | F9 추가. P9-F3 제외 사유를 실제 상태로 교체. "새로 만든 것 1" 하드코딩을 계산으로 |
| `build_evidence_package.py` | U1 을 `resolved` 로. L8 한계를 실제 상태로 |
| `check_integrity.py` | `phase9_screenshots` 묶음 추가 |
| `check_numbers.py` | 검사 (f) 를 원본 기반으로. SaveImage 허위 귀속 검사 추가 |
| `phase9_summary.json` | 판정 CONDITIONAL GO → GO (이력과 실패 기록 포함) |

### 설계 판단

- **작업 폴더를 임시 경로에서 영구 경로로 옮겼다.** 처음에는 작업 세션의 임시
  폴더에 두었는데, 그 폴더는 지워진다. ASCII 전용 경로를 쓴 이유는 그대로다.
- **반응 자리를 코드에 적지 않았다.** 작업 지시 파일을 원본 CSV 에서 만든다.
  보티옥세틴 값이 범용 코드에 들어가지 않는다.
- **캡처 이미지를 고정 묶음에 넣었다.** 손으로 각도를 잡은 것이라 다시 만들 수
  없다. 바뀌면 안 되는 자료다.
- **`figures/fig3` 는 새로 만든 그림이다.** 재사용이 아니다. 다만 이미지 자체를
  새로 만든 것이 아니라 이미 있는 7장을 자르고 배열했을 뿐이다.

---

# Phase 11 — Skill 최적화와 범용화

## 교수님 예제에서 가져온 것

### `md_to_docx.py` — **원본 그대로**

출처: `ai_synthesis_final_project_example/.../scripts/md_to_docx.py`
대상: `skill/synthesis-report/scripts/md_to_docx.py`

**한 글자도 고치지 않았다.** SHA-256 이 원본과 일치한다.
시험 `test_R2_변환기는_예제_원본_그대로다` 가 매번 해시를 비교한다.

고치지 않은 이유: 이 변환기는 교수님이 예제에서 실제로 돌려 확인한 것이다.
고치면 교수님 환경에서 결과가 달라질 수 있다. 부족한 기능(쪽수 세기)은
변환기를 건드리지 않고 **별도 도구**(`check_pages.py`)로 만들었다.

확인한 것: 예제 `report.md` 를 변환해 원본 `report.docx` 와 같은 구조를
얻었다 (문단 52, 표 7, 그림 3 — 모두 일치). 원본 `report.pdf` 는 6쪽이었다.

## 이 저장소의 코드에서 고친 것

### `run_pipeline.py` — 단계 묶음과 실행 모드

- 12단계 → **23단계**. 분석·추가 분석·보고서 근거 단계를 넣었다.
- 실행 모드 4가지 추가: `preflight`, `full`, `resume`, `report-only`
- 외부 프로그램 준비 상태 점검 추가 (환경 변수 5개)
- **고친 오류**: `mopac` 단계가 `python.exe` 없는 env 를 쓰고 있었다.
  `core` 로 옮겼다. 그대로 뒀으면 새 환경에서 이 단계가 실행되지 않았다.

### `build_integration.py` — 핵심 반응 선정

`KEY_REACTIONS = ["X004", "X009", "X019"]` 를 지우고 `pick_key_reactions()`
를 넣었다. 자료에서 세 기준으로 고른다 — 대표 경로가 쓰는 반응, 다른 모델과
공통인 반응, 문헌 근거가 있는 반응.

고른 결과가 **기존 기록과 정확히 일치**함을 확인했다. 일치하지 않았다면
경로 순위를 바꾼 것이 되므로 되돌렸을 것이다.

중간에 X001 이 나와서 원인을 찾아보니 대표 경로를 찾는 키 이름이 틀렸다
(`primary_route` → `selected_primary_route`). 고친 뒤 일치했다.

선정 사유를 `integrated_results.json` 의 `key_reaction_selection` 에 남긴다.

### `build_yield_inputs.py` — 수율 예측 우선 대상

`TIER1`, `ROUTE_OF`, `ROUTE_ROLE` 하드코딩을 지우고 `pick_tier1()` 을
넣었다. 경로 분석이 고른 대표·대안·연구 경로의 반응을 뽑는다.

산출물 7개가 기존과 **바이트 단위로 동일**했다.

### `build_evidence_package.py` — 대상 분자 찾기

`molecule_id == "M03"` 을 지우고 `_target_molecule()` 을 넣었다. 등록부의
역할 표기를 먼저 보고, 없으면 양자화학 등록부의 대상 SMILES 와 맞추고,
그래도 없으면 가장 무거운 분자를 쓴다.

값이 그대로임을 확인했다 — 추정 끓는점 425.93 °C, 추정 녹는점 174.64 °C.

### `make_structure_figures.py` — 반응별 색

`REACTION_COLORS = {"X004": ..., "X009": ..., "X019": ...}` 를 지우고
`reaction_colors()` 로 나오는 순서대로 매긴다.

그림을 다시 그려 PNG 가 **바이트 단위로 동일**함을 확인했다. SVG 는
타임스탬프와 matplotlib 내부 ID 만 달랐고 색 분포는 같았다.

### `classify_strategies.py` — 전략 해석 모듈 탐색

`TARGET_MODULES = ["strategy_vortioxetine"]` 를 지우고
`discover_strategy_modules()` 로 `strategy_*.py` 를 모두 찾는다. 각 모듈이
스스로 `applies_to()` 로 자기 물질인지 답하므로 엉뚱하게 붙지 않는다.

기존의 `applies_to()` 관문은 그대로 뒀다. 이미 올바른 설계였다.

### `validate_input.py` — 확인한 식별 정보 보존

확인하고도 버리던 분자식·분자량·InChIKey·염 형태·PubChem 대조 결과를
`input.json` 에 남기도록 했다.

**Phase 1 의 기존 `input.json` 은 고치지 않았다.** 원본이기 때문이다.
대신 읽는 쪽(`build_report_prompt.py`, `build_readme.py`)에
`_enrich_from_validation()` 을 넣어 같은 폴더의 `validation.json` 에서
읽게 했다. 둘 다 Phase 1 의 기록이라 값이 어긋나지 않는다.

### `check_integrity.py`, `render_integration_summary.py`, `make_dsv_figure.py`, `render_property_tables.py`

결과 폴더 경로를 `--results-dir`(또는 위치 인자)로 받도록 했다.
`check_integrity.py` 는 고정 묶음 목록을 결과 폴더 상대 경로로 바꿨다.

고친 뒤 고정 기준선 156개가 모두 그대로임을 확인했다.

`render_integration_summary.py` 의 핵심 반응 표도 `key_reaction_selection`
에서 읽도록 바꿨다. 선정 사유가 문서에 함께 나온다.

## 새로 만든 것

| 파일 | 하는 일 |
|---|---|
| `check_portability.py` | 범용 코드에 물질·계정·절대 경로가 박혔는지 |
| `check_references.py` | 문서가 가리키는 파일이 실제로 있는지 |
| `check_pages.py` | 변환한 보고서의 쪽수 (PDF·DOCX 기록·어림값) |
| `build_report_prompt.py` | Solar Pro4 작성 지시문 |
| `build_readme.py` | README 를 결과에서 다시 만든다 |
| `audit_skill_rules.py` | SKILL.md 규칙 감사와 옛 규칙 대조표 |
| `references/environment_setup.md` 외 7개 | SKILL.md 에서 갈라낸 상세 방법론 |
| `tests/skill_optimization/` | Phase 11 산출물 시험 29건 |

참고 문서 5개는 **옛 SKILL.md 의 절을 그대로 옮겼다.** 다시 쓰지 않았다.
다시 쓰면 뜻이 바뀔 수 있기 때문이다.

## Phase 12

| 가져온 것 | 쓴 곳 | 고친 것 |
|---|---|---|
| `md_to_docx.py` (교수님 예제) | DOCX 변환 | 고치지 않음. SHA-256 동일 |
| `_target_record` (`build_report_prompt.py`) | `build_opencode_package.py` | 가져다 씀. 복제하지 않음 |
| Word COM (`ComputeStatistics`) | `docx_to_pdf.ps1` | 새로 씀 |

### 새로 만든 것

| 파일 | 하는 일 |
|---|---|
| `build_opencode_package.py` | SKILL.md 전문 + 지시문을 한 파일로 합치고 실행 안내문을 만든다 |
| `verify_report.py` | 보고서 검사 + 변환 + 쪽수 판정 |
| `build_revision_request.py` | 문제를 Solar Pro4 수정 요청서로 만든다 |
| `docx_to_pdf.ps1` | Word COM 으로 PDF 변환, 쪽수 측정 |
| `tests/report_generation/` | 검증 도구를 검사하는 시험 11개 |

## Phase 12 — 2차 실행 (분량 수정 준비)

새로 만든 것:

| 파일 | 하는 일 | 고쳐 쓴 코드 |
|---|---|---|
| `scripts/section_pages.ps1` | Word 에서 절마다 시작 쪽 번호를 직접 읽는다 | `docx_to_pdf.ps1` 의 Word COM 열고 닫는 틀을 그대로 가져왔다. 거기에 `Range.Information(3)` 와 `OutlineLevel` 순회를 더했다. COM 해제는 `docx_to_pdf.ps1` 보다 강하게 했다(`ReleaseComObject` + `GC::Collect`). |
| `scripts/build_trim_request.py` | 잰 쪽수와 계획 쪽수를 견주어 절별 감축 요청서를 쓴다 | `build_revision_request.py` 의 출력 틀(머리말 → 항목 → '고치지 않을 것')과 `build_continuation_prompt.py` 의 묶음 저장 안내를 따랐다. 쪽수 어림 계산은 가져오지 않았다. Word 측정값을 쓴다. |

고친 것:

- `scripts/verify_report.py` — `check_references()` 가 등록부 CSV 의 식별자 열
  이름을 고정해 두어 실제 열(`doi_or_patent_number`)을 못 읽었다. 이름에
  `doi`/`patent`/`identifier` 가 들어간 열을 전부 보도록 바꿨다. 패밀리 이름은
  뺐다. 왜 고쳤는지는 코드 주석과 `validation_and_corrections.md` P12-09 에 적었다.
- `scripts/section_pages.ps1` — `$word.Quit()` 만으로 WINWORD 프로세스가 남아
  docx 를 붙잡았다. COM 참조 해제와 수거를 더했다.

그대로 쓴 것:

- `scripts/md_to_docx.py` — 교수님 예제에서 그대로 가져온 뒤 한 글자도 고치지
  않았다. 이번에도 고치지 않았다.
- `scripts/assemble_report.py` — 손대지 않았다. 11·12·13절이 한 파일에 들어와도
  `split_sections()` 가 절 번호로 쪼개 제자리에 넣었다.

### 4차 실행 뒤 고친 것

- `scripts/assemble_report.py` — 밑에 까는 보존본을 하나에서 전부로 바꿨다.
  `solar_pro4_part\d+_sections_*.md` 패턴에 맞는 파일을 모두 읽는다. 절
  하나를 덮어쓸 때 같은 파일의 다른 절이 사라지는 것을 막는다. 쪼개는
  함수 `split_sections()` 는 그대로 썼다.
- `scripts/build_trim_request.py` — `--emit-prompts` 를 더했다. 고칠 절의
  본문을 품은 묶음별 지시문을 쓴다. 쪽수·그림·철자 판정은 이미 있던 계산을
  그대로 쓰고, 절별로 갈라 적기만 한다.

### 5차 실행 뒤 고친 것

- `scripts/build_trim_request.py`
  - 쪽수 목표를 글자 수 목표로 바꿨다 (`char_budget()`). 쪽당 글자 수는
    측정값에서 구하고, 예산을 절마다 지금 길이에 비례해 나눈다.
  - 그림 한 장의 쪽수를 0.4 에서 0.53 으로 고쳤다 (측정 4점 맞춤). 그림
    폭 기본값 12cm 를 `FIG_WIDTH_CM` 으로 두었다.
  - 그림 번호를 나오는 차례대로 다시 매기게 하는 `plan_renumber()` 를
    더했다. 어느 그림인지는 파일 이름으로 가린다.
  - 한국어 자리에 끼어든 영어를 되돌리는 항목을 더했다. 앞뒤가 한글인
    것만 골라 파일 경로의 영어는 건드리지 않는다.
- `scripts/section_pages.ps1` — 그대로 썼다. 네 번 측정하는 데 다 이것을
  썼다.

### 6차 실행 뒤 새로 만든 것

| 파일 | 하는 일 | 고쳐 쓴 코드 |
|---|---|---|
| `scripts/find_duplication.py` | 절을 가로질러 닮은 문장을 찾아 뺄 후보를 적는다 | 절을 쪼개는 `split_sections()` 는 `assemble_report.py` 의 것과 같은 모양이다. 비교는 표준 라이브러리 `difflib.SequenceMatcher` 를 쓴다. 새 의존성을 들이지 않았다. |

고친 것:

- `scripts/build_trim_request.py` — `find_duplication.find()` 를 불러 절마다
  뺄 문장을 지시문에 적는다. 11절은 모으는 자리라 '없애라' 가 아니라
  '되풀이를 걷어내라' 로 적는다.

### Phase 12 — 8차 실행과 방식 전환

- `skill/synthesis-report/scripts/build_rewrite_request.py` 새로 작성.
  `build_trim_request.py` 의 글자 수 계산(`char_budget`)과 절 나누기
  (`split_report`)를 가져왔다. 바뀐 점은 두 가지다. 쪽수 대신 글자 수
  **범위**를 주고, 절을 그 역할(제목의 낱말)로 갈라 과학 내용이 든 절은
  가중치 0 으로 두어 아예 요청에서 뺀다.
- `skill/synthesis-report/scripts/page_fill.ps1` 새로 작성. 쪽마다 내용이
  어디서 끝나는지 Word COM 으로 읽는다. `section_pages.ps1` 의 COM 정리
  (`ReleaseComObject` + `GC.Collect`)를 그대로 가져왔다. WINWORD 가 남아
  파일을 쥐는 일을 막기 위해서다.
- `skill/synthesis-report/scripts/page_probe.ps1` 새로 작성. 쪽이 비는
  자리에 무엇이 있는지 문단 단위로 본다.
- `md_to_docx.py` 는 고치지 않았다. 표 묶음 설정을 의심해 시험할 때는
  스크래치패드에 사본을 두고 그 사본만 고쳤다.

### Phase 12 — 변환기 사본의 서식 조정

- `skill/synthesis-report/scripts/md_to_docx.py` 를 고쳤다. 교수님 예제
  안의 원본은 그대로다(SHA-256 `288dea406a714531…`, 동결 기준 통과).
  바꾼 값: 줄 간격 1.15 → 1.08, 문단 뒤 5 → 3pt, 제목 앞/뒤 14/6 →
  9/4pt, 좌우 여백 2.2 → 2.0cm, `keep_intro_with_next` 끔. 글자 크기와
  위아래 여백은 그대로. 파일 끝에 측정값과 함께 기록을 남겼다.
- `skill/synthesis-report/scripts/assemble_report.py` 에 `fix_image_paths`
  와 `fix_image_width` 를 더했다. 보고서가 저장되는 자리에서 그림이
  열리도록 경로를 맞추고, 폭을 `--figure-width`(기본 12cm)로 통일한다.
  본문은 그대로 둔다.
- `skill/synthesis-report/scripts/figure_caption_check.ps1` 새로 작성.
  그림과 그림 설명이 같은 쪽에 있는지 Word 로 확인한다. 9장 모두 같은
  쪽이다.

### Phase 12 — 그림 번호 검사

- `skill/synthesis-report/scripts/verify_report.py` 의 `check_images` 에
  번호 차례·겹침·누락 검사를 더했다. 반환값에 `numbers_out_of_order`,
  `numbers_duplicated`, `captions_without_number` 가 붙는다.
- `skill/synthesis-report/SKILL.md` F.5 에 그림 번호 규칙 두 줄을 더했다.
  줄바꿈은 원래대로 CRLF 다.
- `results/vortioxetine_full/skill_optimization/before_after_metrics.json`
  에 `skill_md.current` 를 더했다. Phase 11 의 `after` 는 그때의 측정값이라
  덮어쓰지 않았다.

## Phase 14 — 범용화 검증에서 고친 범용 코드

아세트아미노펜으로 end-to-end 를 돌려 드러난 결함만 고쳤다. 물질 전용
분기를 넣지 않았고, 보티옥세틴 결과는 사본에서만 재생성해 대조했다.
각 결함의 증상·원인·수정·검증은
`results/reproducibility_validation/acetaminophen/validation/issues_and_fixes.json`.

### 남의 물질 자료가 새 물질 폴더에 쓰이던 문제

- `build_literature_evidence.py` 에 `REGISTRY_SUBJECT` 선언과 `--target`
  인자, `subject_matches()` 를 더했다. 이 파일의 문헌·특허 등록부는 사람이
  보티옥세틴을 조사해 정리한 자료다. 대상이 다르면 자료를 쓰지 않고
  `status: not_applicable` 기록만 남긴다. 이름·InChIKey·RDKit canonical
  SMILES 로 대조하고, 대상을 모르면 참이라고 하지 않는다(`None`).
- `run_pipeline.py` 의 `literature` 단계가 `--target` 으로 대상 SMILES 를
  넘긴다.
- `build_phase9_package.py`·`make_structure_figures.py` 의 근거 출처 경로가
  `results/vortioxetine_full/...` 로 박혀 있던 것을 `rel_source()` 로 이번
  실행 폴더를 가리키게 했다.
- `build_phase4_package.py`·`run_mopac.py` 의 결론 문장에서 물질 이름을
  뺐다. `build_phase4_package.py` 의 판정 근거에 박혀 있던 714행·테스트
  42개·252개 파일을 자료에서 계산하게 했다.

### 끊겨 있던 단계 사슬

- `run_pipeline.py` 의 `OPTIONAL_STAGES` 에 `episuite_parse`,
  `episuite_analyze`, `episuite_figures`, `episuite_smoke`,
  `episuite_package`, `ds_analyze`, `ds_figures`, `ds_package` 를 더했다.
- `run_phase4.py` 에 `manifest`(새로 쓴 `build_yield_manifest.py`) 와
  `package`(`build_phase4_package.py`) 단계를 더했다.
- `mopac` 단계의 파일 이름을 `bond_change_analysis.json` 으로, `ds` 단계의
  스크립트를 `ds_analyze.pl` 로 고쳤다. `--reactions` 를 쉼표로 잇지 않고
  여러 값으로 넘긴다. 핵심 반응은 `pick_key_reactions()` 가
  `selected_routes.json` 에서 읽는다 — 없으면 빈 목록이고 지어내지 않는다.
- `episuite` 단계가 `--input-json quantum_chemistry/phase8_input.json` 을
  받는다.

### 없는 입력과 빈 값에 죽던 문제

- `build_phase8_package.py`·`build_phase4_package.py` 에 `load_opt()` 를
  더해 선택 입력이 없으면 '없다'는 사실과 사유를 적는다.
- `run_phase7.py` 에 `load_name_map()` 을 더해 평면 사전과
  `{"compounds":[...]}` 두 모양을 다 받는다. `analyze_quantum_properties.py`
  는 이름이 없으면 SMILES 로 대신한다 — 이름을 지어내지 않는다.
- `build_phase_links.py` 의 `jload()` 가 `None` 경로를 거른다.
- `make_structure_figures.py` 에 `num_or_none()`,
  `build_phase9_package.py` 에 `fmt_num()` 을 더했다. 4.0 Å 안에 비결합
  중원자가 없는 반응 자리는 값이 비어 있다. 작은 분자에서 실제로 그렇다.
  `'없음'` 으로 적고 **0 으로 바꾸지 않는다** — 거리가 0 이라는 뜻이 된다.
- `smoke_test_episuite.py` 에 `same_molecule()` 을 더했다. EPI Suite 가
  SMILES 를 제 표기로 다시 쓴다(고리 번호 재배정, 대문자화). 문자열 →
  대소문자 무시 → RDKit canonical 순으로 대조하고, 표기만 바뀐 것은
  `rewritten`, 진짜 다른 것은 `mismatched` 로 나눠 적는다.

### 검사 코드에 박혀 있던 전용 값

- `verify_phase4.py` 의 714·359·R004/R017/R005·>100 을 자료에서 계산하게
  했다. 보티옥세틴 사본으로 24/24 와 원래 수치를 그대로 재현했다.
- `consolidate_conditions.py` 에 `SPECIAL_TOKENS` 처리를 더했다. Parrot 이
  `[EOS]` 를 화학 성분 자리에 내놓는 일이 있다. 빈 칸으로 돌리고 사유를
  적되, 원본 출력은 `raw_row` 와 `parrot_predictions_full.json` 에 그대로
  둔다.

### 새 파일

- `skill/synthesis-report/scripts/build_yield_manifest.py` — 수율 추론
  기록을 만든다. 읽는 코드는 있었는데 쓰는 코드가 없었다.
- `tests/reproducibility/test_generality.py` — 위 결함들의 회귀 테스트 43개.
- `results/reproducibility_validation/acetaminophen/validation/hash_tree.py`,
  `build_phase14_artifacts.py` — 검증 산출물 생성. 읽기만 한다.

## Phase 15 — 최종 제출 준비에서 고친 범용 코드

GitHub 제출을 준비하며 범용 코드에서 찾은 것들이다. 새로운 분석은 하지
않았고, 기존 결과도 바꾸지 않았다.

### 1. `build_readme.py` — 공식 출처가 URL 이 아니면 링크로 적지 않는다

**증상.** README 의 모델 표에 `[출처](SynthEx (Gemini API 기반))` 같은
깨진 링크가 4개 나왔다. SynthEx, Parrot, Yield-BERT, ReactionT5v2-yield
네 건이다.

**원인.** 생성기가 `official_source` 값을 검사 없이 `[출처](%s)` 에
그대로 넣었다. 그런데 기존 결과 파일
`integrated_analysis/model_execution_manifest.json` 의 그 값 중 넷은
URL 이 아니라 설명 문구(`SynthEx (Gemini API 기반)`)나 저장소 약칭
(`rxn4chemistry/yield-bert`)이었다.

**고친 내용.** 값이 `http://` 나 `https://` 로 시작할 때만 링크로 적고,
아니면 글자 그대로 둔다. 그리고 공식 출처 URL 은 새 파일
`config/model_sources.json` 을 먼저 본다.

**왜 기존 결과를 고치지 않았나.** Phase 15 §1 이 기존 분석 결과 변경을
금지한다. 그래서 결과 파일은 그대로 두고, 출처 URL 만 따로 적는 파일을
새로 만들어 생성기가 그쪽을 우선하게 했다.

**URL 을 어디서 얻었나.** 짐작하지 않았다. 실제로 설치할 때 쓴 출처에서
확인했다.

| 모델 | URL | 확인 방법 |
|---|---|---|
| SynthEx | `github.com/schwallergroup/synthex` | `git remote get-url origin` |
| Parrot | `github.com/wangxr0526/Parrot` | `git remote get-url origin` |
| Yield-BERT | `github.com/rxn4chemistry/rxn_yields` | `git remote get-url origin` |
| ReactionT5v2-yield | `huggingface.co/sagawa/ReactionT5v2-yield` | HF 캐시 폴더 이름과 리비전 해시 |

**검증.** README 재생성 후 출처 10건 전부 `https://` 로 시작한다.
URL 이 아닌 것 0건.

### 2. `build_readme.py` — 물질 이름을 박지 않는다

**증상.** 내가 제출물·재현성 검증 절을 더하면서 `"보티옥세틴"`,
`"vortioxetine_synthesis_report.docx"`, `"acetaminophen"` 을 코드에
직접 적었다. `check_portability.py` 의 범용성 검사가 **문제 0건에서
8건으로 늘었다.**

이것은 Phase 14 가 통째로 다룬 바로 그 결함을, 고친 사람이 다시 집어넣은
경우다. 검사기를 돌리지 않았으면 그대로 제출될 뻔했다.

**고친 내용.** 보고서 파일을 이름으로 지목하지 않고 `report/` 와
`results/reproducibility_validation/` 아래에서 `*_synthesis_report.*`,
`*_validation_report.*` 꼴로 **찾는다.** 물질 이름은 결과 요약의
`target.name` 에서 가져오고, 설명 문구는 "최종 과제 보고서",
"재현성 검증 보고서" 처럼 물질과 무관하게 쓴다.

**검증.** 범용성 검사 **문제 0건** 으로 복귀. 검토 1건은 전부터 있던
`render_integration_summary.py` 의 기본값이다.

### 3. `build_readme.py` — 설치·제출물·재현성 검증 절 추가

교수님이 저장소를 복제한 뒤 바로 쓸 수 있도록 README 에 절을 더했다.
모두 결과 자료에서 값을 읽어 만든다.

- **설치**: `environments/*.requirements.txt` 를 훑어 환경 목록을 짓는다.
- **제출물**: 최종 과제 보고서와 재현성 검증 보고서를 **역할로 구분**해
  적는다. 추가 자료가 과제 본체를 대신하지 않는다고 명시한다.
- **다른 물질로 한 재현성 검증**: `phase14_summary.json` 에서 물질,
  판정, 쪽수, 결함 수, 시험 수를 읽는다.
- **CONDITIONAL GO 가 무슨 뜻인가**: 조건 4가지를 그대로 싣고, 넷 다
  고칠 수 있는데 안 고친 것이 아님을 밝힌다.

### 4. 새 코드

| 파일 | 하는 일 |
|---|---|
| `config/model_sources.json` | 확인된 공식 출처 URL 과 확인 방법 |
| `validation/prepare_submission_logs.py` | 실행 로그를 제출용으로 치환해 사본 생성 |
| `validation/reconcile_open_items.py` | 미해결 항목과 판정 조건 대조·분류 |

### 고치지 않기로 한 것

**제출 대상 66개 파일에 남은 로컬 사용자명과 절대 경로.** 41개가 동결된
보티옥세틴 결과, 18개가 Phase 14 결과다. 고치면 무결성 기준과 Phase 14
보존 검증이 깨진다. 코드 동작에는 영향이 없다(범용성 검사 문제 0건).
기록일 뿐 실행 의존성이 아니다. 사용자가 공개 저장소로 두기로 결정했고,
그 결정에 따라 사용자명과 대학명이 공개된다는 점을 함께 기록한다.

---

## 최종 보고서 보완 — 범용 코드에서 고친 것

사용자가 **본문 글꼴을 11pt 로 고정**하라고 지시했다. 그 전 설정은
10pt 였고, 그대로 11pt 로 올리면 기존 보고서가 20쪽에서 24쪽이 된다.
글자 크기를 되돌리는 대신 본문과 표를 줄여 19쪽에 맞췄다.

### 1. `skill/synthesis-report/scripts/md_to_docx.py`

글자 크기를 한 곳에서 정하도록 상수로 뺐다. 분량을 맞추려고 이 값을
줄이는 일이 없도록 주석으로 못 박았다.

```python
BODY_PT = 11.0          # 분량 맞추려고 줄이지 않는다
CAPTION_PT = BODY_PT - 1.0
TABLE_PT = BODY_PT - 1.0
TABLE_HEAD_PT = BODY_PT - 1.0
H2_PT = BODY_PT + 1.5
H1_PT = BODY_PT + 3.0
TITLE_PT = BODY_PT + 9.0
```

| 항목 | 전 | 후 | 왜 |
|---|---|---|---|
| 본문 | 10pt | **11pt** | 사용자 지시 |
| 표 안 글자 | 9pt | 10pt | 본문보다 2pt 작으면 균형이 깨진다 |
| 그림·표 설명 | 9.5pt | 10pt | 위와 같다 |
| Heading 2 | 11.5pt | 12.5pt | 본문 11pt 와 구분되지 않는다 |
| 문단 뒤 간격 | 3pt | 2pt | 쪽수를 줄이되 글자는 건드리지 않는다 |
| 제목 앞 간격 | 9pt | 7pt | 위와 같다 |

줄 간격 1.08, 위아래 여백 1.8cm, 좌우 여백 2.0cm 은 그대로다.

### 2. `tests/skill_optimization/test_skill_optimization.py`

`test_R2c` 가 `Pt(10)` 을 못 박고 있어 11pt 로 바꾸자 깨졌다. 시험의
목적(분량 때문에 글자를 줄이지 않았는지 본다)은 그대로 두고 기준값만
새 규약으로 바꿨다. 이름도 `test_R2c_본문_글자_크기는_11pt_로_고정이다`
로 바꿨다. 더해서 크기 사이의 관계를 검사한다.

- 표·설명 글자는 본문보다 작되 2pt 넘게 작지 않다
- 본문 < Heading 2 < Heading 1 < Title

`test_R2b` 는 사본과 교수님 예제 원본의 차이가 기록된 것뿐인지 본다.
상수로 빼면서 차이가 늘었으므로, 견줄 때 상수 블록을 떼고 원본의 숫자
표기로 되돌리도록 고쳤다.

### 3. `results/.../refinement/extract_report_tables.py`

표가 쪽수를 많이 먹었다. 측정해 보니 표 5개가 **7쪽**이었다. 9열짜리
표는 Word 에서 칸마다 줄바꿈이 생겨 한 쪽을 통째로 먹는다.

| 표 | 전 | 후 | 뺀 것 |
|---|---|---|---|
| 표 2 조건 | 9열 | 7열 | 반응 유형·문헌 수율 (표 4 에 있다) |
| 표 4 경로 비교 | 13행 | 10행 | 조건 후보 수(모두 15), 조건 검토 상태(표 2 에 있다), 타당성 검토(세 경로 같음) |

영문 코드값도 우리말로 바꿨다(`optimal` → 최적 전면, `dominated` →
열위). 표 2 주석은 5절 본문과 겹치는 문장을 덜어 냈다.

### 4. 새 코드

| 파일 | 하는 일 |
|---|---|
| `refinement/assemble_report.py` | 절 파일을 잇고 표 자리표를 실제 표로 바꾼다 |
| `refinement/check_invariants.py` | 압축하다 빠뜨린 것이 없는지 조립 전에 본다 |

`check_invariants.py` 를 만든 이유가 있다. 9절의 그림 6이 "그대로
두어라" 는 지시에도 삭제된 적이 있다. 그림 여덟 장이 제 번호·제 파일·
폭 11cm 로 제자리에 있는지, 표 자리표 세 개가 해당 절에만 있는지,
핵심 수치 27개와 핵심 서술 7개가 남아 있는지 검사한다.

### 5. 보고서 작성 방식

긴 지시문 하나로 열세 절을 한꺼번에 맡기면 세부 제약이 묻힌다. 실제로
글자 수 목표를 25~70% 넘겼고, 5절용 표 자리표가 1절에 들어가기도 했다.
**절 하나당 지시문 하나**로 바꾸고, 그 절의 현재 글을 지시문 안에 직접
넣어 파일을 뒤질 필요를 없앴다. 지울 문장과 목록을 하나씩 짚어 준
절은 목표의 ±6% 안에 들어왔다.

---

## Phase 16 — 보고서와 원시 기록을 맞춘 작업

연구를 새로 하지 않았다. 보고서가 원시 기록과 어긋나게 적은 곳을
원시 기록 쪽에 맞춰 고쳤다. 계산 결과와 순위, 판정은 건드리지 않았다.

### 1. 원시 기록을 다시 읽어 바로잡은 사실 세 가지

**(가) ASKCOS 가 조건을 낸 반응은 1건이 아니라 2건이다.**

보고서 5.3 이 "실제로 응답을 받은 반응은 X009 하나뿐" 이라고 적고
있었다. `raw/askcos_raw.json` 을 보면 Phase 1 에서 U1·U2 **두 건**을
요청해 **두 건 모두** 후보 3건씩 응답받았고 실패는 없다. 두 반응의
SMILES 는 Phase 2 확장 뒤 번호로 각각 **X009 와 X010** 이다.

함께 헷갈리기 쉬운 것이 하나 더 있다. Phase 3 의 "재사용 2건" 은
ASKCOS 가 아니라 **Parrot** 이다. `condition_predictions.json` 의
`reuse_source.source_file` 이 `raw/parrot_raw.csv` 다. 곧
357 = 355(새 Parrot 추론) + 2(Phase 1 Parrot 결과 재사용)이며,
이 2건이 X009·X010 인 것은 Phase 1 에서 함께 다룬 반응이기 때문이지
ASKCOS 때문이 아니다.

**(나) SynthEx 는 전략 비교에서 멈추지 않았다.**

보고서가 "전략 비교까지만 수행했고 전체 경로 검증 단계로 넘어가지
못했다" 고 적고 있었다. `raw/synthex_run/routes.json` 을 보면 경로
생성 단계까지 들어갔고 셋 중 하나는 실제로 경로를 만들었다.

| 전략 | 대응 반응 | 결과 |
|---|---|---|
| 1. Pd/Cu 촉매 C–S 교차 짝지음 | X004 | 503 실패 |
| 2. Pd 촉매 부흐발트-하트윅 아민화 | X009 | **경로 1건 생성 (1단계)** |
| 3. 이중 친핵성 치환 피페라진 고리 형성 | X019 | 503 실패 |

`completed_stages` 는 `strategies` 와 `routes` 둘뿐이고 Critic/Editor
검토와 말단 완성은 하지 않았다. 그러므로 파이프라인을 완료했다고도,
전략 비교만 했다고도 말할 수 없다. 둘 다 사실과 다르다.

**(다) X009 는 R005 의 구성 반응이 아니다.**

보고서 11절이 경로 비교(R004·R017·R005)와 반응 비교(X004·X009·X019)를
한 문장에 섞어, X009 가 R005 에 속한 것처럼 읽혔다. 반응
레지스트리에서 X009 의 `associated_route_ids` 는 R008·R009·R010 등
16개이고 그 안에 R005 는 없다. R005 의 구성 반응은 X006 과 X005 다.
X009 는 경로 대표가 아니라 **교차 모델 비교용으로 따로 고른 반응**이다.

### 2. 범용 코드에서 고친 것

| 파일 | 고친 것 | 왜 |
|---|---|---|
| `README.md` | 보고서 작성 절에 OpenCode·Solar Pro4 실행 명령 추가 | 저장소를 받은 사람이 본문을 누가 어떻게 쓰는지 알 수 없었다. 보고서 12절과 README 가 같은 절차를 가리키게 맞췄다 |
| `refinement/check_invariants.py` | 검사 항목 9종 추가, **금지 서술** 검사 신설 | 아래 참조 |

`check_invariants.py` 에 `FORBIDDEN` 목록을 새로 뒀다. 한 번 고친 틀린
서술이 다음 수정에서 되살아나는 일을 막는다. 지금 담긴 것은 셋이다.

- "응답을 받은 반응은 X009 하나" (ASKCOS)
- "전략 비교까지만 수행" (SynthEx)
- "연구용 경로 (X009" (경로와 반응 혼동)

이 검사가 실제로 일을 했다. 7절을 줄이는 과정에서 **그림 4가 통째로
삭제된 것을 조립 전에 잡았다.** 이전 판에서 그 줄을 글자 그대로
되돌렸다.

### 3. 검사기 오탐은 그대로 뒀다

`check_numbers.py` 가 최종 보고서에서 12건을 거른다. 확인해 보니 모두
한 줄만 보는 검사기가 단서를 놓친 경우로, 걸린 문장이 실제로는 그
해석을 부정하고 있다. 자세한 대조는 `docs/phase11_limitations.md` 에
적었다. **기준을 느슨하게 바꾸지 않는다.** 근거를 찾지 못한 수치는
0개, 수율 보고 금지를 어긴 문장도 0개다.

### 4. 보고서에 더한 것

9절에 물성 추정값의 **합성 맥락 해석**을 더했다. 값을 더 늘어놓은 것이
아니라 이미 있는 값을 읽어 준 것이다. 상온 상태 추정, 상태 차이가
취급·분리에 줄 수 있는 영향, 끓는점·증기압과 휘발성, 녹는점 추정의
불확실성이 상태 판정을 흔든다는 점, log Kow·용해도와 용매 선택,
유리 염기와 염 형태의 구분을 다룬다.

여기에는 쓸 수 있는 선이 분명하다. 추정 녹는점을 측정값처럼 쓰지
않고, 추정 끓는점을 증류 조건처럼 쓰지 않으며, 반응 온도가 예측되지
않았으므로 특정 온도의 상태를 확정하지 않고, 유리 염기 값을 염
형태에 옮기지 않는다. 실험값이 있는 유일한 분자 피페라진에서 추정
녹는점이 약 99 °C 빗나갔다는 사실을 함께 적어, 상태 구분이 잠정적인
판단임을 드러냈다.
