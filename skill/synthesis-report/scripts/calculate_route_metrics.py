# -*- coding: utf-8 -*-
"""고유 경로별 정량 지표를 같은 기준으로 계산한다.

전체 반응 단계 수와 최장 선형 합성 단계 수(LLS)를 구분한다.
ZINC 재고 등재는 실제 구매 가능 여부나 가격을 뜻하지 않으므로
가격·공급 관련 항목은 unknown 으로 둔다.

Synthetic Accessibility Score 는 경험적 구조 복잡성 지표이며
실제 합성 성공률이나 수율이 아니다.

입력: unique_routes.json , reaction_registry.json , molecule_registry.json
출력: route_metrics.csv , molecule_descriptors.csv ,
      route_complexity_analysis.json , complexity_methodology.md
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

BOND_FORMING_CLASSES = {
    "C-N 결합 형성", "C-S 결합 형성", "C-C 결합 형성",
    "C-O 결합 형성", "고리 형성 (C-N 2개)",
}


def _agg(values, prefix):
    """결측을 빼고 집계한다. 값이 하나도 없으면 전부 None."""
    vals = [v for v in values if isinstance(v, (int, float))]
    out = OrderedDict()
    if not vals:
        out[prefix + "_max"] = None
        out[prefix + "_mean"] = None
        out[prefix + "_sum"] = None
        return out
    out[prefix + "_max"] = round(max(vals), 4)
    out[prefix + "_mean"] = round(sum(vals) / len(vals), 4)
    out[prefix + "_sum"] = round(sum(vals), 4)
    return out


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="경로별 정량 지표 계산")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    out = args.output_dir
    uniq = R.read_json(os.path.join(out, "unique_routes.json"))
    routes = uniq["routes"]
    reg_doc = R.read_json(os.path.join(out, "molecule_registry.json"))
    mol_by_canon = {m["canonical_smiles"]: m for m in reg_doc["molecules"]
                    if m.get("canonical_smiles")}
    rxn_doc = R.read_json(os.path.join(out, "reaction_registry.json"))
    rxn_by_id = {r["reaction_id"]: r for r in rxn_doc["reactions"]}

    # 재고 출처 (AiZynthFinder 설정에서 읽는다)
    summary = R.read_json(os.path.join(args.input_dir, "raw",
                                       "aizynth_summary.json"))
    stock_names = summary.get("selected_stock") or []

    rows = []
    details = []
    for route in routes:
        sm_canon = [s["canonical_smiles"] for s in route["starting_materials"]]
        sm_recs = [mol_by_canon.get(s) for s in sm_canon]
        inter_recs = [mol_by_canon.get(s) for s in route["intermediate_smiles"]]
        target_rec = mol_by_canon.get(route["target_canonical_smiles"])

        classes = [s.get("reaction_class") or R.UNKNOWN for s in route["reactions"]]
        core_steps = sum(1 for c in classes if c in BOND_FORMING_CLASSES)
        non_core = len(classes) - core_steps

        pg_intro = sum(1 for s in route["reactions"]
                       if s.get("protecting_group_action") == "protecting_group_introduced")
        pg_rem = sum(1 for s in route["reactions"]
                     if s.get("protecting_group_action") == "protecting_group_removed")
        pg_unknown = sum(1 for s in route["reactions"]
                         if s.get("protecting_group_action") in (None, R.UNKNOWN))

        # 같은 반응 유형이 반복되는 정도
        cls_counts = Counter(classes)
        repeated_class_steps = sum(v - 1 for v in cls_counts.values() if v > 1)

        conf = [s.get("classification_confidence") or R.UNKNOWN
                for s in route["reactions"]]
        probs = [s.get("policy_probability") for s in route["reactions"]]
        probs_known = [p for p in probs if isinstance(p, (int, float))]

        row = OrderedDict()
        row["route_id"] = route["route_id"]
        row["original_rank"] = route["original_rank"]
        # 13.1 경로 길이
        row["total_reaction_count"] = route["total_reaction_count"]
        row["longest_linear_sequence"] = route["longest_linear_sequence"]
        row["branching_count"] = route["branching_count"]
        row["maximum_depth"] = route["maximum_depth"]
        row["intermediate_count"] = route["intermediate_count"]
        row["is_linear_route"] = route["branching_count"] == 0
        # 13.2 출발물질
        row["leaf_count"] = route["leaf_count"]
        row["unique_starting_material_count"] = route["unique_starting_material_count"]
        row["available_starting_material_count"] = route["available_starting_material_count"]
        row["unavailable_starting_material_count"] = route["unavailable_starting_material_count"]
        row["stock_source"] = ";".join(stock_names) or R.UNKNOWN
        row["purchasability_status"] = R.UNKNOWN
        row["price_status"] = R.UNKNOWN
        # 13.3 분자 복잡성 — 출발물질
        for key, field in (("sm_mw", "molecular_weight"),
                           ("sm_heavy_atoms", "heavy_atom_count"),
                           ("sm_rings", "ring_count"),
                           ("sm_rotatable", "rotatable_bond_count"),
                           ("sm_fcsp3", "fraction_csp3"),
                           ("sm_tpsa", "tpsa"),
                           ("sm_clogp", "clogp"),
                           ("sm_bertz", "bertz_complexity"),
                           ("sm_sa_score", "sa_score")):
            row.update(_agg([(m or {}).get(field) for m in sm_recs], key))
        # 중간체 복잡성
        for key, field in (("int_mw", "molecular_weight"),
                           ("int_heavy_atoms", "heavy_atom_count"),
                           ("int_bertz", "bertz_complexity"),
                           ("int_sa_score", "sa_score")):
            row.update(_agg([(m or {}).get(field) for m in inter_recs], key))
        # 목표 대비 출발물질 크기 — 짧은 경로가 복잡한 출발물질에 기대는지 본다
        tgt_heavy = (target_rec or {}).get("heavy_atom_count")
        row["target_heavy_atoms"] = tgt_heavy
        if tgt_heavy and row["sm_heavy_atoms_max"]:
            row["largest_sm_heavy_atom_fraction_of_target"] = round(
                row["sm_heavy_atoms_max"] / float(tgt_heavy), 4)
        else:
            row["largest_sm_heavy_atom_fraction_of_target"] = None
        # 13.4 보호기 및 불필요한 변환
        row["core_bond_forming_step_count"] = core_steps
        row["non_core_step_count"] = non_core
        row["protecting_group_introduced_count"] = pg_intro
        row["protecting_group_removed_count"] = pg_rem
        row["protecting_group_undetermined_count"] = pg_unknown
        row["repeated_reaction_class_step_count"] = repeated_class_steps
        # 분류 근거
        row["high_confidence_class_step_count"] = sum(1 for c in conf if c == "high")
        row["unknown_class_step_count"] = sum(1 for c in conf if c == R.UNKNOWN)
        row["atom_mapped_step_count"] = sum(
            1 for s in route["reactions"] if s.get("atom_mapping_status") == "available")
        row["named_reaction_assigned_step_count"] = sum(
            1 for s in route["reactions"] if s.get("named_reaction_top"))
        # 원본 모델 점수
        row["original_route_score"] = route["original_route_score"]
        row["score_type"] = route["score_type"]
        row["policy_probability_min"] = min(probs_known) if probs_known else None
        row["policy_probability_max"] = max(probs_known) if probs_known else None
        row["policy_probability_known_count"] = len(probs_known)
        # 데이터 완전성
        total_fields = 6
        present = sum([
            1 if route["original_route_score"] is not None else 0,
            1 if row["atom_mapped_step_count"] == route["total_reaction_count"] else 0,
            1 if row["unknown_class_step_count"] == 0 else 0,
            1 if row["unavailable_starting_material_count"] == 0 else 0,
            1 if len(probs_known) == route["total_reaction_count"] else 0,
            1 if all(m for m in sm_recs) else 0,
        ])
        row["data_completeness_fraction"] = round(present / float(total_fields), 4)
        row["validation_status"] = route["validation_status"]
        rows.append(row)

        details.append(OrderedDict([
            ("route_id", route["route_id"]),
            ("reaction_classes", classes),
            ("reaction_ids", [s.get("reaction_id") for s in route["reactions"]]),
            ("starting_materials", route["starting_materials"]),
            ("intermediates", route["intermediate_smiles"]),
            ("named_reactions", [s.get("named_reaction_top")
                                 for s in route["reactions"]]),
        ]))

    R.write_csv(os.path.join(out, "route_metrics.csv"), rows)

    # 분자 기술자 (분자별 지표 — 경로 지표와 구분)
    mol_rows = []
    used = set()
    for route in routes:
        for s in route["starting_materials"]:
            used.add(("starting_material", s["canonical_smiles"]))
        for s in route["intermediate_smiles"]:
            used.add(("intermediate", s))
    used.add(("target", routes[0]["target_canonical_smiles"]) if routes else ("target", None))
    for role, smi in sorted(used, key=lambda x: (x[0], x[1] or "")):
        m = mol_by_canon.get(smi)
        if not m:
            continue
        r = OrderedDict([("role", role), ("canonical_smiles", smi)])
        for f in ("inchikey", "molecular_formula", "molecular_weight",
                  "heavy_atom_count", "ring_count", "aromatic_ring_count",
                  "rotatable_bond_count", "fraction_csp3", "tpsa", "clogp",
                  "bertz_complexity", "hbd", "hba", "stereocenter_count",
                  "formal_charge", "fragment_count", "sa_score"):
            r[f] = m.get(f)
        mol_rows.append(r)
    R.write_csv(os.path.join(out, "molecule_descriptors.csv"), mol_rows)

    env = R.environment_record()
    analysis = OrderedDict()
    analysis["generated_at"] = R.utc_now()
    analysis["route_count"] = len(rows)
    analysis["environment"] = env
    analysis["metric_scope"] = OrderedDict([
        ("molecule_level", ["molecular_weight", "heavy_atom_count", "ring_count",
                            "rotatable_bond_count", "fraction_csp3", "tpsa",
                            "clogp", "bertz_complexity", "sa_score"]),
        ("route_level", ["total_reaction_count", "longest_linear_sequence",
                         "branching_count", "maximum_depth",
                         "intermediate_count", "unique_starting_material_count",
                         "core_bond_forming_step_count", "non_core_step_count",
                         "data_completeness_fraction"]),
    ])
    analysis["degenerate_metrics"] = []
    for key in ("total_reaction_count", "longest_linear_sequence",
                "branching_count", "unique_starting_material_count",
                "unavailable_starting_material_count"):
        vals = {r[key] for r in rows if r[key] is not None}
        if len(vals) <= 1:
            analysis["degenerate_metrics"].append(
                {"metric": key, "distinct_value_count": len(vals),
                 "values": sorted(vals),
                 "note": "모든 경로에서 값이 같아 경로를 구분하지 못한다"})
    analysis["notices"] = [
        "전체 반응 단계 수와 LLS 는 다른 지표다. 분기 합성에서는 전체 반응 수가 "
        "많아도 LLS 가 더 짧을 수 있다.",
        "Synthetic Accessibility Score 는 경험적 구조 복잡성 지표이며 실제 합성 "
        "성공률이나 수율이 아니다.",
        "ZINC 재고 등재는 실제 구매 가능 여부, 실시간 재고, 가격을 뜻하지 않는다. "
        "확인하지 않았으므로 purchasability_status 와 price_status 는 unknown 이다.",
        "보호기 집계는 구조 motif 의 등장·소멸로 추정한 값이며 확실하지 않은 변환을 "
        "보호기 단계로 단정하지 않았다.",
    ]
    analysis["routes"] = details
    R.write_json(os.path.join(out, "route_complexity_analysis.json"), analysis)

    # 방법론 문서
    lines = ["# 경로 복잡성 지표 계산 방법", "",
             "생성 시각: %s" % analysis["generated_at"], "",
             "## 소프트웨어 버전", "", "| 구성 요소 | 버전 |", "|---|---|"]
    for k, v in env.items():
        lines.append("| %s | %s |" % (k, v if v is not None else "없음"))
    lines += ["", "## 지표 정의", "",
              "| 지표 | 수준 | 정의 | 계산 방법 |", "|---|---|---|---|",
              "| `total_reaction_count` | 경로 | 경로의 전체 반응 단계 수 | 반응 트리의 반응 노드 수 |",
              "| `longest_linear_sequence` | 경로 | 최장 선형 합성 단계 수(LLS) | 뿌리에서 말단까지 경로 중 반응 노드가 가장 많은 수 |",
              "| `branching_count` | 경로 | 수렴형 분기 지점 수 | 한 반응의 반응물 중 둘 이상이 다시 반응으로 분해되는 지점 |",
              "| `maximum_depth` | 경로 | 트리 최대 깊이 | 분자·반응 노드를 모두 센 깊이 |",
              "| `unique_starting_material_count` | 경로 | 고유 출발물질 수 | 말단 분자의 canonical SMILES 중복 제거 |",
              "| `core_bond_forming_step_count` | 경로 | 핵심 결합 형성 단계 수 | 반응 분류가 C-N/C-S/C-C/C-O/고리 형성인 단계 |",
              "| `non_core_step_count` | 경로 | 그 밖의 단계 수 | 전체 단계 수 - 핵심 결합 형성 단계 수 |",
              "| `data_completeness_fraction` | 경로 | 데이터 완전성 | 점수·원자매핑·분류·재고·정책확률·출발물질 기술자 6개 항목 중 확보 비율 |",
              "| `molecular_weight` | 분자 | 분자량 | RDKit `Descriptors.MolWt` |",
              "| `heavy_atom_count` | 분자 | 중원자 수 | RDKit `GetNumHeavyAtoms` |",
              "| `ring_count` | 분자 | 고리 수 | RDKit `CalcNumRings` |",
              "| `rotatable_bond_count` | 분자 | 회전 가능 결합 수 | RDKit `CalcNumRotatableBonds` |",
              "| `fraction_csp3` | 분자 | sp3 탄소 비율 | RDKit `CalcFractionCSP3` |",
              "| `tpsa` | 분자 | 위상 극성 표면적 | RDKit `CalcTPSA` |",
              "| `clogp` | 분자 | 계산 logP | RDKit `Descriptors.MolLogP` (Wildman-Crippen) |",
              "| `bertz_complexity` | 분자 | Bertz 복잡성 | RDKit `GraphDescriptors.BertzCT` |",
              "| `sa_score` | 분자 | 합성 접근성 점수 | RDKit Contrib `SA_Score/sascorer` (1 쉬움 ~ 10 어려움) |",
              "", "경로 수준 집계는 출발물질·중간체 각각에 대해 최대값(`_max`), "
              "평균(`_mean`), 합(`_sum`) 을 따로 둔다. 결측값은 집계에서 빼고, "
              "값이 하나도 없으면 None 으로 둔다.", "",
              "## 해석상 주의", ""]
    for n in analysis["notices"]:
        lines.append("- %s" % n)
    if analysis["degenerate_metrics"]:
        lines += ["", "## 경로를 구분하지 못하는 지표", "",
                  "아래 지표는 이번 데이터에서 모든 경로의 값이 같아 순위에 "
                  "기여하지 못한다. 평가에 쓸 때 정규화 분모가 0이 되므로 "
                  "별도로 처리해야 한다.", "",
                  "| 지표 | 값 |", "|---|---|"]
        for d in analysis["degenerate_metrics"]:
            lines.append("| `%s` | %s |" % (d["metric"],
                                            ", ".join(map(str, d["values"]))))
    lines.append("")
    with open(os.path.join(out, "complexity_methodology.md"), "w",
              encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print("경로 %d개 지표 계산. 분자 기술자 %d행." % (len(rows), len(mol_rows)))
    if analysis["degenerate_metrics"]:
        print("경로를 구분하지 못하는 지표: %s"
              % ", ".join(d["metric"] for d in analysis["degenerate_metrics"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
