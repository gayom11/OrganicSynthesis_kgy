# 환경 재현

단계마다 쓰는 Python 환경이 다르다. 모델들의 의존성이 서로 충돌하기
때문이다. **하나로 합치려 하지 않는다.**

## 환경 목록

| 환경 | Python | 쓰는 단계 | 재현 방법 |
|---|---|---|---|
| `core` | 3.11.18 | 분석·통합·보고서 준비 전부 | `core.requirements.txt` |
| `aizynth` | 3.11.18 | 역합성 경로 탐색 | `aizynth.requirements.txt` |
| `parrot` | 3.10.22 | 반응 조건 예측 | `parrot.requirements.txt` |
| `parrot39` | 3.9.23 | Parrot 보조 (구버전 의존성) | `parrot39.requirements.txt` |
| `yieldbert` | 3.11.18 | Yield-BERT 수율 예측 | `yieldbert.requirements.txt` |
| `drfp` | 3.11.18 | DRFP 지문 기반 수율 | `drfp.requirements.txt` |
| `synthex` | 3.11.18 | SynthEx — **인터프리터만** | 저장소의 `uv.lock` |
| `mopac` | 없음 | MOPAC — **네이티브 실행 파일** | `MOPAC_EXE` 환경 변수 |

`mopac` 에는 `python.exe` 가 없다. MOPAC 은 Python 꾸러미가 아니라
실행 파일이다. 이 환경에서 Python 을 찾으려 하면 실패한다.

## 설치

```
micromamba create -n <환경> python=<판> -y
micromamba run -n <환경> python -m pip install -r environments/<환경>.requirements.txt
```

## 외부 프로그램

Python 환경으로 재현되지 않는다. 각각 따로 설치하고 경로를 환경 변수로 준다.
`.env.example` 를 복사해 `.env` 를 만들어 쓴다.

| 프로그램 | 환경 변수 | 설치 |
|---|---|---|
| MOPAC | `MOPAC_EXE` | 공식 배포본 |
| EPI Suite | `EPISUITE_DIR` | EPA 배포본. **저장소에 넣지 않는다 (저작권)** |
| Discovery Studio Visualizer | `DSV_ROOT` | BIOVIA 무료 배포본 |
| ASKCOS | `ASKCOS_URL` | 로컬 서비스 |

## 확인

```
python skill/synthesis-report/scripts/run_pipeline.py --mode preflight \
    --name <이름> --smiles "<SMILES>" --output-dir results/<이름>
```

아무것도 실행하지 않고 무엇이 준비됐고 무엇이 빠졌는지만 알려준다.
빠진 프로그램이 있으면 그 단계는 건너뛰고 나머지는 돌아간다.
