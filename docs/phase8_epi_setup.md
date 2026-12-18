# Phase 8 — EPI Suite 설치 및 실행 환경

## 1. 공식 출처

| 항목 | 값 |
|---|---|
| 프로그램 | US EPA EPI Suite™ (Estimation Program Interface) |
| 버전 | **v4.11** + 2017년 7월 업데이트 |
| 공식 배포 | https://www.epa.gov/tsca-screening-tools/download-epi-suitetm-estimation-program-interface-v411 |
| 설치 파일 | `episetup_v411_3.exe` (73,789,440 bytes = 70.37 MB, 페이지 표기와 일치) |
| sha256 | `9b1f39d38d2daa5ebc539eccd87acac9d6d12f2a13a67aecb3a8e2d39dfe1b91` |
| 업데이트 | `epi_2017_july19_update_files.zip` (19,087,832 bytes) |
| sha256 | `237b878e90a1a0b1990d49e86cfa47c3133b89bab877642be6bbe42555e2e30e` |
| 계정 등록 | **불필요** — 공개 직접 다운로드 |

두 파일 모두 `epa.gov` 에서 HTTPS 로 직접 받았다. 비공식 사이트의 실행 파일을 쓰지 않았다.

## 2. 라이선스

EPA 다운로드 페이지가 명시하는 조건:

- `©2000 - 2017 U.S. Environmental Protection Agency` (BioHCWIN, KOAWIN 제외)
- 개인·업무용 컴퓨터에서 내려받아 사용할 수 있다.
- **개작, 수정, 병합, 2차적 저작물 작성이 허용되지 않는다.**
- 저작권·상표 표시를 제거할 수 없다.
- 재배포 허용 문구가 없다. **퍼블릭 도메인이 아니다.**

따라서 **프로그램 바이너리를 이 저장소에 넣지 않는다.** 설치 방법만 기록한다.
EPI Suite 가 출력한 수치는 계산 결과이며 프로그램 자체의 배포가 아니다.

## 3. 설치 과정과 실제로 만난 문제

### 3.1 공식 설치 관리자가 실패했다 (P8-01)

```
msiexec /i epiwebsetup.msi /qn   ->  종료 코드 1603
```

로그의 실패 지점:

```
Action start: VSDCA_VsdLaunchConditions
This setup requires the .NET Framework version 2.0.50727.
  Please install the .NET Framework and run this setup again.
CustomAction VSDCA_VsdLaunchConditions returned actual error code 1603
Property(S): VSDFrameworkVersion = 2.0.50727
Property(S): VSDAllowLaterFrameworkVersions = False
```

이 PC 에는 .NET Framework **4.8** 만 있고 **3.5(2.0 포함)** 가 없다.
`VSDAllowLaterFrameworkVersions = False` 이므로 상위 버전으로 대체되지 않는다.

이는 EPA 가 페이지에 적어 둔 알려진 사항이다.

> "If your computer uses the Windows 10 Operating System or higher and you are
> experiencing any technical difficulties... enable .NET Framework 3.5
> (includes .NET 2.0 and 3.0) through Windows Features."

**.NET Framework 3.5 활성화에는 관리자 권한이 필요하다.**
`Get-WindowsOptionalFeature -Online` 이 "권한 상승이 필요합니다" 로 거부됐다.

### 3.2 관리자 권한 없이 진행한 방법

설치 관리자의 **실행 조건 검사**만 .NET 2.0 을 요구한다.
실제 계산 모듈은 고전 Win32 실행 파일이며 .NET 에 의존하지 않는다.
.NET 이 필요한 것은 통합 인터페이스 `EpiWeb1.exe` 뿐이다.

그래서 배포본의 파일을 **그대로** 꺼내 쓰는 방법을 택했다.

| 단계 | 방법 | 확인 |
|---|---|---|
| 1 | 자체 압축 해제 exe 가 WinZip Self-Extractor 임을 확인 | 내부에 `epiwebsetup.msi`, `setup.exe` |
| 2 | Python `zipfile` 로 직접 추출 (실행하지 않음) | `testzip()` 이상 없음 |
| 3 | MSI 메타데이터 확인 | ProductName `EPISUITE41`, Version `4.1.25`, Manufacturer `SRC` |
| 4 | MSI 내장 CAB 을 잘라내 `expand.exe` 로 전개 | 354개 파일 |
| 5 | MSI 의 File/Component/Directory 테이블로 원래 이름·배치 복원 | 354/354 배치 |
| 6 | **MSI 선언 크기와 실제 파일 크기 대조** | **불일치 0개** |
| 7 | 2017 업데이트 zip 적용 | 38개 덮어쓰기, 2개 신규 |

6번이 핵심이다. 파일 내용이 공식 배포본과 **바이트 단위로 동일**함을 확인했다.
파일을 고치지 않았으므로 라이선스의 "개작 금지" 에 저촉되지 않는다.

설치 위치: `C:\Users\KKY\AppData\Local\organic_synthesis_kgy\episuite` (프로젝트 밖)

### 3.3 재현 방법

관리자 권한이 있는 환경에서는 공식 경로가 더 간단하다.

1. Windows 기능에서 **.NET Framework 3.5** 활성화
2. `episetup_v411_3.exe` 실행 → `setup.exe` 실행 (기본 위치 `C:\EPISUITE41`)
3. `epi_2017_july19_update_files.zip` 을 설치 폴더에 풀어 덮어쓰기

