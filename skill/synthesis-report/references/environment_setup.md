# 환경 설치와 재현 — 상세

이 문서는 `SKILL.md` §C 에서 갈라낸 상세 절차다.
환경을 새로 만들 때만 읽는다.

---

## 환경 재현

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

## 한글·공백 경로

EPI Suite 와 Discovery Studio 는 한글이나 공백이 든 경로에서 실패한다.
이 저장소의 경로에 한글이 들어 있으면 그대로는 돌지 않는다.

해결: 입력 파일을 ASCII 로만 된 작업 폴더로 옮겨 실행하고, 산출물을
제자리로 되돌린다. 작업 폴더는 결과 폴더 밖에 둔다.

```
C:/Users/<계정>/AppData/Local/organic_synthesis_kgy/<도구>/
```

이 우회를 썼으면 어디서 돌렸는지 결과에 적는다. 나중에 결과가 어디서
나왔는지 찾을 수 없으면 재현이 안 된다.

## PowerShell 주의

- `.ps1` 파일을 ANSI 로 읽는다. **스크립트는 ASCII 로만 쓴다**
- `&&` 와 `||` 가 없다. `;` 와 `if ($?)` 를 쓴다

## 비밀값

`.env.example` 을 복사해 `.env` 를 만든다. `.env` 는 git 에서 제외된다.

**실제 키 값을 `.env.example` 에 적지 않는다.** 저장소에 올라간다.
기록에는 키의 **존재 여부만** 남긴다. 값은 로그·보고서·시험 자료·저장소
어디에도 남기지 않는다.
