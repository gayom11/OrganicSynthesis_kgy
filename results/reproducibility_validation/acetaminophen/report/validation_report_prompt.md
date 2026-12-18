# 작업: 아세트아미노펜 범용화 검증 보고서 작성

너는 이 보고서의 **본문을 쓰는 사람**이다. 아래 자료를 읽고 보고서를
작성해 지정한 경로에 저장한다.

## 0. 가장 중요한 것

이 보고서는 **아세트아미노펜의 합성 경로 연구 보고서가 아니다.**
"기존에 만든 Skill 과 실행 스크립트가, 개발에 쓴 적 없는 새 물질에도
그대로 돌아가는가" 를 확인한 **검증 보고서**다. 결론도 그 질문에 대한
것이어야 한다.

아세트아미노펜의 합성 경로가 좋다거나 나쁘다고 쓰지 마라. 그것은 이
보고서의 주제가 아니다.

## 1. 분량과 형식

- **4~8쪽.** 8쪽을 넘기지 마라. 4쪽 아래로 줄이지도 마라.
- 한국어. 절 번호를 붙인 10개 절 (아래 §4 의 구성 그대로).
- 표를 적극적으로 써라. 같은 수치를 본문과 표에 두 번 쓰지 마라.
- 그림은 아래 §3 에 적힌 7개만 쓴다.

## 2. 절대 하지 말 것

- **없는 값을 지어내지 마라.** 자료에 없으면 "기록이 없다" 고 써라.
- **문헌이나 DOI 를 지어내지 마라.** 이 물질의 문헌 검증은 하지 않았다.
- **보티옥세틴의 수치나 문헌을 아세트아미노펜의 것으로 쓰지 마라.**
- 모델 점수를 실제 합성 성공 확률로 해석하지 마라.
- 재고에 있다는 것을 실제 구매 가능으로 해석하지 마라.
- 수율 값을 추정하거나 지어내지 마라. 유효한 수율은 **0건**이다.
- 실패한 것을 성공으로 쓰지 마라. ASKCOS 와 SynthEx 는 돌지 않았다.
- 같은 파일을 여러 번 `Edit` 하지 마라. 각 절은 **한 번의 `Write`** 로
  저장하고, 고칠 일이 있으면 그 절만 **한 번 더** `Write` 한다.

## 3. 쓸 수 있는 그림 — 7개

- **F1** 전체 파이프라인과 모델별 실행 결과
  - 파일: `results/reproducibility_validation/acetaminophen/integrated_analysis/figures/F1_pipeline_overview.png`
  - 만든 도구: matplotlib (작도). 내용은 Phase 1~9 실행 기록.
- **F2** 대표 경로와 비교 경로의 2D 구조
  - 파일: `results/reproducibility_validation/acetaminophen/route_analysis/figures/fig17_representative_route_comparison.png`
  - 만든 도구: RDKit
- **F3** AiZynthFinder 경로 분석 — 길이, 전략, 반응 분류
  - 파일: `results/reproducibility_validation/acetaminophen/route_analysis/figures/fig06_reaction_class_distribution.png`
  - 만든 도구: AiZynthFinder 출력 + matplotlib
- **F4** 조건 예측 검토와 수율 모델 적용 범위 판정
  - 파일: `results/reproducibility_validation/acetaminophen/condition_prediction/figures/p3_fig10_plausibility.png`
  - 만든 도구: Parrot 출력 + ReactionT5v2-yield 출력 + matplotlib
- **F6** MOPAC PM7 전자 구조 — 궤도 에너지와 반응 부위 전하
  - 파일: `results/reproducibility_validation/acetaminophen/quantum_chemistry/figures/fig3_reaction_site_charges.png`
  - 만든 도구: MOPAC 23.2.6 (PM7) + matplotlib
- **F7** EPI Suite 추정 물성 — 끓는점과 녹는점
  - 파일: `results/reproducibility_validation/acetaminophen/physicochemical_properties/figures/fig1_bp_mp_comparison.png`
  - 만든 도구: US EPA EPI Suite v4.11 (MPBPWIN) + matplotlib
