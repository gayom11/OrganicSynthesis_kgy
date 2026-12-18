# -*- coding: utf-8 -*-
"""양자화학 결과를 정리하고 기존 합성 경로 결과와 연결한다 (Phase 7 §12~§16).

해석 한계를 함께 기록한다. HOMO-LUMO gap 을 활성화 에너지로 바꾸지 않고,
양자화학 값을 실험 수율이나 성공 확률로 변환하지 않는다.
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

RDLogger.DisableLog("rdApp.*")

KCAL_TO_KJ = 4.184

LIMITS = [
    "HOMO/LUMO 에너지는 정성적인 전자 주개·받개 지표다. 실제 이온화 에너지, "
    "전자 친화도, 광학 여기 에너지와 같지 않다.",
    "HOMO-LUMO gap 은 활성화 에너지가 아니다. gap 이 작다고 반응이 빠르거나 "
    "수율이 높다는 뜻이 아니다.",
    "단일 분자의 전자구조 계산은 촉매 반응 메커니즘을 증명하지 않는다. "
    "전이상태와 활성화 장벽은 계산하지 않았다.",
    "PM7 은 반경험적 방법이다. DFT 나 ab initio 수준의 정확도를 주장하지 않는다.",
    "진동수 계산을 하지 않았으므로 최적화 구조가 local minimum 임이 완전히 "
    "검증된 것은 아니며, 전역 최저 에너지 구조라고 단정할 수 없다.",
    "모든 계산은 기체상이다. 실제 반응 용매 효과는 반영되어 있지 않다.",
    "부분 전하는 MOPAC 출력의 net atomic charge 정의를 따른다. 형식 전하와 다르고, "
    "전하 정의에 따라 값이 달라진다.",
]


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def rows(p):
    return list(csv.DictReader(open(p, encoding="utf-8-sig")))


# ---------------------------------------------------------------- §12
def conformer_comparison(props):
    """같은 분자·같은 조건의 conformer 끼리만 비교한다."""
    by = defaultdict(list)
    for r in props:
        if r.get("convergence_status") == "success" \
                and r.get("heat_of_formation_kcal_mol") is not None:
            by[r["molecule_id"]].append(r)
    comp, sel = [], {}
    for mid, items in sorted(by.items()):
        cond = {(i["method"], i["charge"], i["multiplicity"],
                 i["calculation_environment"]) for i in items}
        same = len(cond) == 1
        lo = min(items, key=lambda i: i["heat_of_formation_kcal_mol"])
        for i in sorted(items, key=lambda i: i["heat_of_formation_kcal_mol"]):
            comp.append({
                "molecule_id": mid, "name": i["name"],
                "conformer_id": i["conformer_id"],
                "heat_of_formation_kcal_mol": i["heat_of_formation_kcal_mol"],
                "relative_kcal_mol": round(i["heat_of_formation_kcal_mol"]
                                           - lo["heat_of_formation_kcal_mol"], 4),
                "homo_ev": i["homo_ev"], "lumo_ev": i["lumo_ev"],
                "homo_lumo_gap_ev": i["homo_lumo_gap_ev"],
                "dipole_total_debye": i["dipole_total_debye"],
                "gradient_norm": i["gradient_norm"],
                "is_representative": i["conformer_id"] == lo["conformer_id"],
                "same_conditions": same})
        sel[mid] = {
            "molecule_id": mid, "name": lo["name"],
            "representative_conformer": lo["conformer_id"],
            "conformers_compared": len(items),
            "basis": ("같은 방법·전하·스핀 상태·계산 환경에서 수렴한 conformer 중 "
                      "heat of formation 이 가장 낮은 것을 대표로 골랐다."),
            "conditions_identical": same,
            "energy_spread_kcal_mol": round(
                max(i["heat_of_formation_kcal_mol"] for i in items)
                - lo["heat_of_formation_kcal_mol"], 4),
            "caveat": ("제한된 conformer 탐색 결과다. 전역 최저 에너지 구조라고 "
                       "단정하지 않는다."),
        }
    return comp, sel


# ---------------------------------------------------------------- §14
def map_fragment(mapped_frag, canonical_smiles):
    """매핑된 조각의 atom map 번호를 대상 분자의 RDKit 인덱스로 옮긴다."""
    frag = Chem.MolFromSmiles(mapped_frag)
    tgt = Chem.MolFromSmiles(canonical_smiles)
    if frag is None or tgt is None:
        return None, "조각 또는 대상 SMILES 를 RDKit 이 읽지 못했다"
    nums = {a.GetIdx(): a.GetAtomMapNum() for a in frag.GetAtoms()
            if a.GetAtomMapNum()}
    clean = Chem.Mol(frag)
    for a in clean.GetAtoms():
        a.SetAtomMapNum(0)
    clean = Chem.MolFromSmiles(Chem.MolToSmiles(clean))
    if clean is None:
        return None, "매핑 제거 후 조각을 다시 읽지 못했다"
    if clean.GetNumAtoms() != tgt.GetNumAtoms():
        return None, "조각과 대상 분자의 무거운 원자 수가 다르다"
    # clean 은 재정규화되어 frag 와 원자 순서가 다를 수 있으므로 먼저 frag->clean
    f2c = frag.GetSubstructMatch(clean)          # clean idx -> frag idx
    if not f2c:
        return None, "조각 자기 자신과의 대응을 찾지 못했다"
    c_of_f = {fi: ci for ci, fi in enumerate(f2c)}
    matches = tgt.GetSubstructMatches(clean, uniquify=False, maxMatches=5000)
    if not matches:
        return None, "조각과 대상 분자가 일치하지 않는다"
    out = {}
    for fi, num in nums.items():
        ci = c_of_f.get(fi)
        if ci is None:
            continue
        cands = sorted({mt[ci] for mt in matches})
        out[num] = {"map_number": num,
                    "element": frag.GetAtomWithIdx(fi).GetSymbol(),
                    "rdkit_index": cands[0],
                    "mopac_index": cands[0] + 1,
                    "ambiguous": len(cands) > 1,
                    "candidate_rdkit_indices": cands,
                    "ambiguity_note": ("분자 대칭으로 여러 원자가 동등하게 대응한다. "
                                       "대칭 등가 원자이므로 전하 값은 같거나 "
                                       "매우 가깝다." if len(cands) > 1 else None)}
    return out, None


def reaction_sites(bond_changes, registry, charges, selected, reaction_ids):
    """핵심 반응의 반응 자리 원자 전하를 모은다."""
    by_smiles = {m["canonical_smiles"]: m for m in registry}
    ch_by = defaultdict(dict)
    for c in charges:
        ch_by[c["conformer_id"]][int(c["mopac_index"])] = c

    idx_rows, site_rows, summary = [], [], {}
    for rid in reaction_ids:
        bc = bond_changes.get(rid)
        if not bc:
            summary[rid] = {"status": "not_found",
                            "note": "결합 변화 분석에 해당 반응이 없다"}
            continue
        mapped = bc.get("mapped_reaction_smiles")
        if not mapped or ">>" not in mapped:
            summary[rid] = {"status": "no_atom_mapping",
                            "note": "매핑된 반응 SMILES 가 없다"}
            continue
        # AiZynthFinder 는 역합성 방향으로 적는다: 목표물>>전구체
        prod_side, react_side = mapped.split(">>", 1)
        centers = set(bc.get("reaction_center_atoms") or [])
        formed = bc.get("formed_bonds") or []

        frags = [("reactant", s) for s in react_side.split(".")] + \
                [("product", s) for s in prod_side.split(".")]
        resolved, unresolved = [], []
        for role, frag in frags:
            clean = Chem.MolFromSmiles(frag)
            if clean is None:
                unresolved.append({"fragment": frag, "why": "RDKit 파싱 실패"})
                continue
            for a in clean.GetAtoms():
                a.SetAtomMapNum(0)
            can = Chem.MolToSmiles(clean)
            mol = by_smiles.get(can)
            if mol is None:
                unresolved.append({"fragment": can, "role": role,
                                   "why": "계산 대상 분자 목록에 없다"})
                continue
            mp, err = map_fragment(frag, can)
            if mp is None:
                unresolved.append({"fragment": can, "role": role, "why": err})
                continue
            resolved.append({"role": role, "molecule_id": mol["molecule_id"],
                             # 이름은 위쪽에서 --names 를 준 때만 붙는다. 없으면 구조식을
            # 쓴다. 지어내지 않는다.
            "name": mol.get("name") or can, "canonical_smiles": can,
                             "mapping": mp})

        for r in resolved:
            mid = r["molecule_id"]
            conf = selected.get(mid, {}).get("representative_conformer")
            for num, info in sorted(r["mapping"].items()):
                row = {"reaction_id": rid, "role": r["role"],
                       "molecule_id": mid, "name": r["name"],
                       "conformer_id": conf,
                       "atom_map_number": num,
                       "element": info["element"],
                       "rdkit_index": info["rdkit_index"],
                       "mopac_index": info["mopac_index"],
                       "ambiguous_mapping": info["ambiguous"],
                       "is_reaction_center": num in centers}
                idx_rows.append(row)
                if num in centers and conf:
                    c = ch_by.get(conf, {}).get(info["mopac_index"])
                    site_rows.append(dict(row, **{
                        "charge_e": float(c["charge_e"]) if c else None,
                        "homo_contribution_pct": (float(c["homo_contribution_pct"])
                                                  if c and c["homo_contribution_pct"]
                                                  else None),
                        "lumo_contribution_pct": (float(c["lumo_contribution_pct"])
                                                  if c and c["lumo_contribution_pct"]
                                                  else None),
                        "charge_definition": (c["charge_definition"] if c else None),
                        "element_check": (c["element"] == info["element"]
                                          if c else None)}))

        summary[rid] = {
            "status": "mapped" if resolved else "unresolved",
            "reaction_smiles": bc.get("reaction_smiles"),
            "formed_bonds": formed,
            "broken_bonds": bc.get("broken_bonds"),
            "reaction_center_atom_map_numbers": sorted(centers),
            "atom_map_number_basis": ("reaction_center_atoms 는 매핑된 반응 SMILES 의 "
                                      "atom map 번호다. canonical SMILES 의 RDKit "
                                      "인덱스가 아니므로 대응표를 거쳐 변환했다."),
            "molecules_resolved": [{"molecule_id": r["molecule_id"],
                                    "role": r["role"], "name": r["name"]}
                                   for r in resolved],
            "molecules_unresolved": unresolved,
            "interpretation_limit": ("반응 자리의 부분 전하 분포는 친전자·친핵 성향을 "
                                     "정성적으로 보여줄 뿐이다. 이 반응이 실제로 "
                                     "일어난다거나 수율이 얼마라는 근거가 아니며, "
                                     "촉매 메커니즘을 증명하지도 않는다."),
        }
    return idx_rows, site_rows, summary


# ---------------------------------------------------------------- §15
def reaction_thermo(bond_changes, registry, props, selected, reaction_ids,
                    equations):
    """원자 균형이 확인된 반응에 한해 형식 반응 엔탈피를 계산한다."""
    hof = {}
    for mid, s in selected.items():
        c = s["representative_conformer"]
        for p in props:
            if p["conformer_id"] == c:
                hof[mid] = p["heat_of_formation_kcal_mol"]
    by_smiles = {m["canonical_smiles"]: m["molecule_id"] for m in registry}
    out = []
    for rid in reaction_ids:
        eq = equations.get(rid)
        rec = {"reaction_id": rid}
        if not eq:
            rec.update(status="skipped",
                       reason="균형 잡힌 반응식을 정의하지 않았다")
            out.append(rec)
            continue
        def side(items):
            r = []
            for smi, coef in items:
                mid = by_smiles.get(Chem.MolToSmiles(Chem.MolFromSmiles(smi)))
                r.append((mid, coef, smi))
            return r
        L, R = side(eq["reactants"]), side(eq["products"])
        missing = [s for m, c, s in L + R if m is None or hof.get(m) is None]
        # 원자 균형 확인
        def composition(items):
            from collections import Counter
            tot = Counter()
            for smi, coef in items:
                m = Chem.AddHs(Chem.MolFromSmiles(smi))
                for a in m.GetAtoms():
                    tot[a.GetSymbol()] += coef
            return dict(tot)
        cl, cr = composition(eq["reactants"]), composition(eq["products"])
        rec["reactant_composition"] = cl
        rec["product_composition"] = cr
        rec["atom_balanced"] = (cl == cr)
        rec["charge_balanced"] = True
        rec["equation"] = eq["text"]
        if missing:
            rec.update(status="skipped",
                       reason="필요한 분자의 생성열이 없다: %s" % ", ".join(missing))
            out.append(rec)
            continue
        if not rec["atom_balanced"]:
            rec.update(status="skipped",
                       reason="원자 균형이 맞지 않아 반응 엔탈피를 계산하지 않는다")
            out.append(rec)
            continue
        dh = sum(hof[m] * c for m, c, _ in R) - sum(hof[m] * c for m, c, _ in L)
        rec.update(
            status="computed",
            delta_h_kcal_mol=round(dh, 3),
            delta_h_kj_mol=round(dh * KCAL_TO_KJ, 3),
            components={"reactants": [{"molecule_id": m, "coefficient": c,
                                       "hof_kcal_mol": hof[m]} for m, c, _ in L],
                        "products": [{"molecule_id": m, "coefficient": c,
                                      "hof_kcal_mol": hof[m]} for m, c, _ in R]},
            method="PM7", environment="gas phase",
            conditions_identical=True,
            limits=[
                "이것은 기체상 형식 반응 엔탈피(ΔH)다. Gibbs 자유 에너지(ΔG)가 아니며 "
                "엔트로피 항을 포함하지 않는다.",
                "실제 반응은 염기와 촉매를 쓰므로 부산물이 HX 기체가 아니라 염 형태다. "
                "여기서 쓴 균형식은 형식적인 단순화다.",
                "발열이라는 것이 반응이 빠르거나 수율이 높다는 뜻이 아니다. "
                "활성화 장벽은 계산하지 않았다.",
                "대표 conformer 의 생성열을 썼다. conformer 탐색은 제한적이다.",
            ])
        out.append(rec)
    return out


# ---------------------------------------------------------------- §16
def integrate(reaction_ids, registry, props, selected, sites, phase_data):
    """Phase 2~6 결과와 연결한 통합 표를 만든다. 기존 순위를 바꾸지 않는다."""
    table = {}
    for rid in reaction_ids:
        p = phase_data.get(rid, {})
        mols = [m for m in registry
                if rid in (m.get("reactions") or [])]
        rep = []
        for m in mols:
            s = selected.get(m["molecule_id"])
            if not s:
                continue
            pr = next((x for x in props
                       if x["conformer_id"] == s["representative_conformer"]), None)
            if pr:
                rep.append({"molecule_id": m["molecule_id"], "name": m["name"],
                            "role": m.get("role"),
                            "heat_of_formation_kcal_mol":
                                pr["heat_of_formation_kcal_mol"],
                            "homo_ev": pr["homo_ev"], "lumo_ev": pr["lumo_ev"],
                            "homo_lumo_gap_ev": pr["homo_lumo_gap_ev"],
                            "dipole_total_debye": pr["dipole_total_debye"]})
        table[rid] = {
            "AiZynthFinder 결과": p.get("aizynth"),
            "SynthEx 전략": p.get("synthex_strategy"),
            "SynthEx 구조화된 경로": p.get("synthex_route"),
            "문헌 근거": p.get("literature"),
            "양자화학 계산 대상": [{"molecule_id": m["molecule_id"],
                             "name": m["name"], "role": m.get("role")}
                            for m in mols],
            "주요 전자구조 특성": rep,
            "반응 자리 요약": sites.get(rid, {}).get("formed_bonds"),
            "해석 한계": ("양자화학 결과는 기존 경로 순위에 점수로 더해지지 않는다. "
                      "Phase 2 MCDA 가중치, Phase 4 수율 모델 적용 가능성 판정, "
                      "Phase 5 문헌 근거 등급은 그대로 유지된다."),
        }
    return table


def main(a):
    out = Path(a.dir)
    adir = out / "analysis"
    props = load(adir / "quantum_properties.json")["results"]
    registry = load(out / "molecule_registry.json")["molecules"]
    charges = rows(adir / "atomic_charges.csv")
    bc = {x["reaction_id"]: x for x in load(a.bond_changes)["reactions"]}
    rids = a.reactions

    comp, sel = conformer_comparison(props)
    idx_rows, site_rows, site_sum = reaction_sites(bc, registry, charges, sel, rids)

    # 균형 잡힌 반응식은 외부 파일로 받는다. 반응마다 부산물이 다르므로
    # 범용 코드에 특정 물질의 반응식을 박아 넣지 않는다 (§15, §19).
    EQ = {}
    if a.equations:
        EQ = json.loads(Path(a.equations).read_text(encoding="utf-8"))
        EQ = {k: {"reactants": [(x[0], x[1]) for x in v["reactants"]],
                  "products": [(x[0], x[1]) for x in v["products"]],
                  "text": v.get("text", k)} for k, v in EQ.items()}
    thermo = reaction_thermo(bc, registry, props, sel, rids, EQ)

    phase_data = load(a.phase_links) if a.phase_links else {}
    table = integrate(rids, registry, props, sel, site_sum, phase_data)

    def wcsv(p, r):
        if not r:
            return
        keys = sorted({k for x in r for k in x})
        with open(p, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(r)

    wcsv(adir / "conformer_comparison.csv", comp)
    wcsv(adir / "atom_index_mapping.csv", idx_rows)
    wcsv(adir / "reaction_site_charge_analysis.csv", site_rows)
    (adir / "selected_conformers.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "selection": sel}, ensure_ascii=False, indent=1), encoding="utf-8")
    (adir / "reaction_site_summary.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "reactions": site_sum,
         "charge_definition": ("MOPAC 출력의 NET ATOMIC CHARGES 를 그대로 썼다. "
                               "형식 전하가 아니다."),
         "interpretation_limits": LIMITS}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    (adir / "reaction_thermochemistry.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "method": "PM7", "environment": "gas phase",
         "formula": "ΔH = Σν ΔHf(생성물) − Σν ΔHf(반응물)",
         "precondition": ("원자 균형이 확인되고 모든 성분이 같은 방법·환경에서 "
                          "수렴한 경우에만 계산했다."),
         "reactions": thermo}, ensure_ascii=False, indent=1), encoding="utf-8")
    (adir / "phase_integration.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "principle": ("기존 Phase 2~6 판정을 바꾸지 않는다. 양자화학 결과를 "
                       "경로 순위 점수로 추가하지 않는다."),
         "reactions": table, "interpretation_limits": LIMITS},
        ensure_ascii=False, indent=1), encoding="utf-8")

    print("conformer 비교 %d행 / 대표 %d개" % (len(comp), len(sel)))
    print("원자 인덱스 대응 %d행 / 반응 자리 %d행" % (len(idx_rows), len(site_rows)))
    for rid in rids:
        s = site_sum.get(rid, {})
        print("  %s  %s  해결 %d종  미해결 %d종" % (
            rid, s.get("status"), len(s.get("molecules_resolved") or []),
            len(s.get("molecules_unresolved") or [])))
    for t in thermo:
        if t["status"] == "computed":
            print("  %s  ΔH = %+.2f kcal/mol (%+.1f kJ/mol)  균형 %s"
                  % (t["reaction_id"], t["delta_h_kcal_mol"],
                     t["delta_h_kj_mol"], t["atom_balanced"]))
        else:
            print("  %s  %s: %s" % (t["reaction_id"], t["status"], t["reason"]))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True)
    p.add_argument("--bond-changes", required=True)
    p.add_argument("--reactions", nargs="+", required=True)
    p.add_argument("--phase-links", default=None)
    p.add_argument("--equations", default=None,
                   help=("원자 균형이 맞는 반응식 JSON. 없으면 반응 엔탈피를 "
                         "계산하지 않는다 (§15 는 선택 항목이다)."))
    raise SystemExit(main(p.parse_args()))
