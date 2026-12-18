# 아세트아미노펜 합성 분석 보고서 작성

당신은 이 보고서의 **본문을 쓰는 사람**입니다.

아래는 두 부분입니다.

1. **실행 지침 (SKILL.md 전체)** — 결과를 어떻게 읽고 무엇을 쓰면 안 되는지
2. **보고서 작성 지시** — 이번 보고서의 구성, 쓸 수 있는 수치, 그림, 표, 한계

둘 다 읽은 뒤 보고서 본문을 Markdown 으로 작성하세요.
새로 분석하거나 값을 만들어 내지 마세요. 아래 자료에 있는 것만 쓰세요.

---

# 1부. 실행 지침 (SKILL.md 전체)

아래는 `skill/synthesis-report/SKILL.md` 파일의 전문입니다. 줄이거나 건너뛴 부분이 없습니다.

````markdown
---
name: synthesis-report
description: 물질 이름과 SMILES 를 받아 AI 모델로 합성 경로·반응 조건·산출율을 예측하고, 구조를 계산·시각화해 그 결과만 근거로 한국어 합성 보고서(20쪽 이하)를 쓴다. 약물의 합성 경로 예측, 조건·수율 모델 결과 정리, 합성 보고서 작성이 필요할 때 쓴다. 특정 약물에 맞춘 분기를 두지 않는다.
---

# 합성 경로·조건·수율 보고서 Skill

물질 하나를 받아 합성 경로와 반응 조건, 산출율을 모델로 분석하고,
그 결과를 근거로 보고서를 쓴다.

이 문서는 **무엇을 어떤 순서로 실행하고, 결과를 어떻게 읽을지**만 적는다.
각 분석의 자세한 방법론은 `references/` 에 있고, 그때 가서 읽는다.
한 번에 다 읽지 않는다.

---

## A. 이 Skill 이 하는 일

| 하는 일 | 쓰는 것 |
|---|---|
| 역합성 경로 예측과 비교 | AiZynthFinder, (선택) SynthEx |
| 반응 조건 예측 | Parrot, (선택) ASKCOS |
| 산출율 예측과 **적용 가능성 판정** | ReactionT5v2-yield, Yield-BERT, DRFP |
| 공개 문헌·특허 대조 | 검색 도구 (선택) |
| 양자화학·물성·3D 구조 (선택) | MOPAC, EPI Suite, Discovery Studio Visualizer |
| 근거를 묶어 보고서 입력 만들기 | 이 저장소의 통합 스크립트 |

**하지 않는 일**: 실험. 이 Skill 이 내놓는 수치는 전부 계산·예측·문헌 조사의
산물이다. 어떤 반응도 직접 수행하지 않는다.

---

## B. 입력

### 받는 것

| 항목 | 필수 | 비고 |
|---|---|---|
| 화합물명 | ○ | 영문명. 문헌·DB 조회에 쓴다 |
| SMILES | ○ | 이것이 없으면 시작하지 않는다 |
| 한글명 | | 보고서 표기용 |
| InChI / InChIKey | | 있으면 구조 대조에 쓴다 |
| CAS 번호 | | 있으면 문헌 조회에 쓴다 |
| 염 형태 | | 유리 염기인지 염인지 |

### 구조를 확정하고 시작한다

이름만 주어졌는데 구조가 하나로 정해지지 않으면 **추정해서 실행하지 않는다.**
동명이의어, 염 형태가 불분명한 경우, 입체화학이 불분명한 경우가 그렇다.
사용자에게 묻거나, 확인한 출처를 함께 기록한다.

실행 전에 확인하고 `input.json` 에 적는 것:

- canonical isomeric SMILES
- 분자식, 분자량
- formal charge
- 염 형태 (유리 염기 / 염, 어느 염인지)
- 입체화학 (있으면 어떻게 정했는지)
- 구조의 출처

```
python scripts/validate_input.py --name <이름> --smiles "<SMILES>" --out <결과 폴더>
```

### 새 물질은 새 폴더에 쓴다

`results/<물질 이름>/` 을 새로 만든다. **다른 물질의 폴더에 쓰지 않는다.**
이전 물질의 결과를 새 물질의 결과로 쓰지 않는다.

---

## C. 실행

### 한 번에 돌리기

