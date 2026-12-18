# 보고서 수정 — 3. 모델과 방법 (3 / 13)

> **읽기 전용입니다. 이 파일을 고쳐 쓰지 마세요.**
>
> 이것은 지시문입니다. 산출물이 아닙니다. 저장할 곳은 아래에 적힌 `raw/section_NN.md` 뿐입니다. `results/vortioxetine_full/report_generation/revisions/` 에는 아무것도 저장하지 않습니다.
>
> 앞 대화에서 받은 다른 지시문(`continuation_prompt.md`, `trim_request_01.md`)은 모두 끝난 일입니다. 이 파일만 따르세요. 11~13절은 이미 썼습니다. 다시 쓰지 않습니다.
>
> 고칠 절의 **지금 본문을 아래에 그대로 넣어 두었습니다.** 기억에 기대지 말고 그 글을 고쳐 주세요.

## 이 묶음에서 할 일

아래 1개 절을 고쳐, **절마다 파일 하나로** 저장합니다.

- 3절 → `results/vortioxetine_full/report_generation/raw/section_03.md`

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
  powershell -NoProfile "[System.IO.File]::ReadAllText('C:\Users\KKY\OneDrive - 덕성여자대학교\바탕 화면\organic_synthesis_kgy\results\vortioxetine_full\report_generation\raw\section_03.md').Length"
  ```

- 다 되면 **센 글자 수를 알려 주세요.** 목표를 못 맞췄으면 맞췄다고 하지 말고, 몇 자까지 줄였는지 그대로 적어 주세요. 제가 확인합니다.

---

## 3. 모델과 방법

저장할 곳: `results/vortioxetine_full/report_generation/raw/section_03.md`

고칠 것:

- **2,595자 이하로 줄인다** (지금 3,212자, 617자를 덜어낸다)

지금 본문:

````markdown
## 3. 모델과 방법

이 과제는 모델 10종과 계산·시각화 프로그램 2종을 사용했다. 사용한 도구와 출처, 실행 성공과 유효 결과 확보 여부는 표 1과 같다. **실행 성공과 유효 결과 확보는 다른 개념**이다. ReactionT5v2-yield는 설치되어 추론을 수행했고 예측값도 출력했지만, 적용 범위 판정을 통과하지 못해 유효 결과로 채택되지는 않았다. MOPAC은 종료 코드 0만으로는 유효 결과를 확보하지 않으며, 수렴 확인과 물성 추출까지 마쳐야 유효 결과로 본다.

![그림 1. 모델·프로그램 10종의 실행 현황과 유효 결과 여부. 실행 성공은 설치·파일 변환·스크립트 종료를 뜻하며 예측 정확성을 뜻하지 않는다. 유효 결과 확보는 해당 단계에서 쓸 수 있는 값이 확보된 여부다. 실험 검증은 어떤 모델도 해당 없다. 이는 이 과제에서 실험을 하지 않았기 때문이며, 정상 상태다.](../results/vortioxetine_full/integrated_analysis/figures/F1_pipeline_overview.png){width=12}

| 모델/도구 | 역할 | 단계 | 공식 출처 | 입력 형식 | 실행 | 유효 결과 | 실험 검증 | 주요 결과 |
|---|:---:|---:|---|---|:---:|:---:|:---:|:---:|---|
| AiZynthFinder | 역합성 경로 탐색 | 2 | https://github.com/MolecularAI/aizynthfinder | target SMILES | ○ | ○ | × | 고유 경로 359개, 고유 반응 357개, 전략군 59개(탐색 생성 795개) |
| ASKCOS Context Recommender | 반응 조건 참고 | 1 | https://gitlab.com/mlpds_mit/askcosv2/context_recommender | reaction SMILES | ○ | ○ | × | v2 FP 모델로 조건 후보 확보, 대상 2단계 성공. 357종 전체로 확장하지 않음 |
| Parrot | 반응 조건 예측 | 3 | https://github.com/wangxr0526/Parrot | reaction SMILES | ○ | ○ | × | 조건 후보 5,355개; 고유 반응 357종 전수 |
| SynthEx | 역합성 전략 비교 | 6 | https://github.com/schwallergroup/synthex/tree/submission | target SMILES | ○ | ○ | × | 전략 3건; API 503 오류로 일부 실행 |
| Yield-BERT | 수율 예측 후보 | 4 | https://github.com/rxn4chemistry/rxn_yields | reaction SMILES | ○ | × | × | 설치·실행 성공; 적용 범위 밖으로 판정 |
| DRFP | 수율 예측 후보 | 4 | https://github.com/reymond-group/drfp | reaction SMILES | ○ | × | × | 설치·실행 성공; 적용 범위 밖으로 판정 |
| ReactionT5v2-yield | 수율 예측 | 4 | https://huggingface.co/sagawa/ReactionT5v2-yield | reaction SMILES | ○ | × | × | 호출 5,910회; 채택된 수율 0건 |
| MOPAC | 반준경험적 양자화학 | 7 | https://github.com/openmopac/mopac | 좌표(XYZ/내부좌표) | ○ | ○ | × | PM7, 분자 13종·입체구조 24개, 24/24 수렴 |
| EPI Suite | 물성 추정 | 8 | https://www.epa.gov/tsca-screening-tools/epi-suitetm-estimation-program-interface | SMILES 배치 파일 | ○ | ○ | × | 분자 11종, BP·MP 포함 4개 모듈 성공 |
| Discovery Studio Visualizer | 3D 구조·입체 환경 | 9 | https://discover.3ds.com/discovery-studio-visualizer-download | SDF/MOL | ○ | ○ | × | 구조 검증 7/7 통과, 반응 부위 12곳 분석 |

표 1. 모델·프로그램 10종(및 Discovery Studio Visualizer)의 실행 현황과 유효 결과 확보 여부. 실행 성공은 설치·파일 변환·스크립트 종료를 뜻하며 예측 정확성을 뜻하지 않는다. 유효 결과 확보는 해당 단계에서 쓸 수 있는 값이 확보된 여부다. 실험 검증은 어떤 모델도 해당 없다. 이는 이 과제에서 실험을 하지 않았기 때문이며, 정상 상태다.

사용한 모델의 버전, 체크포인트, 실행 환경은 모델 실행 매니페스트(model_execution_manifest.json)에 기록된다. 실제로 돌린 모델만 이 표에 적었다. 받아 두기만 한 모델은 실행 완료 목록에 넣지 않는다. ASKCOS Context Recommender는 Phase 1에서 대상 경로 2단계에 대해 조건 후보를 받았다. 온도는 켈빈이며 score는 시약 점수의 곱으로 수율이 아니다. amt는 단위가 정의돼 있지 않아 해석하지 않는다. ASKCOS 결과 Phase 3의 Parrot 추론으로 대체하지 않았다.

MOPAC은 버전 23.2.6, 방법 PM7, 기체상(용매 모델 없음) 조건에서 실행했다. PM7은 반경험적(semiempirical) 방법이며 DFT나 ab initio가 아니다. 최적화 방법은 EF로 통일했고, 종료 코드 0은 성공의 근거가 아니다. 수렴 확인과 기하 검증까지 마쳐야 유효 결과로 본다.

EPI Suite는 US EPA EPI Suite v4.11(2017년 7월 업데이트)을 사용했고, 모듈 버전은 MPBPWIN v1.44, KOWWIN v1.69, WSKOWWIN v1.43, WATERNT v1.02다. 배치 모드의 SMILES 입력으로 실행했으며 존재하지 않는 CLI를 만들지 않았다.

Discovery Studio Visualizer는 BIOVIA Discovery Studio 2025 Client v25.1.0, DiscoveryScript(Perl) 인터페이스를 썼다. 구조를 새로 최적화하지 않았고 Phase 7의 MOPAC 좌표를 그대로 읽었다. 표면적은 프로그램이 붙인 이름(Soft Interpolated Charge Surface)을 그대로 사용했으며, 용매 접근 가능 표면(SAS)과 같다고 단정하지 않는다.
````

---

## 다 쓰면

저장한 파일 이름만 알려 주세요. 제가 합쳐서 쪽수를 다시 재겠습니다. 보고서를 직접 합치거나 변환하지 않아도 됩니다.
