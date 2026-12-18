# -*- coding: utf-8 -*-
"""수율 예측 결과를 정리하고 경로에 연결한다 (Phase 4 §14, §15, §16).

적용 가능성 판정이 applicable 이 아니면 accepted_yield_percent 를 null 로 둔다.
추론이 성공했어도 마찬가지다 (§25.2). 모델 출력값 자체는 버리지 않고
model_output_percent 로 따로 남긴다. 둘을 섞지 않는다.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter, defaultdict


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--yield-dir", required=True)
    ap.add_argument("--route-analysis", required=True)
    args = ap.parse_args(argv)

    YD = args.yield_dir
    AN = os.path.join(YD, "analysis")
    PR = os.path.join(YD, "predictions")
    RW = os.path.join(YD, "raw")
    for d in (AN, PR, RW):
        os.makedirs(d, exist_ok=True)

    assess = list(csv.DictReader(
        open(os.path.join(AN, "applicability_assessment.csv"),
             encoding="utf-8-sig")))
    metrics = load(os.path.join(AN, "heldout_metrics.json"))
    rl = {i["reaction_id"]: i for i in load(
        os.path.join(args.route_analysis,
                     "phase3_reaction_list.json"))["reactions"]}

    def f(x):
        return float(x) if x not in (None, "", "None") else None

    def b(x):
        return x == "True"

    # ---------- 예측 표 ----------
    rows = []
    for a in assess:
        st = a["applicability_status"]
        rows.append({
            "reaction_id": a["reaction_id"],
            "condition_variant": a["condition_variant"],
            "reaction_class": a["reaction_class"],
            "model": a["model"],
            "model_output_percent": f(a["model_output_percent"]),
            "raw_model_output": f(a["raw_model_output"]),
            "applicability_status": st,
            "accepted_yield_percent": (f(a["accepted_yield_percent"])
                                       if st == "applicable" else None),
            "expected_absolute_error_percentage_points":
                f(a["evidence_mae_percentage_points"]),
            "evidence_eval_set": a["evidence_eval_set"],
            "evidence_r2": f(a["evidence_r2"]),
            "evidence_n": a["evidence_n"],
            "used_in_selected_route": a["used_in_selected_route"],
            "used_in_route_count": int(a["used_in_route_count"]),
            "rejection_reason": a["reason"] if st != "applicable" else "",
            "value_semantics": ("model_output_percent 는 모델이 낸 수치일 뿐 "
                                "유효한 수율 예측값이 아니다. 유효값은 "
                                "accepted_yield_percent 에만 담는다."),
        })
    with open(os.path.join(PR, "yield_predictions.csv"), "w",
              encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    accepted = [r for r in rows if r["accepted_yield_percent"] is not None]
    rejected = [r for r in rows if r["accepted_yield_percent"] is None]

    with open(os.path.join(PR, "accepted_yields.json"), "w",
              encoding="utf-8") as fh:
        json.dump({
            "count": len(accepted),
            "criteria_reference": "analysis/heldout_metrics.json 의 criteria",
            "note": ("적용 가능성 판정이 applicable 인 반응만 담는다. 비어 있다면 "
                     "유효한 수율 예측값을 확보하지 못했다는 뜻이다."),
            "items": accepted,
        }, fh, ensure_ascii=False, indent=2)

    rc = Counter(r["applicability_status"] for r in rejected)
    with open(os.path.join(PR, "rejected_predictions.json"), "w",
              encoding="utf-8") as fh:
        json.dump({
            "count": len(rejected),
            "status_counts": dict(rc),
            "note": ("추론은 성공했으나 적용 가능성 기준을 충족하지 못해 유효한 "
                     "수율로 채택하지 않은 결과다. 모델 출력값은 보존한다."),
            "items": rejected,
        }, fh, ensure_ascii=False, indent=2)

    # ---------- 원시 출력 모음 ----------
    raw_index = {}
    RM = os.path.join(YD, "raw_model_outputs")
    for fn in sorted(os.listdir(RM)):
        if not fn.endswith(".json"):
            continue
        d = load(os.path.join(RM, fn))
        raw_index[fn] = {
            "label": d.get("label"),
            "count": d.get("count"),
            "model": (d.get("model") or {}).get("model_id")
                     or (d.get("model") or {}).get("model_name"),
            "elapsed_seconds": d.get("elapsed_seconds"),
            "has_evaluation": "evaluation" in d,
            "evaluation": d.get("evaluation"),
            "inference_config": d.get("inference_config"),
        }
    with open(os.path.join(RW, "yield_predictions_raw.json"), "w",
              encoding="utf-8") as fh:
        json.dump({
            "note": ("raw_model_outputs/ 에 저장된 실제 모델 출력 파일의 "
                     "목록이다. 원본은 각 파일에 그대로 있다."),
            "files": raw_index,
        }, fh, ensure_ascii=False, indent=2)

    # ---------- 경로 연결 ----------
    routes = load(os.path.join(args.route_analysis,
                               "normalized_routes.json"))["routes"]
    sel = load(os.path.join(args.route_analysis, "selected_routes.json"))
    by_rxn = defaultdict(dict)
    for r in rows:
        by_rxn[r["reaction_id"]][r["condition_variant"]] = r

    rsum, cov_counter = [], Counter()
    route_detail = {}
    for rt in routes:
        rid = rt["route_id"]
        steps = rt["reactions"]
        ids = [s["reaction_id"] for s in steps]
        got = [i for i in ids if i in by_rxn]
        acc = [i for i in got
               if by_rxn[i]["no_reagent"]["accepted_yield_percent"] is not None]
        sts = Counter(by_rxn[i]["no_reagent"]["applicability_status"]
                      for i in got)
        outs = [by_rxn[i]["no_reagent"]["model_output_percent"] for i in got]
        rsum.append({
            "route_id": rid,
            "total_reaction_count": rt["total_reaction_count"],
            "reactions_with_model_output": len(got),
            "model_output_coverage": round(len(got) / len(ids), 4) if ids else None,
            "reactions_with_accepted_yield": len(acc),
            "accepted_yield_coverage": round(len(acc) / len(ids), 4) if ids else None,
            "overall_route_yield_percent": None,
            "overall_yield_unavailable_reason": (
                "단계별 유효 수율이 하나도 없어 전체 수율을 계산할 수 없다."
                if not acc else
                "일부 단계만 유효해 전체 수율을 계산하지 않는다."),
            "status_not_applicable": sts.get("not_applicable", 0),
            "status_uncertain": sts.get("uncertain", 0),
            "status_applicable": sts.get("applicable", 0),
            "model_output_min": round(min(outs), 4) if outs else None,
            "model_output_max": round(max(outs), 4) if outs else None,
            "model_output_mean": round(sum(outs) / len(outs), 4) if outs else None,
        })
        cov_counter[rsum[-1]["accepted_yield_coverage"]] += 1
        route_detail[rid] = ids

    with open(os.path.join(AN, "route_yield_summary.csv"), "w",
              encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rsum[0].keys()))
        w.writeheader()
        w.writerows(rsum)

    with open(os.path.join(AN, "route_yield_coverage.json"), "w",
              encoding="utf-8") as fh:
        json.dump({
            "route_count": len(rsum),
            "routes_with_any_accepted_yield":
                sum(1 for r in rsum if r["reactions_with_accepted_yield"] > 0),
            "routes_with_full_accepted_coverage":
                sum(1 for r in rsum if r["accepted_yield_coverage"] == 1.0),
            "model_output_coverage_distribution":
                dict(Counter(r["model_output_coverage"] for r in rsum)),
            "accepted_yield_coverage_distribution":
                {str(k): v for k, v in cov_counter.items()},
            "note": ("전체 경로 수율은 단계 수율의 곱으로만 계산할 수 있다. "
                     "유효한 단계 수율이 없으므로 어떤 경로에 대해서도 전체 "
                     "수율을 내지 않는다."),
        }, fh, ensure_ascii=False, indent=2)

    # ---------- 선정 경로 ----------
    srole = {}
    for k in ("primary_route", "alternative_route", "research_route"):
        v = sel.get(k)
        if isinstance(v, dict):
            srole[v.get("route_id")] = k
        elif isinstance(v, str):
            srole[v] = k
    if not srole:
        for k, v in sel.items():
            if isinstance(v, dict) and v.get("route_id"):
                srole[v["route_id"]] = k

    detail = {}
    for rid, role in srole.items():
        ids = route_detail.get(rid, [])
        detail[rid] = {
            "role": role,
            "reaction_ids": ids,
            "steps": [{
                "reaction_id": i,
                "reaction_class": rl[i]["reaction_class"],
                "forward_reaction_smiles": rl[i]["forward_reaction_smiles"],
                "model_output_percent_no_conditions":
                    by_rxn[i]["no_reagent"]["model_output_percent"],
                "model_output_percent_phase3_conditions":
                    by_rxn[i]["phase3_top1"]["model_output_percent"],
                "applicability_status":
                    by_rxn[i]["no_reagent"]["applicability_status"],
                "accepted_yield_percent":
                    by_rxn[i]["no_reagent"]["accepted_yield_percent"],
                "expected_absolute_error_percentage_points":
                    by_rxn[i]["no_reagent"][
                        "expected_absolute_error_percentage_points"],
                "evidence_eval_set":
                    by_rxn[i]["no_reagent"]["evidence_eval_set"],
                "evidence_r2": by_rxn[i]["no_reagent"]["evidence_r2"],
                "rejection_reason":
                    by_rxn[i]["no_reagent"]["rejection_reason"],
            } for i in ids if i in by_rxn],
            "overall_yield_percent": None,
            "overall_yield_note": (
                "단계 수율이 하나도 유효하지 않아 전체 수율을 내지 않는다."),
        }

    with open(os.path.join(AN, "selected_route_yield_results.json"), "w",
              encoding="utf-8") as fh:
        json.dump({
            "note": ("model_output_percent 는 모델 출력 수치이고 유효한 수율이 "
                     "아니다. accepted_yield_percent 가 null 이면 이 반응의 "
                     "수율을 예측하지 못했다는 뜻이다."),
            "routes": detail,
        }, fh, ensure_ascii=False, indent=2)

    # ---------- 모델 비교 ----------
    comp = []
    es = metrics["evaluation_sets"]
    comp.append({
        "model": "ReactionT5v2-yield",
        "source": "sagawa/ReactionT5v2-yield (HuggingFace, MIT)",
        "inference_ran": True,
        "produces_percent_scale": True,
        "independent_eval_set": "ORD test 아릴 C-S 결합 형성 (n=%s)"
                                % es["ord_test_aryl_cs"]["n"],
        "independent_r2": es["ord_test_aryl_cs"]["r2"],
        "independent_mae_pp": es["ord_test_aryl_cs"]["mae_percentage_points"],
        "constant_baseline_mae_pp": 21.78,
        "applicability_verdict": "not_applicable / uncertain",
        "verdict_basis": ("독립 평가 R2 가 0.50 기준에 못 미치고, 음성 대조군에서 "
                          "성립하지 않는 반응과 구분되지 않는다."),
    })
    comp.append({
        "model": "Yield-BERT (Buchwald-Hartwig 전용)",
        "source": "rxn_yields trained_models/buchwald_hartwig",
        "inference_ran": True,
        "produces_percent_scale": True,
        "independent_eval_set": "Phase 1 에서 수행 (BH 전용 모델)",
        "independent_r2": None,
        "independent_mae_pp": None,
        "constant_baseline_mae_pp": None,
        "applicability_verdict": "not_applicable",
        "verdict_basis": ("학습 범위가 단일 HTE 기판 집합이다. 대상 반응은 "
                          "아릴 C-S 결합 형성과 피페라진 고리 형성이라 "
                          "학습 범위 밖이다. Phase 1 판정을 유지한다."),
    })
    comp.append({
        "model": "Yield-BERT (USPTO)",
        "source": "rxn_yields trained_models/uspto (8종)",
        "inference_ran": True,
        "produces_percent_scale": False,
        "independent_eval_set": "수행 불가",
        "independent_r2": None,
        "independent_mae_pp": None,
        "constant_baseline_mae_pp": None,
        "applicability_verdict": "not_applicable",
        "verdict_basis": ("학습 데이터가 없어 train_mean / train_std 를 알 수 없다. "
                          "정규화를 되돌릴 수 없어 수율 퍼센트를 낼 수 없다. "
                          "저자 기록 r2 도 0.095~0.388 로 낮다."),
    })
    comp.append({
        "model": "DRFP + 회귀",
        "source": "rxn_yields / drfp",
        "inference_ran": False,
        "produces_percent_scale": False,
        "independent_eval_set": "수행 안 함",
        "independent_r2": None,
        "independent_mae_pp": None,
        "constant_baseline_mae_pp": None,
        "applicability_verdict": "not_evaluated",
        "verdict_basis": ("대상 반응 유형의 수율 학습 데이터가 ORD 안에 "
                          "피페라진 고리 형성 기준 19건뿐이라, 새로 회귀 모델을 "
                          "학습해도 검증 가능한 성능을 얻을 수 없다. "
                          "확장을 수행하지 않은 근거를 남긴다."),
    })
    with open(os.path.join(AN, "yield_model_comparison.csv"), "w",
              encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(comp[0].keys()))
        w.writeheader()
        w.writerows(comp)

    print("예측 %d행 (유효 %d / 미채택 %d)" % (len(rows), len(accepted),
                                       len(rejected)))
    print("미채택 사유 분포: %s" % dict(rc))
    print("경로 %d개, 유효 수율이 하나라도 있는 경로 %d개"
          % (len(rsum),
             sum(1 for r in rsum if r["reactions_with_accepted_yield"] > 0)))
    print("선정 경로: %s" % ", ".join("%s(%s)" % (k, v["role"])
                                  for k, v in detail.items()))
    print("저장 완료")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
