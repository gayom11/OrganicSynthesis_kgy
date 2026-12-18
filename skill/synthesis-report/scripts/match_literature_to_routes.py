"""Phase 5: 문헌 실험 예시와 AI 예측 반응의 구조 일치 수준을 계산한다 (§8).

일치 수준은 이름이 아니라 RDKit canonical SMILES 와 형성 결합으로 판정한다.
판정 규칙은 아래 LEVEL_RULE 에 사전 고정하고, 판정 근거가 되는 사실
(product_identical, shared_reactants, bonds_formed) 을 함께 저장해 제3자가
규칙 적용을 다시 확인할 수 있게 한다.

§22.4  구조가 다른 반응의 수율을 대상 반응에 연결하지 않는다.
"""
import argparse, csv, json, os, time
from rdkit import Chem, RDLogger
RDLogger.DisableLog('rdApp.*')

# 형성된 결합을 판정하는 사전 고정 SMARTS
BOND_PROBES = [
    ("아릴 싸이오에터 C-S", "c-[SX2]-c"),
    ("N-아릴 피페라진 고리", "c-[NX3]1[CH2][CH2][NX3][CH2][CH2]1"),
]

LEVEL_RULE = {
    "A": "생성물이 동일하고, 반응물 집합이 동일하며, 형성 결합이 동일하다.",
    "B": "생성물과 형성 결합은 동일하지만 반응물 집합이 다르다 (기질 극성 반전, "
         "보호기 차이, 추가 성분 등).",
    "C": "동일한 약물 또는 동일 경로를 다루지만 생성물 또는 형성 결합이 달라 "
         "대상 반응과 직접 대응하지 않는다.",
    "D": "구조 또는 실험 정보가 부족하거나 대상 반응과 관련성이 낮다.",
    "U": "원문 미확보로 관계를 판단할 수 없다.",
}

def canon(s):
    m = Chem.MolFromSmiles(s)
    return Chem.MolToSmiles(m) if m else None

def bonds_present(smiles_list):
    """주어진 분자들 중 하나라도 각 결합 모티프를 가지고 있는지."""
    found = set()
    for s in smiles_list:
        m = Chem.MolFromSmiles(s)
        if m is None:
            continue
        for name, sma in BOND_PROBES:
            q = Chem.MolFromSmarts(sma)
            if q is not None and m.HasSubstructMatch(q):
                found.add(name)
    return found

def bonds_formed(reactants, product):
    """생성물에는 있고 어느 반응물에도 없는 결합 모티프 = 이 반응에서 형성된 결합."""
    return sorted(bonds_present([product]) - bonds_present(reactants))

def classify(t_reac, t_prod, l_reac, l_prod):
    pi = (t_prod == l_prod)
    shared = sorted(set(t_reac) & set(l_reac))
    tb = bonds_formed(t_reac, t_prod)
    lb = bonds_formed(l_reac, l_prod)
    same_bonds = (tb == lb)
    if pi and set(t_reac) == set(l_reac) and same_bonds:
        level = "A"
    elif pi and same_bonds:
        level = "B"
    else:
        level = "C"
    return dict(level=level, product_identical=pi, shared_reactants=shared,
                shared_reactant_count=len(shared),
                target_bonds_formed=tb, literature_bonds_formed=lb,
                same_bonds_formed=same_bonds)

