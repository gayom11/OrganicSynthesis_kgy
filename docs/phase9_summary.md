# Phase 9 — Discovery Studio Visualizer 3D 구조 및 반응 자리 분석 결과

## 1. 판정: **GO**

| 구분 | 판정 |
|---|---|
| 기술적 구현 | GO |
| 보고서용 3D 이미지 확보 | GO |

- Discovery Studio 를 실제로 실행해 핵심 분자 7종의 구조를 읽고 MOPAC 원본과 모두 일치함을 확인했다.
- 반응 자리 12건의 거리와 표면적을 Discovery Studio 가 계산한 값으로 확보했다.
- 보고서용 3D 화면 이미지 7장을 확보했다. **DiscoveryScript 의 SaveImage 는 끝내 실패했고, 사용자가 클라이언트 화면을 직접 캡처했다.**

### 판정 이력

| 시점 | 판정 | 사유 |
|---|---|---|
| Phase 9 최초 | CONDITIONAL GO | 보고서용 3D 화면 이미지를 얻지 못했다 |
| 2026-12-16 | **GO** | 사용자가 화면을 직접 캡처해 이미지 7장을 확보했다 |

계산과 구조 분석은 다시 하지 않았다. 바뀐 것은 이미지 확보 여부뿐이다.

## 2. 실행 환경

| 항목 | 값 |
|---|---|
| 프로그램 | BIOVIA Discovery Studio 2025 Client |
| 버전 | 25.1.0 |
| 공급자 | Dassault Systemes |
| 빌드 정보 | 518165 20241010 2048 |
| 설치 경로 | `C:/Program Files/BIOVIA/Discovery Studio 2025` |
| 자동화 방식 | DiscoveryScript (Perl) |
| 설치·등록 | 사용자가 직접 수행 (공식 내려받기 쪽이 등록 양식을 요구한다) |

설치와 자동화 방법은 `docs/phase9_dsv_setup.md` 에 있다.

## 3. 분석 대상

Phase 7 의 MOPAC PM7 최적화 구조를 그대로 썼다. **구조를 다시 계산하지 않았다.**

| 분자 | 이름 | 반응 | 원자 수 |
|---|---|---|---:|
| M01 | 1-(2-bromophenyl)piperazine | X004 | 26 |
| M02 | 2,4-dimethylbenzenethiol | X004 | 19 |
| M03 | vortioxetine (free base) | X004, X009, X019 | 43 |
| M04 | piperazine | X009 | 16 |
| M05 | (2-bromophenyl)(2,4-dimethylphenyl)sulfane | X009 | 29 |
| M06 | 2-((2,4-dimethylphenyl)thio)aniline | X019 | 31 |
| M07 | bis(2-chloroethyl)amine | X019 | 16 |

## 4. 구조 검증 (7/7 통과)

Discovery Studio 가 읽은 구조를 MOPAC 원본 SDF 와 항목별로 대조했다.

| 분자 | 원자 수 | 결합 수 | 원소 구성 | 원자 번호 = 파일 순번 | 좌표 최대 차이 | 연결 | 결합 차수 |
|---|---:|---:|---|---|---:|---|---|
| M01 | 26 | 27 | 일치 | 일치 | 0.00e+00 Å | 일치 | 일치 |
| M02 | 19 | 19 | 일치 | 일치 | 0.00e+00 Å | 일치 | 일치 |
| M03 | 43 | 45 | 일치 | 일치 | 0.00e+00 Å | 일치 | 일치 |
| M04 | 16 | 16 | 일치 | 일치 | 0.00e+00 Å | 일치 | 일치 |
| M05 | 29 | 30 | 일치 | 일치 | 0.00e+00 Å | 일치 | 일치 |
| M06 | 31 | 32 | 일치 | 일치 | 0.00e+00 Å | 일치 | 일치 |
| M07 | 16 | 15 | 일치 | 일치 | 0.00e+00 Å | 일치 | 일치 |

좌표 차이가 모두 **0** 이다. Discovery Studio 가 MOPAC 좌표를 다시 최적화하지 않고 그대로 읽었다는 뜻이다.

### 4.1 방향족 인식

Discovery Studio 는 SDF 의 Kekule 표기를 유지했고 결합을 방향족으로 다시 인식하지 않았다.

| 분자 | DSV 이중결합 | 원본 이중결합 | DSV aromaticBond |
|---|---:|---:|---:|
| M01 | 3 | 3 | 0 |
| M02 | 3 | 3 | 0 |
| M03 | 6 | 6 | 0 |
| M04 | 0 | 0 | 0 |
| M05 | 6 | 6 | 0 |
| M06 | 6 | 6 | 0 |
| M07 | 0 | 0 | 0 |

