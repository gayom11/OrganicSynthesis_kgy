# -*- coding: utf-8 -*-
"""수율 모델의 적용 가능성을 판정한다 (Phase 4 §6, §9, §10).

판정 기준을 먼저 적어 두고 그대로 적용한다. 수율값을 얻기 위해 기준을 나중에
고치지 않는다 (§25.8).

모델 수준 관문
  G1 실제 추론이 성공했는가
  G2 대상 반응 유형에 대해 '학습에 쓰이지 않은 데이터'로 측정한 성능이 있는가
  G3 그 성능이 상수 기준선(학습 평균을 항상 답하기)보다 뚜렷이 나은가
  G4 이 화학 공간에서 모델이 화학적으로 성립하는 반응과 성립하지 않는 반응을
     구분하는가 (음성 대조군)
  G5 대상 반응에 대한 예측 분산이, 성능이 측정된 집합에서의 예측 분산과
     견줄 만한가

반응 수준 관문
  R1 입력이 모델 형식으로 온전히 표현되었는가 (파싱 실패, 절단 없음)
  R2 예측이 출력 범위 밖으로 나가 잘리지 않았는가

판정
  applicable      G1~G5 전부 통과하고 R1, R2 통과
  conditional     G1~G3 통과, G4 또는 G5 미통과. 오차 한계를 명시하면 참고 가능
  uncertain       G2 의 성능 근거가 표본 부족 등으로 부실함
  not_applicable  G1~G3 중 하나라도 미통과, 또는 수율 단위로 변환 자체가 불가능
  not_evaluated   추론을 수행하지 않음

적용 가능성 판정이 부정적이면 accepted_yield_percent 는 null 로 둔다. 추론이
성공했더라도 마찬가지다 (§25.2).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys

# 대상 반응 분류 -> 성능을 측정한 평가 집합
CLASS_TO_EVAL = {
    "C-S 결합 형성": "ord_test_aryl_cs",
    "고리 형성 (C-N 2개)": "ord_test_pz_ring",
    "C-N 결합 형성": "ord_test_n_aryl_pz",
    "작용기 변환": "ord_test_general",
    "기타 반응": "ord_test_general",
    "C-O 결합 형성": "ord_test_general",
}
MIN_EVAL_N = 100          # 성능 근거로 인정할 최소 표본 수
MIN_R2 = 0.50             # 상수 기준선 대비 '뚜렷이 낫다'고 볼 최소 R2
SPREAD_RATIO_MIN = 0.70   # 대상 예측 분산 / 평가집합 예측 분산


def sd(v):
    if len(v) < 2:
        return 0.0
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def baseline_metrics(true_vals, constant):
    n = len(true_vals)
    mt = sum(true_vals) / n
    sse = sum((constant - b) ** 2 for b in true_vals)
    sst = sum((b - mt) ** 2 for b in true_vals)
    return {
        "n": n,
        "constant_prediction": round(constant, 4),
        "mae_percentage_points": round(
            sum(abs(constant - b) for b in true_vals) / n, 4),
        "rmse_percentage_points": round(math.sqrt(sse / n), 4),
        "r2": round(1 - sse / sst, 6) if sst else None,
    }


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--yield-dir", required=True,
                    help="results/.../yield_prediction")
    ap.add_argument("--reaction-list", required=True)
    args = ap.parse_args(argv)

    RM = os.path.join(args.yield_dir, "raw_model_outputs")
    AN = os.path.join(args.yield_dir, "analysis")
    os.makedirs(AN, exist_ok=True)

    rl = {i["reaction_id"]: i
          for i in load(args.reaction_list)["reactions"]}

    # ---------- 1. 평가 집합별 성능 ----------
    EVALS = {
        "ord_test_general": ("reactiont5_ord_test_general.json",
                             "ORD test 분할 무작위 표본",
                             "확인되지 않음 (저자 test 분할)"),
        "ord_test_aryl_cs": ("reactiont5_ord_test_aryl_cs.json",
                             "ORD test 분할 아릴 C-S 결합 형성 후보",
                             "확인되지 않음 (저자 test 분할)"),
        "ord_test_n_aryl_pz": ("reactiont5_ord_test_n_aryl_pz.json",
                               "ORD test 분할 N-아릴피페라진 형성 후보",
                               "확인되지 않음 (저자 test 분할)"),
        "ord_test_pz_ring": ("reactiont5_ord_test_pz_ring.json",
                             "ORD test 분할 피페라진 고리 형성 후보",
                             "확인되지 않음 (저자 test 분할)"),
        "bh_test1_heldout": ("reactiont5_bh_test1_heldout.json",
                             "Dreher-Doyle BH Test1 held-out",
                             "중복 확인됨. 반응 핵심 15/15 가 ORD 분할에 존재"),
        "bh_random400": ("reactiont5_bh400.json",
                         "Dreher-Doyle BH 무작위 400건",
                         "중복 확인됨. 반응 핵심 15/15 가 ORD 분할에 존재"),
    }
    metrics = {}
    baselines = []
    val_rows = []
    for key, (fn, label, contam) in EVALS.items():
        p = os.path.join(RM, fn)
        if not os.path.exists(p):
            metrics[key] = {"status": "not_run", "label": label}
            print("없음: %s" % fn)
            continue
        d = load(p)
        ev = d.get("evaluation")
        preds = [x["clipped_prediction_percent"] for x in d["predictions"]]
        truth = [x.get("true_yield_percent") for x in d["predictions"]]
        pairs = [(a, b) for a, b in zip(preds, truth) if b is not None]
        pv = [a for a, _ in pairs]
        tv = [b for _, b in pairs]
        metrics[key] = {
            "status": "measured",
            "label": label,
            "n": len(pairs),
            "contamination_check": contam,
            "independent_validation": contam.startswith("확인되지 않음"),
            "r2": ev.get("r2") if ev else None,
            "pearson_r": ev.get("pearson_r") if ev else None,
            "mae_percentage_points": ev.get("mae_percentage_points") if ev else None,
            "rmse_percentage_points": ev.get("rmse_percentage_points") if ev else None,
            "prediction_sd": round(sd(pv), 4),
            "true_sd": round(sd(tv), 4),
            "prediction_mean": round(sum(pv) / len(pv), 4) if pv else None,
            "true_mean": round(sum(tv) / len(tv), 4) if tv else None,
            "variance_compression_ratio": (round(sd(pv) / sd(tv), 4)
                                           if sd(tv) else None),
        }
        if tv:
            mt = sum(tv) / len(tv)
            b_mean = baseline_metrics(tv, mt)
            b_mean["baseline"] = "평가집합 평균을 항상 답함"
            b_63 = baseline_metrics(tv, 63.0)
            b_63["baseline"] = "ORD 학습 분포 평균(63%)을 항상 답함"
            for b in (b_mean, b_63):
                b["eval_set"] = key
                b["model_mae"] = metrics[key]["mae_percentage_points"]
                b["model_rmse"] = metrics[key]["rmse_percentage_points"]
                b["model_r2"] = metrics[key]["r2"]
                b["model_beats_baseline_mae"] = (
                    metrics[key]["mae_percentage_points"] is not None and
                    metrics[key]["mae_percentage_points"] < b["mae_percentage_points"])
                baselines.append(b)
            for (a, b) in pairs:
                val_rows.append({"eval_set": key, "prediction_percent": a,
                                 "true_yield_percent": b,
                                 "absolute_error": round(abs(a - b), 4)})
        print("%-20s n=%5d  R2 %s  MAE %s  예측sd %.2f / 실제sd %.2f  [%s]"
              % (key, len(pairs), metrics[key]["r2"],
                 metrics[key]["mae_percentage_points"],
                 metrics[key]["prediction_sd"], metrics[key]["true_sd"],
                 "독립" if metrics[key]["independent_validation"] else "중복"))

    # ---------- 2. 음성 대조군 (G4) ----------
    ctl_p = os.path.join(RM, "reactiont5_controls.json")
    control = {"status": "not_run"}
    if os.path.exists(ctl_p):
        cd = load(ctl_p)
        src = {c["id"]: c for c in load(
            os.path.join(args.yield_dir, "raw", "eval_input_controls.json"))}
        g = {}
        for pr in cd["predictions"]:
            kind = src[pr["id"]]["control_kind"]
            g.setdefault(kind, []).append(pr["clipped_prediction_percent"])
        orig = g.get("원본", [])
        invalid = (g.get("불가능", []) + g.get("질량수지 위반", []) +
                   g.get("무관한 생성물", []) + g.get("항등", []) +
                   g.get("역방향", []))
        control = {
            "status": "measured",
            "group_means": {k: round(sum(v) / len(v), 4) for k, v in g.items()},
            "group_counts": {k: len(v) for k, v in g.items()},
            "original_mean": round(sum(orig) / len(orig), 4) if orig else None,
            "chemically_invalid_mean": (round(sum(invalid) / len(invalid), 4)
                                        if invalid else None),
            "separates_valid_from_invalid": (
                bool(orig) and bool(invalid) and
                (sum(orig) / len(orig)) > (sum(invalid) / len(invalid))),
            "interpretation": (
                "이 모델은 실제 반응만으로 학습된 회귀 모델이므로 '성립하지 않는 "
                "반응'에 낮은 값을 낼 이유가 없다. 따라서 이 결과는 모델이 고장났다는 "
                "뜻이 아니라, 출력이 화학적 성립 여부를 반영하지 않는다는 뜻이다. "
                "중간 범위 출력만으로 그 반응이 실제로 진행된다고 볼 근거가 없다."),
        }
        print("\n음성 대조군: 원본 평균 %.2f%% vs 성립하지 않는 반응 평균 %.2f%% "
              "-> 구분 %s" % (control["original_mean"],
                            control["chemically_invalid_mean"],
                            "함" if control["separates_valid_from_invalid"]
                            else "못함"))

    # ---------- 3. 대상 예측 ----------
    targets = {}
    for variant in ("no_reagent", "phase3_top1"):
        p = os.path.join(RM, "reactiont5_all_%s.json" % variant)
        if os.path.exists(p):
            targets[variant] = load(p)

    nn_p = os.path.join(AN, "nearest_neighbor_evidence.json")
    nn = {}
    if os.path.exists(nn_p):
        nn = {x["reaction_id"]: x for x in load(nn_p)["targets"]}

    # ---------- 4. 판정 ----------
    rows = []
    gate_summary = {}
    for variant, d in targets.items():
        tp = [x["clipped_prediction_percent"] for x in d["predictions"]]
        target_sd = sd(tp)
        for pr in d["predictions"]:
            rid = pr["reaction_id"]
            cls = rl[rid]["reaction_class"]
            ekey = CLASS_TO_EVAL.get(cls, "ord_test_general")
            em = metrics.get(ekey, {})
            if em.get("status") != "measured" or not em.get("n"):
                em = metrics.get("ord_test_general", {})
                ekey_used = "ord_test_general"
                class_specific = False
            else:
                ekey_used = ekey
                class_specific = True

            g1 = True  # 추론 성공
            g2 = bool(em.get("independent_validation")) and \
                (em.get("n") or 0) >= MIN_EVAL_N
            g3 = (em.get("r2") is not None and em["r2"] >= MIN_R2)
            g4 = bool(control.get("separates_valid_from_invalid"))
            ratio = (target_sd / em["prediction_sd"]
                     if em.get("prediction_sd") else None)
            g5 = ratio is not None and ratio >= SPREAD_RATIO_MIN
            r1 = (not pr["input_truncated"] and
                  pr["component_status"]["reactant"] == "ok" and
                  pr["component_status"]["product"] == "ok")
            r2 = not pr["was_clipped"]

            if not g1:
                status = "not_evaluated"
            elif not g2:
                status = "uncertain"
            elif not g3:
                status = "not_applicable"
            elif not (g4 and g5):
                status = "conditional"
            elif r1 and r2:
                status = "applicable"
            else:
                status = "uncertain"

            reasons = []
            if not g2:
                reasons.append("해당 반응 유형의 독립 평가 표본이 %s건으로 부족하다"
                               % em.get("n"))
            if not g3:
                reasons.append("독립 평가 R2 %s 가 기준 %.2f 에 못 미친다"
                               % (em.get("r2"), MIN_R2))
            if not g4:
                reasons.append("음성 대조군에서 성립하지 않는 반응과 구분되지 않는다")
            if not g5:
                reasons.append("대상 예측 분산이 평가집합의 %.2f 배로 좁다"
                               % (ratio if ratio else 0))
            if not r1:
                reasons.append("입력 표현에 문제가 있다")
            if not r2:
                reasons.append("예측이 출력 범위 밖으로 나가 잘렸다")

            rows.append({
                "reaction_id": rid,
                "condition_variant": variant,
                "reaction_class": cls,
                "model": "ReactionT5v2-yield",
                "raw_model_output": pr["raw_model_output"],
                "model_output_percent": pr["clipped_prediction_percent"],
                "applicability_status": status,
                "accepted_yield_percent": (pr["clipped_prediction_percent"]
                                           if status == "applicable" else None),
                "evidence_eval_set": ekey_used,
                "evidence_is_class_specific": class_specific,
                "evidence_n": em.get("n"),
                "evidence_r2": em.get("r2"),
                "evidence_mae_percentage_points": em.get("mae_percentage_points"),
                "evidence_rmse_percentage_points": em.get("rmse_percentage_points"),
                "gate_G2_independent_performance": g2,
                "gate_G3_beats_threshold": g3,
                "gate_G4_separates_invalid": g4,
                "gate_G5_spread_comparable": g5,
                "target_prediction_sd": round(target_sd, 4),
                "eval_prediction_sd": em.get("prediction_sd"),
                "spread_ratio": round(ratio, 4) if ratio else None,
                "input_ok": r1,
                "not_clipped": r2,
                "max_tanimoto_to_measured_set": (
                    nn.get(rid, {}).get("max_tanimoto_to_reference")),
                "used_in_selected_route": rl[rid]["used_in_selected_route"],
                "used_in_route_count": rl[rid]["used_in_route_count"],
                "reason": " / ".join(reasons) if reasons else "기준 전부 충족",
            })
        gate_summary[variant] = {
            "target_prediction_sd": round(target_sd, 4),
            "target_prediction_mean": round(sum(tp) / len(tp), 4),
        }

    out_csv = os.path.join(AN, "applicability_assessment.csv")
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    from collections import Counter
    cnt = Counter((r["condition_variant"], r["applicability_status"])
                  for r in rows)
    print("\n판정 결과:")
    for (v, s), c in sorted(cnt.items()):
        print("  %-14s %-16s %d건" % (v, s, c))

    with open(os.path.join(AN, "heldout_metrics.json"), "w",
              encoding="utf-8") as fh:
        json.dump({
            "criteria": {
                "MIN_EVAL_N": MIN_EVAL_N, "MIN_R2": MIN_R2,
                "SPREAD_RATIO_MIN": SPREAD_RATIO_MIN,
                "note": "기준은 판정 전에 정했고 이후 바꾸지 않았다.",
            },
            "evaluation_sets": metrics,
            "negative_control": control,
            "target_prediction_summary": gate_summary,
            "class_to_eval_mapping": CLASS_TO_EVAL,
        }, fh, ensure_ascii=False, indent=2)

    with open(os.path.join(AN, "baseline_comparison.csv"), "w",
              encoding="utf-8-sig", newline="") as fh:
        if baselines:
            w = csv.DictWriter(fh, fieldnames=list(baselines[0].keys()))
            w.writeheader()
            w.writerows(baselines)

    with open(os.path.join(AN, "validation_predictions.csv"), "w",
              encoding="utf-8-sig", newline="") as fh:
        if val_rows:
            w = csv.DictWriter(fh, fieldnames=list(val_rows[0].keys()))
            w.writeheader()
            w.writerows(val_rows)

    print("\n저장: applicability_assessment.csv / heldout_metrics.json / "
          "baseline_comparison.csv / validation_predictions.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
