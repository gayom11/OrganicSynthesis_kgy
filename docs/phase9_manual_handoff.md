# Phase 9 — 사용자 조작이 필요한 항목

## 무엇이 남았나

**보고서용 Discovery Studio 3D 화면 이미지** 하나만 남았다.
구조 검증, 반응 자리 거리, 표면적 등 **계산 결과는 모두 확보했다.**

## 왜 자동으로 못 했나

Discovery Studio 의 `SaveImage` 는 프로그램 화면이 **실제로 그려져 있을 때만**
파일을 만든다. 이 작업은 백그라운드 세션에서 돌아가므로 창을 앞으로
가져올 수 없었다.

```
SetForegroundWindow -> False
SendInput           -> 0
```

스크립트 자체는 클라이언트 안에서 정상 실행됐다. 기록으로 확인된다.

```json
{ "molecule_id": "M03", "atom_count": 43, "site_atoms": [6,7,12,13,14] }
```

그리고 사용자가 창을 띄워 둔 상태에서는 실제로 PNG 가 만들어졌다 (45,875 바이트).
즉 **창만 앞에 있으면 된다.**

## 방법 1 — 스크립트로 한 번에 (권장)

1. Discovery Studio Visualizer 창을 **클릭해서 앞으로 가져온다.**
2. 다른 창(터미널 포함)을 Discovery Studio 위에 올리지 않는다.
3. 아래 명령을 실행한다.

```
python skill/synthesis-report/scripts/run_ds_render.py \
    --pid <Discovery Studio 프로세스 ID> \
    --work-dir "<ASCII 작업 폴더>" \
    --ps-open  "<ds_open.ps1 경로>" \
    --ps-clear "<ds_clear_modals.ps1 경로>"
```

프로세스 ID 는 다음으로 확인한다.

```
powershell -Command "Get-Process DiscoveryStudio2025 | Select-Object Id"
```

4. 실행이 끝나면 작업 폴더의 `out/` 에 PNG 와 기록이 생긴다.
5. PNG 를 `results/vortioxetine_full/structure_visualization/screenshots/` 로 옮긴다.

작업 폴더에는 다음이 이미 준비돼 있다.

| 파일 | 내용 |
|---|---|
| `ds_render.pl` | 클라이언트 안에서 실행할 스크립트 |
| `ds_render_job.json` | 대상 분자와 반응 자리 원자 번호 |
| `in/*.sdf` | MOPAC 최적화 구조 (ASCII 경로) |
| `out/` | 이미지가 저장될 곳 |

> 정확한 작업 폴더 경로는 `results/vortioxetine_full/structure_visualization/
> handoff_manifest.json` 의 `prepared_files.work_dir` 에 있다.

## 방법 2 — 손으로 (스크립트가 안 될 때)

분자 하나에 대해:

1. **File > Open** 으로 `results/vortioxetine_full/structure_visualization/structures/M03.sdf` 를 연다.
2. 분자를 전부 선택한다 (**Edit > Select All**, 또는 Ctrl+A).
3. **View > Display Style** 에서 **Ball and Stick** 을 고른다.
4. 반응 자리 원자에 이름표를 붙이려면 그 원자를 고르고
   **Structure > Monitor** 또는 라벨 기능을 쓴다.
   (반응 자리 원자 번호는 아래 표에 있다.)
5. **File > Save As** 에서 파일 형식을 **PNG** 로 골라 저장한다.

M01, M02, M04, M05, M06, M07 에 대해 같은 절차를 반복한다.

### 반응 자리 원자 번호

원자 번호는 **파일 안의 원자 순번**이며 MOPAC 번호와 같다.

| 분자 | 이름 | 반응 | 반응 자리 원자 |
|---|---|---|---|
| M01 | 1-(2-bromophenyl)piperazine | X004 | C2 |
| M02 | 2,4-dimethylbenzenethiol | X004 | S6 |
| M03 | vortioxetine (free base) | X004 / X009 / X019 | S6, C7, C12, N13, C14 |
| M04 | piperazine | X009 | N3 |
| M05 | (2-bromophenyl)(2,4-dimethylphenyl)sulfane | X009 | C12 |
| M06 | 2-((2,4-dimethylphenyl)thio)aniline | X019 | N13 |
| M07 | bis(2-chloroethyl)amine | X019 | C2 |

## 보고서에 쓸 때

- 이미지가 만들어지면 **Discovery Studio Visualizer 결과**로 쓸 수 있다.
- 이미지를 얻지 못했다면 **그 자리를 비워 두거나 다른 그림으로 대체하되,
  대체 그림은 실제 도구 이름(RDKit 등)을 함께 적는다.**
- 설치했다는 사실이나 파일을 준비했다는 사실을
  "Discovery Studio 분석을 완료했다"로 바꿔 쓰지 않는다.

## 이 항목이 Phase 10 을 막지 않는다

`handoff_manifest.json` 의 `blocks_phase10` 은 `false` 다.
구조 검증과 반응 자리 분석 결과는 모두 확보했으므로 통합은 그대로 진행한다.
