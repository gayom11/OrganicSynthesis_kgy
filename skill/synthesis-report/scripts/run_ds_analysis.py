"""Discovery Studio Visualizer 구조 분석 실행기.

실행 중인 Discovery Studio 클라이언트와 별개로, 설치본에 들어 있는
DiscoveryScript Perl 인터페이스를 헤드리스로 호출한다.

물질에 특화된 값을 담지 않는다. 대상 분자와 반응 자리는 전부
Phase 7 의 결과 파일에서 읽어 온다.

한계: SaveImage 는 Discovery Studio 클라이언트 안에서만 동작한다.
      이미지 생성은 이 실행기가 하지 않는다 (ds_render.pl 참고).
"""

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys


# Discovery Studio 가 쓰는 Perl 은 두 글자 원소나 한글 경로를 다루지 못하므로
# 입력을 ASCII 전용 경로로 옮겨서 넘긴다.
def ascii_safe(path):
    try:
        path.encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


def build_dynaloader_shim(ds_root, work_dir):
    """DiscoveryScript 의 XS 모듈을 Perl 이 찾을 수 있도록 auto/ 트리를 만든다.

    Discovery Studio 는 바인딩 DLL 을 bin/ 에 두는데 Perl 의 DynaLoader 는
    @INC 아래 auto/<모듈>/<모듈>.dll 을 찾는다. 설치본을 고치지 않기 위해
    작업 폴더에 참조용 트리를 따로 만든다.
    """
    shim = os.path.join(work_dir, "perl_shim")
    bin_dir = os.path.join(ds_root, "bin")
    made = []
    for name in ("PerlBinding", "DiscoveryScript", "MdmDiscoveryScript",
                 "DSScript", "AcfDiscoveryScript", "ChartDiscoveryScript"):
        src = os.path.join(bin_dir, name + ".dll")
        if not os.path.isfile(src):
            continue
        dst_dir = os.path.join(shim, "auto", name)
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, name + ".dll")
        if not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(src):
            shutil.copy2(src, dst)
        made.append(name)
    return shim, made


