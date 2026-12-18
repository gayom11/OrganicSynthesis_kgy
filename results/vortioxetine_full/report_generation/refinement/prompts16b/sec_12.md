# 12절을 줄인다

**12절 하나만** 써서 아래 경로에 저장하라.

```
results/vortioxetine_full/report_generation/refinement/sections/section_12.md
```

> **반드시 `write` 도구로 저장하라.** 화면 출력만으로는 저장되지
> 않는다. 파일을 뒤지지 마라. `bash` 를 쓰지 마라. `read` 와
> `write` 만 써라.

글자 수를 맞추려고 조사나 수식어를 깎지 마라. **지울 것을 지워서**
줄여라. 수치와 단위, 출처, 과학적 유보는 그대로 둔다.

지금 1,779자다. **1,250자**로 줄여라.

지울 것을 짚어 준다.

- (가)(나)(다) 세 명령 블록을 모두 싣지 마라. **(나) OpenCode 에서
  Solar Pro4 로 본문을 쓰는 명령 한 줄만** 코드 블록으로 남기고,
  계산 준비와 변환은 **줄글 한 문장씩**으로 적어라. 전체 명령은
  README 에 있다고 한 번 밝히면 된다.
- `--mode preflight` 와 `--mode full` 의 전체 명령줄을 적지 마라.
  "준비 상태 확인, 전체 실행, 작성 지시문 생성의 세 단계" 로 충분하다.
- 아세트아미노펜 검증의 CONDITIONAL GO 조건 네 가지를 하나씩 풀어
  적지 마라. "그림 두 개 없음, 이 물질의 문헌 검증 미수행, Phase 2·3
  판정 미기재, 수율 목표 미달성" 을 한 문장에 묶어라.
- Discovery Studio SaveImage 문단은 **두 문장**으로 줄여라.

**반드시 남겨라**: 작성 모델 Solar Pro4, 하네스 OpenCode, Skill
이름 synthesis-report, 코딩 에이전트가 본문을 쓰지 않는다는 역할 구분,
문체·분량 수정도 지시문을 고쳐 Solar Pro4 가 다시 쓰게 했다는 점,
물질명·SMILES·InChIKey, 범용 코드 결함 20건, 회귀 시험 561개,
별도 검증 보고서 경로, CONDITIONAL GO.

## 지금 글

```markdown
## 12. Skill 및 연구 재현성

이 보고서의 본문은 OpenCode 하네스 위에서 Solar Pro4(`upstage/solar-pro4`)가 synthesis-report Skill의 지시에 따라 작성하였다. Skill 입력은 물질명 보티옥세틴, SMILES `CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C`, InChIKey `YQNWZWMKLDQSAC-UHFFFAOYSA-N`이다. 보고서 본문 작성은 Solar Pro4가 맡았고, 계산·자료 추출·표와 그림 생성·작성 지시문 작성·검증·DOCX/PDF 변환은 코딩 에이전트가 수행했으며, 코딩 에이전트는 본문을 쓰지 않았다. 문체와 분량 조정도 코딩 에이전트가 직접 본문을 고치지 않고 Skill과 작성 지시문을 수정해 Solar Pro4가 해당 절을 다시 쓰게 하는 방식으로 이루어졌다.

계산과 자료 준비 단계는 코딩 에이전트가 Skill의 실행 스크립트로 돌렸다. 실행 명령은 `python skill/synthesis-report/scripts/run_pipeline.py --mode preflight --name <이름> --smiles \"<SMILES>\" --output-dir results/<이름>`, `python skill/synthesis-report/scripts/run_pipeline.py --mode full --name <이름> --smiles \"<SMILES>\" --output-dir results/<이름>`, `python skill/synthesis-report/scripts/build_report_prompt.py --root . --results-dir results/<이름>`이다. 보티옥세틴은 이미 결과가 있으므로 `--mode report-only`로 기존 결과를 다시 묶을 수 있으며, 이때 원본 결과는 바뀌지 않는다. 보고서 본문 작성은 OpenCode에서 Solar Pro4가 `opencode run -m upstage/solar-pro4 \"$(cat <작성 지시문 경로>)\"`로 수행하였다. Solar Pro4는 코딩 에이전트가 만든 통합 근거 패키지와 작성 지시문을 읽고 본문을 쓴다. 지시문에는 절 구성, 들어가야 할 수치와 출처, 쓰면 안 되는 표현이 들어 있다. 변환 단계는 코딩 에이전트가 `python skill/synthesis-report/scripts/md_to_docx.py <보고서.md> <보고서.docx>`로 수행하였다.

같은 Skill을 수정하지 않고 아세트아미노펜(C8H9NO2, InChIKey RZVAJINKPMORJF-UHFFFAOYSA-N)에 적용하여 end-to-end로 실행하였고, 범용성 검증 결과는 별도 보고서 8쪽으로 작성되었으며 경로는 `results/reproducibility_validation/acetaminophen/report/`이다. 그 과정에서 범용 코드 결함 20건을 수정하였고 회귀 시험 561개가 모두 통과하였다. 범용성 검증 판정은 CONDITIONAL GO이며, 조건은 그림 두 개의 파일 없음, 이 물질의 문헌 검증 미수행, Phase 2·3의 판정 미기재, 수율 목표 미달성이다.

Discovery Studio Visualizer의 SaveImage 자동 저장은 실패하였고 원인은 밝히지 못했다. 보고서용 3D 화면 이미지(F9)는 사용자가 클라이언트 화면을 직접 캡처한 것이며, 같은 화면을 같은 조건에서 자동으로 다시 얻었다고 보장하지 않는다. 이 문제는 GUI로만 가능한 작업이므로, 자동 재현이 필요한 경우 사용자 조작 항목으로 남는다.
```
