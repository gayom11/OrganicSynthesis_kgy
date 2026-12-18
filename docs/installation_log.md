# 설치 기록

무엇을 어디에 넣었고, 막힌 곳에서 무엇을 했는지 순서대로 적는다.
**시스템 설정은 바꾸지 않았다.** 시스템 Python 3.14.5 와 PATH 는 그대로다.

---

## 1. 기계와 운영체제

| 항목 | 값 |
|---|---|
| OS | Windows 11 Pro 10.0.26300 |
| CPU | AMD Ryzen 5 9600X (6코어 / 12스레드) |
| 메모리 | 31.09 GB |
| GPU | AMD Radeon 내장. **CUDA 없음** |
| 디스크 | C: 내려받기 전 174.5 GB → 내려받은 뒤 169.4 GB |
| 시스템 Python | 3.14.5 / pip 26.1.1 |
| git | 2.54.0 |
| Docker | 29.9.3 (처음에는 데몬이 꺼져 있었고, 띄워서 linux / 12 CPU 로 확인) |
| WSL | WSL2, `docker-desktop` 과 `Ubuntu` |
| node | 24.19.0 |

처음 조사에서 conda, mamba, micromamba 가 모두 없었다. 하네스는 OpenCode 만 있었고
(`C:\Users\KKY\.opencode\bin\opencode.exe`) Pi 와 Feynman 은 없었다. 추가 분석 프로그램
(MOPAC, EPI Suite, Discovery Studio Visualizer) 도 없었다. Solar/Upstage API 키도 환경에
없었다.

## 2. 왜 micromamba 인가

시스템에 있는 Python 은 3.14.5 하나뿐인데, RDKit·PyTorch·AiZynthFinder 가 아직 3.14 를
지원하지 않는다. 시스템 Python 을 내리거나 바꾸는 것은 사용자의 다른 작업을 망가뜨릴 수
있어서 하지 않았다.

사용자에게 물어 **사용자 로컬 micromamba** 를 골랐다. 관리자 권한이 필요 없고, 시스템
레지스트리와 PATH 를 건드리지 않으며, 지우고 싶으면 폴더 하나만 지우면 된다.

