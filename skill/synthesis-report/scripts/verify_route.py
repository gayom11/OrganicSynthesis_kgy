#!/usr/bin/env python
"""채택한 경로의 구조와 연결성을 RDKit으로 검증하고 결과를 raw/route_validation.json 에 쓴다.

확인하는 것
  - 모든 SMILES를 RDKit이 읽는가
  - 단계별 생성물이 다음 단계 반응물에 들어 있는가(정방향 연결성)
  - 마지막 단계의 생성물이 목표 분자와 같은가(canonical SMILES 비교)
  - 각 단계의 무거운 원자 수지: 생성물 원자가 반응물 원자 합을 넘지 않는가
  - 단계마다 형식적으로 끊기고 생기는 결합(원소쌍 수준)
  - 반응 유형 이름을 짓지 않는다. 결합 변화만 적고 이름은 사람이 names.json 에 넣는다

사용: python verify_route.py --dir results/vortioxetine
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem import rdMolDescriptors

RDLogger.DisableLog("rdApp.*")


def canon(smiles):
    m = Chem.MolFromSmiles(smiles)
    return (Chem.MolToSmiles(m) if m else None), m


def bond_multiset(mol):
    """분자의 결합을 (원소, 원소, 결합차수) 다중집합으로 센다."""
    c = Counter()
    for b in mol.GetBonds():
        a1 = b.GetBeginAtom().GetSymbol()
        a2 = b.GetEndAtom().GetSymbol()
        pair = tuple(sorted((a1, a2)))
        c[(pair[0], pair[1], b.GetBondTypeAsDouble())] += 1
    return c


def heavy_formula(mol):
    return rdMolDescriptors.CalcMolFormula(mol)


def element_counts(mol):
    return Counter(a.GetSymbol() for a in mol.GetAtoms())


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, type=Path)
    args = ap.parse_args()
    root = args.dir
    raw = root / "raw"

    steps = json.loads((raw / "route_reactions.json").read_text(encoding="utf-8"))
    steps.sort(key=lambda s: s["forward_step"])
    target = json.loads((root / "input.json").read_text(encoding="utf-8"))["smiles"]
    target_canon, target_mol = canon(target)

    report = {"target_smiles": target, "target_canonical_smiles": target_canon,
              "step_count": len(steps), "steps": [], "problems": []}
    if target_mol is None:
        report["problems"].append("목표 SMILES를 읽지 못했다")

    parse_failures = []
    for st in steps:
        rxn = st["forward_reaction_smiles"]
        left, right = rxn.split(">>")
        reactant_smis = left.split(".")
        product_smis = right.split(".")

        rmols, pmols = [], []
        for s in reactant_smis:
            cs, m = canon(s)
            if m is None:
                parse_failures.append(s)
            rmols.append((s, cs, m))
        for s in product_smis:
            cs, m = canon(s)
            if m is None:
                parse_failures.append(s)
            pmols.append((s, cs, m))

        entry = {"forward_step": st["forward_step"],
                 "unique_reaction_id": st["unique_reaction_id"],
                 "reaction_smiles": rxn,
                 "aizynth_template_label": st.get("aizynth_template_label"),
                 "policy_probability": st.get("policy_probability"),
                 "reactants": [{"smiles": s, "canonical": cs,
                                "formula": heavy_formula(m) if m else None,
                                "parsed": m is not None} for s, cs, m in rmols],
                 "products": [{"smiles": s, "canonical": cs,
                               "formula": heavy_formula(m) if m else None,
                               "parsed": m is not None} for s, cs, m in pmols],
                 "all_parsed": all(m is not None for _, _, m in rmols + pmols)}

        if entry["all_parsed"]:
            r_elem = Counter()
            for _, _, m in rmols:
                r_elem += element_counts(m)
            p_elem = Counter()
            for _, _, m in pmols:
                p_elem += element_counts(m)
            # 생성물의 각 원소 수가 반응물 합을 넘으면 원자가 생겨난 것이다
            created = {el: n - r_elem.get(el, 0) for el, n in p_elem.items()
                       if n > r_elem.get(el, 0)}
            entry["heavy_atom_balance"] = {
                "reactant_elements": dict(sorted(r_elem.items())),
                "product_elements": dict(sorted(p_elem.items())),
                "elements_created_in_product": created,
                "atoms_conserved_or_lost": not created,
            }
            if created:
                report["problems"].append(
                    "%d단계: 생성물에 반응물보다 많은 원자가 있다 %s"
                    % (st["forward_step"], created))

            r_bonds = Counter()
            for _, _, m in rmols:
                r_bonds += bond_multiset(m)
            p_bonds = Counter()
            for _, _, m in pmols:
                p_bonds += bond_multiset(m)
            formed = {"-".join(map(str, k)): v for k, v in (p_bonds - r_bonds).items()}
            broken = {"-".join(map(str, k)): v for k, v in (r_bonds - p_bonds).items()}
            entry["formal_bond_changes"] = {"formed": formed, "broken": broken}

        report["steps"].append(entry)

    # 연결성
    canon_products = {}
    for e in report["steps"]:
        canon_products[e["forward_step"]] = {p["canonical"] for p in e["products"]}
    for e in report["steps"][1:]:
        earlier = set()
        for k, v in canon_products.items():
            if k < e["forward_step"]:
                earlier |= v
        incoming = {r["canonical"] for r in e["reactants"]}
        linked = sorted(incoming & earlier)
        e["linked_to_previous_product"] = linked
        if not linked:
            report["problems"].append(
                "%d단계의 반응물이 앞 단계 생성물과 이어지지 않는다" % e["forward_step"])

    if report["steps"]:
        last = report["steps"][-1]["products"][0]["canonical"]
        report["final_product_canonical_smiles"] = last
        report["final_product_matches_target"] = (last == target_canon)
        if not report["final_product_matches_target"]:
            report["problems"].append(
                "마지막 생성물이 목표와 다르다: %s != %s" % (last, target_canon))

    report["unparsed_smiles"] = sorted(set(parse_failures))
    report["all_checks_passed"] = not report["problems"]
    report["not_verified"] = [
        "반응 조건에서의 실제 진행 여부", "위치선택성과 입체선택성", "수율",
        "AiZynthFinder 템플릿 라벨의 화학적 정확성", "재고 기록의 실제 구매 가능성",
    ]

    (raw / "route_validation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("목표: %s" % target_canon)
    for e in report["steps"]:
        print("\n%d단계 %s  정책확률 %s  템플릿라벨 %r"
              % (e["forward_step"], e["unique_reaction_id"],
                 e.get("policy_probability"), e.get("aizynth_template_label")))
        print("   %s" % e["reaction_smiles"])
        print("   반응물: %s" % ", ".join("%s (%s)" % (r["canonical"], r["formula"])
                                         for r in e["reactants"]))
        print("   생성물: %s" % ", ".join("%s (%s)" % (p["canonical"], p["formula"])
                                         for p in e["products"]))
        if "formal_bond_changes" in e:
            print("   생기는 결합: %s" % (e["formal_bond_changes"]["formed"] or "없음"))
            print("   끊기는 결합: %s" % (e["formal_bond_changes"]["broken"] or "없음"))
            print("   원자 보존: %s" % e["heavy_atom_balance"]["atoms_conserved_or_lost"])
        if e.get("linked_to_previous_product") is not None:
            print("   앞 단계 생성물과 연결: %s" % (e["linked_to_previous_product"] or "없음"))
    print("\n최종 생성물이 목표와 일치: %s" % report.get("final_product_matches_target"))
    print("검증 통과: %s" % report["all_checks_passed"])
    for p in report["problems"]:
        print("  문제: %s" % p)
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
