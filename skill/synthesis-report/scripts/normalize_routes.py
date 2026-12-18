# -*- coding: utf-8 -*-
"""AiZynthFinder 원본 경로를 분석용 공통 스키마로 정규화한다.

원본 파일은 읽기만 한다. 출력은 별도 폴더에 쓴다.
모델이 제공하지 않은 값은 null 또는 "unknown" 으로 둔다.

입력: <input-dir>/raw/aizynth_routes_all.json , aizynth_summary.json
출력: <output-dir>/normalized_routes.json
      <output-dir>/molecule_registry.json / .csv
      <output-dir>/molecule_validation.json
      <output-dir>/normalized_routes.schema.json
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict

import routelib as R

# 공통 스키마(JSON Schema draft-07). 검사에 실제로 쓴다.
ROUTE_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "normalized_routes",
    "type": "object",
    "required": ["generated_at", "source", "routes"],
    "properties": {
        "generated_at": {"type": "string"},
        "source": {"type": "object"},
        "routes": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "route_id", "original_route_id", "original_rank",
                    "source_model", "model_version", "source_run_id",
                    "target_smiles", "target_canonical_smiles", "route_solved",
                    "total_reaction_count", "longest_linear_sequence",
                    "total_molecule_count", "unique_molecule_count",
                    "intermediate_count", "leaf_count",
                    "unique_starting_material_count",
                    "available_starting_material_count",
                    "unavailable_starting_material_count",
                    "branching_count", "maximum_depth",
                    "original_route_score", "score_type",
                    "validation_status", "warnings", "reactions", "provenance",
                ],
                "properties": {
                    "route_id": {"type": "string", "pattern": "^R[0-9]{3,}$"},
                    "original_rank": {"type": "integer", "minimum": 1},
                    "route_solved": {"type": ["boolean", "null"]},
                    "total_reaction_count": {"type": "integer", "minimum": 0},
                    "longest_linear_sequence": {"type": "integer", "minimum": 0},
                    "original_route_score": {"type": ["number", "null"]},
                    "score_type": {"type": "string"},
                    "validation_status": {"type": "string"},
                    "warnings": {"type": "array"},
                    "reactions": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": [
                                "step_id", "route_id", "reaction_smiles",
                                "reactant_smiles", "product_smiles",
                                "canonical_reactants", "canonical_product",
                                "reaction_template", "template_identifier",
                                "policy_probability", "reaction_class",
                                "classification_confidence",
                                "bond_change_signature", "atom_mapping_status",
                                "condition_prediction_status",
                                "yield_applicability_status", "warnings",
                            ],
                        },
                    },
                },
            },
        },
    },
}


def validate_against_schema(doc, schema):
    """의존성 없이 스키마의 required/type/pattern 을 검사한다.

    jsonschema 패키지가 있으면 그것을 쓰고, 없으면 최소 검사를 수행한다.
    """
    try:
        import jsonschema
        v = jsonschema.Draft7Validator(schema)
        errs = ["%s: %s" % ("/".join(str(p) for p in e.path), e.message)
                for e in v.iter_errors(doc)]
        return {"validator": "jsonschema", "error_count": len(errs),
                "errors": errs[:50]}
    except ImportError:
        pass

    errs = []

    def check(obj, sch, path):
        t = sch.get("type")
        if t:
            types = t if isinstance(t, list) else [t]
            ok = False
            for tt in types:
                if tt == "object" and isinstance(obj, dict):
                    ok = True
                elif tt == "array" and isinstance(obj, list):
                    ok = True
                elif tt == "string" and isinstance(obj, str):
                    ok = True
                elif tt == "integer" and isinstance(obj, int) and not isinstance(obj, bool):
                    ok = True
                elif tt == "number" and isinstance(obj, (int, float)) and not isinstance(obj, bool):
                    ok = True
                elif tt == "boolean" and isinstance(obj, bool):
                    ok = True
                elif tt == "null" and obj is None:
                    ok = True
            if not ok:
                errs.append("%s: 자료형이 %s 가 아니다" % (path, t))
                return
        if isinstance(obj, dict):
            for key in sch.get("required", []):
                if key not in obj:
                    errs.append("%s: 필수 항목 '%s' 이 없다" % (path, key))
            for key, sub in (sch.get("properties") or {}).items():
                if key in obj:
                    check(obj[key], sub, path + "/" + key)
        if isinstance(obj, list) and sch.get("items"):
            for i, item in enumerate(obj):
                check(item, sch["items"], "%s/%d" % (path, i))
        if isinstance(obj, str) and sch.get("pattern"):
            import re
            if not re.match(sch["pattern"], obj):
                errs.append("%s: 형식이 맞지 않는다" % path)

    check(doc, schema, "")
    return {"validator": "builtin", "error_count": len(errs), "errors": errs[:50]}


def normalize_route(index, tree, meta, registry, context):
    """경로 하나를 공통 스키마로 바꾼다."""
    route_id = "R%03d" % (index + 1)
    warnings = []

    rxn_nodes = R.reaction_nodes(tree)
    all_mols = R.mol_nodes(tree)
    leaves = R.leaf_mol_nodes(tree)

    target_smiles = tree.get("smiles", "")
    target_rec = registry.get(target_smiles)
    if not target_rec["parse_ok"]:
        warnings.append("목표 분자 SMILES 를 해석하지 못했다")

    # 분자 집계
    canon_all = []
    for m in all_mols:
        rec = registry.get(m.get("smiles", ""))
        canon_all.append(rec["canonical_smiles"] or m.get("smiles"))
    intermediates = [m for m in all_mols
                     if R.children(m) and m is not tree]
    leaf_canon = [registry.canonical(m.get("smiles", "")) for m in leaves]
    leaf_in_stock = [bool(m.get("in_stock")) for m in leaves]
    unique_leaves = OrderedDict()
    for sm, st in zip(leaf_canon, leaf_in_stock):
        if sm in unique_leaves:
            unique_leaves[sm] = unique_leaves[sm] and st
        else:
            unique_leaves[sm] = st

    # 반응 단계. 부모 분자가 생성물이다.
    parent_of = {}
    for node, _, parent in R.iter_nodes(tree):
        if parent is not None:
            parent_of[id(node)] = parent

    reactions = []
    for j, rx in enumerate(rxn_nodes):
        md = rx.get("metadata") or {}
        parent = parent_of.get(id(rx))
        product_smiles = parent.get("smiles") if parent else None
        reactant_smiles = [c.get("smiles") for c in R.children(rx) if R.is_mol(c)]
        canon_reactants = sorted(registry.canonical(s) for s in reactant_smiles)
        canon_product = registry.canonical(product_smiles) if product_smiles else None

        mapped = md.get("mapped_reaction_smiles")
        bc = R.bond_changes_from_mapped_reaction(mapped)
        lg = R.leaving_groups_from_mapped_reaction(mapped)

        rwarn = []
        if product_smiles is None:
            rwarn.append("생성물(부모 분자)을 찾지 못했다")
        if not reactant_smiles:
            rwarn.append("반응물이 없다")
        for s in reactant_smiles + ([product_smiles] if product_smiles else []):
            if not registry.get(s)["parse_ok"]:
                rwarn.append("구조 해석 실패: %s" % s)

        step = OrderedDict()
        step["step_id"] = "%s-S%02d" % (route_id, j + 1)
        step["route_id"] = route_id
        # 정방향 반응 SMILES. 원본 트리는 역합성 방향이다.
        step["reaction_smiles"] = (".".join(canon_reactants) + ">>" + canon_product) \
            if canon_product else None
        step["retro_reaction_smiles"] = rx.get("smiles")
        step["reactant_smiles"] = reactant_smiles
        step["product_smiles"] = product_smiles
        step["canonical_reactants"] = canon_reactants
        step["canonical_product"] = canon_product
        step["reaction_template"] = md.get("template")
        step["template_identifier"] = md.get("template_hash")
        step["template_code"] = md.get("template_code")
        step["template_library_occurrence"] = md.get("library_occurence")
        step["policy_probability"] = md.get("policy_probability")
        step["policy_probability_rank"] = md.get("policy_probability_rank")
        step["policy_name"] = md.get("policy_name")
        # 모델이 준 분류. 여기서는 해석하지 않고 그대로 보존한다.
        step["model_classification"] = md.get("classification")
        # 아래 두 값은 classify_reactions.py 가 채운다.
        step["reaction_class"] = None
        step["classification_confidence"] = R.UNKNOWN
        step["bond_change_signature"] = bc.get("bond_change_signature")
        step["formed_bond_types"] = bc.get("formed_bond_types")
        step["broken_bond_types"] = bc.get("broken_bond_types")
        step["leaving_group_signature"] = lg.get("leaving_group_signature")
        step["atom_mapping_status"] = bc.get("atom_mapping_status")
        step["atom_mapping_note"] = bc.get("note")
        step["mapped_reaction_smiles"] = mapped
        step["reaction_center_atoms"] = bc.get("reaction_center_atoms")
        # Phase 2 에서는 조건·수율 추론을 새로 돌리지 않는다.
        step["condition_prediction_status"] = "not_evaluated"
        step["yield_applicability_status"] = "not_evaluated"
        step["warnings"] = rwarn
        step["depth_from_target"] = None
        reactions.append(step)

    # 단계별 깊이
    depth_of = {}
    for node, d, _ in R.iter_nodes(tree):
        depth_of[id(node)] = d
    for step, rx in zip(reactions, rxn_nodes):
        step["depth_from_target"] = (depth_of[id(rx)] + 1) // 2

    route = OrderedDict()
    route["route_id"] = route_id
    route["original_route_id"] = meta.get("index", index)
    route["original_rank"] = index + 1
    route["source_model"] = context["source_model"]
    route["model_version"] = context["model_version"]
    route["source_run_id"] = context["run_id"]
    route["target_smiles"] = target_smiles
    route["target_canonical_smiles"] = target_rec["canonical_smiles"]
    route["target_inchikey"] = target_rec.get("inchikey")
    route["route_solved"] = meta.get("solved_in_stock")
    route["total_reaction_count"] = len(rxn_nodes)
    route["longest_linear_sequence"] = R.longest_linear_sequence(tree)
    route["total_molecule_count"] = len(all_mols)
    route["unique_molecule_count"] = len(set(canon_all))
    route["intermediate_count"] = len(intermediates)
    route["leaf_count"] = len(leaves)
    route["unique_starting_material_count"] = len(unique_leaves)
    route["available_starting_material_count"] = sum(
        1 for v in unique_leaves.values() if v)
    route["unavailable_starting_material_count"] = sum(
        1 for v in unique_leaves.values() if not v)
    route["starting_materials"] = [
        {"canonical_smiles": k, "in_stock": v} for k, v in unique_leaves.items()]
    route["intermediate_smiles"] = [registry.canonical(m.get("smiles", ""))
                                    for m in intermediates]
    route["branching_count"] = R.branching_count(tree)
    route["maximum_depth"] = R.tree_depth(tree)
    route["original_route_score"] = meta.get("score")
    route["score_type"] = context["score_type"]
    route["validation_status"] = "not_evaluated"
    route["warnings"] = warnings
    route["reactions"] = reactions
    route["provenance"] = OrderedDict([
        ("source_file", context["source_file"]),
        ("source_index", meta.get("index", index)),
        ("source_file_sha256", context["source_sha256"]),
        ("summary_file", context["summary_file"]),
        ("summary_file_sha256", context["summary_sha256"]),
    ])
    return route


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="AiZynthFinder 경로 정규화")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    raw = os.path.join(args.input_dir, "raw")
    routes_path = os.path.join(raw, "aizynth_routes_all.json")
    summary_path = os.path.join(raw, "aizynth_summary.json")
    for p in (routes_path, summary_path):
        if not os.path.exists(p):
            raise SystemExit("필요한 원본 파일이 없다: %s" % p)

    all_doc = R.read_json(routes_path)
    summary = R.read_json(summary_path)
    trees = all_doc.get("routes") or []
    metas = summary.get("routes") or []

    if len(trees) != len(metas):
        # 순위/점수 메타와 트리 수가 다르면 index 로 맞춘다.
        by_index = {m.get("index"): m for m in metas}
        metas = [by_index.get(i, {}) for i in range(len(trees))]

    versions = R.read_json_or_none(os.path.join(raw, "model_versions.json")) or {}
    aiz = (versions.get("models") or {}).get("aizynthfinder") or {}

    context = {
        "source_model": "aizynthfinder",
        "model_version": aiz.get("version") or R.UNKNOWN,
        "run_id": all_doc.get("run_id") or R.UNKNOWN,
        "score_type": "aizynthfinder_route_score",
        "source_file": os.path.relpath(routes_path, args.input_dir).replace("\\", "/"),
        "source_sha256": R.sha256_file(routes_path),
        "summary_file": os.path.relpath(summary_path, args.input_dir).replace("\\", "/"),
        "summary_sha256": R.sha256_file(summary_path),
    }

    registry = R.MoleculeRegistry()
    routes = [normalize_route(i, t, metas[i] if i < len(metas) else {},
                              registry, context)
              for i, t in enumerate(trees)]

    doc = OrderedDict()
    doc["generated_at"] = R.utc_now()
    doc["source"] = OrderedDict([
        ("input_dir", os.path.basename(os.path.normpath(args.input_dir))),
        ("routes_file", context["source_file"]),
        ("routes_file_sha256", context["source_sha256"]),
        ("summary_file", context["summary_file"]),
        ("summary_file_sha256", context["summary_sha256"]),
        ("aizynth_run_id", context["run_id"]),
        ("target_smiles", all_doc.get("target_smiles")),
        ("route_count_in_source", all_doc.get("route_count")),
        ("search_statistics", summary.get("statistics")),
        ("limits", summary.get("limits")),
        ("seed", summary.get("seed")),
        ("expansion_policy", summary.get("selected_expansion_policy")),
        ("stock", summary.get("selected_stock")),
        ("catalog_supplement_used", summary.get("catalog_supplement_used")),
        ("score_notice", summary.get("route_score_notice")),
    ])
    doc["environment"] = R.environment_record()
    doc["route_count"] = len(routes)
    doc["routes"] = routes

    out = args.output_dir
    R.write_json(os.path.join(out, "normalized_routes.json"), doc)
    R.write_json(os.path.join(out, "normalized_routes.schema.json"), ROUTE_SCHEMA)

    check = validate_against_schema(doc, ROUTE_SCHEMA)
    R.write_json(os.path.join(out, "normalized_routes.schema_check.json"), check)

    # 분자 등기부
    mols = registry.all_records()
    R.write_json(os.path.join(out, "molecule_registry.json"), OrderedDict([
        ("generated_at", R.utc_now()),
        ("cache_stats", registry.cache_stats()),
        ("molecule_count", len(mols)),
        ("molecules", mols),
    ]))
    csv_fields = ["input_smiles", "canonical_smiles", "inchikey",
                  "molecular_formula", "molecular_weight", "heavy_atom_count",
                  "formal_charge", "fragment_count", "ring_count",
                  "aromatic_ring_count", "rotatable_bond_count",
                  "fraction_csp3", "tpsa", "clogp", "bertz_complexity",
                  "hbd", "hba", "stereocenter_count", "sa_score", "parse_ok"]
    R.write_csv(os.path.join(out, "molecule_registry.csv"), mols, csv_fields)
    R.write_json(os.path.join(out, "molecule_validation.json"), OrderedDict([
        ("generated_at", R.utc_now()),
        ("cache_stats", registry.cache_stats()),
        ("parse_failures", registry.failures),
        ("inchikey_unavailable", [m["canonical_smiles"] for m in mols
                                  if not m.get("inchikey_available")]),
        ("multi_fragment_molecules", [m["canonical_smiles"] for m in mols
                                      if m.get("is_multi_fragment")]),
        ("charged_molecules", [m["canonical_smiles"] for m in mols
                               if m.get("formal_charge")]),
        ("stereocenter_molecules", [m["canonical_smiles"] for m in mols
                                    if m.get("stereocenter_count")]),
        ("notice", "염 제거나 호변이성질체 통합은 하지 않았다. 동일 구조 판정은 "
                   "입체화학을 보존한 canonical SMILES 로 한다."),
    ]))

    print("경로 %d개 정규화. 분자 %d종(조회 %d회). 구조 해석 실패 %d건. "
          "스키마 오류 %d건." % (len(routes), len(mols),
                                registry.cache_stats()["lookup_count"],
                                len(registry.failures), check["error_count"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