- 설치 위치: `%LOCALAPPDATA%\micromamba` (내려받기 4.7 MB, `micromamba.exe` 11.7 MB)
- 저장소와 모델: `%LOCALAPPDATA%\organic_synthesis_kgy\`

### 환경 구성

| 환경 | Python | 쓰임 |
|---|---|---|
| `core` | 3.11.18 | RDKit, 검증·정리·그림 스크립트 |
| `aizynth` | 3.11 | AiZynthFinder 4.4.1 |
| `yieldbert` | 3.10 | rxn_yields, rxnfp, transformers |
| `parrot39` | 3.9 | Parrot, simpletransformers |

모델마다 요구하는 판이 충돌해서 한 환경에 모을 수 없었다.

## 3. 저장소

| 저장소 | 커밋 | 크기 | 비고 |
|---|---|---|---|
| `rxn_yields` | `d9e6b87c` | 2,054 MB | |
| `drfp` | `f3b71344` | 579 MB | |
| `Parrot` | `0fb23255` | 133 MB | 교수님 기록과 **일치** |
| `synthex` | `e4ff392e` | 5 MB | `submission` 가지. 교수님 기록과 **일치** |
| `context_recommender` | `d3422bf7` | | ASKCOS v2 |

내려받기는 사용자 승인을 받고 진행했다(최대 ~25 GB 범위, 모두 무료·공개). 유료 API 호출은
하지 않았다.

## 4. 막힌 곳과 대응

순서대로 적는다. 해결하지 못한 것도 그대로 적는다.

### 4.1 micromamba 가 PowerShell 에서 환경 변수를 망가뜨림

`micromamba run -n core` 를 쓰면 `'NIOENCODING' is not recognized` 처럼 변수 이름이 잘렸다.
환경의 `python.exe` 를 **직접 부르는 방식**으로 바꿔 넘겼다.

### 4.2 PowerShell here-string 안의 `python -c` 가 따옴표를 망가뜨림

`SyntaxError: '(' was never closed`. 짧은 `.py` 파일을 만들어 실행하는 방식으로 바꿨다.

### 4.3 AiZynthFinder: `pyarrow requires NumPy 2.0 or newer, found 1.26.4`

`pip install "pyarrow<17"` → 16.1.0. 해결.

### 4.4 AiZynthFinder: `DLL load failed while importing onnxruntime_pybind11_state`

onnxruntime 1.26.0 에서 발생. 1.19.2 로 내려 해결. pip 는 aizynthfinder 4.4.1 이 1.23 이상을
원한다고 경고하지만 ONNX 정책 적재와 추론이 모두 정상이다.
`config/models.yaml` 의 `known_issues` 에 적어 두었다.

### 4.5 AiZynthFinder: `KeyError: 'stock'`

`AiZynthFinder(configdict=...)` 가 넘긴 사전에서 키를 **소비한다**. 필요한 키를 미리 따로
저장하고 `copy.deepcopy(cfg)` 를 넘기도록 고쳤다.

### 4.6 AiZynthFinder: `TypeError: float() argument must be ... not 'dict'`

판 4 의 `routes.scores` 는 채점기별 사전을 돌려준다. `"state score"` 를 우선으로 꺼내는
`normalize_score()` 를 더했다.

### 4.7 `rxnfp` 설치 실패

`scipy==1.4.1` 을 고정하고 있어 원본에서 빌드하려다 실패한다. `transformers==4.46.3` 을
정상 설치하고 `rxnfp` 는 `--no-deps` 로 넣은 뒤 `rdkit` 을 따로 더했다.

### 4.8 `rxnfp.tokenization` → `No module named 'pkg_resources'`

setuptools 84.2.1 이 `pkg_resources` 를 없앴다. `pip install "setuptools<81"` → 80.10.2.
해결. 이때 `run_yieldbert.py` 는 토크나이저를 **다른 것으로 바꾸지 않고 거부**했다. 조용히
다른 토크나이저를 쓰면 결과가 달라지기 때문이다.

### 4.9 Parrot: Python 3.10 에서 `cannot import name 'Iterable' from 'collections'`

simpletransformers 0.63.6 이 오래된 API 를 쓴다. 남의 저장소를 고치는 대신 **Python 3.9 로
환경을 다시 만들었다**(`parrot39`).

### 4.10 Parrot: simpletransformers 메타데이터 생성 실패

`transformers==4.18.0` 과 `scikit-learn` 을 먼저 정상 설치하고 `simpletransformers` 는
`--no-deps` 로 넣은 뒤, 실행하며 모자란 것을 하나씩 채웠다(`tensorboard`, `datasets`,
`pyarrow`, `multiprocess`, `httpx`, `xxhash`, `tensorboardX`, `matplotlib`, `seaborn`,
`IPython`, `bertviz`). 끝나고 `numpy==1.26.4`, `pandas==1.5.3` 을 다시 고정했다.

### 4.11 Parrot: `cannot import name '_scaled_dot_product_attention'`

`models/model_layer.py` 가 torch 의 비공개 API 를 쓴다. 1.13 이후 사라졌다.
`torch==1.13.1+cpu` 설치로 해결.

### 4.12 Parrot: import 중 프로세스가 조용히 죽음 (가장 오래 걸린 문제)

출력도 오류도 없이 끝났다. `-X faulthandler` 로 돌려서 원인을 찾았다.

```
Windows fatal exception: access violation
  File "...site-packages/sentencepiece/__init__.py", line 6 in <module>
  ... transformers/models/t5/tokenization_t5.py
  ... rxnfp/models.py line 18
