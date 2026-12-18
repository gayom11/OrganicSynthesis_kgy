# -*- coding: utf-8 -*-
"""평가 가중치 민감도 분석.

대표 경로가 임의로 정한 가중치에 지나치게 의존하는지 확인한다.
Top-1 선정 빈도를 실제 합성 성공 확률로 해석하지 않는다.

입력: route_metrics.csv 등 (score_routes 와 같은 입력)
출력: ranking_sensitivity.csv , scenario_rankings.csv ,
      sensitivity_summary.json , sensitivity_analysis.md
"""
from __future__ import annotations

import argparse
import os
import random
from collections import OrderedDict, Counter

import routelib as R
import score_routes as S

# 18절의 시나리오. 각 시나리오의 합계는 100% 이다.
SCENARIOS = OrderedDict([
    ("balanced", {"label": "균형형",
                  "weights": {"route_length": 25, "starting_materials": 20,
                              "chemical_feasibility": 25, "synthetic_strategy": 15,
                              "model_score": 10, "data_completeness": 5},
                  "note": "17절에서 정의한 기본 설정안"}),
    ("efficiency", {"label": "합성 효율 중심",
                    "weights": {"route_length": 40, "starting_materials": 20,
                                "chemical_feasibility": 20, "synthetic_strategy": 10,
                                "model_score": 5, "data_completeness": 5},
                    "note": "단계 수를 가장 중요하게 본다"}),
    ("feasibility", {"label": "타당성 중심",
                     "weights": {"route_length": 15, "starting_materials": 15,
                                 "chemical_feasibility": 40, "synthetic_strategy": 15,
                                 "model_score": 10, "data_completeness": 5},
                     "note": "화학적 타당성 근거를 가장 중요하게 본다"}),
    ("starting_material", {"label": "출발물질 중심",
                           "weights": {"route_length": 20, "starting_materials": 40,
                                       "chemical_feasibility": 20,
                                       "synthetic_strategy": 10,
                                       "model_score": 5, "data_completeness": 5},
                           "note": "출발물질 확보 난이도를 가장 중요하게 본다"}),
    # 아래 시나리오는 분석 중 발견한 지표 중복에 대응하려고 추가했다.
    ("redundancy_corrected", {
        "label": "중복 보정형",
        "weights": {"route_length": 30, "starting_materials": 22,
                    "chemical_feasibility": 28, "synthetic_strategy": 15,
                    "model_score": 0, "data_completeness": 5},
        "note": ("AiZynthFinder 원본 점수가 단계 수와 Spearman rho=1.00 으로 "
                 "완전히 겹치는 것을 확인해, 그 가중치를 0으로 두고 나머지에 "
                 "비례 배분했다")}),
])


def weighted_criteria(weights_percent):
    """가중치를 바꾼 기준 목록을 만든다."""
    crits = []
    for c in S.CRITERIA:
        c2 = dict(c)
        c2["weight"] = weights_percent[c["key"]] / 100.0
        crits.append(c2)
    return crits


