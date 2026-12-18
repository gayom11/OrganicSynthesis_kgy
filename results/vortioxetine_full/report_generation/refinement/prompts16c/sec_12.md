# 12절을 줄인다

**12절 하나만** 써서 아래 경로에 저장하라.

```
results/vortioxetine_full/report_generation/refinement/sections/section_12.md
```

> **반드시 `write` 도구로 저장하라.** 화면 출력만으로는 저장되지
> 않는다. `bash` 를 쓰지 마라. `read` 와 `write` 만 써라.

**그림 줄(`![그림 N. ...]`)과 표 자리표(`{{TABLE_...}}`)는 절대
지우지 마라.** 글자 수를 맞추려고 조사나 수식어를 깎지 말고,
짚어 준 것을 지워서 줄여라. 수치·단위·출처는 그대로 둔다.

지금 1,462자다. **1,250자**로 줄여라.

- 명령 블록이 둘 이상이면 **OpenCode 로 Solar Pro4 를 부르는 한 줄만**
  남겨라. 나머지는 줄글로.
- Discovery Studio SaveImage 문단을 **두 문장**으로 줄여라.
- "범용 코드 결함 20건을 수정" 과 "회귀 시험 561개" 와 "별도 검증
  보고서" 를 한 문장에 묶어라.

**남겨라**: Solar Pro4, OpenCode, synthesis-report, 코딩 에이전트가
본문을 쓰지 않는다는 역할 구분, 지시문을 고쳐 다시 쓰게 했다는 점,
물질명·SMILES·InChIKey, 결함 20건, 시험 561개, 검증 보고서 경로,
CONDITIONAL GO, SaveImage 실패와 직접 캡처.

## 지금 글

```markdown
## 12. Skill 및 연구 재현성

이 보고서의 본문은 OpenCode 하네스 위에서 Solar Pro4(`upstage/solar-pro4`)가 synthesis-report Skill의 지시에 따라 작성하였다. Skill 입력은 물질명 보티옥세틴, SMILES `CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C`, InChIKey `YQNWZWMKLDQSAC-UHFFFAOYSA-N`이다. 보고서 본문 작성은 Solar Pro4가 맡았고, 계산·자료 추출·표와 그림 생성·작성 지시문 작성·검증·DOCX/PDF 변환은 코딩 에이전트가 수행했으며, 코딩 에이전트는 본문을 쓰지 않았다. 문체와 분량 조정도 코딩 에이전트가 직접 본문을 고치지 않고 Skill과 작성 지시문을 수정해 Solar Pro4가 해당 절을 다시 쓰게 하는 방식으로 이루어졌다.

계산과 자료 준비는 실행 스크립트로 돌렸다. 실행 명령은 README에 있으며, 준비 상태 확인·전체 실행·작성 지시문 생성의 세 단계로 나뉜다. 보티옥세틴은 이미 결과가 있으므로 `--mode report-only`로 기존 결과를 다시 묶을 수 있고, 원본 결과는 바뀌지 않는다. 보고서 본문 작성은 OpenCode에서 Solar Pro4가 다음 한 줄로 수행하였다.

```bash
opencode run -m upstage/solar-pro4 "$(cat <작성 지시문 경로>)"
```

Solar Pro4는 코딩 에이전트가 만든 통합 근거 패키지와 작성 지시문을 읽고 본문을 쓴다. 지시문에는 절 구성, 들어가야 할 수치와 출처, 쓰면 안 되는 표현이 들어 있다. 변환 단계는 코딩 에이전트가 `python skill/synthesis-report/scripts/md_to_docx.py <보고서.md> <보고서.docx>`로 수행하였다.

같은 Skill을 수정하지 않고 아세트아미노펜(C8H9NO2, InChIKey RZVAJINKPMORJF-UHFFFAOYSA-N)에 적용하여 end-to-end로 실행하였고, 범용성 검증 결과는 별도 보고서 8쪽으로 작성되었으며 경로는 `results/reproducibility_validation/acetaminophen/report/`이다. 그 과정에서 범용 코드 결함 20건을 수정하였고 회귀 시험 561개가 모두 통과하였다. 범용성 검증 판정은 CONDITIONAL GO이며, 그림 두 개 없음, 이 물질의 문헌 검증 미수행, Phase 2·3 판정 미기재, 수율 목표 미달성의 네 조건이 그대로 남았다.

Discovery Studio Visualizer의 SaveImage 자동 저장은 실패하였고 원인은 밝히지 못했다. 보고서용 3D 화면 이미지(F9)는 사용자가 클라이언트 화면을 직접 캡처한 것이며, 같은 화면을 같은 조건에서 자동으로 다시 얻었다고 보장하지 않는다. 이 문제는 GUI로만 가능한 작업이므로, 자동 재현이 필요한 경우 사용자 조작 항목으로 남는다.
```
