"""EPI Suite 모듈을 공식 배치 기능으로 실행한다.

EPI Suite 는 CLI 가 없다. 각 모듈은 Functions / BatchMode 메뉴에
"Batch File Input using SMILES Strings" 항목을 공식 제공하며,
이 스크립트는 그 메뉴 항목을 호출하고 뒤따르는 공식 대화상자에
입력 파일 경로를 넣는 일만 한다. 계산은 전적으로 EPI Suite 가 한다.

존재하지 않는 CLI 옵션이나 API 를 만들지 않는다.
설치 또는 실행이 불가능하면 그 사실을 기록하고 상태를 남긴다.

사용 예
-------
python run_episuite.py --episuite-dir <dir> --input-json phase8_input.json \
    --out-dir results/<물질>/physicochemical_properties --modules MPBPWIN KOWWIN WSKOWWIN
"""

import argparse
import glob
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import win32_gui as G  # noqa: E402

# 공식 메뉴 명령 ID. 각 모듈의 메뉴에서 실제로 읽어 확인한 값이다.
SMILES_BATCH_COMMAND = 45

MODULES = {
    "MPBPWIN": {
        "exe": "MPBPNT.exe",
        "window": "Mpbpwin",
        "properties": ["boiling_point", "melting_point", "vapor_pressure"],
        "priority": "required",
        "note": "끓는점, 녹는점, 증기압",
    },
    "KOWWIN": {
        "exe": "kowwinnt.exe",
        "window": "KOWWIN",
        "properties": ["log_kow"],
        "priority": "recommended",
        "note": "옥탄올-물 분배계수 (log Kow)",
    },
    "WSKOWWIN": {
        "exe": "WSKOWNT.exe",
        "window": "Wskowwin",
        "properties": ["water_solubility"],
        "priority": "recommended",
        "note": "물 용해도 (log Kow 기반)",
    },
    "WATERNT": {
        "exe": "WATERNT.exe",
        "window": "WATERNT",
        "properties": ["water_solubility"],
        "priority": "optional",
        "note": "물 용해도 (단편 기여법)",
    },
}