- **F8** 반응 부위의 3D 입체 환경
  - 파일: `results/reproducibility_validation/acetaminophen/structure_visualization/figures/fig1_reaction_site_accessibility.png`
  - 만든 도구: BIOVIA Discovery Studio Visualizer (수치 계산) + matplotlib (작도)

**없는 그림 2개** (쓰지 마라, 대신 왜 없는지 §8 에 한 줄로 적어라):

- **F5** AI 예측과 문헌 실험 결과의 비교 — 이 물질의 문헌 검증을 하지 않아 없다
- **F9** Discovery Studio 로 본 3D 구조 — Discovery Studio 자동 이미지 저장이 되지 않아 사람이 직접 캡처해야 한다

## 4. 보고서 구성 (이 차례대로)

1. **검증 목적과 대상** — 왜 이 검증을 하는지, 대상 물질이 무엇인지.
   아세트아미노펜을 고른 이유(개발에 쓴 적 없는 물질, 합성 경로가 짧고
   잘 알려져 계산 부담이 작다).
2. **입력과 실행 방법** — 어떤 진입점에 무엇을 입력했는지. 새
   파이프라인을 만들지 않았다는 점.
3. **단계별 실행 결과** — 어느 단계가 돌았고 어느 단계가 돌지 않았는지.
   '완료' 가 '외부 서비스 성공' 이 아니라는 구분.
4. **두 물질의 결과가 다름** — 같은 코드가 두 물질에 다른 수를 냈다는
   것. §5 의 비교 표를 쓴다.
5. **찾아 고친 범용 코드 결함** — 20건. 가장 심각한 것(P14-13)을
   자세히, 나머지는 분류별로 묶어서.
6. **고친 뒤 기존 결과가 그대로인지** — 회귀 확인 결과.
7. **추가 분석 세 가지** — MOPAC, EPI Suite, Discovery Studio 가 새
   물질에도 돌았다는 것과 그 수치.
8. **한계와 미해결 항목** — 없는 그림 2개, 하지 않은 문헌 검증,
   미해결 항목 5건.
9. **판정** — CONDITIONAL GO. 근거와 조건을 모두 적는다.
10. **출처** — 쓴 자료 파일의 경로 목록.

## 5. 쓸 자료 — 이 수치를 그대로 써라

### 대상 물질

| 항목 | 값 |
|---|---|
| 이름 | acetaminophen (아세트아미노펜, paracetamol) |
| 입력 SMILES | `CC(=O)NC1=CC=C(C=C1)O` |
| canonical SMILES | `CC(=O)Nc1ccc(O)cc1` |
| InChIKey | `RZVAJINKPMORJF-UHFFFAOYSA-N` |
| 분자식 / 분자량 | C8H9NO2 / 151.165 |
| PubChem CID | 1983 |

### 실행

| 항목 | 값 |
|---|---:|
| 진입점 | `skill/synthesis-report/scripts/run_pipeline.py` |
| 돌린 단계 | 33종 |
| 실행 횟수 | 106회 (결함 수정 후 재실행 포함) |
| 완료 / 실패 / 미실행 | 26 / 0 / 0 |
| 사전 점검 | 11/11 |

돌지 않은 외부 서비스:
- **ASKCOS**: 로컬 HTTP 서버에 연결 실패 (WinError 10061, 연결 거부).
- **SynthEx**: 추론 상태가 success 가 아님. Phase 14 §13 에 따라 원인을
  다시 조사하지 않았다.

### 두 물질 비교 (이 표를 §4 에 그대로 써라)

| 항목 | 보티옥세틴 | 아세트아미노펜 |
|---|---:|---:|
| MCTS 가 탐색한 경로 | 795 | 221 |
| 푼 경로 (= 내보낸 경로) | 359 | 50 |
| 고유 반응 | 357 | 71 |
| 전략군 | 59 | 16 |
| 수율 예측 행 | 714 (357×2) | 142 (71×2) |
| MOPAC 분자 / 계산 | 13 / 24 | 7 / 7 |
| EPI Suite 분자 | 11 | 7 |
| Discovery Studio 분자 | 7 | 3 |

