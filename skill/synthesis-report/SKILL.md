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
