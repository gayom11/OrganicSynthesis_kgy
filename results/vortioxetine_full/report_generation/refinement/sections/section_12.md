## 12. Skill 및 연구 재현성

이 보고서는 synthesis-report Skill의 지시에 따라 작성되었다. Skill 입력은 물질명 보티옥세틴, SMILES `CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C`, InChIKey `YQNWZWMKLDQSAC-UHFFFAOYSA-N`이며, 실행 명령은 `python scripts/run_pipeline.py --mode report-only --name vortioxetine --smiles "CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C" --output-dir results/vortioxetine_full`이다. 실제 실행은 preflight, report-only 등 단계를 거치며 실패 단계도 상태로 기록해 보고서에 반영했고, 재실행은 원본 결과를 바꾸지 않고 이미 있는 결과를 다시 묶는 방식으로 할 수 있다.

같은 Skill을 수정하지 않고 아세트아미노펜(C8H9NO2, InChIKey RZVAJINKPMORJF-UHFFFAOYSA-N)에 적용하여 end-to-end로 실행하였다. 그 과정에서 범용 코드 결함 20건을 수정하였고, 회귀 시험 561개가 모두 통과한다. 검증 결과는 별도 보고서 8쪽으로 작성되었으며, 경로는 `results/reproducibility_validation/acetaminophen/report/`이다. 범용성 검증의 판정은 CONDITIONAL GO이며, 조건은 다음 네 가지이다. 그림 두 개의 파일 없음, 이 물질의 문헌 검증 미수행, Phase 2·3의 판정 미기재, 수율 목표 미달성. 이 조건들은 수정 가능한 결함이 아니라 범위에서 제외된 작업, 외부 환경 제약, 또는 측정된 부정적 결과에 해당한다. 저장소는 GitHub에 공개되었다.

Discovery Studio Visualizer의 SaveImage 자동 저장은 실패하였고 원인은 밝히지 못했다. 보고서용 3D 화면 이미지(F9)는 사용자가 클라이언트 화면을 직접 캡처한 것이며, 같은 화면을 같은 조건에서 자동으로 다시 얻었다고 보장하지 않는다. 이 문제는 GUI로만 가능한 작업이므로, 자동 재현이 필요한 경우 사용자 조작 항목으로 남는다.
