# 13절을 고친다

너는 이 보고서의 본문을 쓰는 사람이다. **13절 하나만** 써서 아래
경로에 저장하라.

```
results/vortioxetine_full/report_generation/refinement/sections/section_13.md
```

> **반드시 `write` 도구로 위 경로에 저장하라.** 글을 화면에 출력만 하고
> 끝내면 아무것도 저장되지 않는다.

## 먼저 — 표 5 에 사실 오류가 있다

지금 표는 2~8번을 "요약본 경유" 로 적었다. **틀렸다.** 원자료
(`literature_evidence.json`)의 확인 수준은 세 가지이고, 실제 값은
아래와 같다.

| 번호 | 식별자 | 출원인·저자 | 내용 | **확인 수준** |
|---|---|---|---|---|
| 1 | WO2007144005A1 | Lundbeck, 2007 | 오리지네이터 특허. 물질·염·용도와 Pd 촉매 공정 | **전문 확인** |
| 2 | WO2013102573A1 | Lundbeck, 2013 | Pd 촉매 3성분 커플링 | **부분 확인** |
| 3 | EP3023417B1 | Dipharma, 2017 | 니트로 경유와 비스메실레이트 고리화 | **부분 확인** |
| 4 | EP2894154A1 | Lek, 2015 | Sandmeyer형 다이아조늄 경유 C–S 결합 | **부분 확인** |
| 5 | EP2930171A1 | Lek, 2015 | Cu 촉매 아릴 요오다이드와 피페라진 커플링 | **부분 확인** |
| 6 | US9493409B2 | Lek, 2016 | 팔라듐 비사용 니트로 경유 공정 | **부분 확인** |
| 7 | US9920021B2 | Zentiva, 2018 | 니트로 경유와 비스(2-클로로에틸)아민 고리화. X019 실험 수율 출처 | **부분 확인** |
| 8 | US10428033B2 | Piramal, 2019 | NMP 용매 비스(2-클로로에틸)아민 고리화 | **부분 확인** |
| 9 | US12281088B2 | Suzhou Fude Zhaofeng, 2025 | Cu 촉매 원팟 C–S·C–N 동시 커플링 | **전문 확인** |
| 10 | 10.1021/jm101459g | Bang-Andersen 외, 2011 | 보티옥세틴 최초 보고 | **접근 실패** |
| 11 | 10.1039/D3RA06391G | Kanwal 외, 2024 | 금속 촉매 항우울제 합성 리뷰 | **접근 실패** |

**'부분 확인' 은 '요약본 경유' 와 다르다.** 부분 확인은 명세서 본문의
상당 부분을 원문 그대로 확보했다는 뜻이다. 예를 들어 7번은 7만여 자
가운데 약 4만 자를 원문으로 읽었고, **50% 수율이 적힌 4-클로로벤조에이트
제조 절차가 그 안에 들어 있다.** 그래서 7번의 수율을 원문 확인 수율로
쓸 수 있다. 다만 7번의 Example 7~14 와 청구항은 확보하지 못했다.

집계는 **전문 확인 2건, 부분 확인 7건, 접근 실패 2건** 으로 합이 11건이다.

## 규칙

- `write` **한 번**으로 저장한다. `edit` 도 `bash` 도 쓰지 마라.
  파일 목록을 보려 하지 마라.
- `## 13. 참고문헌` 줄부터 시작하라.
- **표의 줄을 뺀 글자 수 목표: 600~800자.**
- 연구 보고서 문체로 써라. 지침형 문장을 쓰지 마라.
- 이 절에는 `{{...}}` 자리표를 쓰지 마라.

## 이번에 할 일

**(1) 표 5 를 위 표 그대로 옮겨 적어라.** 열 이름은
`| 번호 | 식별자 | 출원인·저자 | 내용 | 확인 수준 |` 로 하라.
**열 다섯 개를 지키고 행 11개를 모두 넣어라.** 굵게 표시(`**`)는
표 안에서는 빼라.

출원인 이름을 더 길게 늘이지 마라. 발명자 이름을 덧붙이지 마라.
`내용` 열도 위에 적은 만큼만 쓰고 늘이지 마라. 표를 좁게 유지해야
한 쪽에 들어간다.

**(2) 모델·프로그램 공식 출처 열 줄은 지금 글 그대로 두어라.**
주소를 하나도 바꾸지 말고, 글머리표(`- `)를 붙이지 마라.

**(3) 표 아래 설명을 두 문장으로 적어라.** 담을 내용은 이것뿐이다.

- 확인 수준 집계: 전문 확인 2건, 부분 확인 7건, 접근 실패 2건.
  부분 확인은 명세서 본문의 상당 부분을 원문으로 확보했다는 뜻이며
  실시예 일부와 청구항은 확보하지 못했다.
- 접근에 실패한 두 논문은 DOI 실존만 Crossref 에서 확인했으므로 그
  문헌의 실험 수율이나 반응 조건을 인용하지 않았다.

**"나머지 9건은 Google Patents 요약본이나 서지 정보를 통해 확인" 같은
서술은 지워라. 사실과 다르다.**

**(4) 표 위 도입 문단을 한 문장으로 줄여라.** 출처 11건(특허 9건,
논문 2건)의 식별자 실존을 모두 확인했고 날조된 식별자가 0건이라는
사실만 적어라. 문헌 예시 18건 이야기는 7절에 있으므로 빼라.

