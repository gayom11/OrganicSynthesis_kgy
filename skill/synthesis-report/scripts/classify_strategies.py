# -*- coding: utf-8 -*-
"""합성 전략을 분류한다.

범용 알고리즘으로 구조적 특징을 뽑고, 대상 물질 특화 해석 모듈이 있으면
거기서 이름과 화학적 해석을 받는다. 두 층을 분리해 둔다.

예상 전략군을 미리 만들어 모든 경로를 억지로 끼워 넣지 않는다.
정의를 만족하지 않으면 mixed_strategy / other / unknown 을 쓴다.

입력: unique_routes.json , route_metrics.csv
출력: strategy_clusters.json , strategy_summary.csv
"""
from __future__ import annotations

import argparse
import importlib
import os
from collections import OrderedDict, Counter

import routelib as R

# 대상 물질 특화 해석 모듈은 이름을 적어 두지 않고 찾는다.
# strategy_*.py 를 모두 모아 각 모듈의 applies_to() 에게 물어본다.
# 그래야 새 물질의 해석 모듈을 넣기만 하면 잡힌다.
STRATEGY_MODULE_PREFIX = "strategy_"


def discover_strategy_modules():
    """이 스크립트 폴더의 strategy_*.py 를 모두 찾는다.

    없어도 실패가 아니다. 범용 구조 특징만으로도 분류는 된다.
    물질에 맞는 해석 이름이 붙지 않을 뿐이다.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    names = []
    for f in sorted(os.listdir(here)):
        if f.startswith(STRATEGY_MODULE_PREFIX) and f.endswith(".py"):
            names.append(f[:-3])
    return names


def generic_features(route, registry):
    """대상 물질과 무관한 구조적 특징을 뽑는다."""
    steps_forward = sorted(route["reactions"],
                           key=lambda x: -(x["depth_from_target"] or 0))
    seq = [s.get("reaction_class") or R.UNKNOWN for s in steps_forward]
    lgs = [s.get("leaving_group_signature") or R.UNKNOWN for s in steps_forward]

    target = route["target_canonical_smiles"]
    tgt_rings = R.ring_systems(target) or []
    sms = [s["canonical_smiles"] for s in route["starting_materials"]]

    # 목표의 고리 중 출발물질에 이미 있는 것과 경로에서 만들어지는 것
    present, constructed = [], []
    for ring in sorted(set(tgt_rings)):
        found = any(R.contains_ring_system(sm, ring) for sm in sms)
        (present if found else constructed).append(ring)

    f = OrderedDict()
    f["forward_class_sequence"] = seq
    f["forward_leaving_groups"] = lgs
    f["total_reaction_count"] = route["total_reaction_count"]
    f["longest_linear_sequence"] = route["longest_linear_sequence"]
    f["is_linear"] = route["branching_count"] == 0
    f["first_step_class"] = seq[0] if seq else None
    f["final_step_class"] = seq[-1] if seq else None
    f["target_ring_systems"] = sorted(set(tgt_rings))
    f["ring_systems_present_in_starting_materials"] = present
    f["ring_systems_constructed_in_route"] = constructed
    # 비방향족 고리가 경로에서 만들어지는지 (피페라진 등)
    f["nonaromatic_ring_constructed"] = any(
        ring and ring[0].isupper() for ring in constructed)
    f["piperazine_ring_constructed"] = (
        "C1CNCCN1" in constructed if "C1CNCCN1" in tgt_rings else None)
    f["reaction_class_multiset"] = sorted(seq)
    f["starting_material_count"] = route["unique_starting_material_count"]
    f["intermediates"] = route["intermediate_smiles"]
    return f


def generic_strategy_name(f):
    """특징에서 범용 전략 이름을 만든다. 대상 특화 모듈이 없을 때 쓴다."""
    seq = f.get("forward_class_sequence") or []
    if not seq:
        return "unknown", "반응 단계가 없어 전략을 판정할 수 없다"
    if any(c == R.UNKNOWN for c in seq):
        return "unknown", "반응 유형을 확인하지 못한 단계가 있다"
    if len(seq) == 1:
        return ("단일 단계: %s" % seq[0],
                "한 단계로 목표를 만든다")
    label = " → ".join(seq)
    constructed = f.get("ring_systems_constructed_in_route") or []
    extra = (" (경로에서 고리 %s 형성)" % ", ".join(constructed)) if constructed else ""
    return ("정방향 순서: %s%s" % (label, extra),
            "정방향 반응 유형 순서로 구분한 전략군")


def load_target_module(target_canonical, target_inchikey):
    """이 물질에 해당하는 해석 모듈을 찾는다. 없으면 None.

    모듈 스스로 applies_to() 로 자기 물질인지 답한다. 그래서 다른 물질의
    해석 모듈이 엉뚱하게 붙지 않는다.
    """
    for name in discover_strategy_modules():
        try:
            mod = importlib.import_module(name)
        except ImportError:
            continue
        try:
            if mod.applies_to(target_canonical, target_inchikey):
                return mod
        except Exception:
            continue
    return None


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="합성 전략 분류")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    out = args.output_dir
    uniq = R.read_json(os.path.join(out, "unique_routes.json"))
    routes = uniq["routes"]
    if not routes:
        raise SystemExit("고유 경로가 없다")

    registry = R.MoleculeRegistry()
    target_canonical = routes[0]["target_canonical_smiles"]
    target_inchikey = routes[0].get("target_inchikey")
    tmod = load_target_module(target_canonical, target_inchikey)

    feats = {}
    for route in routes:
        feats[route["route_id"]] = generic_features(route, registry)

    # 전략군 묶기: 정방향 반응 유형 순서 + 경로에서 만들어지는 고리
    groups = OrderedDict()
    for route in routes:
        f = feats[route["route_id"]]
        key = ("|".join(f["forward_class_sequence"]),
               "|".join(f["ring_systems_constructed_in_route"]))
        groups.setdefault(key, []).append(route)

    clusters = []
    for i, (key, members) in enumerate(
            sorted(groups.items(), key=lambda x: (-len(x[1]),
                                                  x[1][0]["original_rank"]))):
        rep_f = feats[members[0]["route_id"]]
        gname, gdesc = generic_strategy_name(rep_f)
        interp = None
        if tmod is not None:
            try:
                interp = tmod.describe_strategy(rep_f)
            except Exception as exc:
                interp = None
                gdesc += " (대상 특화 해석 실패: %s)" % exc

        # 공통 핵심 반응과 중간체
        rxn_sets = [set(s.get("reaction_id") for s in m["reactions"])
                    for m in members]
        common_rxn = sorted(set.intersection(*rxn_sets)) if rxn_sets else []
        inter_sets = [set(m["intermediate_smiles"]) for m in members]
        common_inter = sorted(set.intersection(*inter_sets)) if inter_sets else []
        lengths = Counter(m["total_reaction_count"] for m in members)
        sm_counts = Counter(m["unique_starting_material_count"] for m in members)

        # 출발물질 특징
        sm_all = Counter()
        for m in members:
            for s in m["starting_materials"]:
                sm_all[s["canonical_smiles"]] += 1

        c = OrderedDict()
        c["cluster_id"] = "C%02d" % (i + 1)
        c["strategy_name"] = (interp or {}).get("strategy_name") or gname
        c["generic_strategy_name"] = gname
        c["strategy_name_source"] = ("target_specific_module"
                                     if interp else "generic_algorithm")
        c["description"] = (interp or {}).get("description") or gdesc
        c["route_count"] = len(members)
        c["route_ids"] = [m["route_id"] for m in members]
        c["forward_class_sequence"] = rep_f["forward_class_sequence"]
        c["common_core_reactions"] = common_rxn
        c["common_intermediates"] = common_inter
        c["ring_systems_constructed_in_route"] = rep_f["ring_systems_constructed_in_route"]
        c["ring_systems_present_in_starting_materials"] = \
            rep_f["ring_systems_present_in_starting_materials"]
        c["representative_starting_materials"] = [
            {"canonical_smiles": k, "route_count": v}
            for k, v in sm_all.most_common(6)]
        c["route_length_distribution"] = OrderedDict(
            ("%d단계" % k, v) for k, v in sorted(lengths.items()))
        c["starting_material_count_distribution"] = OrderedDict(
            ("%d종" % k, v) for k, v in sorted(sm_counts.items()))
        c["potential_advantages"] = (interp or {}).get("potential_advantages") or []
        c["identified_limits"] = (interp or {}).get("identified_limits") or []
        c["evidence"] = (interp or {}).get("evidence") or (
            "정방향 반응 유형 순서와 경로에서 형성되는 고리 계로 묶었다")
        c["uncertainty"] = (
            "반응 유형은 원자 매핑 기반 결합 변화에서 얻었다. 전략의 장점과 한계는 "
            "구조적 근거에 따른 검토 의견이며 실험 결과가 아니다.")
        clusters.append(c)

    # 경로별 전략 배정
    assign = []
    for c in clusters:
        for rid in c["route_ids"]:
            f = feats[rid]
            row = OrderedDict([
                ("route_id", rid),
                ("cluster_id", c["cluster_id"]),
                ("strategy_name", c["strategy_name"]),
                ("strategy_name_source", c["strategy_name_source"]),
                ("forward_class_sequence", " → ".join(f["forward_class_sequence"])),
                ("forward_leaving_groups", ",".join(f["forward_leaving_groups"])),
                ("total_reaction_count", f["total_reaction_count"]),
                ("longest_linear_sequence", f["longest_linear_sequence"]),
                ("piperazine_ring_constructed", f["piperazine_ring_constructed"]),
                ("ring_systems_constructed_in_route",
                 ";".join(f["ring_systems_constructed_in_route"])),
                ("starting_material_count", f["starting_material_count"]),
            ])
            if tmod is not None and hasattr(tmod, "key_bond_timing"):
                route = next(r for r in routes if r["route_id"] == rid)
                try:
                    row.update(tmod.key_bond_timing(route, f))
                except Exception:
                    pass
            assign.append(row)
    assign.sort(key=lambda r: r["route_id"])

    doc = OrderedDict()
    doc["generated_at"] = R.utc_now()
    doc["target_canonical_smiles"] = target_canonical
    doc["target_inchikey"] = target_inchikey
    doc["target_specific_module"] = tmod.__name__ if tmod else None
    doc["target_structure_notes"] = getattr(tmod, "STRUCTURE_NOTES", None) if tmod else None
    doc["clustering_basis"] = ("정방향 반응 유형 순서 + 경로에서 형성되는 고리 계. "
                               "반응 유형은 원자 매핑 기반 결합 변화에서 얻었다.")
    doc["strategy_cluster_count"] = len(clusters)
    doc["route_count"] = len(routes)
    doc["clusters"] = clusters
    doc["route_assignments"] = assign
    doc["notice"] = ("전략군의 장점과 한계는 구조적 근거에 따른 검토 의견이며 "
                     "실험으로 검증된 결과가 아니다.")
    R.write_json(os.path.join(out, "strategy_clusters.json"), doc)
    R.write_csv(os.path.join(out, "strategy_summary.csv"), assign)

    print("전략군 %d개 (대상 특화 해석 모듈: %s)"
          % (len(clusters), tmod.__name__ if tmod else "없음"))
    for c in clusters:
        print("  %s  %2d개  %s" % (c["cluster_id"], c["route_count"],
                                   c["strategy_name"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
