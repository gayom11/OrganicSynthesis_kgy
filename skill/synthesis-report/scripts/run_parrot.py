#!/usr/bin/env python
"""Parrot 저장소의 inference.py 를 그대로 호출해 경로 단계별 조건 후보를 받는다.

저장소 명령을 바꾸지 않는다.
  python inference.py --config_path configs/config_inference_use_uspto.yaml \
      --input_path <입력.txt> --output_path <출력.csv> --num_workers 1 \
      --inference_batch_size 1 --gpu -1

Windows 에서는 추론과 CSV 저장을 끝낸 뒤 정리 단계에서 프로세스가 비정상 종료(segfault)하는
일이 있다. 그래서 종료 코드만으로 성공을 판단하지 않고 출력 CSV 가 입력 반응을 모두 담고 있는지
확인한다. 확인하지 못하면 실패로 기록하고 숫자를 만들지 않는다.

사용:
  python run_parrot.py --dir results/vortioxetine --repo <Parrot 경로> --python <parrot 환경 python>
"""
import argparse
import csv
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

CONFIG_REL = "configs/config_inference_use_uspto.yaml"
CHECKPOINT_REL = "outputs/Parrot_train_in_USPTO_Condition_enhance"
SLOTS = ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_config_flags(repo):
    """설정 파일에서 온도 예측 여부를 읽는다(모델 선언값)."""
    text = (Path(repo) / CONFIG_REL).read_text(encoding="utf-8")
    use_temp = None
    for line in text.splitlines():
        if "use_temperature" in line:
            use_temp = "true" in line.split(":", 1)[1].strip().lower()
    return {"use_temperature": use_temp}


def same_reaction(a, b):
    """반응물·생성물의 집합이 같으면 같은 반응으로 본다(표기와 순서 차이를 흡수한다)."""
    def parts(rxn):
        left, right = rxn.split(">>")
        return frozenset(left.split(".")), frozenset(right.split("."))
    try:
        la, ra = parts(a)
        lb, rb = parts(b)
    except ValueError:
        return False
    if (la, ra) == (lb, rb):
        return True
    try:                                   # 표기가 다르면 RDKit canonical 로 다시 비교한다
        from rdkit import Chem, RDLogger
        RDLogger.DisableLog("rdApp.*")

        def canon_set(xs):
            out = set()
            for x in xs:
                m = Chem.MolFromSmiles(x)
                out.add(Chem.MolToSmiles(m) if m else x)
            return frozenset(out)
        return (canon_set(la), canon_set(ra)) == (canon_set(lb), canon_set(rb))
    except ImportError:
        return False


