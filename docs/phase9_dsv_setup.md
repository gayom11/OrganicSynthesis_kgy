# Phase 9 — Discovery Studio Visualizer 설치와 자동화

## 1. 프로그램

| 항목 | 값 |
|---|---|
| 이름 | BIOVIA Discovery Studio 2025 Client (Visualizer) |
| 버전 | 25.1.0 |
| 공급자 | Dassault Systemes BIOVIA |
| 공식 내려받기 | https://discover.3ds.com/discovery-studio-visualizer-download |
| 설치 경로 | `C:\Program Files\BIOVIA\Discovery Studio 2025\` |
| 빌드 정보 | `buildinfo.txt` = `518165 20241010 2048` |
| 함께 설치됨 | BIOVIA License Pack 2025 (x86, x64) |

## 2. 등록과 설치는 사용자가 수행했다

공식 내려받기 쪽은 **"Register to download" 양식**을 요구한다.
이름과 소속 같은 개인 정보를 적어야 한다.

이 작업에서는 개인 정보를 다루지 않는다는 원칙에 따라, 등록과 설치를
**사용자가 직접 수행했다.** 그 뒤 설치 상태를 다음 방법으로 확인했다.

- 실행 중인 프로세스: `DiscoveryStudio2025.exe`
- 레지스트리의 Uninstall 항목: DisplayName, DisplayVersion, Publisher
- 설치 폴더의 `buildinfo.txt`

유료 기능은 쓰지 않았고, 라이선스를 우회하지 않았다.

## 3. 자동화 경로를 찾은 과정

### 3.1 명령행에는 스크립트 실행 옵션이 없다

`DiscoveryStudio2025.exe` 안의 문자열에서 찾은 명령행 스위치는 다음과 같다.

```
-cachexml  -cas  -cloud  -collectionFile  -config  -de  -demo_install
-diagnostics  -ee  -enableRemoteControl  -filter  -hp  -infinity
-nosplash  -profile  -qc-profile  -re  -regserver  -setCurrentFilter
-showConfigPageFirst
```

**스크립트 파일을 실행하는 옵션은 없다.** `-enableRemoteControl` 은
문서화된 프로토콜을 찾지 못해 쓰지 않았다.

없는 옵션을 만들어 쓰지 않았다.

### 3.2 DiscoveryScript (Perl) 인터페이스

설치본에 Perl 인터프리터와 바인딩 모듈이 들어 있다.

| 경로 | 내용 |
|---|---|
| `bin/perl.exe` | Perl 5.36.3 (MSWin32-x64) |
| `lib/vendor_perl/5.36.3/` | `MdmDiscoveryScript.pm` 등 SWIG 바인딩 |
| `bin/*.dll` | `PerlBinding.dll`, `DiscoveryScript.dll`, `MdmDiscoveryScript.dll` |
| `share/Samples/Scripts/` | 공식 예제 스크립트 |
| `share/Scripting/keywords.txt` | API 이름 목록 (1,566행) |

### 3.3 DynaLoader 문제와 해결

Perl 의 `DynaLoader` 는 XS 모듈을 `@INC/auto/<모듈>/<모듈>.dll` 에서 찾는다.
Discovery Studio 는 그 DLL 을 `bin/` 에 두므로 그대로는 읽히지 않는다.

```
Can't locate loadable object for module PerlBinding in @INC
```

**설치본을 고치지 않기 위해** 작업 폴더에 참조용 `auto/` 트리를 따로 만들었다.

```
<작업폴더>/perl_shim/auto/PerlBinding/PerlBinding.dll
<작업폴더>/perl_shim/auto/DiscoveryScript/DiscoveryScript.dll
<작업폴더>/perl_shim/auto/MdmDiscoveryScript/MdmDiscoveryScript.dll
...
```

실행:

```
cd "C:\Program Files\BIOVIA\Discovery Studio 2025\bin"
perl.exe -I<작업폴더>/perl_shim ^
         -I"C:\Program Files\BIOVIA\Discovery Studio 2025\lib\vendor_perl\5.36.3" ^
         ds_analyze.pl job.json out.json
```

`run_ds_analysis.py` 가 이 트리를 자동으로 만든다.

### 3.4 한글 경로

Discovery Studio 는 한글이 섞인 경로를 읽지 못한다.

```
...\OneDrive - 캿--б\--?-organic_synthesis_kgy\...\M03.sdf does not exist.
```

이 저장소 경로에 한글이 들어 있으므로, 입력 파일을 **ASCII 전용 작업 폴더**로
복사한 뒤 그 경로를 넘긴다. EPI Suite 에서 쓴 방법과 같다.

## 4. 헤드리스에서 되는 것과 안 되는 것

실제로 호출해 확인한 결과다.

| 기능 | 헤드리스 | 비고 |
|---|---|---|
| `DiscoveryScript::Open` | 된다 | SDF, MOL 등 |
| `Atoms` / `Bonds` 전체 속성 | 된다 | 좌표, 원소, 혼성, VdW 반지름, 결합 길이 |
| `Molecule->SurfaceArea` | 된다 | Å² 단위 수치 |
| `CreateSolidSurface(Atoms)` | 된다 | 표면 이름과 부피를 얻는다 |
| `CreateDistanceMonitor` | 된다 | 원자 사이 거리 |
| `DiscoveryScript::Documents` | 된다 | 열린 문서 목록 |
| **`SaveImage`** | **안 된다** | 아래 참고 |

`SaveImage` 를 헤드리스에서 부르면 다음 경고가 나온다.

```
Warning: This function executes Discovery Studio client actions and
is only available to scripts run within the client.
```

형식 인자를 `png PNG Png bmp BMP jpg JPEG tif gif formatPng formatBmp
imagePng imageBmp typePng stylePng pngFormat bitmap` 로 모두 시도했으나
전부 거부됐다. **없는 기능을 쓴 것처럼 기록하지 않았다.**

## 5. 클라이언트 안에서 스크립트 실행하기

Discovery Studio 는 **`.pl` 파일을 File > Open 으로 열면 그 자리에서 실행한다.**
별도의 실행 단추를 누를 필요가 없다.

자동화는 두 가지를 섞어서 했다.

| 대상 | 방법 | 이유 |
|---|---|---|
| 메뉴 (File > Open) | UI Automation | Qt 앱이라 `GetMenu` 가 0 이고 네이티브 메뉴가 없다 |
| 파일 대화상자 | Win32 (`#32770`) | 대화상자는 네이티브 공용 대화상자다 |

주의할 점:

1. **창 제목이 바뀐다.** 문서가 없으면 `DiscoveryStudio2025`,
   문서가 있으면 `Discovery Studio Visualizer` 나 문서 이름이 된다.
   창은 **클래스 이름 `Acf::QMainFrame`** 으로 찾아야 한다.
2. **UIA 의 `Invoke` 는 모달 대화상자에서 멈춘다.** EPI Suite 의
   `SendMessage` 와 같은 문제다. 별도 프로세스로 띄우고 시간 초과를 정상으로 본다.
3. **Qt 메시지 상자는 UIA 자식을 내놓지 않는다.** 단추를 찾을 수 없으므로
   `WindowPattern.Close()` 로 닫는다.
4. **오류 상자가 남으면 메인 창이 비활성이 되어** 이후 메뉴 조작이 전부 막힌다.
   단계마다 남은 상자를 먼저 치운다 (`ds_clear_modals.ps1`).
5. `.ps1` 파일에 한글을 쓰면 PowerShell 5.1 이 ANSI 로 읽어 깨진다.
   보조 스크립트는 전부 ASCII 로만 쓴다.

## 6. SaveImage 가 파일을 만드는 조건

클라이언트 안에서도 **화면이 실제로 그려져 있어야** 파일이 만들어진다.

| 상황 | 결과 |
|---|---|
| 사용자가 창을 앞에 둔 상태 | `SaveImage(path,'png')` 가 45,875 바이트 PNG 생성 |
| 창이 앞에 없는 상태 | 오류 없이 0 바이트 (파일이 만들어지지 않음) |
| 헤드리스 perl | 경고와 함께 모든 형식 거부 |

이 작업 세션은 백그라운드로 돌아가므로 창을 앞으로 가져올 수 없었다.

```
SetForegroundWindow -> False
SendInput           -> 0 (입력이 주입되지 않음)
```

그래서 보고서용 3D 이미지는 사용자 조작 항목으로 남겼다.
절차는 `docs/phase9_manual_handoff.md` 에 있다.

## 7. 쓴 스크립트

| 파일 | 역할 |
|---|---|
| `skill/synthesis-report/scripts/ds_analyze.pl` | 헤드리스 구조·거리·표면 분석 |
| `skill/synthesis-report/scripts/run_ds_analysis.py` | 입력 staging, shim 생성, 실행 |
| `skill/synthesis-report/scripts/analyze_ds_structures.py` | 원본 대조와 반응 자리 정리 |
| `skill/synthesis-report/scripts/ds_render.pl` | 클라이언트 안에서 이미지 저장 |
| `skill/synthesis-report/scripts/run_ds_render.py` | GUI 조작으로 렌더링 반복 실행 |
| `skill/synthesis-report/scripts/win32_gui.py` | Win32 대화상자 처리 (Phase 8 에서 만든 것 재사용) |
