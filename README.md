# AI 신약 유기합성학 기말 프로젝트

물질 이름과 SMILES 를 받아 AI 모델로 **합성 경로·반응 조건·산출율**을
예측하고, 구조를 계산·시각화해 한국어 합성 보고서를 만드는 Skill 이다.

분석한 물질: **보티옥세틴 (vortioxetine)**
- SMILES: `CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C`
- 분자식: `C18H22N2S`
- 분자량: `298.45`
- InChIKey: `YQNWZWMKLDQSAC-UHFFFAOYSA-N`

> 이 README 는 결과 파일에서 자동으로 만든다.
> `python skill/synthesis-report/scripts/build_readme.py --root .`

---

## 설치

단계마다 쓰는 Python 환경이 다르다. 모델들의 의존성이 서로 충돌해서 **하나로 합칠 수 없다.**

```
# 환경 7개를 각각 만든다 (aizynth, core, drfp, parrot, parrot39, synthex, yieldbert)
micromamba create -n <환경> python=<판> -y
micromamba run -n <환경> python -m pip install \
    -r environments/<환경>.requirements.txt
```

각 환경의 Python 판과 담당 단계는 `environments/README.md` 의 표에 있다.

외부 프로그램(MOPAC, EPI Suite, Discovery Studio Visualizer)과 API 키는 `.env` 로 지정한다. `.env.example` 를 `.env` 로 복사해서 경로만 채우면 된다.

**없는 것이 있어도 괜찮다.** 외부 프로그램이 없으면 그 추가 분석 단계만 건너뛰고, 핵심 분석과 보고서 작성은 그대로 된다.

키 값은 `.env` 에만 적는다. `.env` 는 git 에서 제외된다. `.env.example` 에는 실제 키를 적지 않는다.

## 다른 물질로 쓰기

이 Skill 은 vortioxetine 에 묶여 있지 않다. 새 물질은 이렇게 돌린다.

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

없는 외부 프로그램이 있으면 **그 단계만 건너뛰고 나머지는 계속한다.**
핵심 분석과 보고서 작성은 추가 분석 없이도 된다.

범용 실행 코드에 특정 물질·사용자·절대 경로가 박혀 있는지 검사한다.

```
python skill/synthesis-report/scripts/check_portability.py --root .
```

현재: **문제 0건**, 검토 1건, 인자로 덮어쓸 수 있는 기본값 153건.

## 구성

| 위치 | 내용 |
|---|---|
| `skill/synthesis-report/SKILL.md` | 범용 실행 지침. 입력·실행·결과 해석·보고서·금지 사항 |
| `skill/synthesis-report/references/` | 단계별 상세 방법론. 해당 단계를 할 때만 읽는다 |
| `skill/synthesis-report/scripts/` | 실행·분석·검증 코드 |
| `results/vortioxetine_full/` | 이 물질의 분석 결과. 원시 출력부터 통합 근거까지 |
| `environments/` | Python 환경 잠금 파일과 설치 방법 |
| `docs/` | 단계별 수행 기록, 한계, 검증과 수정 이력 |
| `tests/` | 회귀 시험 |
| `ai_synthesis_final_project_example/` | 교수님 제출 예시. **수정하지 않는다** |

## 쓴 모델과 프로그램