def rank_from_scores(detail, variables):
    ranked = sorted(detail.values(),
                    key=lambda d: (-(d["total_score"] if d["total_score"] is not None
                                     else -1),
                                   variables[d["route_id"]]["_original_rank"]))
    rank_of = {}
    prev_score, prev_rank = None, 0
    for i, d in enumerate(ranked, start=1):
        s = d["total_score"]
        if prev_score is not None and s is not None and abs(s - prev_score) < 1e-12:
            rank_of[d["route_id"]] = prev_rank
        else:
            rank_of[d["route_id"]] = i
            prev_rank = i
            prev_score = s
    return rank_of, [d["route_id"] for d in ranked]


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="가중치 민감도 분석")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--samples", type=int, default=2000,
                    help="Monte Carlo 가중치 표본 수")
    ap.add_argument("--perturbation", type=float, default=0.5,
                    help="기본 가중치 대비 최대 변동 비율 (0.5 = ±50%%)")
    args = ap.parse_args(argv)

    out = args.output_dir
    metrics_rows = S.read_csv_rows(os.path.join(out, "route_metrics.csv"))
    feas_rows = S.read_csv_rows(os.path.join(out, "route_feasibility.csv"))
    strat_rows = S.read_csv_rows(os.path.join(out, "strategy_summary.csv"))
    validation = R.read_json(os.path.join(out, "route_validation.json"))
    variables = S.build_variables(metrics_rows, feas_rows, strat_rows, validation)

    # 사전 통과 기준 적용 (score_routes 와 같은 규칙)
    pool_ids = [rid for rid, v in variables.items()
                if not [k for k, val in v["_prefilter"].items() if val is False]]
    pool = OrderedDict((rid, variables[rid]) for rid in pool_ids)

    # --- 시나리오별 순위 --------------------------------------------------
    scenario_ranks = OrderedDict()
    scenario_scores = OrderedDict()
    for key, sc in SCENARIOS.items():
        assert abs(sum(sc["weights"].values()) - 100) < 1e-9, \
            "시나리오 %s 의 가중치 합이 100이 아니다" % key
        detail, _ = S.score(pool, weighted_criteria(sc["weights"]))
        rank_of, order = rank_from_scores(detail, variables)
        scenario_ranks[key] = rank_of
        scenario_scores[key] = {r: detail[r]["total_score"] for r in detail}

    baseline = "balanced"
    base_rank = scenario_ranks[baseline]

    # 순위 상관
    from scipy.stats import spearmanr, kendalltau
    correlations = []
    for key in SCENARIOS:
        if key == baseline:
            continue
        a = [base_rank[r] for r in pool_ids]
        b = [scenario_ranks[key][r] for r in pool_ids]
        rho, p1 = spearmanr(a, b)
        tau, p2 = kendalltau(a, b)
        correlations.append(OrderedDict([
            ("scenario", key),
            ("label", SCENARIOS[key]["label"]),
            ("spearman_rho_vs_baseline", round(float(rho), 4)),
            ("spearman_p", float(p1)),
            ("kendall_tau_vs_baseline", round(float(tau), 4)),
            ("kendall_p", float(p2)),
            ("top1_route", min(pool_ids, key=lambda r: scenario_ranks[key][r])),
        ]))

    # --- Monte Carlo 가중치 표본 ------------------------------------------
    rng = random.Random(args.seed)
    base_w = SCENARIOS[baseline]["weights"]
    keys = list(base_w.keys())
    mc_rank_lists = {r: [] for r in pool_ids}
    top1 = Counter()
    top3 = Counter()
    top5 = Counter()
    sampled_weights = []
    for _ in range(args.samples):
        w = {}
        for k in keys:
            lo = base_w[k] * (1 - args.perturbation)
            hi = base_w[k] * (1 + args.perturbation)
            w[k] = rng.uniform(lo, hi)
        tot = sum(w.values())
        if tot <= 0:
            continue
        w = {k: v * 100.0 / tot for k, v in w.items()}   # 합계 100 으로 재정규화
        sampled_weights.append(w)
        detail, _ = S.score(pool, weighted_criteria(w))
        rank_of, order = rank_from_scores(detail, variables)
        for r in pool_ids:
            mc_rank_lists[r].append(rank_of[r])
        top1[order[0]] += 1
        for r in order[:3]:
            top3[r] += 1
        for r in order[:5]:
            top5[r] += 1

    n_mc = len(sampled_weights)

    def median(xs):
        xs = sorted(xs)
        n = len(xs)
        if n == 0:
            return None
        return float(xs[n // 2]) if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0

    # --- 집계 -------------------------------------------------------------
    rows = []
    for r in pool_ids:
        rl = mc_rank_lists[r]
        sc_ranks = [scenario_ranks[k][r] for k in SCENARIOS]
        rows.append(OrderedDict([
            ("route_id", r),
            ("baseline_rank", base_rank[r]),
            ("strategy_cluster_id", variables[r]["_cluster"]),
            ("scenario_rank_min", min(sc_ranks)),
            ("scenario_rank_max", max(sc_ranks)),
            ("scenario_rank_range", max(sc_ranks) - min(sc_ranks)),
            ("scenario_rank_mean", round(sum(sc_ranks) / float(len(sc_ranks)), 3)),
            ("mc_rank_mean", round(sum(rl) / float(len(rl)), 3) if rl else None),
            ("mc_rank_median", median(rl)),
            ("mc_rank_min", min(rl) if rl else None),
            ("mc_rank_max", max(rl) if rl else None),
            ("mc_rank_range", (max(rl) - min(rl)) if rl else None),
            ("mc_top1_count", top1.get(r, 0)),
            ("mc_top1_fraction", round(top1.get(r, 0) / float(n_mc), 4) if n_mc else None),
            ("mc_top3_fraction", round(top3.get(r, 0) / float(n_mc), 4) if n_mc else None),
            ("mc_top5_fraction", round(top5.get(r, 0) / float(n_mc), 4) if n_mc else None),
        ]))
        for k in SCENARIOS:
            rows[-1]["rank_" + k] = scenario_ranks[k][r]
    rows.sort(key=lambda x: x["baseline_rank"])
    R.write_csv(os.path.join(out, "ranking_sensitivity.csv"), rows)

    srows = []
    for k, sc in SCENARIOS.items():
        order = sorted(pool_ids, key=lambda r: scenario_ranks[k][r])
        srows.append(OrderedDict([
            ("scenario", k),
            ("label", sc["label"]),
            ("note", sc["note"]),
            ("weights", ";".join("%s=%d" % (a, b)
                                 for a, b in sc["weights"].items())),
            ("top1_route_id", order[0]),
            ("top3_route_ids", ";".join(order[:3])),
            ("top5_route_ids", ";".join(order[:5])),
        ]))
    R.write_csv(os.path.join(out, "scenario_rankings.csv"), srows)

    # 순위 안정성 분류
    def stability_label(row):
        rng_ = row["mc_rank_range"]
        if rng_ is None:
            return R.UNKNOWN
        if rng_ <= 2:
            return "매우 안정적"
        if rng_ <= 5:
            return "안정적"
        if rng_ <= 15:
            return "보통"
        return "불안정"
    for row in rows:
        row["rank_stability"] = stability_label(row)
    R.write_csv(os.path.join(out, "ranking_sensitivity.csv"), rows)

    summary = OrderedDict()
    summary["generated_at"] = R.utc_now()
    summary["seed"] = args.seed
    summary["monte_carlo"] = OrderedDict([
        ("sample_count", n_mc),
        ("sampling_distribution",
         "각 가중치를 기본값의 ±%.0f%% 범위에서 균등분포로 뽑은 뒤 합계 100%% 로 "
         "재정규화한다" % (args.perturbation * 100)),
        ("perturbation_fraction", args.perturbation),
        ("random_seed", args.seed),
        ("weight_sum_after_renormalization", 100.0),
    ])
    summary["scenarios"] = OrderedDict(
        (k, OrderedDict([("label", v["label"]), ("note", v["note"]),
                         ("weights", v["weights"]),
                         ("weight_sum", sum(v["weights"].values()))]))
        for k, v in SCENARIOS.items())
    summary["baseline_scenario"] = baseline
    summary["rank_correlations_vs_baseline"] = correlations
    summary["top1_frequency"] = OrderedDict(
        (r, OrderedDict([("count", c),
                         ("fraction", round(c / float(n_mc), 4) if n_mc else None)]))
        for r, c in top1.most_common(10))
    summary["scenario_top1_routes"] = OrderedDict(
        (k, min(pool_ids, key=lambda r: scenario_ranks[k][r])) for k in SCENARIOS)
    summary["distinct_scenario_top1_count"] = len(
        set(summary["scenario_top1_routes"].values()))
    summary["stability_distribution"] = OrderedDict(
        Counter(r["rank_stability"] for r in rows).most_common())
    summary["notices"] = [
        "Top-1 선정 빈도는 가중치 표본 중 그 경로가 1위가 된 비율이며 실제 합성 "
        "성공 확률이 아니다.",
        "가중치는 연구자가 정의한 분석 기준이다. 민감도가 크다면 특정 경로가 "
        "절대적으로 최적이라고 말할 수 없다.",
        "순위에 기여하지 못하는 지표(모든 경로에서 값이 같은 지표)가 있으면 "
        "해당 기준의 가중치를 바꿔도 순위가 변하지 않는다.",
    ]
    R.write_json(os.path.join(out, "sensitivity_summary.json"), summary)

    # 문서
    lines = ["# 평가 가중치 민감도 분석", "",
             "생성 시각: %s" % summary["generated_at"], "",
             "## 시나리오", "",
             "| 평가 항목 | " + " | ".join(v["label"] for v in SCENARIOS.values()) + " |",
             "|---|" + "---:|" * len(SCENARIOS)]
    for c in S.CRITERIA:
        lines.append("| %s | " % c["name"] +
                     " | ".join(str(SCENARIOS[k]["weights"][c["key"]])
                                for k in SCENARIOS) + " |")
    lines.append("| **합계** | " + " | ".join(
        "**%d**" % sum(SCENARIOS[k]["weights"].values()) for k in SCENARIOS) + " |")
    lines += ["", "시나리오별 비고:", ""]
    for k, v in SCENARIOS.items():
        lines.append("- **%s**: %s" % (v["label"], v["note"]))
    lines += ["", "## Monte Carlo 가중치 표본", "",
              "- 표본 수: %d" % n_mc,
              "- 추출 분포: %s" % summary["monte_carlo"]["sampling_distribution"],
              "- Random seed: %d" % args.seed, "",
              "## 시나리오별 1위 경로", "",
              "| 시나리오 | 1위 경로 |", "|---|---|"]
    for k, v in summary["scenario_top1_routes"].items():
        lines.append("| %s | %s |" % (SCENARIOS[k]["label"], v))
    lines += ["", "서로 다른 1위 경로의 수: **%d**"
              % summary["distinct_scenario_top1_count"], "",
              "## 기준 순위와의 상관", "",
              "| 시나리오 | Spearman rho | Kendall tau | 1위 경로 |",
              "|---|---:|---:|---|"]
    for c in correlations:
        lines.append("| %s | %.3f | %.3f | %s |"
                     % (c["label"], c["spearman_rho_vs_baseline"],
                        c["kendall_tau_vs_baseline"], c["top1_route"]))
    lines += ["", "## Top-1 선정 빈도 (상위 10)", "",
              "| 경로 | 1위 횟수 | 비율 |", "|---|---:|---:|"]
    for r, v in summary["top1_frequency"].items():
        lines.append("| %s | %d | %.1f%% |" % (r, v["count"], 100 * v["fraction"]))
    lines += ["", "> %s" % summary["notices"][0], "",
              "## 순위 안정성", "",
              "| 안정성 | 경로 수 |", "|---|---:|"]
    for k, v in summary["stability_distribution"].items():
        lines.append("| %s | %d |" % (k, v))
    lines += ["", "## 상위 경로의 순위 변동", "",
              "| 경로 | 기준 순위 | 시나리오 범위 | MC 평균 | MC 중앙값 | "
              "MC 범위 | Top-1 비율 | Top-3 비율 | 안정성 |",
              "|---|---:|---|---:|---:|---|---:|---:|---|"]
    for row in rows[:12]:
        lines.append("| %s | %d | %d~%d | %.2f | %.1f | %d~%d | %.1f%% | %.1f%% | %s |"
                     % (row["route_id"], row["baseline_rank"],
                        row["scenario_rank_min"], row["scenario_rank_max"],
                        row["mc_rank_mean"], row["mc_rank_median"],
                        row["mc_rank_min"], row["mc_rank_max"],
                        100 * row["mc_top1_fraction"],
                        100 * row["mc_top3_fraction"], row["rank_stability"]))
    lines += ["", "## 해석상 주의", ""]
    for n in summary["notices"]:
        lines.append("- %s" % n)
    lines.append("")
    with open(os.path.join(out, "sensitivity_analysis.md"), "w",
              encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print("시나리오 %d개 + Monte Carlo %d표본 (seed=%d)."
          % (len(SCENARIOS), n_mc, args.seed))
    print("시나리오별 1위: %s"
          % ", ".join("%s=%s" % (SCENARIOS[k]["label"], v)
                      for k, v in summary["scenario_top1_routes"].items()))
    print("Top-1 빈도 상위: %s"
          % ", ".join("%s %.1f%%" % (r, 100 * v["fraction"])
                      for r, v in list(summary["top1_frequency"].items())[:5]))
    print("순위 안정성: %s" % dict(summary["stability_distribution"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