경로 수가 적은 것은 **탐색 계산 자체의 규모**이지 분석이 끝난 뒤
잘라낸 것이 아니다.

### 추가 분석 실제 수치

**MOPAC 23.2.6 / PM7 / EF** — 판정 **GO**. 계산 7건 전부 수렴.
대상 분자 M03 = N-(4-hydroxyphenyl)acetamide:
- 생성열 **-71.06985 kcal/mol** (-297.35626 kJ/mol)
- HOMO **-8.54 eV**, LUMO **-0.062 eV**, 간격 **8.478 eV**
- 쌍극자 모멘트 **2.827 D**, 점군 C1, 기울기 노름 0.01717

**EPI Suite** — 판정 **GO**. MPBPWIN v1.44 / KOWWIN v1.69 / WSKOWWIN
v1.43 전부 성공, 모듈당 7레코드, 스모크 테스트 10/10.
아세트아미노펜(M03 = N-(4-hydroxyphenyl)acetamide):

| 물성 | EPI Suite 추정 | 방법 | EPI Suite 내장 실험값 |
|---|---:|---|---:|
| 끓는점 | 340.65 °C | Adapted Stein and Brown | 기록 없음 |
| 녹는점 | 119.92 °C | Weighted Value | **170.0 °C** |
| log Kow | 0.2685 | KOWWIN | **0.46** |
| 물 용해도 | 30,350 mg/L | WSKOWWIN | **14,000 mg/L** |

내부 실험값 DB 일치 5건, 비교 18건, 외부 참조 0건.

**이 차이를 반드시 §7 이나 §8 에 적어라.** EPI Suite 의 추정값이 EPI
Suite **자신이 내장한 실험값과 크게 다르다.** 녹는점은 50 °C 차이고,
물 용해도는 2배가 넘는다. 추정값을 실측값처럼 쓰면 안 된다는 근거다.
이것을 '잘 맞았다' 고 쓰지 마라.

**Discovery Studio 2025** — 판정 **CONDITIONAL GO**. 분자 3종(M01, M02,
M03), 반응 자리 4건. MOPAC 원본 구조와 모두 일치.
- M01 원자 8 / 결합 7 / 표면적 **76.00 Å²**
- M02 원자 15 / 결합 15 / 표면적 **121.76 Å²**
- M03 원자 20 / 결합 20 / 표면적 **159.81 Å²**
- M01 의 반응 자리는 4.0 Å 안에 비결합 중원자가 **없다**(작은 분자라
  실제로 그렇다). 거리를 0 으로 적지 마라 — '없음' 이다.
- CONDITIONAL GO 인 이유: 보고서용 3D 화면 이미지 자동 저장이 되지
  않아 사람이 직접 캡처해야 한다.

### 수율 예측

- 기술적 구현 **GO** / 목표 달성 **CONDITIONAL GO**
- 예측 142행 **전부** `accepted_yield_percent` 가 null — **유효한 수율
  0건**
- Yield-BERT U2 44.51% / U1 43.70%, DRFP U2 33.61% / U1 35.76% —
  전부 적용 범위 밖
- 보티옥세틴과 결론은 같지만 **이번 물질의 측정값으로 따로 판정했다.**
  자동으로 null 처리한 것이 아니다.

### 근거와 그림

| 항목 | 값 |
|---|---:|
| 통합 근거 | 119건 |
| 그림 계획 / 파일 있음 / 없음 | 9 / 7 / 2 |

### 찾아 고친 범용 코드 결함 — 20건

치명 8 · 높음 5 · 중간 6 · 낮음 1

