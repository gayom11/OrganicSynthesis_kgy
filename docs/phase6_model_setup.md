# Phase 6 — SynthEx 설치 및 실행 환경

## 1. 출처

| 항목 | 값 |
|---|---|
| 저장소 | `https://github.com/schwallergroup/synthex` |
| 브랜치 | `submission` (교수님이 지정한 브랜치) |
| 커밋 | `e4ff392ef0e9bdd58799922444901d6e76e5e6fd` |
| 커밋 제목 | Pin compatible CI toolchain |
| 커밋 일시 | 2026-09-08 09:22:19 +0200 |
| 라이선스 | MIT (Copyright 2025 LIAC@EPFL) |
| 공식 자료 | https://synthatlas.epfl.ch |

로컬 작업 사본: `C:/Users/KKY/AppData/Local/organic_synthesis_kgy/repos/synthex`.
**저장소 파일은 한 줄도 수정하지 않았다.**

## 2. Phase 1 의 `not_run` 기록은 정확했다

Phase 6 시작 시점에 확인한 상태다.

| 확인 항목 | 상태 |
|---|---|
| `.venv` | 없음 — 설치된 적이 없다 |
| `uv` | PATH 에 없음 |
| `runs/` | 존재하되 파일 0개 |
| `.env` | 없음 |
| `GEMINI_API_KEY` | 미설정 |
| `SYNTHEX_AIZYNTHFINDER_CONFIG` | 미설정 |

Phase 1 이 SynthEx 를 `not_run` 으로 남긴 것은 사실에 맞는 기록이었다.

## 3. 환경 구성

기존 환경을 건드리지 않고 새 env 를 만들었다.

```bash
micromamba create -n synthex python=3.11 uv -c conda-forge
```

- micromamba 실행 파일은 `.../micromamba/Library/bin/micromamba.exe` 에 있다
  (루트가 아니다).
- 생성된 `uv` 도 `envs/synthex/Library/bin/uv.exe` 에 있다 (`Scripts` 가 아니다).

기존 `core`, `aizynth`, `drfp`, `parrot`, `parrot39`, `yieldbert` env 는 변경하지
않았다.

## 4. 설치

공식 절차(`instructions.md` §2)를 그대로 따랐다.

```bash
uv sync --python <env python> --frozen --extra manuscript
```

`--frozen` 이 `uv.lock` 을 그대로 적용한다. 설치 결과가 README 기재값과 일치했다.

| 패키지 | 설치 버전 | README 기재 |
|---|---|---|
| synthex | 0.1.0 | 0.1.0 |
| google-genai | 1.75.0 | 1.75.0 |
| aizynthfinder | 4.4.1 | 4.4.1 (pyproject 고정) |
| rdkit | 2023.9.6 | 2023.9.6 |
| pydantic | 2.13.4 | 2.13.4 |
| pyyaml | 6.0.3 | 6.0.3 |

### 편차 한 가지

`uv` 자체는 0.13.15 로, README 가 검증한 범위(0.6.17~0.12.9)보다 최신이다.
`--frozen` 이 패키지 버전을 고정하므로 설치 결과에는 영향이 없었고, 실제 설치 버전이
README 와 일치함을 위 표로 확인했다. 이 편차를 `model_manifest.json` 에 적어 두었다.

## 5. 외부 자산

manuscript 프로필은 `completion.enabled: true` 라서 AiZynthFinder 설정 경로를
요구한다. **LLM 호출보다 먼저** 검사하므로, 키가 있어도 이 경로가 없으면 멈춘다.

SynthEx 공식 라이선스 stock/policy 자산은 별도 배포라 보유하지 않는다.
대신 Phase 1 에서 내려받은 AiZynthFinder 4.4.1 자산을 지정했다.

| 자산 | 파일 |
|---|---|
| uspto 확장정책 | `uspto_model.onnx`, `uspto_templates.csv.gz` |
| ringbreaker 확장정책 | `uspto_ringbreaker_model.onnx`, `uspto_ringbreaker_templates.csv.gz` |
| filter 정책 | `uspto_filter_model.onnx` |
| stock | `zinc_stock.hdf5` |

`aizynthfinder` 버전이 SynthEx 요구(`==4.4.1`)와 정확히 일치한다.
설정 검증이 통과했다.

```
valid synthex-config-1.0; 1 asset path(s) found
```

**한계.** 공식 라이선스 자산이 아니므로 말단 완성 단계가 논문 결과와 완전히 동일하지
않을 수 있다. `SYNTHEX_ASSET_MANIFEST` 는 보유하지 않아 비워 두었다(선택 항목).

## 6. 자격증명 처리

- 키는 저장소 바깥 `.env` 에만 둔다. `.gitignore` 11행이 `.env` 를 제외한다.
- 파일 권한을 제한했다.
- **키 값은 소스, 로그, 결과 파일, 보고서, 문서 어디에도 기록하지 않는다.**
  존재 여부와 유효성만 기록한다.
- `run_synthex.py` 가 출력과 로그에서 키 문자열과 `AIza...` 형태를 `<REDACTED>` 로
  치환한다.
- 사용자 이메일 등 개인 정보를 외부 요청에 넣지 않았다.

`.env` 경로는 반드시 슬래시로 적는다. uv 의 `.env` 파서가 역슬래시를 거부한다.

확인한 사항: 인증 성공, gemini 계열 56종 접근 가능,
`gemini-3.7-flash` 와 `gemini-3.1-pro-preview` 모두 사용 가능.

## 7. Windows 어댑터

공식 오프라인 데모가 `checkpoint digest mismatch` 로 실패했다. 원인은 상류의
LF/CRLF 처리 결함이다. 자세한 분석과 수치 근거는
`docs/validation_and_corrections.md` 의 P6-01 에 적었다.

Phase 6 §14 에 따라 **공식 코드를 수정하지 않고** 외부 어댑터로 우회했다.

`skill/synthesis-report/scripts/synthex_win_adapter.py` 가 `Path.write_text` 의
줄바꿈만 LF 로 고정한다. win32 에서만 동작하고 파일 내용은 바꾸지 않는다.

## 8. 공식 검증 명령 결과

| 명령 | 결과 |
|---|---|
| `synthex reaction validate examples/reactionjson/bond-break.json` | `valid reactionjson-1.0` |
| `synthex route validate examples/routejson/two-step-route.json` | `valid routejson-1.0` |
| `python demo/run_demo.py` (어댑터 경유) | `SynthEx offline demo: PASS` |
| `synthex validate-run runs/nature-demo` | `valid run-manifest-1.0: complete, 5 checkpoint(s)` |
| `demo/expected-summary.json` 대조 | 전 항목 일치 |
| `synthex config validate ... --assets` | `valid synthex-config-1.0; 1 asset path(s) found` |

**데모의 성격.** 이 데모는 `demo/replay-responses.json` 의 응답 5건을 재생한다.
자격증명이 필요 없고 실제 모델 추론이 아니다. 파이프라인 단계가 도는지만 검증한다.
보고서에서 이 통과를 "SynthEx 추론 성공" 으로 쓰면 안 된다.

## 9. 사용 가능한 CLI

```
reaction  route  schema  config  plan  batch  stage  complete  show
validate-run  import-legacy
```

실제 추론 명령:

```bash
uv run --env-file .env synthex plan '<SMILES>' \
  --target-id <id> --config configs/synthex.manuscript.yml \
  --output runs/<id> --model gemini-3.7-flash [--resume]
```

`--resume` 은 완료된 단계를 재사용한다. 일시적 서비스 오류 뒤 불필요한 재호출을
막는 데 쓴다.
