# -*- coding: utf-8 -*-
"""MOPAC 원본 출력에서 양자화학 결과를 뽑는다 (Phase 7 §10, §11).

출력에 없는 값을 만들지 않는다. 없으면 null 로 둔다.
HOMO/LUMO 는 궤도 점유수로 확인한다. 임의의 두 고유값을 쓰지 않는다.
Heat of formation 과 electronic total energy 를 구분한다.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem import rdDetermineBonds

RDLogger.DisableLog("rdApp.*")

KCAL_TO_KJ = 4.184


def f(x):
    try:
        return float(str(x).replace("D", "E"))
    except (TypeError, ValueError):
        return None


def parse_out(text):
    """.out 파일에서 스칼라 값을 읽는다."""
    d = {}
    m = re.search(r"FINAL HEAT OF FORMATION\s*=\s*([-\d.]+)\s*KCAL/MOL\s*=\s*([-\d.]+)\s*KJ/MOL", text)
    if m:
        d["heat_of_formation_kcal_mol"] = f(m.group(1))
        d["heat_of_formation_kj_mol"] = f(m.group(2))
    m = re.search(r"TOTAL ENERGY\s*=\s*([-\d.]+)\s*EV", text)
    d["electronic_total_energy_ev"] = f(m.group(1)) if m else None
    m = re.search(r"GRADIENT NORM\s*=\s*([\d.]+)", text)
    d["gradient_norm"] = f(m.group(1)) if m else None
    m = re.search(r"IONIZATION POTENTIAL\s*=\s*([\d.]+)\s*EV", text)
    d["ionization_potential_ev"] = f(m.group(1)) if m else None
    m = re.search(r"HOMO LUMO ENERGIES \(EV\)\s*=\s*([-\d.]+)\s+([-\d.]+)", text)
    if m:
        d["homo_ev_from_out"] = f(m.group(1))
        d["lumo_ev_from_out"] = f(m.group(2))
    m = re.search(r"NO\. OF FILLED LEVELS\s*=\s*(\d+)", text)
    d["filled_levels"] = int(m.group(1)) if m else None
    m = re.search(r"POINT GROUP:\s*(\S+)", text)
    d["point_group"] = m.group(1) if m else None
    m = re.search(r"MOLECULAR WEIGHT\s*=\s*([\d.]+)", text)
    d["molecular_weight"] = f(m.group(1)) if m else None
    # 쌍극자: SUM 행의 TOTAL 열
    m = re.search(r"DIPOLE\s+X\s+Y\s+Z\s+TOTAL.*?\n.*?\n.*?\n\s*SUM\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([\d.]+)",
                  text, re.S)
    if m:
        d["dipole_x_debye"] = f(m.group(1))
        d["dipole_y_debye"] = f(m.group(2))
        d["dipole_z_debye"] = f(m.group(3))
        d["dipole_total_debye"] = f(m.group(4))
    d["scf_converged"] = "SCF FIELD WAS ACHIEVED" in text
    d["job_ended_normally"] = "JOB ENDED NORMALLY" in text
    return d


def parse_charges(text):
    """NET ATOMIC CHARGES 표를 읽는다. MOPAC 의 전하 정의를 그대로 쓴다."""
    m = re.search(r"NET ATOMIC CHARGES AND DIPOLE CONTRIBUTIONS\s*\n\s*ATOM NO\.\s+TYPE\s+CHARGE.*?\n((?:\s+\d+\s+\w+\s+[-\d.]+.*\n)+)",
                  text)
    if not m:
        return []
    rows = []
    for ln in m.group(1).strip().splitlines():
        p = ln.split()
        if len(p) >= 3:
            rows.append({"mopac_index": int(p[0]), "element": p[1],
                         "charge_e": f(p[2])})
    return rows


def parse_final_xyz(text):
    """최적화된 Cartesian 좌표를 읽는다. 마지막 블록을 쓴다."""
    blocks = re.findall(
        r"CARTESIAN COORDINATES\s*\n+\s*NO\.\s+ATOM\s+X\s+Y\s+Z\s*\n+((?:\s+\d+\s+\w+\s+[-\d.]+\s+[-\d.]+\s+[-\d.]+\s*\n)+)",
        text)
    if not blocks:
        return []
    rows = []
    for ln in blocks[-1].strip().splitlines():
        p = ln.split()
        if len(p) >= 5:
            rows.append((p[1], f(p[2]), f(p[3]), f(p[4])))
    return rows


def parse_aux(text):
    """.aux 에서 고유값·점유수·궤도계수·AO 정보를 읽는다."""
    d = {}
    def block(name):
        """MOPAC 이 선언한 배열 크기만큼만 읽는다.

        블록 뒤에 '####' 주석 줄이 붙는 경우가 있어, 줄 단위로만 자르면
        주석 토큰까지 값으로 섞여 들어간다. 선언 크기로 정확히 자른다.
        """
        m = re.search(r"\n[ \t]*%s\[(\d+)\][^\n]*=[ \t]*\n((?:[^\n]*\n)+?)(?=[ \t]*[A-Z][A-Z_0-9]*(\[|=)|[ \t]*#)"
                      % name, text)
        if not m:
            m = re.search(r"\n[ \t]*%s\[(\d+)\][^\n]*=[ \t]*\n((?:[^\n]*\n)+)" % name,
                          text)
            if not m:
                return None
        n = int(m.group(1))
        toks = m.group(2).split()
        if len(toks) < n:
            return None                      # 선언보다 적으면 신뢰하지 않는다
        return toks[:n]
    ev = block("EIGENVALUES")
    occ = block("MOLECULAR_ORBITAL_OCCUPANCIES")
    aoi = block("AO_ATOMINDEX")
    sym = block("ATOM_SYMTYPE")
    vec = block("EIGENVECTORS")
    m = re.search(r"SET_OF_MOS=\s*(\d+)\s+(\d+)", text)
    d["mo_range"] = [int(m.group(1)), int(m.group(2))] if m else None
    m = re.search(r"NUM_ELECTRONS=\s*(\d+)", text)
    d["num_electrons"] = int(m.group(1)) if m else None
    d["eigenvalues_ev"] = [f(x) for x in ev] if ev else None
    d["occupancies"] = [f(x) for x in occ] if occ else None
    d["ao_atom_index"] = [int(x) for x in aoi] if aoi else None
    d["ao_symtype"] = sym
    d["eigenvectors"] = [f(x) for x in vec] if vec else None
    return d


def homo_lumo_from_aux(aux):
    """점유수로 HOMO/LUMO 를 확정한다. 임의의 두 궤도를 고르지 않는다."""
    ev, occ = aux.get("eigenvalues_ev"), aux.get("occupancies")
    if not ev or not occ or len(ev) != len(occ):
        return None, None, None, None, "고유값 또는 점유수가 없어 확정하지 못했다"
    occupied = [i for i, o in enumerate(occ) if o and o > 0.01]
    virtual = [i for i, o in enumerate(occ) if not o or o <= 0.01]
    if not occupied or not virtual:
        return None, None, None, None, "출력 범위에 점유/비점유 궤도가 모두 있지 않다"
    hi, li = max(occupied), min(virtual)
    if li != hi + 1:
        return None, None, None, None, "점유 궤도와 비점유 궤도가 이어지지 않는다"
    lo, hi_i = aux.get("mo_range") or [1, len(ev)]
    return (ev[hi], ev[li], hi, li,
            "점유수로 확정했다 (MO %d = HOMO, MO %d = LUMO, 점유수 %.2f / %.2f)"
            % (lo + hi, lo + li, occ[hi], occ[li]))


def atom_contributions(aux, which_index, n_atoms):
    """궤도의 원자별 기여도. 계수 제곱합이다. isosurface 가 아니다."""
    vec, aoi = aux.get("eigenvectors"), aux.get("ao_atom_index")
    ev = aux.get("eigenvalues_ev")
    if not vec or not aoi or not ev:
        return None
    n_ao = len(aoi)
    n_mo = len(ev)
    if len(vec) != n_ao * n_mo:
        return None
    # MOPAC aux 는 MO 를 행 단위로 연속 기록한다
    start = which_index * n_ao
    coeffs = vec[start:start + n_ao]
    contrib = [0.0] * (n_atoms + 1)
    for c, a in zip(coeffs, aoi):
        if 1 <= a <= n_atoms:
            contrib[a] += c * c
    tot = sum(contrib) or 1.0
    return [round(100.0 * x / tot, 3) for x in contrib[1:]]


def validate_geometry(init_xyz: Path, final_atoms, mol_smiles):
    """최적화 전후로 같은 분자인지 확인한다 (§10)."""
    v = {}
    il = init_xyz.read_text(encoding="utf-8").splitlines()
    n0 = int(il[0])
    init = [(l.split()[0], *map(float, l.split()[1:4])) for l in il[2:2 + n0]]
    v["initial_atom_count"] = n0
    v["final_atom_count"] = len(final_atoms)
    v["atom_count_preserved"] = (n0 == len(final_atoms))
    from collections import Counter
    c0, c1 = Counter(a[0] for a in init), Counter(a[0] for a in final_atoms)
    v["initial_composition"] = dict(sorted(c0.items()))
    v["final_composition"] = dict(sorted(c1.items()))
    v["composition_preserved"] = (c0 == c1)
    v["atom_order_preserved"] = all(a[0] == b[0] for a, b in zip(init, final_atoms))

    def connectivity(atoms):
        xyz = "%d\n\n" % len(atoms) + "".join(
            "%s %.8f %.8f %.8f\n" % (s, x, y, z) for s, x, y, z in atoms)
        m = Chem.MolFromXYZBlock(xyz)
        if m is None:
            return None
        try:
            rdDetermineBonds.DetermineConnectivity(m)
        except Exception:
            return None
        return {tuple(sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx())))
                for b in m.GetBonds()}

    b0, b1 = connectivity(init), connectivity(final_atoms)
    if b0 is None or b1 is None:
        v["connectivity_checked"] = False
        v["connectivity_preserved"] = None
        v["connectivity_note"] = "거리 기반 결합 판정을 수행하지 못했다"
    else:
        v["connectivity_checked"] = True
        v["connectivity_preserved"] = (b0 == b1)
        v["bonds_initial"] = len(b0)
        v["bonds_final"] = len(b1)
        v["bonds_broken"] = sorted(map(list, b0 - b1))
        v["bonds_formed"] = sorted(map(list, b1 - b0))
        v["connectivity_note"] = (
            "최적화 전후 결합 연결성이 같다" if b0 == b1 else
            "결합 연결성이 달라졌다. 같은 분자의 최적화 결과로 채택하지 않는다")
    v["same_molecule"] = bool(v["atom_count_preserved"] and v["composition_preserved"]
                              and v.get("connectivity_preserved") is not False)
    v["local_minimum_note"] = ("진동수 계산을 하지 않았으므로 local minimum 임이 "
                               "완전히 검증된 것은 아니다.")
    return v


def main(a):
    out = Path(a.dir)
    rdir = out / "raw_outputs"
    odir = out / "structures" / "optimized"
    odir.mkdir(parents=True, exist_ok=True)
    reg = json.loads((out / "molecule_registry.json").read_text(encoding="utf-8"))
    byid = {m["molecule_id"]: m for m in reg["molecules"]}
    manifest = json.loads((out / "calculation_manifest.json").read_text(encoding="utf-8"))
    ver = manifest.get("mopac_version")

    props, charges, orbs, convs, geoms = [], [], [], [], {}
    for calc in manifest.get("calculations", []):
        cid = calc["conformer_id"]
        mid = calc["molecule_id"]
        outf = rdir / ("%s.out" % cid)
        auxf = rdir / ("%s.aux" % cid)
        if not outf.is_file():
            props.append({"molecule_id": mid, "conformer_id": cid,
                          "status": "parse_failed",
                          "note": ".out 파일이 없다"})
            continue
        text = outf.read_text(encoding="utf-8", errors="replace")
        d = parse_out(text)
        ch = parse_charges(text)
        fin = parse_final_xyz(text)
        aux = parse_aux(auxf.read_text(encoding="utf-8", errors="replace")) \
            if auxf.is_file() else {}

        homo, lumo, hi, li, basis = homo_lumo_from_aux(aux) if aux else (
            None, None, None, None, ".aux 가 없어 궤도 점유수를 확인하지 못했다")
        # .out 의 HOMO/LUMO 행과 교차 확인
        agree = None
        if homo is not None and d.get("homo_ev_from_out") is not None:
            agree = (abs(homo - d["homo_ev_from_out"]) < 0.01
                     and abs(lumo - d["lumo_ev_from_out"]) < 0.01)
        if homo is None:
            homo, lumo = d.get("homo_ev_from_out"), d.get("lumo_ev_from_out")
            basis += " — .out 의 HOMO LUMO ENERGIES 행을 사용했다"
        gap = round(lumo - homo, 4) if (homo is not None and lumo is not None) else None

        n_at = len(fin) or len(ch)
        hc = atom_contributions(aux, hi, n_at) if (aux and hi is not None) else None
        lc = atom_contributions(aux, li, n_at) if (aux and li is not None) else None

        gv = validate_geometry(out / "structures" / "initial" / ("%s.xyz" % cid),
                               fin, byid[mid].get("canonical_smiles")) if fin else {
            "same_molecule": None, "connectivity_note": "최종 좌표를 읽지 못했다"}
        geoms[cid] = gv

        if fin:
            (odir / ("%s_opt.xyz" % cid)).write_text(
                "%d\n%s PM7 optimized (MOPAC %s)\n" % (len(fin), cid, ver)
                + "".join("%-3s %14.8f %14.8f %14.8f\n" % t for t in fin),
                encoding="utf-8", newline="\n")

        rec = {
            "molecule_id": mid, "conformer_id": cid,
            "name": byid[mid].get("name"),
            "canonical_smiles": byid[mid].get("canonical_smiles"),
            "inchikey": byid[mid].get("inchikey"),
            "formula": byid[mid].get("formula"),
            "method": manifest.get("method"), "mopac_version": ver,
            "charge": calc["settings"]["charge"],
            "multiplicity": calc["settings"]["multiplicity"],
            "calculation_environment": manifest.get("environment"),
            "keywords": calc["settings"]["keywords"],
            "convergence_status": calc["status"],
            "convergence_criterion": calc.get("convergence_criterion"),
            "scf_converged": d.get("scf_converged"),
            "geometry_converged": calc.get("geometry_converged"),
            "gradient_norm": d.get("gradient_norm"),
            "heat_of_formation_kcal_mol": d.get("heat_of_formation_kcal_mol"),
            "heat_of_formation_kj_mol": d.get("heat_of_formation_kj_mol"),
            "electronic_total_energy_ev": d.get("electronic_total_energy_ev"),
            "homo_ev": homo, "lumo_ev": lumo, "homo_lumo_gap_ev": gap,
            "homo_lumo_basis": basis,
            "homo_lumo_cross_check_with_out": agree,
            "ionization_potential_ev": d.get("ionization_potential_ev"),
            "filled_levels": d.get("filled_levels"),
            "num_electrons": aux.get("num_electrons"),
            "dipole_total_debye": d.get("dipole_total_debye"),
            "point_group": d.get("point_group"),
            "atom_count": n_at,
            "same_molecule_after_optimization": gv.get("same_molecule"),
            "source_file": "raw_outputs/%s.out" % cid,
            "source_locator": "FINAL HEAT OF FORMATION / HOMO LUMO ENERGIES / "
                              "NET ATOMIC CHARGES / aux EIGENVALUES",
            "verification_status": ("verified" if calc["status"] == "success"
                                    and gv.get("same_molecule") else "needs_review"),
        }
        props.append(rec)
        convs.append({k: rec[k] for k in
                      ("molecule_id", "conformer_id", "convergence_status",
                       "convergence_criterion", "scf_converged",
                       "geometry_converged", "gradient_norm",
                       "same_molecule_after_optimization")})
        for i, c in enumerate(ch):
            charges.append({"molecule_id": mid, "conformer_id": cid,
                            "mopac_index": c["mopac_index"],
                            "rdkit_index": c["mopac_index"] - 1,
                            "element": c["element"], "charge_e": c["charge_e"],
                            "charge_definition": "MOPAC NET ATOMIC CHARGE "
                                                 "(Coulson/Mulliken 계열, 출력 정의 그대로)",
                            "homo_contribution_pct": (hc[i] if hc and i < len(hc)
                                                      else None),
                            "lumo_contribution_pct": (lc[i] if lc and i < len(lc)
                                                      else None)})
        if aux.get("eigenvalues_ev"):
            lo = (aux.get("mo_range") or [1])[0]
            for i, (e, o) in enumerate(zip(aux["eigenvalues_ev"],
                                           aux["occupancies"] or [])):
                orbs.append({"molecule_id": mid, "conformer_id": cid,
                             "mo_index": lo + i, "energy_ev": e, "occupancy": o,
                             "label": ("HOMO" if i == hi else
                                       "LUMO" if i == li else
                                       "occupied" if o > 0.01 else "virtual")})

    def wcsv(path, rows):
        if not rows:
            return
        with open(path, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    adir = out / "analysis"
    adir.mkdir(exist_ok=True)
    wcsv(adir / "quantum_properties.csv", props)
    wcsv(adir / "atomic_charges.csv", charges)
    wcsv(adir / "orbital_energies.csv", orbs)
    wcsv(adir / "convergence_summary.csv", convs)
    (adir / "quantum_properties.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "mopac_version": ver, "method": manifest.get("method"),
         "environment": manifest.get("environment"),
         "unit_note": "1 kcal/mol = 4.184 kJ/mol. 궤도 에너지는 eV, 쌍극자는 Debye, 전하는 e.",
         "homo_lumo_note": ("궤도 점유수로 HOMO/LUMO 를 확정했고 .out 의 "
                            "HOMO LUMO ENERGIES 행과 교차 확인했다."),
         "orbital_contribution_note": ("원자별 기여도는 궤도 계수의 제곱합 비율이다. "
                                       "공간 isosurface 가 아니다."),
         "results": props}, ensure_ascii=False, indent=1), encoding="utf-8")
    (adir / "geometry_validation.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "method": "원자 수, 원소 조성, 원자 순서, 거리 기반 결합 연결성을 최적화 전후로 비교했다.",
         "validations": geoms}, ensure_ascii=False, indent=1), encoding="utf-8")

    ok = sum(1 for p in props if p.get("verification_status") == "verified")
    print("파싱 %d건 / 검증 통과 %d건" % (len(props), ok))
    bad = [p["conformer_id"] for p in props
           if p.get("same_molecule_after_optimization") is False]
    if bad:
        print("  구조가 달라진 계산: %s" % ", ".join(bad))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True)
    raise SystemExit(main(p.parse_args()))
