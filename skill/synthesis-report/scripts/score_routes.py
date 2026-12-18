# -*- coding: utf-8 -*-
"""다기준 의사결정 분석(MCDA)으로 경로를 종합 평가한다.

가중치는 연구자가 프로젝트 목적에 따라 정의한 분석 기준이며
실험적으로 검증된 최적 가중치가 아니다.

원칙
 - 모르는 값은 나쁜 값과 구분한다. 일괄 0점이나 최대 점수를 주지 않는다.
 - 계산 가능한 지표만 쓰고 유효 가중치를 다시 정규화해 기록한다.
 - 정규화 분모가 0이 되는(모든 경로가 같은 값인) 지표는 순위에 기여하지 못하므로
   따로 표시한다.
 - 수율 예측값을 평가 점수로 쓰지 않는다. AiZynthFinder 점수를 수율로 쓰지 않는다.
 - LLM 이 근거 없이 0~100 점을 매기는 방식을 쓰지 않는다.

입력: route_metrics.csv , route_feasibility.csv , strategy_summary.csv ,
      route_validation.json
출력: route_scoring.csv , route_ranking.csv , scoring_config.yaml ,
      scoring_breakdown.json , scoring_methodology.md
"""
from __future__ import annotations

import argparse
import csv
import os
from collections import OrderedDict

import routelib as R

# 사전 통과 기준 (17.1)
PREFILTER = [
    ("target_matches_input", "목표 분자 일치"),
    ("route_connectivity", "경로 연결성 검증"),
    ("structurally_valid", "구조적으로 유효"),
    ("stock_status_known", "Stock 기준 해결 상태 확인"),
    ("no_major_data_defect", "중대한 데이터 결함 없음"),
]

# 평가 기준. 각 기준은 하위 지표의 평균으로 계산한다.
#   direction: 'lower_better' 또는 'higher_better'
CRITERIA = [
    {
        "key": "route_length",
        "name": "반응 단계 수 및 LLS",
        "weight": 0.25,
        "rationale": "짧은 경로는 조작·정제 횟수와 누적 손실이 적다",
        "limitation": ("단계 수만으로 실제 수율이나 난이도를 알 수 없다. "
                       "짧은 경로가 복잡한 출발물질에 의존할 수 있어 "
                       "출발물질 기준과 함께 보아야 한다"),
        "metrics": [
            ("total_reaction_count", "lower_better", "전체 반응 단계 수"),
            ("longest_linear_sequence", "lower_better", "최장 선형 합성 단계 수"),
        ],
    },
    {
        "key": "starting_materials",
        "name": "출발물질의 복잡성과 Stock 근거",
        "weight": 0.20,
        "rationale": ("단순하고 재고에서 확인되는 출발물질은 확보가 쉬울 "
                      "가능성이 크다"),
        "limitation": ("ZINC 재고 등재는 실제 구매 가능 여부·가격·재고를 "
                       "뜻하지 않는다. 가격을 확인하지 않았다"),
        "metrics": [
            ("sm_sa_score_max", "lower_better",
             "출발물질 중 합성 접근성 점수 최대값"),
            ("sm_bertz_mean", "lower_better", "출발물질 Bertz 복잡성 평균"),
            ("largest_sm_heavy_atom_fraction_of_target", "lower_better",
             "가장 큰 출발물질이 목표 분자 중원자에서 차지하는 비율"),
            ("available_sm_fraction", "higher_better",
             "재고에서 확인된 출발물질 비율"),
        ],
    },
    {
        "key": "chemical_feasibility",
        "name": "반응 분류 근거 및 화학적 타당성",
        "weight": 0.25,
        "rationale": ("결합 변화 근거가 분명하고 검토 요인이 적을수록 "
                      "구조적 신뢰도가 높다"),
        "limitation": ("검토 요인은 구조적 근거에 따른 의견이며 실험 결과가 "
                       "아니다. 어느 경로도 실험으로 검증되지 않았다"),
        "metrics": [
            ("severity_weighted_findings", "lower_better",
             "검토 요인 심각도 가중 합 (high 3, medium 2, low 1)"),
            ("high_severity_finding_count", "lower_better",
             "중대한 검토 요인 수"),
            # 단계 수가 많으면 검토 요인 총합도 자연히 커진다. 경로 길이가
            # 타당성 기준에 섞여 들어가지 않도록 단계당 값도 함께 넣는다.
            ("severity_weighted_findings_per_step", "lower_better",
             "단계당 검토 요인 심각도 가중 합"),
            ("high_severity_findings_per_step", "lower_better",
             "단계당 중대한 검토 요인 수"),
            ("high_confidence_class_fraction", "higher_better",
             "분류 신뢰도가 high 인 단계 비율"),
            ("atom_mapped_fraction", "higher_better", "원자 매핑이 있는 단계 비율"),
        ],
    },
    {
        "key": "synthetic_strategy",
        "name": "합성 전략 및 불필요한 변환 최소화",
        "weight": 0.15,
        "rationale": ("핵심 골격 형성에 직접 기여하는 단계의 비중이 높고 "
                      "보호기·중복 변환이 적을수록 효율적이다"),
        "limitation": ("보호기 집계는 구조 motif 추정이다. 이번 데이터에서는 "
                       "보호기 단계가 없어 이 지표가 경로를 구분하지 못한다"),
        "metrics": [
            ("core_step_fraction", "higher_better", "핵심 결합 형성 단계 비율"),
            ("protecting_group_step_count", "lower_better", "보호기 도입·제거 단계 수"),
            ("repeated_reaction_class_step_count", "lower_better",
             "같은 반응 유형이 반복되는 단계 수"),
        ],
    },
    {
        "key": "model_score",
        "name": "AiZynthFinder 원본 경로 점수",
        "weight": 0.10,
        "rationale": "모델이 자체 기준으로 매긴 경로 평가를 참고로 반영한다",
        "limitation": ("이 점수는 합성 성공 확률이나 수율이 아니다. "
                       "재고 해결 여부와 단계 수를 이미 반영하므로 다른 기준과 "
                       "정보가 겹칠 수 있다"),
        "metrics": [
            ("original_route_score", "higher_better", "AiZynthFinder 경로 점수"),
        ],
    },
    {
        "key": "data_completeness",
        "name": "데이터 완전성 및 검증 가능성",
        "weight": 0.05,
        "rationale": "근거 데이터가 갖추어진 경로일수록 보고서에서 검증하기 쉽다",
        "limitation": "데이터가 갖추어졌다는 것이 화학적 타당성을 뜻하지 않는다",
        "metrics": [
            ("data_completeness_fraction", "higher_better", "데이터 완전성 비율"),
        ],
    },
]


