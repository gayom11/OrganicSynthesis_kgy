## 12. Skill 및 연구 재현성

이 보고서는 synthesis-report Skill의 지시에 따라 작성되었다. Skill 입력과 실행 순서는 다음과 같다.

- 입력: 물질명 보티옥세틴, SMILES `CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C`, 분자식 `C18H22N2S`, 분자량 `298.45`, InChIKey `YQNWZWMKLDQSAC-UHFFFAOYSA-N`, 염 형태 `single_component`.
- 실행 명령: `python scripts/run_pipeline.py --mode full --name vortioxetine --smiles \"CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C\" --output-dir results/vortioxetine_full`
- 실제 실행은 preflight, report-only 등으로 단계적으로 수행했고, 실패 단계도 상태로 기록해 보고서에 반영했다.

재실행은 원본 결과를 바꾼 뒤가 아니라, 이미 있는 결과를 다시 묶는 방식으로 할 수 있다. 모델을 다시 돌리지 않고 보고서 근거만 다시 만들 때는 다음 명령을 사용한다.

- `python scripts/run_pipeline.py --mode report-only --name vortioxetine --smiles \"...\" --output-dir results/vortioxetine_full`

이 명령은 역합성·조건·수율·양자화학 계산을 다시 하지 않고 통합 자료와 지시문만 다시 만든다.

새 물질에 이 Skill을 적용할 때는 입력 검증(validate)까지 확인할 수 있다. 전체 실행(full)은 아직 하지 않은 상태로 둘 수 있다. 하네스 비교는 아직 수행하지 않았다.

GUI 프로그램의 이미지 재현 한계도 함께 적는다. Discovery Studio Visualizer의 SaveImage 자동 저장은 실패했고 원인은 밝히지 못했다. 보고서용 3D 화면 이미지(F9)는 사용자가 클라이언트 화면을 직접 캡처한 것이며, 같은 화면을 같은 조건에서 자동으로 다시 얻었다고 보장하지 않는다. 이 문제는 GUI로만 가능한 작업이므로, 자동 재현이 필요한 경우 사용자 조작 항목으로 남는다.
