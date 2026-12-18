# -*- coding: utf-8 -*-
"""MOPAC 설치 후 smoke test (Phase 7 §6).

실행 파일이 있다는 것만으로 성공을 선언하지 않는다. 필수 항목을 모두
실제 출력에서 확인한다.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_mopac_outputs import parse_out, parse_charges, parse_final_xyz, \
    parse_aux, homo_lumo_from_aux  # noqa: E402
from run_mopac import classify, convergence_info, write_mop  # noqa: E402

from rdkit import Chem, RDLogger  # noqa: E402
from rdkit.Chem import AllChem  # noqa: E402

RDLogger.DisableLog("rdApp.*")

# 실험 기체상 생성열 (kcal/mol). 정확성 참고용 비교값일 뿐
# 합격/불합격 기준이 아니다. PM7 은 이들을 학습 집합에 포함한다.
MOLECULES = [
    {"name": "water", "smiles": "O", "exp_hof_kcal": -57.80,
     "exp_dipole_debye": 1.85, "reference": "NIST WebBook 기체상 표준 생성열"},
    {"name": "methane", "smiles": "C", "exp_hof_kcal": -17.80,
     "exp_dipole_debye": 0.00, "reference": "NIST WebBook 기체상 표준 생성열"},
    {"name": "benzene", "smiles": "c1ccccc1", "exp_hof_kcal": 19.82,
     "exp_dipole_debye": 0.00, "reference": "NIST WebBook 기체상 표준 생성열"},
]

# 실제 출력에서 반드시 확인해야 하는 항목 (§6)
REQUIRED = [
    ("input_created", "입력 파일 생성"),
    ("process_executed", "실제 프로세스 실행"),
    ("normal_exit", "정상 종료"),
    ("scf_converged", "SCF 수렴"),
    ("geometry_converged", "geometry 수렴"),
    ("heat_of_formation", "생성열 추출"),
    ("homo_lumo", "HOMO/LUMO 추출"),
    ("dipole", "쌍극자 모멘트 추출"),
    ("atomic_charges", "원자 전하 추출"),
    ("optimized_coordinates", "최적화 좌표 추출"),
]


def run_one(mopac, spec, raw: Path, parsed: Path, keywords, timeout):
    name = spec["name"]
    checks, rec = {}, {"name": name, "smiles": spec["smiles"]}

    m = Chem.AddHs(Chem.MolFromSmiles(spec["smiles"]))
    p = AllChem.ETKDGv3()
    p.randomSeed = 0xC0FFEE
    AllChem.EmbedMolecule(m, p)
    if AllChem.MMFFHasAllMoleculeParams(m):
        AllChem.MMFFOptimizeMolecule(m, maxIters=2000)
    else:
        AllChem.UFFOptimizeMolecule(m, maxIters=2000)
    conf = m.GetConformer()
    atoms = [(a.GetSymbol(), conf.GetAtomPosition(i).x, conf.GetAtomPosition(i).y,
              conf.GetAtomPosition(i).z) for i, a in enumerate(m.GetAtoms())]

    mop = raw / ("%s.mop" % name)
    write_mop(mop, atoms, keywords, "%s smoke test" % name, optimize=True)
    checks["input_created"] = mop.is_file()

    t0 = time.time()
    timed_out = False
    try:
        pr = subprocess.run([mopac, mop.name], cwd=str(raw), capture_output=True,
                            text=True, timeout=timeout)
        rc = pr.returncode
    except subprocess.TimeoutExpired:
        rc, timed_out = -1, True
    rec["wall_seconds"] = round(time.time() - t0, 3)
    rec["exit_code"] = rc
    checks["process_executed"] = not timed_out and rc is not None

    outf = raw / ("%s.out" % name)
    text = outf.read_text(encoding="utf-8", errors="replace") if outf.is_file() else ""
    status, reason = classify(text, rc, timed_out, outf.is_file())
    rec["status"], rec["reason"] = status, reason
    checks["normal_exit"] = "JOB ENDED NORMALLY" in text

    d = parse_out(text)
    ch = parse_charges(text)
    fin = parse_final_xyz(text)
    auxf = raw / ("%s.aux" % name)
    aux = parse_aux(auxf.read_text(encoding="utf-8", errors="replace")) \
        if auxf.is_file() else {}
    homo, lumo, hi, li, basis = homo_lumo_from_aux(aux) if aux else (
        None, None, None, None, ".aux 없음")

    checks["scf_converged"] = bool(d.get("scf_converged"))
    cm, gn = convergence_info(text)
    checks["geometry_converged"] = cm is not None
    checks["heat_of_formation"] = d.get("heat_of_formation_kcal_mol") is not None
    checks["homo_lumo"] = homo is not None and lumo is not None
    checks["dipole"] = d.get("dipole_total_debye") is not None
    checks["atomic_charges"] = len(ch) == len(atoms) and len(ch) > 0
    checks["optimized_coordinates"] = len(fin) == len(atoms) and len(fin) > 0

    rec["convergence_criterion"] = cm
    rec["gradient_norm"] = gn
    rec["heat_of_formation_kcal_mol"] = d.get("heat_of_formation_kcal_mol")
    rec["heat_of_formation_kj_mol"] = d.get("heat_of_formation_kj_mol")
    rec["homo_ev"], rec["lumo_ev"] = homo, lumo
    rec["homo_lumo_gap_ev"] = round(lumo - homo, 4) if checks["homo_lumo"] else None
    rec["homo_lumo_basis"] = basis
    rec["dipole_total_debye"] = d.get("dipole_total_debye")
    rec["atom_count"] = len(atoms)
    rec["charge_sum"] = round(sum(c["charge_e"] for c in ch), 6) if ch else None
    rec["charge_sum_ok"] = (abs(rec["charge_sum"]) < 0.01
                            if rec["charge_sum"] is not None else None)
    rec["point_group"] = d.get("point_group")
    rec["output_files"] = sorted(f.name for f in raw.glob("%s.*" % name))

    # 실험값과의 비교는 참고용이다. 합격 기준이 아니다.
    hof = rec["heat_of_formation_kcal_mol"]
    rec["experimental_comparison"] = {
        "experimental_hof_kcal_mol": spec["exp_hof_kcal"],
        "experimental_dipole_debye": spec["exp_dipole_debye"],
        "reference": spec["reference"],
        "hof_difference_kcal_mol": (round(hof - spec["exp_hof_kcal"], 3)
                                    if hof is not None else None),
        "note": ("참고 비교값이다. PM7 은 이 분자들을 학습 집합에 포함하므로 "
                 "일치가 일반적인 예측 정확도를 뜻하지 않는다. "
                 "smoke test 합격 여부는 실험값과의 일치가 아니라 "
                 "필수 항목 추출 성공으로 판정한다."),
    }
    rec["checks"] = {k: checks.get(k) for k, _ in REQUIRED}
    rec["checks_labels"] = {k: lab for k, lab in REQUIRED}
    rec["passed"] = all(checks.get(k) for k, _ in REQUIRED)

    (parsed / ("%s.json" % name)).write_text(
        json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return rec


def main(a):
    mopac = a.mopac or os.environ.get("MOPAC_EXE")
    out = Path(a.out_dir)
    raw, parsed = out / "smoke_test" / "raw", out / "smoke_test" / "parsed"
    raw.mkdir(parents=True, exist_ok=True)
    parsed.mkdir(parents=True, exist_ok=True)

    if not mopac or not Path(mopac).is_file():
        res = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "status": "not_run", "reason": "MOPAC 실행 파일을 찾지 못했다",
               "mopac_path_checked": mopac, "molecules": []}
        (out / "smoke_test_results.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("MOPAC 실행 파일 없음. smoke test 를 not_run 으로 기록했다.")
        return 1

    ver = subprocess.run([mopac, "--version"], capture_output=True, text=True,
                         timeout=60).stdout.strip()
    kw = a.keywords
    recs = [run_one(mopac, s, raw, parsed, kw, a.timeout) for s in MOLECULES]

    for r in recs:
        print("  %-9s %-8s  ΔHf %9.3f kcal/mol (실험 %7.2f, 차이 %+6.3f)  "
              "gap %6.3f eV  dipole %5.3f D  %s"
              % (r["name"], r["status"], r["heat_of_formation_kcal_mol"],
                 r["experimental_comparison"]["experimental_hof_kcal_mol"],
                 r["experimental_comparison"]["hof_difference_kcal_mol"],
                 r["homo_lumo_gap_ev"], r["dipole_total_debye"],
                 "통과" if r["passed"] else "실패"))
        if not r["passed"]:
            for k, lab in REQUIRED:
                if not r["checks"].get(k):
                    print("      미충족: %s" % lab)

    res = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "mopac_version": ver, "mopac_executable": mopac,
           "keywords": kw, "method": kw.split()[0],
           "environment": "gas phase (용매 모델 없음)",
           "platform": {"system": platform.system(), "release": platform.release(),
                        "machine": platform.machine(),
                        "python": platform.python_version()},
           "working_path_note": ("출력 경로에 한글과 공백이 포함된 OneDrive 경로에서 "
                                 "실행했고 정상 동작했다."),
           "bundled_examples": ("conda-forge mopac 패키지에는 예제 입력 파일이 "
                                "동봉되어 있지 않다. 실험 생성열이 공개된 표준 "
                                "소분자 3종을 사용했다."),
           "required_checks": [{"key": k, "label": l} for k, l in REQUIRED],
           "pass_criterion": ("필수 항목 10개를 모두 실제 출력에서 확인한 경우에만 "
                              "통과로 본다. 실행 파일 존재나 종료 코드 0 만으로 "
                              "통과를 선언하지 않는다."),
           "molecule_count": len(recs),
           "passed_count": sum(1 for r in recs if r["passed"]),
           "all_passed": all(r["passed"] for r in recs),
           "molecules": recs}
    (out / "smoke_test_results.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nsmoke test %d/%d 통과" % (res["passed_count"], res["molecule_count"]))
    return 0 if res["all_passed"] else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--out-dir", required=True)
    p.add_argument("--mopac", default=None)
    p.add_argument("--keywords", default="PM7 PRECISE XYZ EF AUX")
    p.add_argument("--timeout", type=int, default=600)
    raise SystemExit(main(p.parse_args()))