이 프로젝트의 스크립트는 `--episuite-dir` 로 설치 위치를 받으므로 둘 다 동작한다.

## 4. 자동화 인터페이스 — 실제로 지원되는 것만 썼다

EPI Suite 에는 **명령행 인터페이스가 없다.** 존재하지 않는 CLI 옵션이나 API 를 만들지 않았다.

명령행 인자 시험 결과:

| 호출 | 결과 |
|---|---|
| `MPBPNT.exe` | GUI 창 `Mpbpwin v1.44` |
| `MPBPNT.exe CCO` | 같음 — 인자를 쓰지 않는다 |
| `MPBPNT.exe batch.smi` | 같음 — 인자를 쓰지 않는다 |

대신 **공식 배치 기능**이 메뉴에 있다. 각 모듈의 메뉴를 Win32 API 로 직접 읽어 확인했다.

| 모듈 | 창 제목 | 메뉴 항목 | 단축키 | 명령 ID |
|---|---|---|---|---|
| MPBPWIN | `Mpbpwin v1.44` | Text Batch File Input (No MP-BP) | F5 | 45 |
| KOWWIN | `KOWWIN v1.69` | Batch File Input using SMILES Strings | F5 | 45 |
| WSKOWWIN | `Wskowwin v1.43` | Batch File Input using SMILES Strings | F5 | 45 |
| WATERNT | `WATERNT v1.02` | Batch File Input using SMILES Strings | F5 | 45 |

네 모듈 모두 같은 명령 ID 를 쓴다. `scripts/run_episuite.py` 는 이 **공식 메뉴 항목**을
`WM_COMMAND` 로 호출하고, 뒤따르는 공식 대화상자에 입력 파일 경로를 넣는다.
계산은 전적으로 EPI Suite 가 수행한다.

### 공식 입력 형식 (프로그램이 출력한 원문)

> StringFormat -- on each line, the SMILES string comes first and ends with
> the first blank space...name or ID can follow the blank space.

따라서 `<SMILES> <molecule_id>` 한 줄씩 쓴다. 식별자에 공백을 넣지 않는다.

### 배치 출력 옵션

MPBPWIN 의 배치 옵션 대화상자는 **예측값과 실험값을 따로** 제공한다.

| 항목 | 컨트롤 ID |
|---|---|
| Boiling Pt (estimated) | 1102 |
| Melting Pt (estimated) | 1103 |
| Vapor Pressure (estimated) | 1104 |
| Boiling Pt (experimental) | 1105 |
| Melting Pt (experimental) | 1106 |
| Vapor Pressure (experimental) | 1109 |
| Full Output | 1110 |

전부 선택해 실행하고, 체크 상태를 `BM_GETCHECK` 로 **실제로 확인**한 뒤 진행한다.

## 5. GUI 자동화에서 겪은 문제 (P8-02, P8-03)

| # | 증상 | 원인 | 수정 |
|---|---|---|---|
| P8-02 | 스크립트가 무한 대기 | 모달 대화상자가 뜨면 `SendMessage` 가 영영 반환하지 않는다 | 상태 조회는 `SendMessageTimeout`, 클릭은 비동기 `PostMessage` 로 바꿨다 |
| P8-03 | `Start Batch` 클릭이 먹지 않음 | 버튼에 직접 보낸 `BM_CLICK` 을 이 대화상자가 처리하지 않는다 | 부모 대화상자에 `WM_COMMAND`/`BN_CLICKED` 알림을 보내는 방식 추가 |
| P8-04 | 입력 파일이 수락되지 않음 | 파일 대화상자에 **상대 경로**를 넣었다 | 절대 경로로 바꾸고, 한글·공백이 없는 ASCII staging 경로로 복사해 넣는다 |
| P8-05 | 모듈이 죽은 뒤에도 600초 대기 | 출력 대기 루프가 자식 프로세스 종료를 보지 않았다 | `proc.poll()` 로 조기 종료를 감지해 즉시 상태를 남긴다 |

## 6. 실행 환경

| 항목 | 값 |
|---|---|
| OS | Windows 11 Pro (10.0.26300) |
| .NET | 4.8 설치됨 / **3.5 없음** (관리자 권한 필요) |
| Python | 3.11 (micromamba `core` 환경) |
| 한글·공백 경로 | 결과는 OneDrive 한글 경로에 저장되고, 프로그램 입력만 ASCII 경로를 쓴다 |

## 7. smoke test

`scripts/smoke_test_episuite.py` — 참조 분자 benzene, toluene.

필수 10개 항목 **전부 통과**. 설치만으로 성공 판정하지 않는다는 기준을 파일에 기록했다.

| | 실험 BP | 예측 BP | 실험 MP | 예측 MP | 실험 logKow | 예측 logKow |
|---|---:|---:|---:|---:|---:|---:|
| benzene | 80.0 | 102.24 | 5.5 | −77.92 | 2.13 | 1.993 |
| toluene | 110.6 | 125.72 | −94.9 | −59.17 | 2.73 | 2.540 |

실험값은 EPI Suite 내장 데이터베이스가 돌려준 값이며, 내 쪽에서 만들어 넣지 않았다.
벤젠의 녹는점 예측이 실험값과 83 °C 어긋난다. 이 단계에서 이미 드러난 모델 한계다.
