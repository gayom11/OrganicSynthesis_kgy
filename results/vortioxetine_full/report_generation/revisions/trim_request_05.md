# 보고서 분량 수정 요청 (5차)

> **읽기 전용입니다. 이 파일을 고쳐 쓰지 마세요.**
>
> 이것은 당신에게 드리는 **지시문**입니다. 산출물이 아닙니다. `results/vortioxetine_full/report_generation/revisions/` 에는 아무것도 저장하지 않습니다. 저장할 곳은 아래 '저장하는 법' 에 적힌 `raw/section_NN.md` 뿐입니다.
>
> 앞서 받은 `continuation_prompt.md` 는 끝난 일입니다. 11~13절은 이미 썼고 검증도 마쳤습니다. 그 지시문으로 돌아가지 마세요. 이 파일이 최신입니다.

보고서를 합쳐 Word 로 변환해 쪽수를 쟀습니다. **23쪽**입니다. 상한은 20쪽이고 목표 범위는 19.5쪽 이하입니다. **약 4쪽을 줄여야 합니다.**

아래 표가 시키는 대로 다 줄이면 약 18쪽이 됩니다. 빠진 그림 0장을 다시 넣으면 약 18쪽입니다.

어림값이 아닙니다. Word 가 쪽 번호를 직접 돌려준 값입니다.

## 절마다 잰 쪽수

| 절 | 시작 쪽 | 잰 쪽수 | 계획 쪽수 | 조치 |
|---|---:|---:|---:|---|
| 1. 표지 및 요약 | 1 | 1 | 1 | 그대로 |
| 2. 연구 목적과 범위 | 2 | 2 | 1 | **1쪽 줄인다** |
| 3. 모델과 방법 | 4 | 2 | 2 | 그대로 |
| 4. 역합성 경로 예측 | 6 | 3 | 3 | 그대로 |
| 5. 반응 조건 예측 | 9 | 1 | 2 | 짧다. 늘리지 않는다 |
| 6. 수율 예측 시도와 결과 | 10 | 2 | 2 | 그대로 |
| 7. 문헌 검증과 모델 간 비교 | 12 | 2 | 2 | 그대로 |
| 8. MOPAC 양자화학 분석 | 14 | 2 | 1 | **1쪽 줄인다** |
| 9. EPI Suite 물성 분석 | 16 | 2 | 1 | **1쪽 줄인다** |
| 10. Discovery Studio 구조 및 접근성 분석 | 18 | 1 | 1 | 그대로 |
| 11. 종합 논의 및 결론 | 19 | 2 | 1 | **1쪽 줄인다** |
| 12. Skill 및 연구 재현성 | 21 | 0.5 | 1 | 짧다. 늘리지 않는다 |
| 13. 참고문헌 | 21 | 2 | 1 | **1쪽 줄인다** |

## 줄이는 방법

- 수치와 단서는 남깁니다. 줄일 것은 같은 말을 두 번 한 문장, 앞 절에서 이미 말한 배경, 표로 이미 보여 준 내용을 다시 풀어 쓴 문단입니다.
- 근거가 있는 수치를 빼서 분량을 맞추지 않습니다. 한계와 금지 표현도 그대로 둡니다.
- 글자 크기나 여백을 줄이는 방법은 쓰지 않습니다. 변환 설정은 고정입니다.
- 계획보다 짧은 절을 늘려 균형을 맞추지 않습니다. 전체를 줄이는 것이 목적입니다.
- 이미 짧은 절: 5절, 12절. 손대지 않습니다.

## 그림 경로

보고서는 `report/` 에 저장합니다. 그림 경로는 그 파일을 기준으로 풀립니다. 그래서 `results/...` 가 아니라 **`../results/...`** 로 적어야 합니다. 지금 넣은 그림 경로에 `../` 가 빠져 있습니다.

```
![그림 N. 설명](../results/.../figures/xxx.png){width=14}
```

## 저장하는 법 — 중요

한 응답에 보고서 전체를 쓰려고 하면 출력이 1만 토큰쯤에서 끊깁니다. 끊기면 write 인자의 JSON 이 닫히지 않아 저장이 통째로 실패합니다. 1차 실행에서 다섯 번 모두 그렇게 실패했습니다.

그러니 **절 하나를 파일 하나로** 저장합니다.

1. **1번째 요청**: 1절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_01.md`
2. **2번째 요청**: 2절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_02.md`
3. **3번째 요청**: 3절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_03.md`
4. **4번째 요청**: 4절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_04.md`
5. **5번째 요청**: 5절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_05.md`
6. **6번째 요청**: 6절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_06.md`
7. **7번째 요청**: 7절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_07.md`
8. **8번째 요청**: 8절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_08.md`
9. **9번째 요청**: 9절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_09.md`
10. **10번째 요청**: 10절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_10.md`
11. **11번째 요청**: 11절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_11.md`
12. **12번째 요청**: 12절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_12.md`
13. **13번째 요청**: 13절을 저장합니다.
   - `results/vortioxetine_full/report_generation/raw/section_13.md`

이번 응답에서는 **1절만** 씁니다. 나머지는 제가 이어서 요청합니다.

각 파일은 `## N. 제목` 으로 시작합니다. 앞뒤에 다른 설명을 붙이지 않습니다. 합치는 일은 `assemble_report.py` 가 합니다.

## 철자

- 213줄: `USPTo` → `USPTO`

## 고치지 않을 것

- 수치는 전부 근거가 확인됐습니다 (151개, 근거 없는 값 0개). 값을 바꾸지 않습니다.
- 참고문헌 11건은 전부 등록부에서 확인했습니다. 빼지 않습니다.
- 한계·금지 표현은 그대로 둡니다. 검사기가 지적한 문장은 모두 '그렇게 주장하지 않는다' 는 부정문이었고, 오탐으로 기록했습니다.
