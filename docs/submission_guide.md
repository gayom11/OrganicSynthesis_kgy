# 제출 안내

AI 신약 유기합성학 기말 프로젝트 제출물 목록과 확인 방법이다.

## 제출 항목

| 항목 | 위치 | 비고 |
|---|---|---|
| GitHub 저장소 | https://github.com/gayom11/OrganicSynthesis_kgy | 공개 |
| **최종 과제 보고서 (PDF)** | `report/vortioxetine_synthesis_report.pdf` | **평가 대상 본체** |
| **최종 과제 보고서 (DOCX)** | `report/vortioxetine_synthesis_report.docx` | 같은 내용 |
| 재현성 검증 보고서 | `results/reproducibility_validation/acetaminophen/report/acetaminophen_validation_report.pdf` | **추가 자료** |
| Skill | `skill/synthesis-report/SKILL.md` | 범용 실행 지침 |

**두 보고서를 헷갈리면 안 된다.**

보티옥세틴 보고서가 과제 본체다. 아세트아미노펜 보고서는 같은 Skill 이
다른 물질에도 도는지 확인한 추가 자료이며, 과제 보고서를 대신하지 않는다.

## 보고서 제원

| | 보티옥세틴 (본체) | 아세트아미노펜 (추가) |
|---|---:|---:|
| 쪽수 | 20쪽 | 8쪽 |
| 절 | 13개 | 10개 |
| 그림 | 9장 | 7장 |
| 본문 작성 | Solar Pro4 | Solar Pro4 |

두 보고서의 본문은 모두 Solar Pro4 가 썼다. 코딩 에이전트는 표, 그림,
근거 패키지, 작성 지시문, 변환·검증 도구를 만들었고 본문은 쓰지 않았다.

## Skill 실행 방법

새 물질을 넣어 같은 분석을 돌리는 방법이다.

```
# 1. 무엇이 준비됐는지 먼저 본다 (아무것도 실행하지 않는다)
python skill/synthesis-report/scripts/run_pipeline.py --mode preflight \
    --name <이름> --smiles "<SMILES>" --output-dir results/<이름>

# 2. 전부 실행한다
python skill/synthesis-report/scripts/run_pipeline.py --mode full \
    --name <이름> --smiles "<SMILES>" --output-dir results/<이름>

# 3. 보고서 작성 지시문을 만든다
python skill/synthesis-report/scripts/build_report_prompt.py --root . \
    --results-dir results/<이름>
```

설치는 `README.md` 의 '설치' 절과 `environments/README.md` 를 본다.
외부 프로그램이 없으면 **그 추가 분석 단계만 건너뛰고** 핵심 분석과
보고서 작성은 그대로 된다.

## 주요 재현성 검증 결과

손대지 않은 같은 코드로 아세트아미노펜을 끝까지 돌렸다. 두 물질의 결과가
실제로 다른 값이 나왔다는 것이 물질이 섞이지 않았다는 증거다.

| 항목 | 보티옥세틴 | 아세트아미노펜 |
|---|---:|---:|
| MCTS 탐색 경로 | 795 | 221 |
| 푼 경로 | 359 | 50 |
| 고유 반응 | 357 | 71 |
| 수율 예측 행 | 714 | 142 |
| MOPAC 분자 / 계산 | 13 / 24 | 7 / 7 |
| EPI Suite 분자 | 11 | 7 |
| Discovery Studio 분자 | 7 | 3 |

- 범용 코드 결함 **20건**을 찾아 고쳤다.
- 회귀 시험 **561개** 전부 통과한다.
- 보티옥세틴 결과와 교수님 예제는 해시로 그대로임을 확인했다.
- 실행 근거 로그 **106개**를
  `results/reproducibility_validation/acetaminophen/submission_logs/` 에
  넣었다.

수행 기록은 `docs/phase14_reproducibility_validation.md` 다.

## 알려진 제한 사항

숨기지 않고 적는다.

1. **유효한 AI 수율 예측값이 0건이다.** 수율 모델 3종은 정상 작동했으나
   이 반응들이 적용 범위를 벗어나 채택된 수율이 없다. 그래서 어느
   단계에도 수율을 제시하지 않고 전체 경로 수율도 계산하지 않았다.
   측정해서 얻은 부정적 결과이지 미완의 작업이 아니다.
2. **실험 검증은 하지 않았다.** 저장소의 모든 수치는 계산·예측·문헌
   조사의 산물이다.
3. **Discovery Studio 의 자동 이미지 저장이 실패했다.** 3D 구조
   이미지는 사람이 직접 화면을 캡처해 얻었다. 실제 캡처와 자동 저장
   결과를 섞어 적지 않았다.
4. **SynthEx 전체 경로 검증은 제공자 쪽 503 오류로 막혔다.**
5. **ASKCOS 는 아세트아미노펜 실행 때 연결이 거부됐다**(WinError 10061).
   보티옥세틴에서는 실제로 응답을 받았다. 실패를 성공으로 적지 않았다.
6. **원문을 못 구한 문헌 2건이 있다.**
7. **아세트아미노펜의 문헌 검증은 하지 않았다.** 문헌 등록부가
   보티옥세틴 자료여서 다른 물질에 그대로 쓰지 않고, 쓰지 않았음을
   기록으로 남겼다.
8. **Phase 2·3 은 요약 문서에 명시적 판정을 적지 않았다.** 없는 판정을
   지어내지 않고 `not_recorded` 로 두었다.
9. **모델 점수는 실제 합성 성공 확률이 아니다.** 재고 목록에 있다는 것도
   실제로 살 수 있다는 뜻이 아니다.
10. **보고서의 그림 설명과 한계 문구는 사람이 쓴 글이라** 물질이 바뀌면
    들어맞지 않을 수 있다. 고지로 남겼다.

제한 사항의 성격 구분(코드 결함 / 외부 제약 / 범위 밖 / 적용 범위 한계 /
측정된 부정적 결과)은
`results/reproducibility_validation/acetaminophen/validation/open_items_reconciliation.json`
에 있다. **남은 코드 결함은 0건이다.**

## 저장소에 넣지 않은 것

- **EPI Suite 실행 파일.** 미국 EPA 저작물이라 재배포하지 않는다.
  `EPISUITE_DIR` 환경 변수로 설치 경로를 지정한다.
- **Discovery Studio Visualizer 설치본.** BIOVIA 상용 제품이다.
- **모델 가중치와 학습 데이터.** 공식 출처에서 받는다. URL 은
  `config/model_sources.json` 에 확인 방법과 함께 적었다.
- **API 키.** 환경 변수와 git 제외 `.env` 로만 다룬다.
- **교수님 제공 예제 원본.** 수정하지도 올리지도 않았다.
- **실행 로그 원본 `logs/`.** 재현성 검증에 쓴 106개만 사본으로 넣었다.
