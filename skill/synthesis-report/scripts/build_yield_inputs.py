# -*- coding: utf-8 -*-
"""Phase 4 수율 예측 대상 반응 입력을 만든다 (§13, §14).

대상은 세 묶음이다.
  tier1  대표/대안/연구 경로에 실제로 쓰인 반응 (R004, R017, R005)
  tier2  Phase 3 가 남긴 phase4_yield_candidates.json 의 후보
  all    357개 고유 반응 전체 (적용 범위 분석용)

조건 변형(condition variant)을 두 가지로 만든다.
  no_reagent   REAGENT 슬롯을 비운다. 경로 자체에는 조건이 없기 때문이다.
  phase3_top1  Phase 3 Parrot top-1 조건을 넣는다.

중요: ReactionT5v2-yield 의 공식 입력 형식에는 용매 자리가 없다. Phase 3 가
예측한 solvent1/solvent2 는 이 모델에 전달되지 않는다. 따라서 이 모델의 예측은
용매 선택을 반영하지 못한다. 결과에 이 사실을 함께 기록한다.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

# 수율 예측을 우선 돌릴 반응. 코드에 적지 않고 자료에서 고른다.
# 경로 분석이 고른 대표·대안·연구 경로의 반응들이다.
# 다른 물질에서는 그 물질의 경로가 잡힌다.
TIER1 = []
ROUTE_OF = {}


def pick_tier1(summary, routes):
    """경로 분석이 고른 경로들의 반응을 우선 대상으로 삼는다.

    순위를 다시 매기지 않는다. 경로 분석이 기록한 선정을 그대로 쓴다.
    반환: (반응 ID 목록, 반응 → 경로 ID 목록)
    """
    picked, route_of = [], {}
    ROUTE_ROLE.clear()
    rlist = routes.get("routes", routes if isinstance(routes, list) else [])
    by_id = {r.get("route_id"): r for r in rlist}
    keys = ("selected_primary_route", "selected_alternative_route",
            "selected_research_route")
    for key in keys:
        sel = summary.get(key)
        rid = sel.get("route_id") if isinstance(sel, dict) else sel
        rt = by_id.get(rid)
        if not rt:
            continue
        ROUTE_ROLE[rid] = ROLE_BY_KEY.get(key, key)
        for step in rt.get("reactions", []):
            xid = step.get("reaction_id") if isinstance(step, dict) else step
            if not xid:
                continue
            if xid not in picked:
                picked.append(xid)
            route_of.setdefault(xid, [])
            if rid not in route_of[xid]:
                route_of[xid].append(rid)
    return picked, route_of
# 경로의 역할. 경로 ID 가 아니라 경로 분석이 쓴 선정 항목 이름으로 잇는다.
ROLE_BY_KEY = {"selected_primary_route": "대표 경로",
               "selected_alternative_route": "대안 경로",
               "selected_research_route": "연구용 경로"}
ROUTE_ROLE = {}          # 경로 ID → 역할. 자료를 읽어 채운다

VARIANTS = ("no_reagent", "phase3_top1")


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--route-analysis",
                    default="results/vortioxetine_full/route_analysis")
    ap.add_argument("--conditions",
                    default="results/vortioxetine_full/condition_prediction/"
                            "predictions/condition_predictions.json")
    ap.add_argument("--output-dir",
                    default="results/vortioxetine_full/yield_prediction/raw")
    args = ap.parse_args(argv)

    rl = load(os.path.join(args.route_analysis,
                           "phase3_reaction_list.json"))["reactions"]
    by = {it["reaction_id"]: it for it in rl}
    cand = load(os.path.join(args.route_analysis,
                             "phase4_yield_candidates.json"))
    tier2 = cand.get("candidate_reaction_ids") or [
        c.get("reaction_id") for c in (cand.get("candidates") or [])]
    cp = {c["reaction_id"]: c
          for c in load(args.conditions)["reactions"]}

    # 우선 대상 반응을 자료에서 고른다. 코드에 적어 두지 않는다.
    global TIER1, ROUTE_OF
    p2 = load(os.path.join(args.route_analysis, "phase2_summary.json"))
    routes = load(os.path.join(args.route_analysis,
                               "normalized_routes.json"))
    TIER1, ROUTE_OF = pick_tier1(p2, routes)
    if not TIER1:
        print("경고: 경로 분석에서 우선 대상 반응을 찾지 못했다. "
              "tier1 을 비워 둔다. 숫자를 맞추려고 아무 반응이나 "
              "넣지 않는다.")
    else:
        print("우선 대상 반응 %d개를 자료에서 골랐다: %s"
              % (len(TIER1), ", ".join("%s(%s)"
                 % (x, "/".join(ROUTE_ROLE.get(r, r)
                                for r in ROUTE_OF.get(x, [])))
                 for x in TIER1)))

    os.makedirs(args.output_dir, exist_ok=True)
    summary = {}

    for tier, ids in (("tier1", TIER1), ("tier2", tier2),
                      ("all", [it["reaction_id"] for it in rl])):
        for variant in VARIANTS:
            items = []
            for rid in ids:
                it = by.get(rid)
                if it is None:
                    continue
                rec = {
                    "id": "%s::%s" % (rid, variant),
                    "reaction_id": rid,
                    "condition_variant": variant,
                    "reactant": ".".join(it["reactants"]),
                    "product": it["product"],
                    "reaction_class": it["reaction_class"],
                    "used_in_selected_route": it["used_in_selected_route"],
                    "used_in_route_count": it["used_in_route_count"],
                }
                if tier == "tier1":
                    rec["route_ids"] = ROUTE_OF.get(rid, [])
                    rec["route_roles"] = [ROUTE_ROLE.get(r, r)
                                          for r in ROUTE_OF.get(rid, [])]
                if variant == "no_reagent":
                    rec["reagent"] = None
                    rec["catalyst"] = None
                    rec["condition_source"] = "없음 (REAGENT 슬롯 비움)"
                else:
                    c = cp.get(rid, {})
                    top = (c.get("top1_components") or {})
                    rec["catalyst"] = top.get("catalyst1")
                    reagents = [top.get("reagent1"), top.get("reagent2")]
                    reagents = [x for x in reagents if x]
                    rec["reagent"] = ".".join(reagents) if reagents else None
                    rec["condition_source"] = (
                        "Phase 3 Parrot top-1 (조건 예측값이며 실험으로 "
                        "확인된 조건이 아니다)")
                    rec["phase3_solvents_dropped"] = [
                        x for x in (top.get("solvent1"), top.get("solvent2"))
                        if x]
                    rec["solvent_note"] = (
                        "ReactionT5v2-yield 공식 입력 형식에 용매 자리가 없어 "
                        "Phase 3 예측 용매는 모델에 전달되지 않는다.")
                    rec["phase3_top1_model_score"] = c.get("top1_model_score")
                items.append(rec)
            name = "yield_input_%s_%s.json" % (tier, variant)
            path = os.path.join(args.output_dir, name)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(items, fh, ensure_ascii=False, indent=1)
            summary[name] = len(items)
            print("%-42s %4d건" % (name, len(items)))

    with open(os.path.join(args.output_dir, "yield_input_manifest.json"),
              "w", encoding="utf-8") as fh:
        json.dump({
            "files": summary,
            "tier1_reaction_ids": TIER1,
            "tier1_route_mapping": ROUTE_OF,
            "tier2_reaction_ids": tier2,
            "condition_variants": list(VARIANTS),
            "solvent_limitation": ("ReactionT5v2-yield 입력에 용매 자리가 없다. "
                                   "용매 선택은 이 모델의 예측에 반영되지 않는다."),
        }, fh, ensure_ascii=False, indent=2)
    print("\n매니페스트 저장 완료")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
