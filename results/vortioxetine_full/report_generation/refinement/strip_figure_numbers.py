#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""보고서에 싣는 그림의 **내부 번호**를 지운다.

각 단계의 그림 생성기는 제목에 그 단계 기준의 번호를 박는다
("Figure 6. 반응 유형 분포", "그림 3. 모델 원시 출력과 ..."). 그런데
보고서는 등장 순서대로 다시 번호를 매긴다. 그래서 본문이 '그림 5' 라고
부르는 그림의 머리에 '그림 3' 이라고 적혀 있는 일이 생긴다. 읽는 사람이
표와 그림을 맞춰 볼 때 혼란스럽다.

번호만 지우고 설명은 남긴다. 그림 안의 자료(막대, 좌표, 수치)는 건드리지
않는다. 원본 파일도 그대로 두고 결과만 이 폴더에 새로 쓴다.

방법은 단순하다. 제목 줄이 있는 위쪽 띠를 흰색으로 덮고, 같은 글꼴로
번호를 뺀 제목을 다시 그린다. 제목 글자 외에는 아무것도 지우지 않도록
덮는 높이를 그림마다 지정한다.
"""
import io
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
OUT = os.path.join(HERE, "figures")

FONT_BOLD = [r"C:\Windows\Fonts\malgunbd.ttf",
             "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"]
FONT = [r"C:\Windows\Fonts\malgun.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"]
NUM = re.compile(r"^\s*(Figure|그림)\s*\d+[.．]\s*")

# (원본 상대 경로, 덮을 영역 높이, 제목 줄들, 글자 크기, x 시작, 색)
# 제목 글은 원본 그림에서 그대로 읽어 적었다. 번호만 뺐다.
JOBS = [
    {"src": "results/vortioxetine_full/route_analysis/figures/"
            "fig06_reaction_class_distribution.png",
     "stem": "rpt_reaction_class_distribution",
     "band": 62, "size": 26, "x": None, "bold": True,
     "lines": ["반응 유형 분포"]},
    {"src": "results/vortioxetine_full/condition_prediction/figures/"
            "p3_fig10_plausibility.png",
     "stem": "rpt_plausibility", "band": 0, "size": 26, "x": None,
     "bold": True, "lines": None},
    {"src": "results/vortioxetine_full/literature_validation/figures/"
            "p5_fig03_three_values.png",
     "stem": "rpt_three_values", "band": 76, "size": 25, "x": 150,
     "bold": False, "color": (31, 59, 92),
     "lines": ["모델 원시 출력과 문헌 실험 수율은 다른 값이다",
               "② 검증을 통과한 AI 수율(accepted_yield_percent)은 "
               "5종 모두 null 이라 막대가 없다"]},
]


def pick(cands, size):
    for p in cands:
        if os.path.isfile(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def peek(path):
    """제목 줄을 눈으로 확인하기 전에 띠 높이를 가늠하려고 쓴다."""
    im = Image.open(path)
    return im.size


def run(job):
    src = os.path.join(ROOT, job["src"])
    im = Image.open(src).convert("RGB")
    if job["band"] and job["lines"]:
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, im.size[0], job["band"]], fill="white")
        f = pick(FONT_BOLD if job["bold"] else FONT, job["size"])
        color = tuple(job.get("color") or (31, 59, 92))
        y = 8
        for ln in job["lines"]:
            w = d.textlength(ln, font=f)
            x = job["x"] if job["x"] is not None else (im.size[0] - w) / 2
            d.text((x, y), ln, font=f, fill=color)
            y += job["size"] + 6
    dst = os.path.join(OUT, job["stem"] + ".png")
    im.save(dst)
    return {"source": job["src"], "output": os.path.relpath(dst, ROOT)
            .replace(os.sep, "/"), "title_band_px": job["band"],
            "new_title": job["lines"], "size": im.size}


def main():
    os.makedirs(OUT, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "--peek":
        for j in JOBS:
            print("  %-34s %s" % (j["stem"],
                                  peek(os.path.join(ROOT, j["src"]))))
        return
    rec = []
    for j in JOBS:
        if not j["lines"]:
            print("  %-30s 건너뜀 (보고서에서 뺄 예정)" % j["stem"])
            continue
        r = run(j)
        rec.append(r)
        print("  %-30s %s  띠 %dpx" % (j["stem"], r["size"],
                                      r["title_band_px"]))
    with io.open(os.path.join(HERE, "stripped_figures.json"), "w",
                 encoding="utf-8", newline="\n") as fh:
        json.dump({"why": ("단계별 그림의 내부 번호가 보고서 번호와 "
                           "달라 생기는 혼란을 없앴다. 번호만 지우고 "
                           "설명과 자료는 그대로 두었다."),
                   "originals_untouched": True,
                   "figures": rec}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


if __name__ == "__main__":
    main()
