# -*- coding: utf-8 -*-
"""MOPAC 계산용 초기 3D 구조를 만든다 (Phase 7 §8).

RDKit ETKDG 로 conformer 를 만들고 MMFF94(미지원 시 UFF)로 다듬은 뒤
MOPAC 입력 좌표를 쓴다. random seed 를 고정해 재현 가능하게 한다.

MMFF 에너지는 conformer 선정에만 쓴다. MOPAC heat of formation 과 비교하지 않는다.
특정 물질 구조를 하드코딩하지 않는다. registry 를 입력으로 받는다.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, Descriptors, rdMolDescriptors

RDLogger.DisableLog("rdApp.*")

SEED = 0xC0FFEE


def n_conformers(mol, cap=20):
    """유연성에 따라 초기 conformer 수를 정한다 (§8)."""
    rot = rdMolDescriptors.CalcNumRotatableBonds(mol)
    return max(4, min(cap, 4 + 4 * rot))


def multiplicity(mol):
    """홀전자 수에서 spin multiplicity 를 정한다. 일률 적용하지 않는다."""
    n_rad = sum(a.GetNumRadicalElectrons() for a in mol.GetAtoms())
    return n_rad + 1


def build(smiles, mol_id, outdir, max_keep=3, cap=20):
    rec = {"molecule_id": mol_id, "input_smiles": smiles}
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        rec.update(status="invalid_smiles", error="RDKit 가 SMILES 를 읽지 못했다")
        return rec, []
    try:
        Chem.SanitizeMol(m)
    except Exception as e:
        rec.update(status="sanitize_failed", error=str(e))
        return rec, []

    rec["canonical_smiles"] = Chem.MolToSmiles(m)
    rec["isomeric_smiles"] = Chem.MolToSmiles(m, isomericSmiles=True)
    rec["inchikey"] = Chem.MolToInchiKey(m)
    rec["formula"] = rdMolDescriptors.CalcMolFormula(m)
    rec["mw"] = round(Descriptors.MolWt(m), 4)
    rec["heavy_atoms"] = m.GetNumHeavyAtoms()
    rec["formal_charge"] = Chem.GetFormalCharge(m)
    rec["rotatable_bonds"] = rdMolDescriptors.CalcNumRotatableBonds(m)

    mh = Chem.AddHs(m)
    rec["atom_count"] = mh.GetNumAtoms()
    rec["multiplicity"] = multiplicity(mh)
    rec["multiplicity_basis"] = (
        "홀전자 %d개 -> multiplicity %d"
        % (sum(a.GetNumRadicalElectrons() for a in mh.GetAtoms()), rec["multiplicity"]))
    rec["charge_basis"] = "RDKit formal charge 합 = %d" % rec["formal_charge"]

    nconf = n_conformers(m, cap)
    rec["conformers_requested"] = nconf
    p = AllChem.ETKDGv3()
    p.randomSeed = SEED
    p.pruneRmsThresh = 0.5
    cids = list(AllChem.EmbedMultipleConfs(mh, numConfs=nconf, params=p))
    rec["conformers_embedded"] = len(cids)
    if not cids:
        rec.update(status="embed_failed", error="ETKDG 가 conformer 를 만들지 못했다")
        return rec, []

    # 힘장 최적화. MMFF 가 지원되지 않으면 UFF 로 내려간다.
    ff_used, energies, failed = None, {}, []
    if AllChem.MMFFHasAllMoleculeParams(mh):
        ff_used = "MMFF94"
        res = AllChem.MMFFOptimizeMoleculeConfs(mh, maxIters=2000, numThreads=1)
    else:
        ff_used = "UFF"
        res = AllChem.UFFOptimizeMoleculeConfs(mh, maxIters=2000, numThreads=1)
    for cid, (conv, en) in zip(cids, res):
        if conv != 0:
            failed.append({"conformer": int(cid), "why": "힘장 최적화가 수렴하지 않았다"})
        energies[int(cid)] = float(en)
    rec["force_field"] = ff_used
    rec["mmff_supported"] = AllChem.MMFFHasAllMoleculeParams(mh)
    rec["force_field_not_converged"] = failed
    rec["force_field_note"] = ("이 에너지는 conformer 선정에만 쓴다. "
                               "MOPAC heat of formation 과 비교하지 않는다.")

    # 에너지 순으로 정렬한 뒤 RMSD 로 중복을 걸러 상위 max_keep 개를 남긴다
    order = sorted(energies, key=lambda c: energies[c])
    keep = []
    for cid in order:
        dup = False
        for k in keep:
            try:
                r = AllChem.GetBestRMS(Chem.RemoveHs(mh), Chem.RemoveHs(mh),
                                       prbId=cid, refId=k)
            except Exception:
                r = 9.9
            if r < 0.5:
                dup = True
                break
        if not dup:
            keep.append(cid)
        if len(keep) >= max_keep:
            break
    rec["conformers_kept"] = len(keep)
    rec["selected_conformer_ids"] = [int(c) for c in keep]
    rec["energy_window_kcal"] = (round(energies[keep[-1]] - energies[keep[0]], 4)
                                 if len(keep) > 1 else 0.0)
    rec["global_minimum_claim"] = ("제한된 conformer 탐색 결과다. "
                                   "전역 최저 에너지 구조라고 단정하지 않는다.")

    # 원자 순서는 AddHs 이후의 RDKit 인덱스를 그대로 쓴다. MOPAC 입력도 같은 순서다.
    outdir.mkdir(parents=True, exist_ok=True)
    out = []
    for rank, cid in enumerate(keep, 1):
        conf = mh.GetConformer(cid)
        conf_id = "%s_c%d" % (mol_id, rank)
        lines = []
        for i, a in enumerate(mh.GetAtoms()):
            pos = conf.GetAtomPosition(i)
            lines.append((a.GetSymbol(), pos.x, pos.y, pos.z))
        xyz = outdir / ("%s.xyz" % conf_id)
        xyz.write_text(
            "%d\n%s rank=%d ff=%s E=%.4f\n" % (len(lines), conf_id, rank, ff_used,
                                               energies[cid])
            + "".join("%-3s %14.8f %14.8f %14.8f\n" % l for l in lines),
            encoding="utf-8", newline="\n")
        out.append({"molecule_id": mol_id, "conformer_id": conf_id, "rank": rank,
                    "rdkit_conf_id": int(cid), "force_field": ff_used,
                    "ff_energy": round(energies[cid], 4),
                    "relative_ff_energy": round(energies[cid] - energies[keep[0]], 4),
                    "atom_count": len(lines), "xyz_file": xyz.name,
                    "charge": rec["formal_charge"],
                    "multiplicity": rec["multiplicity"]})
    # 원자 인덱스 대응표 (RDKit 0-based -> MOPAC 1-based)
    rec["atom_index_map"] = [
        {"rdkit_index": i, "mopac_index": i + 1, "element": a.GetSymbol(),
         "is_hydrogen": a.GetSymbol() == "H",
         "heavy_atom_index": (i if i < m.GetNumAtoms() else None)}
        for i, a in enumerate(mh.GetAtoms())]
    rec["atom_order_note"] = ("AddHs 뒤 RDKit 원자 순서를 그대로 쓴다. "
                              "무거운 원자는 입력 SMILES 순서와 같고 수소가 뒤에 붙는다.")
    rec["status"] = "ok"
    return rec, out


def main(a):
    reg = json.loads(Path(a.registry).read_text(encoding="utf-8"))
    mols = reg["molecules"] if isinstance(reg, dict) else reg
    out = Path(a.out_dir)
    sdir = out / "structures" / "initial"
    recs, confs = [], []
    for m in mols:
        r, c = build(m["smiles"], m["molecule_id"], sdir,
                     max_keep=a.max_conformers, cap=a.conformer_cap)
        # 선정 단계의 메타데이터를 레지스트리로 이어서 전달한다
        for k in ("name", "reactions", "role", "tier", "selection_reason",
                  "handoff_source", "handoff_role"):
            if k in m:
                r[k] = m[k]
        recs.append(r)
        confs.extend(c)
        print("  %-5s %-34s %s  원자 %s  conformer %s/%s  %s"
              % (m["molecule_id"], m.get("name", "")[:34], r.get("formula", "-"),
                 r.get("atom_count", "-"), r.get("conformers_kept", 0),
                 r.get("conformers_embedded", 0), r["status"]))

    (out / "molecule_registry.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "random_seed": SEED, "molecules": recs}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    with open(out / "molecule_registry.csv", "w", encoding="utf-8-sig", newline="") as f:
        cols = ["molecule_id", "name", "canonical_smiles", "inchikey", "formula",
                "mw", "atom_count", "heavy_atoms", "formal_charge", "multiplicity",
                "rotatable_bonds", "tier", "reactions", "role",
                "selection_reason", "status"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in recs:
            row = dict(r)
            row["reactions"] = ", ".join(r.get("reactions") or [])
            w.writerow(row)
    with open(out / "conformer_selection.csv", "w", encoding="utf-8-sig",
              newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(confs[0].keys()) if confs else ["none"])
        w.writeheader()
        w.writerows(confs)
    (out / "logs" / "conformer_generation_log.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "random_seed": SEED, "max_conformers_kept": a.max_conformers,
         "conformer_cap": a.conformer_cap,
         "rmsd_dedup_threshold": 0.5,
         "molecules": [{k: v for k, v in r.items() if k != "atom_index_map"}
                       for r in recs]}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n분자 %d종, conformer %d개 생성" % (len(recs), len(confs)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--registry", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--max-conformers", type=int, default=3)
    p.add_argument("--conformer-cap", type=int, default=20)
    raise SystemExit(main(p.parse_args()))