```
python scripts/run_pipeline.py --mode full \
    --name <이름> --smiles "<SMILES>" --output-dir results/<이름>
```

### 실행 모드

| 모드 | 하는 일 | 쓸 때 |
|---|---|---|
| `--mode preflight` | 환경·프로그램·실행 계획만 확인. **아무것도 실행하지 않는다** | 처음 / 환경이 바뀌었을 때 |
| `--mode full` | 전부 실행 | 새 물질 |
| `--mode resume` | 결과 파일이 있는 단계는 건너뛴다 | 중간에 끊겼을 때 |
| `--mode report-only` | 이미 있는 결과로 **보고서 근거만** 만든다 | 보고서만 다시 쓸 때 |

`--mode report-only` 는 모델을 다시 돌리지 않는다. 이미 성공한 경로 탐색,
조건 예측, 양자화학 계산을 반복하지 않는다.

### 단계

| 묶음 | 단계 | 없으면 |
|---|---|---|
| 원시 결과 | `validate` `aizynth` `verify` `askcos` `parrot` `names` `yieldbert` `drfp` `synthex` `versions` `collect` `figures` | `validate`, `aizynth` 가 실패하면 멈춘다 |
| 핵심 분석 | `routes` `conditions` `yields` | 보고서에 반드시 들어간다 |
| 추가 분석 | `literature` `synthex_full` `mopac` `episuite` `ds` | **건너뛰고 계속한다.** 사유를 기록한다 |
| 보고서 근거 | `integrate` `report_package` `evidence_package` | 새 결과를 만들지 않는다 |

`--models` 로 돌릴 단계만, `--skip` 으로 뺄 단계를 고른다.

### 환경

단계마다 쓰는 Python 환경이 다르다. 모델들의 의존성이 서로 충돌하기 때문이다.
**하나로 합치지 않는다.** 어느 환경을 쓸지는 `config/pipeline.yaml` 에 있다.

외부 프로그램 경로는 환경 변수로 준다 (`.env.example` 참고).

| 변수 | 쓰는 곳 |
|---|---|
| `MOPAC_EXE` | 양자화학 |
| `EPISUITE_DIR` | 물성 추정 |
| `DSV_ROOT` | 3D 구조 |
| `ASKCOS_URL` | 조건 참고 |
| `ORGSYN_REPOS_DIR`, `ORGSYN_MODELS_DIR` | 모델 코드·체크포인트 |

자세한 설치는 → `references/environment_setup.md`

---

## D. 모델별 호출

각 항목의 자세한 방법론은 해당 참고 문서를 **그 단계를 할 때** 읽는다.

| 분석 | 스크립트 | 성공 판정 | 방법론 |
|---|---|---|---|
| 역합성 | `run_aizynthfinder.py` | 경로가 1개 이상 나왔다 | `references/route_analysis_methodology.md` |
| 경로 분석 | `analyze_routes.py` | 대표·비교 경로가 선정됐다 | 〃 |
| 조건 예측 | `run_phase3.py` | 반응마다 후보가 나왔다 | `references/condition_prediction_methodology.md` |
| 수율 예측 | `run_phase4.py` | **출력이 나왔다 ≠ 쓸 수 있다.** §E 참고 | `references/yield_validation_methodology.md` |
| 문헌 검증 | `build_literature_evidence.py` | 식별자가 실존한다 | `references/literature_validation_methodology.md` |
| 교차 비교 | `run_phase6.py` | 다른 모델이 응답했다 | `references/synthex_comparison_methodology.md` |
| 양자화학 | `run_phase7.py` | 수렴했다. **종료 코드 0 은 근거가 아니다** | `references/quantum_chemistry_methodology.md` |
| 물성 | `run_episuite.py` → `parse_episuite.py` | smoke test 를 먼저 통과했다 | `references/physicochemical_property_methodology.md` |
| 3D 구조 | `run_ds_analysis.py` | 원본 좌표와 대조해 일치했다 | `references/structure_visualization_methodology.md` |
| 통합 | `build_integration.py` | 자료 점검 문제 0건 | `references/integration_methodology.md` |

### 모델 출처

실제로 쓴 모델만 적는다. 받아 두기만 한 모델을 실행 완료 목록에 넣지 않는다.

