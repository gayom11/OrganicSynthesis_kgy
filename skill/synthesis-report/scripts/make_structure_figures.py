"""Phase 9 그림 생성.

두 가지를 분명히 구분한다.
  - Discovery Studio 가 계산한 수치를 matplotlib 으로 그린 그림
  - RDKit 이 그린 구조 그림 (Discovery Studio 결과가 아니다)

실제 계산값이 없는 항목은 그리지 않는다.
"""

import argparse
import csv
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

KOREAN_FONTS = ("Malgun Gothic", "맑은 고딕", "NanumGothic", "Gulim")
# 반응별 색. 반응 ID 를 코드에 적지 않는다. 나오는 순서대로 색을 준다.
PALETTE = ("#2f6f9f", "#b4703a", "#5b8c5a", "#8a4b9c", "#9f5f2f", "#4a7f85")


def num_or_none(v):
    """빈 칸은 None 으로. 없는 값을 0 으로 바꾸지 않는다."""
    if v is None or str(v).strip() == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def reaction_colors(reaction_ids):
    """반응 ID 목록에 색을 차례로 매긴다.

    색만으로 구분하지 않는다. 그림에는 반응 ID 글자도 함께 넣는다.
    """
    ids = list(dict.fromkeys(reaction_ids))
    return {rid: PALETTE[i % len(PALETTE)] for i, rid in enumerate(ids)}


def set_font():
    have = {f.name for f in font_manager.fontManager.ttflist}
    for name in KOREAN_FONTS:
        if name in have:
            plt.rcParams["font.family"] = name
            break
    plt.rcParams["axes.unicode_minus"] = False


def read_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def figure_accessibility(rows, out_dir):
    """반응 자리 입체 환경 — Discovery Studio 가 계산한 값."""
    react = [r for r in rows
             if r["role"] == "reactant" and r["status"] == "measured"]
    react.sort(key=lambda r: (r["reaction_id"], r["molecule_id"]))
    labels = ["%s\n%s %s%s" % (r["reaction_id"], r["molecule_id"],
                               r["element_dsv"], r["atom_order"]) for r in react]
    cmap = reaction_colors([r["reaction_id"] for r in react])
    colors = [cmap.get(r["reaction_id"], "#777777") for r in react]

    fig, axes = plt.subplots(1, 3, figsize=(12.4, 4.6))
    x = range(len(react))

    ax = axes[0]
    vals = [int(r["nonbonded_heavy_within_4.0a"]) for r in react]
    ax.bar(x, vals, color=colors)
    ax.set_title("반응 자리 4.0 Å 안의\n비결합 중원자 수", fontsize=10)
    ax.set_ylabel("개수")
    for i, v in enumerate(vals):
        ax.text(i, v + 0.08, str(v), ha="center", fontsize=9)
    ax.set_ylim(0, max(vals) + 1.0)

    ax = axes[1]
    # 4.0 Å 안에 비결합 중원자가 아예 없는 자리는 값이 비어 있다. 작은
    # 분자에서 실제로 그렇다 (아세트산 등). float('') 로 죽지 않게 하고,
    # 없는 자리는 막대를 그리지 않되 '없음' 이라고 적는다. 0 으로 바꾸면
    # 거리가 0 인 것처럼 보여 거짓말이 된다.
    raw = [r.get("nearest_nonbonded_heavy_a") for r in react]
    vals = [num_or_none(v) for v in raw]
    present = [v for v in vals if v is not None]
    ax.bar(x, [v if v is not None else 0 for v in vals], color=colors)
    ax.set_title("가장 가까운\n비결합 중원자까지 거리", fontsize=10)
    ax.set_ylabel("거리 (Å)")
    for i, v in enumerate(vals):
        if v is None:
            ax.text(i, 0.02, "없음", ha="center", fontsize=8, color="0.35")
        else:
            ax.text(i, v + 0.02, "%.2f" % v, ha="center", fontsize=9)
    ax.set_ylim(0, (max(present) if present else 1.0) + 0.4)

    ax = axes[2]
    vals = [float(r["molecule_surface_area_dsv_a2"]) for r in react]
    ax.bar(x, vals, color=colors)
    ax.set_title("분자 표면적\n(Discovery Studio 계산)", fontsize=10)
    ax.set_ylabel("표면적 (Å$^2$)")
    for i, v in enumerate(vals):
        ax.text(i, v + 3, "%.0f" % v, ha="center", fontsize=9)
    ax.set_ylim(0, max(vals) * 1.18)

    for ax in axes:
        ax.set_xticks(list(x))
        ax.set_xticklabels(labels, fontsize=8)
        ax.grid(axis="y", alpha=0.25, linewidth=0.6)
        ax.set_axisbelow(True)

    handles = [plt.Rectangle((0, 0), 1, 1, color=c)
               for c in cmap.values()]
    fig.legend(handles, list(cmap), loc="lower center",
               ncol=3, frameon=False, fontsize=9,
               bbox_to_anchor=(0.5, -0.005))
    fig.suptitle("반응 자리 입체 환경 (반응물) — Discovery Studio Visualizer 계산값",
                 fontsize=12)
    fig.tight_layout(rect=(0, 0.06, 1, 0.94))
    base = os.path.join(out_dir, "fig1_reaction_site_accessibility")
    fig.savefig(base + ".png", dpi=200)
    fig.savefig(base + ".svg")
    plt.close(fig)
    return ["fig1_reaction_site_accessibility.png",
            "fig1_reaction_site_accessibility.svg"]


