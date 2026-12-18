# -*- coding: utf-8 -*-
"""이전 단계 결과에서 반응별 연결 정보를 모은다 (Phase 7 §16).

이전 단계의 판정을 바꾸지 않고 그대로 인용한다. 없는 항목은 없다고 적는다.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path


def jload(p):
    # 안 준 선택 인자는 None 으로 온다. Path(None) 은 TypeError 를 내는데
    # 아래 except 가 그 종류를 안 잡아서 통째로 죽었다. 문헌 검증과
    # SynthEx 결과가 없는 물질에서 이 단계가 아예 돌지 않았다.
    if not p:
        return None
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None


def main(a):
    out = {}
    reg = jload(a.reaction_registry)
    by = {x["reaction_id"]: x for x in (reg or {}).get("reactions", [])}
    lit = jload(a.literature_match) or {}
    lit_by = {x["reaction_id"]: x for x in lit.get("per_reaction", [])}
    syn = jload(a.synthex_mapping) or {}
    syn_by = {}
    for s in syn.get("strategies", []):
        for rid in s.get("matched_aizynth_reaction_ids", []):
            syn_by[rid] = s
    routes = jload(a.synthex_routes) or {}

    for rid in a.reactions:
        r = by.get(rid)
        e = {}
        if r:
            e["aizynth"] = {
                "reaction_id": rid,
                "reaction_class": r.get("reaction_class"),
                "reaction_smiles": r.get("reaction_smiles"),
                "policy_probability": r.get("policy_probability"),
                "policy_name": r.get("policy_name"),
                "template_library_occurrence": r.get("template_library_occurrence"),
                "occurrence_route_count": r.get("occurrence_route_count"),
                "occurrence_step_count": r.get("occurrence_step_count"),
                "named_reaction_top": r.get("named_reaction_top"),
                "note": ("policy probability 는 템플릿 선택 확률이며 실제 합성 성공 "
                         "확률이 아니다."),
            }
        else:
            e["aizynth"] = {"status": "not_found"}

        s = syn_by.get(rid)
        e["synthex_strategy"] = ({
            "strategy_index": s.get("strategy_index"),
            "strategy_text": s.get("strategy_text"),
            "model": syn.get("model"),
            "mapping_basis": syn.get("method"),
            "caveat": syn.get("caveat"),
        } if s else {"status": "not_matched",
                     "note": "SynthEx 전략이 이 반응으로 해석되지 않았다"})

        found = None
        for item in (routes.get("routes") or routes.get("items") or []):
            if rid in (item.get("matched_reaction_ids") or []) or \
                    item.get("reaction_id") == rid:
                found = item
                break
        e["synthex_route"] = found or {
            "status": "not_generated",
            "note": ("SynthEx 경로 생성 단계에서 이 전략의 구조화된 경로가 만들어지지 "
                     "않았다. Phase 6 기록 참조.")}

        l = lit_by.get(rid)
        if l:
            e["literature"] = {
                "best_structural_match_level": l.get("best_structural_match_level"),
                "level_meaning": l.get("level_meaning"),
                "level_a_count": l.get("level_a_count"),
                "level_b_count": l.get("level_b_count"),
                "independent_families_level_a": l.get("independent_families_level_a"),
                "families_level_a": l.get("families_level_a"),
                "experimental_evidence_status": l.get("experimental_evidence_status"),
                "experimental_literature_yield": l.get("experimental_literature_yield"),
            }
        else:
            e["literature"] = {
                "status": "not_targeted",
                "note": ("Phase 5 문헌 검증 대상 반응에 포함되지 않았다. "
                         "문헌 근거가 없다는 뜻이 아니라 검증을 수행하지 않았다는 뜻이다.")}
        out[rid] = e

    res = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "sources": {"reaction_registry": a.reaction_registry,
                       "literature_match": a.literature_match,
                       "synthex_mapping": a.synthex_mapping,
                       "synthex_routes": a.synthex_routes},
           "principle": "이전 단계 판정을 인용만 하고 바꾸지 않는다.",
           **out}
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    for rid in a.reactions:
        e = out[rid]
        print("  %s  AiZynth %s / SynthEx 전략 %s / 문헌 %s"
              % (rid,
                 e["aizynth"].get("reaction_class", e["aizynth"].get("status")),
                 ("매칭" if "strategy_text" in e["synthex_strategy"] else "미매칭"),
                 e["literature"].get("best_structural_match_level",
                                     e["literature"].get("status"))))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--reaction-registry", required=True)
    p.add_argument("--literature-match", default=None)
    p.add_argument("--synthex-mapping", default=None)
    p.add_argument("--synthex-routes", default=None)
    p.add_argument("--reactions", nargs="+", required=True)
    p.add_argument("--out", required=True)
    raise SystemExit(main(p.parse_args()))