```

`sentencepiece` import 가 접근 위반을 낸다. `transformers` 가 T5 토크나이저를 지연
import 하면서 불리고, `bertviz` 의 의존성으로 환경에 들어와 있었다. Parrot 은 BERT
토크나이저만 쓰므로 `parrot39` 에서 **제거**해 해결했다.

처음에는 작업 폴더 경로에 공백과 한글이 있어서라고 보고 저장소 안으로 입출력을 옮겼는데,
그것은 원인이 아니었다. 저장소 안에서 실행하는 방식은 예방 조치로 남겨 두되, 상태 파일의
설명을 사실에 맞게 고쳤다.

### 4.13 Parrot: `NameError: name 'caonicalize_rxn_smiles' is not defined`

`sentencepiece` 를 치운 뒤 다음으로 나온 문제다. `pandarallel` 이 Windows 의 spawn 방식으로
작업자를 만들면 저장소의 전역 함수를 찾지 못한다.

저장소를 고치지 않고 `parrot_windows_adapter.py` 를 따로 만들어, `parallel_apply` 를
**같은 함수의 직렬 `apply`** 로 바꾼 뒤 저장소의 `inference.main` 을 그대로 부른다. 계산
결과는 같다. 모델·체크포인트·설정·빔 설정은 건드리지 않았다.

### 4.14 Parrot: 결과 반응 SMILES 표기가 입력과 다름

Parrot 이 반응 SMILES 를 정규화하고 반응물 순서를 바꿔 돌려준다. 문자열 비교로는 짝이
맞지 않아 `parrot_step_map.json` 에 단계 ↔ 출력 표기 대응을 남기고, 정리 스크립트가 그것을
쓰도록 했다.

### 4.15 SynthEx: `checkpoint digest mismatch: strategies.json`

체크포인트의 sha256 을 `\n` 으로 끝나는 문자열에서 구하면서 저장은 `Path.write_text` 의
기본값으로 한다. Windows 에서 `\n` → `\r\n` 으로 바뀌어 digest 가 어긋난다. 만들어진
`strategies.json` 의 줄바꿈 6개가 모두 CRLF 임을 확인해 원인을 확정했다.

실행 중에만 `Path.write_text` 의 줄바꿈 변환을 끄는 방식으로 넘겼다. 저장소는 고치지 않았다.

### 4.16 matplotlib 이 막대그래프에서 C 수준으로 죽음

`fig3`, `fig4` 가 만들어지지 않고 프로세스가 종료 코드 없이 끝났다. `-X faulthandler` 로
`Windows fatal exception: code 0xc06d007f` 가 `matplotlib/bezier.py` 에서 난다는 것을 찾았다.

matplotlib 3.11.2 → 3.9.4 로 내려도 그대로였다. 원인은 **numpy 2.4.6** 이었다.
`numpy==2.2.6` 으로 내리자 해결됐다. RDKit 도 정상 동작함을 함께 확인했다.

### 4.17 `sha256sum` 이 경로 앞에 `\` 를 붙임

역슬래시가 든 경로를 줄 때 생긴다. 폴더로 이동한 뒤 상대 경로로 다시 돌려 해결했다.

### 4.18 콘솔 글자 깨짐

cp949 와 utf-8 이 섞였다. 이후 실행에서 `PYTHONIOENCODING=utf-8` 을 설정했다.

### 4.19 GitLab README 를 웹에서 읽지 못함

자바스크립트로 그리는 페이지라 "Loading" 만 돌아왔다. 저장소를 받아 `README.md` 를 직접
읽었다.

## 5. ASKCOS 컨테이너

- 공개 MIT 저장소를 받아 **CPU 이미지를 직접 빌드**했다(4.65 GB). 레지스트리 로그인이
  필요 없다.
- 모델 파일(v1 + v2)은 Dropbox 공개 링크에서 `curl` 로 받았다.
- 컨테이너 `context_recommender` 를 띄우고 `/health` → `{"message":"Alive!"}` 확인.
- 포트 9901 과 `POST /api/v2/condition/FP` 는 교수님 예제와 같다.

작업이 끝나면 컨테이너를 멈춘다. 다시 쓰려면 같은 이미지를 띄우면 된다.

## 6. 설치하지 않은 것

| 항목 | 상태 | 비고 |
|---|---|---|
| SynthEx 실제 추론 | 불가 | Google Gemini API 키 필요. 설치와 오프라인 데모는 통과 |
| Solar Pro4 | 키 미설정 | 사용자가 직접 설정하기로 함 |
| Pi, Feynman 하네스 | 미설치 | 추가 분석 항목 |
| MOPAC | 미설치 | |
| EPI Suite | 미설치 | |
| Discovery Studio Visualizer | 미설치 | |

이들의 결과는 **하나도 만들어 넣지 않았다**.
