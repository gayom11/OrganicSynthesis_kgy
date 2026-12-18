#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""대표·대안·연구용 경로의 2D 구조 그림만 다시 그린다.

기존 그림에는 반응 ID 가 없어서 보고서의 조건표·수율표·문헌표와 맞춰
볼 수 없었다. 생성기에 반응 ID 표시를 넣고 이 세 장만 다시 그린다.

원본 `route_analysis/figures/` 는 건드리지 않는다. 결과는 이 폴더
아래 `figures/` 에 따로 둔다. 기존 분석 결과를 바꾸지 않기 위해서다.

분자 구조는 실제 SMILES 로 RDKit 이 그린다. 이미지 생성형 AI 를 쓰지
않는다. 결합 강조는 원자 매핑으로 확인된 반응 중심에만 적용한다.
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "..", "..", "..",
                       "skill", "synthesis-report", "scripts")
sys.path.insert(0, os.path.normpath(SCRIPTS))

import make_route_figures as M      # noqa: E402

ROUTE_DIR = os.path.normpath(os.path.join(HERE, "..", ".."))
ROUTE_DIR = os.path.join(ROUTE_DIR, "route_analysis")
FIGDIR = os.path.join(HERE, "figures")


def load(name):
    with io.open(os.path.join(ROUTE_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)


def main():
    os.makedirs(FIGDIR, exist_ok=True)
    # 반응 중심 강조에 쓰는 매핑 표를 채운다.
    for route in load("unique_routes.json")["routes"]:
        for st in route["reactions"]:
            M.MAPPED_BY_STEP[st["step_id"]] = st.get(
                "mapped_reaction_smiles")

    sel = load("selected_routes.json")
    jobs = [("primary_route", "fig14_primary_route", "대표 경로 (정방향 합성)"),
            ("alternative_route", "fig15_alternative_route",
             "대안 경로 (정방향 합성)"),
            ("research_route", "fig16_research_route",
             "연구용 경로 (정방향 합성)")]
    unparsed, made = [], []
    for key, stem, title in jobs:
        meta = M.fig_route_scheme(sel.get(key), FIGDIR, stem, title,
                                  unparsed)
        if meta:
            made.append((stem, meta.get("file"),
                         sel[key]["route_id"],
                         [r["reaction_id"] for r in sel[key]["reactions"]]))
    for stem, f, rid, ids in made:
        print("  %-28s %s  반응 %s" % (rid, f, ", ".join(ids)))
    if unparsed:
        print("  구조를 못 그린 SMILES %d건: %s" % (len(unparsed), unparsed[:3]))
    else:
        print("  구조를 못 그린 SMILES 0건")
    rec = {
        "generated_at": M.R.utc_now(),
        "why": ("기존 그림에 반응 ID 가 없어 보고서의 표와 맞춰 볼 수 "
                "없었다. 반응 ID 표시만 더해 다시 그렸다."),
        "source": "route_analysis/selected_routes.json",
        "originals_untouched": "route_analysis/figures/ 는 그대로다",
        "renderer": ("RDKit. 이미지 생성형 AI 를 쓰지 않았다. 결합 강조는 "
                     "원자 매핑으로 확인된 반응 중심에만 적용했다."),
        "figures": [{"stem": s, "file": f, "route_id": r,
                     "reaction_ids": i} for s, f, r, i in made],
        "unparsed_smiles": unparsed,
    }
    with io.open(os.path.join(HERE, "scheme_figures.json"), "w",
                 encoding="utf-8", newline="\n") as fh:
        json.dump(rec, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


if __name__ == "__main__":
    main()
