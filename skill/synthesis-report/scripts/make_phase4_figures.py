# -*- coding: utf-8 -*-
"""Phase 4 수율 예측 결과를 그림으로 낸다 (Phase 4 §17).

유효한 수율을 얻지 못한 것이 결과이므로, 그림도 '왜 채택하지 못했는가'를
보이도록 만든다. 없는 값을 그리지 않는다.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from collections import OrderedDict, Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

TEAL, NAVY, GRAY = "#006D70", "#162B48", "#47596B"
PURPLE, RED, AMBER = "#644D99", "#B3261E", "#8A6100"
GREEN = "#2E6B3E"


def setup_font():
    for name in ("Malgun Gothic", "NanumGothic", "Noto Sans CJK KR"):
        try:
            font_manager.findfont(name, fallback_to_default=False)
            plt.rcParams["font.family"] = name
            break
        except Exception:
            continue
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 160
    plt.rcParams["savefig.dpi"] = 160
    plt.rcParams["font.size"] = 11


def save(fig, path, manifest, title, sources, priority, note=None):
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    manifest.append(OrderedDict([
        ("file", os.path.basename(path)), ("title", title),
        ("data_sources", sources), ("report_priority", priority),
        ("note", note)]))
    print("  %s" % os.path.basename(path))


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv=None):
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--yield-dir", required=True)
    args = ap.parse_args(argv)
    setup_font()

    YD = args.yield_dir
    AN = os.path.join(YD, "analysis")
    RM = os.path.join(YD, "raw_model_outputs")
    FG = os.path.join(YD, "figures")
    os.makedirs(FG, exist_ok=True)
    man = []

    met = load(os.path.join(AN, "heldout_metrics.json"))
    es = met["evaluation_sets"]
    ctl = met["negative_control"]

    LBL = {
        "ord_test_general": "ORD test 무작위",
        "ord_test_aryl_cs": "ORD test\n아릴 C-S 결합",
        "ord_test_n_aryl_pz": "ORD test\nN-아릴피페라진",
        "ord_test_pz_ring": "ORD test\n피페라진 고리",
        "bh_test1_heldout": "BH Test1\nheld-out",
        "bh_random400": "BH 무작위 400",
    }
    keys = [k for k in LBL if es.get(k, {}).get("status") == "measured"]

    # --- 그림 1: 평가집합별 R2 (중복 여부 표시) ---
    fig, ax = plt.subplots(figsize=(9.2, 4.6))
    r2 = [es[k]["r2"] for k in keys]
    cols = [TEAL if es[k]["independent_validation"] else RED for k in keys]
    bars = ax.bar(range(len(keys)), r2, color=cols)
    ax.axhline(0.50, color=NAVY, ls="--", lw=1.2,
               label="적용 가능 판정 기준 R² = 0.50")
    ax.axhline(0.0, color=GRAY, lw=0.8)
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels([LBL[k] for k in keys], fontsize=9)
    ax.set_ylabel("결정계수 R²")
    ax.set_title("ReactionT5v2-yield 평가집합별 성능\n"
                 "청록 = 학습 중복 확인되지 않음, 빨강 = 중복 확인됨", fontsize=11)
    for i, (b, k) in enumerate(zip(bars, keys)):
        v = es[k]["r2"]
        ax.text(i, v + (0.02 if v >= 0 else -0.025),
                "%.3f (n=%d)" % (v, es[k]["n"]), ha="center",
                fontsize=8.5, va="bottom" if v >= 0 else "top")
    ax.legend(fontsize=9, loc="upper left")
    ax.set_ylim(min(-0.45, min(r2) - 0.28), 0.95)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    save(fig, os.path.join(FG, "p4_fig01_r2_by_eval_set.png"), man,
         "평가집합별 R² 과 학습 중복 여부",
         ["analysis/heldout_metrics.json"], "high",
         "BH 의 높은 R² 는 학습 중복 때문이다. 독립 평가는 0.31~0.36 이다.")

    # --- 그림 2: 모델 MAE 대 상수 기준선 ---
    rows = list(csv.DictReader(open(os.path.join(AN, "baseline_comparison.csv"),
                                    encoding="utf-8-sig")))
    sub = [r for r in rows if r["baseline"].startswith("평가집합 평균")]
    sub = [r for r in sub if r["eval_set"] in keys]
    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    x = range(len(sub))
    w = 0.38
    mm = [float(r["model_mae"]) for r in sub]
    bb = [float(r["mae_percentage_points"]) for r in sub]
    ax.bar([i - w / 2 for i in x], mm, w, color=TEAL, label="ReactionT5v2-yield")
    ax.bar([i + w / 2 for i in x], bb, w, color=GRAY,
           label="상수 기준선 (평균을 항상 답함)")
    ax.set_xticks(list(x))
    ax.set_xticklabels([LBL[r["eval_set"]] for r in sub], fontsize=9)
    ax.set_ylabel("평균 절대 오차 (퍼센트포인트)")
    ax.set_title("모델과 상수 기준선의 오차 비교", fontsize=11)
    for i, (a, b) in enumerate(zip(mm, bb)):
        ax.text(i - w / 2, a + 0.4, "%.1f" % a, ha="center", fontsize=8.5)
        ax.text(i + w / 2, b + 0.4, "%.1f" % b, ha="center", fontsize=8.5)
    ax.legend(fontsize=9)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    save(fig, os.path.join(FG, "p4_fig02_model_vs_baseline_mae.png"), man,
         "모델 오차와 상수 기준선 오차",
         ["analysis/baseline_comparison.csv"], "high",
         "피페라진 고리 형성에서는 상수 기준선이 모델보다 낫다.")

    # --- 그림 3: 예측 분산 압축 ---
    fig, ax = plt.subplots(figsize=(9.4, 4.6))
    tgt = met["target_prediction_summary"]
    labels, psd, tsd = [], [], []
    for k in keys:
        labels.append(LBL[k]); psd.append(es[k]["prediction_sd"])
        tsd.append(es[k]["true_sd"])
    for v, lab in (("no_reagent", "대상 357개\n(조건 없음)"),
                   ("phase3_top1", "대상 357개\n(Phase 3 조건)")):
        if v in tgt:
            labels.append(lab); psd.append(tgt[v]["target_prediction_sd"])
            tsd.append(None)
    x = range(len(labels)); w = 0.38
    ax.bar([i - w / 2 for i in x], psd, w, color=PURPLE, label="예측값의 표준편차")
    ax.bar([i + w / 2 for i in x], [t if t else 0 for t in tsd], w,
           color=GRAY, label="실제 수율의 표준편차 (아는 경우만)")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("표준편차 (퍼센트포인트)")
    ax.set_title("예측값이 얼마나 퍼져 있는가\n"
                 "대상 반응에서는 예측이 좁은 구간에 몰린다", fontsize=11)
    for i, v in enumerate(psd):
        ax.text(i - w / 2, v + 0.3, "%.1f" % v, ha="center", fontsize=8.5)
    ax.legend(fontsize=9)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    save(fig, os.path.join(FG, "p4_fig03_prediction_spread.png"), man,
         "예측값 분산 비교",
         ["analysis/heldout_metrics.json"], "high",
         "대상 반응의 예측 분산이 평가집합보다 뚜렷이 좁다.")

    # --- 그림 4: 음성 대조군 ---
    if ctl.get("status") == "measured":
        gm = ctl["group_means"]; gc = ctl["group_counts"]
        order = ["원본", "무관한 생성물", "불가능", "질량수지 위반", "항등",
                 "역방향", "잘 알려진 반응"]
        order = [o for o in order if o in gm]
        fig, ax = plt.subplots(figsize=(9.0, 4.4))
        cols = [TEAL if o == "원본" else (GREEN if o == "잘 알려진 반응" else RED)
                for o in order]
        v = [gm[o] for o in order]
        ax.bar(range(len(order)), v, color=cols)
        ax.set_xticks(range(len(order)))
        ax.set_xticklabels(["%s\n(n=%d)" % (o, gc[o]) for o in order],
                           fontsize=9)
        ax.set_ylabel("모델 출력 (%)")
        ax.set_title("음성 대조군: 성립하지 않는 반응도 비슷한 값을 받는다\n"
                     "청록 = 대상 반응 원본, 빨강 = 성립하지 않는 반응, "
                     "초록 = 잘 알려진 반응", fontsize=11)
        for i, y in enumerate(v):
            ax.text(i, y + 0.8, "%.1f" % y, ha="center", fontsize=9)
        ax.set_ylim(0, 100)
        ax.grid(axis="y", alpha=0.3)
        ax.set_axisbelow(True)
        save(fig, os.path.join(FG, "p4_fig04_negative_controls.png"), man,
             "음성 대조군 비교",
             ["raw_model_outputs/reactiont5_controls.json"], "high",
             "출력이 화학적 성립 여부를 반영하지 않는다는 근거다.")

    # --- 그림 5: 예측 대 실제 산점도 ---
    pairs = {}
    for k, fn in (("ord_test_aryl_cs", "reactiont5_ord_test_aryl_cs.json"),
                  ("bh_test1_heldout", "reactiont5_bh_test1_heldout.json")):
        p = os.path.join(RM, fn)
        if os.path.exists(p):
            d = load(p)
            pairs[k] = [(x["clipped_prediction_percent"],
                         x["true_yield_percent"]) for x in d["predictions"]
                        if x.get("true_yield_percent") is not None]
    if pairs:
        fig, axes = plt.subplots(1, len(pairs), figsize=(5.1 * len(pairs), 4.8))
        if len(pairs) == 1:
            axes = [axes]
        for ax, (k, pv) in zip(axes, pairs.items()):
            ax.scatter([b for _, b in pv], [a for a, _ in pv], s=7,
                       alpha=0.3,
                       color=TEAL if es[k]["independent_validation"] else RED)
            ax.plot([0, 100], [0, 100], color=NAVY, ls="--", lw=1)
            ax.set_xlabel("실제 수율 (%)")
            ax.set_ylabel("모델 예측 (%)")
            ax.set_xlim(-2, 102); ax.set_ylim(-2, 102)
            ax.set_title("%s\nR²=%.3f  MAE=%.1f %%p  n=%d\n%s"
                         % (LBL[k].replace("\n", " "), es[k]["r2"],
                            es[k]["mae_percentage_points"], es[k]["n"],
                            "학습 중복 확인되지 않음"
                            if es[k]["independent_validation"]
                            else "학습 중복 확인됨"), fontsize=10)
            ax.grid(alpha=0.3)
            ax.set_axisbelow(True)
        save(fig, os.path.join(FG, "p4_fig05_pred_vs_true.png"), man,
             "예측 대 실제 수율 산점도",
             ["raw_model_outputs/"], "high",
             "왼쪽이 독립 평가, 오른쪽이 학습 중복이 확인된 평가다.")

    # --- 그림 6: 대상 예측 분포 대 ORD 실제 분포 ---
    tp = {}
    for v in ("no_reagent", "phase3_top1"):
        p = os.path.join(RM, "reactiont5_all_%s.json" % v)
        if os.path.exists(p):
            tp[v] = [x["clipped_prediction_percent"]
                     for x in load(p)["predictions"]]
    ordt = os.path.join(RM, "reactiont5_ord_test_general.json")
    if tp and os.path.exists(ordt):
        od = load(ordt)
        true_y = [x["true_yield_percent"] for x in od["predictions"]
                  if x.get("true_yield_percent") is not None]
        fig, ax = plt.subplots(figsize=(9.2, 4.6))
        bins = [i * 5 for i in range(21)]
        ax.hist(true_y, bins=bins, density=True, alpha=0.45, color=GRAY,
                label="ORD test 실제 수율 (n=%d)" % len(true_y))
        for (v, lab, c) in (("no_reagent", "대상 357개 예측 (조건 없음)", TEAL),
                            ("phase3_top1", "대상 357개 예측 (Phase 3 조건)",
                             PURPLE)):
            if v in tp:
                ax.hist(tp[v], bins=bins, density=True, histtype="step",
                        lw=2, color=c, label=lab)
        ax.set_xlabel("수율 (%)")
        ax.set_ylabel("밀도")
        ax.set_title("실제 수율 분포와 대상 반응 예측 분포", fontsize=11)
        ax.legend(fontsize=9)
        ax.grid(alpha=0.3)
        ax.set_axisbelow(True)
        save(fig, os.path.join(FG, "p4_fig06_distribution.png"), man,
             "실제 수율 분포와 대상 예측 분포",
             ["raw_model_outputs/"], "medium",
             "실제 분포는 넓고 양 끝이 두텁지만 예측은 중앙에 몰린다.")

    # --- 그림 7: 선정 경로 단계별 출력과 판정 ---
    sel = load(os.path.join(AN, "selected_route_yield_results.json"))["routes"]
    items = []
    ROLE = {"primary_route": "대표", "alternative_route": "대안",
            "research_route": "연구용"}
    for rid, r in sel.items():
        for s in r["steps"]:
            items.append((("%s %s\n%s" % (ROLE.get(r["role"], r["role"]), rid,
                                          s["reaction_id"])),
                          s["model_output_percent_no_conditions"],
                          s["applicability_status"],
                          s["expected_absolute_error_percentage_points"]))
    if items:
        fig, ax = plt.subplots(figsize=(9.2, 4.6))
        x = range(len(items))
        cmap = {"applicable": GREEN, "conditional": AMBER,
                "uncertain": PURPLE, "not_applicable": RED}
        vals = [i[1] for i in items]
        errs = [i[3] or 0 for i in items]
        ax.bar(list(x), vals, color=[cmap.get(i[2], GRAY) for i in items],
               yerr=errs, capsize=4, ecolor=NAVY, alpha=0.95)
        ax.set_xticks(list(x))
        ax.set_xticklabels([i[0] for i in items], fontsize=8.5)
        ax.set_ylabel("모델 출력 (%) · 막대는 해당 유형의 평균 절대 오차")
        ax.set_title("선정 경로 단계별 모델 출력과 적용 가능성 판정\n"
                     "보라 = uncertain, 빨강 = not_applicable "
                     "(어느 것도 유효 수율로 채택하지 않았다)", fontsize=11)
        for i, (lab, v, st, e) in enumerate(items):
            ax.text(i, v + (e or 0) + 1.5, "%.1f" % v, ha="center", fontsize=9)
        ax.set_ylim(0, 100)
        ax.grid(axis="y", alpha=0.3)
        ax.set_axisbelow(True)
        save(fig, os.path.join(FG, "p4_fig07_selected_routes.png"), man,
             "선정 경로 단계별 모델 출력과 판정",
             ["analysis/selected_route_yield_results.json"], "high",
             "오차 막대는 해당 반응 유형의 독립 평가 MAE 다.")

    with open(os.path.join(YD, "manifests", "figure_manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump({"figure_count": len(man),
                   "note": "유효한 수율을 얻지 못한 근거를 보이는 그림들이다.",
                   "figures": man}, fh, ensure_ascii=False, indent=2)
    print("\n그림 %d개 생성" % len(man))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
