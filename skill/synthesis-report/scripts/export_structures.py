# -*- coding: utf-8 -*-
"""Phase 8(EPI Suite), Phase 9(DSV) 가 재사용할 구조와 식별자를 내보낸다 (§18).

XYZ 에는 결합 차수가 없다. 기존 분자 그래프와 원자 대응을 써서 SDF/MOL 을
만들고, 변환 과정에서 연결성이 깨지지 않았는지 확인한다.
여기서 EPI Suite 나 DSV 분석을 시작하지는 않는다.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, rdDetermineBonds
from rdkit.Geometry import Point3D

RDLogger.DisableLog("rdApp.*")


def read_xyz(p):
    ls = p.read_text(encoding="utf-8").splitlines()
    n = int(ls[0])
    return [(f.split()[0], *map(float, f.split()[1:4])) for f in ls[2:2 + n]]


def build_sdf(smiles, atoms, title):
    """정규 SMILES 의 분자 그래프에 최적화 좌표를 넣어 SDF 를 만든다."""
    m = Chem.AddHs(Chem.MolFromSmiles(smiles))
    if m.GetNumAtoms() != len(atoms):
        return None, "원자 수가 다르다 (그래프 %d, 좌표 %d)" % (
            m.GetNumAtoms(), len(atoms))
    mism = [i for i, (a, at) in enumerate(zip(m.GetAtoms(), atoms))
            if a.GetSymbol() != at[0]]
    if mism:
        return None, "원자 순서가 어긋난다 (처음 어긋난 위치 %d)" % mism[0]
    conf = Chem.Conformer(m.GetNumAtoms())
    for i, (_, x, y, z) in enumerate(atoms):
        conf.SetAtomPosition(i, Point3D(x, y, z))
    m.RemoveAllConformers()
    m.AddConformer(conf, assignId=True)
    m.SetProp("_Name", title)
    return m, None


def connectivity_ok(m, atoms):
    """좌표에서 거리로 판정한 연결성이 그래프 결합과 같은지 본다."""
    graph = {tuple(sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx())))
             for b in m.GetBonds()}
    blk = "%d\n\n" % len(atoms) + "".join(
        "%s %.8f %.8f %.8f\n" % t for t in atoms)
    g = Chem.MolFromXYZBlock(blk)
    if g is None:
        return None, graph, None
    try:
        rdDetermineBonds.DetermineConnectivity(g)
    except Exception:
        return None, graph, None
    dist = {tuple(sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx())))
            for b in g.GetBonds()}
    return graph == dist, graph, dist


def main(a):
    out = Path(a.dir)
    adir, edir = out / "analysis", out / "structures" / "export"
    edir.mkdir(parents=True, exist_ok=True)
    props = json.loads((adir / "quantum_properties.json").read_text(
        encoding="utf-8"))["results"]
    sel = json.loads((adir / "selected_conformers.json").read_text(
        encoding="utf-8"))["selection"]
    reg = json.loads((out / "molecule_registry.json").read_text(
        encoding="utf-8"))["molecules"]
    man = json.loads((out / "calculation_manifest.json").read_text(
        encoding="utf-8"))
    charges = list(csv.DictReader(open(adir / "atomic_charges.csv",
                                       encoding="utf-8-sig")))
    ch_by = defaultdict(list)
    for c in charges:
        ch_by[c["conformer_id"]].append(c)
    by_id = {m["molecule_id"]: m for m in reg}

    exported, p8, p9 = [], [], []
    for mid in sorted(sel):
        m = by_id.get(mid)
        if not m:
            continue
        conf = sel[mid]["representative_conformer"]
        pr = next((x for x in props if x["conformer_id"] == conf), None)
        src = out / "structures" / "optimized" / ("%s_opt.xyz" % conf)
        if not src.is_file():
            exported.append({"molecule_id": mid, "status": "no_optimized_xyz"})
            continue
        atoms = read_xyz(src)
        title = "%s %s (%s, PM7)" % (mid, m.get("name") or "", conf)
        mol, err = build_sdf(m["canonical_smiles"], atoms, title)
        rec = {"molecule_id": mid, "conformer_id": conf,
               "name": m.get("name"), "xyz_file": None, "sdf_file": None,
               "connectivity_preserved": None, "note": None}
        xyzp = edir / ("%s.xyz" % mid)
        xyzp.write_text("%d\n%s\n" % (len(atoms), title)
                        + "".join("%-3s %14.8f %14.8f %14.8f\n" % t
                                  for t in atoms),
                        encoding="utf-8", newline="\n")
        rec["xyz_file"] = xyzp.name
        if mol is None:
            rec["note"] = "SDF 를 만들지 못했다: %s" % err
        else:
            ok, graph, dist = connectivity_ok(mol, atoms)
            rec["connectivity_preserved"] = ok
            rec["graph_bond_count"] = len(graph)
            rec["distance_bond_count"] = len(dist) if dist else None
            if ok is False:
                rec["note"] = ("거리 기준 연결성이 분자 그래프와 다르다. "
                               "SDF 는 그래프 결합 차수를 유지한다.")
            sdfp = edir / ("%s.sdf" % mid)
            w = Chem.SDWriter(str(sdfp))
            w.write(mol)
            w.close()
            rec["sdf_file"] = sdfp.name
            rec["bond_orders_from"] = ("기존 분자 그래프(정규 SMILES). "
                                       "XYZ 에는 결합 차수가 없으므로 그래프에서 가져왔다.")
        exported.append(rec)

        is_salt = "." in m["canonical_smiles"]
        p8.append({
            "molecule_id": mid, "name": m.get("name"),
            "canonical_smiles": m["canonical_smiles"],
            "isomeric_smiles": m.get("isomeric_smiles"),
            "inchikey": m["inchikey"], "formula": m["formula"],
            "molecular_weight": m.get("mw"),
            "formal_charge": m.get("formal_charge"),
            "form": "salt" if is_salt else "free base / neutral",
            "form_basis": ("SMILES 에 분리된 성분이 없으므로 염이 아니다."
                           if not is_salt else "SMILES 에 분리된 성분이 있다."),
            "cas_number": None,
            "cas_note": ("이전 단계 결과에 검증된 CAS 번호가 없다. "
                         "추정하지 않고 비워 둔다."),
            "tier": m.get("tier"),
            "selection_reason": m.get("selection_reason"),
            "reactions": m.get("reactions"),
        })
        p9.append({
            "molecule_id": mid, "name": m.get("name"),
            "canonical_smiles": m["canonical_smiles"],
            "inchikey": m["inchikey"],
            "representative_conformer": conf,
            "xyz_file": "structures/export/%s" % rec["xyz_file"],
            "sdf_file": ("structures/export/%s" % rec["sdf_file"]
                         if rec["sdf_file"] else None),
            "atom_count": len(atoms),
            "connectivity_preserved": rec["connectivity_preserved"],
            "atom_index_note": ("파일의 원자 순서는 MOPAC 입력·출력 순서와 같다. "
                                "MOPAC 번호 = 파일 내 순번 = RDKit 인덱스 + 1."),
            "partial_charges": [{"mopac_index": int(c["mopac_index"]),
                                 "element": c["element"],
                                 "charge_e": float(c["charge_e"])}
                                for c in sorted(ch_by.get(conf, []),
                                                key=lambda c: int(c["mopac_index"]))],
            "charge_definition": "MOPAC NET ATOMIC CHARGE (형식 전하가 아니다)",
            "quantum_properties": ({k: pr[k] for k in
                                    ("heat_of_formation_kcal_mol",
                                     "heat_of_formation_kj_mol", "homo_ev",
                                     "lumo_ev", "homo_lumo_gap_ev",
                                     "dipole_total_debye", "point_group")}
                                   if pr else None),
        })

    cond = {"method": man.get("method"), "mopac_version": man.get("mopac_version"),
            "environment": man.get("environment"),
            "optimizer": man.get("optimizer"),
            "keywords_example": (man.get("calculations") or [{}])[0]
                .get("settings", {}).get("keywords"),
            "note": "모든 구조는 같은 방법과 환경에서 계산했다."}

    (out / "phase8_input.json").write_text(json.dumps({
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "target_program": "EPI Suite",
        "purpose": "물리화학·환경 거동 추정 입력용 식별자",
        "status": "prepared_not_run",
        "note": ("Phase 8 분석은 아직 수행하지 않았다. 이 파일은 입력 식별자만 "
                 "담는다. 추정하지 않은 항목은 null 로 둔다."),
        "molecule_count": len(p8), "molecules": p8},
        ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "phase9_input.json").write_text(json.dumps({
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "target_program": "Discovery Studio Visualizer",
        "purpose": "최적화 구조 시각화 입력",
        "status": "prepared_not_run",
        "calculation_conditions": cond,
        "note": ("Phase 9 시각화는 아직 수행하지 않았다. "
                 "XYZ 는 결합 차수를 담지 못하므로 SDF 를 함께 제공한다."),
        "molecule_count": len(p9), "molecules": p9},
        ensure_ascii=False, indent=1), encoding="utf-8")
    (edir / "export_manifest.json").write_text(json.dumps({
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "files": exported,
        "verification": ("각 SDF 는 정규 SMILES 그래프의 결합 차수를 유지하고 "
                         "좌표만 PM7 최적화 결과로 바꿨다. 좌표에서 거리로 판정한 "
                         "연결성과 그래프 결합을 비교해 변환 중 연결성이 깨지지 "
                         "않았는지 확인했다.")},
        ensure_ascii=False, indent=1), encoding="utf-8")

    bad = [e for e in exported if e.get("connectivity_preserved") is False]
    print("내보낸 분자 %d종 (XYZ %d, SDF %d)"
          % (len(exported), sum(1 for e in exported if e.get("xyz_file")),
             sum(1 for e in exported if e.get("sdf_file"))))
    print("연결성 보존 %d/%d"
          % (sum(1 for e in exported if e.get("connectivity_preserved")),
             len(exported)))
    for e in bad:
        print("  연결성 불일치: %s — %s" % (e["molecule_id"], e.get("note")))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True)
    raise SystemExit(main(p.parse_args()))
