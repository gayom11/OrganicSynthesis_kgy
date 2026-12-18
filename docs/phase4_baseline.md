# Phase 4 시작 시점 기준 상태 (§2)

## 기준 해시 기록

Phase 4 를 시작하기 전에 Phase 1~3 의 결과물과 교수님 예제 폴더의 해시를
기록했다. 파일은 `results/vortioxetine_full/yield_prediction/baseline_hashes.json`
이다.

| 묶음 | 파일 수 |
|---|---|
| phase1_raw | 19 |
| phase2_50_analysis | 61 |
| phase2_full_raw | 13 |
| phase2_full_analysis | 62 |
| phase3_condition_prediction | 66 |
| professor_example | 31 |
| **합계** | **252** |

## Phase 4 종료 시점 대조 결과

`manifests/baseline_manifest.json` 과 `analysis/phase4_integrity_check.json`
에 기록했다.

```
전체 252개: 동일 252, 변경 0, 없음 0  ->  무결성 유지
```

Phase 1~3 의 원본 데이터를 덮어쓰지 않았고(§25.12), 교수님 예제 폴더도
건드리지 않았다.

## 기존 환경에 대한 변경

없다 (§25.13).

ReactionT5v2-yield 는 기존 `yieldbert` 환경(Python 3.11.18, torch 2.5.1+cpu,
transformers 4.46.3)에 **패키지를 새로 설치하지 않고** 실행했다. 이 모델의
토크나이저는 `tokenizer.json` 기반이라 `T5TokenizerFast` 가 sentencepiece 없이
동작한다. Phase 1 에서 겪었던 Windows sentencepiece 문제를 피할 수 있었다.

새로 만든 환경도 없다.

## 추가된 것

| 경로 | 내용 | 크기 |
|---|---|---|
| `models/hf_cache/.../ReactionT5v2-yield` | 모델 체크포인트 | 약 1.6 GB |
| `datasets/reactiont5_ord/ORD.zip` | ORD 학습 데이터 압축본 | 233 MB |
| `datasets/reactiont5_ord/extracted/` | 압축 해제본 (4개 CSV) | 약 785 MB |
| `results/vortioxetine_full/yield_prediction/` | Phase 4 산출물 | — |

모두 프로젝트 바깥의 사용자 로컬 경로(`AppData/Local/organic_synthesis_kgy`)
또는 Phase 4 전용 새 디렉터리에 두었다. 기존 결과 디렉터리에 쓰지 않았다.

## 대상 반응 확정

Phase 2/3 의 최신 결과에서 선정 경로를 다시 읽어 확정했다.

| 경로 | 역할 | 단계 반응 |
|---|---|---|
| R004 | 대표 | X004 |
| R017 | 대안 | X019, X020 |
| R005 | 연구용 | X005, X006 |

Phase 3 가 남긴 수율 모델 후보(`phase4_yield_candidates.json`)는 X195, X205,
X211, X298, X351 다섯 건이다. 적용 범위 분석은 357개 고유 반응 전체를 대상으로
했다.
