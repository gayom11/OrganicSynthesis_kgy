# 보고서 수정 — 12. Skill 및 연구 재현성 (12 / 13)

> **읽기 전용입니다. 이 파일을 고쳐 쓰지 마세요.**
>
> 이것은 지시문입니다. 산출물이 아닙니다. 저장할 곳은 아래에 적힌 `raw/section_NN.md` 뿐입니다. `results/vortioxetine_full/report_generation/revisions/` 에는 아무것도 저장하지 않습니다.
>
> 앞 대화에서 받은 다른 지시문(`continuation_prompt.md`, `trim_request_01.md`)은 모두 끝난 일입니다. 이 파일만 따르세요. 11~13절은 이미 썼습니다. 다시 쓰지 않습니다.
>
> 고칠 절의 **지금 본문을 아래에 그대로 넣어 두었습니다.** 기억에 기대지 말고 그 글을 고쳐 주세요.

## 이 묶음에서 할 일

아래 1개 절을 고쳐, **절마다 파일 하나로** 저장합니다.

- 12절 → `results/vortioxetine_full/report_generation/raw/section_12.md`

전체로는 **29,889자에서 24,150자로**, 약 19% 줄여야 합니다. 그래야 19.5쪽이 됩니다. 절마다 같은 비율로 줄이므로 어느 한 절만 크게 깎이지 않습니다.

## 공통으로 지킬 것

- 근거가 있는 수치를 빼서 분량을 맞추지 않습니다. 한계와 금지 표현도 그대로 둡니다. 수치 151개는 전부 근거가 확인됐습니다.
- 줄일 것은 같은 말을 두 번 한 문장, 앞 절에서 이미 말한 배경, 표로 이미 보여 준 내용을 다시 풀어 쓴 문단입니다.
- 글자 크기와 여백은 건드리지 않습니다. 글을 읽기 어렵게 만들어 분량을 맞추지 않습니다. (그림 폭은 아래에서 따로 정합니다. 그림은 줄여도 읽힙니다.)
- 새 수치나 새 출처를 만들지 않습니다.
- **한국어로 씁니다.** 원문에 한국어로 적힌 낱말을 영어로 바꾸지 않습니다. '예측' 을 'prediction' 으로 바꾸는 식의 치환이 지난번에 11군데 있었습니다. 고유명사와 `not_applicable` 같은 필드 이름은 원문 그대로 둡니다.
- 글자 수는 `## N. 제목` 줄부터 그 절 끝까지, 표와 그림 설명을 포함해 셉니다. 공백도 한 자로 셉니다.
- **그림 폭을 `{width=12}` 로 적습니다.** 지금 `{width=14}` 로 되어 있는 것을 모두 바꿉니다. 그림 9장을 그대로 두면서 2쪽을 버는 방법입니다. 그림을 빼지 않습니다.
- 각 파일은 `## N. 제목` 으로 시작합니다. 앞뒤에 다른 설명을 붙이지 않습니다.
- **저장하기 전에 글자 수를 세세요.** 목표를 넘으면 더 줄이고 다시 세세요. 목표 이하가 될 때까지 되풀이합니다. 넘은 채로 저장하지 않습니다.
- 세는 법 (PowerShell). 경로는 그대로 쓰면 됩니다:

  ```
  powershell -NoProfile "[System.IO.File]::ReadAllText('C:\Users\KKY\OneDrive - 덕성여자대학교\바탕 화면\organic_synthesis_kgy\results\vortioxetine_full\report_generation\raw\section_12.md').Length"
  ```

- 다 되면 **센 글자 수를 알려 주세요.** 목표를 못 맞췄으면 맞췄다고 하지 말고, 몇 자까지 줄였는지 그대로 적어 주세요. 제가 확인합니다.

---

## 12. Skill 및 연구 재현성

저장할 곳: `results/vortioxetine_full/report_generation/raw/section_12.md`

고칠 것:

- **947자 이하로 줄인다** (지금 1,172자, 225자를 덜어낸다)

지금 본문:

````markdown
## 12. Skill 및 연구 재현성

이 보고서는 synthesis-report Skill의 지시에 따라 작성되었다. Skill 입력과 실행 순서는 다음과 같다.

- 입력: 물질명 보티옥세틴, SMILES `CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C`, 분자식 `C18H22N2S`, 분자량 `298.45`, InChIKey `YQNWZWMKLDQSAC-UHFFFAOYSA-N`, 염 형태 `single_component`.
- 실행 명령: `python scripts/run_pipeline.py --mode full --name vortioxetine --smiles "CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C" --output-dir results/vortioxetine_full`
- 실제 실행은 preflight, report-only 등으로 단계적으로 수행했고, 실패 단계도 상태로 기록해 보고서에 반영했다.

재실행은 원본 결과를 바꾼 뒤가 아니라, 이미 있는 결과를 다시 묶는 방식으로 할 수 있다. 모델을 다시 돌리지 않고 보고서 근거만 다시 만들 때는 다음 명령을 사용한다.

- `python scripts/run_pipeline.py --mode report-only --name vortioxetine --smiles "..." --output-dir results/vortioxetine_full`

이 명령은 역합성·조건·수율·양자화학 계산을 다시 하지 않고 통합 자료와 지시문만 다시 만든다.

새 물질(예: 다른 약물)에 이 Skill을 적용할 때는 입력 검증(validate)까지 확인하고 전체 실행(full)은 아직 하지 않은 상태로 둘 수 있다. 이 과제에서도 실제로는 보고서 작성 시점에 전체 실행과 검증이 함께 진행되었다. 하네스 비교는 아직 수행하지 않았다. 했다고 쓰지 않는다.

GUI 프로그램의 이미지 재현 한계도 함께 적는다. Discovery Studio Visualizer의 SaveImage 자동 저장은 실패했고 원인은 밝히지 못했다. 보고서용 3D 화면 이미지(F9)는 사용자가 클라이언트 화면을 직접 캡처한 것이며, 같은 화면을 같은 조건에서 자동으로 다시 얻었다고 보장하지 않는다. 이 문제는 GUI로만 가능한 작업이므로, 자동 재현이 필요한 경우 사용자 조작 항목으로 남는다.
````

---

## 다 쓰면

저장한 파일 이름만 알려 주세요. 제가 합쳐서 쪽수를 다시 재겠습니다. 보고서를 직접 합치거나 변환하지 않아도 됩니다.