| 모델 | 출처 |
|---|---|
| AiZynthFinder | https://github.com/MolecularAI/aizynthfinder |
| SynthEx | https://github.com/schwallergroup/synthex/tree/submission |
| ASKCOS Context Recommender | https://gitlab.com/mlpds_mit/askcosv2/context_recommender |
| Parrot | https://github.com/wangxr0526/Parrot |
| Yield-BERT | https://github.com/rxn4chemistry/rxn_yields |
| DRFP | https://github.com/reymond-group/drfp |
| ReactionT5 | https://github.com/sagawatatsuya/ReactionT5 |
| ReactionT5v2-yield | https://huggingface.co/sagawa/ReactionT5v2-yield |
| MOPAC | https://github.com/openmopac/mopac |
| EPI Suite | https://www.epa.gov/tsca-screening-tools/epi-suitetm-estimation-program-interface |
| Discovery Studio Visualizer | https://discover.3ds.com/discovery-studio-visualizer-download |

버전과 체크포인트는 `model_execution_manifest.json` 에 실제 값으로 기록된다.
모델마다 무엇을 넣고 무엇이 나오며 어떻게 읽어야 하는지는
→ `references/model_registry.md`

---

## E. 결과를 읽는 규칙

### E.1 산출율 — 가장 조심할 부분

**모델이 숫자를 뱉은 것과 그 숫자를 쓸 수 있는 것은 다르다.**

```
원시 출력 (raw_ai_yield_output)
   ↓ 적용 가능성 검증을 통과해야
채택 수율 (validated_ai_yield_prediction)
```

적용 범위를 벗어나면 `accepted_yield_percent` 를 **`null` 로 둔다.**
원시 출력은 원시 출력으로 따로 적는다. 기준을 느슨하게 바꾸지 않는다.

문헌이 보고한 실험 수율은 **또 다른 종류**다. AI 예측값과 한 칸에 섞지 않는다.

### E.2 근거 종류를 나눈다

| 종류 | 뜻 |
|---|---|
| `ai_retrosynthesis_prediction` | AI 가 예측한 역합성 경로 |
| `ai_condition_prediction` | AI 가 제안한 반응 조건 |
| `raw_ai_yield_output` | 수율 모델의 원시 출력 |
| `validated_ai_yield_prediction` | 검증을 통과한 수율 |
| `literature_reported_experimental_result` | 문헌이 보고한 실험 결과 |
| `semiempirical_quantum_chemistry_calculation` | 반준경험적 양자화학 계산값 |
| `estimated_physicochemical_property` | 추정 물성 |
| `structural_visualization` | 구조 시각화에서 얻은 값 |
| `qualitative_interpretation` | 정성적 해석 |

항목마다 **실제 쓴 도구(`actual_tool`), 출처 파일, 출처 안의 위치, 해석 한계**를
붙인다. 대체 도구를 썼으면 대체한 도구의 이름을 적는다.

### E.3 모델 점수는 수율도 확률도 아니다

경로 점수, 조건 점수, 정책 확률 — 전부 모델 내부 값이다.
합성 성공 확률이나 수율로 바꾸지 않는다.
재고 등재는 실제 구매 가능성이 아니다.

### E.4 결측값

없는 값은 `null` 또는 상태값으로 둔다.

| 상태값 | 뜻 |
|---|---|
| `not_available` | 자료가 없다 |
| `not_run` | 그 모델을 실행하지 않았다 |
| `not_run_for_this_reaction` | 모델은 돌았지만 이 대상에는 적용하지 않았다 |
| `not_applicable` | 적용 범위 밖이다 |

**0 으로 채우지 않는다. 다른 항목이나 다른 모델의 값으로 채우지 않는다.**

`not_run` 과 `not_run_for_this_reaction` 은 다르다. 모델을 아예 안 돌린 것과,
돌렸지만 일부 대상에만 적용한 것을 구분한다.

### E.5 실행 성공 ≠ 유효 결과 ≠ 실험 검증

세 가지를 각각 적는다. 하나로 합치지 않는다.

- 설치했다, 파일을 변환했다, 종료 코드가 0 이다 → **실행 성공일 뿐이다**
- 쓸 수 있는 값이 나왔다 → 유효 결과
- 실험으로 확인했다 → **이 Skill 에서는 언제나 거짓이다**

### E.6 물질을 섞지 않는다

