# Phase 6 요약 — SynthEx 역합성 및 교차 모델 비교

## 판정

| 항목 | 판정 | 근거 |
|---|---|---|
| 기술적 구현 | **GO** | 설치·공식 검증 7/7 통과. 실제 Gemini 추론으로 전략 3개와 경로 1개 확보. 상류 코드 미수정 |
| 전체 파이프라인 완주 | **CONDITIONAL GO** | 제공자 쪽 503 이 세 차례 실행에 걸쳐 지속되어 `reviewed_routes` 단계부터 진행 불가 |

Phase 6 §21: *"외부 API 문제만으로 전체 프로젝트를 NO-GO 처리하지 않는다."*
AiZynthFinder 파이프라인은 그대로 동작하고 후속 단계를 진행할 수 있다.

## 1. 실제로 수행한 것

### 설치와 검증

`submission` 브랜치 커밋 `e4ff392e` (MIT, LIAC@EPFL). Phase 1 의 `not_run` 기록은
정확했다 — 시작 시점에 `.venv`·`uv`·`.env` 가 모두 없었고 `runs/` 는 비어 있었다.

micromamba 사용자 로컬 env `synthex` 를 새로 만들고 `uv sync --frozen --extra
manuscript` 로 설치했다. 설치 버전 6종이 README 기재값과 정확히 일치한다.

공식 검증 명령 **7/7 통과**. 자세한 내용은 `docs/phase6_model_setup.md`.

### 실제 추론

| 항목 | 값 |
|---|---|
| 모델 | `gemini-3.7-flash` (공식 지원 대안, 비용 고려) |
| LLM 호출 | 3건 |
| 총 토큰 | 8,679 (입력 5,769 / 출력 444 / 사고 2,466) |
| 완료 단계 | `strategies`, `routes` |
| 중단 단계 | `reviewed_routes` |
| 소요 | 전략 931초, 경로 1,154초, Critic 408초 |

## 2. 핵심 결과 — 두 모델이 같은 절단에 수렴했다

SynthEx 전략 단계가 낸 자연어 전략 3개를 구조로 옮겨 Phase 2 반응 레지스트리
357개와 대조했다. **3개 모두 일치했다.**

| 전략 | 내용 | 대응 반응 | 분류 | 사용 경로 |
|---|---|---|---|---|
| 1 | Pd/Cu 촉매 C–S 교차 커플링 | **X004** | C–S 결합 형성 | 1개 |
| 2 | Pd 촉매 Buchwald-Hartwig 아민화 | **X009** | C–N 결합 형성 | 16개 |
| 3 | 이중 친핵 치환에 의한 피페라진 고리 형성 | **X019** | 고리 형성 (C–N 2개) | 16개 |

의미 있는 점은 **X004 와 X019 를 둘 다 제안했다**는 것이다.

- **X004** 는 AiZynthFinder 가 1위로 올린 경로 R004 의 유일한 단계다.
- **X019** 는 Phase 5 에서 **Level A** 문헌 근거를 확보한 유일한 반응이다
  (독립 특허 2건: Zentiva US9920021B2 50%, Piramal US10428033B2).

Phase 5 의 핵심 발견은 "AI 순위와 문헌 근거가 반대 방향을 가리킨다" 는 것이었다.
템플릿 기반 탐색과 언어모델이 서로 다른 지식 출처를 쓰면서도 **양쪽 절단을 모두**
독립적으로 제안했다.

**이 매핑은 사람의 해석이다.** 전략은 자연어 문장이고 모델이 SMILES 를 낸 것이
아니다. 실험적 타당성의 근거도 아니다.

## 3. 경로 생성 결과

전략마다 한 항목이 만들어지며, 그중 **1개만 구조가 생성됐다.**

| 항목 | 전략 | 결과 |
|---|---|---|
| SX001 | X004 (C–S) | **생성 실패** — 503 UNAVAILABLE |
| SX002 | X009 (Buchwald-Hartwig) | **생성 성공** — 1단계 |
| SX003 | X019 (고리 형성) | **생성 실패** — 503 UNAVAILABLE |

생성된 경로:

```
Cc1ccc(Sc2ccccc2Br)c(C)c1 + C1CNCCN1 >> 보티옥세틴
```

구조 검증 결과: 표적 일치, SMILES 파싱 정상, 그래프 연결성 정상, 순환 없음,
원자 매핑 가능, 분류 `C-N 결합 형성`. 판정은 `partial` — 말단이 재고에 닿지
않았는데, 이는 말단 완성(stitching) 단계까지 가지 못했기 때문이다.

기존 359개 대비: 경로 전체 일치 0 / **일부 반응 일치 1** / 찾지 못함 0.

## 4. 중단 원인

세 차례 실행 모두 같은 원인으로 막혔다.