# §10 과 같은 취지의 상태값. 프로그램이 떴다는 사실만으로 성공이 아니다.
STATUS_SUCCESS = "success"
STATUS_PARTIAL = "partial_success"
STATUS_NO_OUTPUT = "no_output"
STATUS_LAUNCH_FAILED = "launch_failed"
STATUS_DIALOG_FAILED = "dialog_failed"
STATUS_TIMEOUT = "timeout"
STATUS_NOT_RUN = "not_run"


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def write_batch_input(molecules, path):
    """StringFormat 규칙대로 쓴다.

    공식 설명: "on each line, the SMILES string comes first and ends with
    the first blank space...name or ID can follow the blank space."
    따라서 식별자에는 공백을 넣지 않는다.
    """
    lines = []
    for m in molecules:
        smiles = m["smiles"]
        if " " in smiles:
            raise ValueError("SMILES 에 공백이 있으면 배치 형식이 깨진다: %r" % smiles)
        lines.append("%s %s" % (smiles, m["molecule_id"]))
    with open(path, "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    return lines


def run_module(name, spec, episuite_dir, input_file, raw_dir, timeout=600):
    """모듈 하나를 공식 배치 메뉴로 실행한다. 결과 기록을 돌려준다."""
    exe = os.path.join(episuite_dir, spec["exe"])
    record = {
        "module": name,
        "executable": spec["exe"],
        "exe_sha256": sha256(exe) if os.path.isfile(exe) else None,
        "properties": spec["properties"],
        "priority": spec["priority"],
        "invocation": "공식 BatchMode 메뉴 (SMILES 배치, 명령 ID %d)" % SMILES_BATCH_COMMAND,
        "status": STATUS_NOT_RUN,
        "window_title": None,
        "batch_options": {},
        "output_files": [],
        "steps": [],
        "error": None,
    }
    if not os.path.isfile(exe):
        record["status"] = STATUS_LAUNCH_FAILED
        record["error"] = "실행 파일이 없다: %s" % exe
        return record

    pre_existing = set(glob.glob(os.path.join(episuite_dir, "*.OUT")))
    for stale in pre_existing:
        os.remove(stale)

    proc = None
    try:
        proc = subprocess.Popen([exe], cwd=episuite_dir)
        main = G.wait_window(proc.pid, classname="MyClass", timeout=60)
        if main is None:
            record["status"] = STATUS_LAUNCH_FAILED
            record["error"] = "메인 창이 뜨지 않았다"
            return record
        record["window_title"] = G.text(main)
        record["steps"].append("메인 창 확인: %s" % record["window_title"])

        G.menu_command(main, SMILES_BATCH_COMMAND)

        # 1) 일부 모듈은 입력 형식을 먼저 묻는다
        fmt = G.wait_window(proc.pid, G.DIALOG_CLASS, "Batch Text Format", timeout=8)
        if fmt is not None:
            btns = G.buttons(fmt)
            if "StringFormat" not in btns:
                record["status"] = STATUS_DIALOG_FAILED
                record["error"] = "StringFormat 선택지를 찾지 못했다: %s" % list(btns)
                return record
            G.click(btns["StringFormat"])
            record["steps"].append("입력 형식: StringFormat")

        # 2) 입력 파일 선택
        pick = G.wait_window(proc.pid, G.DIALOG_CLASS, "Batch File", timeout=25)
        if pick is None:
            record["status"] = STATUS_DIALOG_FAILED
            record["error"] = "입력 파일 대화상자가 뜨지 않았다"
            return record
        ok, how = G.submit_file_dialog(pick, input_file)
        record["steps"].append("입력 파일 지정: %s (%s)" % (ok, how))
        if not ok:
            record["status"] = STATUS_DIALOG_FAILED
            record["error"] = how
            return record

        # 3) 확인
        confirm = G.wait_window(proc.pid, G.DIALOG_CLASS, "BATCH SELECTION", timeout=25)
        if confirm is not None:
            shown = " ".join(G.text(c) for c in G.children(confirm))
            if "Cancelled" in shown:
                record["status"] = STATUS_DIALOG_FAILED
                record["error"] = "배치 선택이 취소됐다"
                return record
            G.answer_yes(confirm)
            record["steps"].append("배치 진행 확인")

        # 4) 옵션 대화상자가 있으면 가능한 출력 항목을 모두 켠다
        opts = G.wait_window(proc.pid, G.DIALOG_CLASS, "Batch Options", timeout=20)
        start_btn = None
        start_parent = None
        if opts is not None:
            by_id = G.buttons_by_id(opts)
            labels = {cid: G.text(h) for cid, h in by_id.items()}
            for cid, handle in sorted(by_id.items()):
                label = labels.get(cid, "")
                # 1 = Start, 2 = Done/Quit. 그 밖은 출력 항목 선택용.
                if cid in (1, 2) or not label:
                    continue
                state = G.set_check(handle, True)
                if state is not None:
                    record["batch_options"][label] = bool(state)
            start_btn = by_id.get(1)
            start_parent = opts
            record["steps"].append("출력 항목 %d개 선택" % len(record["batch_options"]))

        if start_btn is not None:
            G.click_dialog_button(start_parent, start_btn)
            record["steps"].append("Start Batch")

        # 5) 출력 파일이 안정될 때까지 기다린다.
        #    프로그램이 이미 끝났는데 출력이 없으면 기다릴 이유가 없다.
        deadline = time.time() + timeout
        last_size = {}
        stable_since = None
        found = []
        while time.time() < deadline:
            time.sleep(1.0)
            found = sorted(set(glob.glob(os.path.join(episuite_dir, "*.OUT"))) - pre_existing)
            if not found and proc.poll() is not None:
                record["status"] = STATUS_NO_OUTPUT
                record["error"] = ("프로그램이 출력 없이 종료했다 (종료 코드 %s)" % proc.returncode)
                return record
            if found:
                sizes = {f: os.path.getsize(f) for f in found}
                if sizes == last_size and all(v > 0 for v in sizes.values()):
                    stable_since = stable_since or time.time()
                    if time.time() - stable_since >= 3:
                        break
                else:
                    stable_since = None
                last_size = sizes
        if not found:
            record["status"] = STATUS_TIMEOUT if time.time() >= deadline else STATUS_NO_OUTPUT
            record["error"] = "출력 파일이 만들어지지 않았다"
            leftover = [G.text(h) for h in G.windows_of(proc.pid)
                        if G.window_class(h) == G.DIALOG_CLASS]
            if leftover:
                record["error"] += " (남은 대화상자: %s)" % leftover
            return record

        os.makedirs(raw_dir, exist_ok=True)
        for src in found:
            dst = os.path.join(raw_dir, "%s_%s" % (name, os.path.basename(src)))
            shutil.copy2(src, dst)
            record["output_files"].append({
                "name": os.path.basename(dst),
                "relative_path": os.path.relpath(dst, os.path.dirname(raw_dir)).replace("\\", "/"),
                "bytes": os.path.getsize(dst),
                "sha256": sha256(dst),
            })
            os.remove(src)
        record["status"] = STATUS_SUCCESS
        return record

    except Exception as exc:  # noqa: BLE001
        record["status"] = STATUS_LAUNCH_FAILED
        record["error"] = "%s: %s" % (type(exc).__name__, exc)
        return record
    finally:
        if proc is not None:
            G.kill_quietly(proc)


def load_molecules(args):
    """입력 분자 목록을 읽는다. 구조를 지어내지 않는다."""
    if args.input_json:
        data = json.load(open(args.input_json, encoding="utf-8"))
        out = []
        for m in data["molecules"]:
            smiles = m.get("canonical_smiles") or m.get("smiles")
            if not smiles:
                continue
            out.append({
                "molecule_id": m["molecule_id"],
                "smiles": smiles,
                "name": m.get("name"),
                "formula": m.get("formula"),
                "molecular_weight": m.get("molecular_weight"),
                "formal_charge": m.get("formal_charge"),
                "form": m.get("form"),
                "inchikey": m.get("inchikey"),
                "tier": m.get("tier"),
                "reactions": m.get("reactions"),
                "cas_number": m.get("cas_number"),
            })
        return out
    rows = []
    with open(args.smiles_file, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            rows.append({"molecule_id": parts[1] if len(parts) > 1 else "M%03d" % (len(rows) + 1),
                         "smiles": parts[0], "name": None})
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--episuite-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--input-json", help="phase8_input.json 등 분자 목록")
    ap.add_argument("--smiles-file", help="SMILES 와 ID 가 공백으로 구분된 파일")
    ap.add_argument("--modules", nargs="+", default=["MPBPWIN", "KOWWIN", "WSKOWWIN"],
                    choices=sorted(MODULES))
    ap.add_argument("--label", default="run", help="산출물 이름에 붙일 꼬리표")
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()

    if not args.input_json and not args.smiles_file:
        ap.error("--input-json 또는 --smiles-file 중 하나가 필요하다")

    out_dir = args.out_dir
    raw_dir = os.path.join(out_dir, "raw")
    log_dir = os.path.join(out_dir, "logs")
    for d in (out_dir, raw_dir, log_dir):
        os.makedirs(d, exist_ok=True)

    molecules = load_molecules(args)
    batch_input = os.path.join(log_dir, "%s_input.smi" % args.label)
    lines = write_batch_input(molecules, batch_input)

    # EPI Suite 의 파일 대화상자에는 절대 경로를 넣어야 한다.
    # 결과 폴더 경로에 한글이나 공백이 섞여 있어도 안전하도록
    # ASCII 전용 staging 경로를 따로 만들어 그 경로를 대화상자에 넣는다.
    # 기록용 원본은 logs/ 에 그대로 남는다.
    staging_dir = os.path.join(args.episuite_dir, "_batch_input")
    os.makedirs(staging_dir, exist_ok=True)
    staged_input = os.path.abspath(os.path.join(staging_dir, "%s_input.smi" % args.label))
    shutil.copy2(batch_input, staged_input)

    manifest = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "label": args.label,
        "platform": {"system": platform.system(), "release": platform.release(),
                     "machine": platform.machine(), "python": platform.python_version()},
        "episuite_dir": args.episuite_dir,
        "batch_input_file": os.path.relpath(batch_input, out_dir).replace("\\", "/"),
        "batch_input_staged_path": staged_input,
        "batch_input_staged_note": ("EPI Suite 파일 대화상자는 절대 경로만 받는다. "
                                    "한글·공백이 없는 ASCII 경로로 복사해 넣었다. "
                                    "내용은 logs/ 의 원본과 같다."),
        "batch_input_lines": len(lines),
        "input_format": ('StringFormat -- on each line, the SMILES string comes first and '
                         'ends with the first blank space...name or ID can follow the blank space.'),
        "input_format_source": "MPBPWIN 'Select Batch Text Format:' 대화상자 원문",
        "molecules": molecules,
        "modules": [],
        "success_criterion": ("프로그램이 떴다는 사실이나 종료 코드만으로 성공으로 보지 않는다. "
                              "실제 출력 파일이 생성되고 내용이 파싱되어야 성공이다."),
    }

    if not os.path.isdir(args.episuite_dir):
        manifest["installation_status"] = "not_installed"
        manifest["note"] = ("EPI Suite 설치 디렉터리를 찾지 못했다. "
                            "물성 항목을 미계산으로 두고 보고서 생성은 계속한다.")
        json.dump(manifest, open(os.path.join(out_dir, "run_manifest.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("EPI Suite 가 없다. 미계산으로 기록했다.")
        return 2

    manifest["installation_status"] = "available"
    for name in args.modules:
        spec = MODULES[name]
        print("[%s] %s ..." % (name, spec["note"]), flush=True)
        rec = run_module(name, spec, args.episuite_dir, staged_input, raw_dir, args.timeout)
        manifest["modules"].append(rec)
        print("   상태: %s | 출력 %d개%s"
              % (rec["status"], len(rec["output_files"]),
                 "" if not rec["error"] else " | %s" % rec["error"]), flush=True)

    ok = sum(1 for m in manifest["modules"] if m["status"] == STATUS_SUCCESS)
    manifest["summary"] = {
        "modules_run": len(manifest["modules"]),
        "modules_succeeded": ok,
        "required_succeeded": all(m["status"] == STATUS_SUCCESS for m in manifest["modules"]
                                  if m["priority"] == "required"),
    }
    json.dump(manifest, open(os.path.join(out_dir, "run_manifest.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("\n모듈 %d개 중 %d개 성공" % (len(manifest["modules"]), ok))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
