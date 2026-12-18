# 물성 추정 — 상세 방법론

이 문서는 `SKILL.md` 에서 갈라낸 상세 방법론이다.
해당 단계를 수행할 때 읽는다. 매번 읽지 않는다.

핵심 규칙은 `SKILL.md` 에 있다. 여기에는 세부 적용 조건만 둔다.

---

## 물성 추정 (끓는점·녹는점 등이 필요할 때)

### 언제 하는가

양자화학 계산이 끝나 대상 분자가 정해진 뒤에 한다. 분자 구조를 새로 만들지
말고 앞 단계의 분자 등록부를 그대로 쓴다.

### 어떻게 부르는가

```
python scripts/smoke_test_episuite.py --out <결과>/smoke_test      # 먼저
python scripts/run_episuite.py   --input <분자목록> --out <결과>/raw
python scripts/parse_episuite.py --raw <결과>/raw --out <결과>/parsed
python scripts/analyze_properties.py  --root <저장소> --out <결과>
python scripts/make_property_figures.py --root <저장소> --out <결과>/figures
python scripts/build_phase8_package.py  --root <저장소> --out <결과>
```

- **설치 성공은 계산 성공이 아니다.** 반드시 smoke test 를 먼저 통과시킨다.
- 이 프로그램에는 명령줄 인터페이스가 없다. 공식 배치 메뉴를 쓴다.
  **없는 CLI 옵션이나 API 를 만들어 쓰지 않는다.**
- 경로에 한글이 있으면 실패한다. ASCII 전용 작업 폴더로 입력을 옮긴다.
- 무기 화합물은 추정 범위 밖이다. 대상에서 빼고 사유를 적는다.

### 결과를 읽는 규칙

- **예측값과 프로그램 내장 실험값을 다른 필드에 둔다.** 섞지 않는다.
- 끓는점은 압력 조건, 녹는점은 물질 형태, 증기압은 온도를 함께 적는다.
- log Kow 는 중성 분자 기준이며 log D 가 아니다.
- 유리 염기와 염은 다른 물질이다. **염의 실험값과 유리 염기의 추정값이 다르다고
  모델 오차라고 쓰지 않는다.**
- 추정 끓는점으로 실제 증류·정제·공정 조건을 말하지 않는다.
- 프로그램이 쓸 수 없을 때 RDKit 등으로 대신했다면 `actual_tool` 에 **실제 쓴
  도구 이름**을 적는다. RDKit 출력을 EPI Suite 출력이라고 쓰지 않는다.
