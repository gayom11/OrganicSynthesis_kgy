# -*- coding: utf-8 -*-
"""사용자가 캡처한 Discovery Studio 3D 화면 이미지를 보고서용 한 장으로 묶는다.

새로 계산하지 않는다. 이미 있는 이미지를 자르고 배열할 뿐이다.
분자 정보는 visualization_manifest.json 에서 읽는다. 코드에 적지 않는다.

사용법:  python make_dsv_figure.py --root <저장소> [--out <png 경로>]
"""
import argparse
import io
import json
import math
import os

from PIL import Image

DEFAULT_RESULTS_REL = "results/vortioxetine_full"
REL = DEFAULT_RESULTS_REL + "/structure_visualization"  # --results-dir 로 덮어쓴다


def autocrop(im, margin=12, thresh=18):
    """검은 바탕을 잘라 분자가 차지하는 부분만 남긴다."""
    g = im.convert("L")
    bbox = g.point(lambda v: 255 if v > thresh else 0).getbbox()
    if not bbox:
        return im
    l, t, r, b = bbox
    l = max(0, l - margin)
    t = max(0, t - margin)
    r = min(im.width, r + margin)
    b = min(im.height, b + margin)
    return im.crop((l, t, r, b))


def pad_to_ratio(im, ratio=4 / 3.0, bg=(0, 0, 0)):
    """칸마다 가로세로 비를 맞춰 패널이 들쭉날쭉해 보이지 않게 한다.

    잘라내지 않고 바탕색만 덧댄다. 분자 크기는 그대로다.
    """
    w, h = im.size
    if w / float(h) < ratio:
        w2, h2 = int(round(h * ratio)), h
    else:
        w2, h2 = w, int(round(w / ratio))
    canvas = Image.new("RGB", (w2, h2), bg)
    canvas.paste(im, ((w2 - w) // 2, (h2 - h) // 2))
    return canvas


def build(root, out_png):
    man = json.load(io.open(os.path.join(root, REL, "visualization_manifest.json"),
                            encoding="utf-8"))
    items = man.get("user_captured_images", {}).get("items", [])
    if not items:
        raise SystemExit("캡처 이미지가 등록돼 있지 않다.")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    for cand in ("Malgun Gothic", "맑은 고딕", "NanumGothic", "Gulim"):
        if any(f.name == cand for f in font_manager.fontManager.ttflist):
            plt.rcParams["font.family"] = cand
            break
    plt.rcParams["axes.unicode_minus"] = False

    n = len(items)
    cols = 4 if n > 3 else n
    rows = math.ceil(n / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(3.4 * cols, 3.5 * rows),
                             facecolor="white")
    axes = [axes] if n == 1 else list(axes.flat)

    for ax, it in zip(axes, items):
        path = os.path.join(root, it["file"].replace("/", os.sep))
        im = pad_to_ratio(autocrop(Image.open(path).convert("RGB")))
        ax.imshow(im)
        rx = ", ".join(it.get("related_reactions") or []) or "-"
        name = it.get("molecule_name", "")
        if len(name) > 34:
            name = name[:33] + "…"
        ax.set_title("%s  %s\n%s · 반응 자리 %s"
                     % (it["molecule_id"], name, rx,
                        ", ".join(it.get("reaction_site_atoms") or [])),
                     fontsize=8.5, linespacing=1.4)
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_edgecolor("#bbbbbb")

    for ax in axes[n:]:
        ax.axis("off")

    fig.suptitle("Discovery Studio Visualizer 로 본 3D 구조 (공-막대 모형)",
                 fontsize=12, y=0.995)
    fig.text(0.5, 0.005,
             "좌표는 Phase 7 MOPAC PM7 최적화 결과를 그대로 쓴 것이다. "
             "Discovery Studio 는 구조를 다시 최적화하지 않았다. "
             "이름표는 붙이지 않았으며 반응 자리 수치는 본문 표에 있다.",
             ha="center", fontsize=8, color="#444444")
    fig.tight_layout(rect=[0, 0.02, 1, 0.97])

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=200, facecolor="white")
    fig.savefig(out_png.replace(".png", ".svg"), facecolor="white")
    plt.close(fig)
    return out_png, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    out = a.out or os.path.join(a.root, REL, "figures",
                                "fig3_dsv_3d_structures.png")
    p, n = build(a.root, out)
    print("그림 %d칸: %s (%d bytes)" % (n, p, os.path.getsize(p)))


if __name__ == "__main__":
    main()
