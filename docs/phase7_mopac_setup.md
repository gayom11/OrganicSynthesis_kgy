# Phase 7 — MOPAC 설치 및 실행 환경 기록

이 문서는 MOPAC 설치 과정, 확인한 출처, 겪은 문제와 해결을 기록한다.
계산 결과는 `results/vortioxetine_full/quantum_chemistry/` 에 있다.
방법론은 `skill/synthesis-report/references/quantum_chemistry_methodology.md` 에 있다.

---

## 1. 설치 전 확인

| 확인 | 결과 |
|---|---|
| PATH 에 MOPAC | 없음 |
| Program Files, Program Files (x86) | 없음 |
| AppData/Local, AppData/Roaming | 없음 |
| 프로젝트 디렉터리 | 없음 |
| C: 드라이브 여유 공간 | 138 GB |
| 기존 micromamba 환경 | aizynth, core, drfp, parrot, parrot39, synthex, yieldbert |

기존 설치가 없음을 확인한 뒤 새로 설치했다. 기존 환경은 하나도 건드리지 않았다.

---

## 2. 공식 출처 확인

| 항목 | 값 |
|---|---|
| 홈페이지 | https://openmopac.net/ |
| 저장소 | https://github.com/openmopac/mopac |
| 공식 최신 안정 릴리스 | v23.2.6 |
| 라이선스 | Apache-2.0 (v23.1.0 부터 LGPL 에서 변경) |
| 활성화 키 | **불필요** — 오픈소스 배포본에는 키 요구가 없다 |

버전 번호를 가정하지 않고 공식 릴리스 페이지에서 확인한 뒤,
설치 후 `mopac --version` 으로 실제 설치본의 버전을 다시 확인했다.

---

## 3. 설치

Windows 에서 Fortran 컴파일러 없이 공식 릴리스와 같은 버전을 재현 가능하게
설치하기 위해 conda-forge 사전 빌드 패키지를 썼다.

```
micromamba create -y -n mopac -c conda-forge mopac=23.2.6
```

| 항목 | 값 |
|---|---|
| 채널 | conda-forge |
| 패키지 | mopac-23.2.6-h3ee3bf4_0 (win-64, 2,204 kB) |
| 패키지 sha256 | `e8b685132dca8068914b2380287ccfc0d9b76c61940b0d54132dc8e1d3332fcc` |
| 설치 버전 (실측) | `MOPAC version 23.2.6` |
| 실행 파일 | `envs/mopac/Library/bin/mopac.exe` |
| 함께 설치된 도구 | `mopac-makpol.exe`, `mopac-param.exe` |

바이너리는 저장소에 커밋하지 않는다. 위 명령과 패키지 해시로 재현한다.

> **경로 주의** — conda-forge 는 실행 파일을 `envs/<이름>/Library/bin/` 에 둔다.
> `Scripts/` 가 아니다. micromamba 실행 파일 자체도 루트가 아니라
> `micromamba/Library/bin/micromamba.exe` 에 있다.

---

## 4. 실행 환경

| 항목 | 값 |
|---|---|
| OS | Windows 11 Pro 10.0.26300 |
| 아키텍처 | AMD64 |
| 계산 방법 | PM7 (반경험적) |
| 계산 환경 | 기체상 (용매 모델 없음) |
| 키워드 | `PM7 PRECISE XYZ EF AUX` |
| 후처리 Python | micromamba `core` 환경 (3.11.18, RDKit, matplotlib) |

작업 디렉터리에 한글과 공백이 포함된 OneDrive 경로를 쓴다.
MOPAC 이 이 경로에서 정상 동작하는지 먼저 확인했고 문제가 없었다.

---

## 5. smoke test

conda-forge mopac 패키지에는 예제 입력 파일이 동봉되어 있지 않다.
그래서 실험 생성열이 공개된 표준 소분자 3종을 썼다.

**합격 기준은 실험값 일치가 아니라 필수 항목 10개를 실제 출력에서 모두
확인하는 것이다.** 실행 파일이 존재한다거나 종료 코드가 0 이라는 것만으로
통과를 선언하지 않는다.

필수 항목: 입력 생성, 실제 프로세스 실행, 정상 종료, SCF 수렴, geometry 수렴,
생성열, HOMO/LUMO, 쌍극자, 원자 전하, 최적화 좌표.

| 분자 | 상태 | ΔHf (kcal/mol) | 실험값 | 차이 | gap (eV) | 쌍극자 (D) | 판정 |
|---|---|---:|---:|---:|---:|---:|---|
| water | success | −57.800 | −57.80 | +0.000 | 16.164 | 2.129 | 통과 |
| methane | success | −14.404 | −17.80 | +3.396 | 19.642 | 0.000 | 통과 |
| benzene | success | 22.955 | 19.82 | +3.135 | 10.060 | 0.000 | 통과 |

실험값 출처는 NIST WebBook 의 기체상 표준 생성열이다.
차이 0~3.4 kcal/mol 은 PM7 의 일반적인 오차 범위와 일치한다.
다만 이 세 분자는 PM7 학습 집합에 포함되므로 **일치가 일반적인 예측 정확도를
뜻하지는 않는다.**

원본 출력은 `results/vortioxetine_full/quantum_chemistry/smoke_test/raw/`,
파싱 결과는 `.../smoke_test/parsed/` 에 있다.

---

## 6. 겪은 문제와 해결

### 6.1 라이선스 파일 오인 (해결)

`envs/mopac/Library/COPYING.txt` 는 BSD-3-Clause 였다. 이것을 MOPAC 의
라이선스로 적을 뻔했다. 실제로는 같은 환경에 설치된 **의존 패키지**의 사본이다.

→ `conda-meta/mopac-23.2.6-h3ee3bf4_0.json` 의 패키지 메타데이터와
공식 GitHub 저장소에서 MOPAC 자체의 라이선스가 **Apache-2.0** 임을 확인했다.

### 6.2 Git Bash 경로 변환 (해결, 재발 사례)

Python 코드 **안**에 `/c/Users/...` 형식 경로를 쓰면 `FileNotFoundError` 가 난다.
Git Bash 는 인자와 환경 변수만 변환하고 코드 내부 문자열은 변환하지 않는다.

→ 코드 안에서는 `C:/...` 형식을 쓰거나 경로를 인자로 전달한다.
Phase 6 에서도 같은 문제를 겪었다.

### 6.3 수렴 문구 미인식으로 인한 오판 (해결)

→ `docs/validation_and_corrections.md` 의 P7-01 참조.

### 6.4 `.aux` 블록 과잉 포착 (해결)

→ `docs/validation_and_corrections.md` 의 P7-02 참조.

---

## 7. 재설치 방법

```
micromamba create -y -n mopac -c conda-forge mopac=23.2.6
export MOPAC_EXE="<micromamba_root>/envs/mopac/Library/bin/mopac.exe"
"$MOPAC_EXE" --version      # MOPAC version 23.2.6 이 나와야 한다
```

이후 `skill/synthesis-report/scripts/run_phase7.py` 를 실행하면
smoke test 부터 증거 묶음까지 한 번에 수행한다.
MOPAC 을 찾지 못하면 양자화학 항목을 미계산으로 표시하고 종료한다.
**다른 값(RDKit 서술자 등)으로 대체하지 않는다.**
