# 보고서 수정 — 13. 참고문헌 (13 / 13)

> **읽기 전용입니다. 이 파일을 고쳐 쓰지 마세요.**
>
> 이것은 지시문입니다. 산출물이 아닙니다. 저장할 곳은 아래에 적힌 `raw/section_NN.md` 뿐입니다. `results/vortioxetine_full/report_generation/revisions/` 에는 아무것도 저장하지 않습니다.
>
> 앞 대화에서 받은 다른 지시문(`continuation_prompt.md`, `trim_request_01.md`)은 모두 끝난 일입니다. 이 파일만 따르세요. 11~13절은 이미 썼습니다. 다시 쓰지 않습니다.
>
> 고칠 절의 **지금 본문을 아래에 그대로 넣어 두었습니다.** 기억에 기대지 말고 그 글을 고쳐 주세요.

## 이 묶음에서 할 일

아래 1개 절을 고쳐, **절마다 파일 하나로** 저장합니다.

- 13절 → `results/vortioxetine_full/report_generation/raw/section_13.md`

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
  powershell -NoProfile "[System.IO.File]::ReadAllText('C:\Users\KKY\OneDrive - 덕성여자대학교\바탕 화면\organic_synthesis_kgy\results\vortioxetine_full\report_generation\raw\section_13.md').Length"
  ```

- 다 되면 **센 글자 수를 알려 주세요.** 목표를 못 맞췄으면 맞췄다고 하지 말고, 몇 자까지 줄였는지 그대로 적어 주세요. 제가 확인합니다.

---

## 13. 참고문헌

저장할 곳: `results/vortioxetine_full/report_generation/raw/section_13.md`

고칠 것:

- **2,615자 이하로 줄인다** (지금 3,236자, 621자를 덜어낸다)
- 아래 8문장은 다른 절에 같은 말이 이미 있습니다. **여기서 뺍니다** (약 537자):
-   “실제 확인한 출처 11건(특허 9건, 논문 2건)이다.” — 7절에 있음
-   “EPI Suite: https://www.epa.gov/tsca-screening-tools/epi-suitetm-estimation-program-interfa” — 3절에 있음
-   “Discovery Studio Visualizer: https://discover.3ds.com/discovery-studio-visualizer-download” — 3절에 있음
-   “ReactionT5v2-yield: https://huggingface.co/sagawa/ReactionT5v2-yield” — 3절에 있음
-   “원문 접근이 가능했던 출처는 2건이며, 원문 접근에 실패한 출처가 2건 있다(J. Med. Chem. 2011, RSC Adv. 2024).” — 7절에 있음
-   “모델과 프로그램의 공식 저장소 주소도 함께 적는다.” — 12절에 있음
-   “SynthEx: https://github.com/schwallergroup/synthex/tree/submission” — 3절에 있음
-   “ASKCOS Context Recommender: https://gitlab.com/mlpds_mit/askcosv2/context_recommender” — 3절에 있음

지금 본문:

````markdown
## 13. 참고문헌

이 절에는 실제 확인한 출처 11건만 적는다. 없는 문헌이나 DOI를 만들지 않는다. 모델과 프로그램의 공식 저장소 주소도 함께 적는다. 원문을 확인하지 못한 2건은 그 사실을 적는다.

### 모델·프로그램 공식 출처

- AiZynthFinder: https://github.com/MolecularAI/aizynthfinder
- SynthEx: https://github.com/schwallergroup/synthex/tree/submission
- ASKCOS Context Recommender: https://gitlab.com/mlpds_mit/askcosv2/context_recommender
- Parrot: https://github.com/wangxr0526/Parrot
- Yield-BERT: https://github.com/rxn4chemistry/rxn_yields
- DRFP: https://github.com/reymond-group/drfp
- ReactionT5v2-yield: https://huggingface.co/sagawa/ReactionT5v2-yield
- MOPAC: https://github.com/openmopac/mopac
- EPI Suite: https://www.epa.gov/tsca-screening-tools/epi-suitetm-estimation-program-interface
- Discovery Studio Visualizer: https://discover.3ds.com/discovery-studio-visualizer-download

### 문헌·특허 근거 목록

실제 확인한 출처 11건(특허 9건, 논문 2건)이다. 식별자 11건의 실존을 모두 확인했다. 날조된 식별자는 0건이다. 원문 접근이 가능했던 출처는 2건이며, 원문 접근에 실패한 출처가 2건 있다(J. Med. Chem. 2011, RSC Adv. 2024).

표 4. 문헌·특허 근거 목록

https://patents.google.com/patent/WO2007144005A1/en
H. Lundbeck A/S, 2007. WO2007144005A1. 오리지네이터 특허. 물질/염/용도 + Pd 촉매 합성 공정. 식별자 실존 확인, 전문 확인.

https://patents.google.com/patent/WO2013102573A1/en
H. Lundbeck A/S (inventor: Kim Lasse Christensen), 2013. WO2013102573A1. Pd 촉매 3성분 커플링 공정 특허. 식별자 실존 확인, 부분 확인(실시예·청구항은 요약본 경유).

https://patents.google.com/patent/EP3023417B1/en
Dipharma Francis S.r.l., 2017. EP3023417B1. 니트로 경유 + 비스메실레이트/암모니아 고리화 공정. 식별자 실존 확인, 부분 확인.

https://patents.google.com/patent/EP2894154A1/en
Lek Pharmaceuticals d.d., 2015. EP2894154A1. Sandmeyer형 다이아조늄 경유 C-S 결합 형성 공정. 식별자 실존 확인, 부분 확인. EP 출원은 거절·소멸.

https://patents.google.com/patent/EP2930171A1/en
Lek Pharmaceuticals d.d., 2015. EP2930171A1. Cu 촉매 아릴 요오다이드 + 피페라진 커플링 공정. 식별자 실존 확인, 부분 확인. EP 출원은 소멸.

https://patents.google.com/patent/US9493409B2/en
Lek Pharmaceuticals d.d. (inventor: Borut Zupancic), 2016. US9493409B2. 팔라듐 비사용 니트로 경유 공정. 식별자 실존 확인, 부분 확인.

https://patents.google.com/patent/US9920021B2/en
Zentiva k.s. (Klvana, Radl, Richter), 2018. US9920021B2. 니트로 경유 + 비스(2-클로로에틸)아민 고리화 공정. X019와 동일한 변환의 실험 수율을 원문 그대로 확보한 유일한 출처. 식별자 실존 확인, 부분 확인.

https://patents.google.com/patent/US10428033B2/en
Piramal Enterprises Ltd. (Gharpure, Sharma, Kansagara), 2019. US10428033B2. 고리형 아마이드(NMP) 용매에서의 비스(2-클로로에틸)아민 고리화 공정. 식별자 실존 확인, 부분 확인.

https://patents.google.com/patent/US12281088B2/en
Suzhou Fude Zhaofeng Biochemical Technology Co. Ltd. (Lihua Zhou), 2025. US12281088B2. Cu 촉매 원팟 C-S/C-N 동시 커플링 공정. 식별자 실존 확인, 전문 확인.

https://doi.org/10.1021/jm101459g
Benny Bang-Andersen, Thomas Ruhland, Morten Jorgensen, Garrick Smith 외, 2011. J. Med. Chem. 54(9), 3206-3221. 보티옥세틴 최초 보고 논문. DOI는 Crossref에서 실존 확인. **본문은 ACS 403 Forbidden, PubMed 쿠키 스텁, PMC 미수록, Europe PMC 403으로 접근 실패.** 실험 절 미확인. 따라서 이 문헌을 근거로 X004의 수율이나 조건을 주장하지 않는다.

https://doi.org/10.1039/D3RA06391G
Aqsa Kanwal, Uzma Afzal, Muhammad Zubair, Muhammad Imran, Nasir Rasool, 2024. RSC Adv. 14(10), 6948-6971. 금속 촉매 항우울제 합성 리뷰. DOI는 Crossref에서 실존 확인, CC-BY 3.0, 참고문헌 217건. **pubs.rsc.org가 403 Forbidden을 반환해 본문 미확보.** 라이선스는 오픈액세스이며 유료 장벽이 아니라 자동 접근 차단으로 판단된다. 이 리뷰에서 어떤 수율도 인용하지 않는다.

이 11건이 이 과제에서 실제 확인한 출처 전부다. 원문을 확인하지 못한 2건은 L10과 L11이며, 그 사실을 위에 적었다. 이 밖에 확인한 적 없는 문헌·특허·DOI는 이 보고서에 적지 않는다.
````

---

## 다 쓰면

저장한 파일 이름만 알려 주세요. 제가 합쳐서 쪽수를 다시 재겠습니다. 보고서를 직접 합치거나 변환하지 않아도 됩니다.
