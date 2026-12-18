# 보고서 수정 — 10. Discovery Studio 구조 및 접근성 분석 (10 / 13)

> **읽기 전용입니다. 이 파일을 고쳐 쓰지 마세요.**
>
> 이것은 지시문입니다. 산출물이 아닙니다. 저장할 곳은 아래에 적힌 `raw/section_NN.md` 뿐입니다. `results/vortioxetine_full/report_generation/revisions/` 에는 아무것도 저장하지 않습니다.
>
> 앞 대화에서 받은 다른 지시문(`continuation_prompt.md`, `trim_request_01.md`)은 모두 끝난 일입니다. 이 파일만 따르세요. 11~13절은 이미 썼습니다. 다시 쓰지 않습니다.
>
> 고칠 절의 **지금 본문을 아래에 그대로 넣어 두었습니다.** 기억에 기대지 말고 그 글을 고쳐 주세요.

## 이 묶음에서 할 일

아래 1개 절을 고쳐, **절마다 파일 하나로** 저장합니다.

- 10절 → `results/vortioxetine_full/report_generation/raw/section_10.md`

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
  powershell -NoProfile "[System.IO.File]::ReadAllText('C:\Users\KKY\OneDrive - 덕성여자대학교\바탕 화면\organic_synthesis_kgy\results\vortioxetine_full\report_generation\raw\section_10.md').Length"
  ```

- 다 되면 **센 글자 수를 알려 주세요.** 목표를 못 맞췄으면 맞췄다고 하지 말고, 몇 자까지 줄였는지 그대로 적어 주세요. 제가 확인합니다.

---

## 10. Discovery Studio 구조 및 접근성 분석

저장할 곳: `results/vortioxetine_full/report_generation/raw/section_10.md`

고칠 것:

- **1,887자 이하로 줄인다** (지금 2,335자, 448자를 덜어낸다)
- 그림 경로를 `../results/vortioxetine_full/structure_visualization/figures/fig1_reaction_site_accessibility.png` 로 바꾼다 (`../` 가 빠졌다)
- 그림 경로를 `../results/vortioxetine_full/structure_visualization/figures/fig3_dsv_3d_structures.png` 로 바꾼다 (`../` 가 빠졌다)
- 그림 폭을 `{width=12}` 로 바꾼다 (2장)
- 아래 2문장은 다른 절에 같은 말이 이미 있습니다. **여기서 뺍니다** (약 154자):
-   “구조를 새로 최적화하지 않았고, MOPAC 좌표를 그대로 사용했다.” — 3절에 있음
-   “Discovery Studio가 만든 표면의 이름은 프로그램이 붙인 것을 그대로 사용했으며(Soft Interpolated Charge Surface), 용매 접” — 3절에 있음

지금 본문:

````markdown
## 10. Discovery Studio 구조 및 접근성 분석

### 10.1 구조 검증

Discovery Studio Visualizer는 Phase 7 MOPAC PM7 최적화 좌표에서 분자 7종(M01~M07)의 구조를 읽어 MOPAC 원본과 대조했다. 검증 항목은 원자 수, 원소 조성, 원자 순서, 원소 순서, 좌표, 결합 수, 결합 연결성, 비방향족 결합 차수 8가지였다. **7/7 통과**했고, 좌표·원자 수·결합을 MOPAC 원본과 대조한 결과 최대 차이는 0.00 Å이었다. 구조를 새로 최적화하지 않았고, MOPAC 좌표를 그대로 사용했다.

Discovery Studio가 만든 표면의 이름은 프로그램이 붙인 것을 그대로 사용했으며(Soft Interpolated Charge Surface), 용매 접근 가능 표면(SAS)과 같다고 단정하지 않는다.

### 10.2 반응 부위 입체 접근성

반응 부위 12곳에 대해, Discovery Studio가 MOPAC 좌표에서 직접 읽은 원자 사이 거리와 분자 표면적을 구하고, 그 거리에서 산술로 이웃 원자 수를 세었다. Discovery Studio가 직접 계산한 값과 거기서 산술로 센 값은 구분했다.

주요 수치는 다음과 같다(반응 부위 접근성 분석, T5 참조).

- X004 반응물 M01 C2: nearest nonbonded heavy atom 2.407 Å, 4 Å 내 heavy atom 9개 중 nonbonded 6개
- X004 반응물 M02 S6: nearest 2.732 Å, 4 Å 내 heavy 4개 중 nonbonded 3개
- X019 반응물 M06 N13: nearest 2.417 Å, 4 Å 내 heavy 6개 중 nonbonded 5개
- X019 반응물 M07 C2: nearest 2.488 Å, 4 Å 내 heavy 4개 중 nonbonded 2개

이는 **정성적 비교이며 반응성 예측이 아니다.** 접근이 좋다고 반응이 잘 되는 것이 아니고, 표면 노출이 많다고 반응이 일어나는 근거가 되지 않으며, 접근성이 높다고 수율이 높다는 근거도 되지 않는다. 거리가 짧다고 활성화 에너지가 낮다는 근거도 되지 않는다.

### 10.3 3D 구조 이미지

보고서용 3D 화면 이미지는 Discovery Studio Visualizer 2025 Client v25.1.0으로 MOPAC PM7 최적화 좌표를 읽어 공-막대 모형으로 표시한 것이다. 구조를 다시 최적화하지 않았다. 이미지는 **사용자가 클라이언트 화면을 직접 캡처한 것**이며, DiscoveryScript의 SaveImage 자동 저장 출력이 아니다. SaveImage는 분자 7종 × 형식 인자 8가지(png, PNG, bmp, BMP, jpg, tif, gif, 인자 없음) 모두에서 0바이트로 실패했고, 원인은 끝내 밝히지 못했다. 폴더 쓰기 권한, 한글 경로 문제는 같은 실행에서 배제했다(같은 폴더에 로그 8개가 기록됐고, ASCII 전용 작업 폴더를 썼다). 원자 이름표는 붙이지 않았다. 반응 자리 수치는 T5 표에 있다.

### 10.4 해석의 한계

- 표면적과 거리는 선택한 대표 입체구조 하나에서 계산한 값이다. 분자가 실제로 가질 수 있는 모든 구조를 대표하지 않는다.
- 표면에 노출되었다고 반응이 일어나는 근거가 되지 않는다.
- 접근성이 좋다고 수율이 높은 근거가 되지 않는다.
- 원자 사이 거리가 짧다고 활성화 에너지가 낮은 근거가 되지 않는다.
- 촉매가 실제로 어느 방향에서 접근하는지는 확인하지 않았다.
- 전자적 성질(전하, HOMO/LUMO)과 입체적 성질(거리, 표면적)은 서로 다른 종류의 값이다.
- 대체 그림을 'Discovery Studio 화면 이미지'로 적지 않는다.
- 무료 Visualizer가 제공하지 않는 정량 지표는 계산하지 않았다.

![그림 8. 반응 부위의 3D 입체 환경. Discovery Studio가 MOPAC 최적화 좌표에서 직접 읽은 원자 사이 거리와 분자 표면적. 정성적 비교이며 반응성 예측이 아니다.](results/vortioxetine_full/structure_visualization/figures/fig1_reaction_site_accessibility.png){width=14}

![그림 9. Discovery Studio Visualizer로 본 3D 구조. MOPAC PM7 최적화 좌표를 읽은 공-막대 모형. 사용자가 클라이언트 화면을 직접 캡처했고 SaveImage 출력이 아니다. 원자 이름표는 붙이지 않았다.](results/vortioxetine_full/structure_visualization/figures/fig3_dsv_3d_structures.png){width=14}
````

---

## 다 쓰면

저장한 파일 이름만 알려 주세요. 제가 합쳐서 쪽수를 다시 재겠습니다. 보고서를 직접 합치거나 변환하지 않아도 됩니다.