def load_phase7(qc_dir):
    with open(os.path.join(qc_dir, "phase9_input.json"), encoding="utf-8") as fh:
        p9 = json.load(fh)
    with open(os.path.join(qc_dir, "analysis", "reaction_site_summary.json"),
              encoding="utf-8") as fh:
        sites = json.load(fh)
    rows = []
    with open(os.path.join(qc_dir, "analysis", "reaction_site_charge_analysis.csv"),
              encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    return p9, sites, rows


def select_targets(p9, site_rows, priority_reactions):
    """Phase 7 이 반응 자리를 확정한 분자를 대상으로 삼는다."""
    wanted = {}
    for r in site_rows:
        if r["reaction_id"] not in priority_reactions:
            continue
        mid = r["molecule_id"]
        wanted.setdefault(mid, [])
        entry = {
            "atom_id": int(r["mopac_index"]),
            "reaction_id": r["reaction_id"],
            "role": r["role"],
            "element_phase7": r["element"],
            "charge_e": float(r["charge_e"]),
            "homo_contribution_pct": float(r["homo_contribution_pct"]),
            "lumo_contribution_pct": float(r["lumo_contribution_pct"]),
            "ambiguous_mapping": r["ambiguous_mapping"] == "True",
            "conformer_id": r["conformer_id"],
        }
        if entry not in wanted[mid]:
            wanted[mid].append(entry)

    by_id = {m["molecule_id"]: m for m in p9["molecules"]}
    targets = []
    for mid in sorted(wanted):
        meta = by_id.get(mid)
        if meta is None:
            continue
        targets.append({
            "molecule_id": mid,
            "name": meta["name"],
            "canonical_smiles": meta["canonical_smiles"],
            "inchikey": meta["inchikey"],
            "representative_conformer": meta["representative_conformer"],
            "sdf_file": meta["sdf_file"],
            "xyz_file": meta["xyz_file"],
            "atom_count_phase7": meta["atom_count"],
            "connectivity_preserved_phase7": meta["connectivity_preserved"],
            "site_atoms": sorted(wanted[mid], key=lambda e: (e["reaction_id"], e["atom_id"])),
        })
    return targets


def read_sdf(path):
    """SDF 의 원자 순서와 좌표, 결합을 그대로 읽는다 (MOPAC 쪽 기준값)."""
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    counts = lines[3]
    n_atom = int(counts[0:3])
    n_bond = int(counts[3:6])
    atoms, bonds = [], []
    for i in range(n_atom):
        ln = lines[4 + i]
        atoms.append({
            "order": i + 1,
            "x": float(ln[0:10]), "y": float(ln[10:20]), "z": float(ln[20:30]),
            "element": ln[31:34].strip(),
        })
    for i in range(n_bond):
        ln = lines[4 + n_atom + i]
        bonds.append({
            "a": int(ln[0:3]), "b": int(ln[3:6]), "order": int(ln[6:9]),
        })
    return atoms, bonds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ds-root", required=True)
    ap.add_argument("--qc-dir", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--script", required=True, help="ds_analyze.pl 경로")
    ap.add_argument("--reactions", default="X004,X009,X019")
    ap.add_argument("--timeout", type=int, default=1800)
    args = ap.parse_args()

    reactions = [r.strip() for r in args.reactions.split(",") if r.strip()]
    os.makedirs(args.out_dir, exist_ok=True)
    os.makedirs(args.work_dir, exist_ok=True)

    manifest = {
        "tool": "BIOVIA Discovery Studio Visualizer",
        "interface": "DiscoveryScript (Perl)",
        "mode": "headless",
        "ds_root": args.ds_root,
        "priority_reactions": reactions,
        "status": "not_run",
    }

    if not os.path.isdir(args.ds_root):
        manifest["status"] = "not_installed"
        manifest["error"] = "Discovery Studio 설치 폴더를 찾지 못했다: %s" % args.ds_root
        with open(os.path.join(args.out_dir, "run_manifest.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(manifest, fh, ensure_ascii=False, indent=1)
        print("Discovery Studio 가 설치돼 있지 않다. 값을 만들어 내지 않고 종료한다.")
        return 2

    p9, site_summary, site_rows = load_phase7(args.qc_dir)
    targets = select_targets(p9, site_rows, reactions)
    print("대상 분자 %d종: %s" % (len(targets),
                                ", ".join(t["molecule_id"] for t in targets)))

    # 입력 staging (ASCII 경로)
    stage = os.path.join(args.work_dir, "in")
    os.makedirs(stage, exist_ok=True)
    jobs = []
    for t in targets:
        src = os.path.join(args.qc_dir, t["sdf_file"].replace("/", os.sep))
        dst = os.path.join(stage, t["molecule_id"] + ".sdf")
        shutil.copy2(src, dst)
        t["staged_file"] = dst
        t["source_file"] = src
        jobs.append({
            "molecule_id": t["molecule_id"],
            "file": dst.replace("\\", "/"),
            "site_atoms": [{"atom_id": s["atom_id"], "reaction_id": s["reaction_id"]}
                           for s in t["site_atoms"]],
        })

    job_file = os.path.join(args.work_dir, "ds_job.json")
    with open(job_file, "w", encoding="utf-8") as fh:
        json.dump({"molecules": jobs}, fh, ensure_ascii=False, indent=1)

    shim, shim_modules = build_dynaloader_shim(args.ds_root, args.work_dir)
    manifest["dynaloader_shim"] = {
        "path": shim,
        "modules": shim_modules,
        "reason": "Discovery Studio 설치본을 고치지 않고 XS 모듈을 읽게 하려고 "
                  "작업 폴더에 auto/ 트리를 따로 만들었다.",
    }

    perl = os.path.join(args.ds_root, "bin", "perl.exe")
    vendor = os.path.join(args.ds_root, "lib", "vendor_perl", "5.36.3")
    out_json = os.path.join(args.work_dir, "ds_raw.json")
    cmd = [perl, "-I" + shim, "-I" + vendor, os.path.abspath(args.script),
           job_file, out_json]
    env = dict(os.environ)
    env["PATH"] = os.path.join(args.ds_root, "bin") + os.pathsep + env.get("PATH", "")

    manifest["command"] = " ".join('"%s"' % c if " " in c else c for c in cmd)
    print("Discovery Studio 스크립트 실행 중...")
    try:
        proc = subprocess.run(cmd, cwd=os.path.join(args.ds_root, "bin"), env=env,
                              capture_output=True, text=True, errors="replace",
                              timeout=args.timeout)
    except subprocess.TimeoutExpired:
        manifest["status"] = "timeout"
        with open(os.path.join(args.out_dir, "run_manifest.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(manifest, fh, ensure_ascii=False, indent=1)
        print("제한 시간을 넘겼다.")
        return 3

    log_dir = os.path.join(args.out_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)
    with open(os.path.join(log_dir, "ds_analyze_stderr.log"), "w",
              encoding="utf-8") as fh:
        fh.write(proc.stderr or "")
    with open(os.path.join(log_dir, "ds_analyze_stdout.log"), "w",
              encoding="utf-8") as fh:
        fh.write(proc.stdout or "")

    manifest["return_code"] = proc.returncode
    if not os.path.isfile(out_json):
        manifest["status"] = "no_output"
        manifest["error"] = "스크립트가 결과 파일을 만들지 않았다."
        with open(os.path.join(args.out_dir, "run_manifest.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(manifest, fh, ensure_ascii=False, indent=1)
        print("결과 파일이 없다. 값을 만들어 내지 않는다.")
        print((proc.stderr or "")[-1500:])
        return 4

    with open(out_json, encoding="utf-8") as fh:
        raw = json.load(fh)

    raw_dir = os.path.join(args.out_dir, "analysis")
    os.makedirs(raw_dir, exist_ok=True)
    shutil.copy2(out_json, os.path.join(raw_dir, "ds_raw_output.json"))

    manifest["status"] = "success"
    manifest["molecules_requested"] = [t["molecule_id"] for t in targets]
    manifest["molecules_returned"] = sorted(raw.get("molecules", {}))
    manifest["targets"] = targets
    manifest["image_capability"] = {
        "save_image_headless": False,
        "evidence": "SaveImage 호출 시 Discovery Studio 가 "
                    "'only available to scripts run within the client' 경고와 함께 "
                    "모든 형식 인자를 거부했다. 확인한 형식 인자를 "
                    "logs/ 에 남겼다.",
        "consequence": "보고서용 이미지는 클라이언트 안에서 ds_render.pl 로 만들어야 한다.",
    }
    with open(os.path.join(args.out_dir, "run_manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)

    print("Discovery Studio 분석 완료: %d종" % len(raw.get("molecules", {})))
    for mid in sorted(raw.get("molecules", {})):
        r = raw["molecules"][mid]
        print("  %-4s 상태 %-8s 원자 %s 결합 %s 표면적 %s A^2"
              % (mid, r.get("status"), r.get("atom_count"), r.get("bond_count"),
                 (("%.2f" % r["surface_area_a2"]) if isinstance(r.get("surface_area_a2"), float) else "-")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
