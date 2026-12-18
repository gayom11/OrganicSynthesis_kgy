#!/usr/bin/env python
"""summary.json 으로 보고서 그림을 만든다. RDKit, Pillow, matplotlib 이 필요하다.

  fig1_route.png             정방향 합성 경로: 단계마다 출발물질 → 생성물 구조와 이름, 재고 표기
  fig2_conditions.png        단계별 1위 조건 후보(ASKCOS, Parrot)의 성분 구조
  fig3_yieldbert.png         Yield-BERT 학습 범위 안 대조군: 실측 대 예측 수율
  fig4_yield_applicability.png  단계별 수율 모델 원시 출력과 적용 판정

교수님 예제의 make_figures.py 를 바탕으로 범용화했다. 바뀐 점은 docs/reuse_log.md 에 있다.
주요 차이는 다음과 같다.
  - 조건 후보의 검토 문구를 고정 문자열이 아니라 실제 review_flags 내용으로 쓴다.
  - 반응물 수가 2개가 아니어도 캔버스 폭을 맞춘다. 생성물이 여러 개여도 그린다.
  - RDKit 이 읽지 못한 SMILES 는 그림을 지어내지 않고 빈 칸으로 두고 사실을 적는다.
  - 이름이 없는 화합물은 SMILES 로 표기한다.
  - 결과가 없는 그림은 만들지 않는다.

사용: python make_figures.py --dir results/vortioxetine --out report/figures
"""
import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont
from rdkit import Chem, RDLogger
from rdkit.Chem import Draw

RDLogger.DisableLog("rdApp.*")

