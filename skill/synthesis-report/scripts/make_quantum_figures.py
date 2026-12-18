# -*- coding: utf-8 -*-
"""양자화학 결과 그림을 그린다 (Phase 7 §17).

실제 계산 결과가 있는 그림만 그린다. 데이터가 없으면 그리지 않고 이유를 남긴다.
원자 전하 색칠 그림이나 임의의 구름을 HOMO/LUMO isosurface 라고 제시하지 않는다.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.font_manager as fm  # noqa: E402
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401,E402

for cand in ("Malgun Gothic", "맑은 고딕", "NanumGothic", "Gulim"):
    if any(cand == f.name for f in fm.fontManager.ttflist):
        plt.rcParams["font.family"] = cand
        break
plt.rcParams["axes.unicode_minus"] = False

# 원소별 색과 반지름 (표시용)
EL = {"H": ("#dddddd", 22), "C": ("#4a4a4a", 46), "N": ("#2b6cb0", 48),
      "O": ("#c53030", 48), "S": ("#d69e2e", 62), "Br": ("#8b4513", 68),
      "Cl": ("#38a169", 58), "I": ("#6b46c1", 76)}
BOND_CUT = {("H",): 1.25}


def read_xyz(p):
    ls = p.read_text(encoding="utf-8").splitlines()
    n = int(ls[0])
    return [(f.split()[0], *map(float, f.split()[1:4])) for f in ls[2:2 + n]]


def bonds(atoms):
    import math
    rad = {"H": 0.31, "C": 0.76, "N": 0.71, "O": 0.66, "S": 1.05,
           "Br": 1.20, "Cl": 1.02, "I": 1.39}
    out = []
    for i in range(len(atoms)):
        for j in range(i + 1, len(atoms)):
            a, b = atoms[i], atoms[j]
            d = math.dist(a[1:], b[1:])
            lim = (rad.get(a[0], 0.8) + rad.get(b[0], 0.8)) * 1.3
            if d <= lim:
                out.append((i, j))
    return out


def fig1_structure(opt_dir, mid, conf, name, figdir, skipped):
    p = opt_dir / ("%s_opt.xyz" % conf)
    if not p.is_file():
        skipped.append({"figure": "fig1_optimized_structure",
                        "reason": "최적화 좌표 파일이 없다: %s" % p.name})
        return None
    at = read_xyz(p)
    bd = bonds(at)
    # 분자의 주축이 화면을 채우도록 주성분 방향으로 회전시킨다.
    import numpy as np
    P = np.array([[a[1], a[2], a[3]] for a in at], dtype=float)
    P -= P.mean(axis=0)
    _, _, vt = np.linalg.svd(P, full_matrices=False)
    P = P @ vt.T                       # 1축=가장 긴 방향, 3축=가장 얇은 방향
    at = [(a[0], float(q[0]), float(q[1]), float(q[2])) for a, q in zip(at, P)]
    fig = plt.figure(figsize=(9.4, 5.8))
    ax = fig.add_subplot(111, projection="3d")
    ax.view_init(elev=22, azim=-62)
    ax.set_axis_off()                  # 좌표축 격자는 구조 이해에 도움이 되지 않는다
    for i, j in bd:
        a, b = at[i], at[j]
        ax.plot([a[1], b[1]], [a[2], b[2]], [a[3], b[3]],
                color="#9a9a9a", lw=2.0, zorder=1)
    seen = []
    for s, x, y, z in at:
        c, r = EL.get(s, ("#999999", 44))
        ax.scatter([x], [y], [z], s=r * 5.0, c=c, edgecolors="#333333",
                   linewidths=0.6, depthshade=True, zorder=2)
        if s not in seen:
            seen.append(s)
    for s in seen:
        c, r = EL.get(s, ("#999999", 44))
        ax.scatter([], [], [], s=70, c=c, edgecolors="#333333",
                   linewidths=0.5, label=s)
    ax.legend(loc="upper left", fontsize=10, frameon=False,
              bbox_to_anchor=(0.02, 0.96))
    xs = [a[1] for a in at]; ys = [a[2] for a in at]; zs = [a[3] for a in at]
    cx, cy, cz = (max(xs)+min(xs))/2, (max(ys)+min(ys))/2, (max(zs)+min(zs))/2
    pad = 0.55
    ex = [max(xs)-min(xs)+2*pad, max(ys)-min(ys)+2*pad, max(zs)-min(zs)+2*pad]
    ax.set_xlim(min(xs)-pad, max(xs)+pad)
    ax.set_ylim(min(ys)-pad, max(ys)+pad)
    ax.set_zlim(min(zs)-pad, max(zs)+pad)
    # 축 비율을 실제 분자 치수에 맞춰 길이 왜곡을 막고, 빈 여백을 줄인다
    try:
        ax.set_box_aspect(ex, zoom=1.38)
    except TypeError:                   # 구버전 matplotlib 에는 zoom 인자가 없다
        ax.set_box_aspect(ex)
    # 길이 눈금 대신 축척 막대를 넣는다
    x0, y0, z0 = min(xs), min(ys) - pad * 0.1, min(zs) - pad * 0.1
    ax.plot([x0, x0 + 2.0], [y0, y0], [z0, z0], color="#333333", lw=2.4)
    ax.text(x0 + 1.0, y0, z0 - 0.42, "2 Å", fontsize=9, ha="center",
            color="#333333")
    ax.set_title("%s — PM7 최적화 구조 (%s)" % (name, conf), fontsize=13, pad=2)
    fig.text(0.5, 0.035, "MOPAC PM7 기체상 계산의 실제 최적화 좌표다. "
             "결합선은 원자 간 거리로 그린 표시이며 계산된 결합 차수가 아니다.",
             ha="center", fontsize=8.6, color="#555555")
    fig.subplots_adjust(left=0.0, right=1.0, top=0.95, bottom=0.07)
    for ext in ("png", "svg"):
        fig.savefig(figdir / ("fig1_optimized_structure.%s" % ext), dpi=190)
    plt.close(fig)
    return "fig1_optimized_structure"


def fig2_orbital_diagram(props, sel, figdir, skipped, ids):
    items = []
    for mid in ids:
        s = sel.get(mid)
        if not s:
            continue
        p = next((x for x in props
                  if x["conformer_id"] == s["representative_conformer"]), None)
        if p and p["homo_ev"] is not None and p["lumo_ev"] is not None:
            items.append(p)
    if len(items) < 2:
        skipped.append({"figure": "fig2_orbital_diagram",
                        "reason": "비교할 분자가 2종 미만이다"})
        return None
    fig, ax = plt.subplots(figsize=(11.2, 6.4))
    w = 0.62
    for k, p in enumerate(items):
        h, l = p["homo_ev"], p["lumo_ev"]
        ax.hlines(h, k - w/2, k + w/2, color="#2b6cb0", lw=3.4)
        ax.hlines(l, k - w/2, k + w/2, color="#c53030", lw=3.4)
        ax.vlines(k, h, l, color="#aaaaaa", lw=1.1, linestyles=(0, (4, 3)))
        ax.annotate("", xy=(k, l), xytext=(k, h),
                    arrowprops=dict(arrowstyle="<->", color="#777777", lw=1.0))
        ax.text(k + 0.07, (h + l) / 2, "%.2f eV" % p["homo_lumo_gap_ev"],
                fontsize=8.8, color="#444444", va="center")
        ax.text(k, h - 0.42, "%.2f" % h, ha="center", fontsize=8.2, color="#2b6cb0")
        ax.text(k, l + 0.22, "%.2f" % l, ha="center", fontsize=8.2, color="#c53030")
    ax.set_xticks(range(len(items)))
    import textwrap
    ax.set_xticklabels(
        ["%s\n%s" % (p["molecule_id"],
                     "\n".join(textwrap.wrap((p["name"] or "").split(" (")[0],
                                             18)[:2]))
         for p in items], fontsize=8.4)
    ax.set_ylabel("궤도 에너지 (eV)", fontsize=10.5)
    ax.axhline(0, color="#cccccc", lw=0.8)
    ax.plot([], [], color="#2b6cb0", lw=3.4, label="HOMO")
    ax.plot([], [], color="#c53030", lw=3.4, label="LUMO")
    ax.legend(fontsize=9.5, loc="upper left", framealpha=0.92)
    ax.set_title("PM7 기체상 HOMO/LUMO 에너지와 gap", fontsize=12.5, pad=12)
    fig.text(0.5, 0.022, "궤도 점유수로 HOMO/LUMO 를 확정했다. gap 은 "
             "E(LUMO) - E(HOMO) 이며 활성화 에너지가 아니다. "
             "gap 이 작다고 반응이 빠르거나 수율이 높다는 뜻이 아니다.",
             ha="center", fontsize=8.3, color="#555555")
    fig.tight_layout(rect=(0, 0.055, 1, 1))
    for ext in ("png", "svg"):
        fig.savefig(figdir / ("fig2_orbital_diagram.%s" % ext), dpi=190)
    plt.close(fig)
    return "fig2_orbital_diagram"


def fig3_site_charges(sites, figdir, skipped):
    if not sites:
        skipped.append({"figure": "fig3_reaction_site_charges",
                        "reason": "반응 자리 전하 데이터가 없다"})
        return None
    groups = {}
    for s in sites:
        groups.setdefault(s["reaction_id"], []).append(s)
    fig, axes = plt.subplots(1, len(groups), figsize=(4.4 * len(groups), 5.6),
                             sharey=True)
    if len(groups) == 1:
        axes = [axes]
    for ax, (rid, rowsx) in zip(axes, sorted(groups.items())):
        rowsx = sorted(rowsx, key=lambda r: (r["role"] != "reactant",
                                             r["atom_map_number"]))
        labs, vals, cols = [], [], []
        for r in rowsx:
            labs.append("%s%s\n(%s)" % (r["element"], r["atom_map_number"],
                                        "반응물" if r["role"] == "reactant"
                                        else "생성물"))
            v = float(r["charge_e"])
            vals.append(v)
            cols.append("#2b6cb0" if r["role"] == "reactant" else "#c53030")
        b = ax.bar(range(len(vals)), vals, color=cols, width=0.62,
                   edgecolor="#333333", linewidth=0.4)
        for i, v in enumerate(vals):
            ax.text(i, v + (0.018 if v >= 0 else -0.028), "%+.3f" % v,
                    ha="center", fontsize=8.4,
                    va="bottom" if v >= 0 else "top")
        ax.set_xticks(range(len(labs)))
        ax.set_xticklabels(labs, fontsize=8.2)
        ax.axhline(0, color="#555555", lw=0.9)
        ax.set_title(rid, fontsize=11.5)
        ax.grid(axis="y", alpha=0.25)
    # 막대 끝 숫자 라벨이 잘리지 않도록 위아래 여백을 준다
    allv = [float(r["charge_e"]) for r in sites if r.get("charge_e") not in (None, "")]
    lo, hi = min(allv), max(allv)
    m = (hi - lo) * 0.14 or 0.05
    axes[0].set_ylim(lo - m, hi + m)
    axes[0].set_ylabel("MOPAC net atomic charge (e)", fontsize=10.2)
    fig.suptitle("핵심 반응의 반응 자리 원자 부분 전하 (PM7, 기체상, 대표 conformer)",
                 fontsize=12.5, y=0.975)
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color="#2b6cb0"),
                        plt.Rectangle((0, 0), 1, 1, color="#c53030")],
               labels=["반응물에서", "생성물에서"], loc="upper right",
               fontsize=9, frameon=False, bbox_to_anchor=(0.995, 0.935))
    fig.text(0.5, 0.022, "부분 전하는 MOPAC net atomic charge 정의를 따르며 "
             "형식 전하가 아니다. 전하 분포는 정성적 친전자·친핵 성향 지표일 뿐 "
             "반응 성공이나 촉매 메커니즘의 근거가 아니다.",
             ha="center", fontsize=8.3, color="#555555")
    fig.tight_layout(rect=(0, 0.055, 1, 0.94))
    for ext in ("png", "svg"):
        fig.savefig(figdir / ("fig3_reaction_site_charges.%s" % ext), dpi=190)
    plt.close(fig)
    return "fig3_reaction_site_charges"


def fig4_contributions(charges, sel, mid, name, figdir, skipped, topn=12):
    """실제 궤도 계수에서 얻은 원자별 기여도. isosurface 가 아니다."""
    s = sel.get(mid)
    if not s:
        skipped.append({"figure": "fig4_orbital_atom_contribution",
                        "reason": "대표 conformer 가 없다"})
        return None
    conf = s["representative_conformer"]
    rows = [c for c in charges if c["conformer_id"] == conf
            and c["homo_contribution_pct"]]
    if not rows:
        skipped.append({"figure": "fig4_orbital_atom_contribution",
                        "reason": ("실제 궤도 계수 데이터가 없어 기여도를 계산하지 "
                                   "못했다. 공간 분포 그림은 그리지 않는다.")})
        return None
    rows = sorted(rows, key=lambda c: -float(c["homo_contribution_pct"]))[:topn]
    labs = ["%s%s" % (c["element"], c["mopac_index"]) for c in rows]
    hv = [float(c["homo_contribution_pct"]) for c in rows]
    lv = [float(c["lumo_contribution_pct"] or 0) for c in rows]
    x = range(len(labs))
    fig, ax = plt.subplots(figsize=(10.4, 5.4))
    ax.bar([i - 0.2 for i in x], hv, width=0.4, color="#2b6cb0", label="HOMO",
           edgecolor="#333333", linewidth=0.4)
    ax.bar([i + 0.2 for i in x], lv, width=0.4, color="#c53030", label="LUMO",
           edgecolor="#333333", linewidth=0.4)
    for i, v in zip(x, hv):
        ax.text(i - 0.2, v + 0.8, "%.1f" % v, ha="center", fontsize=7.8)
    for i, v in zip(x, lv):
        ax.text(i + 0.2, v + 0.8, "%.1f" % v, ha="center", fontsize=7.8)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labs, fontsize=9)
    ax.set_ylabel("궤도 기여도 (%)", fontsize=10.5)
    ax.set_xlabel("원자 (원소 + MOPAC 번호)", fontsize=10)
    ax.legend(fontsize=9.5)
    ax.grid(axis="y", alpha=0.25)
    ax.set_title("%s — HOMO/LUMO 의 원자별 기여도 (PM7, 대표 conformer %s)"
                 % (name, conf), fontsize=12.2, pad=12)
    fig.text(0.5, 0.022, "MOPAC .aux 의 실제 궤도 계수 제곱합을 원자별로 더해 "
             "백분율로 나타낸 값이다. 공간 isosurface 가 아니며 궤도의 위상 "
             "(부호)을 나타내지도 않는다. 상위 %d개 원자만 표시했다." % topn,
             ha="center", fontsize=8.3, color="#555555")
    fig.tight_layout(rect=(0, 0.055, 1, 1))
    for ext in ("png", "svg"):
        fig.savefig(figdir / ("fig4_orbital_atom_contribution.%s" % ext), dpi=190)
    plt.close(fig)
    return "fig4_orbital_atom_contribution"


def main(a):
    out = Path(a.dir)
    adir, figdir = out / "analysis", out / "figures"
    figdir.mkdir(parents=True, exist_ok=True)
    props = json.loads((adir / "quantum_properties.json").read_text(
        encoding="utf-8"))["results"]
    sel = json.loads((adir / "selected_conformers.json").read_text(
        encoding="utf-8"))["selection"]
    charges = list(csv.DictReader(open(adir / "atomic_charges.csv",
                                       encoding="utf-8-sig")))
    sp = adir / "reaction_site_charge_analysis.csv"
    sites = list(csv.DictReader(open(sp, encoding="utf-8-sig"))) if sp.is_file() else []

    target = a.target_molecule
    tname = next((p["name"] for p in props if p["molecule_id"] == target),
                 target)
    tconf = sel.get(target, {}).get("representative_conformer")

    gen, skipped = [], []
    if tconf:
        r = fig1_structure(out / "structures" / "optimized", target, tconf,
                           tname, figdir, skipped)
        if r:
            gen.append(r)
    else:
        skipped.append({"figure": "fig1_optimized_structure",
                        "reason": "대상 분자의 대표 conformer 가 없다"})
    ids = a.compare_molecules or sorted(sel)
    for fn in (fig2_orbital_diagram(props, sel, figdir, skipped, ids),
               fig3_site_charges(sites, figdir, skipped),
               fig4_contributions(charges, sel, target, tname, figdir, skipped)):
        if fn:
            gen.append(fn)

    man = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "data_source": "MOPAC PM7 실제 계산 결과",
           "generated": gen, "skipped": skipped,
           "report_candidates": gen[:3],
           "candidate_note": ("보고서에는 2~3개만 싣는다. 나머지는 부록 또는 "
                              "results/ 참조용이다."),
           "isosurface_note": ("HOMO/LUMO 공간 isosurface 는 그리지 않았다. "
                               "fig4 는 궤도 계수에서 얻은 원자별 기여도이지 "
                               "공간 분포 그림이 아니다. 원자 전하 색칠 그림을 "
                               "isosurface 로 제시하지 않는다.")}
    (figdir / "figure_manifest.json").write_text(
        json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print("그림 %d개 생성: %s" % (len(gen), ", ".join(gen)))
    for s in skipped:
        print("  건너뜀 %s: %s" % (s["figure"], s["reason"]))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True)
    p.add_argument("--target-molecule", required=True)
    p.add_argument("--compare-molecules", nargs="*", default=None)
    raise SystemExit(main(p.parse_args()))