| 모델 | 역할 | 실행 | 유효 결과 | 공식 출처 |
|---|---|:---:|:---:|---|
| AiZynthFinder | 역합성 경로 탐색 | ○ | ○ | [출처](https://github.com/MolecularAI/aizynthfinder) |
| SynthEx | 역합성 전략 비교 | ○ | ○ | [출처](https://github.com/schwallergroup/synthex) |
| ASKCOS Context Recommender | 반응 조건 참고 | ○ | ○ | [출처](https://gitlab.com/mlpds_mit/askcosv2/context_recommender) |
| Parrot | 반응 조건 예측 | ○ | ○ | [출처](https://github.com/wangxr0526/Parrot) |
| Yield-BERT | 수율 예측 후보 | ○ | × | [출처](https://github.com/rxn4chemistry/rxn_yields) |
| DRFP | 수율 예측 후보 | ○ | × | [출처](https://github.com/reymond-group/drfp) |
| ReactionT5v2-yield | 수율 예측 | ○ | × | [출처](https://huggingface.co/sagawa/ReactionT5v2-yield) |
| MOPAC | 반준경험적 양자화학 | ○ | ○ | [출처](https://github.com/openmopac/mopac) |
| EPI Suite | 물리화학적 물성 추정 | ○ | ○ | [출처](https://www.epa.gov/tsca-screening-tools) |
| Discovery Studio Visualizer | 3D 구조와 입체 환경 | ○ | ○ | [출처](https://discover.3ds.com/discovery-studio-visualizer-download) |

실행 성공 10종, 쓸 수 있는 결과를 얻은 것 7종, 실험으로 검증된 것 0종.

**실행에 성공한 것과 그 출력을 쓸 수 있다는 것은 다르다.**
수율 모델 3종은 정상 작동했지만 이 반응들이 적용 범위를 벗어나
**채택된 수율이 0건이다.** 그래서 어느 단계에도 수율을 제시하지
않고 전체 경로 수율도 계산하지 않았다. 원시 출력은 원시 출력으로
따로 보존했다.

실험 검증이 전부 비어 있는 것은 정상이다. 이 과제는 실험을 하지 않았다.

## 얻은 것

| 항목 | 수 |
|---|---:|
| 합성 경로 | 359 |
| 서로 다른 반응 | 357 |
| 분석한 분자 | 13 |
| 계산한 입체구조 | 24 |
| 물성 추정 | 11 |
| 구조 시각화 | 10 |
| 문헌 출처 | 11 |
| 문헌 실험 예시 | 18 |
| **추적 가능한 근거** | **239** |

경로 수와 반응 수는 다른 것이다. 섞어 쓰지 않는다.

## 단계별 판정

| 단계 | 한 일 | 기술 구현 | 목표 달성 |
|---|---|---|---|
| Phase 1 | 환경 구축과 실제 추론 | GO | GO |
| Phase 2 | 경로 생성과 비교 | not_recorded | not_recorded |
| Phase 3 | 반응 조건 예측 | not_recorded | not_recorded |
| Phase 4 | 산출율 예측과 적용 판정 | GO | CONDITIONAL GO |
| Phase 5 | 문헌·특허 대조 | CONDITIONAL GO | CONDITIONAL GO |
| Phase 6 | 다른 모델과 교차 비교 | GO | CONDITIONAL GO |
| Phase 7 | 반준경험적 양자화학 계산 | GO | GO |
| Phase 8 | 물리화학적 물성 추정 | GO | GO |
| Phase 9 | 3D 구조 분석과 시각화 | GO | GO |

`not_recorded` 는 그 단계가 판정을 적지 않았다는 뜻이다.
없는 판정을 지어내지 않았다.

## Skill 최적화 (Phase 11)

SKILL.md 는 새 물질이 들어올 때마다 읽는 문서다. 길면 안 읽힌다.
상세 방법론을 `references/` 로 옮기고 핵심 실행 지침만 남겼다.

| 항목 | 이전 | 이후 |
|---|---:|---:|
| 줄 수 | 1034 | 511 |
| 바이트 | 55143 | 24495 |
| 절 수 | 31 | 9 |
| 번호 항목 | 134 | 58 |

**55.6% 줄였다.** 상세 방법론은 참고 문서 12개(1473줄)로 옮겼고,
해당 단계를 수행할 때만 읽는다.

규칙이 사라지지 않았는지 옛 문서와 하나씩 대조했다.
남은 그대로 65개, 같은 주제로 합쳐진 것 50개, 표로 바꾼 설명 항목 19개.
대조표: `results/vortioxetine_full/skill_optimization/rule_mapping.csv`

문서가 가리키는 파일이 실제로 있는지도 검사한다. 현재 **없는 참조 0건**.

## 보고서

**본문은 Solar Pro4 가 쓴다.** 코딩 에이전트는 본문을 쓰지 않는다.
표, 그림, 근거 패키지, 작성 지시문, 변환·검증 도구까지 만든다.

- 작성 모델: **Solar Pro4** (`upstage/solar-pro4`), 하네스: **OpenCode**
- 계획: 13개 절, 19쪽 (상한 20쪽)
- 작성 지시문: `results/vortioxetine_full/integrated_analysis/solar_pro4_report_prompt.md`

작업은 두 갈래다. 계산과 자료 준비는 위 `run_pipeline.py` 가 하고,
본문은 OpenCode 에서 Solar Pro4 가 쓴다.

```
# 본문 작성 — OpenCode 에서 Solar Pro4 가 한다
opencode run -m upstage/solar-pro4 \
    "$(cat results/vortioxetine_full/integrated_analysis/solar_pro4_report_prompt.md)"
```

자세한 실행 순서(키 등록, 모델 확인)는
`results/vortioxetine_full/report_generation/RUN_IN_OPENCODE.md` 에 있다.

변환과 검증은 다시 코딩 에이전트가 한다.

```
python skill/synthesis-report/scripts/md_to_docx.py <보고서.md> <보고서.docx>
python skill/synthesis-report/scripts/check_pages.py --docx <보고서.docx> --pdf <보고서.pdf> --limit 20
python skill/synthesis-report/scripts/check_numbers.py --report <보고서.md> --dir results/vortioxetine_full
```

쪽수는 **변환한 뒤에** 센다. Markdown 줄 수로 짐작하지 않는다.

## 남은 것

| 항목 | 주제 | 상태 | 내용 |
|---|---|---|---|
| U1 | Discovery Studio 3D 화면 이미지 | `resolved` | DiscoveryScript 의 SaveImage 는 끝내 파일을 만들지 못했다. 사용자가 창을 앞으로 가져온 상태에서 분자 7종을 실행했으나 형식 인자 8가지(… |
| U2 | SynthEx 전체 경로 검증 | `blocked_by_external_service` | 제공자 쪽 503 오류가 세 차례 실행에 걸쳐 지속됐다. |
| U3 | ASKCOS 조건 예측의 적용 범위 | `partial_coverage` | 모델은 Phase 1 에서 실제로 실행됐다. Docker 로 띄운 context_recommender v2 FP 가 응답했고, 공식 예제에서 후보 10개를 받았으… |
| U4 | 유효한 AI 수율 예측값 | `negative_result` | 714행 전부 적용 범위 밖으로 판정되어 채택된 수율이 없다. 부정적 결과이지 미완의 작업이 아니다. |
| U5 | 원문 접근 실패 문헌 2건 | `access_failed` | J. Med. Chem. 2011 (10.1021/jm101459g) 실험 절, RSC Adv. 2024 (10.1039/D3RA06391G) 본문. |
| U6 | Phase 2·3 의 명시적 판정 미기재 | `documentation_gap` | 두 단계는 작업을 마쳤으나 GO / CONDITIONAL GO 를 요약 문서에 따로 적지 않았다. 판정 미기재 단계: 2, 3 |

보고서 작성을 막는 항목: **0건**.

## 재현

```
# 바뀌면 안 되는 원본이 그대로인지
python skill/synthesis-report/scripts/check_integrity.py --root . \
    --baseline results/vortioxetine_full/integrated_analysis/frozen_baseline_hashes.json

# 회귀 시험
python -m unittest discover -s tests/<묶음>
```

앞 단계의 판정을 뒤에서 바꾸지 않았다.

- 경로 순위: 그대로
- 수율 적용 판정: 그대로
- 문헌 등급: 그대로

## 제출물

| 파일 | 무엇인가 |
|---|---|
| `report/vortioxetine_synthesis_report.docx` | **최종 과제 보고서** (vortioxetine) — DOCX |
| `report/vortioxetine_synthesis_report.pdf` | **최종 과제 보고서** (vortioxetine) — PDF |
| `report/vortioxetine_synthesis_report.md` | **최종 과제 보고서** (vortioxetine) — 원본 Markdown |
| `results/reproducibility_validation/acetaminophen/report/acetaminophen_validation_report.pdf` | 재현성 검증 보고서 (acetaminophen) — **추가 자료** |
| `results/reproducibility_validation/acetaminophen/report/acetaminophen_validation_report.docx` | 재현성 검증 보고서 (acetaminophen) — **추가 자료** |

**두 보고서는 역할이 다르다.**

- 최종 과제 보고서가 **과제 본체**다. 평가 대상이다.
- 재현성 검증 보고서는 **같은 Skill 이 다른 물질에도 도는지 확인한 추가 자료**다. 과제 보고서를 대신하지 않는다.

## 다른 물질로 한 재현성 검증

이 Skill 이 한 물질에만 맞춰진 것이 아님을 보이려고, **손대지 않은 같은 코드**로 다른 물질을 끝까지 돌렸다.

| 항목 | 값 |
|---|---|
| 물질 | acetaminophen |
| SMILES | `CC(=O)Nc1ccc(O)cc1` |
| InChIKey | `RZVAJINKPMORJF-UHFFFAOYSA-N` |
| 판정 | **CONDITIONAL GO** |
| 검증 보고서 | 8쪽, 그림 7장, 표 6개 |
| 고친 범용 코드 결함 | 20건 |
| 회귀 시험 | 561개 전부 통과 |

결과는 `results/reproducibility_validation/` 아래에 **본 분석 결과와 완전히 분리해** 두었다.
수행 기록은 `docs/phase14_reproducibility_validation.md` 다.

실행 로그 원본은 `logs/` 에 있고 저장소에서는 제외된다. 검증 근거로 쓴 로그는 `results/reproducibility_validation/acetaminophen/submission_logs/` 에 사본으로 넣었다. 사본에서는 경로의 로컬 사용자명만 자리표로 바꿨고, 명령 인자와 출력은 그대로다 (`validation/submission_logs_manifest.json` 에 규칙과 원본·사본 해시를 적어 두었다).

### CONDITIONAL GO 가 무슨 뜻인가

**잘못된 것을 고치다 만 상태라는 뜻이 아니다.** 이 판정은 '기존 Skill 이 새 물질에도 그대로 도는가' 에 대한 것이지, 그 물질의 합성 경로가 좋다는 뜻이 아니다.

조건이 붙은 이유 4가지:

1. 보고서 그림 2개의 파일이 없다 (F5, F9).
2. 이 물질의 문헌 검증은 하지 않았다. 등록부가 앞 물질의 것이라 쓰지 않았고, 새 문헌 조사는 Phase 14 §24 가 범위 밖으로 둔 작업이다.
3. Phase 2·3 은 원래부터 문서에 GO 판정을 적지 않은 단계라 'not_recorded' 로 남았다. 없는 판정을 지어내지 않았다.
4. 수율 예측은 기술적 구현 GO / 목표 달성 CONDITIONAL GO 다. 보티옥세틴과 같은 결론이지만 이번 물질의 측정값으로 따로 판정했다.

네 가지 모두 **고칠 수 있는데 안 고친 것이 아니라**, 범위에서 뺀 작업이거나 외부 환경 제약이거나 측정된 부정적 결과다. 자세한 구분은 `results/reproducibility_validation/acetaminophen/validation/issues_and_fixes.json` 에 있다.

## 쓰지 않은 것

- 실험. 이 저장소의 모든 수치는 계산·예측·문헌 조사의 산물이다
- API 키. 환경 변수와 git 제외 `.env` 로만 다룬다. `.env.example` 참고
- EPI Suite 실행 파일. EPA 저작권이라 저장소에 넣지 않는다
