# -*- coding: utf-8 -*-
"""대표 경로·대안 경로·연구용 경로를 선정한다.

Phase 1 에서 채택한 경로를 무조건 유지하지 않는다. 바꾸려면 근거를 남긴다.
세 목적에 해당하는 경로가 모두 확보되지 않으면 억지로 세 개를 고르지 않는다.

선정 규칙은 코드에 명시하고 모든 근거를 추적할 수 있게 기록한다.

입력: route_scoring.csv , route_ranking.csv , ranking_sensitivity.csv ,
      pareto_analysis.json , strategy_clusters.json , route_feasibility.csv ,
      yield_model_candidate_reactions.json , unique_routes.json
출력: selected_routes.json , top_routes_comparison.csv ,
      route_selection_report.md , representative_route_decision.json
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict

import routelib as R
import score_routes as S

TOP_K_DEFAULT = 5


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="대표 경로 선정")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--top-k", type=int, default=TOP_K_DEFAULT)
    args = ap.parse_args(argv)

    out = args.output_dir
    scoring = {r["route_id"]: r
               for r in S.read_csv_rows(os.path.join(out, "route_scoring.csv"))}
    sens = {r["route_id"]: r
            for r in S.read_csv_rows(os.path.join(out, "ranking_sensitivity.csv"))}
    feas = {r["route_id"]: r
            for r in S.read_csv_rows(os.path.join(out, "route_feasibility.csv"))}
    metrics = {r["route_id"]: r
               for r in S.read_csv_rows(os.path.join(out, "route_metrics.csv"))}
    pareto = R.read_json(os.path.join(out, "pareto_analysis.json"))
    strat = R.read_json(os.path.join(out, "strategy_clusters.json"))
    uniq = R.read_json(os.path.join(out, "unique_routes.json"))
    yld = R.read_json(os.path.join(out, "yield_model_candidate_reactions.json"))
    sigs = R.read_json(os.path.join(out, "route_signatures.json"))

    routes = {r["route_id"]: r for r in uniq["routes"]}
    sig_of = {s["route_id"]: s["route_hash"] for s in sigs["signatures"]}
    cluster_of = {a["route_id"]: a["cluster_id"] for a in strat["route_assignments"]}
    cluster_name = {c["cluster_id"]: c["strategy_name"] for c in strat["clusters"]}
    front = set(pareto.get("pareto_front_route_ids") or [])
    union_front = set(pareto.get("pareto_front_union_across_objective_sets") or [])
    robust_front = set(pareto.get("pareto_front_robust_across_objective_sets") or [])

    yld_by_rxn = {r["reaction_id"]: r for r in yld["reactions"]}
    cond_linked = set(R.read_json(
        os.path.join(out, "chemical_review_notes.json")
    )["condition_prediction_linked_reactions"])

    ranked_ids = sorted(scoring, key=lambda r: (int(scoring[r]["rank"]),
                                                int(scoring[r]["original_rank"])))

    decisions = []

    # ---------------- A. Primary Route ------------------------------------
    primary = None
    for rid in ranked_ids:
        s = sens.get(rid, {})
        checks = OrderedDict([
            ("structurally_valid",
             metrics[rid]["validation_status"] in ("valid", "valid_with_warnings")),
            ("stock_solved",
             float(metrics[rid]["unavailable_starting_material_count"] or 0) == 0),
            ("top_overall_score", int(scoring[rid]["rank"]) == 1),
            ("rank_stable",
             s.get("rank_stability") in ("매우 안정적", "안정적")),
            ("chemically_interpretable",
             bool(cluster_of.get(rid)) and
             cluster_of.get(rid) in cluster_name),
        ])
        if all(checks.values()):
            primary = rid
            decisions.append(OrderedDict([
                ("role", "primary"), ("route_id", rid), ("checks", checks),
                ("rule", "사전 통과 기준을 충족하고 종합 점수 1위이며 민감도 분석에서 "
                         "순위가 안정적인 경로"),
            ]))
            break
    if primary is None and ranked_ids:
        primary = ranked_ids[0]
        decisions.append(OrderedDict([
            ("role", "primary"), ("route_id", primary),
            ("rule", "모든 조건을 충족하는 경로가 없어 종합 점수 1위를 선정했다"),
        ]))

    # ---------------- B. Alternative Route --------------------------------
    # 대표 경로와 구조적으로 완전 중복이 아니고, 핵심 결합 형성 순서나 전략이 다르며,
    # 비교 가치가 있는 경로. 단순히 2위라는 이유로 고르지 않는다.
    alternative = None
    alt_candidates = []
    for rid in ranked_ids:
        if rid == primary:
            continue
        if sig_of.get(rid) == sig_of.get(primary):
            continue                     # 구조적 완전 중복
        if cluster_of.get(rid) == cluster_of.get(primary):
            continue                     # 같은 전략군이면 비교 가치가 낮다
        score = 0.0
        reasons = []
        if rid in union_front:
            score += 2.0
            reasons.append("어떤 목적 변수 집합에서는 Pareto 최적이다")
        if rid in robust_front:
            score += 1.0
            reasons.append("모든 목적 변수 집합에서 Pareto 최적이다")
        # 출발물질이 더 단순한 쪽에 가치를 둔다 (대표 경로와의 대비)
        try:
            pf = float(metrics[primary]["largest_sm_heavy_atom_fraction_of_target"])
            cf = float(metrics[rid]["largest_sm_heavy_atom_fraction_of_target"])
            if cf < pf:
                score += 2.0
                reasons.append("가장 큰 출발물질이 목표에서 차지하는 비율이 "
                               "대표 경로보다 낮다 (%.3f < %.3f)" % (cf, pf))
        except (TypeError, ValueError):
            pass
        # 종합 순위가 앞설수록 가산
        score += max(0.0, 1.0 - int(scoring[rid]["rank"]) / 100.0)
        alt_candidates.append((score, rid, reasons))
    alt_candidates.sort(key=lambda x: (-x[0], int(scoring[x[1]]["rank"]),
                                       int(scoring[x[1]]["original_rank"])))
    if alt_candidates:
        alternative = alt_candidates[0][1]
        decisions.append(OrderedDict([
            ("role", "alternative"), ("route_id", alternative),
            ("selection_score", round(alt_candidates[0][0], 4)),
            ("reasons", alt_candidates[0][2]),
            ("rule", "대표 경로와 구조·전략군이 다르면서 Pareto 상태와 출발물질 "
                     "대비에서 비교 가치가 가장 큰 경로. 종합 순위 2위라는 이유만으로 "
                     "고르지 않았다."),
            ("considered_count", len(alt_candidates)),
        ]))

    # ---------------- C. Research-Oriented Route --------------------------
    # 후속 모델 분석(조건·수율·양자화학) 가치가 큰 경로.
    research = None
    res_candidates = []
    for rid in ranked_ids:
        if rid in (primary, alternative):
            continue
        rxn_ids = [s.get("reaction_id") for s in routes[rid]["reactions"]]
        score = 0.0
        reasons = []
        n_cond = sum(1 for x in rxn_ids if x in cond_linked)
        if n_cond:
            score += 3.0 * n_cond
            reasons.append("Phase 1 에서 이미 조건 예측을 실행한 반응 %d개를 "
                           "포함한다" % n_cond)
        in_scope = [x for x in rxn_ids
                    if (yld_by_rxn.get(x, {}).get("screening_answers", {})
                        .get("reaction_type_in_training_scope"))]
        if in_scope:
            score += 2.0 * len(in_scope)
            reasons.append("수율 모델 학습 반응 유형에 해당하는 반응 %d개를 "
                           "포함해 적용 범위 한계를 설명하기에 적합하다"
                           % len(in_scope))
        sims = [yld_by_rxn.get(x, {}).get("screening_answers", {})
                .get("max_tanimoto_to_training_aryl_halides") for x in rxn_ids]
        sims = [x for x in sims if isinstance(x, (int, float))]
        if sims:
            score += max(sims)
            reasons.append("학습 기질과의 최대 Tanimoto 유사도가 %.3f 로 "
                           "후보 중 비교적 높다" % max(sims))
        # 전략군이 앞의 두 경로와 다르면 가산
        if cluster_of.get(rid) not in (cluster_of.get(primary),
                                       cluster_of.get(alternative)):
            score += 1.0
            reasons.append("대표·대안 경로와 전략군이 다르다")
        if score > 0:
            res_candidates.append((score, rid, reasons))
    res_candidates.sort(key=lambda x: (-x[0], int(scoring[x[1]]["rank"])))
    if res_candidates:
        research = res_candidates[0][1]
        decisions.append(OrderedDict([
            ("role", "research"), ("route_id", research),
            ("selection_score", round(res_candidates[0][0], 4)),
            ("reasons", res_candidates[0][2]),
            ("rule", "후속 조건·수율 모델 분석에 쓸 근거가 이미 있거나 모델의 적용 "
                     "범위 한계를 설명하기에 적합한 경로"),
            ("considered_count", len(res_candidates)),
        ]))
    else:
        decisions.append(OrderedDict([
            ("role", "research"), ("route_id", None),
            ("rule", "연구 가치 기준을 만족하는 별도 경로가 없어 선정하지 않았다"),
        ]))

    # ---------------- Phase 1 비교 ----------------------------------------
    phase1_summary = R.read_json_or_none(
        os.path.join(args.input_dir, "raw", "aizynth_summary.json")) or {}
    p1_index = phase1_summary.get("selected_route_index")
    p1_route = None
    for rid, rt in routes.items():
        if rt["original_route_id"] == p1_index:
            p1_route = rid
            break

    # ---------------- 상위 경로 비교표 -------------------------------------
    top_ids = ranked_ids[:args.top_k]
    for extra in (primary, alternative, research, p1_route):
        if extra and extra not in top_ids:
            top_ids.append(extra)
    comp_rows = []
    for rid in top_ids:
        rt = routes[rid]
        f = feas.get(rid, {})
        s = sens.get(rid, {})
        rxn_ids = [x.get("reaction_id") for x in rt["reactions"]]
        roles = []
        if rid == primary:
            roles.append("대표")
        if rid == alternative:
            roles.append("대안")
        if rid == research:
            roles.append("연구용")
        if rid == p1_route:
            roles.append("Phase 1 채택")
        comp_rows.append(OrderedDict([
            ("route_id", rid),
            ("original_rank", rt["original_rank"]),
            ("mcda_rank", scoring[rid]["rank"]),
            ("mcda_total_score", scoring[rid]["total_score"]),
            ("strategy_cluster_id", cluster_of.get(rid)),
            ("strategy_name", cluster_name.get(cluster_of.get(rid))),
            ("total_reaction_count", rt["total_reaction_count"]),
            ("longest_linear_sequence", rt["longest_linear_sequence"]),
            ("unique_starting_material_count",
             rt["unique_starting_material_count"]),
            ("starting_materials", ";".join(
                s_["canonical_smiles"] for s_ in rt["starting_materials"])),
            ("all_starting_materials_in_stock",
             rt["unavailable_starting_material_count"] == 0),
            ("largest_sm_heavy_atom_fraction_of_target",
             metrics[rid]["largest_sm_heavy_atom_fraction_of_target"]),
            ("sm_sa_score_max", metrics[rid]["sm_sa_score_max"]),
            ("key_reactions", ";".join(x for x in rxn_ids if x)),
            ("key_reaction_classes", ";".join(
                x.get("reaction_class") or "" for x in rt["reactions"])),
            ("route_feasibility_status", f.get("route_feasibility_status")),
            ("high_severity_finding_count", f.get("high_severity_finding_count")),
            ("yield_model_review_status", ";".join(sorted({
                yld_by_rxn.get(x, {}).get("yield_bert_status", R.UNKNOWN)
                for x in rxn_ids if x}))),
            ("pareto_status", "optimal" if rid in front else
             ("optimal_in_alternative_objective_set" if rid in union_front
              else "dominated")),
            ("mc_top1_fraction", s.get("mc_top1_fraction")),
            ("mc_rank_range", s.get("mc_rank_range")),
            ("rank_stability", s.get("rank_stability")),
            ("selected_role", ";".join(roles) or ""),
        ]))
    R.write_csv(os.path.join(out, "top_routes_comparison.csv"), comp_rows)

    # ---------------- 출력 -------------------------------------------------
    def route_block(rid, role):
        if rid is None:
            return None
        rt = routes[rid]
        f = feas.get(rid, {})
        s = sens.get(rid, {})
        dec = next((d for d in decisions if d.get("role") == role), {})
        return OrderedDict([
            ("route_id", rid),
            ("role", role),
            ("original_rank", rt["original_rank"]),
            ("original_route_id", rt["original_route_id"]),
            ("mcda_rank", int(scoring[rid]["rank"])),
            ("mcda_total_score", float(scoring[rid]["total_score"])),
            ("strategy_cluster_id", cluster_of.get(rid)),
            ("strategy_name", cluster_name.get(cluster_of.get(rid))),
            ("total_reaction_count", rt["total_reaction_count"]),
            ("longest_linear_sequence", rt["longest_linear_sequence"]),
            ("starting_materials", rt["starting_materials"]),
            ("intermediates", rt["intermediate_smiles"]),
            ("reactions", [OrderedDict([
                ("step_id", x["step_id"]),
                ("reaction_id", x.get("reaction_id")),
                ("forward_step", (rt["total_reaction_count"] -
                                  (x["depth_from_target"] or 1) + 1)),
                ("reaction_smiles", x["reaction_smiles"]),
                ("reaction_class", x.get("reaction_class")),
                ("named_reaction_top", x.get("named_reaction_top")),
                ("policy_probability", x.get("policy_probability")),
                ("leaving_group_signature", x.get("leaving_group_signature")),
            ]) for x in sorted(rt["reactions"],
                               key=lambda y: -(y["depth_from_target"] or 0))]),
            ("feasibility_status", f.get("route_feasibility_status")),
            ("high_severity_finding_count", f.get("high_severity_finding_count")),
            ("pareto_status", "optimal" if rid in front else
             ("optimal_in_alternative_objective_set" if rid in union_front
              else "dominated")),
            ("rank_stability", s.get("rank_stability")),
            ("mc_top1_fraction", s.get("mc_top1_fraction")),
            ("selection_rule", dec.get("rule")),
            ("selection_reasons", dec.get("reasons")),
            ("selection_checks", dec.get("checks")),
        ])

    selected = OrderedDict()
    selected["generated_at"] = R.utc_now()
    selected["target_canonical_smiles"] = uniq["routes"][0]["target_canonical_smiles"]
    selected["primary_route"] = route_block(primary, "primary")
    selected["alternative_route"] = route_block(alternative, "alternative")
    selected["research_route"] = route_block(research, "research")
    selected["phase1_selected_route_id"] = p1_route
    selected["phase1_selected_original_index"] = p1_index
    selected["selection_decisions"] = decisions
    selected["notices"] = [
        "연구용 경로는 실제 최적 합성 경로와 다를 수 있다.",
        "대표 경로 선정은 연구자가 정의한 가중치에 따른 결과이며 실험적 "
        "우수성을 뜻하지 않는다.",
        "Stock 등재는 실제 구매 가능성을 뜻하지 않는다.",
    ]
    R.write_json(os.path.join(out, "selected_routes.json"), selected)

    decision = OrderedDict()
    decision["generated_at"] = R.utc_now()
    decision["primary_route_id"] = primary
    decision["phase1_route_id"] = p1_route
    decision["same_as_phase1"] = (primary == p1_route)
    decision["phase1_route_mcda_rank"] = int(scoring[p1_route]["rank"]) if p1_route else None
    decision["phase1_route_new_role"] = (
        "primary" if primary == p1_route else
        "alternative" if alternative == p1_route else
        "research" if research == p1_route else "not_selected")
    decision["decision_rules"] = [d.get("rule") for d in decisions]
    decision["decisions"] = decisions
    decision["traceability"] = OrderedDict([
        ("scoring_file", "route_scoring.csv"),
        ("ranking_file", "route_ranking.csv"),
        ("sensitivity_file", "ranking_sensitivity.csv"),
        ("pareto_file", "pareto_analysis.json"),
        ("strategy_file", "strategy_clusters.json"),
        ("signature_file", "route_signatures.json"),
    ])
    R.write_json(os.path.join(out, "representative_route_decision.json"), decision)

    # 보고서
    lines = ["# 대표 경로 선정 결과", "",
             "생성 시각: %s" % selected["generated_at"], ""]
    for role, title in (("primary", "A. 대표 경로 (Primary Route)"),
                        ("alternative", "B. 대안 경로 (Alternative Route)"),
                        ("research", "C. 연구용 경로 (Research-Oriented Route)")):
        blk = selected[role + "_route"]
        lines += ["## %s" % title, ""]
        if blk is None:
            lines += ["선정하지 않았다. 사유: %s"
                      % next((d.get("rule") for d in decisions
                              if d.get("role") == role), "기준 미충족"), ""]
            continue
        lines += ["- **경로 ID**: %s (원본 순위 %d위)"
                  % (blk["route_id"], blk["original_rank"]),
                  "- **종합 순위**: %d위 (점수 %.4f)"
                  % (blk["mcda_rank"], blk["mcda_total_score"]),
                  "- **전략군**: %s — %s"
                  % (blk["strategy_cluster_id"], blk["strategy_name"]),
                  "- **단계 수 / LLS**: %d / %d"
                  % (blk["total_reaction_count"], blk["longest_linear_sequence"]),
                  "- **Pareto 상태**: %s" % blk["pareto_status"],
                  "- **순위 안정성**: %s (Top-1 비율 %s)"
                  % (blk["rank_stability"], blk["mc_top1_fraction"]),
                  "- **타당성 상태**: %s" % blk["feasibility_status"],
                  "- **선정 규칙**: %s" % blk["selection_rule"], ""]
        if blk["selection_reasons"]:
            lines += ["선정 근거:", ""]
            for r_ in blk["selection_reasons"]:
                lines.append("- %s" % r_)
            lines.append("")
        lines += ["정방향 합성 단계:", ""]
        for st in blk["reactions"]:
            lines.append("%d. `%s`" % (st["forward_step"], st["reaction_smiles"]))
            lines.append("   - 반응 유형: %s / 후보 반응명: %s / 이탈기: %s / "
                         "정책 확률: %s"
                         % (st["reaction_class"], st["named_reaction_top"],
                            st["leaving_group_signature"],
                            ("%.4f" % st["policy_probability"])
                            if st["policy_probability"] is not None else "없음"))
        lines.append("")
        lines += ["출발물질: %s" % ", ".join(
            "`%s`%s" % (x["canonical_smiles"],
                        "" if x["in_stock"] else " (재고 미확인)")
            for x in blk["starting_materials"]), ""]
    lines += ["## Phase 1 대표 경로와의 관계", "",
              "- Phase 1 채택 경로: %s (원본 index %s)" % (p1_route, p1_index),
              "- Phase 2 대표 경로와 동일한가: **%s**"
              % ("예" if decision["same_as_phase1"] else "아니오"),
              "- Phase 1 경로의 Phase 2 종합 순위: %s위"
              % decision["phase1_route_mcda_rank"],
              "- Phase 1 경로의 Phase 2 역할: %s" % decision["phase1_route_new_role"],
              "", "## 해석상 주의", ""]
    for n in selected["notices"]:
        lines.append("- %s" % n)
    lines.append("")
    with open(os.path.join(out, "route_selection_report.md"), "w",
              encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print("대표 경로: %s / 대안 경로: %s / 연구용 경로: %s"
          % (primary, alternative, research))
    print("Phase 1 경로 %s 의 Phase 2 종합 순위: %s위, 역할: %s"
          % (p1_route, decision["phase1_route_mcda_rank"],
             decision["phase1_route_new_role"]))
    print("Phase 1 과 대표 경로가 같은가: %s"
          % ("예" if decision["same_as_phase1"] else "아니오"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