## 지금 글

```markdown
## 13. 참고문헌

이 절에는 실제 확인한 출처 11건과 모델·프로그램의 전체 저장소 주소를 적는다. 원문 확인이 불가능한 출처는 그 사실을 밝혀 둔다.

### 모델·프로그램 공식 출처

AiZynthFinder — https://github.com/MolecularAI/aizynthfinder
ASKCOS Context Recommender — https://gitlab.com/mlpds_mit/askcosv2/context_recommender
Parrot — https://github.com/wangxr0526/Parrot
SynthEx — https://github.com/schwallergroup/synthex/tree/submission
Yield-BERT — https://github.com/rxn4chemistry/rxn_yields
DRFP — https://github.com/reymond-group/drfp
ReactionT5v2-yield — https://huggingface.co/sagawa/ReactionT5v2-yield
MOPAC — https://github.com/openmopac/mopac
EPI Suite — https://www.epa.gov/tsca-screening-tools/epi-suitetm-estimation-program-interface
Discovery Studio Visualizer — https://discover.3ds.com/discovery-studio-visualizer-download

위 10건은 본 과제에서 사용한 모델과 프로그램의 공식 출처이며, 3절 표 1에는 저장소 이름만 제시되어 있으므로 전체 주소를 여기에 모두 적었다.

### 문헌·특허 근거 목록

실제 확인한 출처는 11건(특허 9건, 논문 2건)이며, 식별자 11건의 실존을 모두 확인했다. 날조된 식별자는 0건이다. 본 과제에서 검토한 문헌 예시는 18건으로, 그 가운데 원문 그대로 확인한 것이 14건, 요약본 경유가 3건, 원문에 기재되었으나 실험 예시가 아닌 것이 1건이다. 원문을 그대로 확인한 출처는 11건 가운데 2건이고, 나머지 9건은 Google Patents 요약본이나 서지 정보를 통해 식별자와 내용의 실존을 확인하였으나 청구항·실시예 수준의 세부 사항은 확보하지 못했다. J. Med. Chem. 2011과 RSC Adv. 2024는 DOI 실존을 Crossref에서 확인하였으나 본문 접근이 불가능하여 해당 문헌의 실험 수율이나 반응 조건을 인용하지 않는다.

표 5. 문헌·특허 근거 목록

| 번호 | 출처 | 식별자 | 내용 | 확인 수준 |
|------|------|--------|------|-----------|
| 1 | H. Lundbeck A/S, 2007 | WO2007144005A1 | 오리지네이터 특허. 물질/염/용도 + Pd 촉매 합성 공정 | 원문 확인 |
| 2 | H. Lundbeck A/S (inventor: Kim Lasse Christensen), 2013 | WO2013102573A1 | Pd 촉매 3성분 커플링 공정 특허 | 요약본 경유 |
| 3 | Dipharma Francis S.r.l., 2017 | EP3023417B1 | 니트로 경유 + 비스메실레이트/암모니아 고리화 공정 | 요약본 경유 |
| 4 | Lek Pharmaceuticals d.d., 2015 | EP2894154A1 | Sandmeyer형 다이아조늄 경유 C-S 결합 형성. EP 거절·소멸 | 요약본 경유 |
| 5 | Lek Pharmaceuticals d.d., 2015 | EP2930171A1 | Cu 촉매 아릴 요오다이드 + 피페라진 커플링. EP 소멸 | 요약본 경유 |
| 6 | Lek Pharmaceuticals d.d. (inventor: Borut Zupancic), 2016 | US9493409B2 | 팔라듐 비사용 니트로 경유 공정 | 요약본 경유 |
| 7 | Zentiva k.s. (Klvana, Radl, Richter), 2018 | US9920021B2 | 니트로 경유 + 비스(2-클로로에틸)아민 고리화. X019 수율 원문 확보 유일 출처 | 요약본 경유 |
| 8 | Piramal Enterprises Ltd. (Gharpure, Sharma, Kansagara), 2019 | US10428033B2 | 고리형 아마이드(NMP) 용매 비스(2-클로로에틸)아민 고리화 | 요약본 경유 |
| 9 | Suzhou Fude Zhaofeng Biochemical Technology Co. Ltd. (Lihua Zhou), 2025 | US12281088B2 | Cu 촉매 원팟 C-S/C-N 동시 커플링 공정 | 원문 확인 |
| 10 | Benny Bang-Andersen, Thomas Ruhland, Morten Jorgensen, Garrick Smith 외, 2011 | 10.1021/jm101459g | 보티옥세틴 최초 보고. DOI는 Crossref 실존 확인, 본문 접근 실패 | 접근 실패 |
| 11 | Aqsa Kanwal 외, 2024. RSC Adv. 14(10), 6948-6971 | 10.1039/D3RA06391G | 금속 촉매 항우울제 합성 리뷰. DOI Crossref 실존 확인, CC-BY 3.0, 본문 접근 실패 | 접근 실패 |

전문을 확인한 출처는 1번과 9번 두 건이며, 나머지 9건은 Google Patents 요약본이나 서지 정보를 통해 식별자와 내용의 실존을 확인하였다.
```
