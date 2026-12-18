"""EPI Suite 물성 결과 그림. 실제 계산값이 있는 항목만 그린다.

보고서 분량을 고려해 최대 2개만 만든다.
가상의 값이나 계산하지 않은 항목으로 그래프를 만들지 않는다.
"""

import argparse
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

KOREAN_FONTS = ("Malgun Gothic", "맑은 고딕", "NanumGothic", "Gulim")

# AI 예측 / 실험 근거 / 계산 결과를 색과 라벨 양쪽으로 구분한다
C_EST = "#2f6f9f"
C_EXP = "#c2703a"
C_GRID = "#d9d9d9"


def setup_font():
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in KOREAN_FONTS:
        if name in available:
            plt.rcParams["font.family"] = name
            break
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 150
    plt.rcParams["savefig.dpi"] = 300


def save(fig, out_dir, stem):
    paths = []
    for ext in ("png", "svg"):
        p = os.path.join(out_dir, "%s.%s" % (stem, ext))
        fig.savefig(p, bbox_inches="tight", facecolor="white")
        paths.append(p)
    plt.close(fig)
    return paths


def figure_bp_mp(rows, out_dir):
    """그림 1 — 분자별 끓는점·녹는점 예측값과 (있는 경우) 실험값."""
    rows = sorted(rows, key=lambda r: (r["bp_estimated_c"] is None, r["bp_estimated_c"] or 0))
    ids = [r["molecule_id"] for r in rows]
    y = range(len(rows))

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 6.0), sharey=True)

    for ax, key, exp_key, title, unit in (
            (axes[0], "bp_estimated_c", "exp_db_bp_c", "끓는점 (BP)", "°C"),
            (axes[1], "mp_estimated_c", "exp_db_mp_c", "녹는점 (MP)", "°C")):
        est = [r[key] for r in rows]
        ax.barh(list(y), est, height=0.62, color=C_EST,
                label="EPI Suite 예측값", zorder=3)
        exp_y, exp_v = [], []
        for i, r in enumerate(rows):
            if r[exp_key] is not None:
                exp_y.append(i)
                exp_v.append(r[exp_key])
        if exp_v:
            ax.scatter(exp_v, exp_y, marker="D", s=46, color=C_EXP, zorder=5,
                       edgecolors="white", linewidths=0.8,
                       label="실험값 (EPI Suite 내장 DB)")
        for i, v in enumerate(est):
            if v is None:
                continue
            ax.text(v + (6 if v >= 0 else -6), i, "%.0f" % v,
                    va="center", ha="left" if v >= 0 else "right", fontsize=8.2)
        ax.axvline(0, color="#888888", linewidth=0.8, zorder=2)
        ax.set_title(title, fontsize=11.5, pad=8)
        ax.set_xlabel("온도 (%s)" % unit, fontsize=10)
        ax.grid(axis="x", color=C_GRID, linewidth=0.7, zorder=0)
        ax.set_axisbelow(True)
        lo = min([v for v in est if v is not None] + exp_v + [0])
        hi = max([v for v in est if v is not None] + exp_v + [0])
        span = (hi - lo) or 10
        # 값 라벨이 잘리지 않도록 오른쪽 여백을 넉넉히 둔다
        ax.set_xlim(lo - span * 0.12, hi + span * 0.20)

    for ax in axes:
        ax.set_ylim(len(rows) - 0.5, -3.4)   # 범례가 첫 행을 가리지 않도록 충분히 띄운다
    axes[0].set_yticks(list(y))
    axes[0].set_yticklabels(ids, fontsize=9.5)
    axes[0].legend(loc="upper right", fontsize=8.6, framealpha=0.95,
                   borderpad=0.5)

    # M03 은 외부 공개 실험 녹는점이 있어 따로 표시한다
    m03 = next((i for i, r in enumerate(rows) if r["molecule_id"] == "M03"), None)
    if m03 is not None:
        axes[1].scatter([117.0], [m03], marker="*", s=150, color="#8a4b9c", zorder=6,
                        edgecolors="white", linewidths=0.8,
                        label="M03 공개 실험값 115~119 °C")
        axes[1].legend(loc="upper right", fontsize=8.6, framealpha=0.95,
                       borderpad=0.5)

    fig.suptitle("EPI Suite MPBPWIN v1.44 끓는점·녹는점 (기체상 예측, 분자 ID 는 Phase 7 과 동일)",
                 fontsize=11, y=1.005)
    fig.text(0.5, -0.045,
             "막대 = 예측값, 마름모 = EPI Suite 내장 실험값 DB, 별 = 공개 실험 자료. "
             "예측 끓는점은 정상 끓는점(1 atm)이며 실제 증류 가능 온도가 아니다.",
             ha="center", fontsize=8.4, color="#444444")
    return save(fig, out_dir, "fig1_bp_mp_comparison")


