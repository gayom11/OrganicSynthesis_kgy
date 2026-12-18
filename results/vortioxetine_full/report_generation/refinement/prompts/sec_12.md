# 12절을 줄인다

너는 이 보고서의 본문을 쓰는 사람이다. **12절 하나만** 써서 아래
경로에 저장하라.

```
results/vortioxetine_full/report_generation/refinement/sections/section_12.md
```

## 규칙

- `write` **한 번**으로 저장한다. `edit` 도 `bash` 도 쓰지 마라.
  폴더는 이미 있다. 파일 목록을 보려 하지 마라. 글자 수를 세려고
  `bash` 를 쓰지 마라. 눈대중으로 맞춰도 된다.
- `## 12. 제목` 줄부터 시작해 그 절 전체를 담아라.
- **목표 길이: 880~1120자.** 지금 1102자이므로 길이는 이미 범위 안이다.
- **글자 수는 표의 줄(`|` 로 시작하는 줄)을 빼고 센다.** 표는 내가
  끼워 넣으므로 네 몫이 아니다.
- 길이를 맞추려고 조사나 수식어만 깎지 마라. **문단을 새로 짜라.**
- 연구 보고서 문체로 써라. "~하지 않는다", "~쓰지 마라" 같은 지침형
  문장을 본문에 쓰지 말고 사실을 진술하라.
  - 나쁨: "두 숫자를 섞어 쓰지 않는다."
  - 좋음: "359는 경로 수이고 357은 반응 수로, 단위가 다르다."
- 코드 안의 필드 이름(`accepted_yield_count`, `single_component` 등)을
  본문에 쓰지 말고 우리말로 풀어 써라.
- **아래 글에 없는 수치나 주장을 새로 만들지 마라.** 이 지시문에 적힌
  값과 아래 글의 값만 쓴다.
- 이 절에는 `{{...}}` 자리표를 쓰지 마라.

## 네가 방금 쓴 글 (1102자)

```markdown
## 12. Skill 및 연구 재현성

이 보고서는 synthesis-report Skill의 지시에 따라 작성되었다. Skill 입력은 물질명 보티옥세틴, SMILES `CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C`, InChIKey `YQNWZWMKLDQSAC-UHFFFAOYSA-N`이며, 실행 명령은 `python scripts/run_pipeline.py --mode report-only --name vortioxetine --smiles "CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C" --output-dir results/vortioxetine_full`이다. 실제 실행은 preflight, report-only 등 단계를 거치며 실패 단계도 상태로 기록해 보고서에 반영했고, 재실행은 원본 결과를 바꾸지 않고 이미 있는 결과를 다시 묶는 방식으로 할 수 있다.

같은 Skill을 수정하지 않고 아세트아미노펜(C8H9NO2, InChIKey RZVAJINKPMORJF-UHFFFAOYSA-N)에 적용하여 end-to-end로 실행하였다. 그 과정에서 범용 코드 결함 20건을 수정하였고, 회귀 시험 561개가 모두 통과한다. 검증 결과는 별도 보고서 8쪽으로 작성되었으며, 경로는 `results/reproducibility_validation/acetaminophen/report/`이다. 범용성 검증의 판정은 CONDITIONAL GO이며, 조건은 다음 네 가지이다. 그림 두 개의 파일 없음, 이 물질의 문헌 검증 미수행, Phase 2·3의 판정 미기재, 수율 목표 미달성. 이 조건들은 수정 가능한 결함이 아니라 범위에서 제외된 작업, 외부 환경 제약, 또는 측정된 부정적 결과에 해당한다. 저장소는 GitHub에 공개되었다.

Discovery Studio Visualizer의 SaveImage 자동 저장은 실패하였고 원인은 밝히지 못했다. 보고서용 3D 화면 이미지(F9)는 사용자가 클라이언트 화면을 직접 캡처한 것이며, 같은 화면을 같은 조건에서 자동으로 다시 얻었다고 보장하지 않는다. 이 문제는 GUI로만 가능한 작업이므로, 자동 재현이 필요한 경우 사용자 조작 항목으로 남는다.
```

## 이번에 할 일

손댈 곳이 없다. 지금 글을 **그대로** 저장하라.