연결과 결합 차수가 원본과 같으므로 구조 자체는 올바르게 읽혔다.
보고서에 "Discovery Studio 가 방향족을 인식했다"고 쓰지 않는다.

## 5. 반응 자리 입체 환경

반응 중심 원자는 Phase 7 의 원자 매핑에서 가져왔다. Discovery Studio 가 독립적으로 읽은 원소가 Phase 7 과 모두 일치했다.

| 반응 | 분자 | 역할 | 원자 | 원소 | 혼성 | 결합 수 | 결합 이웃 | 최근접 비결합 중원자 | 4.0 Å 안 | 분자 표면적 |
|---|---|---|---:|---|---|---:|---|---:|---:|---:|
| X004 | M03 | product | 6 | S | sp3 | 2 | C+C | 2.7072 Å | 8 | 281.97 Å² |
| X004 | M03 | product | 7 | C | sp2 | 3 | C+C+S | 2.4160 Å | 8 | 281.97 Å² |
| X004 | M01 | reactant | 2 | C | sp2 | 3 | Br+C+C | 2.4066 Å | 6 | 193.13 Å² |
| X004 | M02 | reactant | 6 | S | sp3 | 2 | C+H | 2.7321 Å | 3 | 152.73 Å² |
| X009 | M03 | product | 12 | C | sp2 | 3 | C+C+N | 2.4205 Å | 10 | 281.97 Å² |
| X009 | M03 | product | 13 | N | sp2 | 3 | C+C+C | 2.3708 Å | 9 | 281.97 Å² |
| X009 | M04 | reactant | 3 | N | sp3 | 3 | C+C+H | 2.5264 Å | 3 | 106.66 Å² |
| X009 | M05 | reactant | 12 | C | sp2 | 3 | Br+C+C | 2.4151 Å | 6 | 239.70 Å² |
| X019 | M03 | product | 13 | N | sp2 | 3 | C+C+C | 2.3708 Å | 9 | 281.97 Å² |
| X019 | M03 | product | 14 | C | sp3 | 4 | C+H+H+N | 2.4205 Å | 9 | 281.97 Å² |
| X019 | M06 | reactant | 13 | N | sp2 | 3 | C+H+H | 2.4168 Å | 5 | 232.24 Å² |
| X019 | M07 | reactant | 2 | C | sp3 | 4 | C+Cl+H+H | 2.4878 Å | 2 | 142.86 Å² |

### 5.1 값의 출처

| 구분 | 항목 |
|---|---|
| Discovery Studio 가 계산 | `molecule_surface_area_dsv_a2`, `surface_volume_dsv_a3`, `nearest_nonbonded_heavy_a`, `vdw_radius_dsv_a`, `hybridization_dsv`, `bond_count_dsv`, `element_dsv` |
| 그 값에서 산술로 유도 | `heavy_atoms_within_*`, `nonbonded_heavy_within_*`, `bonded_neighbor_elements` |
| Phase 7 MOPAC 에서 가져옴 | `charge_e_phase7`, `homo_contribution_pct_phase7`, `lumo_contribution_pct_phase7` |

Discovery Studio 가 계산한 거리에서 산술로 센 값이다. Discovery Studio 가 직접 출력한 항목이 아니다.

### 5.2 정성적 비교

반응물 반응 자리를 4.0 Å 안의 비결합 중원자 수로 줄 세우면 다음과 같다.

| 순서 | 반응 | 분자 | 원자 | 4.0 Å 안 중원자 |
|---:|---|---|---|---:|
| 1 | X019 | M07 | C2 | 2 |
| 2 | X004 | M02 | S6 | 3 |
| 3 | X009 | M04 | N3 | 3 |
| 4 | X019 | M06 | N13 | 5 |
| 5 | X004 | M01 | C2 | 6 |
| 6 | X009 | M05 | C12 | 6 |

주변이 가장 덜 붐비는 자리는 X019 의 bis(2-chloroethyl)amine C2 이고,
가장 붐비는 자리는 X004 의 1-(2-bromophenyl)piperazine C2 와
X009 의 (2-bromophenyl)(2,4-dimethylphenyl)sulfane C12 다.

**이 순서는 반응 속도나 수율의 순서가 아니다.** 대표 입체구조 하나에서 센 숫자일 뿐이다.

## 6. 분자 표면

`CreateSolidSurface` 로 표면을 만들었다. 프로그램이 붙인 이름을 그대로 옮긴다.

