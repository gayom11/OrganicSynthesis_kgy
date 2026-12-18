# -*- coding: utf-8 -*-
"""Phase 6 비교 그림. 실제로 존재하는 결과만 그린다 (§13).

없는 값을 추정해 채우지 않는다. 데이터가 없으면 그 그림을 건너뛰고 이유를 적는다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import matplotlib.font_manager as fm

# 한글 글꼴
for cand in ("Malgun Gothic", "맑은 고딕", "NanumGothic", "Gulim"):
    if any(cand == f.name for f in fm.fontManager.ttflist):
        plt.rcParams["font.family"] = cand
        break
plt.rcParams["axes.unicode_minus"] = False

AZ = "#4C72B0"     # AiZynthFinder
SX = "#DD8452"     # SynthEx
NEU = "#8C8C8C"


def load(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def fig_strategy_mapping(out, m, manifest):
    """전략 → 기존 반응 대조. 전략 단계만 성공해도 그릴 수 있다.

    전략 문장을 줄바꿈해 전부 보여 준다. 잘라내지 않는다.
    """
    if not m or not m.get("strategies"):
        return None
    import textwrap
    from matplotlib.patches import FancyBboxPatch

    st = m["strategies"]
    wrapped = [textwrap.wrap(s["strategy_text"], 62) for s in st]
    rows = [len(w) for w in wrapped]
    # 행 높이를 글줄 수에 맞춘다
    unit = 0.30
    heights = [0.46 + unit * (r - 1) for r in rows]
    total = sum(heights) + 0.34 * (len(st) - 1)

    fig, ax = plt.subplots(figsize=(11.2, 1.9 + total * 1.15))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, total)
    ax.axis("off")

    y = total
    for s, w, h in zip(st, wrapped, heights):
        y -= h
        ok = s["matched"]
        ax.add_patch(FancyBboxPatch(
            (0.05, y), 6.95, h, boxstyle="round,pad=0.02,rounding_size=0.08",
            linewidth=1.2, edgecolor=(SX if ok else NEU),
            facecolor=("#FDF2EA" if ok else "#F2F2F2")))
        # 글줄 묶음을 패널 안에서 수직 중앙에 둔다
        top = y + h / 2 + (len(w) - 1) * unit / 2
        ax.text(0.28, top, "전략 %d" % s["strategy_index"],
                fontsize=9.5, fontweight="bold", color=(SX if ok else NEU),
                va="center")
        for i, line in enumerate(w):
            ax.text(1.18, top - i * unit, line, fontsize=9.2,
                    color="#222222", va="center")

        # 오른쪽 결과
        rid = ", ".join(s["matched_aizynth_reaction_ids"]) or "일치 없음"
        ax.annotate("", xy=(7.5, y + h / 2), xytext=(7.08, y + h / 2),
                    arrowprops=dict(arrowstyle="->", color=(AZ if ok else NEU),
                                    linewidth=1.6))
        ax.add_patch(FancyBboxPatch(
            (7.62, y + h / 2 - 0.26), 2.3, 0.52,
            boxstyle="round,pad=0.02,rounding_size=0.08",
            linewidth=1.2, edgecolor=(AZ if ok else NEU),
            facecolor=("#E8EEF7" if ok else "#F2F2F2")))
        ax.text(8.77, y + h / 2 + 0.06, rid, fontsize=11.5, fontweight="bold",
                color=(AZ if ok else NEU), ha="center", va="center")
        sub = s.get("aizynth_reaction_class") or ""
        if s.get("used_in_route_count") is not None:
            sub += "  ·  %d개 경로" % s["used_in_route_count"]
        if sub:
            ax.text(8.77, y + h / 2 - 0.16, sub, fontsize=7.8,
                    color="#555555", ha="center", va="center")
        y -= 0.34

    model = (manifest or {}).get("llm", {}).get("model_used_for_this_run", "")
    ax.set_title("SynthEx 전략(%s)과 AiZynthFinder 반응의 대조\n"
                 "전략 3개가 모두 기존 357개 반응 중 하나와 일치했다 (%d / %d)"
                 % (model, m["matched_count"], len(st)), fontsize=12, pad=16)
    fig.text(0.5, 0.022,
             "※ 전략 문장은 언어모델의 제안이다. 화합물명을 구조로 옮긴 매핑은 사람의 "
             "해석이며, 실험적 타당성이나 수율의 근거가 아니다.",
             ha="center", fontsize=8.4, color="#555555")
    fig.tight_layout(rect=(0, 0.055, 1, 1))
    p = out / "fig1_strategy_mapping.png"
    fig.savefig(p, dpi=200)
    plt.close(fig)
    return p.name


def fig_class_distribution(out, sc):
    """같은 분류기로 본 반응 유형 분포. 경로 수가 아니라 비율로 그린다."""
    if not sc:
        return None
    a = sc["aizynthfinder"]["reaction_class_counts"]
    s = sc["synthex"]["reaction_class_counts"]
    if not s:
        return None
    # 표본이 너무 적으면 분포로 그리지 않는다. 1단계를 100% 막대로 그리면
    # 모델이 그 유형에 치우쳤다는 잘못된 인상을 준다.
    MIN_STEPS = 3
    if sum(s.values()) < MIN_STEPS:
        raise ValueError("SynthEx 쪽 단계가 %d개뿐이라 분포로 제시하지 않는다 "
                         "(최소 %d개 필요). 1~2개를 비율로 그리면 치우침을 "
                         "과장한다." % (sum(s.values()), MIN_STEPS))
    keys = sorted(set(a) | set(s), key=lambda k: -(a.get(k, 0)))
    ta, ts = sum(a.values()) or 1, sum(s.values()) or 1
    fig, ax = plt.subplots(figsize=(10, 5.2))
    y = range(len(keys))
    h = 0.38
    ax.barh([i + h / 2 for i in y], [100 * a.get(k, 0) / ta for k in keys],
            height=h, color=AZ, label="AiZynthFinder (%d단계)" % ta)
    ax.barh([i - h / 2 for i in y], [100 * s.get(k, 0) / ts for k in keys],
            height=h, color=SX, hatch="///", alpha=0.9,
            label="SynthEx (%d단계)" % ts)
    ax.set_yticks(list(y))
    ax.set_yticklabels(keys, fontsize=9.5)
    ax.invert_yaxis()
    ax.set_xlabel("해당 유형이 차지하는 비율 (%)")
    ax.set_title("같은 분류기로 본 반응 유형 분포\n"
                 "단계 수가 크게 달라 비율로 비교한다. 성능 우열의 근거가 아니다.",
                 fontsize=11.5, pad=12)
    ax.legend(fontsize=9, loc="lower right")
    ax.grid(axis="x", alpha=0.3)
    ax.set_axisbelow(True)
    fig.tight_layout()
    p = out / "fig2_reaction_class_distribution.png"
    fig.savefig(p, dpi=200)
    plt.close(fig)
    return p.name


def fig_route_relation(out, cmp_summary):
    """경로 판정 분포. SynthEx 경로가 실제로 있을 때만 그린다."""
    if not cmp_summary or not cmp_summary.get("synthex_route_count"):
        return None
    ng = cmp_summary.get("not_generated", 0) or 0
    other = (cmp_summary["not_comparable"] or 0) - ng
    labels = ["경로 전체 일치", "일부 반응 일치", "기존 결과에서\n찾지 못함",
              "모델이 경로를\n생성하지 못함"]
    vals = [cmp_summary["exact_route_matches"], cmp_summary["partial_matches"],
            cmp_summary["not_found_in_aizynth"], ng]
    colors = [AZ, "#6FA8D6", SX, "#B0B0B0"]
    if other > 0:                      # 구조 검증을 통과하지 못한 경우
        labels.append("구조 검증\n미통과")
        vals.append(other)
        colors.append(NEU)
    if sum(vals) == 0:
        return None
    fig, ax = plt.subplots(figsize=(1.9 * len(labels), 4.6))
    bars = ax.bar(labels, vals, color=colors)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v, str(v), ha="center",
                va="bottom", fontweight="bold")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_ylabel("전략 항목 수")
    ax.set_ylim(0, max(vals) * 1.25 + 0.5)
    ax.set_title("SynthEx 전략별 결과와 AiZynthFinder 359개 경로의 관계\n"
                 "전략마다 한 항목이 만들어진다. '찾지 못함' 은 본 프로젝트 계산 결과 "
                 "대비 상대적 신규성이다.", fontsize=11, pad=12)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    fig.tight_layout()
    p = out / "fig3_route_relation.png"
    fig.savefig(p, dpi=200)
    plt.close(fig)
    return p.name


def main(a):
    base = Path(a.dir)
    out = base / "figures"
    out.mkdir(parents=True, exist_ok=True)
    manifest = load(base / "model_manifest.json")
    made, skipped = [], []

    jobs = [
        ("fig1 전략 대조", lambda: fig_strategy_mapping(
            out, load(base / "analysis" / "strategy_to_reaction_mapping.json"), manifest),
         "전략 매핑 결과가 없다"),
        ("fig2 반응 유형 분포", lambda: fig_class_distribution(
            out, load(base / "analysis" / "strategy_comparison.json")),
         "SynthEx 쪽 구조적 반응 단계가 없어 분포를 그릴 수 없다"),
        ("fig3 경로 판정", lambda: fig_route_relation(
            out, load(base / "analysis" / "validation_summary.json")),
         "SynthEx 경로가 생성되지 않아 그릴 대상이 없다"),
    ]
    for name, fn, why in jobs:
        try:
            r = fn()
        except Exception as e:
            r = None
            why = "%s: %s" % (type(e).__name__, e)
        if r:
            made.append({"figure": name, "file": r})
            print("  그림 생성: %s -> %s" % (name, r))
        else:
            skipped.append({"figure": name, "reason": why})
            print("  건너뜀: %s — %s" % (name, why))

    (base / "figures" / "figure_manifest.json").write_text(
        json.dumps({"generated": made, "skipped": skipped,
                    "policy": "존재하지 않는 결과에 대한 그림은 만들지 않는다 (§13)."},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--dir", default="results/vortioxetine_full/synthex_comparison")
    raise SystemExit(main(p.parse_args()))