def main(a):
    lit = json.load(open(os.path.join(a.lit_dir, "evidence", "literature_evidence.json"),
                        encoding="utf-8"))
    sel = json.load(open(os.path.join(a.route_dir, "selected_routes.json"), encoding="utf-8"))
    routes = {r["route_id"]: r for r in
              json.load(open(os.path.join(a.route_dir, "normalized_routes.json"),
                             encoding="utf-8"))["routes"]}

    ROLE = {"primary_route": "대표", "alternative_route": "대안", "research_route": "연구용"}
    targets = []
    for k, label in ROLE.items():
        v = sel.get(k)
        rid = v["route_id"] if isinstance(v, dict) else v
        for step in routes[rid]["reactions"]:
            smi = step["reaction_smiles"]
            left, right = smi.split(">>")
            targets.append(dict(
                reaction_id=step["reaction_id"], route_id=rid, route_role=label,
                reaction_class=step["reaction_class"],
                depth_from_target=step.get("depth_from_target"),
                reaction_smiles=smi,
                reactants=sorted(canon(x) for x in left.split(".")),
                product=canon(right)))
    # 같은 반응이 여러 경로에 쓰이면 한 번만
    seen, uniq = set(), []
    for t in targets:
        if t["reaction_id"] in seen:
            for u in uniq:
                if u["reaction_id"] == t["reaction_id"]:
                    u["route_role"] += "/" + t["route_role"]; u["route_id"] += "/" + t["route_id"]
            continue
        seen.add(t["reaction_id"]); uniq.append(t)
    targets = uniq

    by_src = {s["evidence_id"]: s for s in lit["sources"]}
    rows = []
    for t in targets:
        for e in lit["examples"]:
            c = classify(t["reactants"], t["product"],
                         sorted(e["reactant_smiles"]), e["product_smiles"])
            rows.append(dict(
                reaction_id=t["reaction_id"], route_id=t["route_id"],
                route_role=t["route_role"], reaction_class=t["reaction_class"],
                example_id=e["example_id"], evidence_id=e["source"],
                doi_or_patent_number=e["doi_or_patent_number"],
                patent_family_identifier=e["patent_family_identifier"],
                locator=e["locator"], structural_match_level=c["level"],
                product_identical=c["product_identical"],
                shared_reactant_count=c["shared_reactant_count"],
                shared_reactants="; ".join(c["shared_reactants"]),
                target_bonds_formed="; ".join(c["target_bonds_formed"]),
                literature_bonds_formed="; ".join(c["literature_bonds_formed"]),
                same_bonds_formed=c["same_bonds_formed"],
                reported_yield=e["reported_yield"],
                yield_definition=e["yield_definition"],
                isolated_form=e["isolated_form"], yield_basis=e.get("yield_basis"),
                evidence_grade=e["evidence_grade"],
                conditions=e["conditions"], source_url=e["source_url"]))

    # 반응별 최선 근거 요약.
    #
    # 중요: experimental_literature_yield 는 Level A 에서만 채운다.
    # Level C 는 "보티옥세틴 관련이지만 대상 반응과 대응하지 않음" 을 뜻하는 포괄
    # 등급이므로, 여기서 수율을 모으면 서로 무관한 반응의 수율이 대상 반응에
    # 붙는다. §12 와 §22.4 가 금지하는 연결이다. B/C 는 참고 자료로만 남긴다.
    ORD = {"A": 0, "B": 1, "C": 2, "D": 3, "U": 4}
    summary = []
    for t in targets:
        mine = [r for r in rows if r["reaction_id"] == t["reaction_id"]]
        best = min((ORD[r["structural_match_level"]] for r in mine), default=4)
        best_level = [k for k, v in ORD.items() if v == best][0]
        at_best = [r for r in mine if r["structural_match_level"] == best_level]

        lvA = [r for r in mine if r["structural_match_level"] == "A"]
        lvB = [r for r in mine if r["structural_match_level"] == "B"]
        # 수율로 채택 가능한 것: Level A + 원문 확인 + 수율 기재 있음
        accept = [r for r in lvA if r["evidence_grade"] == "verbatim"
                  and r["reported_yield"] is not None]
        famA = sorted({r["patent_family_identifier"] for r in lvA
                       if r["patent_family_identifier"]})
        summary.append(dict(
            reaction_id=t["reaction_id"], route_id=t["route_id"], route_role=t["route_role"],
            reaction_class=t["reaction_class"], reaction_smiles=t["reaction_smiles"],
            target_bonds_formed=bonds_formed(t["reactants"], t["product"]),
            best_structural_match_level=best_level,
            level_meaning=LEVEL_RULE[best_level],
            level_a_count=len(lvA), level_b_count=len(lvB),
            level_a_example_ids=[r["example_id"] for r in lvA],
            level_b_example_ids=[r["example_id"] for r in lvB],
            independent_families_level_a=len(famA), families_level_a=famA,
            # 수율은 Level A 에서만
            experimental_literature_yield=[
                dict(example_id=r["example_id"], value_percent=r["reported_yield"],
                     yield_definition=r["yield_definition"],
                     isolated_form=r["isolated_form"], yield_basis=r["yield_basis"],
                     patent=r["doi_or_patent_number"], locator=r["locator"])
                for r in accept] or None,
            experimental_evidence_status=(
                "확보 (Level A 정확 일치 + 원문 확인)" if accept else
                "미확보 (Level A 일치는 있으나 원문 확인된 수율 없음)" if lvA else
                "미확보 (Level A 정확 일치 사례 없음. 아래 참고 자료만 존재)"),
            reference_only_examples=[
                dict(example_id=r["example_id"], level=r["structural_match_level"],
                     patent=r["doi_or_patent_number"], locator=r["locator"],
                     why_not_linked=("생성물은 같으나 반응물 집합이 다름"
                                     if r["structural_match_level"] == "B"
                                     else "생성물 또는 형성 결합이 다름"))
                for r in mine if r["structural_match_level"] in ("B", "C")][:40],
            reference_only_note="이 사례들의 수율은 대상 반응의 실험 수율로 연결하지 않는다 "
                                "(§12, §22.4). 합성 전략 참고용이다.",
            matches_at_best_level=len(at_best),
        ))

    an = os.path.join(a.lit_dir, "analysis"); os.makedirs(an, exist_ok=True)
    cols = list(rows[0].keys())
    with open(os.path.join(an, "literature_match_summary.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)

    doc = dict(generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               level_rule=LEVEL_RULE,
               bond_probes=dict(BOND_PROBES),
               method="구조 일치 수준은 RDKit canonical SMILES 의 집합 비교와 형성 결합 비교로 "
                      "계산한다. 화합물 이름은 판정에 쓰지 않는다 (§8).",
               orthogonality_note="structural_match_level 은 구조 관계이고 evidence_grade 는 "
                      "원문 확인 여부다. 둘은 독립이다. 구조가 정확히 일치해도 원문을 "
                      "확인하지 못했으면 수율을 채택하지 않는다.",
               target_reaction_count=len(targets),
               comparison_count=len(rows),
               per_reaction=summary)
    json.dump(doc, open(os.path.join(an, "reaction_literature_match.json"), "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)

    print("대상 반응 %d종 x 문헌 예시 %d건 = 비교 %d건\n"
          % (len(targets), len(lit["examples"]), len(rows)))
    for s in summary:
        y = s["experimental_literature_yield"]
        print("  %-5s %-7s %-16s 최선 %s | LevelA %d건(패밀리 %d) LevelB %d건 | 실험수율 %s"
              % (s["reaction_id"], s["route_role"], s["reaction_class"][:14],
                 s["best_structural_match_level"], s["level_a_count"],
                 s["independent_families_level_a"], s["level_b_count"],
                 ("%s%%" % [x["value_percent"] for x in y]) if y else "없음"))
    return doc

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lit-dir", default="results/vortioxetine_full/literature_validation")
    ap.add_argument("--route-dir", default="results/vortioxetine_full/route_analysis")
    main(ap.parse_args())
