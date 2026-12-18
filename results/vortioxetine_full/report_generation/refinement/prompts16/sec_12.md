# 12절: 보고서를 누가 어떻게 썼는지 분명히 적는다

**12절 하나만** 써서 아래 경로에 저장하라.

```
results/vortioxetine_full/report_generation/refinement/sections/section_12.md
```

> **반드시 `write` 도구로 저장하라.** 화면 출력만으로는 저장되지 않는다.
> 파일을 뒤지지 마라. `bash` 를 쓰지 마라. `read` 와 `write` 만 써라.

## 왜 고치나

지금 12절에는 Skill 이름과 재현 명령이 하나 있을 뿐, **본문을 어느
모델이 어느 하네스에서 썼는지**가 없다. 채점 항목에 들어가는 내용이니
분명히 적어야 한다.

## 실제 실행 기록 — 이대로만 적어라

| 항목 | 값 |
|---|---|
| 보고서 본문 작성 모델 | **Solar Pro4** (`upstage/solar-pro4`) |
| 하네스 | **OpenCode** |
| Skill | **synthesis-report** |
| 코딩 에이전트 | 본문을 쓰지 않음 |

**작업이 두 갈래로 나뉜다. 둘을 섞지 마라.**

**(가) 계산과 자료 준비** — 코딩 에이전트가 Skill 의 실행 스크립트로
돌린다.

```
python skill/synthesis-report/scripts/run_pipeline.py --mode preflight \
    --name <이름> --smiles "<SMILES>" --output-dir results/<이름>
python skill/synthesis-report/scripts/run_pipeline.py --mode full \
    --name <이름> --smiles "<SMILES>" --output-dir results/<이름>
python skill/synthesis-report/scripts/build_report_prompt.py --root . \
    --results-dir results/<이름>
```

보티옥세틴은 이미 결과가 있으므로 `--mode report-only` 로 기존 결과를
다시 묶을 수 있다. 이때 원본 결과는 바뀌지 않는다.

**(나) 보고서 본문 작성** — OpenCode 에서 Solar Pro4 가 한다.

```
opencode run -m upstage/solar-pro4 "$(cat <작성 지시문 경로>)"
```

Solar Pro4 는 (가)가 만든 통합 근거 패키지와 작성 지시문을 읽고
본문을 쓴다. 지시문에는 절 구성, 들어가야 할 수치와 출처, 쓰면 안
되는 표현이 들어 있다.

**(다) 변환** — 다시 코딩 에이전트가 한다.

```
python skill/synthesis-report/scripts/md_to_docx.py <보고서.md> <보고서.docx>
```

## 역할을 분명히 나눠 적어라

- **Solar Pro4**: 보고서 본문 전부
- **코딩 에이전트**: 모델 실행, 자료 추출, 표와 그림 생성, 작성 지시문
  작성, 검증, DOCX·PDF 변환. **본문은 쓰지 않는다.**

문체와 분량을 고칠 때도 코딩 에이전트가 본문을 직접 손대지 않고,
Skill 과 작성 지시문을 고쳐 Solar Pro4 가 해당 절을 다시 쓰게 했다.
이 점을 한 문장으로 적어라.

## 남겨야 할 것 (이미 있는 내용)

- 물질명·SMILES·InChIKey
- 아세트아미노펜으로 한 범용성 검증, 범용 코드 결함 20건 수정,
  회귀 시험 561개 통과, 별도 검증 보고서, 판정 CONDITIONAL GO 와
  그 조건 네 가지
- Discovery Studio SaveImage 자동 저장 실패와 화면 직접 캡처

다만 **CONDITIONAL GO 설명이 보고서 곳곳에서 되풀이되고 있으니**
12절에서는 조건 네 가지를 짧게 묶어 한 문장으로 줄여라.

## 하지 마라

- 실제로 쓰지 않은 명령을 재현 명령으로 적지 마라.
- 보티옥세틴 결과와 아세트아미노펜 결과를 섞지 마라.
- 범용성 검증 보고서의 세부 내용을 여기에 옮겨 적지 마라. 그 보고서가
  따로 있다는 사실과 경로만 밝히면 된다.
- 내부 개발 과정(어떤 오류를 언제 고쳤는지 따위)을 늘어놓지 마라.

## 지켜라

- 지금 1,103자다. **1,250자 안팎**으로 맞춰라. 1,350자를 넘기지 마라.

## 지금 글

```markdown
## 12. Skill 및 연구 재현성

이 보고서는 synthesis-report Skill의 지시에 따라 작성되었다. Skill 입력은 물질명 보티옥세틴, SMILES `CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C`, InChIKey `YQNWZWMKLDQSAC-UHFFFAOYSA-N`이며, 실행 명령은 `python scripts/run_pipeline.py --mode report-only --name vortioxetine --smiles "CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C" --output-dir results/vortioxetine_full`이다. 실제 실행은 preflight, report-only 등 단계를 거치며 실패 단계도 상태로 기록해 보고서에 반영했고, 재실행은 원본 결과를 바꾸지 않고 이미 있는 결과를 다시 묶는 방식으로 할 수 있다.

같은 Skill을 수정하지 않고 아세트아미노펜(C8H9NO2, InChIKey RZVAJINKPMORJF-UHFFFAOYSA-N)에 적용하여 end-to-end로 실행하였다. 그 과정에서 범용 코드 결함 20건을 수정하였고, 회귀 시험 561개가 모두 통과한다. 검증 결과는 별도 보고서 8쪽으로 작성되었으며, 경로는 `results/reproducibility_validation/acetaminophen/report/`이다. 범용성 검증의 판정은 CONDITIONAL GO이며, 조건은 다음 네 가지이다. 그림 두 개의 파일 없음, 이 물질의 문헌 검증 미수행, Phase 2·3의 판정 미기재, 수율 목표 미달성. 이 조건들은 수정 가능한 결함이 아니라 범위에서 제외된 작업, 외부 환경 제약, 또는 측정된 부정적 결과에 해당한다. 저장소는 GitHub에 공개되었다.

Discovery Studio Visualizer의 SaveImage 자동 저장은 실패하였고 원인은 밝히지 못했다. 보고서용 3D 화면 이미지(F9)는 사용자가 클라이언트 화면을 직접 캡처한 것이며, 같은 화면을 같은 조건에서 자동으로 다시 얻었다고 보장하지 않는다. 이 문제는 GUI로만 가능한 작업이므로, 자동 재현이 필요한 경우 사용자 조작 항목으로 남는다.
```