- **P14-01** (치명) 새 물질로 돌렸는데 보고서 근거 단계가 보티옥세틴 결과를 읽고 거기에 덮어썼다
- **P14-02** (높음) 그림이 제출용 report/figures 폴더에 그려졌다
- **P14-03** (치명) 경로 분석의 package 단계가 TypeError: main() takes 0 positional arguments but 1 was given 으로 죽었다
- **P14-04** (높음) 조건 예측 단계가 
- **P14-05** (중간) 조건 일관성 검사 1건 실패 — '조건 성분이 모두 구조로 해석됨: 해석 실패 1건'
- **P14-06** (치명) 수율 하위 단계 21개가 전부 실패했다
- **P14-07** (치명) 수율 추론이 ModuleNotFoundError: No module named 'torch' / 'drfp' 로 실패했다
- **P14-08** (치명) ORD 보유 평가 단계가 all_ord_reaction_uniq_with_attr20240506_v3_test
- **P14-09** (치명) 수율 검사가 새 물질에서 KeyError 와 잘못된 실패를 냈다
- **P14-10** (치명) 수율 검사가 manifests/yield_inference_manifest
- **P14-11** (높음) 아세트아미노펜의 phase3_summary
- **P14-12** (낮음) 새 물질의 결과 파일에 '보티옥세틴 특허의 조건을 섞지 않았다', '보티옥세틴 반응들에는 실측 정답이 없다' 같은 문장이 적혔다
- **P14-13** (치명) 아세트아미노펜 폴더에 보티옥세틴 문헌·특허 등록부가 통째로 쓰였다
- **P14-14** (높음) 아세트아미노펜 구조 근거 8건의 출처가 전부 'results/vortioxetine_full/structure_visualization/structure_valida
- **P14-15** (중간) ds_figures 단계가 ValueError: could not convert string to float: '' 로 죽었다
- **P14-16** (높음) EPI Suite 와 Discovery Studio 의 뒷단계(파싱·분석·그림·스모크·꾸러미)가 오케스트레이터에 아예 등록되어 있지 않았다
- **P14-17** (중간) mopac 단계가 없는 파일 bond_changes
- **P14-18** (중간) EPI Suite 스모크 테스트가 10개 중 4개 분자에서 '입력 SMILES 와 출력 SMILES 가 다르다' 며 실패했다
- **P14-19** (중간) build_phase8_package
- **P14-20** (중간) MOPAC 판정이 두 가지 엉뚱한 사유로 NO-GO 였다

**P14-13 을 자세히 써라.** 문헌·특허 등록부는 사람이 보티옥세틴을
조사해 소스 코드 안에 표로 정리한 자료인데, 스크립트가 대상 물질을 알
방법이 없어 아세트아미노펜 폴더에 그대로 썼다. 보티옥세틴 특허 11건,
패밀리 9개, 화합물 28종, 실시예 X019 가 아세트아미노펜의 근거인 것처럼
들어갔다. 등록부가 제 대상을 선언하게 하고, 다른 물질이면 자료를 쓰지
않고 사유만 적게 고쳤다. **이 결함은 처음 실행에서는 드러나지 않았고,
`--mode resume` 재개 검증 중에 드러났다.**

### 회귀 확인 (고친 뒤 보티옥세틴이 그대로인지)

**사본에서만** 다시 돌려 원본과 비교했다.

| 재생성한 것 | 결과 |
|---|---|
| 문헌 등록부 | 출처 11건·패밀리 9개·전문 2건·실시예 18건·화합물 28종, 생성 시각 빼고 완전 동일 |
| `phase4_summary.json` | 58개 항목 중 차이 1개 — 탈하드코딩한 문장 자체 (24/24, 252개 파일은 동일) |
| `phase7_summary.json` | GO 유지, 생성열 39.289 동일, 분자 13종·증거 85건·반응 자리 14건 그대로 |
| `phase9_summary.json` | 103개 항목 중 `source_file` 차이 0건 |
| `verify_phase4.py` | 24/24, 714 = 357×2, R004/R005/R017, 359/359 재현 |

바뀌면 안 되는 파일: `check_integrity.py` 8묶음 156파일 전부 동일,
교수님 예제 31/31 그대로. 별도 해시 대조에서 `results/vortioxetine`,
`results/vortioxetine_full`, 교수님 예제, `report` 모두 변경 0건.

회귀 테스트: **13묶음 560개 전부 통과** (기존 518 + 이번 42).
이식성 검사: 문제 0건, 검토 1건.

