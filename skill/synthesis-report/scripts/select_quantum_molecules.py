# -*- coding: utf-8 -*-
"""양자화학 계산 대상 분자를 기존 반응 레지스트리에서 고른다 (Phase 7 §7).

자연어 설명으로 구조를 새로 만들지 않는다. registry 의 canonical SMILES 만 쓴다.
같은 분자가 여러 반응에 나오면 한 번만 계산한다.
특정 물질을 하드코딩하지 않는다. 반응 ID 를 인자로 받는다.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem import rdMolDescriptors

RDLogger.DisableLog("rdApp.*")

# 촉매·용매·단순 무기 시약은 단독 전자구조 분석 대상이 아니다 (§7).
SKIP_INCHIKEYS = set()
SKIP_SMALL_ATOMS = 2      # 원자 2개 이하 (예: HBr, HCl) 는 제외


def main(a):
    reg = json.loads(Path(a.reaction_registry).read_text(encoding="utf-8"))
    by = {r["reaction_id"]: r for r in reg["reactions"]}
    missing = [r for r in a.reactions if r not in by]
    if missing:
        raise SystemExit("레지스트리에 없는 반응: %s" % ", ".join(missing))

    seen, mols = {}, []
    def add(smi, rid, role):
        m = Chem.MolFromSmiles(smi)
        if m is None:
            print("  건너뜀(파싱 실패): %s" % smi)
            return
        can = Chem.MolToSmiles(m)
        if Chem.AddHs(m).GetNumAtoms() <= SKIP_SMALL_ATOMS:
            print("  건너뜀(원자 %d개 이하): %s" % (SKIP_SMALL_ATOMS, can))
            return
        if can in seen:
            e = seen[can]
            if rid not in e["reactions"]:
                e["reactions"].append(rid)
            if role not in e["roles"]:
                e["roles"].append(role)
            return
        e = {"molecule_id": "M%02d" % (len(mols) + 1), "smiles": can,
             "inchikey": Chem.MolToInchiKey(m),
             "formula": rdMolDescriptors.CalcMolFormula(m),
             "heavy_atoms": m.GetNumHeavyAtoms(),
             "formal_charge": Chem.GetFormalCharge(m),
             "reactions": [rid], "roles": [role], "tier": 1}
        seen[can] = e
        mols.append(e)

    for rid in a.reactions:
        r = by[rid]
        for s in r["canonical_reactants"]:
            add(s, rid, "reactant")
        add(r["canonical_product"], rid, "product")

    # 이전 단계가 남긴 인계 목록을 Tier 2 로 합친다 (중복은 제거된다).
    added = []
    if a.handoff_list:
        hj = json.loads(Path(a.handoff_list).read_text(encoding="utf-8"))
        for h in hj.get("molecules", []):
            smi = h.get("canonical_smiles") or h.get("smiles")
            m = Chem.MolFromSmiles(smi) if smi else None
            if m is None:
                continue
            can = Chem.MolToSmiles(m)
            if can in seen:
                continue
            e = {"molecule_id": "M%02d" % (len(mols) + 1), "smiles": can,
                 "inchikey": Chem.MolToInchiKey(m),
                 "formula": rdMolDescriptors.CalcMolFormula(m),
                 "heavy_atoms": m.GetNumHeavyAtoms(),
                 "formal_charge": Chem.GetFormalCharge(m),
                 "reactions": [], "roles": [h.get("role", "handoff")], "tier": 2,
                 "handoff_source": a.handoff_list,
                 "handoff_role": h.get("role")}
            seen[can] = e
            mols.append(e)
            added.append(e["molecule_id"])
    if added:
        print("  이전 단계 인계 목록에서 Tier 2 로 추가: %s" % ", ".join(added))

    # 반응식 원자 균형을 맞추는 데 필요한 부산물. 전자구조 비교 대상이 아니라
    # 반응 엔탈피 계산용이므로 tier 3 으로 구분한다 (§15).
    for smi in (a.byproducts or []):
        m = Chem.MolFromSmiles(smi)
        if m is None:
            print("  부산물 파싱 실패: %s" % smi)
            continue
        can = Chem.MolToSmiles(m)
        if can in seen:
            continue
        e = {"molecule_id": "M%02d" % (len(mols) + 1), "smiles": can,
             "inchikey": Chem.MolToInchiKey(m),
             "formula": rdMolDescriptors.CalcMolFormula(m),
             "heavy_atoms": m.GetNumHeavyAtoms(),
             "formal_charge": Chem.GetFormalCharge(m),
             "reactions": [], "roles": ["byproduct"], "tier": 3}
        seen[can] = e
        mols.append(e)
        print("  부산물 추가 (반응 엔탈피 계산용): %s %s" % (e["molecule_id"], can))

    for e in mols:
        e["role"] = "/".join(e["roles"])
        if e["tier"] == 1:
            e["selection_reason"] = (
                "반응 %s 의 %s. 기존 reaction registry 의 canonical SMILES 를 그대로 썼다."
                % (", ".join(e["reactions"]), e["role"]))
        elif e["tier"] == 3:
            e["selection_reason"] = (
                "반응식의 원자 균형을 맞추기 위한 부산물이다. 단독 전자구조 비교 "
                "대상이 아니라 반응 엔탈피 계산에만 쓴다.")
        else:
            e["selection_reason"] = (
                "이전 단계가 Phase 7~9 분석 대상으로 지정해 둔 분자다 (%s). "
                "새로 범위를 넓힌 것이 아니라 기존 인계 목록을 완결한 것이다."
                % e.get("handoff_role", "역할 미기재"))

    out = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "source": a.reaction_registry,
           "selected_reactions": a.reactions,
           "handoff_list": a.handoff_list,
           "tier_counts": {"tier1": sum(1 for m in mols if m["tier"] == 1),
                           "tier2": sum(1 for m in mols if m["tier"] == 2),
                           "tier3": sum(1 for m in mols if m["tier"] == 3)},
           "selection_rule": ("Tier 1 — 지정한 반응의 실제 유기 반응물과 생성물. "
                              "중복 구조는 한 번만 계산한다. 촉매·용매·시약은 "
                              "단독 전자구조 분석 대상이 아니므로 넣지 않는다. "
                              "Tier 2 — 이전 단계가 Phase 7~9 대상으로 이미 지정한 분자. "
                              "Tier 3 — 반응식 균형용 부산물, 엔탈피 계산 전용."),
           "deduplicated": True,
           "molecule_count": len(mols),
           "molecules": mols}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    print("반응 %d개에서 분자 %d종 선정" % (len(a.reactions), len(mols)))
    for e in mols:
        print("  %-4s %-36s %-12s %s" % (e["molecule_id"], e["smiles"],
                                         e["formula"], e["role"]))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--reaction-registry", required=True)
    p.add_argument("--reactions", nargs="+", required=True)
    p.add_argument("--byproducts", nargs="*", default=None,
                   help="반응식 균형용 부산물 SMILES. tier 3 으로 기록한다.")
    p.add_argument("--handoff-list", default=None,
                   help="이전 단계가 남긴 분자 인계 목록 JSON. Tier 2 로 합친다.")
    p.add_argument("--out", required=True)
    raise SystemExit(main(p.parse_args()))