유리 염기와 염, 서로 다른 양성자화 상태, 서로 다른 입체 이성질체는 **다른
물질이다.** 한 칸에 합치지 않는다. 염의 실험값과 유리 염기의 추정값이 다르다고
모델 오차라고 쓰지 않는다.

연결은 ID 로 한다 — molecule_id, reaction_id, route_id, conformer_id 등.
**이름만으로 잇지 않는다.**

### E.7 물리량을 혼동하지 않는다

이 분야에서 가장 흔한 실수다. 자세한 것은 각 방법론 문서에 있다.

| 이것은 | 저것이 아니다 |
|---|---|
| HOMO-LUMO gap | 활성화 에너지 |
| 생성열 | 반응 엔탈피 |
| 반응 엔탈피 (ΔH) | Gibbs 자유 에너지 |
| 부분 전하 | 형식 전하 |
| 분자 표면 | 용매 접근 가능 표면 |
| log Kow | log D |
| 추정 끓는점 | 증류 온도 |
| 추정값 | 실험 측정값 |
| 원자 번호 체계 (atom map / RDKit / MOPAC) | 서로 같은 번호 |

단위를 함께 적는다. 온도는 K 인지 °C 인지, 압력 조건이 무엇인지.

### E.8 앞 단계의 판정을 바꾸지 않는다

경로 순위, 수율 적용 판정, 문헌 등급은 각 단계가 기록한 대로 쓴다.
뒤에 나온 계산 결과를 점수로 더해 순위를 다시 매기지 않는다.

---

## F. 보고서

### F.1 본문은 Solar Pro4 가 쓴다

**다른 모델이 보고서 본문을 쓰거나 고치지 않는다.** 고칠 것이 있으면 Solar Pro4
에게 수정 지시를 전달해 다시 생성한다.

코딩 에이전트가 만드는 것은 표, 그림, 근거 패키지, 검증 도구까지다.

### F.2 읽는 순서

통합 패키지를 먼저 읽는다. 원본 수백 개를 다 읽지 않는다.

```
results/<물질>/integrated_analysis/
    solar_pro4_report_prompt.md  ← 여기부터. 아래 내용을 모아 놓은 지시문
    report_outline.json          구성과 쪽수 예산
    report_evidence.json         본문에 쓸 수 있는 수치와 출처
    figure_manifest.json         그림
    table_manifest.json          표
    limitations_summary.json     반드시 적을 한계
    integrated_summary.json      전체 숫자 요약
    integrated_results.json      반응별 비교
    integrated_evidence.json     근거 전체 (필요할 때만)
```

지시문은 위 파일들에서 자동으로 만든다. 결과가 바뀌면 지시문도 바뀐다.

```
python scripts/build_report_prompt.py --root . --results-dir results/<물질>
```

더 알아야 하면 그때 원본 파일을 본다.

### F.3 구성

`report_outline.json` 에 절과 쪽수 예산이 들어 있다. **20쪽을 넘기지 않는다.**

실제 쪽수는 변환한 뒤에 센다. Markdown 줄 수로 쪽수를 단정하지 않는다.

```
python scripts/md_to_docx.py --md <보고서.md> --out <보고서.docx>
python scripts/check_pages.py --docx <보고서.docx> --limit 20
```

넘치면 Solar Pro4 에게 줄여 달라고 한다. **글자 크기를 줄여 맞추지 않는다.**

### F.4 쓰는 법

- 결과를 나열하지 않는다. 각 분석을 왜 했고 무엇을 뜻하는지 쓴다
- 잘 된 것과 안 된 것을 함께 쓴다. **모델의 실패를 감추지 않는다**
- 자료가 말하는 것보다 넓게 결론 내지 않는다
- 개발 과정과 오류 수정 기록을 본문에 늘어놓지 않는다
- 수치마다 출처가 추적되게 한다

### F.5 그림과 표

- 이미 있는 그림 중 읽을 만한 것은 다시 만들지 않는다
- 실제 자료가 없는 그림은 넣지 않는다. 사유를 적는다
- **그림 번호는 본문에 나오는 차례대로 1부터 매긴다.** 매니페스트의
  F-id(F1, F2…)는 내부 식별자이지 표시 번호가 아니다. 그대로 쓰면
  차례가 어긋난다