def figure_rdkit_structures(sdf_paths, labels, out_dir):
    """RDKit 으로 그린 구조 그림. Discovery Studio 결과가 아니다."""
    try:
        from rdkit import Chem, RDLogger
        from rdkit.Chem import Draw, AllChem
        RDLogger.DisableLog("rdApp.*")
    except ImportError:
        return []
    mols, names = [], []
    for path, label in zip(sdf_paths, labels):
        m = Chem.MolFromMolFile(path, removeHs=False)
        if m is None:
            continue
        flat = Chem.Mol(m)
        try:
            AllChem.Compute2DCoords(flat)
        except Exception:
            pass
        mols.append(flat)
        names.append(label)
    if not mols:
        return []
    img = Draw.MolsToGridImage(mols, molsPerRow=4, subImgSize=(330, 300),
                               legends=names, useSVG=False)
    base = os.path.join(out_dir, "fig2_rdkit_structures")
    data = img.data if hasattr(img, "data") else None
    if data:
        with open(base + ".png", "wb") as fh:
            fh.write(data)
    else:
        img.save(base + ".png")
    return ["fig2_rdkit_structures.png"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--qc-dir", required=True)
    args = ap.parse_args()
    set_font()
    out_dir = os.path.join(args.dir, "figures")
    os.makedirs(out_dir, exist_ok=True)

    rows = read_rows(os.path.join(args.dir, "reaction_site_accessibility.csv"))
    with open(os.path.join(args.dir, "run_manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)

    generated = []
    files = figure_accessibility(rows, out_dir)
    generated.append({
        "figure_id": "P9-F1",
        "title": "반응 자리 입체 환경 비교 (X004 / X009 / X019 반응물)",
        "actual_tool": "BIOVIA Discovery Studio Visualizer (수치 계산) + matplotlib (작도)",
        # 이번 실행의 폴더를 적는다. 보티옥세틴 경로가 박혀 있었다.
        "data_source": os.path.dirname(os.path.normpath(args.dir)).replace(
            os.sep, "/") + "/structure_visualization/"
                       "reaction_site_accessibility.csv",
        "files": files,
        "report_priority": "high",
        "caption_guidance": "Discovery Studio 가 MOPAC PM7 최적화 구조에서 계산한 "
                            "원자 사이 거리와 분자 표면적이다. 4.0 Å 안의 원자 수는 "
                            "그 거리에서 산술로 센 값이며 Discovery Studio 의 "
                            "출력 항목이 아니다.",
        "interpretation_limits": [
            "대표 입체구조 하나에서 계산한 값이다.",
            "접근성이 좋다고 해서 수율이 높거나 반응이 일어난다는 근거가 아니다.",
            "표면적은 분자 전체 값이며 반응 자리만의 노출 면적이 아니다.",
        ],
    })

    targets = manifest["targets"]
    sdfs = [t["source_file"] for t in targets]
    labels = ["%s %s" % (t["molecule_id"], t["name"]) for t in targets]
    files2 = figure_rdkit_structures(sdfs, labels, out_dir)
    if files2:
        generated.append({
            "figure_id": "P9-F2",
            "title": "분석 대상 분자의 2D 구조 (참고용)",
            "actual_tool": "RDKit",
            "data_source": "Phase 7 MOPAC 최적화 구조 SDF",
            "files": files2,
            "report_priority": "low",
            "caption_guidance": "RDKit 이 그린 2D 구조다. "
                                "Discovery Studio Visualizer 가 만든 그림이 아니다. "
                                "분자 확인용 참고 그림으로만 쓴다.",
            "interpretation_limits": [
                "Discovery Studio 결과가 아니다.",
                "2D 구조이므로 입체 배치를 나타내지 않는다.",
            ],
        })

    out = {
        "policy": "실제 계산값이 없는 항목은 그리지 않는다. "
                  "Discovery Studio 가 만들지 않은 그림은 actual_tool 에 "
                  "실제 도구를 적는다.",
        "generated": generated,
        "not_generated": [{
            "figure_id": "P9-F3",
            "title": "Discovery Studio 3D 화면 이미지",
            "reason": "SaveImage 는 Discovery Studio 클라이언트의 화면이 실제로 "
                      "그려져 있을 때만 파일을 만든다. 이 작업 세션에서는 창을 "
                      "앞으로 가져올 수 없어(SetForegroundWindow 실패) 화면이 "
                      "그려지지 않았다.",
            "handoff": "docs/phase9_manual_handoff.md",
        }],
    }
    with open(os.path.join(out_dir, "figure_manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("그림 %d개 생성" % len(generated))
    for g in generated:
        print("  %s  %s  (%s)" % (g["figure_id"], ", ".join(g["files"]),
                                  g["actual_tool"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