FONT_CANDIDATES = [r"C:\Windows\Fonts\malgun.ttf",
                   "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
                   "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                   "/System/Library/Fonts/AppleSDGothicNeo.ttc"]
FONT_BOLD_CANDIDATES = [r"C:\Windows\Fonts\malgunbd.ttf",
                        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"]
TEAL, NAVY, GRAY, PURPLE, RED = "#006D70", "#162B48", "#47596B", "#644D99", "#B3261E"
AMBER = "#8A6100"


def font(size, bold=False):
    for path in (FONT_BOLD_CANDIDATES if bold else []) + FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    raise SystemExit("한글 글꼴을 찾지 못했다. FONT_CANDIDATES 에 글꼴 경로를 추가한다.")


def pick_mpl_font():
    """matplotlib 에 쓸 한글 글꼴 이름을 고른다. 없으면 기본값을 쓴다."""
    for name in ("Malgun Gothic", "NanumGothic", "Noto Sans CJK KR", "AppleGothic"):
        try:
            font_manager.findfont(name, fallback_to_default=False)
            return name
        except Exception:
            continue
    return None


def mol_image(smiles, size, unparsed):
    """구조 이미지를 돌려준다. 읽지 못하면 None 을 돌려주고 목록에 남긴다(지어내지 않는다)."""
    mol = Chem.MolFromSmiles(smiles) if smiles else None
    if mol is None:
        unparsed.append(smiles)
        return None
    return Draw.MolToImage(mol, size=size).convert("RGB")


def paste_mol(img, d, smiles, box, unparsed):
    """구조를 붙이거나, 읽지 못했으면 빈 칸과 안내 문구를 둔다."""
    x, y, w, h = box
    pic = mol_image(smiles, (w, h), unparsed)
    if pic is not None:
        img.paste(pic, (x, y))
        return
    d.rectangle([x + 4, y + 4, x + w - 4, y + h - 4], outline=GRAY, width=2)
    f = font(max(14, h // 10))
    d.text((x + 12, y + h // 2 - f.size), "구조를 그리지 못함", font=f, fill=RED)
    d.text((x + 12, y + h // 2 + 4), (smiles or "")[:24], font=f, fill=GRAY)


def wrap(draw, text, fnt, max_w):
    """단어 단위로 접고, 한 단어가 칸보다 길면 글자 단위로 쪼갠다.

    화합물 이름에는 띄어쓰기가 없는 긴 이름이 많다. 단어 단위로만 접으면 그림 밖으로 넘친다.
    """
    def split_long(word):
        out, cur = [], ""
        for ch in word:
            if cur and draw.textlength(cur + ch, font=fnt) > max_w:
                out.append(cur)
                cur = ch
            else:
                cur += ch
        if cur:
            out.append(cur)
        return out

    lines, cur = [], ""
    for word in str(text).split(" "):
        for piece in (split_long(word)
                      if draw.textlength(word, font=fnt) > max_w else [word]):
            trial = (cur + " " + piece).strip()
            if cur and draw.textlength(trial, font=fnt) > max_w:
                lines.append(cur)
                cur = piece
            else:
                cur = trial
    lines.append(cur)
    return lines


def centered_lines(draw, cx, y, text, fnt, fill, max_w, gap=4):
    for line in wrap(draw, text, fnt, max_w):
        draw.text((cx - draw.textlength(line, font=fnt) / 2, y), line, font=fnt, fill=fill)
        y += fnt.size + gap
    return y


def arrow(draw, x0, x1, y, color=NAVY):
    draw.line([(x0, y), (x1, y)], fill=color, width=4)
    draw.polygon([(x1, y), (x1 - 16, y - 9), (x1 - 16, y + 9)], fill=color)


def name_of(c):
    return c.get("name_ko") or c.get("smiles") or "이름 없음"


# ---------------------------------------------------------------------------------------------
def fig_route(summary, out, unparsed):
    steps = summary["route"]["steps"]
    if not steps:
        return None
    f_name, f_small, f_head, f_big = font(28), font(22), font(28, True), font(40, True)
    cw, ch, plus_w, arrow_w, pad = 340, 230, 60, 140, 20
    head_h, cap_h = 50, 170
    row_h = head_h + ch + cap_h
    # 단계마다 칸 수가 다르므로 가장 넓은 줄에 맞춘다
    max_cells = max(len(s["reactants"]) + len(s["products"]) for s in steps)
    max_plus = max(len(s["reactants"]) - 1 + len(s["products"]) - 1 for s in steps)
    width = 2 * pad + max_cells * cw + max(max_plus, 0) * plus_w + arrow_w
    img = Image.new("RGB", (width, row_h * len(steps) + pad), "white")
    d = ImageDraw.Draw(img)

    for i, st in enumerate(steps):
        y0 = pad + i * row_h
        d.text((pad, y0), "%d단계" % st["forward_step"], font=f_head, fill=TEAL)
        prob = st.get("policy_probability")
        if prob is not None:
            d.text((pad + 110, y0 + 4), "AiZynthFinder 정책 확률 %.4f" % prob,
                   font=f_small, fill=GRAY)
        ym = y0 + head_h
        x = pad
        for j, comp in enumerate(st["reactants"]):
            paste_mol(img, d, comp["smiles"], (x, ym, cw, ch), unparsed)
            y = centered_lines(d, x + cw / 2, ym + ch + 2, name_of(comp), f_name, NAVY, cw - 10)
            if comp.get("stock"):
                centered_lines(d, x + cw / 2, y + 2, comp["stock"], f_small, GRAY, cw - 10, gap=2)
            x += cw
            if j < len(st["reactants"]) - 1:
                d.text((x + plus_w / 2 - 12, ym + ch / 2 - 24), "+", font=f_big, fill=NAVY)
                x += plus_w
        arrow(d, x + 20, x + arrow_w - 15, ym + ch // 2)
        x += arrow_w
        for k, prod in enumerate(st["products"]):
            paste_mol(img, d, prod["smiles"], (x, ym, cw, ch), unparsed)
            y = centered_lines(d, x + cw / 2, ym + ch + 2, name_of(prod), f_name, PURPLE, cw - 10)
            cls = st.get("reaction_class_ko") or "반응 유형 미확인"
            centered_lines(d, x + cw / 2, y + 2, cls, f_small, GRAY, cw - 10, gap=2)
            x += cw
            if k < len(st["products"]) - 1:
                d.text((x + plus_w / 2 - 12, ym + ch / 2 - 24), "+", font=f_big, fill=NAVY)
                x += plus_w
    path = out / "fig1_route.png"
    img.save(path)
    return path


def fig_conditions(summary, out, unparsed):
    steps = summary["route"]["steps"]
    per_step = summary["conditions"]["per_step"]
    groups_per_step = []
    for st in steps:
        c = per_step.get(st["id"], {})
        gs = []
        if c.get("askcos"):
            a = c["askcos"][0]
            notes = []
            if a.get("temperature_K") is not None:
                notes.append("%.2f K (%.2f °C)" % (a["temperature_K"], a["temperature_C"]))
            if a.get("score") is not None:
                notes.append("점수 %.5f (수율 아님)" % a["score"])
            gs.append(("ASKCOS 1위",
                       [(x["smiles"], name_of(x), "") for x in a["components"]],
                       notes, a.get("review_flags", [])))
        if c.get("parrot"):
            p = c["parrot"][0]
            notes = ["온도 예측 없음"]
            if p.get("score") is not None:
                notes.append("점수 %g (수율 아님)" % p["score"])
            gs.append(("Parrot 1위",
                       [(v["smiles"], name_of(v), k) for k, v in p["slots"].items()],
                       notes, []))
        groups_per_step.append(gs)
    if not any(groups_per_step):
        return None

    f_name, f_small, f_head, f_group = font(22), font(20), font(28, True), font(26, True)
    cell_w, cell_h, gap, pad = 200, 140, 70, 20
    max_cols = max((len(c) for gs in groups_per_step for _, c, _, _ in gs), default=1)
    max_cols = max(max_cols, 1)
    group_w = max_cols * cell_w
    n_groups = max((len(gs) for gs in groups_per_step), default=1)
    width = 2 * pad + n_groups * group_w + (n_groups - 1) * gap
    # 플래그 줄 수에 따라 높이를 늘린다
    step_h = 92 + cell_h + 90 + 26 * (2 + max((len(f) for gs in groups_per_step
                                              for _, _, _, f in gs), default=0))
    img = Image.new("RGB", (width, pad + step_h * len(steps)), "white")
    d = ImageDraw.Draw(img)

    for i, st in enumerate(steps):
        y0 = pad + i * step_h
        title = "%d단계  %s → %s" % (
            st["forward_step"],
            " + ".join(name_of(r) for r in st["reactants"]),
            " + ".join(name_of(p) for p in st["products"]))
        centered_lines(d, width / 2, y0, title, f_head, TEAL, width - 2 * pad)
        for gi, (gtitle, comps, notes, flags) in enumerate(groups_per_step[i]):
            gx = pad + gi * (group_w + gap)
            d.text((gx, y0 + 52), gtitle, font=f_group, fill=NAVY)
            for k, (smi, nm, slot) in enumerate(comps):
                x = gx + k * cell_w
                paste_mol(img, d, smi, (x, y0 + 92, cell_w, cell_h), unparsed)
                y = centered_lines(d, x + cell_w / 2, y0 + 92 + cell_h + 2, nm,
                                   f_name, NAVY, cell_w - 8, gap=2)
                if slot:
                    centered_lines(d, x + cell_w / 2, y, slot, f_small, GRAY, cell_w - 8, gap=2)
            ny = y0 + 92 + cell_h + 80
            for line in notes:
                d.text((gx, ny), line, font=f_small, fill=GRAY)
                ny += 26
            for flag in flags:               # 실제 검토 문구를 그대로 쓴다
                for line in wrap(d, "검토: " + flag, f_small, group_w - 8):
                    d.text((gx, ny), line, font=f_small, fill=RED)
                    ny += 26
    path = out / "fig2_conditions.png"
    img.save(path)
    return path


def fig_yieldbert(summary, out):
    yb = summary["yields"]["checks"].get("yieldbert", {})
    ctr = yb.get("in_domain_controls") or []
    if yb.get("status") != "success" or not ctr:
        return None
    name = pick_mpl_font()
    if name:
        plt.rcParams["font.family"] = name
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(7.0, 3.8), dpi=200)
    xs = range(len(ctr))
    ax.bar([x - 0.19 for x in xs], [c["true_percent"] for c in ctr], 0.36,
           color="#9BB0C1", label="실측 수율")
    ax.bar([x + 0.19 for x in xs], [c["predicted_percent"] for c in ctr], 0.36,
           color=TEAL, label="Yield-BERT 예측")
    for x, c in zip(xs, ctr):
        ax.text(x - 0.19, c["true_percent"] + 1.5, "%.2f" % c["true_percent"],
                ha="center", fontsize=9, color=NAVY)
        ax.text(x + 0.19, c["predicted_percent"] + 1.5, "%.2f" % c["predicted_percent"],
                ha="center", fontsize=9, color=NAVY)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(["대조 %s\n절대 오차 %.2f %%p" % (c["label"], c["abs_error_pp"])
                        for c in ctr])
    for tick, c in zip(ax.get_xticklabels(), ctr):
        tick.set_color(RED if c["abs_error_pp"] > 20 else NAVY)
    ax.set_ylim(0, 110)
    ax.set_ylabel("수율 (%)")
    sub = "학습에 쓰이지 않은 held-out %s건 전체: MAE %s %%p, R² %s" % (
        yb.get("held_out_samples"), yb.get("held_out_mae_pp"), yb.get("held_out_r2"))
    ax.set_title("Yield-BERT 학습 범위 안 대조군\n" + sub, fontsize=10, color=NAVY)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, loc="upper right", fontsize=9)
    fig.tight_layout()
    path = out / "fig3_yieldbert.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def fig_yield_applicability(summary, out):
    """단계별 두 수율 모델의 원시 출력과 적용 판정. 적용 불가 값은 진단값으로 표시한다."""
    per = summary["yields"]["per_step"]
    steps = summary["route"]["steps"]
    rows = [(s["forward_step"], per[s["id"]]) for s in steps if s["id"] in per]
    if not rows:
        return None
    name = pick_mpl_font()
    if name:
        plt.rcParams["font.family"] = name
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(7.4, 3.8), dpi=200)
    xs = range(len(rows))
    yb_vals = [(r[1]["yieldbert_raw_percent"] or 0) for r in rows]
    dr_vals = [(r[1]["drfp_raw_percent"] or 0) for r in rows]
    b1 = ax.bar([x - 0.19 for x in xs], yb_vals, 0.36, color="#9BB0C1",
                label="Yield-BERT 원시 출력", hatch="//", edgecolor="white")
    b2 = ax.bar([x + 0.19 for x in xs], dr_vals, 0.36, color=TEAL,
                label="DRFP+랜덤 포레스트 원시 출력", hatch="//", edgecolor="white")
    for bars, key in ((b1, "yieldbert"), (b2, "drfp")):
        for bar, (_, p) in zip(bars, rows):
            applicable = p["applicable"][key]
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.5,
                    "%.2f%%\n%s" % (bar.get_height(), "적용" if applicable else "적용 불가"),
                    ha="center", fontsize=8,
                    color=(NAVY if applicable else RED))
    ax.set_xticks(list(xs))
    ax.set_xticklabels(["%d단계" % fs for fs, _ in rows])
    ax.set_ylim(0, max(max(yb_vals + dr_vals) * 1.45, 60))
    ax.set_ylabel("모델 원시 출력 (%)")
    ax.set_title("단계별 수율 모델 원시 출력과 적용 판정\n"
                 "빗금은 학습 범위·입력 구성이 맞지 않아 수율로 채택하지 않은 진단값을 뜻한다",
                 fontsize=10, color=NAVY)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, loc="upper right", fontsize=9)
    fig.tight_layout()
    path = out / "fig4_yield_applicability.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    summary = json.loads((args.dir / "summary.json").read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)

    unparsed = []
    made = [fig_route(summary, args.out, unparsed),
            fig_conditions(summary, args.out, unparsed),
            fig_yieldbert(summary, args.out),
            fig_yield_applicability(summary, args.out)]
    made = [m for m in made if m]
    for m in made:
        print("저장:", m)
    skipped = 4 - len(made)
    if skipped:
        print("결과가 없어 만들지 않은 그림 %d개" % skipped)
    if unparsed:
        note = args.out / "unparsed_smiles.txt"
        note.write_text("\n".join(sorted(set(unparsed))) + "\n", encoding="utf-8")
        print("RDKit 이 읽지 못한 SMILES %d개를 %s 에 적었다(구조를 지어내지 않았다)."
              % (len(set(unparsed)), note))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
