# -*- coding: utf-8 -*-
"""Phase 5 문헌 검증 결과를 그림으로 낸다 (§17).

핵심 그림만 만든다. 없는 값은 그리지 않고, 확보하지 못한 근거를 확보한 것처럼
보이게 하지 않는다.
"""
from __future__ import annotations
import argparse, csv, json, os
from collections import OrderedDict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Patch

TEAL, NAVY, GRAY = "#006D70", "#162B48", "#47596B"
PURPLE, RED, AMBER = "#644D99", "#B3261E", "#8A6100"
GREEN = "#2E6B3E"
LEVEL_COLOR = {"A": GREEN, "B": TEAL, "C": AMBER, "D": GRAY, "U": RED}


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
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    manifest.append(OrderedDict([
        ("file", os.path.basename(path)), ("title", title),
        ("data_sources", sources), ("report_priority", priority), ("note", note)]))
    print("  %s" % os.path.basename(path))


def main(argv=None):
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--lit-dir", required=True)
    a = ap.parse_args(argv)
    setup_font()
    an = os.path.join(a.lit_dir, "analysis")
    fg = os.path.join(a.lit_dir, "figures"); os.makedirs(fg, exist_ok=True)
    match = json.load(open(os.path.join(an, "reaction_literature_match.json"), encoding="utf-8"))
    cond = json.load(open(os.path.join(an, "condition_comparison.json"), encoding="utf-8"))
    yev = json.load(open(os.path.join(an, "yield_evidence.json"), encoding="utf-8"))
    man = []
    order = {"대표": 0, "대안": 1, "연구용": 2}
    per = sorted(match["per_reaction"],
                 key=lambda p: (order.get(p["route_role"].split("/")[0], 3), p["reaction_id"]))

    # --- 그림 1. 반응별 문헌 근거 일치 수준 ---
    fig, ax = plt.subplots(figsize=(10.2, 4.3))
    labels = ["%s\n%s (%s)" % (p["reaction_id"], p["route_role"], p["route_id"]) for p in per]
    y = range(len(per))
    for i, p in enumerate(per):
        lv = p["best_structural_match_level"]
        na, nb = p["level_a_count"], p["level_b_count"]
        ax.barh(i, na, color=LEVEL_COLOR["A"], height=0.52, label="Level A 정확 구조 일치" if i == 0 else None)
        ax.barh(i, nb, left=na, color=LEVEL_COLOR["B"], height=0.52, label="Level B 부분 일치" if i == 0 else None)
        total = na + nb
        if total == 0:
            ax.text(0.08, i, "Level A·B 사례 없음 (Level C 참고 자료만)",
                    va="center", ha="left", color=AMBER, fontsize=10, fontweight="bold")
        else:
            txt = "최선 %s" % lv
            if p["experimental_literature_yield"]:
                txt += " · 원문 확인 실험 수율 %s%%" % ", ".join(
                    str(x["value_percent"]) for x in p["experimental_literature_yield"])
            else:
                txt += " · 원문 확인 수율 없음"
            ax.text(total + 0.12, i, txt, va="center", ha="left", fontsize=10, color=NAVY)
    ax.set_yticks(list(y)); ax.set_yticklabels(labels, fontsize=10)
    ax.invert_yaxis()
    ax.set_xlim(0, 7.6)
    ax.set_xlabel("일치 사례 수 (문헌 실험 예시 기준)")
    ax.set_title("그림 1. 선정 경로 각 단계의 문헌 근거 일치 수준\n"
                 "구조 일치는 RDKit canonical SMILES 와 형성 결합으로 판정했다",
                 fontsize=12, color=NAVY, loc="left")
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.25)
    save(fig, os.path.join(fg, "p5_fig01_match_level.png"), man,
         "선정 경로 각 단계의 문헌 근거 일치 수준",
         ["analysis/reaction_literature_match.json"], 1,
         "대표 경로 X004 는 Level A·B 사례가 없고, 대안 경로의 X019 만 Level A 다.")

    # --- 그림 2. 조건 모델 성분 범주별 문헌 대조 ---
    rows = list(csv.DictReader(open(os.path.join(an, "condition_comparison_summary.csv"),
                                    encoding="utf-8-sig")))
    fig, ax = plt.subplots(figsize=(10.2, 4.6))
    labs, t1, t15, miss = [], [], [], []
    for r in rows:
        n = lambda s: len([x for x in s.split("; ") if x])
        labs.append("%s vs %s\n[구조 %s]" % (r["reaction_id"], r["example_id"],
                                            r["structural_match_level"]))
        a1 = n(r["matched_in_top1"]); a15 = n(r["matched_in_top15"]); m = n(r["missing_from_all_15"])
        t1.append(a1); t15.append(a15 - a1); miss.append(m)
    x = range(len(rows))
    ax.bar(x, t1, color=GREEN, label="top-1 에서 일치")
    ax.bar(x, t15, bottom=t1, color=TEAL, label="top-2~15 에서만 일치")
    ax.bar(x, miss, bottom=[p + q for p, q in zip(t1, t15)], color=RED,
           label="후보 15개 전부에서 누락")
    ax.set_xticks(list(x)); ax.set_xticklabels(labs, fontsize=8.5)
    ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.set_ylabel("문헌 조건 성분 범주 수", labelpad=8)
    ax.set_title("그림 2. Parrot 조건 예측과 문헌 조건의 성분 범주 대조\n"
                 "범주가 일치해도 당량·온도·시간·투입 순서는 비교하지 않았다",
                 fontsize=12, color=NAVY, loc="left")
    ax.legend(frameon=False, fontsize=9, ncol=3, loc="upper center",
              bbox_to_anchor=(0.5, -0.22))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    save(fig, os.path.join(fg, "p5_fig02_condition_match.png"), man,
         "Parrot 조건 예측과 문헌 조건의 성분 범주 대조",
         ["analysis/condition_comparison_summary.csv"], 2,
         "X005 에서 다이아조화 시약이 15개 후보 전부에서 누락된 것이 핵심 결과다.")

    # --- 그림 3. 세 가지 값의 구분 ---
    fig, ax = plt.subplots(figsize=(10.2, 4.6))
    yrows = [r for r in yev["rows"]]
    yrows.sort(key=lambda r: (order.get(r["route_role"].split("/")[0], 3), r["reaction_id"]))
    labs = ["%s\n%s" % (r["reaction_id"], r["route_role"]) for r in yrows]
    x = list(range(len(yrows)))
    mo = [r["model_output_no_reagent"] for r in yrows]
    ax.bar([i - 0.22 for i in x], mo, width=0.36, color=GRAY, alpha=0.55,
           hatch="///", edgecolor=GRAY, linewidth=0.8,
           label="① ReactionT5 원시 출력 (측정값 아님)")
    for i, v in zip(x, mo):
        ax.text(i - 0.22, v + 1.2, "%.1f" % v, ha="center", fontsize=9, color=GRAY)
    lit_any = False
    for i, r in enumerate(yrows):
        if r["experimental_literature_yield"]:
            v = float(r["experimental_literature_yield"].split("%")[0])
            ax.bar(i + 0.22, v, width=0.36, color=GREEN,
                   label="③ 문헌 실험 수율 (원문 확인)" if not lit_any else None)
            ax.text(i + 0.22, v + 1.2, "%.0f" % v, ha="center", fontsize=9, color=GREEN)
            lit_any = True
        else:
            ax.text(min(i + 0.22, len(yrows) - 1 + 0.10), 2.0, "문헌\n근거\n없음",
                    ha="center", va="bottom", fontsize=8.5, color=RED)
    ax.axhline(0, color=NAVY, lw=0.8)
    ax.set_xticks(x); ax.set_xticklabels(labs, fontsize=9.5)
    ax.set_ylim(0, 100); ax.set_xlim(-0.65, len(yrows) - 0.35)
    ax.set_ylabel("백분율 (%)\n※ ①과 ③은 서로 다른 양이다", labelpad=10, fontsize=10)
    ax.set_title("그림 3. 모델 원시 출력과 문헌 실험 수율은 다른 값이다\n"
                 "② 검증을 통과한 AI 수율(accepted_yield_percent)은 5종 모두 null 이라 막대가 없다",
                 fontsize=12, color=NAVY, loc="left")
    h, l = ax.get_legend_handles_labels()
    h.append(Patch(facecolor="none", edgecolor=RED, hatch="xxx"))
    l.append("② 채택된 AI 수율: 해당 없음 (전부 null)")
    ax.legend(h, l, frameon=False, fontsize=9, loc="upper center",
              bbox_to_anchor=(0.5, -0.17), ncol=3)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    save(fig, os.path.join(fg, "p5_fig03_three_values.png"), man,
         "모델 원시 출력과 문헌 실험 수율의 구분",
         ["analysis/yield_evidence.json"], 1,
         "같은 축에 그렸다고 해서 비교 가능하다는 뜻이 아니다. 문헌값은 4-클로로벤조산염 "
         "기준 단리 수율이고 모델 출력은 유리 염기 기준 회귀 출력이며 사례는 1건이다.")

    json.dump(dict(figures=man, count=len(man),
                   rule="실제 검증된 데이터만 사용했다. 확보하지 못한 근거는 "
                        "'없음' 으로 표시하고 값을 그리지 않았다 (§17).",
                   report_candidates=[m["file"] for m in man if m["report_priority"] == 1]),
              open(os.path.join(an, "figure_manifest.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("그림 %d장" % len(man))


if __name__ == "__main__":
    main()
