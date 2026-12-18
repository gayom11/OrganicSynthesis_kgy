# -*- coding: utf-8 -*-
"""Pareto 최적 경로 분석.

단일 종합 점수의 한계를 보완하려고 다목적 평가를 수행한다.
Pareto front 는 쓰인 목적 변수에 의존한다.

서로 높은 상관을 가진 목적 변수를 중복해서 쓰지 않는다.
모든 경로에서 값이 같은 목적 변수는 비교에 쓸 수 없으므로 제외한다.

입력: route_metrics.csv , route_feasibility.csv , route_scoring.csv
출력: pareto_front.csv , pareto_analysis.json , pareto_analysis.md
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict

import routelib as R
import score_routes as S

# 후보 목적 변수. direction 은 '좋은 방향'이다.
CANDIDATE_OBJECTIVES = [
    ("total_reaction_count", "minimize", "반응 단계 수"),
    ("longest_linear_sequence", "minimize", "최장 선형 합성 단계 수(LLS)"),
    ("largest_sm_heavy_atom_fraction_of_target", "minimize",
     "가장 큰 출발물질이 목표 분자에서 차지하는 비율 (출발물질 복잡성)"),
    ("sm_sa_score_max", "minimize", "출발물질 합성 접근성 점수 최대값"),
    ("severity_weighted_findings_per_step", "minimize",
     "단계당 검토 요인 심각도 가중 합 (낮을수록 타당성 근거가 깨끗하다)"),
    ("non_core_step_count", "minimize", "핵심 골격 형성과 무관한 단계 수"),
]

REDUNDANCY_THRESHOLD = 0.9


def dominates(a, b, objectives):
    """a 가 b 를 지배하는가. 모든 목적에서 같거나 낫고 하나 이상에서 더 나아야 한다."""
    better_somewhere = False
    for key, direction in objectives:
        x, y = a.get(key), b.get(key)
        if x is None or y is None:
            return False
        if direction == "minimize":
            if x > y:
                return False
            if x < y:
                better_somewhere = True
        else:
            if x < y:
                return False
            if x > y:
                better_somewhere = True
    return better_somewhere


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="Pareto 최적 경로 분석")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    out = args.output_dir
    metrics_rows = S.read_csv_rows(os.path.join(out, "route_metrics.csv"))
    feas_rows = S.read_csv_rows(os.path.join(out, "route_feasibility.csv"))
    strat_rows = S.read_csv_rows(os.path.join(out, "strategy_summary.csv"))
    validation = R.read_json(os.path.join(out, "route_validation.json"))
    variables = S.build_variables(metrics_rows, feas_rows, strat_rows, validation)
    scoring = {r["route_id"]: r
               for r in S.read_csv_rows(os.path.join(out, "route_scoring.csv"))}

    ids = [rid for rid, v in variables.items()
           if not [k for k, val in v["_prefilter"].items() if val is False]]

    # --- 목적 변수 선별 ---------------------------------------------------
    selection_log = []
    usable = []
    for key, direction, desc in CANDIDATE_OBJECTIVES:
        vals = [variables[r].get(key) for r in ids]
        known = [v for v in vals if v is not None]
        missing = len(vals) - len(known)
        distinct = len(set(known))
        if not known:
            selection_log.append(OrderedDict([
                ("variable", key), ("used", False),
                ("reason", "값이 모두 결측이다")]))
            continue
        if distinct <= 1:
            selection_log.append(OrderedDict([
                ("variable", key), ("used", False),
                ("reason", "모든 경로에서 값이 같아 비교에 쓸 수 없다 (값 %s)"
                 % known[0])]))
            continue
        if missing > 0:
            selection_log.append(OrderedDict([
                ("variable", key), ("used", False),
                ("reason", "결측 경로가 %d개 있어 지배 관계를 판정할 수 없다" % missing)]))
            continue
        usable.append((key, direction, desc))

    # 상관이 높은 목적 변수는 한 front 안에서 하나만 쓴다.
    # 다만 어느 쪽을 남기느냐에 따라 front 가 달라지므로, 완전히 겹치는
    # 변수는 '맞바꾼' 목적 집합도 따로 평가해 둘 다 보여 준다.
    from scipy.stats import spearmanr
    kept = []
    collinear = []          # (버린 변수, 남긴 변수, rho)
    for key, direction, desc in usable:
        redundant_with = None
        for kkey, _, _ in kept:
            a = [variables[r][key] for r in ids]
            b = [variables[r][kkey] for r in ids]
            if len(set(a)) < 2 or len(set(b)) < 2:
                continue
            rho, _ = spearmanr(a, b)
            if abs(float(rho)) >= REDUNDANCY_THRESHOLD:
                redundant_with = (kkey, float(rho))
                break
        if redundant_with:
            collinear.append((key, direction, desc, redundant_with[0],
                              redundant_with[1]))
            selection_log.append(OrderedDict([
                ("variable", key), ("used", False),
                ("reason", "`%s` 와 Spearman rho=%.3f 로 거의 같은 정보를 담아 "
                 "기본 목적 집합에서는 중복 사용하지 않았다. 대신 이 변수를 "
                 "맞바꾼 대안 목적 집합을 따로 평가했다."
                 % (redundant_with[0], redundant_with[1]))]))
        else:
            kept.append((key, direction, desc))
            selection_log.append(OrderedDict([
                ("variable", key), ("used", True), ("direction", direction),
                ("description", desc), ("reason", "독립적인 목적 변수로 채택")]))

    objectives = [(k, d) for k, d, _ in kept]

    def front_for(objs):
        """주어진 목적 집합의 non-dominated 경로와 지배 관계를 구한다."""
        p_ = {r: {k: variables[r][k] for k, _ in objs} for r in ids}
        dom = {r: [] for r in ids}
        for a_ in ids:
            for b_ in ids:
                if a_ == b_:
                    continue
                if dominates(p_[b_], p_[a_], objs):
                    dom[a_].append(b_)
        return [r for r in ids if not dom[r]], dom

    # 대안 목적 집합: 완전히 겹치는 변수를 맞바꾼 경우
    alternative_sets = []
    for key, direction, desc, replaced, rho in collinear:
        objs = [(k, d) for k, d in objectives if k != replaced]
        objs.append((key, direction))
        f_, _ = front_for(objs)
        alternative_sets.append(OrderedDict([
            ("swapped_in", key),
            ("swapped_out", replaced),
            ("spearman_rho", round(rho, 4)),
            ("objectives", [k for k, _ in objs]),
            ("pareto_front_size", len(f_)),
            ("pareto_front_route_ids", sorted(f_)),
            ("note", "`%s` 대신 `%s` 를 목적 변수로 썼을 때의 front" % (replaced, key)),
        ]))
    if len(objectives) < 2:
        R.write_json(os.path.join(out, "pareto_analysis.json"), OrderedDict([
            ("generated_at", R.utc_now()),
            ("analysis_performed", False),
            ("reason", "독립적인 목적 변수가 2개 미만이라 다목적 분석을 "
                       "수행하지 않았다"),
            ("objective_selection_log", selection_log),
        ]))
        R.write_csv(os.path.join(out, "pareto_front.csv"), [])
        with open(os.path.join(out, "pareto_analysis.md"), "w",
                  encoding="utf-8") as fh:
            fh.write("# Pareto 최적 경로 분석\n\n독립적인 목적 변수가 2개 미만이라 "
                     "분석을 수행하지 않았다.\n")
        print("독립적인 목적 변수가 부족해 Pareto 분석을 수행하지 않았다.")
        return 0

    # --- 지배 관계 --------------------------------------------------------
    front, dominated_by = front_for(objectives)
    # 모든 목적 집합에서 Pareto 최적인 경로 (목적 변수 선택에 덜 민감하다)
    union_front = set(front)
    robust_front = set(front)
    for a_ in alternative_sets:
        union_front |= set(a_["pareto_front_route_ids"])
        robust_front &= set(a_["pareto_front_route_ids"])

    rows = []
    for r in ids:
        row = OrderedDict([
            ("route_id", r),
            ("is_pareto_optimal", r in front),
            ("dominated_by_count", len(dominated_by[r])),
            ("dominated_by", ";".join(sorted(dominated_by[r])[:8])),
            ("mcda_rank", int(scoring[r]["rank"]) if r in scoring else None),
            ("mcda_total_score", float(scoring[r]["total_score"])
             if r in scoring and scoring[r]["total_score"] else None),
            ("strategy_cluster_id", variables[r]["_cluster"]),
            ("strategy_name", variables[r]["_strategy"]),
        ])
        for k, _ in objectives:
            row["obj_" + k] = variables[r][k]
        rows.append(row)
    rows.sort(key=lambda x: (not x["is_pareto_optimal"], x["mcda_rank"] or 999))
    R.write_csv(os.path.join(out, "pareto_front.csv"), rows)

    # --- 질문에 대한 답 ---------------------------------------------------
    by_steps = sorted(ids, key=lambda r: variables[r]["total_reaction_count"])
    shortest = [r for r in ids
                if variables[r]["total_reaction_count"] ==
                variables[by_steps[0]]["total_reaction_count"]]
    mcda_top = min(ids, key=lambda r: int(scoring[r]["rank"]))
    # 단계가 더 길지만 출발물질·타당성에서 유리한 경로
    longer_but_better = []
    sm_key = "largest_sm_heavy_atom_fraction_of_target"
    for r in front:
        if variables[r]["total_reaction_count"] > \
                variables[by_steps[0]]["total_reaction_count"]:
            if sm_key in dict(objectives) or any(k == sm_key for k, _ in objectives):
                if variables[r][sm_key] < min(variables[s][sm_key] for s in shortest):
                    longer_but_better.append(r)

    answers = OrderedDict([
        ("shortest_routes", shortest),
        ("shortest_route_is_pareto_optimal",
         all(r in front for r in shortest) if shortest else None),
        ("shortest_route_also_best_elsewhere",
         OrderedDict((r, OrderedDict((k, variables[r][k]) for k, _ in objectives))
                     for r in shortest)),
        ("mcda_top1_route", mcda_top),
        ("mcda_top1_is_pareto_optimal", mcda_top in front),
        ("longer_but_better_on_other_objectives", longer_but_better),
    ])

    doc = OrderedDict()
    doc["generated_at"] = R.utc_now()
    doc["analysis_performed"] = True
    doc["route_count"] = len(ids)
    doc["objective_selection_log"] = selection_log
    doc["objectives_used"] = [OrderedDict([("variable", k), ("direction", d),
                                           ("description", desc)])
                              for k, d, desc in kept]
    doc["redundancy_threshold"] = REDUNDANCY_THRESHOLD
    doc["pareto_front_size"] = len(front)
    doc["pareto_front_route_ids"] = sorted(front)
    doc["collinear_objective_pairs"] = [
        OrderedDict([("variable", k), ("collinear_with", rep),
                     ("spearman_rho", round(rho, 4))])
        for k, _, _, rep, rho in collinear]
    doc["alternative_objective_sets"] = alternative_sets
    doc["pareto_front_union_across_objective_sets"] = sorted(union_front)
    doc["pareto_front_robust_across_objective_sets"] = sorted(robust_front)
    doc["questions"] = answers
    doc["notices"] = [
        "Pareto front 는 쓰인 목적 변수에 의존한다. 목적 변수를 바꾸면 front 도 "
        "달라진다.",
        "지배 관계는 비교 가능한 목적 변수가 모두 갖춰진 경로끼리만 판정했다.",
        "Pareto 최적은 '다른 경로에 모든 면에서 밀리지 않는다'는 뜻이며 실험적 "
        "우수성을 뜻하지 않는다.",
    ]
    R.write_json(os.path.join(out, "pareto_analysis.json"), doc)

    lines = ["# Pareto 최적 경로 분석", "",
             "생성 시각: %s" % doc["generated_at"], "",
             "## 목적 변수 선별", "",
             "| 변수 | 채택 | 사유 |", "|---|---|---|"]
    for s in selection_log:
        lines.append("| `%s` | %s | %s |"
                     % (s["variable"], "예" if s["used"] else "아니오", s["reason"]))
    lines += ["", "채택한 목적 변수 %d개:" % len(kept), ""]
    for k, d, desc in kept:
        lines.append("- `%s` (%s) — %s" % (k, d, desc))
    lines += ["", "서로 Spearman |rho| >= %.2f 인 변수는 하나만 남겼다."
              % REDUNDANCY_THRESHOLD, "",
              "## Pareto front", "",
              "- 분석 대상 경로: %d개" % len(ids),
              "- Pareto 최적(non-dominated) 경로: **%d개**" % len(front),
              "- 경로 ID: %s" % ", ".join(sorted(front)), "",
              "## 주요 질문", "",
              "**가장 짧은 경로가 다른 기준에서도 우수한가?**", ""]
    lines.append("가장 짧은 경로는 %s (%d단계) 이다. 이 경로들이 Pareto 최적인지: %s"
                 % (", ".join(shortest),
                    variables[shortest[0]]["total_reaction_count"],
                    "예" if answers["shortest_route_is_pareto_optimal"] else "아니오"))
    lines += ["", "**단계가 길지만 다른 기준에서 유리한 경로가 있는가?**", ""]
    if longer_but_better:
        lines.append("있다: %s. 단계 수는 더 많지만 출발물질 복잡성이 더 낮아 "
                     "어느 경로에도 완전히 밀리지 않는다."
                     % ", ".join(sorted(longer_but_better)))
    else:
        lines.append("채택한 목적 변수 기준으로는 확인되지 않았다.")
    lines += ["", "**종합 점수 1위와 Pareto 최적이 일치하는가?**", "",
              "종합 점수 1위는 %s 이고, Pareto 최적 여부는 %s 이다."
              % (mcda_top, "예" if mcda_top in front else "아니오"), "",
              "## Pareto 최적 경로 상세", "",
              "| 경로 | 종합 순위 | 전략군 | " +
              " | ".join("`%s`" % k for k, _ in objectives) + " |",
              "|---|---:|---|" + "---:|" * len(objectives)]
    for row in rows:
        if not row["is_pareto_optimal"]:
            continue
        lines.append("| %s | %s | %s | " % (row["route_id"], row["mcda_rank"],
                                            row["strategy_cluster_id"]) +
                     " | ".join(str(row["obj_" + k]) for k, _ in objectives) + " |")
    if alternative_sets:
        lines += ["", "## 목적 변수를 맞바꾼 경우의 front", "",
                  "아래 변수들은 기본 목적 집합의 다른 변수와 거의 완전히 겹쳐 "
                  "함께 쓰지 않았다. 어느 쪽을 쓰느냐에 따라 front 가 달라지므로 "
                  "맞바꾼 결과도 함께 싣는다.", "",
                  "| 넣은 변수 | 뺀 변수 | rho | front 크기 | front 경로 |",
                  "|---|---|---:|---:|---|"]
        for a_ in alternative_sets:
            lines.append("| `%s` | `%s` | %.3f | %d | %s |"
                         % (a_["swapped_in"], a_["swapped_out"],
                            a_["spearman_rho"], a_["pareto_front_size"],
                            ", ".join(a_["pareto_front_route_ids"][:12])))
        lines += ["",
                  "- 모든 목적 집합의 front 합집합: %s"
                  % ", ".join(doc["pareto_front_union_across_objective_sets"]),
                  "- 모든 목적 집합에서 공통으로 Pareto 최적: %s"
                  % (", ".join(doc["pareto_front_robust_across_objective_sets"])
                     or "없음"), ""]
    lines += ["", "## 해석상 주의", ""]
    for n in doc["notices"]:
        lines.append("- %s" % n)
    lines.append("")
    with open(os.path.join(out, "pareto_analysis.md"), "w",
              encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print("목적 변수 %d개 채택: %s" % (len(kept), ", ".join(k for k, _, _ in kept)))
    for s in selection_log:
        if not s["used"]:
            print("  제외 `%s`: %s" % (s["variable"], s["reason"]))
    print("Pareto 최적 경로 %d개: %s" % (len(front), ", ".join(sorted(front))))
    for a_ in alternative_sets:
        print("  대안 목적 집합 (`%s` <- `%s`): front %d개 %s"
              % (a_["swapped_out"], a_["swapped_in"], a_["pareto_front_size"],
                 ", ".join(a_["pareto_front_route_ids"][:10])))
    print("모든 목적 집합 공통 Pareto 최적: %s"
          % (", ".join(doc["pareto_front_robust_across_objective_sets"]) or "없음"))
    print("종합 1위 %s 의 Pareto 최적 여부: %s"
          % (mcda_top, "예" if mcda_top in front else "아니오"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
