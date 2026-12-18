# 보고서 재작성 — 2 / 2

> **읽기 전용입니다. 이 파일을 고쳐 쓰지 마세요.**
>
> 저장할 곳은 아래에 적힌 `raw/section_NN.md` 뿐입니다. 앞 대화에서 받은 다른 지시문은 모두 끝난 일입니다. 이 파일만 따르세요.

## 가장 중요한 것 — 어떻게 작업하는가

- **`Edit` 도구를 쓰지 마세요.** 문장을 조금씩 고치는 방식은 통하지 않습니다. 지난번에 `Edit` 를 409번 불러 125자를 줄였고, 2,028자까지 내려갔다가 2,046자로 되올라갔습니다.
- 절을 끝까지 읽고 **문단 구조를 다시 짜세요.** 문장을 남겨 두고 깎는 것이 아니라, 요약해서 새로 씁니다.
- 다 쓴 절을 **`Write` 한 번으로** 저장하세요.
- 조사나 수식어를 글자 수 때문에 고치지 마세요. ('추가로 수행한' → '추가' 같은 것)
- **절마다 한 번 쓰고, 필요하면 한 번만 더 고칩니다.** 범위에 못 들어가면 되풀이하지 말고, 그대로 두고 몇 자인지와 왜 더 못 줄였는지 적어 주세요.

## 무엇을 줄이는가

먼저 줄입니다:

- 연구 배경과 일반적인 설명
- 여러 절에서 되풀이되는 결과
- 모델 설치와 디버깅 과정
- 다른 절에 이미 있는 한계 설명
- 표에 있는 수치를 본문에서 다시 풀어 쓴 문단
- 지나치게 상세한 재현성 설명

반드시 남깁니다:

- 대표 경로와 대안 경로
- 반응 조건 비교
- 수율 예측 검증 결과와 문헌 실험 수율
- 그림과 그림 설명 (빼지 않습니다)
- MOPAC 결과, EPI Suite 끓는점·녹는점, Discovery Studio 구조·접근성 분석
- 핵심 결론과 출처, 단위, 한계 서술

## 지킬 것

- 새 수치나 새 출처를 만들지 않습니다. 값을 바꾸지 않습니다.
- **같은 수치가 여러 번 나오던 것을 그대로 지킬 필요는 없습니다.** 한 번만 적고 나머지는 빼도 됩니다. 단위와 출처는 남은 자리에 반드시 붙입니다.
- 한계와 금지 표현은 뜻을 지킵니다. 문장을 짧게 바꾸는 것은 괜찮지만 '…가 아니다', '…로 쓰지 않는다' 를 없애지 않습니다.
- **한국어로 씁니다.** 한국어 낱말을 영어로 바꾸지 않습니다.
- 그림 폭은 `{width=12}` 로 적습니다. 그림 경로는 `../results/...` 로 시작합니다.
- 글자 크기나 여백을 줄이는 방법은 쓰지 않습니다.
- 각 파일은 `## N. 제목` 으로 시작합니다.

## 전체 사정

지금 보고서는 Word 로 재서 **23쪽**입니다. 상한은 **20쪽**입니다. 본문 29,763자를 24,865자쯤으로 줄이면 들어갑니다.

배경·요약·방법·결론·재현성·참고문헌 쪽을 많이 줄이고, 합성 경로·조건·수율·문헌 검증·양자화학·물성·구조 분석은 거의 그대로 둡니다.

---

## 11. 종합 논의 및 결론

저장할 곳: `results/vortioxetine_full/report_generation/raw/section_11.md`

**지금 2,215자 → 목표 1,323 ~ 1,494자** (792자쯤 덜어냅니다)


범위 안이면 됩니다. **아래쪽에 가까울수록 좋습니다** — 상한 20쪽에 여유를 남기기 위해서입니다.

이 절은 많이 줄이는 쪽입니다.

다른 절에 같은 말이 이미 있는 문장 21개 (약 1,020자). 여기서는 빼거나 '2절 참조' 로 줄일 수 있습니다:

- “문헌에 실험 결과가 있는 반응도 이 과제에서 재현하지 않았다.” — 2절에 있음
- “전이 상태와 활성화 에너지를 계산하지 않았다.” — 8절에 있음
- “값이 있다고 해서 실험이 가능하거나 수율이 높다고 해석하지 않는다.” — 2절에 있음
- “ReactionT5 모델 카드 재현 실패의 근본 원인은 끝내 밝히지 못했다.” — 6절에 있음
- “L7: EPI Suite 값은 추정값이며 측정값이 아니다.” — 9절에 있음
- “모델의 원시 출력은 보존했으나 수율로 쓰지 않는다.” — 2절에 있음
- “경로 순위는 Phase 2 MCDA 결과 그대로이며 이후 단계의 결과를 점수로 더하지 않았다.” — 4절에 있음
- “AI 원시 출력은 보존했으나 수율로 쓰지 않는다.” — 2절에 있음
- “X019는 문헌 근거가 가장 강한 반응이지만 PM7 형식 반응 엔탈피로는 유일한 흡열 반응(+2.180 kcal/mol)이다.” — 8절에 있음
- “녹는점은 추정 방법 간 차이가 커 분자 6종에서 60 °C 이상 벌어진다.” — 9절에 있음
- “형식 반응 엔탈피가 실제 수율이나 실현 가능성의 지표가 아님을 보여 주는 사례다.” — 8절에 있음
- “L1: AiZynthFinder가 제안한 경로 359개 가운데 어느 것도 이 과제에서 실험으로 수행되지 않았다.” — 2절에 있음
- “L5: SynthEx는 제공자 쪽 503 오류가 반복되어 전략 비교까지만 수행했고 전체 경로 검증 단계로 넘어가지 못했다.” — 1절에 있음
- “HOMO-LUMO gap을 활성화 에너지로 쓰지 않고, 형식 반응 엔탈피(ΔH)를 합성 실현 가능성의 지표로 쓰지 않으며, 접근성이 높다고 수율이 높다고” — 1절에 있음
- “714행 전부 accepted_yield_percent가 null이며, 이는 미완의 작업이 아니라 기록된 연구 한계다.” — 6절에 있음
- “X019만 문헌 실험 수율이 있으나, 그것은 4-클로로벤조산염 기준 분리 수율이며 유리 염기 기준이 아니고, 이 과제에서 재현하지 않았다.” — 7절에 있음
- “L4: 대표 경로 X004와 정확히 일치하는 실험 사례를 찾지 못했다.” — 1절에 있음
- “L2: Parrot은 온도를 예측하지 않으며, 조건 후보 5,355개 중 문헌으로 확인된 것은 0건이다.” — 2절에 있음
- “모든 결과는 계산·예측·문헌 조사의 산물이다.” — 2절에 있음
- “Level A 일치는 X019 한 건이고, 원문 접근에 실패한 출처가 2건 있다.” — 7절에 있음
- “X004는 Level A·B 일치 사례를 찾지 못했고, X009는 문헌 검증 대상이 아니었다.” — 1절에 있음

지금 본문:

````markdown
## 11. 종합 논의 및 결론

이 절에서는 세 반응을 같은 항목으로 비교한다. **X004**는 AI 대표 경로 R004의 단일 반응, **X009**는 모델 간 비교가 되는 반응, **X019**는 문헌 근거가 있는 반응이다.

세 반응의 강점은 서로 다르게 해석한다. X004는 단일 단계·단일 출발물질 조합으로 단계가 가장 짧은 대표 경로라는 점이 강점이고, X009는 ASKCOS와 Parrot에서 모두 조건 후보가 나온 몇 안 되는 반응이라는 점이 강점이며, X019는 독립 특허 패밀리 2건에서 Level A 구조 일치를 확보하고 원문 확인 실험 수율(50.0%, isolated, 4-클로로벤조산염 기준, US9920021B2)을 얻은 유일한 반응이라는 점이 강점이다. 세 강점을 하나의 종합 점수로 합쳐 기존 경로 순위를 다시 매기지 않는다. 경로 순위는 Phase 2 MCDA 결과 그대로이며 이후 단계의 결과를 점수로 더하지 않았다.

핵심은 세 반응 모두 **실험으로 확인되지 않았다**는 점이다. X019만 문헌 실험 수율이 있으나, 그것은 4-클로로벤조산염 기준 분리 수율이며 유리 염기 기준이 아니고, 이 과제에서 재현하지 않았다. X004는 Level A·B 일치 사례를 찾지 못했고, X009는 문헌 검증 대상이 아니었다. 따라서 세 반응 중 어느 것도 이 과제에서 실험 수율이 확정되지 않는다.

MOPAC PM7, EPI Suite 추정, Discovery Studio 접근성 분석은 모두 계산·추정·정성 비교이며 실험 수율을 확정하지 않는다. HOMO-LUMO gap을 활성화 에너지로 쓰지 않고, 형식 반응 엔탈피(ΔH)를 합성 실현 가능성의 지표로 쓰지 않으며, 접근성이 높다고 수율이 높다고 해석하지 않는다. 반응 메커니즘을 증명했다고 쓰지도 않는다. X019는 문헌 근거가 가장 강한 반응이지만 PM7 형식 반응 엔탈피로는 유일한 흡열 반응(+2.180 kcal/mol)이다. 형식 반응 엔탈피가 실제 수율이나 실현 가능성의 지표가 아님을 보여 주는 사례다.

세 반응 모두 **채택된 AI 수율은 없다.** X004와 X009는 적용 범위 판정이 not_applicable이었고, X019는 uncertain이었다. 714행 전부 accepted_yield_percent가 null이며, 이는 미완의 작업이 아니라 기록된 연구 한계다. AI 원시 출력은 보존했으나 수율로 쓰지 않는다.