- 번호를 고칠 때는 번호가 아니라 **그림 파일 이름으로 찾는다.** 번호로
  찾아 차례로 바꾸면 2↔3 을 맞바꿀 때 둘 다 3이 된다
- 6~10장으로 줄인다
- 색만으로 구분하지 않는다. 글자 표시를 함께 넣는다
- **근거 없는 "최적", "성공", "정확도 100%" 를 쓰지 않는다**
- 3D 이미지는 어느 도구로 만든 것인지 적는다

### F.6 검증

```
python scripts/check_numbers.py --report <보고서.md> --dir results/<물질>
python scripts/check_portability.py --root .
```

자동 검사를 통과했다고 모든 서술이 검증된 것은 아니다. 그렇게 쓰지 않는다.

보고서 작성과 검증의 자세한 규칙은 → `references/report_generation_rules.md`

---

## G. 실패했을 때

### G.1 원칙

**한 단계가 실패해도 나머지를 계속 돌린다.** 실패는 상태로 기록되고,
보고서에 그대로 적힌다. 핵심 분석과 보고서 작성은 추가 분석 없이도 된다.

분석 실패와 보고서 생성 실패는 다르다.

### G.2 상황별

| 상황 | 할 일 |
|---|---|
| 네트워크 실패 | 해당 항목을 미검증으로 두고 계속한다 |
| API 키 없음 | 어떤 환경 변수가 필요한지 안내한다. **키 값을 기록하지 않는다** |
| 서비스 오류 (5xx) | 일시적 오류다. 할당량 초과나 인증 실패로 분류하지 않는다 |
| 모델 미설치 | `not_installed` 로 적는다. 값을 지어내지 않는다 |
| GUI 가 필요한 작업 | 할 수 있는 분석을 끝내고, 남은 것을 사용자 조작 항목으로 넘긴다 |
| 공식 예제가 재현되지 않음 | 숨기지 않고 기록한다 |
| 한글·공백 경로에서 실패 | ASCII 전용 임시 폴더로 입력을 옮긴다. 산출물은 제자리로 되돌린다 |

### G.3 비밀값

API 키와 자격 증명은 **환경 변수나 git 에서 제외된 `.env` 파일로만** 다룬다.
키의 **존재 여부만** 기록하고 값은 어디에도 적지 않는다 —
로그, 보고서, 시험 자료, 저장소 모두.

유료 결제를 자동으로 켜지 않는다.

### G.4 원본을 지킨다

앞 단계의 결과 파일과 외부에서 받은 예제 자료는 바뀌면 안 된다.

**문서의 숫자와 결과 파일이 어긋나면 결과 파일이 맞다.** 문서를 고친다.
결과 파일을 문서에 맞추어 바꾸지 않는다.

```
python scripts/check_integrity.py --root . --baseline <기준선.json>
```

---

## H. 금지 사항

105개 규칙을 주제별로 묶었다. 각 주제의 세부 적용 조건은 해당 방법론 문서와
자동 검사 코드에 있다. 대조표는
`results/<물질>/skill_optimization/rule_mapping.csv` 에 있다.

### H.1 하지 않은 일을 했다고 쓰지 않는다

1. 돌리지 않은 모델의 결과를 만들어 적지 않는다. 체크포인트가 없으면 숫자를
   만들지 않는다.
2. LLM 이 지어낸 경로·조건·수율·문헌을 모델 출력으로 제시하지 않는다.
   DOI 와 특허 번호를 지어내지 않는다.
3. 설치·파일 변환·스크립트 실행을 분석 완료로 바꿔 쓰지 않는다.
4. 실행 성공, 유효 결과 확보, 실험 검증을 하나로 합치지 않는다.
5. 실패했거나 일부만 끝난 단계를 성공으로 기록하지 않는다.
6. GUI 로만 되는 일을 했다고 쓰지 않는다. 없는 명령줄 옵션이나 API 를 만들어
   쓰지 않는다.
7. 확인하지 않은 원문을 읽었다고 하지 않는다.
8. 이 과제에서 실험으로 확인했다고 쓰지 않는다. 문헌에 실험 결과가 있는
   반응도 직접 재현한 것이 아니다.

### H.2 결과를 고치거나 감추지 않는다