| 시도 | 결과 |
|---|---|
| 1차 (23:03~23:20) | `strategies` 성공 → `routes` 전 항목 503 |
| 2차 재개 (23:22~23:48) | `routes` 3개 중 1개 성공 → `reviewed_routes` 전 항목 503 |
| 3차 재개 (23:49, 26초) | `reviewed_routes` 즉시 503 |

```
503 UNAVAILABLE. This model is currently experiencing high demand.
Spikes in demand are usually temporary. Please try again later.
```

**분류: 제공자 쪽 일시적 용량 부족.** 자격증명 문제가 아니다(인증 성공, 56종 접근
확인). 할당량 초과도 아니다(429/RESOURCE_EXHAUSTED 가 아님). 코드 문제도 아니다
(같은 설정으로 전략·경로 단계가 성공했다).

재시도 설정 `max_attempts: 3`, `route_proposal_attempts: 3` 이 모두 소진됐다.
`--resume` 이 완료 단계를 재사용하므로 재호출 비용은 발생하지 않았다.

지속성을 확인하고 재시도를 중단했다. 같은 모델로 더 시도해도 얻을 것이 적다.

## 5. 찾아낸 상류 결함 (P6-01)

공식 오프라인 데모가 Windows 에서 `checkpoint digest mismatch` 로 실패했다.

`artifacts.py` 가 LF 기준 텍스트로 sha256 을 계산한 뒤 `Path.write_text` 로
저장하는데 Windows 가 CRLF 로 바꾸고, `digest_file` 은 바이너리로 재독해 비교한다.

수치로 확정했다: `strategies.json` 의 CR 포함 줄 6/6, LF 정규화 해시가 매니페스트
기대값과 **정확히 일치**하고 디스크 원본 바이트 해시는 **불일치**.

README 참조 플랫폼이 macOS 와 Ubuntu 뿐이라 Windows 는 상류 검증 대상이 아니었다.

§14 에 따라 **공식 코드를 수정하지 않고** 외부 어댑터로 해결했다. 데모가 통과했고
`validate-run` 과 기대값 대조도 전부 일치했다.

## 6. 보존과 회귀

| 항목 | 결과 |
|---|---|
| Phase 5 기준 해시 대조 | 288개 파일 |
| `results/` 와 교수님 예제 | **259/259 동일, 변경 0** |
| 기존 테스트 | 190개 전부 통과 |
| Phase 6 테스트 | 38개 (37 통과, 1 건너뜀) |

`docs/` 2건과 `SKILL.md` 1건의 차이는 Phase 5 에서 의도적으로 갱신한 것이다.
Phase 6 는 `results/vortioxetine_full/synthex_comparison/` 아래에만 썼다.

## 7. 산출물

```
results/vortioxetine_full/synthex_comparison/
  model_manifest.json          출처·버전·어댑터·자산 기록
  smoke_test_results.json      공식 검증 7건
  phase6_summary.json          단계별 상태와 집계
  report_evidence.json         보고서용 근거 8건, 금지 해석 6건
  reproducibility.json         환경·명령·스크립트 해시·산출물 해시
  raw/      synthex_input.json, strategies_first_attempt.json, synthex_run/, execution_metadata.json
  normalized/ synthex_routes.json
  analysis/ strategy_to_reaction_mapping.json, route_validation.csv,
            cross_model_route_comparison.csv, route_overlap.json,
            strategy_comparison.json, model_characteristics.json/.csv,
            validation_summary.json, phase1to5_integrity.json,
            analysis_reproducibility.json
  figures/  fig1_strategy_mapping.png, fig3_route_relation.png
  logs/     synthex_run.log, synthex_resume.log, synthex_resume2.log
```

**그리지 않은 그림 1개.** 반응 유형 분포는 SynthEx 쪽 단계가 1개뿐이라 만들지
않았다. 1단계를 100% 막대로 그리면 그 유형에 치우친 모델이라는 잘못된 인상을 준다.
`figures/figure_manifest.json` 에 이유를 적었다.

## 8. 확정하지 못한 채 남긴 것

- `reviewed_routes`(Critic/Editor), `analyses`, `stitched_routes` 단계를 수행하지
  못했다. 따라서 SynthEx 의 자체 타당성 평가와 말단 완성 결과가 없다.
- X004 와 X019 에 대한 **경로 수준** 산출물이 없다. 전략 수준 일치만 확인했다.
- 공식 라이선스 자산이 아니라 Phase 1 의 AiZynthFinder 4.4.1 자산을 대체로 썼다.
- 논문 기본 모델(`gemini-3.1-pro-preview`)이 아니라 Flash 로 돌렸다.
- 1회 실행이다. 온도가 0 이 아니므로 반복 시 다른 전략이 나올 수 있다.

자세한 한계는 `docs/phase6_limitations.md`.

## 9. Phase 6 종료

중대한 문제는 없다. 원본이 손상되지 않았고, 날조된 결과가 없으며, 출처가 전부
추적 가능하고, 기존 파이프라인이 그대로 동작한다. 다음 단계로 넘어갈 수 있다.
