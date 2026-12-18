# -*- coding: utf-8 -*-
"""중복·상수 기준을 뺀 순위를 추가로 계산한다.

기존 MCDA 는 두 가지 문제를 안고 있다.

  1. 모든 경로에서 값이 같은 지표(상수 지표)는 순위를 가르지 못한다.
     이것은 `score_routes.py` 가 이미 자동으로 제외한다.
  2. AiZynthFinder 원본 점수(`model_score`)가 단계 수와 거의 완전히 겹친다.
     이 기준을 그대로 두면 단계 수를 두 번 세는 셈이 된다.

여기서는 새 알고리즘을 만들지 않는다. `score_routes.py` 의 계산 함수를 그대로
쓰되 `model_score` 기준만 빼고 다시 매긴 순위를 따로 저장하고, 기준 순위와
비교한다.

출력: ranking_without_redundant_criteria.csv , redundancy_adjusted_ranking.json
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict

import routelib as R
import score_routes as S

EXCLUDED_CRITERION = "model_score"


def spearman(a, b):
    """두 순위의 Spearman 상관. 동점은 평균 순위로 처리한다."""
    def ranks(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        out = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1):
                out[order[k]] = avg
            i = j + 1
        return out
    ra, rb = ranks(a), ranks(b)
    n = len(ra)
    if n < 2:
        return None
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((ra[i] - ma) * (rb[i] - mb) for i in range(n))
    da = sum((ra[i] - ma) ** 2 for i in range(n)) ** 0.5
    db = sum((rb[i] - mb) ** 2 for i in range(n)) ** 0.5
    return None if da == 0 or db == 0 else round(num / (da * db), 6)


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="중복·상수 기준 제외 순위 계산")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)
    out = args.output_dir

    metrics_rows = S.read_csv_rows(os.path.join(out, "route_metrics.csv"))
    feas_rows = S.read_csv_rows(os.path.join(out, "route_feasibility.csv"))
    strat_rows = S.read_csv_rows(os.path.join(out, "strategy_summary.csv"))
    validation = R.read_json(os.path.join(out, "route_validation.json"))
    variables = S.build_variables(metrics_rows, feas_rows, strat_rows, validation)

    # 기준 순위 — 기존 결과를 그대로 읽는다 (다시 계산하지 않는다)
    base_rows = S.read_csv_rows(os.path.join(out, "route_scoring.csv"))
    base_score = {r["route_id"]: float(r["total_score"]) for r in base_rows}

    # 모델 점수 기준만 뺀 기준 목록
    kept = [c for c in S.CRITERIA if c["key"] != EXCLUDED_CRITERION]
    removed = [c for c in S.CRITERIA if c["key"] == EXCLUDED_CRITERION]
    detail, metric_status = S.score(variables, kept)

    # 상수 지표 — score() 가 'ok' 가 아니라고 표시한 것
    constant_metrics = [m for m, st in metric_status.items()
                        if not st["contributes_to_ranking"]]

    ranked = sorted((d for d in detail.values() if d["total_score"] is not None),
                    key=lambda d: -d["total_score"])
    adj_rank = {d["route_id"]: i + 1 for i, d in enumerate(ranked)}
    base_rank = {r["route_id"]: int(r["rank"]) for r in base_rows}

    ids = [d["route_id"] for d in ranked]
    rho = spearman([base_score[i] for i in ids],
                   [detail[i]["total_score"] for i in ids])

    rows = []
    for i, d in enumerate(ranked):
        rid = d["route_id"]
        rows.append(OrderedDict([
            ("rank", i + 1),
            ("route_id", rid),
            ("total_score_without_redundant", round(d["total_score"], 6)),
            ("baseline_rank", base_rank.get(rid)),
            ("baseline_total_score", round(base_score.get(rid, 0.0), 6)),
            ("rank_change", (base_rank.get(rid) - (i + 1))
             if base_rank.get(rid) is not None else None),
            ("effective_weight_sum", d["effective_weight_sum"]),
            ("comparable_criteria_count", d["comparable_criteria_count"]),
        ]))
    R.write_csv(os.path.join(out, "ranking_without_redundant_criteria.csv"), rows)

    moved = [r for r in rows if r["rank_change"] not in (None, 0)]
    doc = OrderedDict([
        ("generated_at", R.utc_now()),
        ("purpose", "상수 지표와 단계 수에 겹치는 모델 점수를 뺀 추가 순위"),
        ("method_note", "새 알고리즘을 쓰지 않았다. score_routes.py 의 계산 함수에 "
                        "기준 목록만 바꿔 넣었다."),
        ("excluded_criterion", OrderedDict([
            ("key", EXCLUDED_CRITERION),
            ("weight_in_baseline", removed[0]["weight"] if removed else None),
            ("reason", "AiZynthFinder 원본 점수는 단계 수와 거의 완전히 겹쳐 "
                       "독립적인 평가 정보를 더하지 못한다"),
        ])),
        ("constant_metrics_auto_excluded", constant_metrics),
        ("constant_metric_note", "이 지표들은 모든 경로에서 값이 같거나 결측이라 "
                                 "순위를 가르지 못한다. 기준 순위에서도 이미 "
                                 "제외되어 있다."),
        ("route_count", len(rows)),
        ("spearman_vs_baseline", rho),
        ("rank_changed_route_count", len(moved)),
        ("max_rank_change", max((abs(r["rank_change"]) for r in moved), default=0)),
        ("top10_baseline", [r["route_id"] for r in
                            sorted(base_rows, key=lambda x: int(x["rank"]))[:10]]),
        ("top10_without_redundant", [r["route_id"] for r in rows[:10]]),
        ("top1_changed", (rows[0]["route_id"] !=
                          sorted(base_rows, key=lambda x: int(x["rank"]))[0]["route_id"])
         if rows and base_rows else None),
        ("interpretation",
         "Spearman 이 1.0 에 가까우면 모델 점수를 빼도 순위가 거의 그대로라는 뜻이다. "
         "이는 그 기준이 순위에 실질적으로 기여하지 못했음을 보여 준다."),
    ])
    R.write_json(os.path.join(out, "redundancy_adjusted_ranking.json"), doc)

    print("모델 점수 기준(가중치 %s)을 빼고 경로 %d개를 다시 매겼다."
          % (removed[0]["weight"] if removed else "?", len(rows)))
    print("  상수 지표 %d개는 기준 순위에서도 이미 제외되어 있다: %s"
          % (len(constant_metrics), ", ".join(constant_metrics[:6])))
    print("  기준 순위와의 Spearman: %s" % rho)
    print("  순위가 바뀐 경로 %d개 (최대 변동 %d단계)"
          % (len(moved), doc["max_rank_change"]))
    print("  1위: 기준 %s -> 보정 %s"
          % (doc["top10_baseline"][0] if doc["top10_baseline"] else None,
             rows[0]["route_id"] if rows else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
