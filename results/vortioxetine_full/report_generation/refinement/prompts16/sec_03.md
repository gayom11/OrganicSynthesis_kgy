# 3절: ASKCOS 실행 범위를 정확히 적는다

**3절 하나만** 써서 아래 경로에 저장하라.

```
results/vortioxetine_full/report_generation/refinement/sections/section_03.md
```

> **반드시 `write` 도구로 저장하라.** 화면에 출력만 하고 끝내면 아무것도
> 저장되지 않는다. 파일을 뒤지지 마라. `bash` 를 쓰지 마라. 쓸 도구는
> `read` 와 `write` 둘뿐이다.

## 원시 기록으로 확인한 사실 — 이대로만 적어라

ASKCOS Context Recommender 는 **Phase 1 에서만** 돌았다.

| 항목 | 값 |
|---|---|
| 요청한 반응 | 2건 (Phase 1 대상 경로의 1단계·2단계) |
| 응답받은 반응 | 2건 |
| 실패한 반응 | 0건 |
| 반응당 조건 후보 | 3건 |
| Phase 3 의 357종으로 확장 | 하지 않음 |

Phase 1 의 반응 번호는 Phase 2 에서 경로를 359개로 넓히면서 다시
매겨졌다. 대응 관계는 이렇다.

- Phase 1 의 2단계(피페라진 + (2-브로모페닐)(2,4-다이메틸페닐)싸이오페인
  → 보티옥세틴) = **X009**
- Phase 1 의 1단계(2-브로모벤젠싸이올 + 4-아이오도-m-자일렌 →
  싸이오에터) = **X010**

곧 ASKCOS 조건이 있는 반응은 **X009 와 X010 두 건**이다. 두 반응 모두
이 보고서의 대표 경로 R004, 대안 경로 R017, 연구용 경로 R005 에는
들어 있지 않다.

Phase 3 에서는 Parrot 만 357종 전부에 돌렸다. 그 357종 가운데 X009 와
X010 두 건은 Phase 1 의 **Parrot** 결과를 다시 썼고(체크포인트와 추론
설정이 같음을 확인했다), 나머지 355종은 새로 추론했다. 이 "재사용"은
ASKCOS 와는 별개다. 곧 357 = 355(신규 Parrot) + 2(Phase 1 Parrot 재사용).

## 할 일

지금 3절에 이렇게 적혀 있다.

> ASKCOS Context Recommender는 Phase 1에서 대상 경로 2단계에 대해
> 조건 후보를 받았다. ASKCOS 결과를 Phase 3의 Parrot 추론으로
> 대체하지 않았다.

틀린 말은 아니지만 **어느 반응인지가 없어서** 뒤의 5절·11절과 맞춰
읽을 수 없다. 위 대응 관계(X009, X010)를 한 문장으로 덧붙여라.
"요청 2건 / 응답 2건 / 실패 0건" 도 밝혀라.

덧붙여, 아래 문장에서 파일명을 빼라. 보고서 독자에게는 내부 파일명이
필요 없다.

> 사용한 모델의 버전, 체크포인트, 실행 환경은 모델 실행
> 매니페스트(model_execution_manifest.json)에 기록된다.

"모델 실행 매니페스트에 기록된다" 로 충분하다. 같은 이유로 "받아 두기만
한 모델은 실행 완료 목록에 넣지 않는다" 같은 내부 지시문투도 자연스러운
학술 문체로 바꿔라.

## 지켜라

- 표 1 자리표 `{{TABLE_MODELS}}` 가 있으면 그대로 두어라.
- 모델 10종(모델 7종 + 프로그램 3종)이라는 집계를 바꾸지 마라.
- 분량은 지금과 비슷하게. 지금 858자이므로 **900자 안팎**으로 맞춰라.

## 지금 글

```markdown
## 3. 모델과 방법

이 과제는 모델 7종과 계산·시각화 프로그램 3종, 모두 10종을 사용했다. 사용한 도구와 출처, 실행 성공과 유효 결과 확보 여부는 표 1과 같다. 실행 성공과 유효 결과 확보는 다른 개념이다.

| 모델/도구 | 역할 | 단계 | 공식 출처 | 실행 | 유효 결과 | 주요 결과 |
|---|---|---|---|:---:|:---:|:---:|
| AiZynthFinder | 역합성 경로 탐색 | 2 | MolecularAI/aizynthfinder | ○ | ○ | 고유 경로 359개, 고유 반응 357개, 전략군 59개(탐색 생성 795개) |
| ASKCOS Context Recommender | 반응 조건 참고 | 1 | mlpds_mit/askcosv2 | ○ | ○ | v2 FP 모델로 조건 후보 확보, 대상 2단계 성공. 357종 전체로 확장하지 않음 |
| Parrot | 반응 조건 예측 | 3 | wangxr0526/Parrot | ○ | ○ | 조건 후보 5,355개; 고유 반응 357종 전수 |
| SynthEx | 역합성 전략 비교 | 6 | schwallergroup/synthex | ○ | ○ | 전략 3건; API 503 오류로 일부 실행 |
| Yield-BERT | 수율 예측 후보 | 4 | rxn4chemistry/rxn_yields | ○ | × | 설치·실행 성공; 적용 범위 밖으로 판정 |
| DRFP | 수율 예측 후보 | 4 | reymond-group/drfp | ○ | × | 설치·실행 성공; 적용 범위 밖으로 판정 |
| ReactionT5v2-yield | 수율 예측 | 4 | sagawa/ReactionT5v2-yield | ○ | × | 호출 5,910회; 채택된 수율 0건 |
| MOPAC | 반준경험적 양자화학 | 7 | openmopac/mopac | ○ | ○ | PM7, 분자 13종·입체구조 24개, 24/24 수렴 |
| EPI Suite | 물성 추정 | 8 | US EPA | ○ | ○ | 분자 11종, BP·MP 포함 4개 모듈 성공 |
| Discovery Studio Visualizer | 3D 구조·입체 환경 | 9 | BIOVIA | ○ | ○ | 구조 검증 7/7 통과, 반응 부위 12곳 분석 |

표 1. 모델·프로그램 10종의 실행 현황과 유효 결과 확보 여부. 실행 성공은 설치·파일 변환·스크립트 종료를 뜻하며 예측 정확성을 뜻하지 않는다. 유효 결과 확보는 해당 단계에서 쓸 수 있는 값이 확보된 여부다. 어떤 모델도 이 과제에서 실험으로 검증되지 않았다. 전체 주소는 13절에 있다.

사용한 모델의 버전, 체크포인트, 실행 환경은 모델 실행 매니페스트(model_execution_manifest.json)에 기록된다. 실제로 돌린 모델만 표에 적었다. 받아 두기만 한 모델은 실행 완료 목록에 넣지 않는다. ASKCOS Context Recommender는 Phase 1에서 대상 경로 2단계에 대해 조건 후보를 받았다. ASKCOS 결과를 Phase 3의 Parrot 추론으로 대체하지 않았다.

MOPAC은 버전 23.2.6, 방법 PM7, 기체상 조건에서 실행했다. EPI Suite는 US EPA EPI Suite v4.11을 사용했고, 모듈 버전은 MPBPWIN v1.44, KOWWIN v1.69, WSKOWWIN v1.43, WATERNT v1.02다. Discovery Studio Visualizer는 BIOVIA Discovery Studio 2025 Client v25.1.0, DiscoveryScript(Perl) 인터페이스를 썼다. Discovery Studio Visualizer는 구조를 새로 최적화하지 않았고 Phase 7의 MOPAC 좌표를 그대로 읽었다.
```
