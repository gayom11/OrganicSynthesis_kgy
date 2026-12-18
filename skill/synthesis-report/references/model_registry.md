# 모델 대장

이 문서는 `SKILL.md` 에서 갈라낸 참고 자료다. 어떤 모델을 왜 쓰는지,
무엇을 넣고 무엇이 나오는지, 출력을 어떻게 읽어야 하는지 적는다.

표의 실행 상태는 **보티옥세틴 분석에서 실제로 확인한 값**이다.
새 물질을 분석하면 그 물질의 `model_execution_manifest.json` 이
새로 쓰인다. 이 표를 새 물질의 실행 결과로 쓰지 않는다.

---

## 실행 성공과 유효 결과는 다르다

`execution_success` 는 모델이 돌아서 출력을 냈다는 뜻이다.
`valid_results_obtained` 는 그 출력을 근거로 쓸 수 있다는 뜻이다.
수율 모델 3종은 **실행은 성공했지만 유효 결과가 없다.**
적용 범위를 벗어나 채택 수율이 하나도 없기 때문이다.
이것을 '모델이 실패했다' 로 쓰지 않는다. 둘은 다르다.

| 모델 | 쓰는 이유 | 실행 | 유효 결과 | 실험 검증 |
|---|---|:---:|:---:|:---:|
| AiZynthFinder | 역합성 경로 탐색 | ○ | ○ | × |
| SynthEx | 역합성 전략 비교 | ○ | ○ | × |
| ASKCOS Context Recommender | 반응 조건 참고 | ○ | ○ | × |
| Parrot | 반응 조건 예측 | ○ | ○ | × |
| Yield-BERT | 수율 예측 후보 | ○ | × | × |
| DRFP | 수율 예측 후보 | ○ | × | × |
| ReactionT5v2-yield | 수율 예측 | ○ | × | × |
| MOPAC | 반준경험적 양자화학 | ○ | ○ | × |
| EPI Suite | 물리화학적 물성 추정 | ○ | ○ | × |
| Discovery Studio Visualizer | 3D 구조와 입체 환경 | ○ | ○ | × |

**실험 검증 칸이 전부 비어 있는 것은 정상이다.**
이 Skill 은 실험을 하지 않는다.

---

## 모델별 상세

### AiZynthFinder

- **용도**: 역합성 경로 탐색
- **공식 출처**: https://github.com/MolecularAI/aizynthfinder
- **입력 형식**: target SMILES
- **출력 항목**: ['경로', '반응', '점수']
- **적용 대상**: 보티옥세틴
- **확인한 것**: 고유 경로 359개, 고유 반응 357개, 전략군 59개 (탐색 중 생성 795개)
- **해석 한계**: 예측 경로를 실험으로 확인하지 않았다.

### SynthEx

- **용도**: 역합성 전략 비교
- **공식 출처**: SynthEx (Gemini API 기반)
- **입력 형식**: target SMILES
- **출력 항목**: ['전략', '경로']
- **적용 대상**: 보티옥세틴
- **확인한 것**: AiZynthFinder 와 전략·경로를 비교했다.
- **해석 한계**: API 503 오류로 일부만 실행했다.

### ASKCOS Context Recommender

- **용도**: 반응 조건 참고
- **공식 출처**: https://gitlab.com/mlpds_mit/askcosv2/context_recommender
- **입력 형식**: reaction SMILES
- **출력 항목**: ['조건 후보', '온도(K)', '시약 역할', '점수']
- **적용 대상**: Phase 1 대상 경로 2단계 (실패 0건) + 공식 예제 1건
- **확인한 것**: v2 FP 모델로 조건 후보를 받았다. 공식 예제에서 후보 10개를 얻었고 대상 2단계 모두 성공했다. Phase 3 의 357개 반응 전체로는 확장하지 않았다.
- **해석 한계**: 온도는 켈빈이다. score 는 시약 점수의 곱이며 수율이 아니다. amt 는 단위가 정의돼 있지 않아 해석하지 않는다. 357개 반응 전체 조건은 Parrot 으로 얻었고 ASKCOS 로 교차 검증하지 않았다.

### Parrot

- **용도**: 반응 조건 예측
- **공식 출처**: Parrot 반응 조건 예측 모델
- **입력 형식**: reaction SMILES
- **출력 항목**: ['촉매', '용매', '염기', '온도']
- **적용 대상**: 고유 반응 전체
- **확인한 것**: {"total_condition_candidates": 5355, "candidates_per_reaction": 15, "distinct_combinations": 1432, "reaction_type_count": 6, "small_sample_types": ["C-O 결합 형성"]}
- **해석 한계**: AI 제안 조건이며 실험 조건이 아니다.

### Yield-BERT

- **용도**: 수율 예측 후보
- **공식 출처**: rxn4chemistry/yield-bert
- **입력 형식**: reaction SMILES
- **출력 항목**: ['수율']
- **적용 대상**: -
- **확인한 것**: 설치와 실행은 됐으나 적용 범위 밖으로 판정됐다.
- **해석 한계**: not_applicable

### DRFP

- **용도**: 수율 예측 후보
- **공식 출처**: https://github.com/reymond-group/drfp
- **입력 형식**: reaction SMILES
- **출력 항목**: ['지문', '수율']
- **적용 대상**: -
- **확인한 것**: 설치와 실행은 됐으나 적용 범위 밖으로 판정됐다.
- **해석 한계**: not_applicable

### ReactionT5v2-yield

- **용도**: 수율 예측
- **공식 출처**: sagawa/ReactionT5v2-yield
- **입력 형식**: reaction SMILES
- **출력 항목**: ['수율']
- **적용 대상**: 대상 반응 714행
- **확인한 것**: 모델 호출 5910회, 채택된 수율 0건
- **해석 한계**: 유효한 수율을 얻지 못했다. accepted_yield_percent 는 전부 null 이다.

### MOPAC

- **용도**: 반준경험적 양자화학
- **공식 출처**: https://github.com/openmopac/mopac
- **입력 형식**: 좌표 (XYZ/내부좌표)
- **출력 항목**: ['생성열', 'HOMO', 'LUMO', '쌍극자', '부분 전하']
- **적용 대상**: 분자 13종, 입체구조 24개
- **확인한 것**: 24/24 수렴, 판정 GO
- **해석 한계**: PM7 반준경험적이며 전이 상태를 다루지 않았다.

### EPI Suite

- **용도**: 물리화학적 물성 추정
- **공식 출처**: https://www.epa.gov/tsca-screening-tools
- **입력 형식**: SMILES 배치 파일
- **출력 항목**: ['BP', 'MP', '증기압', 'log Kow', '물 용해도']
- **적용 대상**: 유기 분자 11종
- **확인한 것**: 필수 모듈 포함 4개 모듈 성공, 근거 60건
- **해석 한계**: 추정값이며 측정값이 아니다. 녹는점 오차가 크다.

### Discovery Studio Visualizer

- **용도**: 3D 구조와 입체 환경
- **공식 출처**: https://discover.3ds.com/discovery-studio-visualizer-download
- **입력 형식**: SDF / MOL
- **출력 항목**: ['좌표', '결합 길이', '원자 사이 거리', '분자 표면적']
- **적용 대상**: 분자 7종
- **확인한 것**: 구조 검증 7/7 통과
- **해석 한계**: 보고서용 3D 화면 이미지는 사용자 조작 항목으로 남았다.