연구 한계는 이 절에서 함께 정리한다. 숨기지도 부풀리지도 않는다.

- L1: AiZynthFinder가 제안한 경로 359개 가운데 어느 것도 이 과제에서 실험으로 수행되지 않았다. 대표 경로는 AI 예측이며 실험 경로가 아니다.
- L2: Parrot은 온도를 예측하지 않으며, 조건 후보 5,355개 중 문헌으로 확인된 것은 0건이다. 284건은 추가 검토가 필요하다는 판정이다.
- L3: 수율 모델 3종을 실제로 돌렸으나 적용 범위 판정을 통과한 값이 없어 채택된 수율은 0건이다. 모델의 원시 출력은 보존했으나 수율로 쓰지 않는다. ReactionT5 모델 카드 재현 실패의 근본 원인은 끝내 밝히지 못했다.
- L4: 대표 경로 X004와 정확히 일치하는 실험 사례를 찾지 못했다. Level A 일치는 X019 한 건이고, 원문 접근에 실패한 출처가 2건 있다.
- L5: SynthEx는 제공자 쪽 503 오류가 반복되어 전략 비교까지만 수행했고 전체 경로 검증 단계로 넘어가지 못했다.
- L6: PM7 반준경험적 방법이며 기체상 단일 구조 기준이다. 입체구조 탐색이 제한적이어서 전역 최저 에너지 구조라고 단정하지 않는다. 전이 상태와 활성화 에너지를 계산하지 않았다.
- L7: EPI Suite 값은 추정값이며 측정값이 아니다. 녹는점은 추정 방법 간 차이가 커 분자 6종에서 60 °C 이상 벌어진다. 모두 유리 염기 기준이다.
- L8: Discovery Studio는 구조를 불러 좌표·결합·거리·표면적을 읽는 데 썼다. 보고서용 3D 화면 이미지는 SaveImage가 끝내 실패해 사용자가 화면을 직접 캡처해 얻었다. 원자 이름표는 붙이지 않았다.
- L9: 이 과제에서 수행한 실험은 없다. 모든 결과는 계산·예측·문헌 조사의 산물이다. 문헌에 실험 결과가 있는 반응도 이 과제에서 재현하지 않았다.

이 과제는 AI 예측 경로의 정리와 계산·추정값의 보고이지, 실험 합성 가능성이나 실제 수율을 확정하는 과제가 아니다. 값이 있다고 해서 실험이 가능하거나 수율이 높다고 해석하지 않는다.
````

---

## 12. Skill 및 연구 재현성

저장할 곳: `results/vortioxetine_full/report_generation/raw/section_12.md`

**지금 1,172자 → 목표 700 ~ 791자** (419자쯤 덜어냅니다)


범위 안이면 됩니다. **아래쪽에 가까울수록 좋습니다** — 상한 20쪽에 여유를 남기기 위해서입니다.

이 절은 많이 줄이는 쪽입니다.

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

## 13. 참고문헌

저장할 곳: `results/vortioxetine_full/report_generation/raw/section_13.md`

**지금 3,236자 → 목표 1,933 ~ 2,183자** (1,157자쯤 덜어냅니다)


범위 안이면 됩니다. **아래쪽에 가까울수록 좋습니다** — 상한 20쪽에 여유를 남기기 위해서입니다.

이 절은 많이 줄이는 쪽입니다.

다른 절에 같은 말이 이미 있는 문장 8개 (약 537자). 여기서는 빼거나 '7절 참조' 로 줄일 수 있습니다:

- “실제 확인한 출처 11건(특허 9건, 논문 2건)이다.” — 7절에 있음
- “EPI Suite: https://www.epa.gov/tsca-screening-tools/epi-suitetm-estimation-program-in” — 3절에 있음
- “Discovery Studio Visualizer: https://discover.3ds.com/discovery-studio-visualizer-dow” — 3절에 있음
- “ReactionT5v2-yield: https://huggingface.co/sagawa/ReactionT5v2-yield” — 3절에 있음
- “원문 접근이 가능했던 출처는 2건이며, 원문 접근에 실패한 출처가 2건 있다(J. Med. Chem. 2011, RSC Adv. 2024).” — 7절에 있음
- “모델과 프로그램의 공식 저장소 주소도 함께 적는다.” — 12절에 있음
- “SynthEx: https://github.com/schwallergroup/synthex/tree/submission” — 3절에 있음
- “ASKCOS Context Recommender: https://gitlab.com/mlpds_mit/askcosv2/context_recommender” — 3절에 있음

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

## 끝나면

저장한 파일과 **각 절의 글자 수**를 알려 주세요. 범위에 못 들어간 절이 있으면 맞췄다고 하지 말고, 몇 자인지와 왜 더 못 줄였는지 그대로 적어 주세요. 합치기와 변환은 제가 합니다.
