# -*- coding: utf-8 -*-
"""Phase 2 경로 분석 그림을 만든다.

교수님 예제와 Phase 1 의 make_figures.py 에 있는 글꼴·구조 그리기 도우미를
그대로 가져다 쓴다(중복 구현하지 않는다).

규칙
 - 분자 구조는 실제 SMILES 로 그린다. 이미지 생성형 AI 를 쓰지 않는다.
 - 결합 변화 강조는 원자 매핑으로 확인된 반응 중심에만 한다.
 - 반응 화살표는 정방향 합성 기준이다.
 - 분기 합성을 선형으로 왜곡하지 않는다.
 - 실제 결과가 없는 분석의 그림은 만들지 않는다.
 - 그림에 쓴 데이터는 CSV/JSON 으로 따로 남긴다.

출력: <output-dir>/figures/*.png (+ 가능하면 .svg) , figure_manifest.json
"""
from __future__ import annotations

import argparse
import io as _io
import os
import sys
from collections import OrderedDict, Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import routelib as R

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# Phase 1 그림 도우미 재사용
from make_figures import (font, pick_mpl_font, paste_mol,
                          centered_lines, arrow, TEAL, NAVY, GRAY, PURPLE,
                          RED, AMBER)
from PIL import Image, ImageDraw
from rdkit import Chem, RDLogger
from rdkit.Chem.Draw import rdMolDraw2D

RDLogger.DisableLog("rdApp.*")

DPI = 160

# 경로 단계별 매핑된 반응 SMILES. 반응 중심 강조에 쓴다.
MAPPED_BY_STEP = {}


def _mpl_setup():
    name = pick_mpl_font()
    if name:
        plt.rcParams["font.family"] = name
    plt.rcParams["axes.unicode_minus"] = False


def save_fig(fig, figdir, stem):
    """PNG 와 SVG 를 함께 저장한다."""
    png = os.path.join(figdir, stem + ".png")
    svg = os.path.join(figdir, stem + ".svg")
    fig.savefig(png, dpi=DPI, bbox_inches="tight")
    try:
        fig.savefig(svg, bbox_inches="tight")
    except Exception:
        svg = None
    plt.close(fig)
    return png, svg


def product_with_centers(mapped_rxn):
    """매핑된 반응에서 생성물 분자와 반응 중심 원자·결합 인덱스를 돌려준다.

    mapped_reaction_smiles 의 왼쪽이 생성물(역합성 표기)이다. 그 분자를 그대로
    그리고, 매핑 번호가 반응 중심인 원자를 강조한다. 매핑이 없으면 (None, [], []).
    """
    if not mapped_rxn or ">>" not in mapped_rxn:
        return None, [], []
    prod_side = mapped_rxn.split(">>", 1)[0]
    mol = Chem.MolFromSmiles(prod_side)
    if mol is None:
        return None, [], []
    bc = R.bond_changes_from_mapped_reaction(mapped_rxn)
    center = set(bc.get("reaction_center_atoms") or [])
    formed = {tuple(sorted(f["atoms"])) for f in (bc.get("formed_bonds") or [])}
    idx_of_map = {a.GetAtomMapNum(): a.GetIdx() for a in mol.GetAtoms()
                  if a.GetAtomMapNum()}
    hl_atoms = sorted(idx_of_map[m] for m in center if m in idx_of_map)
    hl_bonds = []
    for a, b in formed:
        if a in idx_of_map and b in idx_of_map:
            bond = mol.GetBondBetweenAtoms(idx_of_map[a], idx_of_map[b])
            if bond is not None:
                hl_bonds.append(bond.GetIdx())
    for a in mol.GetAtoms():
        a.SetAtomMapNum(0)
    return mol, hl_atoms, sorted(hl_bonds)


def mol_png(mol, size, hl_atoms=None, hl_bonds=None):
    """RDKit 구조 이미지를 PIL 로 돌려준다. 강조가 있으면 반영한다."""
    if mol is None:
        return None
    d = rdMolDraw2D.MolDraw2DCairo(size[0], size[1])
    d.drawOptions().addStereoAnnotation = True
    try:
        rdMolDraw2D.PrepareAndDrawMolecule(
            d, mol, highlightAtoms=hl_atoms or [], highlightBonds=hl_bonds or [])
    except Exception:
        try:
            rdMolDraw2D.PrepareAndDrawMolecule(d, mol)
        except Exception:
            return None
    d.FinishDrawing()
    return Image.open(_io.BytesIO(d.GetDrawingText())).convert("RGB")


