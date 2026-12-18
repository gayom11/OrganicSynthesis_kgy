# -*- coding: utf-8 -*-
"""경로 분석 결과를 보고서가 쓸 수 있는 꾸러미로 모은다.

`phase2_summary.json` 과 `report_evidence.json` 두 개를 만든다.

이 파일이 왜 새로 생겼는가. 원래 이 일을 하던 스크립트의 이름이
`build_report_package.py` 였는데, Phase 10 에서 통합 단계의 꾸러미
작성기가 같은 이름으로 들어오면서 덮였다. 보티옥세틴은 그 전에 이미
돌려 둔 결과가 있어서 아무도 몰랐고, 아세트아미노펜을 새로 돌리자
`analyze_routes.py` 의 package 단계가 `TypeError: main() takes 0
positional arguments` 로 죽었다. 이름을 형제들(`build_phase3_package.py`
… `build_phase9_package.py`)과 맞춰 다시 만들었다.

값은 전부 route_analysis 의 산출물에서 끌어온다. 물질 이름, 반응 ID,
경로 수를 코드에 박지 않는다. 입력이 없으면 그 자리를 null 로 두고
사유를 적는다. 지어내지 않는다.

사용:
  python build_phase2_package.py --input-dir <원시 폴더> --output-dir <route_analysis>
"""
import argparse
import collections
import csv
import hashlib
import io
import json
import os
import time

PHASE = "Phase 2 — 경로 분류·중복 제거·다기준 평가·대표 경로 선정"


def load(path, default=None):
    try:
        return json.load(io.open(path, encoding="utf-8"))
    except Exception:
        return default


def rows(path):
    try:
        return list(csv.DictReader(io.open(path, encoding="utf-8-sig")))
    except Exception:
        return []


def sha(path):
    try:
        return hashlib.sha256(io.open(path, "rb").read()).hexdigest()
    except Exception:
        return None


def num(v, cast=float):
    """CSV 에서 읽은 값을 숫자로 바꾼다.

    CSV 의 단계 수는 '1.0' 처럼 실수 꼴로 적혀 있다. int('1.0') 은
    ValueError 를 낸다. 한 번 실수로 받고 나서 자른다.
    """
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if cast is int:
        return int(f) if f == int(f) else None
    return cast(f)


def dist(values):
    """단계 수 분포를 '1단계: 4' 꼴로 센다."""
    c = collections.Counter(v for v in values if v is not None)
    return collections.OrderedDict(
        ("%d단계" % k, c[k]) for k in sorted(c))


def stats(values):
    vals = [v for v in values if v is not None]
    if not vals:
        return {"min": None, "max": None, "mean": None, "distribution": {}}
    return {"min": min(vals), "max": max(vals),
            "mean": round(sum(vals) / len(vals), 4),
            "distribution": dist(vals)}


def target_info(uniq, strat, sel, figs, rel):
    """목표 분자 정보를 여러 산출물에서 찾는다.

    한 곳에만 기대지 않는다. 물질에 따라 어느 파일에 들어가는지가 다르다.
    """
    smiles = (uniq.get("target_canonical_smiles")
              or strat.get("target_canonical_smiles")
              or sel.get("target_canonical_smiles"))
    inchikey = strat.get("target_inchikey")
    formula = mw = None
    raw_figs = figs.get("figures") or {}
    items = (raw_figs.values() if isinstance(raw_figs, dict) else raw_figs)
    for f in items:
        if not isinstance(f, dict):
            continue
        d = f.get("data") or {}
        if d.get("canonical_smiles"):
            smiles = smiles or d.get("canonical_smiles")
            inchikey = inchikey or d.get("inchikey")
            formula = formula or d.get("molecular_formula")
            mw = mw if mw is not None else d.get("molecular_weight")
            break
    return {"canonical_smiles": smiles, "inchikey": inchikey,
            "molecular_formula": formula, "molecular_weight": mw,
            "source_file": "%s/unique_routes.json" % rel}


