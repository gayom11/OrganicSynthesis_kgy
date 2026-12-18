# Phase 2 기준선 기록

Phase 2 를 시작하기 전의 상태를 남긴다. 여기 적힌 해시는 Phase 1 원본이
Phase 2 작업 동안 바뀌지 않았음을 확인하는 기준이다.

생성 시각: 2026-12-15T08:55:34Z

## 1. 버전 관리 상태

```
git 저장소가 아니다 (fatal: not a git repository (or any of the parent directorie)
```

이 프로젝트는 아직 git 저장소가 아니다. 따라서 Phase 2 작업용 브랜치를 만들지
않았고, 대신 아래 해시 목록으로 원본 보존을 확인한다. 최종 제출 전에 저장소를
만들 때 이 기록을 첫 커밋 메시지의 근거로 쓸 수 있다.

## 2. Phase 1 원본 파일 목록과 해시

| 파일 | 크기(바이트) | SHA-256 |
| --- | ---: | --- |
| `aizynth_catalog_stock.json` | 58 | `cf2fc2fbfb7e5d906746446c92ecb6f204c19d66b51b3903c70b414994e6acf3` |
| `aizynth_plain_summary.json` | 16292 | `9c892619e66184d0c18dbb85f80e8df3d2f87075b72f3b13924ba6b5d863c6a8` |
| `aizynth_route.json` | 3202 | `e6ef8deadbd1168ed6a31c93ae540d42929a6ef35823807cdb768e501debaec0` |
| `aizynth_routes_all.json` | 169574 | `8ebb4f794267e936c2ff7401dbe21882079d29d6a07a56e81929fadef083fa70` |
| `aizynth_summary.json` | 16469 | `dfbaf3ead22fee64dcbfc1f3811b15fe07eee0f76c60be7a21a812016b2735df` |
| `askcos_raw.json` | 5749 | `ce494300794150abee3fc690601d20705696dab5815ed27621c4ecf81e97747a` |
| `askcos_status.json` | 1597 | `aae5f7a7b498f3130f59517891c0423e7b08cdd0a4318f696e6231a38c5648ed` |
| `drfp_dataset_audit.json` | 1173 | `f80804634f53862fed9fccd2d526b029e9509da52c2fcc39ba6c9456faf4e397` |
| `drfp_heldout_metrics.json` | 1548 | `9eeaf3c97f61df3ea20a06bc7afb465d6ddd0eecbc5eddd45ece81de2195fadd` |
| `drfp_route_results.json` | 6207 | `397456684144bcd54ccc7c7984471022ccb8f8c43b4bb475c776c5d8d18e326d` |
| `model_versions.json` | 7726 | `f700af6751097a271dae53bbe13382325def157ed95a66cd048dcd9719fdc567` |
| `name_lookup.json` | 24002 | `93d351211acce44142b463134854f6de5a96bf206d018644e3814a9f53ac32e1` |
| `parrot_raw.csv` | 1624 | `3394794c6ba2d72b21ce1a8c131a51e1934c0ce9fa86ddd71548acedc7f20771` |
| `parrot_status.json` | 3216 | `fd1f20365af5bc1b6ac0132b1da33cc3e98963ece51bec67a086e55f76db6cd5` |
| `parrot_step_map.json` | 246 | `7ec03bc85916b2a3197fae023e074a2163eb5d10e656657db3d4c02916e59e39` |
| `route_reactions.json` | 1599 | `80f5998d680b81134874e2d2c1c3c117a0d7a8aaff947eeec96769cfd05a9e9f` |
| `route_validation.json` | 3453 | `80074cd7ef4b535b2c1860760267152d8f19d4921469e30b5ba3503773ed7d5f` |
| `synthex_status.json` | 2214 | `3c5cb341e0b6aad29b592cdd5238c1a2110018e61c63555a6acc9cd990cb19ec` |
| `yieldbert_route_results.json` | 10436 | `a3c9cfe16a7a68a4fb7afa1f162d0f3136fc315207417c2f9f72526d3594ed21` |

파일 19개. Phase 2 는 이 폴더를 읽기만 하고 쓰지 않는다.

## 3. 분석 대상 경로의 출처

| 항목 | 값 | 뜻 |
| --- | ---: | --- |
| `statistics.number_of_routes` | 803 | MCTS 탐색 중 만들어진 전체 경로 수 |
| `statistics.number_of_solved_routes` | 362 | 그중 재고에서 해결된 경로 수 |
| `route_count_exported` | 50 | 파일로 내보낸 경로 수 (상한에 걸렸다) |
| 실제 트리 수 | 50 | `aizynth_routes_all.json` 의 `routes` 길이 |
| `stock_solved_multistep_route_count` | 46 | 내보낸 경로 중 재고 해결·2단계 이상 |
| `selected_route_index` | 4 | Phase 1 이 고른 경로 |
| `seed` | 42 | 난수 씨앗 |
| `selected_expansion_policy` | ['uspto'] | 확장 정책 |
| `selected_stock` | ['zinc'] | 재고 |
| `limits` | {"max_transforms": 5, "iteration_limit": 500, "time_limit": 300, "return_first": false} | 탐색 상한 |

**Phase 1 이 말한 46 의 정체**: 전체 생성 경로 수가 아니라, 내보낸 50개 가운데
재고에서 해결되고 2단계 이상인 경로의 수다. Phase 2 는 내보낸 50개 전부를
입력으로 삼는다. 1단계 경로를 버리면 비교할 수 있는 대안을 스스로 줄이기
때문이다. 보고서에서는 이 세 수를 반드시 구분해 적는다.

## 4. 재사용 계획

| 재사용 대상 | 출처 | 쓰는 곳 |
| --- | --- | --- |
| `make_figures.py` 의 글꼴·분자 렌더링 helper | Phase 1 | `make_route_figures.py` |
| `check_numbers.py` | 교수님 예제 → Phase 1 확장 | Phase 2 의미 검사 추가 |
| `route_reactions.json` 의 조건 예측 | Phase 1 (ASKCOS·Parrot 실행 결과) | 타당성 평가 연결, Phase 3 재사용 키 |
| `yieldbert_route_results.json` 의 held-out 성능 | Phase 1 | 수율 모델 적용 범위 판정 |
| Buchwald–Hartwig 학습 데이터 | 외부 저장소 (읽기 전용) | 수율 모델 기질 범위 확인 |

모델 재추론은 하지 않는다. Phase 1 이 이미 실행한 결과를 읽어 쓴다.

## 5. 실행 환경

```json
{
  "python": "3.11.18",
  "platform": "Windows",
  "rdkit": "2024.09.6",
  "numpy": "2.2.6",
  "scipy": "1.14.1",
  "networkx": "3.4.2",
  "matplotlib": "3.9.4",
  "pandas": "3.1.2"
}
```

## 6. 시작 시점에 이미 알고 있던 한계

- 내보낸 경로가 50개로 상한에 걸려, 해결된 362개 전부를 분석하는 것이 아니다.
- AiZynthFinder 의 반응 분류기가 모든 단계를 `0.0 Unrecognized` 로 둔다.
  따라서 반응 유형은 원자 매핑 기반으로 직접 계산해야 한다.
- ZINC 재고 등재는 구매 가능성·가격·재고를 뜻하지 않는다.
- 실험 검증을 할 수 없으므로 어떤 경로에도 `supported` 를 줄 수 없다.
- MOPAC, EPI Suite, Discovery Studio Visualizer 는 설치되어 있지 않다.