### 미해결 항목 — 5건

- **P14-O1** 수율 모델의 통제군·보유 평가 입력(eval_input_controls.json, eval_input_bh400.json, eval_input_bh_test1_heldout.json, eval_in
- **P14-O2** USPTO 미세조정 체크포인트(uspto_gram_smooth_random_test_epochs_2_pretrained, uspto_milligram_...)가 이 기계에 없고, ReactionT5
- **P14-O3** ASKCOS 호출이 WinError 10061 (연결 거부) 로 실패했다. askcos_raw.json 을 만들지 않았다.
- **P14-O4** Phase 14 시작 때 적은 baseline_integrity.json 은 폴더마다 트리 해시 한 개만 담았고 계산 방법을 남기지 않아 똑같이 다시 계산할 수 없었다. 파일 수와 바이트 합계는 네
- **P14-O5** 보고서 그림 설명과 한계 문구는 보티옥세틴 결과를 보고 사람이 쓴 글이다. 다른 물질로 돌리면 그 설명이 들어맞지 않을 수 있다.

### 판정 — CONDITIONAL GO

근거:
- 핵심 단계(경로·조건·수율·통합·근거)가 모두 결과 파일을 남겼다.
- 추가 분석 세 가지(MOPAC·EPI Suite·Discovery Studio)가 실제로 돌아 판정을 남겼다.
- 앞 물질의 문헌 자료를 이 물질의 근거로 쓰지 않았다. 등록부가 다른 물질의 것임을 기록으로 남겼다.
- 회귀 테스트 559개가 모두 통과했다.

조건:
- 보고서 그림 2개의 파일이 없다 (F5, F9).
- 이 물질의 문헌 검증은 하지 않았다. 등록부가 앞 물질의 것이라 쓰지 않았고, 새 문헌 조사는 Phase 14 §24 가 범위 밖으로 둔 작업이다.
- Phase 2·3 은 원래부터 문서에 GO 판정을 적지 않은 단계라 'not_recorded' 로 남았다. 없는 판정을 지어내지 않았다.
- 수율 예측은 기술적 구현 GO / 목표 달성 CONDITIONAL GO 다. 보티옥세틴과 같은 결론이지만 이번 물질의 측정값으로 따로 판정했다.

## 6. 저장 방법

보고서를 **한 번의 `Write`** 로 아래 경로에 저장한다.

```
results/reproducibility_validation/acetaminophen/report/acetaminophen_validation_report.md
```

절을 나눠 여러 번 쓰지 마라. 전체를 한 파일로 쓴다. 저장한 뒤 분량이
8쪽을 넘을 것 같으면 **한 번만** 줄여서 다시 쓰고, 그래도 안 되면
줄인 결과와 사유를 마지막 줄에 적는다. 같은 파일을 세 번 이상 쓰지
마라.

## 7. 출처 파일 (§10 에 쓸 목록)

- `results/reproducibility_validation/acetaminophen/validation/phase14_summary.json`
- `results/reproducibility_validation/acetaminophen/validation/issues_and_fixes.json`
- `results/reproducibility_validation/acetaminophen/validation/stage_status.json`
- `results/reproducibility_validation/acetaminophen/validation/execution_manifest.json`
- `results/reproducibility_validation/acetaminophen/validation/report_validation.json`
- `results/reproducibility_validation/acetaminophen/validation/preserved_files.json`
- `results/reproducibility_validation/acetaminophen/route_analysis/phase2_summary.json`
- `results/reproducibility_validation/acetaminophen/yield_prediction/phase4_summary.json`
- `results/reproducibility_validation/acetaminophen/quantum_chemistry/phase7_summary.json`
- `results/reproducibility_validation/acetaminophen/physicochemical_properties/phase8_summary.json`
- `results/reproducibility_validation/acetaminophen/structure_visualization/phase9_summary.json`
- `results/reproducibility_validation/acetaminophen/integrated_analysis/integrated_evidence.json`
- `docs/phase14_reproducibility_validation.md`