def route_entry(ranking, route_id, routes_by_id, role):
    """대표 경로 한 건을 순위표와 경로 자료에서 꺼낸다."""
    if not route_id:
        return {"route_id": None, "role": role,
                "reason": "선정 결과에 이 자리의 경로가 없다"}
    r = next((x for x in ranking if x.get("route_id") == route_id), {})
    src = routes_by_id.get(route_id, {})
    out = {
        "route_id": route_id,
        "role": role,
        "original_rank": num(r.get("original_rank"), int),
        "mcda_rank": num(r.get("rank"), int),
        "mcda_total_score": num(r.get("total_score")),
        "strategy_cluster_id": r.get("strategy_cluster_id") or None,
        "strategy_name": r.get("strategy_name") or None,
        "total_reaction_count": num(r.get("total_reaction_count"), int),
        "longest_linear_sequence": num(r.get("longest_linear_sequence"), int),
    }
    out["starting_materials"] = src.get("starting_materials") or []
    out["reactions"] = [
        {"forward_step": s.get("forward_step"),
         "reaction_id": s.get("unique_reaction_id") or s.get("reaction_id"),
         "reaction_smiles": s.get("forward_reaction_smiles")
                            or s.get("reaction_smiles")}
        for s in (src.get("steps") or src.get("reactions") or [])
    ]
    return out