# ---------------------------------------------------------------------------
# Figure 1. 목표 분자
# ---------------------------------------------------------------------------
def fig_target(data, figdir):
    smi = data["unique"]["routes"][0]["target_canonical_smiles"]
    mol = Chem.MolFromSmiles(smi)
    if mol is None:
        return None
    W, H = 900, 640
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((28, 22), "Figure 1. 목표 분자", font=font(30, True), fill=NAVY)
    pic = mol_png(mol, (760, 430))
    if pic is not None:
        img.paste(pic, (70, 86))
    rec = R.MoleculeRegistry().get(smi)
    info = "분자식 %s · 분자량 %.2f · 고리 %d개" % (
        rec["molecular_formula"], rec["molecular_weight"], rec["ring_count"])
    y = centered_lines(d, W // 2, 530, info, font(20), GRAY, W - 80)
    y = centered_lines(d, W // 2, y + 2, "InChIKey %s" % (rec.get("inchikey") or "없음"),
                       font(17), GRAY, W - 60)
    centered_lines(d, W // 2, y + 2, smi, font(17), TEAL, W - 60)
    p = os.path.join(figdir, "fig01_target_molecule.png")
    img.save(p)
    return {"file": os.path.basename(p), "title": "목표 분자 2D 구조",
            "data": {"canonical_smiles": smi,
                     "molecular_formula": rec["molecular_formula"],
                     "molecular_weight": rec["molecular_weight"],
                     "inchikey": rec.get("inchikey")},
            "units": "분자량 g/mol", "priority": "high"}


# ---------------------------------------------------------------------------
# Figure 2. 경로 분석 처리 흐름
# ---------------------------------------------------------------------------
def fig_workflow(data, figdir):
    dd = data["dedup"]
    steps = [
        ("원본 경로 확보", "%d개" % dd["original_route_count"],
         "raw/aizynth_routes_all.json"),
        ("구조 정규화", "%d개" % data["norm"]["route_count"],
         "normalized_routes.json"),
        ("그래프 구조 검증", "유효 %d개"
         % data["validation"]["status_counts"].get("valid", 0),
         "route_validation.json"),
        ("중복 제거", "고유 %d개 (완전 중복 %d개)"
         % (dd["unique_route_count"], dd["exact_duplicate_count"]),
         "deduplication_summary.json"),
        ("반응 분류", "고유 반응 %d종" % data["rxn"]["unique_reaction_count"],
         "reaction_registry.json"),
        ("전략 분류", "전략군 %d개" % data["strat"]["strategy_cluster_count"],
         "strategy_clusters.json"),
        ("유사도·군집", "군집 %d개" % (data["clusters"].get("cluster_count") or 0),
         "route_clusters.json"),
        ("정량 지표", "경로별 지표 계산", "route_metrics.csv"),
        ("타당성 평가", "검토 필요 %d종"
         % data["review"]["status_counts"].get("requires_review", 0),
         "chemical_review_notes.json"),
        ("종합 평가 (MCDA)", "통과 %d개"
         % data["scoring"]["prefilter"]["passed_count"], "route_scoring.csv"),
        ("민감도 분석", "시나리오 %d개 + MC %d표본"
         % (len(data["sens"]["scenarios"]),
            data["sens"]["monte_carlo"]["sample_count"]),
         "ranking_sensitivity.csv"),
        ("Pareto 분석", "최적 %d개" % (data["pareto"].get("pareto_front_size") or 0),
         "pareto_analysis.json"),
        ("대표 경로 선정", "대표·대안·연구용", "selected_routes.json"),
    ]
    rowh, W = 86, 1180
    H = 110 + rowh * len(steps)
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((28, 24), "Figure 2. 경로 분석 처리 흐름", font=font(30, True), fill=NAVY)
    d.text((28, 66), "각 단계의 실제 결과 수치다.", font=font(19), fill=GRAY)
    y = 104
    for i, (name, val, src) in enumerate(steps):
        d.rounded_rectangle([40, y, 430, y + rowh - 22], 10,
                            fill="#F2F5F7", outline=TEAL, width=2)
        d.text((56, y + 8), "%d. %s" % (i + 1, name), font=font(21, True), fill=NAVY)
        d.text((455, y + 6), val, font=font(21), fill=PURPLE)
        d.text((455, y + 34), src, font=font(16), fill=GRAY)
        if i < len(steps) - 1:
            d.line([(235, y + rowh - 22), (235, y + rowh)], fill=TEAL, width=3)
            d.polygon([(235, y + rowh + 6), (229, y + rowh - 4),
                       (241, y + rowh - 4)], fill=TEAL)
        y += rowh
    p = os.path.join(figdir, "fig02_route_analysis_workflow.png")
    img.save(p)
    return {"file": os.path.basename(p), "title": "경로 분석 처리 흐름",
            "data": {"steps": [{"step": s[0], "result": s[1], "source": s[2]}
                               for s in steps]},
            "units": "경로 수 / 반응 수", "priority": "high"}


# ---------------------------------------------------------------------------
# Figure 3. 경로 선별 집계
# ---------------------------------------------------------------------------
def fig_filtering(data, figdir):
    _mpl_setup()
    dd = data["dedup"]
    st = data["validation"]["status_counts"]
    labels = ["원본 경로", "구조적으로 유효", "완전 중복", "고유 경로", "최종 평가 대상"]
    values = [dd["original_route_count"],
              st.get("valid", 0) + st.get("valid_with_warnings", 0),
              dd["exact_duplicate_count"], dd["unique_route_count"],
              data["scoring"]["prefilter"]["passed_count"]]
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    colors = [NAVY, TEAL, AMBER, PURPLE, "#2E7D32"]
    bars = ax.bar(labels, values, color=colors, width=0.62)
    top = max(values) if max(values) else 1
    for b, v in zip(bars, values):
        ax.text(b.get_x() + b.get_width() / 2, v + top * 0.02, str(v),
                ha="center", fontsize=12, fontweight="bold")
    ax.set_ylabel("경로 수")
    ax.set_title("Figure 3. 경로 선별 집계", fontsize=14, fontweight="bold")
    ax.set_ylim(0, top * 1.18)
    ax.spines[["top", "right"]].set_visible(False)
    png, svg = save_fig(fig, figdir, "fig03_route_filtering_summary")
    return {"file": os.path.basename(png),
            "svg": os.path.basename(svg) if svg else None,
            "title": "경로 선별 집계",
            "data": OrderedDict(zip(labels, values)), "units": "경로 수",
            "priority": "high"}


# ---------------------------------------------------------------------------
# Figure 4. 경로 길이 분포
# ---------------------------------------------------------------------------
def fig_length(data, figdir):
    _mpl_setup()
    rows = data["metrics"]
    tot = Counter(int(float(r["total_reaction_count"])) for r in rows)
    lls = Counter(int(float(r["longest_linear_sequence"])) for r in rows)
    keys = sorted(set(tot) | set(lls))
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    w = 0.38
    xs = list(range(len(keys)))
    top = max(list(tot.values()) + list(lls.values()))
    ax.bar([x - w / 2 for x in xs], [tot.get(k, 0) for k in keys], w,
           label="전체 반응 단계 수", color=TEAL)
    ax.bar([x + w / 2 for x in xs], [lls.get(k, 0) for k in keys], w,
           label="최장 선형 합성 단계 수(LLS)", color=PURPLE)
    for x, k in zip(xs, keys):
        ax.text(x - w / 2, tot.get(k, 0) + top * 0.02, str(tot.get(k, 0)),
                ha="center", fontsize=11)
        ax.text(x + w / 2, lls.get(k, 0) + top * 0.02, str(lls.get(k, 0)),
                ha="center", fontsize=11)
    ax.set_xticks(xs)
    ax.set_xticklabels(["%d단계" % k for k in keys])
    ax.set_ylabel("경로 수")
    ax.set_ylim(0, top * 1.16)
    ax.set_title("Figure 4. 경로 길이 분포", fontsize=14, fontweight="bold")
    ax.legend(fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    note = ("이 데이터에서는 모든 경로가 선형이라 전체 단계 수와 LLS 가 같다."
            if tot == lls else "")
    if note:
        ax.text(0.5, -0.19, note, transform=ax.transAxes, ha="center",
                fontsize=10, color=GRAY)
    png, svg = save_fig(fig, figdir, "fig04_route_length_distribution")
    return {"file": os.path.basename(png),
            "svg": os.path.basename(svg) if svg else None,
            "title": "경로 길이 분포",
            "data": {"total_reaction_count": dict(tot),
                     "longest_linear_sequence": dict(lls), "note": note},
            "units": "경로 수", "priority": "high"}


# ---------------------------------------------------------------------------
# Figure 5. 전략군 분포
# ---------------------------------------------------------------------------
def fig_strategy(data, figdir):
    _mpl_setup()
    cl = data["strat"]["clusters"]
    names = ["%s\n%s" % (c["cluster_id"], c["strategy_name"]) for c in cl]
    vals = [c["route_count"] for c in cl]
    fig, ax = plt.subplots(figsize=(9.6, 1.0 + 0.82 * len(cl)))
    bars = ax.barh(range(len(cl)), vals, color=TEAL, height=0.6)
    for b, v in zip(bars, vals):
        ax.text(v + max(vals) * 0.015, b.get_y() + b.get_height() / 2, str(v),
                va="center", fontsize=12, fontweight="bold")
    ax.set_yticks(range(len(cl)))
    ax.set_yticklabels(names, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel("경로 수")
    ax.set_xlim(0, max(vals) * 1.16)
    ax.set_title("Figure 5. 합성 전략군별 경로 수", fontsize=14, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    png, svg = save_fig(fig, figdir, "fig05_strategy_distribution")
    return {"file": os.path.basename(png),
            "svg": os.path.basename(svg) if svg else None,
            "title": "합성 전략군별 경로 수",
            "data": {c["cluster_id"]: {"name": c["strategy_name"],
                                       "route_count": c["route_count"]}
                     for c in cl},
            "units": "경로 수", "priority": "high"}


# ---------------------------------------------------------------------------
# Figure 6. 반응 유형 분포
# ---------------------------------------------------------------------------
def fig_reaction_class(data, figdir):
    _mpl_setup()
    rxns = data["rxn"]["reactions"]
    uniq = Counter(r["reaction_class"] for r in rxns)
    occ = Counter()
    for r in rxns:
        occ[r["reaction_class"]] += r["occurrence_step_count"]
    keys = sorted(uniq, key=lambda k: -occ[k])
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    w = 0.38
    xs = list(range(len(keys)))
    top = max(occ.values()) if occ else 1
    ax.bar([x - w / 2 for x in xs], [uniq[k] for k in keys], w,
           label="고유 반응 수", color=PURPLE)
    ax.bar([x + w / 2 for x in xs], [occ[k] for k in keys], w,
           label="경로 내 출현 횟수", color=TEAL)
    for x, k in zip(xs, keys):
        ax.text(x - w / 2, uniq[k] + top * 0.015, str(uniq[k]), ha="center",
                fontsize=11)
        ax.text(x + w / 2, occ[k] + top * 0.015, str(occ[k]), ha="center",
                fontsize=11)
    ax.set_xticks(xs)
    ax.set_xticklabels([k.replace(" ", "\n") for k in keys], fontsize=10)
    ax.set_ylabel("개수")
    ax.set_ylim(0, top * 1.16)
    ax.set_title("Figure 6. 반응 유형 분포", fontsize=14, fontweight="bold")
    ax.legend(fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    png, svg = save_fig(fig, figdir, "fig06_reaction_class_distribution")
    return {"file": os.path.basename(png),
            "svg": os.path.basename(svg) if svg else None,
            "title": "반응 유형 분포 (고유 반응 수와 출현 횟수를 구분)",
            "data": {"unique_reaction_count": dict(uniq),
                     "step_occurrence_count": dict(occ)},
            "units": "개수", "priority": "high"}


# ---------------------------------------------------------------------------
# Figure 7. 공통 중간체 네트워크
# ---------------------------------------------------------------------------
def fig_intermediate_network(data, figdir):
    shared = data["dedup"].get("shared_intermediates") or []
    if not shared:
        return None
    _mpl_setup()
    import networkx as nx
    G = nx.Graph()
    for s in shared:
        G.add_node(s["intermediate_smiles"], kind="intermediate",
                   n=s["route_count"])
        for rid in s["route_ids"]:
            G.add_node(rid, kind="route")
            G.add_edge(s["intermediate_smiles"], rid)
    pos = nx.spring_layout(G, seed=42, k=0.6)
    fig, ax = plt.subplots(figsize=(10.5, 7.6))
    inter = [n for n, dd_ in G.nodes(data=True) if dd_["kind"] == "intermediate"]
    rts = [n for n, dd_ in G.nodes(data=True) if dd_["kind"] == "route"]
    nx.draw_networkx_edges(G, pos, ax=ax, edge_color="#C6D2DA", width=1.1)
    nx.draw_networkx_nodes(G, pos, nodelist=rts, node_color="#DCE6EC",
                           node_size=330, ax=ax, edgecolors=GRAY)
    nx.draw_networkx_nodes(G, pos, nodelist=inter, node_color=PURPLE,
                           node_size=[260 + 55 * G.nodes[n]["n"] for n in inter],
                           ax=ax, edgecolors=NAVY)
    nx.draw_networkx_labels(G, pos, labels={n: n for n in rts}, font_size=7,
                            ax=ax)
    for n in inter:
        x, y = pos[n]
        ax.text(x, y - 0.09, "%s\n(%d개 경로)" % (n, G.nodes[n]["n"]),
                ha="center", fontsize=8, color=NAVY)
    ax.set_title("Figure 7. 여러 경로가 공유하는 중간체", fontsize=14,
                 fontweight="bold")
    ax.axis("off")
    png, svg = save_fig(fig, figdir, "fig07_common_intermediate_network")
    return {"file": os.path.basename(png),
            "svg": os.path.basename(svg) if svg else None,
            "title": "공통 중간체와 경로의 연결 관계",
            "data": {"shared_intermediates": shared},
            "units": "경로 수", "priority": "medium"}


# ---------------------------------------------------------------------------
# Figure 8. 유사도 heatmap / Figure 9. dendrogram
# ---------------------------------------------------------------------------
def fig_similarity(data, figdir):
    cl = data["clusters"]
    if not cl.get("clustering_performed"):
        return None, None
    _mpl_setup()
    import numpy as np
    rows = data["simmatrix"]
    if not rows:
        return None, None
    ids = [r["route_id"] for r in rows]
    M = np.array([[float(r[i]) if r.get(i) not in ("", None) else np.nan
                   for i in ids] for r in rows])

    fig, ax = plt.subplots(figsize=(9.8, 8.4))
    im = ax.imshow(M, cmap="YlGnBu", vmin=0, vmax=1)
    ax.set_xticks(range(len(ids)))
    ax.set_yticks(range(len(ids)))
    ax.set_xticklabels(ids, rotation=90, fontsize=6)
    ax.set_yticklabels(ids, fontsize=6)
    ax.set_title("Figure 8. 경로 유사도 행렬", fontsize=14, fontweight="bold")
    cb = fig.colorbar(im, ax=ax, shrink=0.8)
    cb.set_label("가중 평균 유사도 (0~1)")
    png8, svg8 = save_fig(fig, figdir, "fig08_route_similarity_heatmap")

    from scipy.cluster.hierarchy import linkage, dendrogram
    from scipy.spatial.distance import squareform
    D = 1.0 - np.nan_to_num(M, nan=1.0)
    np.fill_diagonal(D, 0.0)
    D = (D + D.T) / 2.0
    D[D < 0] = 0.0
    Z = linkage(squareform(D, checks=False), method=cl["linkage_method"])
    fig, ax = plt.subplots(figsize=(11.2, 5.6))
    dendrogram(Z, labels=ids, ax=ax, color_threshold=cl["threshold"],
               leaf_font_size=6)
    ax.axhline(cl["threshold"], color=RED, ls="--", lw=1.2,
               label="임계값 %.2f (군집 %d개)" % (cl["threshold"],
                                              cl["cluster_count"]))
    ax.set_ylabel("거리 (1 - 유사도)")
    ax.set_title("Figure 9. 경로 계층적 군집화 (linkage=%s)" % cl["linkage_method"],
                 fontsize=14, fontweight="bold")
    ax.legend(fontsize=10)
    png9, svg9 = save_fig(fig, figdir, "fig09_hierarchical_clustering")

    m8 = {"file": os.path.basename(png8),
          "svg": os.path.basename(svg8) if svg8 else None,
          "title": "경로 유사도 행렬",
          "data_file": "route_similarity_matrix.csv",
          "units": "유사도 0~1", "priority": "medium"}
    m9 = {"file": os.path.basename(png9),
          "svg": os.path.basename(svg9) if svg9 else None,
          "title": "경로 계층적 군집화 dendrogram",
          "data_file": "route_clusters.json",
          "units": "거리 (1 - 유사도)", "priority": "medium"}
    return m8, m9


# ---------------------------------------------------------------------------
# Figure 10. 종합 순위 / Figure 11. 기준별 점수
# ---------------------------------------------------------------------------
def fig_ranking(data, figdir, top_k=12):
    _mpl_setup()
    import numpy as np
    rows = data["scoring_rows"][:top_k]
    ids = [r["route_id"] for r in rows]
    vals = [float(r["total_score"]) for r in rows]
    roles = data["roles"]
    colors = [RED if roles.get(i) == "primary" else
              (PURPLE if roles.get(i) == "alternative" else
               (AMBER if roles.get(i) == "research" else TEAL)) for i in ids]
    fig, ax = plt.subplots(figsize=(9.6, 4.9))
    bars = ax.bar(ids, vals, color=colors, width=0.62)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.015, "%.3f" % v,
                ha="center", fontsize=9)
    ax.set_ylabel("종합 점수 (0~1)")
    ax.set_ylim(0, max(vals) * 1.18)
    ax.set_title("Figure 10. 상위 %d개 경로의 종합 평가 점수" % len(rows),
                 fontsize=14, fontweight="bold")
    ax.tick_params(axis="x", labelrotation=45, labelsize=9)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=RED, label="대표 경로"),
                       Patch(color=PURPLE, label="대안 경로"),
                       Patch(color=AMBER, label="연구용 경로"),
                       Patch(color=TEAL, label="그 밖")], fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.text(0.5, -0.32, "종합 점수는 연구자가 정의한 가중치에 따른 값이며 "
                        "수율이나 합성 성공 확률이 아니다.",
            transform=ax.transAxes, ha="center", fontsize=9, color=GRAY)
    png10, svg10 = save_fig(fig, figdir, "fig10_route_ranking")

    crits = data["scoring"]["criteria"]
    fig, ax = plt.subplots(figsize=(10.6, 5.2))
    n = len(rows)
    w = 0.8 / len(crits)
    for i, c in enumerate(crits):
        key = "score_" + c["key"]
        ys = [float(r[key]) if r.get(key) not in ("", None) else np.nan
              for r in rows]
        xs = [x + i * w - 0.4 + w / 2 for x in range(n)]
        ax.bar(xs, ys, w, label="%s (%.0f%%)" % (c["name"], c["weight"] * 100))
    ax.set_xticks(range(n))
    ax.set_xticklabels(ids, rotation=45, fontsize=9)
    ax.set_ylabel("기준별 정규화 점수 (0~1)")
    ax.set_title("Figure 11. 상위 경로의 평가 기준별 점수", fontsize=14,
                 fontweight="bold")
    ax.legend(fontsize=8, ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    missing = [c["name"] for c in crits
               if all(r.get("score_" + c["key"]) in ("", None) for r in rows)]
    if missing:
        ax.text(0.5, -0.34, "막대가 없는 기준(%s)은 모든 경로에서 값이 같거나 "
                            "결측이라 순위에 기여하지 못한다." % ", ".join(missing),
                transform=ax.transAxes, ha="center", fontsize=9, color=GRAY)
    png11, svg11 = save_fig(fig, figdir, "fig11_criteria_breakdown")

    return ({"file": os.path.basename(png10),
             "svg": os.path.basename(svg10) if svg10 else None,
             "title": "상위 경로의 종합 평가 점수",
             "data_file": "route_ranking.csv", "units": "점수 0~1",
             "priority": "high"},
            {"file": os.path.basename(png11),
             "svg": os.path.basename(svg11) if svg11 else None,
             "title": "상위 경로의 평가 기준별 점수",
             "data_file": "route_scoring.csv", "units": "정규화 점수 0~1",
             "priority": "medium",
             "non_contributing_criteria": missing})


# ---------------------------------------------------------------------------
# Figure 12. 순위 민감도
# ---------------------------------------------------------------------------
def fig_sensitivity(data, figdir, top_k=12):
    _mpl_setup()
    import numpy as np
    rows = data["sens_rows"][:top_k]
    ids = [r["route_id"] for r in rows]
    scen = list(data["sens"]["scenarios"].keys())
    labels = [data["sens"]["scenarios"][s]["label"] for s in scen]
    M = np.array([[float(r["rank_" + s]) for s in scen] for r in rows])
    fig, ax = plt.subplots(figsize=(8.8, 1.0 + 0.44 * len(rows)))
    im = ax.imshow(M, cmap="RdYlGn_r", aspect="auto")
    ax.set_xticks(range(len(scen)))
    ax.set_xticklabels(labels, rotation=20, fontsize=10)
    ax.set_yticks(range(len(ids)))
    ax.set_yticklabels(ids, fontsize=9)
    for i in range(len(ids)):
        for j in range(len(scen)):
            ax.text(j, i, "%d" % M[i, j], ha="center", va="center", fontsize=9)
    ax.set_title("Figure 12. 시나리오별 순위 변화", fontsize=14, fontweight="bold")
    cb = fig.colorbar(im, ax=ax, shrink=0.75)
    cb.set_label("순위 (낮을수록 상위)")
    png12, svg12 = save_fig(fig, figdir, "fig12_ranking_sensitivity")

    fig, ax = plt.subplots(figsize=(9.2, 4.6))
    t1 = [100 * float(r["mc_top1_fraction"]) for r in rows]
    t3 = [100 * float(r["mc_top3_fraction"]) for r in rows]
    xs = list(range(len(ids)))
    ax.bar([x - 0.19 for x in xs], t1, 0.38, label="Top-1 비율", color=RED)
    ax.bar([x + 0.19 for x in xs], t3, 0.38, label="Top-3 비율", color=TEAL)
    ax.set_xticks(xs)
    ax.set_xticklabels(ids, rotation=45, fontsize=9)
    ax.set_ylabel("Monte Carlo 표본 중 비율 (%)")
    ax.set_title("Figure 12b. 가중치 표본에서의 Top-k 포함 빈도", fontsize=13,
                 fontweight="bold")
    ax.legend(fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.text(0.5, -0.32, "Top-1 선정 빈도는 실제 합성 성공 확률이 아니다.",
            transform=ax.transAxes, ha="center", fontsize=9, color=GRAY)
    png12b, svg12b = save_fig(fig, figdir, "fig12b_top_k_frequency")

    return ({"file": os.path.basename(png12),
             "svg": os.path.basename(svg12) if svg12 else None,
             "title": "시나리오별 순위 변화",
             "data_file": "ranking_sensitivity.csv", "units": "순위",
             "priority": "high"},
            {"file": os.path.basename(png12b),
             "svg": os.path.basename(svg12b) if svg12b else None,
             "title": "가중치 표본에서의 Top-k 포함 빈도",
             "data_file": "ranking_sensitivity.csv", "units": "%",
             "priority": "medium"})


# ---------------------------------------------------------------------------
# Figure 13. Pareto front
# ---------------------------------------------------------------------------
def fig_pareto(data, figdir):
    pa = data["pareto"]
    if not pa.get("analysis_performed"):
        return None
    _mpl_setup()
    rows = data["pareto_rows"]
    objs = [o["variable"] for o in pa["objectives_used"]]
    if len(objs) < 2 or not rows:
        return None
    pairs = [(objs[0], objs[i]) for i in range(1, min(3, len(objs)))]
    fig, axes = plt.subplots(1, len(pairs), figsize=(6.2 * len(pairs), 5.0))
    if len(pairs) == 1:
        axes = [axes]
    roles = data["roles"]
    for ax, (xk, yk) in zip(axes, pairs):
        # 좌표가 겹치는 경로가 많다. 평범한 점을 먼저 그리고 Pareto 최적·선정
        # 경로를 나중에 그려야 색이 가려지지 않는다.
        def kind(r_):
            return (str(r_["is_pareto_optimal"]) == "True",
                    roles.get(r_["route_id"]))
        ordered = sorted(rows, key=lambda r_: (bool(kind(r_)[1]), kind(r_)[0]))
        for r in ordered:
            x, y = r.get("obj_" + xk), r.get("obj_" + yk)
            if x in ("", None) or y in ("", None):
                continue
            x, y = float(x), float(y)
            opt, role = kind(r)
            color = (RED if role == "primary" else
                     PURPLE if role == "alternative" else
                     AMBER if role == "research" else
                     (TEAL if opt else "#B9C6CF"))
            ax.scatter(x, y, s=170 if (opt or role) else 46, color=color,
                       edgecolors=NAVY if (opt or role) else "none",
                       zorder=4 if role else (3 if opt else 2), linewidths=1.2)
            if opt or role:
                ax.annotate(r["route_id"], (x, y), fontsize=8, zorder=5,
                            xytext=(6, 6), textcoords="offset points")
        ax.set_xlabel(xk, fontsize=10)
        ax.set_ylabel(yk, fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
    from matplotlib.patches import Patch
    axes[-1].legend(handles=[Patch(color=RED, label="대표 경로"),
                             Patch(color=PURPLE, label="대안 경로"),
                             Patch(color=AMBER, label="연구용 경로"),
                             Patch(color=TEAL, label="Pareto 최적"),
                             Patch(color="#B9C6CF", label="지배됨")],
                    fontsize=8, loc="best")
    fig.suptitle("Figure 13. Pareto front (목적 변수: %s)" % ", ".join(objs),
                 fontsize=13, fontweight="bold")
    fig.text(0.5, -0.03, "Pareto front 는 쓰인 목적 변수에 따라 달라진다. "
                         "큰 점이 non-dominated 경로다.",
             ha="center", fontsize=9, color=GRAY)
    png, svg = save_fig(fig, figdir, "fig13_pareto_front")
    return {"file": os.path.basename(png),
            "svg": os.path.basename(svg) if svg else None,
            "title": "Pareto front (다목적 경로 비교)",
            "data_file": "pareto_front.csv",
            "units": ", ".join(objs), "priority": "high"}


# ---------------------------------------------------------------------------
# Figure 14~16. 선정 경로의 정방향 합성 구조도
# ---------------------------------------------------------------------------
def fig_route_scheme(block, figdir, stem, title, unparsed):
    """정방향 합성 경로를 구조 이미지로 그린다. 반응 중심을 강조한다."""
    if block is None:
        return None
    steps = block["reactions"]
    if not steps:
        return None
    CELL, GAP, PLUS = 300, 70, 46
    rowh = CELL + 140
    max_react = max(len(s["reaction_smiles"].split(">>")[0].split("."))
                    for s in steps)
    W = 90 + max_react * CELL + (max_react - 1) * PLUS + GAP + CELL + 90
    H = 140 + rowh * len(steps) + 20
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((30, 24), title, font=font(30, True), fill=NAVY)
    d.text((30, 68), "%s · %s · 전체 %d단계 · 화살표는 정방향 합성 방향"
           % (block["route_id"], block["strategy_name"],
              block["total_reaction_count"]), font=font(19), fill=GRAY)
    any_mapped = False
    y = 128
    for s in steps:
        lhs, rhs = s["reaction_smiles"].split(">>")
        reactants = lhs.split(".")
        x = 90
        for i, sm in enumerate(reactants):
            paste_mol(img, d, sm, (x, y, CELL, CELL), unparsed)
            centered_lines(d, x + CELL // 2, y + CELL + 4, sm, font(14), GRAY, CELL)
            if i < len(reactants) - 1:
                d.text((x + CELL + PLUS // 2 - 12, y + CELL // 2 - 20), "+",
                       font=font(36, True), fill=NAVY)
            x += CELL + PLUS
        ax0 = x - PLUS + 6
        arrow(d, ax0, ax0 + GAP - 12, y + CELL // 2)
        # 단계 번호와 함께 반응 ID 를 적는다. 보고서의 조건표·수율표·
        # 문헌표가 모두 반응 ID 로 가리키므로, 그림에서 그 ID 를 찾을 수
        # 없으면 독자가 표와 그림을 맞춰 볼 수 없다.
        d.text((ax0 - 6, y + CELL // 2 - 62), "%d단계" % s["forward_step"],
               font=font(17, True), fill=TEAL)
        rid = s.get("reaction_id")
        if rid:
            d.text((ax0 - 6, y + CELL // 2 - 42), rid,
                   font=font(16, True), fill=NAVY)
        xp = ax0 + GAP
        mapped = MAPPED_BY_STEP.get(s["step_id"])
        mol, hla, hlb = product_with_centers(mapped)
        pic = mol_png(mol, (CELL, CELL), hla, hlb) if mol is not None else None
        if pic is not None:
            img.paste(pic, (xp, y))
            any_mapped = True
        else:
            paste_mol(img, d, rhs, (xp, y, CELL, CELL), unparsed)
        centered_lines(d, xp + CELL // 2, y + CELL + 4, rhs, font(14), GRAY, CELL)
        info = "%s / %s" % (s["reaction_class"] or "반응 유형 미확인",
                            s["named_reaction_top"] or "반응명 후보 없음")
        yy = centered_lines(d, W // 2, y + CELL + 46, info, font(17), NAVY, W - 120)
        extra = "이탈기 %s · 정책 확률 %s" % (
            s["leaving_group_signature"] or "미확인",
            ("%.4f" % s["policy_probability"])
            if s["policy_probability"] is not None else "없음")
        centered_lines(d, W // 2, yy, extra, font(15), GRAY, W - 120)
        y += rowh
    note = ("강조 표시는 원자 매핑으로 확인한 반응 중심과 새로 형성된 결합이다."
            if any_mapped else "원자 매핑이 없어 반응 중심을 강조하지 않았다.")
    d.text((30, H - 46), note, font=font(16), fill=PURPLE)
    p = os.path.join(figdir, stem + ".png")
    img.save(p)
    return {"file": os.path.basename(p), "title": title,
            "data": {"route_id": block["route_id"],
                     "highlight_basis": note,
                     "steps": [{"forward_step": s["forward_step"],
                                "reaction_smiles": s["reaction_smiles"],
                                "reaction_class": s["reaction_class"],
                                "named_reaction_top": s["named_reaction_top"],
                                "policy_probability": s["policy_probability"]}
                               for s in steps]},
            "units": "없음", "priority": "high"}


# ---------------------------------------------------------------------------
# Figure 17. 선정 경로 비교
# ---------------------------------------------------------------------------
def fig_selected_comparison(data, figdir):
    sel = data["selected"]
    blocks = [(k, sel[k + "_route"])
              for k in ("primary", "alternative", "research")
              if sel.get(k + "_route")]
    if len(blocks) < 2:
        return None
    titles = {"primary": "대표 경로", "alternative": "대안 경로",
              "research": "연구용 경로"}
    W = 430 * len(blocks) + 60
    H = 800
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((30, 24), "Figure 17. 선정 경로의 핵심 합성 전략 비교",
           font=font(30, True), fill=NAVY)
    by_id = {r["route_id"]: r for r in data["comparison"]}
    x = 30
    for role, blk in blocks:
        r = by_id.get(blk["route_id"], {})
        d.rounded_rectangle([x, 86, x + 410, H - 40], 12, outline=TEAL, width=2)
        d.text((x + 18, 100), titles[role], font=font(24, True), fill=RED)
        d.text((x + 18, 136), "%s (원본 %s위 / 종합 %s위)"
               % (blk["route_id"], blk["original_rank"], blk["mcda_rank"]),
               font=font(18), fill=NAVY)
        yy = 176
        rows = [
            ("전략군", blk["strategy_name"]),
            ("단계 수 / LLS", "%d / %d" % (blk["total_reaction_count"],
                                          blk["longest_linear_sequence"])),
            ("종합 점수", "%.4f" % blk["mcda_total_score"]),
            ("Pareto 상태", blk["pareto_status"]),
            ("순위 안정성", str(blk["rank_stability"])),
            ("타당성", str(blk["feasibility_status"])),
            ("출발물질 수", "%d종" % len(blk["starting_materials"])),
            ("최대 출발물질 비중",
             str(r.get("largest_sm_heavy_atom_fraction_of_target", "-"))),
            ("핵심 반응 순서", " → ".join(
                s["reaction_class"] or "미확인" for s in blk["reactions"])),
        ]
        for k, v in rows:
            d.text((x + 18, yy), k, font=font(16, True), fill=GRAY)
            yy = centered_lines(d, x + 205, yy + 22, v, font(16), NAVY, 374) + 8
        x += 430
    p = os.path.join(figdir, "fig17_representative_route_comparison.png")
    img.save(p)
    return {"file": os.path.basename(p),
            "title": "선정 경로의 핵심 합성 전략 비교",
            "data_file": "top_routes_comparison.csv", "units": "없음",
            "priority": "high"}


# ---------------------------------------------------------------------------
def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="Phase 2 경로 분석 그림 생성")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--top-k", type=int, default=12)
    args = ap.parse_args(argv)

    out = args.output_dir
    figdir = os.path.join(out, "figures")
    os.makedirs(figdir, exist_ok=True)

    import score_routes as S
    data = {
        "norm": R.read_json(os.path.join(out, "normalized_routes.json")),
        "unique": R.read_json(os.path.join(out, "unique_routes.json")),
        "validation": R.read_json(os.path.join(out, "route_validation.json")),
        "dedup": R.read_json(os.path.join(out, "deduplication_summary.json")),
        "rxn": R.read_json(os.path.join(out, "reaction_registry.json")),
        "strat": R.read_json(os.path.join(out, "strategy_clusters.json")),
        "clusters": R.read_json(os.path.join(out, "route_clusters.json")),
        "review": R.read_json(os.path.join(out, "chemical_review_notes.json")),
        "scoring": R.read_json(os.path.join(out, "scoring_breakdown.json")),
        "sens": R.read_json(os.path.join(out, "sensitivity_summary.json")),
        "pareto": R.read_json(os.path.join(out, "pareto_analysis.json")),
        "selected": R.read_json(os.path.join(out, "selected_routes.json")),
        "metrics": S.read_csv_rows(os.path.join(out, "route_metrics.csv")),
        "scoring_rows": S.read_csv_rows(os.path.join(out, "route_scoring.csv")),
        "sens_rows": S.read_csv_rows(os.path.join(out, "ranking_sensitivity.csv")),
        "pareto_rows": S.read_csv_rows(os.path.join(out, "pareto_front.csv")),
        "simmatrix": S.read_csv_rows(os.path.join(
            out, "route_similarity_matrix.csv")),
        "comparison": S.read_csv_rows(os.path.join(
            out, "top_routes_comparison.csv")),
    }
    sel = data["selected"]
    data["roles"] = {}
    for k in ("primary", "alternative", "research"):
        b = sel.get(k + "_route")
        if b:
            data["roles"][b["route_id"]] = k

    for route in data["unique"]["routes"]:
        for st in route["reactions"]:
            MAPPED_BY_STEP[st["step_id"]] = st.get("mapped_reaction_smiles")

    unparsed = []
    manifest = OrderedDict()
    manifest["generated_at"] = R.utc_now()
    manifest["environment"] = R.environment_record()
    manifest["generator"] = "skill/synthesis-report/scripts/make_route_figures.py"
    manifest["rules"] = [
        "분자 구조는 실제 SMILES 로 RDKit 이 그렸다. 이미지 생성형 AI 를 쓰지 않았다.",
        "결합 변화 강조는 원자 매핑으로 확인된 반응 중심에만 적용했다.",
        "반응 화살표는 정방향 합성 기준이다.",
        "실제 결과가 없는 분석의 그림은 만들지 않았다.",
    ]
    figs = OrderedDict()

    def add(key, meta):
        if meta:
            m = OrderedDict(meta)
            m["generated_at"] = R.utc_now()
            m["generator"] = manifest["generator"]
            figs[key] = m

    add("figure_01", fig_target(data, figdir))
    add("figure_02", fig_workflow(data, figdir))
    add("figure_03", fig_filtering(data, figdir))
    add("figure_04", fig_length(data, figdir))
    add("figure_05", fig_strategy(data, figdir))
    add("figure_06", fig_reaction_class(data, figdir))
    add("figure_07", fig_intermediate_network(data, figdir))
    m8, m9 = fig_similarity(data, figdir)
    add("figure_08", m8)
    add("figure_09", m9)
    m10, m11 = fig_ranking(data, figdir, args.top_k)
    add("figure_10", m10)
    add("figure_11", m11)
    m12, m12b = fig_sensitivity(data, figdir, args.top_k)
    add("figure_12", m12)
    add("figure_12b", m12b)
    add("figure_13", fig_pareto(data, figdir))
    add("figure_14", fig_route_scheme(sel.get("primary_route"), figdir,
                                      "fig14_primary_route",
                                      "Figure 14. 대표 경로 (정방향 합성)", unparsed))
    add("figure_15", fig_route_scheme(sel.get("alternative_route"), figdir,
                                      "fig15_alternative_route",
                                      "Figure 15. 대안 경로 (정방향 합성)", unparsed))
    add("figure_16", fig_route_scheme(sel.get("research_route"), figdir,
                                      "fig16_research_route",
                                      "Figure 16. 연구용 경로 (정방향 합성)", unparsed))
    add("figure_17", fig_selected_comparison(data, figdir))

    manifest["figure_count"] = len(figs)
    manifest["unparsed_smiles"] = sorted({s for s in unparsed if s})
    manifest["report_insertion_candidates"] = [
        k for k, v in figs.items() if v.get("priority") == "high"]
    manifest["figures"] = figs
    R.write_json(os.path.join(out, "figure_manifest.json"), manifest)

    print("그림 %d장 생성 (%s)" % (len(figs), figdir))
    print("보고서 삽입 후보(우선순위 high): %d장"
          % len(manifest["report_insertion_candidates"]))
    if manifest["unparsed_smiles"]:
        print("구조를 그리지 못한 SMILES: %s" % manifest["unparsed_smiles"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