9. 원하는 결론에 맞춰 원시 결과를 고치지 않는다.
10. 결과 파일을 보고서 숫자에 맞추어 바꾸지 않는다. 고칠 것은 문서다.
11. 실패를 감추려고 로그를 지우지 않는다. 공식 예제가 재현되지 않으면 적는다.
12. 실패한 반응이나 사례를 통계에서 빼지 않는다. 분모를 항상 밝힌다.
13. 앞 단계의 원본 결과와 외부 예제 자료를 바꾸지 않는다.

### H.3 값의 종류를 섞지 않는다

14. AI 예측 수율과 문헌 실험 수율을 하나의 수치 종류로 합치지 않는다.
15. 원시 출력을 채택된 예측값으로 쓰지 않는다. 적용 범위를 통과하지 못했으면
    채택 수율을 `null` 로 둔다. 기준을 느슨하게 바꾸지 않는다.
16. 추정 물성을 실험 측정값으로 쓰지 않는다. 프로그램 내장 실험값과 예측값을
    다른 필드에 둔다.
17. 다른 도구의 값을 그 프로그램의 결과로 제시하지 않는다. 대체 도구를 썼으면
    `actual_tool` 에 실제 이름을 적는다.
18. 모델이 출력하지 않은 항목을 만들어 채우지 않는다.
19. 빠진 값을 0 으로 채우거나 다른 항목·다른 모델의 값으로 채우지 않는다.

### H.4 모델 점수를 과대 해석하지 않는다

20. 경로 점수·조건 점수·정책 확률을 합성 성공 확률이나 수율로 바꾸지 않는다.
21. 재고 등재를 실제 구매 가능성으로 단정하지 않는다.
22. 조건이 예측되었다는 사실만으로 합성이 가능하다고 쓰지 않는다. 조건
    커버리지를 경로의 실험적 타당성으로 쓰지 않는다.
23. 반응명 후보를 확정된 반응으로 단정하지 않는다.
24. 소수 사례로 성능 지표를 계산하거나 일반화 성능을 주장하지 않는다.
    모델 카드의 성능을 이 작업의 성능처럼 인용하지 않는다.
25. 문헌으로 확인하지 않은 항목에 supported, experimentally_validated,
    confirmed 를 쓰지 않는다.
26. 자동 검사 통과를 모든 서술의 검증으로 주장하지 않는다.

### H.5 물리량을 혼동하지 않는다

27. HOMO-LUMO gap 을 활성화 에너지로 제시하지 않는다. gap 이 작다고 반응이
    빠르거나 수율이 높다고 쓰지 않는다.
28. 생성열과 반응 엔탈피를, 반응 엔탈피와 Gibbs 자유 에너지를 혼동하지 않는다.
    생성열이 낮다고 무조건 더 안정하다고 쓰지 않는다.
29. 원자 균형이 확인되지 않은 반응식으로 반응 엔탈피를 계산하지 않는다.
30. 수렴하지 않은 계산 값을 정상 결과로 쓰지 않는다. 종료 코드 0 은 성공의
    근거가 아니다. 최적화 구조를 전역 최저 에너지 구조라고 단정하지 않는다.
31. 방법이나 계산 환경이 다른 결과를 무조건 직접 비교하지 않는다. 기체상
    결과와 용매 모델 결과를 섞지 않는다.
32. 단일 분자 계산으로 촉매 반응 메커니즘을 증명했다고 쓰지 않는다.
33. 부분 전하를 형식 전하와 혼동하지 않는다. 전하 정의를 함께 적는다.
34. 실제 궤도 계수 없이 HOMO/LUMO 공간 분포 그림을 만들지 않는다. 원자 전하
    색칠 그림을 isosurface 로 제시하지 않는다.
35. 분자 표면과 용매 접근 가능 표면을 같은 것으로 쓰지 않는다. 만든 표면의
    정확한 이름을 적는다. 실제 전하 자료 없이 정전기 퍼텐셜 표면이라 쓰지
    않는다.
36. 입체 접근성에서 반응 성공·수율·활성화 에너지를 끌어내지 않는다.
    표면 그림만으로 정량적 접근성 수치를 주장하지 않는다.