def parse_output(csv_path):
    """반응별 후보 목록으로 묶는다. 첫 열은 각 반응의 첫 행에만 채워져 있다."""
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    grouped, cur = {}, None
    for r in rows:
        key = (r.get("rxn_smiles") or "").strip()
        if key:
            cur = key
            grouped[cur] = []
        if cur is not None:
            grouped[cur].append(r)
    return grouped, rows


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--repo", required=True, type=Path, help="Parrot 저장소 경로")
    ap.add_argument("--python", required=True, help="Parrot 전용 환경의 python 실행 파일")
    ap.add_argument("--config", default=CONFIG_REL)
    ap.add_argument("--num-workers", type=int, default=1)
    ap.add_argument("--batch-size", type=int, default=1)
    ap.add_argument("--gpu", type=int, default=-1, help="-1 이면 CPU")
    ap.add_argument("--timeout", type=float, default=3600.0)
    ap.add_argument("--adapter", default=None,
                    help="Windows 대응 어댑터 경로. 주면 inference.py 대신 이것을 실행한다")
    args = ap.parse_args()

    raw = args.dir / "raw"
    logs = args.dir / "logs"
    raw.mkdir(parents=True, exist_ok=True)
    logs.mkdir(parents=True, exist_ok=True)
    run_id = "parrot-%s" % datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    ckpt = args.repo / CHECKPOINT_REL
    status = {"run_id": run_id, "generated_at": now(),
              "repository": "https://github.com/wangxr0526/Parrot",
              "checkpoint": CHECKPOINT_REL, "config": args.config,
              "checkpoint_present": ckpt.exists(),
              "device": "cpu" if args.gpu < 0 else "gpu:%d" % args.gpu}
    status.update(read_config_flags(args.repo))
    status["predicts_temperature"] = bool(status.get("use_temperature"))

    if not ckpt.exists():
        status["status"] = "not_run"
        status["error"] = "체크포인트가 없다: %s" % CHECKPOINT_REL
        (raw / "parrot_status.json").write_text(
            json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("체크포인트가 없어 실행하지 않았다.", file=sys.stderr)
        return 2

    steps = json.loads((raw / "route_reactions.json").read_text(encoding="utf-8"))
    steps.sort(key=lambda s: s["forward_step"])
    rxns = [s["forward_reaction_smiles"] for s in steps]

    # inference.py 는 저장소 폴더에서 실행한다. 결과 폴더 경로에 공백이나 비ASCII 문자가 있으면
    # Parrot 이 입출력 파일을 열지 못하고 출력 없이 끝나므로, 입출력은 저장소 안의 작업 폴더에
    # 만들고 끝난 뒤 결과 폴더로 복사한다.
    stage = args.repo / "test_files" / ("_run_%s" % run_id)
    stage.mkdir(parents=True, exist_ok=True)
    in_txt = stage / "input.txt"
    out_csv = stage / "output.csv"
    in_txt.write_text("\n".join(rxns) + "\n", encoding="utf-8")
    status["staging_directory"] = str(stage)
    status["staging_reason"] = ("inference.py 는 저장소를 작업 폴더로 두고 상대 경로를 쓰도록 "
                                "만들어져 있다. 입출력을 저장소 안 ASCII 경로에 두고 끝난 뒤 "
                                "결과 폴더로 복사한다. 예방 조치이며 모델 동작과는 무관하다.")
    status["windows_issues_found"] = [
        {"증상": "import 중 프로세스가 접근 위반으로 죽고 출력이 없다",
         "원인": "sentencepiece import 시 접근 위반. transformers 가 T5 토크나이저를 "
                 "지연 import 하면서 불린다. bertviz 의 의존성으로 들어와 있었다.",
         "대응": "Parrot 은 BERT 토크나이저만 쓰므로 그 환경에서 sentencepiece 를 제거했다."},
        {"증상": "NameError: name 'caonicalize_rxn_smiles' is not defined",
         "원인": "pandarallel 이 Windows 의 spawn 방식으로 작업자를 만들면 저장소의 전역 "
                 "함수를 찾지 못한다.",
         "대응": "parrot_windows_adapter.py 가 parallel_apply 를 같은 함수의 직렬 apply 로 "
                 "바꾼다. 계산 결과는 같다. 모델·체크포인트·설정은 바꾸지 않았다."},
    ]

    entry = str(Path(args.adapter).resolve()) if args.adapter else "inference.py"
    cmd = [args.python, entry,
           "--config_path", args.config,
           "--input_path", str(in_txt.relative_to(args.repo).as_posix()),
           "--output_path", str(out_csv.relative_to(args.repo).as_posix()),
           "--num_workers", str(args.num_workers),
           "--inference_batch_size", str(args.batch_size),
           "--gpu", str(args.gpu)]
    if args.adapter:
        cmd += ["--repo", str(Path(args.repo).resolve())]
    status["command"] = " ".join(cmd)
    status["working_directory"] = str(args.repo)
    print("실행:", " ".join(cmd), flush=True)

    proc = subprocess.run(cmd, cwd=str(args.repo), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=args.timeout)
    status["returncode"] = proc.returncode
    (logs / ("parrot_stdout_%s.log" % run_id)).write_text(
        (proc.stdout or "") + "\n--- stderr ---\n" + (proc.stderr or ""), encoding="utf-8")
    # 입력 파일도 결과 폴더에 남겨 재현할 수 있게 한다
    shutil.copyfile(in_txt, logs / ("parrot_input_%s.txt" % run_id))

    if not out_csv.exists():
        status["status"] = "failed"
        status["error"] = "출력 CSV가 생기지 않았다. 종료 코드 %s" % proc.returncode
        (raw / "parrot_status.json").write_text(
            json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("실패: 출력 CSV가 없다.", file=sys.stderr)
        return 3

    grouped, rows = parse_output(out_csv)
    # Parrot 은 반응 SMILES 를 정규화하고 반응물 순서를 바꿔 돌려준다. 문자열이 그대로 같지 않으므로
    # 입력 순서대로 짝지은 뒤 반응물·생성물 집합이 같은지로 확인한다.
    out_keys = list(grouped.keys())
    step_map, missing = {}, []
    for i, s in enumerate(steps):
        key = out_keys[i] if i < len(out_keys) else None
        if key is not None and same_reaction(rxns[i], key):
            step_map[s["unique_reaction_id"]] = key
        else:
            missing.append(rxns[i])
    covered = [r for r in rxns if r not in missing]
    (raw / "parrot_step_map.json").write_text(
        json.dumps({"note": "unique_reaction_id -> parrot_raw.csv 의 rxn_smiles 표기",
                    "map": step_map}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    status["step_map"] = step_map
    status["input_reaction_count"] = len(rxns)
    status["output_reaction_count"] = len(grouped)
    status["candidate_row_count"] = len(rows)
    status["reactions_without_output"] = missing
    # 온도 열에 값이 들어 있는 행 수. 설정이 use_temperature: false 면 해석하지 않는다.
    temp_rows = [r for r in rows if (r.get("temperatures") or "").strip()]
    status["rows_with_temperature_value"] = len(temp_rows)
    status["temperature_note"] = (
        "설정의 use_temperature 가 %s 다. 값이 들어 있는 행이 %d개 있으나 설정이 온도를 예측하지 "
        "않는다고 선언했으므로 이 값을 온도 예측으로 쓰지 않고 누락으로 둔다."
        % (status.get("use_temperature"), len(temp_rows)))
    status["component_format"] = (
        "이 체크포인트는 성분을 SMILES 가 아니라 화합물 이름 문자열로 돌려준다. "
        "구조 이미지를 그리려면 이름을 확인된 SMILES 로 옮겨야 한다.")
    status["score_note"] = "scores 는 빔 서치 순위 점수이며 수율이나 확률이 아니다."

    if missing:
        status["status"] = "partial"
        status["error"] = "입력 반응 %d개 중 %d개만 출력에 있다" % (len(rxns), len(covered))
    else:
        status["status"] = "success"
        if proc.returncode != 0:
            status["note_returncode"] = (
                "추론과 CSV 저장은 끝났으나 종료 코드가 %s 다. Windows 정리 단계의 "
                "비정상 종료로 보이며 출력은 입력 반응을 모두 담고 있다." % proc.returncode)

    shutil.copyfile(out_csv, raw / "parrot_raw.csv")
    (raw / "parrot_status.json").write_text(
        json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("반응 %d개 중 %d개에 출력, 후보 행 %d개, 종료 코드 %s, 상태 %s"
          % (len(rxns), len(grouped), len(rows), proc.returncode, status["status"]))
    for s_ in steps:
        key = step_map.get(s_["unique_reaction_id"])
        cands = grouped.get(key, []) if key else []
        if cands:
            top = cands[0]
            print("  %s %d단계 top-1: %s" % (s_["unique_reaction_id"], s_["forward_step"],
                  ", ".join("%s=%s" % (k, top[k]) for k in SLOTS if top.get(k))))
    print("저장:", raw / "parrot_raw.csv")
    return 0 if status["status"] == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