def figure_errors(comparisons, out_dir):
    """그림 2 — 실험값이 있는 분자에서 예측 오차."""
    groups = {"boiling_point": ("끓는점", "°C"),
              "melting_point": ("녹는점", "°C"),
              "log_kow": ("log Kow", "무차원")}
    data = {k: [] for k in groups}
    for c in comparisons:
        if c["property"] not in groups:
            continue
        diff = c.get("difference")
        if diff is None:
            diff = c.get("difference_to_range_midpoint")
        if diff is None:
            continue
        data[c["property"]].append((c["molecule_id"], diff))

    active = [(k, v) for k, v in data.items() if v]
    if not active:
        return []

    fig, axes = plt.subplots(1, len(active), figsize=(3.7 * len(active), 4.3))
    if len(active) == 1:
        axes = [axes]

    for ax, (prop, items) in zip(axes, active):
        label, unit = groups[prop]
        items = sorted(items, key=lambda t: t[1])
        names = [t[0] for t in items]
        vals = [t[1] for t in items]
        colors = [C_EXP if v < 0 else C_EST for v in vals]
        ax.bar(range(len(vals)), vals, color=colors, width=0.6, zorder=3)
        for i, v in enumerate(vals):
            ax.text(i, v + (abs(max(vals, key=abs)) * 0.04 * (1 if v >= 0 else -1)),
                    ("%+.2f" if unit == "무차원" else "%+.1f") % v,
                    ha="center", va="bottom" if v >= 0 else "top", fontsize=8.4)
        ax.axhline(0, color="#555555", linewidth=1.0, zorder=4)
        ax.set_xticks(range(len(names)))
        ax.set_xticklabels(names, fontsize=9)
        ax.set_title("%s 오차" % label, fontsize=11, pad=7)
        ax.set_ylabel("예측값 - 실험값 (%s)" % unit, fontsize=9.5)
        ax.grid(axis="y", color=C_GRID, linewidth=0.7, zorder=0)
        ax.set_axisbelow(True)
        span = max(abs(v) for v in vals) or 1
        ax.set_ylim(min(0, min(vals)) - span * 0.22, max(0, max(vals)) + span * 0.22)

    fig.suptitle("실험값이 확인된 분자에서의 EPI Suite 예측 오차", fontsize=11.5, y=1.02)
    fig.text(0.5, -0.07,
             "양수 = 예측값이 실험값보다 큼. 비교 대상은 EPI Suite 내장 실험값 DB 와 "
             "M03 의 공개 실험 녹는점이다. 표본이 적어 모델 일반 정확도로 읽지 않는다.",
             ha="center", fontsize=8.4, color="#444444")
    fig.tight_layout()
    return save(fig, out_dir, "fig2_prediction_error")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--registry", required=True)
    ap.add_argument("--comparison", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    setup_font()
    os.makedirs(args.out_dir, exist_ok=True)
    rows = json.load(open(args.registry, encoding="utf-8"))["molecules"]
    comps = json.load(open(args.comparison, encoding="utf-8"))["comparisons"]

    generated, skipped = [], []
    have_bp = [r for r in rows if r["bp_estimated_c"] is not None]
    if have_bp:
        paths = figure_bp_mp(rows, args.out_dir)
        generated.append({
            "figure_id": "P8-F1",
            "title": "분자별 끓는점·녹는점 예측값과 실험값",
            "actual_tool": "EPI Suite MPBPWIN v1.44 (값) / matplotlib (작도)",
            "data_source": "property_registry.json, experimental_reference.json",
            "files": [os.path.basename(p) for p in paths],
            "report_priority": "높음",
            "caption_guidance": ("막대는 EPI Suite 예측값, 마름모는 EPI Suite 내장 실험값 DB, "
                                 "별은 M03 의 공개 실험 녹는점이다."),
            "interpretation_limits": ["예측 끓는점은 정상 끓는점이며 실제 증류 조건이 아니다.",
                                      "녹는점 예측 오차가 끓는점보다 크다."],
        })
    else:
        skipped.append({"figure_id": "P8-F1", "reason": "끓는점 예측값이 없다"})

    if comps:
        paths = figure_errors(comps, args.out_dir)
        if paths:
            generated.append({
                "figure_id": "P8-F2",
                "title": "실험값이 확인된 분자에서의 예측 오차",
                "actual_tool": "EPI Suite (값) / matplotlib (작도)",
                "data_source": "property_comparison.json",
                "files": [os.path.basename(p) for p in paths],
                "report_priority": "중간",
                "caption_guidance": "예측값에서 실험값을 뺀 차이다. 표본 수가 적다.",
                "interpretation_limits": ["비교 가능한 분자가 4종뿐이라 일반 정확도로 읽지 않는다."],
            })
    else:
        skipped.append({"figure_id": "P8-F2", "reason": "비교 가능한 실험값이 없다"})

    manifest = {
        "generated": generated,
        "skipped": skipped,
        "report_candidates": [g["figure_id"] for g in generated],
        "policy": "실제 계산값이 없는 항목은 그리지 않는다. 색과 함께 텍스트 라벨도 병기한다.",
    }
    json.dump(manifest, open(os.path.join(args.out_dir, "figure_manifest.json"), "w",
                             encoding="utf-8"), ensure_ascii=False, indent=1)
    print("그림 %d개 생성 / %d개 생략" % (len(generated), len(skipped)))
    for g in generated:
        print("  %s %s -> %s" % (g["figure_id"], g["title"], ", ".join(g["files"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