37. log Kow 와 log D 를 섞어 쓰지 않는다.
38. 추정 끓는점으로 실제 증류·정제 방법이나 공정 조건을 정했다고 쓰지 않는다.
39. atom map 번호를 RDKit 인덱스나 MOPAC 번호로 그대로 쓰지 않는다.
    대응표를 거친다.
40. 경로 수와 반응 수를 섞어 쓰지 않는다. 단위를 빠뜨리지 않는다.

### H.6 물질을 섞지 않는다

41. 다른 물질의 결과를 이 물질의 결과로 옮기지 않는다.
42. 유리 염기와 염, 다른 양성자화 상태, 다른 입체 이성질체를 하나로 합치지
    않는다. 염의 실험값과 유리 염기의 추정값 차이를 모델 오차라고 쓰지 않는다.
43. 이름만으로 자료를 잇지 않는다. ID 로 잇는다.

### H.7 앞 단계의 판정을 바꾸지 않는다

44. 경로 순위, 수율 적용 판정, 문헌 등급을 뒤에서 바꾸지 않는다.
45. 새 계산 결과를 기존 평가에 점수로 더해 순위를 다시 매기지 않는다.
46. 가중치를 조작해 특정 경로를 1위로 만들지 않는다.
47. 판정을 적지 않은 단계는 `not_recorded` 로 둔다. 없는 판정을 지어내지 않는다.

### H.8 범용성을 해치지 않는다

48. 특정 물질의 SMILES·반응 ID·경로 ID·분자 ID·고정 수치를 범용 실행 코드의
    기본값이나 강제 조건으로 쓰지 않는다.
49. 특정 사용자의 계정명이나 절대 경로를 범용 코드에 쓰지 않는다. 저장소
    위치와 환경 변수에서 경로를 푼다.
50. 공식 모델 코드를 수정하지 않는다. 불가피하면 외부 어댑터를 먼저 쓰고,
    고쳤다면 이유와 변경 내용을 기록한다.
51. 보유하지 않은 공식 라이선스 자산을 보유한 것처럼 쓰지 않는다.

### H.9 비밀값과 보고서

52. API 키와 자격 증명을 로그·보고서·시험 자료·저장소에 적지 않는다.
    존재 여부만 기록한다.
53. 유료 결제를 자동으로 켜지 않는다.
54. 일시적 서비스 오류를 할당량 초과나 인증 실패로 분류하지 않는다.
55. 보고서 본문을 Solar Pro4 가 아닌 모델이 쓰지 않는다. 통합 단계에서 본문을
    미리 쓰거나, 다른 모델이 쓴 본문을 그대로 넘기지 않는다.
56. 근거 없는 "최적", "성공", "정확도 100%" 를 쓰지 않는다.
57. 실제 자료가 없는 그림을 보고서에 넣지 않는다.
58. 글자 크기를 줄여 쪽수 제한을 맞추지 않는다.

---

## I. 재현

```
python scripts/run_pipeline.py --mode preflight ...   # 환경 확인
python scripts/check_integrity.py --root . --baseline <기준선.json>
python -m unittest discover -s tests/<묶음>
```

같은 입력과 같은 시드로 다시 돌렸을 때 같은 결과가 나와야 한다.
모델 버전, 체크포인트, 시드, 실행 시각을 결과에 기록한다.
난수를 쓰는 단계는 시드를 고정한다.

외부 서비스에 의존하는 단계는 그대로 재현되지 않을 수 있다. 그 사실을 적는다.
````

---

# 2부. 보고서 작성 지시

아래는 `results/reproducibility_validation/acetaminophen/integrated_analysis/solar_pro4_report_prompt.md` 파일의 전문입니다.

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

---

# 작성 요령

- 출력은 **보고서 본문 Markdown 하나**입니다. 설명이나 머리말을 앞에 붙이지 마세요.
- 표지부터 참고문헌까지 **끝까지** 쓰세요. 중간에서 끊지 마세요.
- 분량 때문에 한 번에 끝내기 어려우면 절 단위로 이어서 쓰되, 앞서 쓴 부분을 다시 쓰지 마세요.
- 2부 4절에 없는 수치를 쓰지 마세요.
- 그림은 2부에 적힌 경로로 삽입하세요. 보고서를 `report/` 에 저장하면 경로 앞에 `../` 를 붙입니다.
- 한국어로 쓰고, 화학·AI 용어는 필요하면 영어를 병기하세요.