def read_csv_rows(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def num(v):
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f


def build_variables(metrics_rows, feas_rows, strat_rows, validation):
    """경로별 원본 변수를 모은다. 없으면 None 으로 둔다."""
    feas = {r["route_id"]: r for r in feas_rows}
    strat = {r["route_id"]: r for r in strat_rows}
    vstat = {r["route_id"]: r for r in validation["routes"]}

    out = OrderedDict()
    for m in metrics_rows:
        rid = m["route_id"]
        f = feas.get(rid, {})
        total_steps = num(m.get("total_reaction_count"))
        high = num(f.get("high_severity_finding_count"))
        med = num(f.get("medium_severity_finding_count"))
        low = num(f.get("low_severity_finding_count"))
        sev = None
        if high is not None and med is not None and low is not None:
            sev = 3 * high + 2 * med + 1 * low
        uniq_sm = num(m.get("unique_starting_material_count"))
        avail = num(m.get("available_starting_material_count"))
        hi_conf = num(m.get("high_confidence_class_step_count"))
        mapped = num(m.get("atom_mapped_step_count"))
        core = num(m.get("core_bond_forming_step_count"))
        pg = (num(m.get("protecting_group_introduced_count")) or 0) + \
             (num(m.get("protecting_group_removed_count")) or 0)

        v = OrderedDict()
        v["total_reaction_count"] = total_steps
        v["longest_linear_sequence"] = num(m.get("longest_linear_sequence"))
        v["sm_sa_score_max"] = num(m.get("sm_sa_score_max"))
        v["sm_bertz_mean"] = num(m.get("sm_bertz_mean"))
        v["largest_sm_heavy_atom_fraction_of_target"] = num(
            m.get("largest_sm_heavy_atom_fraction_of_target"))
        v["available_sm_fraction"] = (avail / uniq_sm) if (
            uniq_sm not in (None, 0) and avail is not None) else None
        v["severity_weighted_findings"] = sev
        v["high_severity_finding_count"] = high
        v["severity_weighted_findings_per_step"] = (
            sev / total_steps) if (sev is not None and
                                   total_steps not in (None, 0)) else None
        v["high_severity_findings_per_step"] = (
            high / total_steps) if (high is not None and
                                    total_steps not in (None, 0)) else None
        v["high_confidence_class_fraction"] = (hi_conf / total_steps) if (
            total_steps not in (None, 0) and hi_conf is not None) else None
        v["atom_mapped_fraction"] = (mapped / total_steps) if (
            total_steps not in (None, 0) and mapped is not None) else None
        v["core_step_fraction"] = (core / total_steps) if (
            total_steps not in (None, 0) and core is not None) else None
        v["protecting_group_step_count"] = pg
        v["repeated_reaction_class_step_count"] = num(
            m.get("repeated_reaction_class_step_count"))
        v["non_core_step_count"] = num(m.get("non_core_step_count"))
        v["int_sa_score_max"] = num(m.get("int_sa_score_max"))
        v["original_route_score"] = num(m.get("original_route_score"))
        v["data_completeness_fraction"] = num(m.get("data_completeness_fraction"))
        # 사전 통과 기준용
        chk = (vstat.get(rid) or {}).get("checks", {})
        v["_prefilter"] = OrderedDict([
            ("target_matches_input", chk.get("target_matches_input")),
            ("route_connectivity", chk.get("steps_connected")),
            ("structurally_valid",
             (vstat.get(rid) or {}).get("validation_status") in
             ("valid", "valid_with_warnings")),
            ("stock_status_known", chk.get("leaf_stock_known")),
            ("no_major_data_defect",
             not (vstat.get(rid) or {}).get("structural_problems")),
        ])
        v["_original_rank"] = int(m["original_rank"])
        v["_strategy"] = (strat.get(rid) or {}).get("strategy_name")
        v["_cluster"] = (strat.get(rid) or {}).get("cluster_id")
        out[rid] = v
    return out


def normalize(values, direction):
    """min-max 정규화. 결측은 None 으로 남긴다.

    모든 값이 같으면 분모가 0이 되므로 정규화하지 않고 None 을 돌려주며
    '구분하지 못하는 지표'로 표시한다.
    """
    known = [v for v in values.values() if v is not None]
    if not known:
        return {k: None for k in values}, "all_missing"
    lo, hi = min(known), max(known)
    if hi == lo:
        return {k: None for k in values}, "no_variation"
    out = {}
    for k, v in values.items():
        if v is None:
            out[k] = None
            continue
        x = (v - lo) / (hi - lo)
        out[k] = x if direction == "higher_better" else 1.0 - x
    return out, "ok"


def score(variables, criteria):
    """기준별 점수와 종합 점수를 계산한다."""
    ids = list(variables.keys())
    detail = OrderedDict()
    metric_status = OrderedDict()

    # 지표별 정규화
    norm = {}
    for crit in criteria:
        for mkey, direction, _ in crit["metrics"]:
            vals = {rid: variables[rid].get(mkey) for rid in ids}
            n, st = normalize(vals, direction)
            norm[mkey] = n
            metric_status[mkey] = OrderedDict([
                ("criterion", crit["key"]),
                ("direction", direction),
                ("status", st),
                ("missing_count", sum(1 for v in vals.values() if v is None)),
                ("distinct_value_count", len({v for v in vals.values()
                                              if v is not None})),
                ("contributes_to_ranking", st == "ok"),
            ])

    for rid in ids:
        crit_scores = OrderedDict()
        used_w = 0.0
        acc = 0.0
        for crit in criteria:
            parts = []
            for mkey, _, _ in crit["metrics"]:
                v = norm[mkey].get(rid)
                if v is not None:
                    parts.append((mkey, v))
            if not parts:
                crit_scores[crit["key"]] = OrderedDict([
                    ("score", None),
                    ("used_metrics", []),
                    ("note", "이 기준의 지표가 모두 결측이거나 경로를 구분하지 못한다"),
                ])
                continue
            s = sum(p[1] for p in parts) / len(parts)
            crit_scores[crit["key"]] = OrderedDict([
                ("score", round(s, 6)),
                ("used_metrics", [p[0] for p in parts]),
                ("metric_scores", OrderedDict((p[0], round(p[1], 6)) for p in parts)),
            ])
            acc += crit["weight"] * s
            used_w += crit["weight"]

        total = (acc / used_w) if used_w > 0 else None
        detail[rid] = OrderedDict([
            ("route_id", rid),
            ("criteria", crit_scores),
            ("effective_weight_sum", round(used_w, 6)),
            ("total_score", round(total, 6) if total is not None else None),
            ("comparable_criteria_count",
             sum(1 for c in crit_scores.values() if c["score"] is not None)),
        ])
    return detail, metric_status


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="경로 종합 평가 (MCDA)")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    out = args.output_dir
    metrics_rows = read_csv_rows(os.path.join(out, "route_metrics.csv"))
    feas_rows = read_csv_rows(os.path.join(out, "route_feasibility.csv"))
    strat_rows = read_csv_rows(os.path.join(out, "strategy_summary.csv"))
    validation = R.read_json(os.path.join(out, "route_validation.json"))

    variables = build_variables(metrics_rows, feas_rows, strat_rows, validation)

    # --- 사전 통과 기준 ---------------------------------------------------
    passed, failed = [], []
    for rid, v in variables.items():
        pf = v["_prefilter"]
        # None(판정 불가)은 통과 실패로 보지 않고 따로 센다
        hard_fail = [k for k, val in pf.items() if val is False]
        if hard_fail:
            failed.append((rid, hard_fail))
        else:
            passed.append(rid)

    pool = OrderedDict((rid, variables[rid]) for rid in passed)
    detail, metric_status = score(pool, CRITERIA)

    # 순위
    ranked = sorted(detail.values(),
                    key=lambda d: (-(d["total_score"] if d["total_score"] is not None else -1),
                                   variables[d["route_id"]]["_original_rank"]))
    # 동점 처리: 같은 점수는 같은 순위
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

    # 보수적 결측 처리와 비교 (결측 지표에 최저 점수를 주는 경우)
    cons_detail = OrderedDict()
    for rid, d in detail.items():
        acc = 0.0
        for crit in CRITERIA:
            c = d["criteria"][crit["key"]]
            s = c["score"] if c["score"] is not None else 0.0
            acc += crit["weight"] * s
        cons_detail[rid] = round(acc, 6)
    cons_ranked = sorted(cons_detail.items(), key=lambda x: -x[1])
    cons_rank_of = {rid: i for i, (rid, _) in enumerate(cons_ranked, start=1)}

    # --- 지표 중복(상관) 검토 ---------------------------------------------
    from scipy.stats import spearmanr
    crit_keys = [c["key"] for c in CRITERIA]
    series = {k: [detail[r]["criteria"][k]["score"] for r in detail] for k in crit_keys}
    redundancy = []
    for i in range(len(crit_keys)):
        for j in range(i + 1, len(crit_keys)):
            a, b = crit_keys[i], crit_keys[j]
            pairs = [(x, y) for x, y in zip(series[a], series[b])
                     if x is not None and y is not None]
            if len(pairs) < 3:
                continue
            xs = [p[0] for p in pairs]
            ys = [p[1] for p in pairs]
            if len({*xs}) < 2 or len({*ys}) < 2:
                continue
            rho, p = spearmanr(xs, ys)
            redundancy.append(OrderedDict([
                ("criterion_a", a), ("criterion_b", b),
                ("spearman_rho", round(float(rho), 4)),
                ("p_value", round(float(p), 6)),
                ("pair_count", len(pairs)),
                ("interpretation",
                 "정보가 크게 겹친다" if abs(rho) >= 0.8 else
                 ("어느 정도 겹친다" if abs(rho) >= 0.5 else "대체로 독립적이다")),
            ]))

    # --- 출력 -------------------------------------------------------------
    rows = []
    for d in ranked:
        rid = d["route_id"]
        v = variables[rid]
        row = OrderedDict([
            ("route_id", rid),
            ("rank", rank_of[rid]),
            ("total_score", d["total_score"]),
            ("effective_weight_sum", d["effective_weight_sum"]),
            ("comparable_criteria_count", d["comparable_criteria_count"]),
            ("conservative_total_score", cons_detail[rid]),
            ("conservative_rank", cons_rank_of[rid]),
            ("original_rank", v["_original_rank"]),
            ("strategy_name", v["_strategy"]),
            ("strategy_cluster_id", v["_cluster"]),
        ])
        for crit in CRITERIA:
            row["score_" + crit["key"]] = d["criteria"][crit["key"]]["score"]
        for crit in CRITERIA:
            for mkey, _, _ in crit["metrics"]:
                row["var_" + mkey] = v.get(mkey)
        rows.append(row)
    R.write_csv(os.path.join(out, "route_scoring.csv"), rows)

    rank_rows = [OrderedDict([
        ("rank", rank_of[d["route_id"]]),
        ("route_id", d["route_id"]),
        ("total_score", d["total_score"]),
        ("original_rank", variables[d["route_id"]]["_original_rank"]),
        ("strategy_cluster_id", variables[d["route_id"]]["_cluster"]),
        ("strategy_name", variables[d["route_id"]]["_strategy"]),
        ("total_reaction_count", variables[d["route_id"]]["total_reaction_count"]),
        ("longest_linear_sequence", variables[d["route_id"]]["longest_linear_sequence"]),
        ("conservative_rank", cons_rank_of[d["route_id"]]),
        ("rank_shift_under_conservative",
         cons_rank_of[d["route_id"]] - rank_of[d["route_id"]]),
    ]) for d in ranked]
    R.write_csv(os.path.join(out, "route_ranking.csv"), rank_rows)

    breakdown = OrderedDict()
    breakdown["generated_at"] = R.utc_now()
    breakdown["weight_notice"] = (
        "이 가중치는 실험적으로 검증된 최적 가중치가 아니라 프로젝트 목적에 따라 "
        "연구자가 정의한 분석 기준이다.")
    breakdown["prefilter"] = OrderedDict([
        ("criteria", OrderedDict(PREFILTER)),
        ("passed_count", len(passed)),
        ("failed_count", len(failed)),
        ("failed_routes", [{"route_id": r, "failed_checks": c} for r, c in failed]),
    ])
    breakdown["criteria"] = [OrderedDict([
        ("key", c["key"]), ("name", c["name"]), ("weight", c["weight"]),
        ("rationale", c["rationale"]), ("limitation", c["limitation"]),
        ("metrics", [OrderedDict([("variable", m[0]), ("direction", m[1]),
                                  ("description", m[2])]) for m in c["metrics"]]),
    ]) for c in CRITERIA]
    breakdown["weight_sum"] = round(sum(c["weight"] for c in CRITERIA), 6)
    breakdown["normalization"] = ("지표별 min-max 정규화 후 방향에 따라 반전. "
                                  "기준 점수는 그 기준에 속한 지표 점수의 단순 평균. "
                                  "종합 점수는 계산 가능한 기준만 가중 평균한 뒤 "
                                  "유효 가중치 합으로 나눈다.")
    breakdown["length_confound_correction"] = (
        "검토 요인 총합은 단계 수가 많을수록 자연히 커지므로 경로 길이 정보가 "
        "타당성 기준에 섞인다. 이를 줄이려고 단계당 값(per_step)을 같은 기준에 "
        "함께 넣었다. 특정 경로를 유리하게 만들려는 조정이 아니라 기준 사이의 "
        "정보 혼입을 줄이기 위한 것이다.")
    breakdown["missing_value_policy"] = [
        "결측 지표에 0점이나 최대 점수를 주지 않는다",
        "결측 지표는 해당 기준의 평균에서 빼고 남은 지표로 계산한다",
        "기준 전체가 결측이면 그 기준을 빼고 유효 가중치를 다시 정규화한다",
        "정규화 분모가 0이 되는(모든 경로가 같은 값인) 지표는 순위에 기여하지 않는다",
        "보수적 결측 처리(결측에 최저점 부여) 결과를 함께 계산해 비교한다",
    ]
    breakdown["metric_status"] = metric_status
    breakdown["non_contributing_metrics"] = [
        k for k, v in metric_status.items() if not v["contributes_to_ranking"]]
    breakdown["criterion_redundancy"] = redundancy
    breakdown["yield_policy"] = [
        "유효한 수율 예측값이 없으므로 전체 수율을 계산하지 않았다",
        "AiZynthFinder 점수를 수율로 대체하지 않았다",
        "수율 모델 적용 가능성을 수율 점수로 쓰지 않았다",
        "문헌의 다른 반응 수율을 경로에 대입하지 않았다",
    ]
    breakdown["routes"] = detail
    R.write_json(os.path.join(out, "scoring_breakdown.json"), breakdown)

    # scoring_config.yaml
    ylines = ["# 경로 평가 설정. 이 가중치는 연구자가 정의한 분석 기준이다.",
              "# 실험적으로 검증된 최적 가중치가 아니다.",
              "weight_sum: %.2f" % breakdown["weight_sum"], "criteria:"]
    for c in CRITERIA:
        ylines += ["  - key: %s" % c["key"],
                   "    name: \"%s\"" % c["name"],
                   "    weight: %.2f" % c["weight"],
                   "    rationale: \"%s\"" % c["rationale"],
                   "    limitation: \"%s\"" % c["limitation"],
                   "    metrics:"]
        for m in c["metrics"]:
            ylines += ["      - variable: %s" % m[0],
                       "        direction: %s" % m[1],
                       "        description: \"%s\"" % m[2]]
    ylines += ["normalization: min_max_then_direction_flip",
               "criterion_aggregation: mean_of_available_metrics",
               "total_aggregation: weighted_mean_over_available_criteria",
               "missing_value_policy: exclude_and_renormalize"]
    with open(os.path.join(out, "scoring_config.yaml"), "w",
              encoding="utf-8") as fh:
        fh.write("\n".join(ylines) + "\n")

    # 방법론 문서
    lines = ["# 경로 종합 평가 방법 (MCDA)", "",
             "생성 시각: %s" % breakdown["generated_at"], "",
             "> %s" % breakdown["weight_notice"], "",
             "## 사전 통과 기준", "", "| 기준 | 설명 |", "|---|---|"]
    for k, d in PREFILTER:
        lines.append("| `%s` | %s |" % (k, d))
    lines += ["", "통과 %d개 / 제외 %d개" % (len(passed), len(failed)), "",
              "## 평가 기준과 가중치", "",
              "| 기준 | 가중치 | 근거 | 한계 |", "|---|---:|---|---|"]
    for c in CRITERIA:
        lines.append("| %s | %.0f%% | %s | %s |"
                     % (c["name"], c["weight"] * 100, c["rationale"],
                        c["limitation"]))
    lines += ["| **합계** | **%.0f%%** | | |" % (breakdown["weight_sum"] * 100), "",
              "## 지표별 정의와 처리", "",
              "| 지표 | 기준 | 방향 | 상태 | 결측 | 서로 다른 값 | 순위 기여 |",
              "|---|---|---|---|---:|---:|---|"]
    for k, v in metric_status.items():
        lines.append("| `%s` | %s | %s | %s | %d | %d | %s |"
                     % (k, v["criterion"], v["direction"], v["status"],
                        v["missing_count"], v["distinct_value_count"],
                        "예" if v["contributes_to_ranking"] else "아니오"))
    lines += ["", "### 정규화", "", breakdown["normalization"], "",
              "### 경로 길이 혼입 보정", "",
              breakdown["length_confound_correction"], "",
              "### 결측값 처리", ""]
    for p in breakdown["missing_value_policy"]:
        lines.append("- %s" % p)
    if breakdown["non_contributing_metrics"]:
        lines += ["", "### 순위에 기여하지 못하는 지표", "",
                  "아래 지표는 모든 경로에서 값이 같거나 전부 결측이라 "
                  "순위를 바꾸지 못한다.", ""]
        for k in breakdown["non_contributing_metrics"]:
            lines.append("- `%s` (%s)" % (k, metric_status[k]["status"]))
    lines += ["", "## 평가 기준 사이의 정보 중복", "",
              "기준 점수끼리의 Spearman 순위 상관이다. 상관이 높으면 "
              "두 기준이 같은 정보를 중복해서 반영한다는 뜻이다.", "",
              "| 기준 A | 기준 B | rho | p | 해석 |", "|---|---|---:|---:|---|"]
    for r in sorted(redundancy, key=lambda x: -abs(x["spearman_rho"])):
        lines.append("| %s | %s | %.3f | %.4f | %s |"
                     % (r["criterion_a"], r["criterion_b"], r["spearman_rho"],
                        r["p_value"], r["interpretation"]))
    lines += ["", "## 산출율 관련 원칙", ""]
    for p in breakdown["yield_policy"]:
        lines.append("- %s" % p)
    lines.append("")
    with open(os.path.join(out, "scoring_methodology.md"), "w",
              encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print("사전 통과 %d개 / 제외 %d개. 종합 평가 완료." % (len(passed), len(failed)))
    if breakdown["non_contributing_metrics"]:
        print("순위에 기여하지 못하는 지표: %s"
              % ", ".join(breakdown["non_contributing_metrics"]))
    print("상위 5개: %s" % ", ".join(
        "%s(%d위, %.4f)" % (d["route_id"], rank_of[d["route_id"]], d["total_score"])
        for d in ranked[:5]))
    high_red = [r for r in redundancy if abs(r["spearman_rho"]) >= 0.8]
    if high_red:
        print("정보가 크게 겹치는 기준 쌍: %s"
              % ", ".join("%s~%s(rho=%.2f)" % (r["criterion_a"], r["criterion_b"],
                                               r["spearman_rho"]) for r in high_red))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