| 분자 | 표면 이름 (프로그램 출력 그대로) | 부피 |
|---|---|---:|
| M01 | Soft Interpolated Charge Surface | 266.204 Å³ |
| M02 | Soft Interpolated Charge Surface | 195.517 Å³ |
| M03 | Soft Interpolated Charge Surface | 414.999 Å³ |
| M04 | Soft Interpolated Charge Surface | 128.154 Å³ |
| M05 | Soft Interpolated Charge Surface | 336.820 Å³ |
| M06 | Soft Interpolated Charge Surface | 323.253 Å³ |
| M07 | Soft Interpolated Charge Surface | 174.416 Å³ |

- 이 표면을 **용매 접근 가능 표면(SAS)이라고 부르지 않는다.**
- 실제 전하 데이터를 연결하지 않았으므로 **정전기 퍼텐셜 표면이라고 부르지 않는다.**
- 표면 그림만으로 정량적인 접근성 수치를 주장하지 않는다.

## 7. 그림

| 그림 | 제목 | 실제 도구 | 상태 |
|---|---|---|---|
| P9-F1 | 반응 자리 입체 환경 비교 (X004 / X009 / X019 반응물) | BIOVIA Discovery Studio Visualizer (수치 계산) + matplotlib (작도) | 생성 |
| P9-F2 | 분석 대상 분자의 2D 구조 (참고용) | RDKit | 생성 |
| P9-F3 | Discovery Studio 3D 화면 이미지 (분자 7종) | BIOVIA Discovery Studio Visualizer (화면 캡처) | 확보 |

P9-F3 은 분자 7종을 한 장으로 묶어 `figures/fig3_dsv_3d_structures.png` 로 만들었다.
원본 캡처는 `screenshots/M01.png` ~ `M07.png` 에 있다.

**SaveImage 출력이 아니다.** 원자 이름표는 붙이지 않았으며, 반응 자리 수치는
`reaction_site_accessibility.csv` 와 본문 표에 있다.

## 8. SaveImage 실패 기록

보고서용 이미지는 확보했으나, **DiscoveryScript 의 `SaveImage` 는 끝내 파일을
만들지 못했다.** 사용자가 창을 앞으로 가져온 상태에서 실행했는데도 그랬다.

| 항목 | 내용 |
|---|---|
| 시도 | 분자 7종 × 형식 인자 8가지 (png, PNG, bmp, BMP, jpg, tif, gif, 인자 없음) |
| 결과 | 전부 0바이트. 파일이 만들어지지 않았다 |
| 같은 실행에서 된 것 | 문서 열기, 원자 수 읽기(M03 43개 등 원본과 일치), 표시 양식 적용, 표면 생성 |
| 배제된 원인 | 폴더 쓰기 권한 (같은 폴더에 로그 8개가 기록됐다), 한글 경로 (ASCII 전용 폴더를 썼다) |
| 실제 원인 | **밝히지 못했다** |

원인 추적이 늦어진 이유도 기록해 둔다. 최초 스크립트가 `eval` 로 예외를 잡으면서
**오류 문자열을 남기지 않았다.** "파일이 생겼는가"만 보고 "왜 안 생겼는가"는
버린 설계였다.

이미지는 사용자가 화면을 직접 캡처해 얻었다. **이것을 `SaveImage` 가 성공한
것처럼 쓰지 않는다.**

## 9. 기존 결과 보존

Phase 1~8 의 결과를 바꾸지 않았다. 경로 순위와 수율 판정, 문헌 등급에 어떤 점수도 더하지 않았다.

## 10. 산출물

| 파일 | 내용 |
|---|---|
| `structures/` | 분석에 쓴 MOPAC 최적화 SDF 7개 |
| `analysis/ds_raw_output.json` | Discovery Studio 가 돌려준 원본 값 |
| `analysis/accessibility.json` | 반응 자리 정리와 값 출처 구분 |
| `structure_validation.json` | 구조 대조 결과 |
| `reaction_site_accessibility.csv` | 보고서용 반응 자리 표 |
| `software_manifest.json` | 프로그램·버전·확인한 기능 |
| `visualization_manifest.json` | 수행한 시각화와 캡처 이미지 등록부 |
| `handoff_manifest.json` | 사용자 조작 항목 (완료) |
| `screenshots/` | 사용자가 캡처한 3D 화면 이미지 7장 |
| `figures/` | 그림과 figure_manifest.json |
| `phase9_summary.json` | 판정과 요약 |
| `report_evidence.json` | 보고서 근거 20건 |
| `logs/` | 실행 기록 |
