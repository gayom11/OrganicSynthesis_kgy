# -*- coding: utf-8 -*-
"""조건 예측 결과를 합성경로에 연결하고 대표 경로를 분석한다 (§13, §14).

경로별 조건 커버리지를 내되, 모든 단계에 조건이 예측되었다는 사실이
경로의 실험적 실행 가능성을 뜻하지 않는다는 점을 함께 기록한다.
조건 점수를 곱하거나 평균하여 합성 성공 확률을 만들지 않는다.

Phase 2 순위는 그대로 두고 Phase 3 결과는 보조 정보로만 붙인다.

출력: route_condition_coverage.csv / .json,
      representative_route_conditions.json
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

SLOTS = ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2")


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="경로 단위 조건 연결")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    base = args.output_dir
    ra = os.path.join(args.input_dir, "route_analysis")
    preds = R.read_json(os.path.join(base, "predictions",
                                     "condition_predictions.json"))
    review = R.read_json(os.path.join(base, "analysis",
                                      "chemical_plausibility_review.json"))
    uniq = R.read_json(os.path.join(ra, "unique_routes.json"))
    rank_csv = os.path.join(ra, "route_ranking.csv")
    pareto = R.read_json_or_none(os.path.join(ra,
                                              "pareto_analysis.json")) or {}
    sel = R.read_json_or_none(os.path.join(ra, "selected_routes.json")) or {}
    registry = R.read_json_or_none(os.path.join(ra,
                                                "reaction_registry.json"))

    pred_by = {r["reaction_id"]: r for r in preds["reactions"]}
    rev_by = {r["reaction_id"]: r for r in review["reactions"]}
    reg_by = {r["reaction_id"]: r for r in (registry or {}).get("reactions",
                                                               [])}
    rank_by = {}
    if os.path.exists(rank_csv):
        import csv as _csv
        with open(rank_csv, encoding="utf-8-sig", newline="") as fh:
            for row in _csv.DictReader(fh):
                rid_ = row.get("route_id")
                rk = row.get("rank") or row.get("overall_rank")
                if rid_ and rk not in (None, ""):
                    try:
                        rank_by[rid_] = int(float(rk))
                    except ValueError:
                        pass
    pareto_ids = set(pareto.get("pareto_front_route_ids") or [])
    primary = (sel.get("primary_route") or {}).get("route_id")
    alt = (sel.get("alternative_route") or {}).get("route_id")
    research = (sel.get("research_route") or {}).get("route_id")

    HAVE = ("predicted", "reused")
    rows, routes = [], []
    for rt in uniq["routes"]:
        rid = rt["route_id"]
        rxn_ids = [st.get("reaction_id") for st in rt["reactions"]]
        rxn_ids = [x for x in rxn_ids if x]
        ok = miss = failed = need_review = 0
        for x in rxn_ids:
            p = pred_by.get(x)
            if p is None:
                miss += 1
                continue
            if p["inference_status"] in HAVE and p["condition_count"] > 0:
                ok += 1
            elif p["inference_status"] in ("inference_failed",
                                           "output_invalid"):
                failed += 1
            else:
                miss += 1
            v = rev_by.get(x, {}).get("plausibility_verdict")
            if v in ("requires_review", "output_error"):
                need_review += 1

        n = len(rxn_ids)
        rec = OrderedDict()
        rec["route_id"] = rid
        rec["step_count"] = n
        rec["unique_reaction_ids"] = rxn_ids
        rec["steps_with_conditions"] = ok
        rec["steps_inference_failed"] = failed
        rec["steps_without_conditions"] = miss
        rec["steps_requiring_review"] = need_review
        rec["all_steps_have_condition_candidates"] = (ok == n and n > 0)
        rec["condition_coverage"] = round(ok / n, 4) if n else None
        rec["condition_coverage_numerator"] = ok
        rec["condition_coverage_denominator"] = n
        rec["phase2_rank"] = rank_by.get(rid)
        rec["in_pareto_front"] = rid in pareto_ids
        rec["route_role"] = ("primary" if rid == primary else
                             "alternative" if rid == alt else
                             "research" if rid == research else None)
        routes.append(rec)
        rows.append(OrderedDict([
            ("route_id", rid), ("step_count", n),
            ("steps_with_conditions", ok),
            ("steps_inference_failed", failed),
            ("steps_without_conditions", miss),
            ("steps_requiring_review", need_review),
            ("condition_coverage", rec["condition_coverage"]),
            ("all_steps_have_condition_candidates",
             rec["all_steps_have_condition_candidates"]),
            ("phase2_rank", rec["phase2_rank"]),
            ("in_pareto_front", rec["in_pareto_front"]),
            ("route_role", rec["route_role"]),
        ]))

    full = [r for r in routes if r["all_steps_have_condition_candidates"]]
    doc = OrderedDict()
    doc["generated_at"] = R.utc_now()
    doc["route_count"] = len(routes)
    doc["routes_with_full_coverage"] = len(full)
    doc["routes_with_partial_coverage"] = len(routes) - len(full)
    doc["mean_condition_coverage"] = (
        round(sum(r["condition_coverage"] for r in routes) / len(routes), 4)
        if routes else None)
    doc["coverage_definition"] = (
        "조건 후보를 확보한 단계 수 / 경로의 전체 단계 수.")
    doc["coverage_warning"] = (
        "모든 단계에 조건이 예측되었다는 사실은 합성경로 전체의 실행 "
        "가능성을 입증하지 않는다. 각 단계의 조건은 문헌으로 확인되지 "
        "않은 모델 예측값이며, 단계 사이의 호환성이나 정제·분리 문제는 "
        "검토하지 않았다.")
    doc["score_aggregation_policy"] = (
        "조건 점수를 곱하거나 평균하여 경로 단위 성공 확률을 만들지 않았다.")
    doc["phase2_rank_policy"] = (
        "Phase 2 순위는 그대로 두었다. 조건 커버리지는 보조 정보일 뿐이며 "
        "대표 경로 선정 기준을 바꾸지 않았다.")
    doc["coverage_by_step_count"] = OrderedDict()
    for sc in sorted({r["step_count"] for r in routes}):
        grp = [r for r in routes if r["step_count"] == sc]
        doc["coverage_by_step_count"][str(sc)] = OrderedDict([
            ("route_count", len(grp)),
            ("mean_coverage", round(sum(x["condition_coverage"]
                                        for x in grp) / len(grp), 4)),
            ("routes_with_full_coverage",
             sum(1 for x in grp
                 if x["all_steps_have_condition_candidates"]))])
    doc["routes"] = routes
    R.write_json(os.path.join(base, "analysis",
                              "route_condition_coverage.json"), doc)
    R.write_csv(os.path.join(base, "analysis",
                             "route_condition_coverage.csv"), rows)

    # --- §13 대표 경로 분석 ---------------------------------------
    rep = OrderedDict()
    rep["generated_at"] = R.utc_now()
    rep["route_id"] = primary
    rep["selection_source"] = ("Phase 2 selected_routes.json. Phase 3 의 "
                               "조건 예측만으로 대표 경로를 바꾸지 않았다.")
    target = None
    rt = next((x for x in uniq["routes"] if x["route_id"] == primary), None)
    if rt is not None:
        target = rt.get("target_smiles") or rt.get("target")
        rep["target_molecule"] = target
        rep["step_count"] = len(rt["reactions"])
        rep["starting_materials"] = [sm.get("smiles")
                                     for sm in rt.get("starting_materials",
                                                      [])]
        cov = next((r for r in routes if r["route_id"] == primary), {})
        rep["condition_coverage"] = cov.get("condition_coverage")
        rep["phase2_rank"] = cov.get("phase2_rank")
        rep["in_pareto_front"] = cov.get("in_pareto_front")

        steps = []
        for i, st in enumerate(rt["reactions"], 1):
            x = st.get("reaction_id")
            p, v, g = pred_by.get(x), rev_by.get(x), reg_by.get(x)
            s = OrderedDict()
            s["step_index"] = i
            s["reaction_id"] = x
            s["forward_reaction_smiles"] = (p or {}).get(
                "original_reaction_smiles")
            s["reactants"] = st.get("reactants") or (g or {}).get(
                "canonical_reactants")
            s["product"] = st.get("product") or (g or {}).get(
                "canonical_product")
            s["bond_change_signature"] = (g or {}).get(
                "bond_change_signature")
            s["formed_bonds"] = (g or {}).get("formed_bonds")
            s["broken_bonds"] = (g or {}).get("broken_bonds")
            s["leaving_group_signature"] = (g or {}).get(
                "leaving_group_signature")
            s["reaction_type_candidate"] = (p or {}).get("reaction_type")
            s["named_reaction_candidate"] = (p or {}).get(
                "named_reaction_candidate")
            s["named_reaction_is_candidate_only"] = True
            s["inference_status"] = (p or {}).get("inference_status")
            s["condition_source"] = ("Parrot 실제 출력"
                                     if p and p["condition_count"] else
                                     "없음")
            s["model_checkpoint"] = (p or {}).get("checkpoint")
            s["predicted_conditions"] = [
                OrderedDict([
                    ("rank", c["rank"]),
                    ("components", OrderedDict(
                        (k, c["components"].get(k)) for k in SLOTS)),
                    ("empty_slots", c["empty_slots"]),
                    ("model_score", c["model_score"]),
                    ("temperature_celsius", None),
                    ("temperature_status", "not_predicted_by_model"),
                ]) for c in (p or {}).get("predicted_conditions", [])]
            s["plausibility_verdict"] = (v or {}).get("plausibility_verdict")
            s["plausibility_findings"] = (v or {}).get("findings")
            s["model_limitations"] = (p or {}).get("limitations")
            s["literature_verification_needed"] = True
            s["literature_verified_conditions"] = None
            s["literature_comparison_note"] = (
                "문헌 조건은 Phase 5 에서 확인한다. 이 필드는 비교용으로 "
                "비워 두며, 모델 예측값과 섞지 않는다.")
            steps.append(s)
        rep["steps"] = steps
    # 물질 이름을 문장에 넣지 않는다. 다른 물질을 돌려도 보티옥세틴이
    # 적히던 자리였다.
    rep["condition_source_policy"] = (
        "이 경로의 조건은 전부 Parrot 의 실제 출력에서 왔다. 일반 화학 "
        "지식이나 특허 문헌의 조건을 섞지 않았다.")
    rep["interpretation_limits"] = [
        "조건 점수는 빔 서치 순위 점수이며 확률도 수율도 아니다.",
        "Top-1 조건은 모델이 가장 높은 순위를 준 조합일 뿐 실험적으로 "
        "최적화된 조건이 아니다.",
        "모델이 온도·시간·압력·수율을 내놓지 않으므로 그 값은 없다.",
        "조건이 예측되었다는 사실이 이 경로로 합성이 가능함을 뜻하지 않는다.",
    ]
    R.write_json(os.path.join(base, "analysis",
                              "representative_route_conditions.json"), rep)

    print("경로 %d개에 조건 연결." % len(routes))
    print("  전체 단계에 조건이 있는 경로 %d개 / 일부만 있는 경로 %d개"
          % (len(full), len(routes) - len(full)))
    print("  평균 조건 커버리지 %s" % doc["mean_condition_coverage"])
    print("  단계 수별 평균 커버리지:")
    for k, v in doc["coverage_by_step_count"].items():
        print("    %s단계: 경로 %d개, 평균 %.3f, 완전 %d개"
              % (k, v["route_count"], v["mean_coverage"],
                 v["routes_with_full_coverage"]))
    rev_counts = Counter(r["steps_requiring_review"] for r in routes)
    print("  검토 필요 단계 수 분포: %s"
          % dict(sorted(rev_counts.items())))
    print("  대표 경로 %s: %s단계, 커버리지 %s"
          % (primary, rep.get("step_count"), rep.get("condition_coverage")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