def build_summary(IN, OUT, rel):
    uniq = load(os.path.join(OUT, "unique_routes.json"), {}) or {}
    norm = load(os.path.join(OUT, "normalized_routes.json"), {}) or {}
    dedup = load(os.path.join(OUT, "deduplication_summary.json"), {}) or {}
    reg = load(os.path.join(OUT, "reaction_registry.json"), {}) or {}
    strat = load(os.path.join(OUT, "strategy_clusters.json"), {}) or {}
    clus = load(os.path.join(OUT, "route_clusters.json"), {}) or {}
    sel = load(os.path.join(OUT, "selected_routes.json"), {}) or {}
    dec = load(os.path.join(OUT, "representative_route_decision.json"), {}) or {}
    review = load(os.path.join(OUT, "chemical_review_notes.json"), {}) or {}
    pareto = load(os.path.join(OUT, "pareto_analysis.json"), {}) or {}
    sens = load(os.path.join(OUT, "sensitivity_summary.json"), {}) or {}
    score = load(os.path.join(OUT, "scoring_breakdown.json"), {}) or {}
    bonds = load(os.path.join(OUT, "bond_change_analysis.json"), {}) or {}
    yscr = load(os.path.join(OUT, "yield_model_candidate_reactions.json"), {}) or {}
    figs = load(os.path.join(OUT, "figure_manifest.json"), {}) or {}
    asum = load(os.path.join(IN, "raw", "aizynth_summary.json"), {}) or {}
    aall = load(os.path.join(IN, "raw", "aizynth_routes_all.json"), {}) or {}

    ranking = rows(os.path.join(OUT, "route_ranking.csv"))
    routes = uniq.get("routes") or norm.get("routes") or []
    routes_by_id = {r.get("route_id"): r for r in routes if isinstance(r, dict)}

    st = asum.get("statistics") or {}
    counts = collections.OrderedDict([
        ("mcts_routes_explored", st.get("number_of_nodes")
                                 or st.get("nodes") or None),
        ("mcts_solved_routes", asum.get("solved_leaf_node_count")),
        ("routes_exported_by_model", asum.get("route_count_exported")
                                     or aall.get("route_count")),
        ("input_route_count", dedup.get("original_route_count")),
        ("exact_duplicate_count", dedup.get("exact_duplicate_count")),
        ("unique_route_count", dedup.get("unique_route_count")
                               or uniq.get("unique_route_count")),
        ("excluded_route_count", dedup.get("excluded_by_validation_count")),
        ("evaluated_route_count", len(ranking) or None),
        ("count_identity_expression", dedup.get("count_identity_expression")),
        ("count_identity_holds", dedup.get("count_identity_holds")),
    ])

    tot = [num(r.get("total_reaction_count"), int) for r in ranking]
    lls = [num(r.get("longest_linear_sequence"), int) for r in ranking]
    length = {"total_reaction_count": stats(tot),
              "longest_linear_sequence": stats(lls),
              "all_routes_linear": bool(tot and lls and tot == lls),
              "note": "전체 반응 단계 수와 LLS 는 다른 지표다. 두 값이 같다면 "
                      "모든 경로가 선형이라는 뜻이다."}

    prov = {
        "aizynth_run_id": aall.get("run_id"),
        "routes_file": "raw/aizynth_routes_all.json",
        "routes_file_sha256": sha(os.path.join(IN, "raw",
                                               "aizynth_routes_all.json")),
        "summary_file": "raw/aizynth_summary.json",
        "summary_file_sha256": sha(os.path.join(IN, "raw",
                                                "aizynth_summary.json")),
        "expansion_policy": asum.get("selected_expansion_policy"),
        "stock": asum.get("selected_stock"),
        "seed": asum.get("seed"),
        "limits": asum.get("limits"),
        "target_in_selected_stock_before_search":
            asum.get("target_in_selected_stock_before_search"),
        "exclude_target_from_stock": asum.get("exclude_target_from_stock"),
    }

    # 그림 목록은 dict({"figure_01": {...}}) 로 올 때도 있고 list 로 올 때도
    # 있다. 둘 다 받는다.
    raw_figs = figs.get("figures") or {}
    if isinstance(raw_figs, dict):
        pairs = sorted(raw_figs.items())
    else:
        pairs = [("figure_%02d" % i, f) for i, f in enumerate(raw_figs, 1)]
    fig_ref = collections.OrderedDict()
    for key, f in pairs:
        if not isinstance(f, dict):
            continue
        fp = f.get("path") or f.get("file") or f.get("image_path") or ""
        fig_ref[key] = {
            "file": ("%s/figures/%s" % (rel, os.path.basename(fp))
                     if fp and "/" not in fp else fp),
            "title": f.get("title") or f.get("caption"),
            "priority": f.get("priority") or "normal"}

    summary = collections.OrderedDict([
        ("generated_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        ("phase", PHASE),
        ("target_molecule", target_info(uniq, strat, sel, figs, rel)),
        ("route_counts", counts),
        ("strategy_cluster_count", strat.get("strategy_cluster_count")),
        ("strategy_clusters", strat.get("clusters") or []),
        ("unique_reaction_count", reg.get("unique_reaction_count")),
        ("total_step_count", reg.get("total_step_count")),
        ("reaction_class_distribution", reg.get("reaction_class_distribution")),
        ("named_reaction_candidate_distribution",
         reg.get("named_reaction_candidate_distribution")),
        ("protecting_group_action_distribution",
         reg.get("protecting_group_action_distribution")),
        ("atom_mapping_available_count",
         bonds.get("atom_mapping_available_count")),
        ("route_length_statistics", length),
        ("clustering", {
            "performed": clus.get("clustering_performed"),
            "cluster_count": clus.get("cluster_count"),
            "linkage_method": clus.get("linkage_method"),
            "threshold": clus.get("threshold"),
            "threshold_source": clus.get("threshold_source"),
            "agreement_with_strategy_classification":
                clus.get("agreement_with_strategy_classification")}),
        ("chemical_review", {
            "status_counts": review.get("status_counts"),
            "review_aspect_counts": review.get("review_aspect_counts"),
            "supported_status_assigned": False,
            "note": "실험 근거나 문헌 검증을 하지 않았으므로 supported 상태를 "
                    "부여하지 않았다."}),
        ("selected_primary_route",
         route_entry(ranking, (sel.get("primary_route") or {}).get("route_id")
                     if isinstance(sel.get("primary_route"), dict)
                     else sel.get("primary_route"),
                     routes_by_id, "primary")),
        ("selected_alternative_route",
         route_entry(ranking,
                     (sel.get("alternative_route") or {}).get("route_id")
                     if isinstance(sel.get("alternative_route"), dict)
                     else sel.get("alternative_route"),
                     routes_by_id, "alternative")),
        ("selected_research_route",
         route_entry(ranking, (sel.get("research_route") or {}).get("route_id")
                     if isinstance(sel.get("research_route"), dict)
                     else sel.get("research_route"),
                     routes_by_id, "research")),
        ("ranking_methodology", {
            "criteria": score.get("criteria"),
            "weight_sum": score.get("weight_sum"),
            "normalization": score.get("normalization"),
            "missing_value_policy": score.get("missing_value_policy"),
            "non_contributing_metrics": score.get("non_contributing_metrics"),
            "weight_notice": score.get("weight_notice")}),
        ("sensitivity_analysis", {
            "seed": sens.get("seed"),
            "scenario_count": len(sens.get("scenarios") or []),
            "top1_frequency": sens.get("top1_frequency"),
            "distinct_scenario_top1_count":
                sens.get("distinct_scenario_top1_count"),
            "rank_correlations_vs_baseline":
                sens.get("rank_correlations_vs_baseline")}),
        ("pareto_analysis", {
            "performed": pareto.get("analysis_performed"),
            "objectives_used": pareto.get("objectives_used"),
            "pareto_front_size": pareto.get("pareto_front_size"),
            "pareto_front_route_ids": pareto.get("pareto_front_route_ids")}),
        ("yield_domain_screening", {
            "status_counts": yscr.get("status_counts"),
            "candidate_count": yscr.get("candidate_count"),
            "candidate_reaction_ids": yscr.get("candidate_reaction_ids"),
            "model_domain": yscr.get("model_domain"),
            "notices": yscr.get("notices")}),
        ("phase1_route_comparison", {
            "phase1_route_id": dec.get("phase1_route_id"),
            "phase2_primary_route_id": dec.get("primary_route_id"),
            "same_as_phase1": dec.get("same_as_phase1"),
            "phase1_route_mcda_rank": dec.get("phase1_route_mcda_rank"),
            "phase1_route_new_role": dec.get("phase1_route_new_role")}),
        ("figure_references", fig_ref),
        ("data_provenance", prov),
    ])

    summary["key_findings"] = findings(summary)
    summary["limitations"] = limits(summary, asum)
    return summary


def findings(s):
    """숫자에서 바로 나오는 사실만 적는다. 해석은 보고서가 한다."""
    out = []
    c = s["route_counts"]
    if c.get("input_route_count") is not None:
        out.append("모델이 내보낸 경로 %s개 가운데 구조적 완전 중복은 %s개였다. "
                   "서로 다른 합성 경로 %s개가 분석에 들어갔다."
                   % (c.get("input_route_count"), c.get("exact_duplicate_count"),
                      c.get("unique_route_count")))
    if s.get("unique_reaction_count") is not None:
        out.append("고유 반응은 %s종이고 전체 반응 단계는 %s개다. 경로 수와 "
                   "반응 수는 다른 값이다."
                   % (s["unique_reaction_count"], s.get("total_step_count")))
    if s.get("strategy_cluster_count") is not None:
        out.append("합성 전략군은 구조 서명 기준으로 %s개 군으로 나뉘었다."
                   % s["strategy_cluster_count"])
    p = s.get("selected_primary_route") or {}
    if p.get("route_id"):
        out.append("대표 경로는 %s이며 MCDA 순위 %s위, 총점 %s, 반응 %s단계다. "
                   "이것은 모델 점수에 따른 순위이며 실험으로 확인한 "
                   "최적 경로가 아니다."
                   % (p["route_id"], p.get("mcda_rank"),
                      p.get("mcda_total_score"), p.get("total_reaction_count")))
    y = s.get("yield_domain_screening") or {}
    if y.get("candidate_count") is not None:
        out.append("수율 모델의 적용 범위에 드는 후보 반응은 %s개다. "
                   "후보라는 것은 적용 범위 판정을 더 해 볼 수 있다는 뜻이지 "
                   "수율을 안다는 뜻이 아니다." % y["candidate_count"])
    r = s.get("chemical_review") or {}
    if r.get("status_counts"):
        out.append("화학적 검토 상태 분포는 %s다. supported 상태는 하나도 "
                   "부여하지 않았다."
                   % json.dumps(r["status_counts"], ensure_ascii=False))
    return out


def limits(s, asum):
    out = []
    c = s["route_counts"]
    lim = (asum.get("limits") or {})
    exported = c.get("routes_exported_by_model")
    if exported is not None and exported == lim.get("max_routes"):
        out.append("모델이 내보낸 경로는 %s개로 상한에 걸렸다. MCTS 가 해결한 "
                   "경로 전체를 분석한 것이 아니다." % exported)
    out.append("경로 순위는 모델 점수와 계산 지표로 매긴 것이다. 실험 수율, "
               "비용, 공정 안전성은 들어 있지 않다.")
    out.append("반응이 실제 조건에서 진행되는지, 위치선택성과 입체선택성이 "
               "어떻게 되는지는 확인하지 않았다.")
    out.append("재고 기록에 있다는 것이 실제 구매 가능을 뜻하지 않는다.")
    if not (s.get("reaction_class_distribution") or {}):
        out.append("반응 분류 결과가 비어 있다. 이 물질의 반응이 분류기가 "
                   "아는 범주에 들지 않았다는 뜻이며, 분류 없이 이어서 "
                   "분석했다.")
    cl = s.get("clustering") or {}
    if cl.get("performed") is False:
        out.append("경로 군집화를 수행하지 않았다. 사유는 "
                   "route_clusters.json 에 적혀 있다.")
    return out


def build_evidence(s, rel):
    """보고서가 인용할 수 있는 수치와 출처를 잇는다."""
    ev = []

    def add(claim, value, unit, src, field, note, rid=None, xid=None):
        if value is None:
            return
        ev.append(collections.OrderedDict([
            ("evidence_id", "EV%03d" % (len(ev) + 1)),
            ("claim_type", claim), ("verified_value", value), ("unit", unit),
            ("source_file", "%s/%s" % (rel, src)), ("source_field", field),
            ("route_id", rid), ("reaction_id", xid),
            ("verification_status", "verified"), ("note", note)]))

    c = s["route_counts"]
    add("route_count", c.get("input_route_count"), "경로 수",
        "deduplication_summary.json", "original_route_count",
        "분석에 입력된 경로 수다. 반응 수가 아니다.")
    add("route_count", c.get("unique_route_count"), "경로 수",
        "deduplication_summary.json", "unique_route_count",
        "구조적 완전 중복을 뺀 고유 경로 수다.")
    add("route_count", c.get("mcts_solved_routes"), "경로 수",
        "../raw/aizynth_summary.json", "solved_leaf_node_count",
        "MCTS 가 재고에서 완성한 말단 노드 수다. 내보낸 경로 수와 다를 수 있다.")
    add("reaction_count", s.get("unique_reaction_count"), "반응 종류",
        "reaction_registry.json", "unique_reaction_count",
        "고유 반응 수다. 경로 수와 섞어 쓰지 않는다.")
    add("reaction_count", s.get("total_step_count"), "반응 단계",
        "reaction_registry.json", "total_step_count",
        "모든 경로의 반응 단계를 합한 수다.")
    add("cluster_count", s.get("strategy_cluster_count"), "전략군",
        "strategy_clusters.json", "strategy_cluster_count",
        "구조 서명으로 나눈 합성 전략군 수다.")
    cl = s.get("clustering") or {}
    add("cluster_count", cl.get("cluster_count"), "군집",
        "route_clusters.json", "cluster_count",
        "유사도 기반 계층 군집 수다. 전략군 수와 다른 값이다.")
    p = s.get("selected_primary_route") or {}
    add("score", p.get("mcda_total_score"), "MCDA 총점",
        "route_ranking.csv", "total_score",
        "모델 점수와 계산 지표로 매긴 값이다. 수율도 성공 확률도 아니다.",
        rid=p.get("route_id"))
    add("step_count", p.get("total_reaction_count"), "반응 단계",
        "route_ranking.csv", "total_reaction_count",
        "대표 경로의 반응 단계 수다.", rid=p.get("route_id"))
    y = s.get("yield_domain_screening") or {}
    add("count", y.get("candidate_count"), "반응 수",
        "yield_model_candidate_reactions.json", "candidate_count",
        "수율 모델 적용 범위 후보 반응 수다. 수율 값이 아니다.")
    length = s.get("route_length_statistics") or {}
    tr = length.get("total_reaction_count") or {}
    add("step_count", tr.get("max"), "반응 단계",
        "route_ranking.csv", "total_reaction_count (최대)",
        "가장 긴 경로의 반응 단계 수다.")

    return collections.OrderedDict([
        ("generated_at", s["generated_at"]),
        ("purpose", "보고서에서 인용할 수 있는 수치와 그 출처를 연결한다. "
                    "여기에 없는 수치는 인용하지 않는다."),
        ("claim_type_cautions", {
            "route_count": "경로 수를 반응 수로 바꿔 쓰지 않는다.",
            "reaction_count": "고유 반응 수와 전체 반응 단계 수를 구분한다.",
            "score": "MCDA 총점은 수율도 성공 확률도 아니다.",
            "cluster_count": "전략군 수와 유사도 군집 수는 다른 값이다.",
            "count": "적용 범위 후보 수는 수율 값이 아니다."}),
        ("evidence_count", len(ev)),
        ("evidence", ev),
    ])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-dir", required=True,
                    help="원시 결과 폴더 (raw/ 의 부모)")
    ap.add_argument("--output-dir", required=True,
                    help="route_analysis 폴더")
    a = ap.parse_args(argv)

    IN = os.path.abspath(a.input_dir)
    OUT = os.path.abspath(a.output_dir)
    rel = os.path.basename(OUT.rstrip(os.sep)) or "route_analysis"

    s = build_summary(IN, OUT, rel)
    e = build_evidence(s, rel)

    for name, obj in (("phase2_summary.json", s),
                      ("report_evidence.json", e)):
        io.open(os.path.join(OUT, name), "w", encoding="utf-8",
                newline="\n").write(json.dumps(obj, ensure_ascii=False,
                                               indent=1))
        print("  저장: %s" % name)
    print("  경로 %s개, 고유 반응 %s종, 전략군 %s개, 근거 %d건"
          % (s["route_counts"].get("unique_route_count"),
             s.get("unique_reaction_count"),
             s.get("strategy_cluster_count"), e["evidence_count"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
