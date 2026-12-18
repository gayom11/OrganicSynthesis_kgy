# -*- coding: utf-8 -*-
"""SynthEx 출력을 정규화·검증하고 AiZynthFinder 결과와 비교한다 (Phase 6 §9~§11).

기존 Phase 2 코드를 재사용한다: routelib 의 MoleculeRegistry, route_signature,
route_hash, canonical_reaction_smiles, bond_changes_from_mapped_reaction 과
classify_reactions 의 classify_bond_level.

방향 주의: AiZynthFinder 의 mapped_reaction_smiles 는 역합성(목표물>>전구체)이고
SynthEx 는 정방향(전구체>>목표물)이다. retro 인자를 각각 다르게 준다.

실제로 출력되지 않은 항목을 만들어 내지 않는다 (§9).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import routelib as RL
from classify_reactions import classify_bond_level

from rdkit import Chem, RDLogger
RDLogger.DisableLog("rdApp.*")


# ---------------------------------------------------------------- 정규화
def synthex_to_tree(node, depth=0):
    """SynthEx tree 노드를 AiZynthFinder 형식 노드로 바꾼다.

    SynthEx: {molecule, in_stock, reaction_smiles, mapped_reaction_smiles,
              strategy, kind, ops, children:[...]}
    AiZynth: mol{type, smiles, in_stock, children:[rxn]}
             rxn{type, smiles, metadata, children:[mol...]}
    """
    mol = {"type": "mol", "smiles": node.get("molecule"),
           "in_stock": bool(node.get("in_stock")), "children": []}
    kids = node.get("children") or []
    if node.get("reaction_smiles") and kids:
        rxn = {"type": "reaction",
               "smiles": node.get("reaction_smiles"),
               "metadata": {
                   "mapped_reaction_smiles": node.get("mapped_reaction_smiles"),
                   "strategy": node.get("strategy"),
                   "kind": node.get("kind"),
                   "ops": node.get("ops"),
                   "source": "synthex"},
               "children": [synthex_to_tree(c, depth + 1) for c in kids]}
        mol["children"] = [rxn]
    return mol


def collect_steps(tree, retro):
    """반응 노드를 걷으며 결합 변화와 분류를 계산한다."""
    steps = []
    for n, d, parent in RL.iter_nodes(tree):
        if not RL.is_reaction(n):
            continue
        meta = n.get("metadata") or {}
        step = {"reaction_smiles": n.get("smiles"),
                "mapped_reaction_smiles": meta.get("mapped_reaction_smiles"),
                "depth": d, "kind": meta.get("kind"),
                "strategy": meta.get("strategy"),
                "product": (parent or {}).get("smiles")}
        bc = RL.bond_changes_from_mapped_reaction(
            meta.get("mapped_reaction_smiles"), retro=retro)
        step.update(bc)
        cls, conf, ev = classify_bond_level(step)
        step["reaction_class"] = cls
        step["class_confidence"] = conf
        step["class_evidence"] = ev
        steps.append(step)
    return steps


# ---------------------------------------------------------------- 검증
def validate_tree(tree, target_smiles, registry):
    """§9 의 검증 항목. 판단할 수 없는 것은 null 로 둔다."""
    v = {}
    root = registry.canonical(tree.get("smiles") or "")
    want = registry.canonical(target_smiles)
    v["target_matches"] = (root == want)
    v["root_smiles"] = root

    bad, total = [], 0
    for n, _, _ in RL.iter_nodes(tree):
        if RL.is_mol(n):
            total += 1
            s = n.get("smiles")
            if not s or Chem.MolFromSmiles(s) is None:
                bad.append(s)
    v["molecule_count"] = total
    v["unparsable_smiles"] = bad
    v["all_smiles_parse"] = not bad

    # 연결성: 각 반응의 생성물이 부모 분자와 같은가
    broken = []
    for n, _, parent in RL.iter_nodes(tree):
        if not RL.is_reaction(n):
            continue
        rs = n.get("smiles") or ""
        if ">>" not in rs:
            broken.append({"reaction": rs, "why": "'>>' 가 없다"})
            continue
        prod = registry.canonical(rs.split(">>")[-1])
        par = registry.canonical((parent or {}).get("smiles") or "")
        if prod != par:
            broken.append({"reaction": rs, "why": "생성물이 부모 분자와 다르다",
                           "product": prod, "parent": par})
        kids = [registry.canonical(c.get("smiles") or "")
                for c in RL.children(n) if RL.is_mol(c)]
        left = sorted(registry.canonical(x) for x in rs.split(">>")[0].split(".") if x)
        if sorted(kids) != left:
            broken.append({"reaction": rs, "why": "반응물과 자식 노드가 다르다",
                           "children": sorted(kids), "reactants": left})
    v["graph_consistent"] = not broken
    v["graph_problems"] = broken

    # 순환 / 자기참조
    cycles = []
    def walk(node, seen):
        if RL.is_mol(node):
            s = registry.canonical(node.get("smiles") or "")
            if s in seen:
                cycles.append(s)
                return
            seen = seen | {s}
        for c in RL.children(node):
            walk(c, seen)
    walk(tree, frozenset())
    v["has_cycle"] = bool(cycles)
    v["cycle_molecules"] = sorted(set(cycles))

    leaves = RL.leaf_mol_nodes(tree)
    v["leaf_count"] = len(leaves)
    v["leaves_in_stock"] = sum(1 for n in leaves if n.get("in_stock"))
    v["all_leaves_in_stock"] = all(n.get("in_stock") for n in leaves) if leaves else None
    v["reaction_count"] = len(RL.reaction_nodes(tree))
    v["longest_linear_sequence"] = RL.longest_linear_sequence(tree)

    if not (tree.get("smiles") or "").strip():
        v["status"] = "not_generated"
        v["status_reason"] = "모델이 이 전략에 대한 경로를 생성하지 못했다. 구조가 없다."
    elif v["reaction_count"] == 0:
        v["status"] = "insufficient_data"
        v["status_reason"] = "구조적 반응 단계가 없다. 자연어 설명만으로는 구조 검증을 하지 않는다."
    elif not v["target_matches"]:
        v["status"] = "invalid"
        v["status_reason"] = "뿌리 분자가 입력 표적과 다르다."
    elif not v["all_smiles_parse"] or not v["graph_consistent"] or v["has_cycle"]:
        v["status"] = "partial"
        v["status_reason"] = "구조는 있으나 파싱·연결성·순환 문제가 있다."
    elif v["all_leaves_in_stock"] is False:
        v["status"] = "partial"
        v["status_reason"] = "말단 중 재고에 없는 물질이 있다. 경로가 끝까지 내려가지 않았다."
    else:
        v["status"] = "valid"
        v["status_reason"] = "표적 일치, SMILES 파싱, 그래프 연결성, 말단 재고를 모두 만족한다."
    return v


# ---------------------------------------------------------------- 비교
def main(a):
    out = Path(a.out_dir)
    for d in ("normalized", "analysis"):
        (out / d).mkdir(parents=True, exist_ok=True)
    run = Path(a.run_dir)

    def jload(name, default=None):
        fp = run / name
        if not fp.exists():
            return default
        try:
            return json.loads(fp.read_text(encoding="utf-8"))
        except ValueError:
            return default

    analyses = jload("analyses.json", []) or []
    manifest = jload("manifest.json", {}) or {}

    # 가장 뒤 단계의 산출물을 쓴다. 없으면 앞 단계로 내려간다.
    # 어느 단계 산출물인지 반드시 기록한다. 중간 단계를 최종 결과처럼 쓰지 않는다.
    STAGE_FILES = [("stitched_routes.tree.json", "stitched_routes",
                    "AiZynthFinder 말단 완성까지 마친 최종 산출물"),
                   ("reviewed_routes.tree.json", "reviewed_routes",
                    "Critic/Editor 검토를 마친 산출물"),
                   ("routes.tree.json", "routes",
                    "경로 구성 단계 산출물. Critic/Editor 검토와 말단 완성을 거치지 않았다.")]
    source_name, source_stage, source_note, trees_src = None, None, None, None
    for fname, stage, note in STAGE_FILES:
        v = jload(fname)
        if v:
            source_name, source_stage, source_note, trees_src = fname, stage, note, v
            break
    if trees_src is None:
        raise SystemExit("비교할 경로 산출물이 없다. 추론이 경로 단계까지 가지 못했다.")

    inp = json.loads(Path(a.input_json).read_text(encoding="utf-8"))
    target = inp["target_smiles"]
    reg = RL.MoleculeRegistry()

    # 사용할 트리: stitched 가 있으면 그것이 최종본이다
    # 모델이 남긴 항목별 상태와 실패 사유를 읽어 둔다. 추측하지 않고 그대로 보존한다.
    item_status = []
    for fname in ("reviewed_routes.json", "routes.json"):
        fp = run / fname
        if fp.exists():
            try:
                items = json.loads(fp.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if isinstance(items, list) and len(items) >= len(trees_src):
                item_status = [{"status": (it or {}).get("status"),
                                "failure": (it or {}).get("failure"),
                                "strategy": (it or {}).get("strategy"),
                                "source_file": fname}
                               for it in items]
                break

    norm, valrows = [], []
    for i, node in enumerate(trees_src):
        tree = synthex_to_tree(node)
        v = validate_tree(tree, target, reg)
        steps = collect_steps(tree, retro=False)   # SynthEx 는 정방향 표기
        # 구조가 없는 항목은 서명을 만들지 않는다. 빈 해시를 지어내지 않는다.
        if v["status"] == "not_generated":
            sig, rh = None, None
        else:
            sig = RL.route_signature(tree, reg)
            rh = RL.route_hash(sig) if sig else None
        an = analyses[i] if i < len(analyses) else None
        ist = item_status[i] if i < len(item_status) else None
        norm.append({
            "synthex_route_id": "SX%03d" % (i + 1),
            "strategy_prompt": node.get("strategy_prompt") or (ist or {}).get("strategy"),
            "model_item_status": (ist or {}).get("status"),
            "model_failure": (ist or {}).get("failure"),
            "route_signature": sig, "route_hash": rh,
            "validation": v,
            "steps": [{k: s[k] for k in
                       ("reaction_smiles", "mapped_reaction_smiles", "depth", "kind",
                        "strategy", "reaction_class", "class_confidence",
                        "atom_mapping_status", "formed_bond_types", "broken_bond_types")
                       if k in s} for s in steps],
            "analysis": ({"feasibility_category": an.get("feasibility_category"),
                          "summary": an.get("summary"), "risks": an.get("risks"),
                          "key_steps": an.get("key_steps"), "status": an.get("status")}
                         if an else None),
            "analysis_note": ("SynthEx 의 feasibility_category 는 언어모델의 자체 평가다. "
                              "실험적 타당성이나 검증된 수율이 아니다."),
            "tree": tree})
        valrows.append({
            "synthex_route_id": "SX%03d" % (i + 1),
            "status": v["status"], "status_reason": v["status_reason"],
            "model_item_status": (ist or {}).get("status"),
            "model_failure_message": ((ist or {}).get("failure") or {}).get("message")
                                     if isinstance((ist or {}).get("failure"), dict) else None,
            "target_matches": v["target_matches"],
            "all_smiles_parse": v["all_smiles_parse"],
            "graph_consistent": v["graph_consistent"],
            "has_cycle": v["has_cycle"],
            "reaction_count": v["reaction_count"],
            "longest_linear_sequence": v["longest_linear_sequence"],
            "leaf_count": v["leaf_count"],
            "leaves_in_stock": v["leaves_in_stock"],
            "all_leaves_in_stock": v["all_leaves_in_stock"],
            "route_hash": rh,
            "reaction_classes": "; ".join(sorted({s["reaction_class"] for s in steps})),
            "synthex_feasibility_category": (norm[-1]["analysis"] or {}).get(
                "feasibility_category")})

    # 중복
    seen, dups = {}, []
    for r in norm:
        if not r["route_hash"]:
            continue
        if r["route_hash"] in seen:
            dups.append([seen[r["route_hash"]], r["synthex_route_id"]])
        else:
            seen[r["route_hash"]] = r["synthex_route_id"]
    RL.write_json(out / "normalized" / "synthex_routes.json", {
        "generated_at": RL.utc_now(), "source_file": source_name,
        "source_stage": source_stage, "source_stage_note": source_note,
        "run_status": manifest.get("status"),
        "completed_stages": manifest.get("completed_stages"),
        "target_smiles": target, "target_inchikey": inp["inchikey"],
        "route_count": len(norm), "duplicate_pairs": dups,
        "model": manifest.get("models") or manifest.get("model"),
        "routes": norm})
    RL.write_csv(out / "analysis" / "route_validation.csv", valrows)

    # ---- AiZynthFinder 359개와 비교 ----
    az = json.loads(Path(a.aizynth_routes).read_text(encoding="utf-8"))["routes"]
    az_hash = {}
    az_rxn = {}
    for r in az:
        az_hash.setdefault(r.get("route_hash"), []).append(r["route_id"])
        for s in r.get("reactions", []):
            k = RL.canonical_reaction_smiles(s.get("reaction_smiles") or "")
            if k:
                az_rxn.setdefault(k, set()).add(s.get("reaction_id"))

    cmp_rows, overlap = [], []
    for r in norm:
        exact = az_hash.get(r["route_hash"], []) if r["route_hash"] else []
        rxn_hits, rxn_new = [], []
        for s in r["steps"]:
            k = RL.canonical_reaction_smiles(s.get("reaction_smiles") or "")
            ids = sorted(az_rxn.get(k, []))
            (rxn_hits if ids else rxn_new).append(
                {"reaction_smiles": s.get("reaction_smiles"),
                 "aizynth_reaction_ids": ids,
                 "reaction_class": s.get("reaction_class")})
        n = len(r["steps"])
        if r["validation"]["status"] in ("insufficient_data", "invalid", "not_generated"):
            rel = "비교 불가"
        elif exact:
            rel = "경로 전체 일치"
        elif rxn_hits:
            rel = "일부 반응 일치"
        else:
            rel = "기존 359개에서 찾지 못함"
        cmp_rows.append({
            "synthex_route_id": r["synthex_route_id"],
            "validation_status": r["validation"]["status"],
            "step_count": n,
            "relation_to_aizynthfinder": rel,
            "exact_route_match": "; ".join(exact) or None,
            "matched_reaction_count": len(rxn_hits),
            "unmatched_reaction_count": len(rxn_new),
            "matched_aizynth_reaction_ids": "; ".join(
                sorted({i for h in rxn_hits for i in h["aizynth_reaction_ids"]})) or None,
            "reaction_classes": "; ".join(sorted({s["reaction_class"] for s in r["steps"]})),
            "synthex_feasibility_category": (r["analysis"] or {}).get("feasibility_category")})
        overlap.append({"synthex_route_id": r["synthex_route_id"],
                        "relation": rel, "exact_route_match": exact,
                        "matched": rxn_hits, "not_found_in_aizynth": rxn_new})

    RL.write_csv(out / "analysis" / "cross_model_route_comparison.csv", cmp_rows)
    RL.write_json(out / "analysis" / "route_overlap.json", {
        "generated_at": RL.utc_now(),
        "aizynth_route_count": len(az),
        "aizynth_unique_reaction_count": len(az_rxn),
        "synthex_route_count": len(norm),
        "novelty_scope": ("'기존 359개에서 찾지 못함' 은 이 프로젝트의 AiZynthFinder "
                          "계산 결과 대비 상대적 신규성이다. 문헌에 없다는 뜻이 아니고 "
                          "신규 합성법이라는 뜻도 아니다 (§11)."),
        "routes": overlap})

    # ---- 전략 비교 ----
    az_cls = {}
    for r in az:
        for s in r.get("reactions", []):
            az_cls[s.get("reaction_class")] = az_cls.get(s.get("reaction_class"), 0) + 1
    sx_cls = {}
    for r in norm:
        for s in r["steps"]:
            sx_cls[s["reaction_class"]] = sx_cls.get(s["reaction_class"], 0) + 1
    RL.write_json(out / "analysis" / "strategy_comparison.json", {
        "generated_at": RL.utc_now(),
        "method": "두 모델의 반응을 같은 분류기(classify_bond_level)로 분류해 비교한다. "
                  "모델 자체 점수는 정의가 달라 직접 비교하지 않는다 (§10).",
        "aizynthfinder": {"reaction_class_counts": az_cls,
                          "route_count": len(az),
                          "note": "359개 경로의 모든 단계를 센 것이다."},
        "synthex": {"reaction_class_counts": sx_cls,
                    "route_count": len(norm),
                    "strategy_prompts": [r["strategy_prompt"] for r in norm]},
        "shared_classes": sorted(set(az_cls) & set(sx_cls)),
        "synthex_only_classes": sorted(set(sx_cls) - set(az_cls)),
        "aizynth_only_classes": sorted(set(az_cls) - set(sx_cls)),
        "count_comparison_warning": ("경로 수를 성능 우열로 읽지 않는다. 두 모델은 탐색 "
                                     "방식과 출력 수 제한이 다르다 (§10).")})

    summary = {"generated_at": RL.utc_now(),
               "source_file": source_name,
               "source_stage": source_stage,
               "source_stage_note": source_note,
               "run_status": manifest.get("status"),
               "completed_stages": manifest.get("completed_stages"),
               "synthex_route_count": len(norm),
               "status_counts": {s: sum(1 for v in valrows if v["status"] == s)
                                 for s in {v["status"] for v in valrows}},
               "duplicate_pairs": dups,
               "exact_route_matches": sum(1 for c in cmp_rows if c["exact_route_match"]),
               "partial_matches": sum(1 for c in cmp_rows
                                      if c["relation_to_aizynthfinder"] == "일부 반응 일치"),
               "not_found_in_aizynth": sum(1 for c in cmp_rows
                                           if c["relation_to_aizynthfinder"] == "기존 359개에서 찾지 못함"),
               "not_comparable": sum(1 for c in cmp_rows
                                     if c["relation_to_aizynthfinder"] == "비교 불가"),
               "not_generated": sum(1 for v in valrows if v["status"] == "not_generated"),
               "structurally_present": sum(1 for v in valrows
                                           if v["status"] in ("valid", "partial")),
               "generation_note": ("모델이 경로를 내지 못한 항목은 not_generated 다. "
                                   "구조 검증 실패와 구분한다.")}
    RL.write_json(out / "analysis" / "validation_summary.json", summary)

    print("SynthEx 경로 %d개 (출처 %s, 단계 %s)" % (len(norm), source_name, source_stage))
    print("  %s" % source_note)
    print("  실행 상태 %s / 완료 단계 %s"
          % (manifest.get("status"), manifest.get("completed_stages")))
    for v in valrows:
        print("  %s  %-16s 단계 %d  말단 %d(재고 %s)  분류 %s"
              % (v["synthex_route_id"], v["status"], v["reaction_count"],
                 v["leaf_count"], v["leaves_in_stock"], v["reaction_classes"] or "-"))
    print("\n기존 359개 대비: 전체일치 %d / 일부일치 %d / 못찾음 %d / 비교불가 %d"
          % (summary["exact_route_matches"], summary["partial_matches"],
             summary["not_found_in_aizynth"], summary["not_comparable"]))
    return summary


if __name__ == "__main__":
    RL.setup_console()
    p = argparse.ArgumentParser()
    p.add_argument("--run-dir", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--input-json", required=True)
    p.add_argument("--aizynth-routes",
                   default="results/vortioxetine_full/route_analysis/normalized_routes.json")
    main(p.parse_args())
