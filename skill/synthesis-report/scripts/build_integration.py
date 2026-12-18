"""Phase 1~9 의 실제 결과를 하나의 검증 가능한 구조로 묶는다.

새 모델을 돌리거나 새 결과를 만들지 않는다. 이미 저장된 원본만 읽는다.
문서의 숫자와 원본이 다르면 원본을 따른다.
없는 값은 null 또는 상태값으로 둔다. 0 으로 채우지 않는다.
"""

import argparse
import csv
import hashlib
import io
import json
import os
import sys

# §31 근거 종류 — 아홉 가지
EVIDENCE_TYPES = [
    "ai_retrosynthesis_prediction",
    "ai_condition_prediction",
    "raw_ai_yield_output",
    "validated_ai_yield_prediction",
    "literature_reported_experimental_result",
    "semiempirical_quantum_chemistry_calculation",
    "estimated_physicochemical_property",
    "structural_visualization",
    "qualitative_interpretation",
]

PHASE2_TYPE_MAP = {
    "yield_prediction": "raw_ai_yield_output",
    "model_performance": "qualitative_interpretation",
}

PHASE5_TYPE_MAP = {
    "문헌 실험 수율": "literature_reported_experimental_result",
    "AI 모델 원시 출력": "raw_ai_yield_output",
    "대안 경로의 문헌 근거": "literature_reported_experimental_result",
    "출처 실존 검증": "literature_reported_experimental_result",
}

# 비교할 핵심 반응. 코드에 적지 않고 자료에서 고른다.
# --key-reactions 로 직접 지정할 수 있다.
KEY_REACTIONS = []


def pick_key_reactions(V, explicit=None):
    """비교할 반응을 세 가지 기준으로 고른다.

    1. 대표 경로가 쓰는 반응      — 경로 분석이 1순위로 꼽은 것
    2. 모델 간 공통으로 나온 반응  — 교차 비교에서 겹친 것
    3. 문헌 근거가 가장 강한 반응  — 문헌 검증에서 등급이 높은 것

    같은 반응이 여러 기준에 걸리면 다음 후보로 넘어간다. 기준을 채우지
    못하면 그만큼만 고른다. 숫자를 맞추려고 아무 반응이나 넣지 않는다.
    """
    if explicit:
        return list(explicit)

    picked, why = [], {}

    def take(rid, reason):
        if rid and rid not in picked:
            picked.append(rid)
            why[rid] = reason

    # 1. 대표 경로의 반응
    routes = load(V + "/route_analysis/normalized_routes.json", {})
    rlist = routes.get("routes", routes if isinstance(routes, list) else [])
    p2 = load(V + "/route_analysis/phase2_summary.json", {})
    # 경로 분석이 고른 대표 경로. 키 이름은 phase2_summary.json 을 따른다.
    # 순서를 바꾸지 않는다. 여기서 순위를 다시 매기지 않는다.
    rep = p2.get("selected_primary_route") or p2.get("primary_route")
    if isinstance(rep, dict):
        rep = rep.get("route_id")
    if not rep and rlist:
        # 기록된 대표가 없으면 원래 순위 1번을 쓴다. 새로 매기지 않는다.
        rep = min(rlist, key=lambda r: r.get("original_rank", 1 << 30)
                  ).get("route_id")
    for rt in rlist:
        if rt.get("route_id") == rep:
            for step in rt.get("reactions", []):
                take(step.get("reaction_id") if isinstance(step, dict)
                     else step, "대표 경로가 쓰는 반응")
            break

    # 2. 교차 비교에서 겹친 반응
    sx = load(V + "/synthex_comparison/analysis/"
                  "strategy_to_reaction_mapping.json", {})
    sx_list = (sx.get("strategies") if isinstance(sx, dict)
               else sx if isinstance(sx, list) else []) or []
    for st in sx_list:
        for rid in (st.get("matched_aizynth_reaction_ids") or []):
            take(rid, "다른 모델과 공통으로 나온 반응")

    # 3. 문헌 근거가 가장 강한 반응
    lit = read_csv(V + "/literature_validation/analysis/"
                       "literature_match_summary.csv")
    order = {"A": 0, "B": 1, "C": 2}
    for row in sorted(lit, key=lambda r: order.get(
            (r.get("match_level") or "Z").strip().upper(), 9)):
        take((row.get("reaction_id") or "").strip(), "문헌 근거가 있는 반응")

    return picked[:3], why


def load(path, default=None):
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_csv(path):
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _tri(v):
    return {True: "예", False: "아니오", None: "not_available"}[v]


# ---------------------------------------------------------------
# 1. 자료 점검
# ---------------------------------------------------------------
def audit(V, ROOT):
    spec = [
        (1, None, "docs/phase1_summary.md", None),
        (2, V + "/route_analysis/phase2_summary.json",
         "docs/phase2_summary.md", V + "/route_analysis/report_evidence.json"),
        (3, V + "/condition_prediction/phase3_summary.json",
         "docs/phase3_summary.md", None),
        (4, V + "/yield_prediction/phase4_summary.json",
         "docs/phase4_summary.md",
         V + "/yield_prediction/analysis/report_evidence.json"),
        (5, V + "/literature_validation/phase5_summary.json",
         "docs/phase5_summary.md",
         V + "/literature_validation/analysis/report_evidence.json"),
        (6, V + "/synthex_comparison/phase6_summary.json",
         "docs/phase6_summary.md", V + "/synthex_comparison/report_evidence.json"),
        (7, V + "/quantum_chemistry/phase7_summary.json",
         "docs/phase7_summary.md", V + "/quantum_chemistry/report_evidence.json"),
        (8, V + "/physicochemical_properties/phase8_summary.json",
         "docs/phase8_summary.md",
         V + "/physicochemical_properties/report_evidence.json"),
        (9, V + "/structure_visualization/phase9_summary.json",
         "docs/phase9_summary.md",
         V + "/structure_visualization/report_evidence.json"),
    ]
    out, problems = [], []
    for phase, summary, doc, ev in spec:
        rec = {"phase": phase}
        for key, path in (("summary_json", summary), ("summary_doc", doc),
                          ("report_evidence", ev)):
            if path is None:
                rec[key] = None
                continue
            full = path if os.path.isabs(path) else os.path.join(ROOT, path)
            if os.path.isfile(full):
                rec[key] = {"path": path, "sha256": sha256(full),
                            "bytes": os.path.getsize(full)}
            else:
                rec[key] = {"path": path, "status": "missing"}
                problems.append("Phase %d: %s 가 없다" % (phase, path))
        lim = os.path.join(ROOT, "docs", "phase%d_limitations.md" % phase)
        rec["limitations_doc"] = (
            {"path": "docs/phase%d_limitations.md" % phase, "sha256": sha256(lim)}
            if os.path.isfile(lim) else None)
        out.append(rec)
    return out, problems


# ---------------------------------------------------------------
# 2. 공통 식별자
# ---------------------------------------------------------------
def identifiers(V):
    ids, problems = {}, []

    routes = load(V + "/route_analysis/normalized_routes.json", {})
    route_list = routes.get("routes", routes if isinstance(routes, list) else [])
    ids["route_id"] = sorted({r.get("route_id") for r in route_list
                              if isinstance(r, dict) and r.get("route_id")})

    cond = read_csv(V + "/condition_prediction/analysis/"
                        "condition_prediction_status.csv")
    ids["reaction_id"] = sorted({r["reaction_id"] for r in cond
                                 if r.get("reaction_id")})

    qc = load(V + "/quantum_chemistry/molecule_registry.json", {})
    qc_mols = qc.get("molecules", qc if isinstance(qc, list) else [])
    ids["molecule_id"] = sorted({m.get("molecule_id") for m in qc_mols
                                 if isinstance(m, dict)})

    # 계산한 입체구조 전부와, 그중 대표로 고른 것을 따로 센다.
    ids["conformer_id"] = sorted({
        r["conformer_id"] for r in
        read_csv(V + "/quantum_chemistry/conformer_selection.csv")
        if r.get("conformer_id")})
    sel = load(V + "/quantum_chemistry/analysis/selected_conformers.json", {})
    picked = sel.get("selection", sel.get("selected", {}))
    if isinstance(picked, dict):
        picked = list(picked.values())
    ids["representative_conformer_id"] = sorted({
        c.get("representative_conformer") for c in picked
        if isinstance(c, dict) and c.get("representative_conformer")})

    prop = load(V + "/physicochemical_properties/property_registry.json", {})
    ids["property_prediction_id"] = sorted(
        "PROP-" + m["molecule_id"] for m in prop.get("molecules", []))

    vis = load(V + "/structure_visualization/visualization_manifest.json", {})
    ids["visualization_id"] = sorted(
        [v["visualization_id"] for v in vis.get("performed_by_agent", [])] +
        [v["visualization_id"] for v in vis.get("requires_user_action", [])] +
        [v["visualization_id"] for v in
         vis.get("user_captured_images", {}).get("items", [])])

    ids["literature_evidence_id"] = sorted({
        r["evidence_id"] for r in
        read_csv(V + "/literature_validation/evidence/literature_registry.csv")
        if r.get("evidence_id")})
    ids["literature_example_id"] = sorted({
        r["example_id"] for r in
        read_csv(V + "/literature_validation/analysis/"
                     "literature_match_summary.csv")
        if r.get("example_id")})

    known = set(ids["molecule_id"])
    for m in prop.get("molecules", []):
        if m["molecule_id"] not in known:
            problems.append("물성 분석 분자 %s 가 양자화학 등록부에 없다"
                            % m["molecule_id"])
    acc = read_csv(V + "/structure_visualization/reaction_site_accessibility.csv")
    for r in acc:
        if r["molecule_id"] not in known:
            problems.append("시각화 분자 %s 가 양자화학 등록부에 없다"
                            % r["molecule_id"])
    for rid in KEY_REACTIONS:
        if rid not in ids["reaction_id"]:
            problems.append("핵심 반응 %s 가 반응 목록에 없다" % rid)

    return ids, {k: len(v) for k, v in ids.items()}, problems


# ---------------------------------------------------------------
# 3. 핵심 반응 세 건
# ---------------------------------------------------------------
def _thermo(t):
    if not t:
        return {"status": "not_available"}
    return {
        "status": t.get("status"),
        "equation": t.get("equation"),
        "delta_h_kcal_mol": t.get("delta_h_kcal_mol"),
        "delta_h_kj_mol": t.get("delta_h_kj_mol"),
        "atom_balanced": t.get("atom_balanced"),
        "note": "형식 반응 엔탈피다. 활성화 에너지가 아니다.",
    }


def _conditions(rid, registry, cond_rows, cond_raw):
    """Phase 3 의 상태 기록과 Parrot 의 실제 출력을 함께 싣는다."""
    st = cond_rows.get(rid, {})
    smiles = (registry.get(rid) or {}).get("reaction_smiles")
    hit = cond_raw.get(smiles) if smiles else None
    cands = (hit or {}).get("candidates", [])
    cands = sorted(cands, key=lambda c: (c["score"] is None, -(c["score"] or 0)),
                   reverse=False)
    return {
        "model": "Parrot",
        "status": st.get("inference_status", "not_available"),
        "reused_from_earlier_run": st.get("reused") == "True",
        "condition_count_recorded": _int(st.get("condition_count")),
        "condition_count_in_raw_output": len(cands) if cands else 0,
        "raw_output_source_file": (hit or {}).get("source_file")
                                  or "not_available",
        "raw_output_found": bool(cands),
        "top_candidates": cands[:3],
        "slot_note": "Parrot 은 온도를 예측하지 않는다 "
                     "(설정의 use_temperature 가 false).",
        "note": "AI 가 제안한 조건이며 실험으로 확인한 조건이 아니다. "
                "빈 슬롯은 모델이 해당 성분을 제안하지 않았다는 뜻이고 "
                "0 이 아니다.",
    }


def key_reactions(V, ROOT):
    lit_match = load(V + "/literature_validation/analysis/"
                         "reaction_literature_match.json", {})
    lit_by_id = {r["reaction_id"]: r for r in lit_match.get("per_reaction", [])}

    thermo = load(V + "/quantum_chemistry/analysis/"
                      "reaction_thermochemistry.json", {})
    th = thermo.get("reactions", {})
    if isinstance(th, list):
        th = {r["reaction_id"]: r for r in th}

    charges = read_csv(V + "/quantum_chemistry/analysis/"
                           "reaction_site_charge_analysis.csv")
    cond_rows = {r["reaction_id"]: r for r in
                 read_csv(V + "/condition_prediction/analysis/"
                              "condition_prediction_status.csv")}
    yield_by_rx = {}
    for r in read_csv(V + "/yield_prediction/analysis/"
                          "applicability_assessment.csv"):
        yield_by_rx.setdefault(r.get("reaction_id"), []).append(r)

    sx = load(V + "/synthex_comparison/analysis/"
                  "strategy_to_reaction_mapping.json", {})
    sx_hits = {}
    for s in sx.get("strategies", []):
        for rid in (s.get("matched_aizynth_reaction_ids") or []):
            sx_hits.setdefault(rid, []).append({
                "strategy_index": s.get("strategy_index"),
                "strategy_text": s.get("strategy_text"),
                "matched": s.get("matched"),
                "used_in_route_count": s.get("used_in_route_count"),
            })

    cond_raw = parrot_conditions(V, ROOT)
    askcos_raw = askcos_conditions(V, ROOT)
    registry = reaction_registry(V)

    # 어떤 경로가 이 반응을 쓰는지 실제 경로 자료에서 찾는다.
    routes = load(V + "/route_analysis/normalized_routes.json", {})
    route_list = routes.get("routes", routes if isinstance(routes, list) else [])
    smiles_to_rid = {r.get("reaction_smiles"): rid
                     for rid, r in registry.items() if r.get("reaction_smiles")}
    routes_using = {}
    for rt in route_list:
        if not isinstance(rt, dict):
            continue
        for step in (rt.get("reactions") or rt.get("steps") or []):
            if not isinstance(step, dict):
                continue
            srid = step.get("reaction_id")
            if not srid:
                srid = smiles_to_rid.get(step.get("reaction_smiles"))
            if srid:
                routes_using.setdefault(srid, []).append(rt.get("route_id"))

    # 수율 모델의 실제 원시 출력 (조건 변형별)
    yield_raw = {}
    for row in read_csv(V + "/yield_prediction/analysis/"
                            "applicability_assessment.csv"):
        yield_raw.setdefault(row["reaction_id"], []).append({
            "condition_variant": row.get("condition_variant"),
            "model": row.get("model"),
            "raw_model_output": _float(row.get("raw_model_output")),
            "applicability_status": row.get("applicability_status"),
            "accepted_yield_percent": None,
            "reason": row.get("reason"),
        })

    prop = {m["molecule_id"]: m for m in
            load(V + "/physicochemical_properties/property_registry.json",
                 {}).get("molecules", [])}
    acc_by_rx = {}
    for r in read_csv(V + "/structure_visualization/"
                          "reaction_site_accessibility.csv"):
        acc_by_rx.setdefault(r["reaction_id"], []).append(r)

    out = []
    for rid in KEY_REACTIONS:
        lit = lit_by_id.get(rid, {})
        site_rows = [c for c in charges if c["reaction_id"] == rid]
        mols = sorted({c["molecule_id"] for c in site_rows})
        role_of = {}
        for c in site_rows:
            role_of.setdefault(c["molecule_id"], c["role"])
        yrows = yield_by_rx.get(rid, [])
        accepted = [r for r in yrows
                    if (r.get("accepted_yield_percent") or "").strip()]
        reg = registry.get(rid, {})
        used_by = sorted(set(routes_using.get(rid) or []))
        out.append({
            "reaction_id": rid,
            "route_id": lit.get("route_id") or (used_by[0] if used_by else None),
            "route_role": lit.get("route_role") or (
                "문헌 검증 대상 아님" if used_by else None),
            "routes_using_this_reaction": used_by,
            "routes_using_count": len(used_by),
            "reaction_class": reg.get("reaction_class")
                              or lit.get("reaction_class"),
            "reaction_smiles": reg.get("reaction_smiles")
                               or lit.get("reaction_smiles"),
            "molecules": mols,
            "condition_prediction": _conditions(rid, registry, cond_rows,
                                                cond_raw),
            # ASKCOS 는 Phase 1 에서 일부 반응만 추론했다. 여기 없는 반응은
            # '이 반응에 대해 실행하지 않음' 이며 '모델 미실행' 이 아니다.
            "askcos_condition": askcos_raw.get(
                canon_reaction(reg.get("reaction_smiles")
                               or lit.get("reaction_smiles"))),
            "yield_model": {
                "model": "ReactionT5v2-yield",
                "rows": len(yrows),
                "raw_output_available": bool(yrows),
                "raw_outputs": yield_raw.get(rid, []),
                "accepted_yield_percent": None,
                "accepted_count": len(accepted),
                "status": ("not_applicable" if yrows and not accepted
                           else ("not_available" if not yrows
                                 else "applicable")),
                "note": "원시 출력과 채택 수율은 다른 값이다. "
                        "채택된 수율은 없다. 원시 출력을 수율로 읽지 않는다.",
            },
            "literature": {
                "best_structural_match_level":
                    lit.get("best_structural_match_level"),
                "level_meaning": lit.get("level_meaning"),
                "level_a_count": lit.get("level_a_count"),
                "level_b_count": lit.get("level_b_count"),
                "independent_families_level_a":
                    lit.get("independent_families_level_a"),
                "experimental_literature_yield":
                    lit.get("experimental_literature_yield"),
                "experimental_evidence_status":
                    lit.get("experimental_evidence_status"),
                "note": "문헌 실험 수율은 AI 예측 수율과 다른 종류의 값이다. "
                        "이 과제에서 실험으로 재현하지 않았다.",
            },
            "synthex": {
                "strategies_matched": sx_hits.get(rid) or [],
                "status": "mapped" if sx_hits.get(rid) else "not_mapped",
            },
            "quantum_chemistry": {
                "thermochemistry": _thermo(th.get(rid)),
                "reaction_site_atoms": [dict(t) for t in dict.fromkeys(
                    tuple(sorted(d.items())) for d in [{
                    "molecule_id": c["molecule_id"],
                    "role": c["role"],
                    "mopac_index": _int(c["mopac_index"]),
                    "element": c["element"],
                    "charge_e": _float(c["charge_e"]),
                    "homo_contribution_pct": _float(c["homo_contribution_pct"]),
                    "lumo_contribution_pct": _float(c["lumo_contribution_pct"]),
                    "ambiguous_mapping": c["ambiguous_mapping"] == "True",
                    "conformer_id": c["conformer_id"],
                } for c in site_rows])],
                "note": "PM7 반준경험적 계산값이다. 활성화 에너지나 전이 상태를 "
                        "계산하지 않았다.",
            },
            "physicochemical_properties": [{
                "molecule_id": mid,
                "role": role_of.get(mid, "not_available"),
                "bp_estimated_c": prop[mid]["bp_estimated_c"],
                "mp_estimated_c": prop[mid]["mp_estimated_c"],
                "log_kow_estimated": prop[mid]["log_kow_estimated"],
                "exp_db_matched": prop[mid]["exp_db_matched"],
            } for mid in mols if mid in prop],
            "structure_visualization": [{
                "molecule_id": r["molecule_id"],
                "role": r["role"],
                "atom_order": _int(r["atom_order"]),
                "element": r["element_dsv"],
                "nearest_nonbonded_heavy_a":
                    _float(r["nearest_nonbonded_heavy_a"]),
                "nonbonded_heavy_within_4a":
                    _int(r["nonbonded_heavy_within_4.0a"]),
                "molecule_surface_area_a2":
                    _float(r["molecule_surface_area_dsv_a2"]),
            } for r in acc_by_rx.get(rid, [])],
        })
    return out


# ---------------------------------------------------------------
# 4. 모델 실행 현황
# ---------------------------------------------------------------
def target_name(V, ROOT=None):
    """대상 물질 이름을 입력 기록에서 읽는다. 코드에 적지 않는다.

    물질 폴더에 입력 기록이 없으면 Phase 1 폴더에서 찾는다. 분석 폴더와
    Phase 1 폴더를 나눠 쓰는 구조라 입력 기록은 Phase 1 쪽에만 있다.
    """
    places = [V]
    if ROOT:
        places.append(os.path.join(ROOT, *P1_REL.split("/")).replace("\\", "/"))
    for base in places:
        for rel in ("input.json", "summary.json"):
            d = load(base + "/" + rel, {})
            name = _name_from(d)
            if name:
                return name
    return "대상 물질"


def _name_from(d):
    for key in ("name_ko", "name", "target", "compound", "molecule"):
        if isinstance(d.get(key), str) and d[key].strip():
            return d[key].strip()
    tgt = d.get("target") if isinstance(d.get("target"), dict) else None
    if tgt and isinstance(tgt.get("name"), str):
        return tgt["name"].strip()
    return None




def model_manifest(V, ROOT_FOR_NAMES=None):
    # 대상 물질 이름은 입력 기록에서 읽는다. 코드에 적지 않는다.
    target_label = target_name(V, ROOT_FOR_NAMES)
    p2 = load(V + "/route_analysis/phase2_summary.json", {})
    p3 = load(V + "/condition_prediction/phase3_summary.json", {})
    p4 = load(V + "/yield_prediction/phase4_summary.json", {})
    p6 = load(V + "/synthex_comparison/phase6_summary.json", {})
    p7 = load(V + "/quantum_chemistry/phase7_summary.json", {})
    p8 = load(V + "/physicochemical_properties/phase8_summary.json", {})
    p9 = load(V + "/structure_visualization/phase9_summary.json", {})

    def m(**kw):
        kw.setdefault("execution_success", None)
        kw.setdefault("valid_results_obtained", None)
        kw.setdefault("experimentally_verified", False)
        return kw

    rc = p2.get("route_counts") or {}
    p8_ev = load(V + "/physicochemical_properties/report_evidence.json", {})
    models = [
        m(model="AiZynthFinder", purpose="역합성 경로 탐색", phase=2,
          official_source="https://github.com/MolecularAI/aizynthfinder",
          input_format="target SMILES",
          output_items=["경로", "반응", "점수"],
          execution_success=True, valid_results_obtained=True,
          targets=target_label,
          key_findings="고유 경로 %s개, 고유 반응 %s개, 전략군 %s개 "
                       "(탐색 중 생성 %s개)"
                       % (rc.get("unique_route_count"),
                          p2.get("unique_reaction_count"),
                          p2.get("strategy_cluster_count"),
                          rc.get("mcts_routes_explored")),
          limitations="예측 경로를 실험으로 확인하지 않았다.",
          evidence_files=[V_REL + "/route_analysis/"
                          "phase2_summary.json"]),
        m(model="SynthEx", purpose="역합성 전략 비교", phase=6,
          official_source="SynthEx (Gemini API 기반)",
          input_format="target SMILES", output_items=["전략", "경로"],
          execution_success=bool(p6.get("inference")),
          valid_results_obtained=bool(p6.get("strategy_comparison")),
          targets=target_label,
          key_findings="AiZynthFinder 와 전략·경로를 비교했다.",
          limitations="API 503 오류로 일부만 실행했다.",
          evidence_files=[V_REL + "/synthex_comparison/"
                          "phase6_summary.json"]),
        # ASKCOS 는 Phase 1 에서 실제로 돌아갔다. Docker 서비스가 살아 있었고
        # 공식 예제 요청이 후보 10개를 돌려줬으며, 대상 경로 2단계를 추론해
        # 실패가 0건이었다(results/vortioxetine/raw/askcos_status.json).
        # Phase 3 의 357개 반응 전체에 대해 다시 돌리지 않았을 뿐이다.
        # '모델 미실행' 과 '전체 반응 대상 추가 추론 미실행' 은 다르다.
        m(model="ASKCOS Context Recommender", purpose="반응 조건 참고",
          phase=1,
          official_source="https://gitlab.com/mlpds_mit/askcosv2/"
                          "context_recommender",
          input_format="reaction SMILES",
          output_items=["조건 후보", "온도(K)", "시약 역할", "점수"],
          execution_success=True, valid_results_obtained=True,
          targets="Phase 1 대상 경로 2단계 (실패 0건) + 공식 예제 1건",
          key_findings="v2 FP 모델로 조건 후보를 받았다. 공식 예제에서 "
                       "후보 10개를 얻었고 대상 2단계 모두 성공했다. "
                       "Phase 3 의 357개 반응 전체로는 확장하지 않았다.",
          limitations="온도는 켈빈이다. score 는 시약 점수의 곱이며 "
                      "수율이 아니다. amt 는 단위가 정의돼 있지 않아 "
                      "해석하지 않는다. 357개 반응 전체 조건은 Parrot 으로 "
                      "얻었고 ASKCOS 로 교차 검증하지 않았다.",
          evidence_files=[P1_REL + "/raw/askcos_status.json",
                          P1_REL + "/raw/askcos_raw.json"]),
        m(model="Parrot", purpose="반응 조건 예측", phase=3,
          official_source="Parrot 반응 조건 예측 모델",
          input_format="reaction SMILES",
          output_items=["촉매", "용매", "염기", "온도"],
          execution_success=True, valid_results_obtained=True,
          targets="고유 반응 전체",
          key_findings=json.dumps(p3.get("conditions", {}),
                                  ensure_ascii=False)[:200],
          limitations="AI 제안 조건이며 실험 조건이 아니다.",
          evidence_files=[V_REL + "/condition_prediction/"
                          "phase3_summary.json"]),
        m(model="Yield-BERT", purpose="수율 예측 후보", phase=4,
          official_source="rxn4chemistry/yield-bert",
          input_format="reaction SMILES", output_items=["수율"],
          execution_success=True, valid_results_obtained=False,
          targets="-",
          key_findings="설치와 실행은 됐으나 적용 범위 밖으로 판정됐다.",
          limitations="not_applicable",
          evidence_files=[V_REL + "/yield_prediction/"
                          "phase4_summary.json"]),
        m(model="DRFP", purpose="수율 예측 후보", phase=4,
          official_source="https://github.com/reymond-group/drfp",
          input_format="reaction SMILES", output_items=["지문", "수율"],
          execution_success=True, valid_results_obtained=False,
          targets="-",
          key_findings="설치와 실행은 됐으나 적용 범위 밖으로 판정됐다.",
          limitations="not_applicable",
          evidence_files=[V_REL + "/yield_prediction/"
                          "phase4_summary.json"]),
        m(model="ReactionT5v2-yield", purpose="수율 예측", phase=4,
          official_source="sagawa/ReactionT5v2-yield",
          input_format="reaction SMILES", output_items=["수율"],
          execution_success=True, valid_results_obtained=False,
          targets="대상 반응 %s행" % p4.get("prediction_rows"),
          key_findings="모델 호출 %s회, 채택된 수율 %s건"
                       % (p4.get("total_model_calls"),
                          p4.get("accepted_yield_count")),
          limitations="유효한 수율을 얻지 못했다. "
                      "accepted_yield_percent 는 전부 null 이다.",
          evidence_files=[V_REL + "/yield_prediction/"
                          "phase4_summary.json"]),
        m(model="MOPAC", purpose="반준경험적 양자화학", phase=7,
          official_source="https://github.com/openmopac/mopac",
          input_format="좌표 (XYZ/내부좌표)",
          output_items=["생성열", "HOMO", "LUMO", "쌍극자", "부분 전하"],
          execution_success=True, valid_results_obtained=True,
          targets="분자 13종, 입체구조 24개",
          key_findings="24/24 수렴, 판정 %s" % p7.get("verdict"),
          limitations="PM7 반준경험적이며 전이 상태를 다루지 않았다.",
          evidence_files=[V_REL + "/quantum_chemistry/"
                          "phase7_summary.json"]),
        m(model="EPI Suite", purpose="물리화학적 물성 추정", phase=8,
          official_source="https://www.epa.gov/tsca-screening-tools",
          input_format="SMILES 배치 파일",
          output_items=["BP", "MP", "증기압", "log Kow", "물 용해도"],
          execution_success=True, valid_results_obtained=True,
          targets="유기 분자 %s종"
                  % (p8.get("scope") or {}).get("molecules_analyzed"),
          key_findings="필수 모듈 포함 4개 모듈 성공, 근거 %d건"
                       % len(p8_ev.get("evidence", [])),
          limitations="추정값이며 측정값이 아니다. 녹는점 오차가 크다.",
          evidence_files=[V_REL + "/"
                          "physicochemical_properties/phase8_summary.json"]),
        m(model="Discovery Studio Visualizer",
          purpose="3D 구조와 입체 환경", phase=9,
          official_source="https://discover.3ds.com/"
                          "discovery-studio-visualizer-download",
          input_format="SDF / MOL",
          output_items=["좌표", "결합 길이", "원자 사이 거리", "분자 표면적"],
          execution_success=True, valid_results_obtained=True,
          targets="분자 %s종" % len((p9.get("scope") or {}).get("molecules", [])),
          key_findings="구조 검증 %s/%s 통과"
                       % ((p9.get("structure_validation") or {}).get("passed"),
                          (p9.get("structure_validation") or {}).get("total")),
          limitations="보고서용 3D 화면 이미지는 사용자 조작 항목으로 남았다.",
          evidence_files=[V_REL + "/structure_visualization/"
                          "phase9_summary.json"]),
    ]
    return {
        "column_meanings": {
            "execution_success": "프로그램이 실제로 돌아갔는가",
            "valid_results_obtained": "쓸 수 있는 결과를 얻었는가",
            "experimentally_verified":
                "실험으로 확인했는가 (이 과제에서는 전부 false)",
        },
        "note": "실행 성공, 유효 결과 확보, 실험 검증은 서로 다른 것이다. "
                "셋을 하나로 합쳐 쓰지 않는다.",
        "models": models,
    }


# ---------------------------------------------------------------
# 5. 근거 통합
# ---------------------------------------------------------------
def integrate_evidence(V, reactions):
    items, problems, n = [], [], [0]

    def add(phase, etype, src_id, value, **kw):
        n[0] += 1
        rec = {
            "evidence_id": "INT-%04d" % n[0],
            "source_phase": phase,
            "source_evidence_id": src_id,
            "evidence_type": etype,
            "value": value,
            "unit": kw.get("unit"),
            "molecule_id": kw.get("molecule_id"),
            "reaction_id": kw.get("reaction_id"),
            "route_id": kw.get("route_id"),
            "actual_tool": kw.get("actual_tool"),
            "method": kw.get("method"),
            "source_file": kw.get("source_file"),
            "source_locator": kw.get("source_locator"),
            "source_url": kw.get("source_url"),
            "validation_status": kw.get("validation_status"),
            "interpretation_limits": [x for x in
                                      (kw.get("interpretation_limits") or []) if x],
        }
        if kw.get("subtype"):
            rec["subtype"] = kw["subtype"]
        if etype not in EVIDENCE_TYPES:
            problems.append("알 수 없는 근거 종류: %s" % etype)
        items.append(rec)

    src = V + "/route_analysis/report_evidence.json"
    for e in ev_list(src):
        ct = e.get("claim_type")
        add(2, PHASE2_TYPE_MAP.get(ct, "ai_retrosynthesis_prediction"),
            e.get("evidence_id"), e.get("verified_value"),
            unit=e.get("unit"), route_id=e.get("route_id"),
            reaction_id=e.get("reaction_id"),
            actual_tool="AiZynthFinder", method=ct,
            source_file=e.get("source_file"), source_locator=e.get("source_field"),
            validation_status=e.get("verification_status"),
            interpretation_limits=[
                "AI 가 예측한 역합성 결과다. 실험으로 확인하지 않았다.",
                e.get("note")])

    # Phase 3 — 조건 예측. 별도 근거 파일이 없어 실제 출력에서 직접 만든다.
    p3 = load(V + "/condition_prediction/phase3_summary.json", {})
    p3c = p3.get("conditions") or {}
    p3src = (V_REL + "/condition_prediction/"
             "phase3_summary.json")
    for field, label, unit in (
            ("total_condition_candidates", "조건 후보 총수", "건"),
            ("distinct_combinations", "서로 다른 조건 조합 수", "건"),
            ("reaction_type_count", "조건을 예측한 반응 유형 수", "종")):
        if p3c.get(field) is not None:
            add(3, "ai_condition_prediction", "P3-%s" % field, p3c[field],
                unit=unit, actual_tool="Parrot", method=label,
                source_file=p3src, source_locator="conditions.%s" % field,
                validation_status="model_output",
                interpretation_limits=[
                    "AI 가 제안한 조건이며 실험으로 확인한 조건이 아니다.",
                    "조건 후보 수는 반응 수가 아니다."])
    pl = p3.get("plausibility") or {}
    for key, val in (pl.get("verdict_counts") or {}).items():
        add(3, "ai_condition_prediction", "P3-plausibility-%s" % key, val,
            unit="건", actual_tool="Parrot 출력 + 규칙 기반 검토",
            method="화학적 타당성 검토 결과 (%s)" % key, source_file=p3src,
            source_locator="plausibility.verdict_counts.%s" % key,
            validation_status="rule_based_review",
            interpretation_limits=[
                "규칙 기반 검토이며 실험 검증이 아니다.",
                "not_contradicted 는 '맞다'가 아니라 '모순이 발견되지 "
                "않았다'는 뜻이다.",
                "문헌으로 확인된 조건은 0건이다."])
    for r in reactions:
        cp = r["condition_prediction"]
        if not cp["top_candidates"]:
            add(3, "ai_condition_prediction", "P3-%s-top1" % r["reaction_id"],
                cp["status"], actual_tool="Parrot",
                method="조건 예측 상태 (원시 출력 미확인)",
                reaction_id=r["reaction_id"], route_id=r["route_id"],
                source_file=p3src, source_locator="condition_prediction_status",
                validation_status="status_only",
                interpretation_limits=["원시 출력을 찾지 못했다. "
                                       "조건 값을 보고서에 쓰지 않는다."])
            continue
        c = cp["top_candidates"][0]
        add(3, "ai_condition_prediction", "P3-%s-top1" % r["reaction_id"],
            {k: c[k] for k in ("catalyst1", "solvent1", "solvent2",
                               "reagent1", "reagent2")},
            unit=None, reaction_id=r["reaction_id"], route_id=r["route_id"],
            actual_tool="Parrot", method="1위 조건 조합 (score %s)" % c["score"],
            source_file=cp["raw_output_source_file"],
            source_locator="rxn_smiles=%s, top-k=%s"
                           % (r["reaction_smiles"], c["rank"]),
            validation_status="model_output",
            interpretation_limits=[
                "AI 가 제안한 조건이며 실험으로 확인한 조건이 아니다.",
                "빈 슬롯은 모델이 그 성분을 제안하지 않았다는 뜻이다.",
                cp["slot_note"]])

    src = V + "/yield_prediction/analysis/report_evidence.json"
    for e in ev_list(src):
        add(4, "raw_ai_yield_output", e.get("key"), e.get("numbers"),
            actual_tool="ReactionT5v2-yield", method=e.get("claim"),
            source_file=src, source_locator=str(e.get("data_sources"))[:300],
            validation_status="raw_output_only",
            interpretation_limits=[
                "모델의 원시 출력이다. 검증된 수율 예측값이 아니다.",
                "채택된 수율(accepted_yield_percent)은 없다.",
                ("이렇게 읽으면 틀린다: %s" % e["incorrect_reading"])
                if e.get("incorrect_reading") else None])

    src = V + "/literature_validation/analysis/report_evidence.json"
    for e in ev_list(src):
        ct = e.get("claim_type")
        add(5, PHASE5_TYPE_MAP.get(ct, "qualitative_interpretation"),
            e.get("evidence_id"), e.get("verified_value"), unit=e.get("unit"),
            actual_tool="문헌 조사", method=ct, source_file=src,
            source_locator=e.get("source_locator"), source_url=e.get("source_url"),
            validation_status=e.get("verification_status"),
            subtype=("experimental_yield" if ct == "문헌 실험 수율" else None),
            interpretation_limits=as_list(e.get("interpretation_limits")) +
            ["이 과제에서 실험으로 재현하지 않았다."])

    src = V + "/synthex_comparison/report_evidence.json"
    for e in ev_list(src):
        add(6, "ai_retrosynthesis_prediction", e.get("id"), e.get("numbers"),
            actual_tool="SynthEx / AiZynthFinder", method=e.get("claim"),
            source_file=src, source_locator=str(e.get("source"))[:300],
            validation_status="model_output",
            interpretation_limits=["모델끼리의 비교이며 실험 검증이 아니다.",
                                   e.get("caveat")])

    src = V + "/quantum_chemistry/report_evidence.json"
    for e in ev_list(src):
        add(7, "semiempirical_quantum_chemistry_calculation",
            e.get("evidence_id"), e.get("verified_value"), unit=e.get("unit"),
            molecule_id=e.get("molecule_id"), reaction_id=e.get("reaction_id"),
            actual_tool="MOPAC %s" % (e.get("mopac_version") or ""),
            method=e.get("method") or e.get("claim_type"),
            source_file=e.get("source_file"), source_locator=e.get("source_locator"),
            validation_status=e.get("convergence_status"),
            interpretation_limits=as_list(e.get("interpretation_limits")) +
            ["반준경험적 계산값이다. 활성화 에너지가 아니다."])

    src = V + "/physicochemical_properties/report_evidence.json"
    for e in ev_list(src):
        is_est = e["evidence_type"] == "estimated_physicochemical_property"
        add(8, "estimated_physicochemical_property" if is_est
            else "literature_reported_experimental_result",
            e.get("evidence_id"), e.get("value"), unit=e.get("unit"),
            molecule_id=e.get("molecule_id"), reaction_id=e.get("reaction_id"),
            actual_tool=e.get("actual_tool"), method=e.get("method"),
            source_file=e.get("source_file"), source_locator=e.get("source_locator"),
            validation_status=e.get("validation_status"),
            subtype=None if is_est else "experimental_property",
            interpretation_limits=as_list(e.get("interpretation_limits")))

    src = V + "/structure_visualization/report_evidence.json"
    for e in ev_list(src):
        add(9, e["evidence_type"], e.get("evidence_id"), e.get("value"),
            unit=e.get("unit"), molecule_id=e.get("molecule_id"),
            reaction_id=e.get("reaction_id"), route_id=e.get("route_id"),
            actual_tool=e.get("actual_tool"), method=e.get("method"),
            source_file=e.get("source_file"), source_locator=e.get("source_locator"),
            source_url=e.get("source_url"),
            validation_status=e.get("validation_status"),
            interpretation_limits=as_list(e.get("interpretation_limits")))

    # 사용자가 Discovery Studio 화면을 직접 캡처한 이미지.
    # SaveImage 출력이 아니므로 어떻게 얻었는지를 함께 적는다.
    vis = load(V + "/structure_visualization/visualization_manifest.json", {})
    cap = vis.get("user_captured_images", {})
    for it in cap.get("items", []):
        add(9, "structural_visualization",
            it["visualization_id"],
            "%dx%d px" % (it["width_px"], it["height_px"]),
            molecule_id=it.get("molecule_id"),
            reaction_id=(it.get("related_reactions") or [None])[0],
            actual_tool=it.get("actual_tool"),
            method=it.get("capture_method"),
            source_file=it.get("file"),
            source_locator="sha256:" + it.get("sha256", "")[:16],
            validation_status="obtained",
            interpretation_limits=[
                "구조를 보여 줄 뿐이며 반응성이나 수율의 근거가 아니다.",
                "좌표는 Phase 7 MOPAC PM7 결과이며 Discovery Studio 가 "
                "다시 최적화한 것이 아니다.",
                "SaveImage 출력이 아니라 화면 캡처다.",
                "원자 이름표는 붙이지 않았다.",
            ])

    counts = {t: sum(1 for i in items if i["evidence_type"] == t)
              for t in EVIDENCE_TYPES}
    return items, counts, problems


def canon_reaction(rxn):
    """반응 SMILES 를 정규화해 서로 다른 출처의 같은 반응을 잇는다.

    성분 순서와 원자 순서가 출처마다 다르므로 문자열 비교로는 이어지지 않는다.
    """
    if not rxn or ">>" not in rxn:
        return None
    try:
        from rdkit import Chem
        from rdkit import RDLogger
        RDLogger.DisableLog("rdApp.*")
    except ImportError:
        return None

    def side(text):
        out = []
        for part in text.split("."):
            if not part:
                continue
            mol = Chem.MolFromSmiles(part)
            if mol is None:
                return None
            out.append(Chem.MolToSmiles(mol))
        return ".".join(sorted(out))

    left, right = rxn.split(">>", 1)
    a, b = side(left), side(right)
    return None if a is None or b is None else a + ">>" + b


def askcos_conditions(V, ROOT):
    """ASKCOS 가 실제로 내놓은 조건을 반응 SMILES 로 찾아 둔다.

    Phase 1 에서 Docker 로 띄운 context_recommender v2 FP 를 실제 호출한
    결과다. Phase 3 의 357개 반응 전체로 확장하지는 않았으므로, 여기 없는
    반응은 '이 반응에 대해 실행하지 않음' 이지 '모델 미실행' 이 아니다.
    """
    path = os.path.join(ROOT, *(P1_REL.split("/") + ["raw",
                        "askcos_raw.json"])).replace("\\", "/")
    table = {}
    for st in load(path, []) or []:
        key = canon_reaction(st.get("request", {}).get("smiles"))
        if not key:
            continue
        resp = st.get("response")
        cands = resp if isinstance(resp, list) else []
        table[key] = {
            "status": st.get("status"),
            "askcos_internal_id": st.get("unique_reaction_id"),
            "candidate_count": len(cands),
            "top": cands[0] if cands else None,
            "source_file": P1_REL + "/raw/askcos_raw.json",
        }
    return table


def _askcos_cell(ac):
    """표 한 칸에 ASKCOS 1위 조건을 적는다.

    온도는 켈빈으로 오므로 섭씨를 함께 적는다. score 는 시약 점수의 곱이며
    수율이 아니다. amt 는 단위가 정의돼 있지 않아 적지 않는다.
    """
    if not ac:
        return ("not_run_for_this_reaction "
                "(모델 자체는 Phase 1 에서 실행 성공)")
    t = ac.get("top")
    if not t:
        return "%s, 후보 0개" % ac["status"]
    agents = [a.get("smi_or_name") for a in t.get("agents", [])
              if a.get("smi_or_name")]
    # 역할이 REACTANT 인 것은 반응물이므로 조건 성분에서 뺀다
    reactants = {a.get("smi_or_name") for a in t.get("agents", [])
                 if a.get("role") == "REACTANT"}
    cond = [a for a in agents if a not in reactants]
    k = t.get("temperature")
    temp = ("%.1f K (%.1f °C)" % (k, k - 273.15)) if k is not None else "온도 없음"
    return ("%s, 후보 %d개, 1위: %s, %s (score %.4f, 수율 아님)"
            % (ac["status"], ac["candidate_count"],
               ", ".join(cond) or "성분 없음", temp, t.get("score", 0.0)))


def parrot_conditions(V, ROOT):
    """Parrot 이 실제로 내놓은 조건 후보를 반응 SMILES 로 찾아 둔다.

    Phase 3 전체 추론 결과와, Phase 3 가 재사용한 Phase 1 결과 둘 다 본다.
    원시 CSV 는 한 반응의 첫 줄에만 SMILES 를 적고 2위 이하는 비워 둔다.
    """
    import glob
    table = {}
    sources = (
        sorted(glob.glob(V + "/condition_prediction/raw/"
                             "parrot_full_chunk_*.csv")),
        sorted(glob.glob(V + "/condition_prediction/raw/"
                             "parrot_pilot_chunk_*.csv")),
        [os.path.join(ROOT, *(P1_REL.split("/")
                                + ["raw", "parrot_raw.csv"]))
         .replace("\\", "/")],
    )
    for group in sources:
        for path in group:
            if not os.path.isfile(path):
                continue
            rel = os.path.relpath(path, ROOT).replace("\\", "/")
            cur = None
            for row in read_csv(path):
                if row.get("rxn_smiles"):
                    cur = row["rxn_smiles"]
                if not cur:
                    continue
                table.setdefault(cur, {"source_file": rel, "candidates": []})
                if table[cur]["source_file"] != rel:
                    continue
                table[cur]["candidates"].append({
                    "rank": row.get("top-k"),
                    "catalyst1": row.get("catalyst1") or None,
                    "solvent1": row.get("solvent1") or None,
                    "solvent2": row.get("solvent2") or None,
                    "reagent1": row.get("reagent1") or None,
                    "reagent2": row.get("reagent2") or None,
                    "score": _float(row.get("scores")),
                })
    return table


def reaction_registry(V):
    d = load(V + "/route_analysis/reaction_registry.json", {})
    rs = d.get("reactions", d if isinstance(d, list) else [])
    if isinstance(rs, dict):
        rs = list(rs.values())
    return {r["reaction_id"]: r for r in rs if isinstance(r, dict)}


def as_list(v):
    """해석 한계 항목이 단계마다 문자열이거나 목록이다. 목록으로 맞춘다."""
    if v is None:
        return []
    if isinstance(v, str):
        return [v]
    if isinstance(v, (list, tuple)):
        return [x for x in v if x]
    return [str(v)]


def ev_list(path):
    """단계마다 근거 파일의 겉모양이 다르다. 목록만 꺼낸다."""
    d = load(path)
    if d is None:
        return []
    if isinstance(d, list):
        return [x for x in d if isinstance(x, dict)]
    for key in ("evidence", "evidence_items", "items"):
        v = d.get(key)
        if isinstance(v, list):
            return [x for x in v if isinstance(x, dict)]
    return []


def _lit_yield_cell(lit):
    """문헌 실험 수율은 값만 쓰면 오해를 부른다. 형태와 기준을 함께 적는다."""
    v = lit.get("experimental_literature_yield")
    if v is None:
        return "not_available"
    if isinstance(v, (int, float)):
        return "%s%% (문헌 실험값)" % v
    if isinstance(v, dict):
        v = [v]
    parts = []
    for e in v:
        if not isinstance(e, dict):
            parts.append(str(e))
            continue
        parts.append("%s%% (%s, 분리 형태 %s, 기준 %s, %s)" % (
            e.get("value_percent"), e.get("yield_definition") or "정의 미상",
            e.get("isolated_form") or "미상", e.get("yield_basis") or "미상",
            e.get("patent") or e.get("doi") or "출처 미상"))
    return "; ".join(parts)


def _yield_cell(ym):
    """AI 수율은 원시 출력과 채택 여부를 한 칸 안에서 갈라 적는다."""
    if not ym["raw_outputs"]:
        return "not_available"
    vals = ["%s=%s" % (o["condition_variant"], o["raw_model_output"])
            for o in ym["raw_outputs"] if o["raw_model_output"] is not None]
    status = sorted({o["applicability_status"] for o in ym["raw_outputs"]})
    return "원시 출력 %s / 적용 범위 판정 %s" % ("; ".join(vals), ", ".join(status))


def _synthex_cell(sx, which):
    if not sx["strategies_matched"]:
        return "not_mapped"
    if which == "strategy":
        return "; ".join("전략 %s: %s" % (m["strategy_index"],
                                        (m["strategy_text"] or "")[:90])
                         for m in sx["strategies_matched"])
    return "; ".join("AiZynthFinder 경로 %s개에서 사용"
                     % m["used_in_route_count"]
                     for m in sx["strategies_matched"])


def _prop_cell(props, role):
    sel = [p for p in props if p["role"] == role]
    if not sel:
        return "not_available"
    return "; ".join("%s BP %.1f / MP %.1f C" % (p["molecule_id"],
                                                 p["bp_estimated_c"],
                                                 p["mp_estimated_c"])
                     for p in sel)


def _cond_cell(cp):
    """표 한 칸에 Parrot 의 1위 조건을 적는다. 없으면 상태값을 적는다."""
    if not cp["top_candidates"]:
        return "%s (원시 출력 미확인)" % cp["status"]
    c = cp["top_candidates"][0]
    parts = []
    for label, key in (("촉매", "catalyst1"), ("용매", "solvent1"),
                       ("용매2", "solvent2"), ("시약", "reagent1"),
                       ("시약2", "reagent2")):
        if c.get(key):
            parts.append("%s %s" % (label, c[key]))
    body = ", ".join(parts) if parts else "모델이 성분을 제안하지 않음"
    return "%s, 후보 %d개, 1위: %s (score %s)" % (
        cp["status"], cp["condition_count_in_raw_output"], body, c["score"])


def phase_verdicts(V, ROOT):
    """단계별 판정을 요약 파일과 요약 문서에서 읽는다. 없으면 없다고 적는다."""
    import re
    srcs = {
        1: (None, "docs/phase1_summary.md"),
        2: (V + "/route_analysis/phase2_summary.json", "docs/phase2_summary.md"),
        3: (V + "/condition_prediction/phase3_summary.json",
            "docs/phase3_summary.md"),
        4: (V + "/yield_prediction/phase4_summary.json", "docs/phase4_summary.md"),
        5: (V + "/literature_validation/phase5_summary.json",
            "docs/phase5_summary.md"),
        6: (V + "/synthex_comparison/phase6_summary.json",
            "docs/phase6_summary.md"),
        7: (V + "/quantum_chemistry/phase7_summary.json",
            "docs/phase7_summary.md"),
        8: (V + "/physicochemical_properties/phase8_summary.json",
            "docs/phase8_summary.md"),
        9: (V + "/structure_visualization/phase9_summary.json",
            "docs/phase9_summary.md"),
    }
    out = {}
    for ph, (js, doc) in sorted(srcs.items()):
        tech = goal = None
        origin = None
        d = load(js, {}) if js else {}
        v = d.get("verdict")
        if isinstance(v, str):
            # 요약 파일이 기술 구현을 따로 적어 두었으면 그것을 쓴다.
            tech = d.get("technical_implementation") or v
            goal = v
            origin = "%s · verdict%s" % (
                os.path.basename(js),
                " + technical_implementation"
                if d.get("technical_implementation") else "")
        elif isinstance(v, dict):
            tech = v.get("technical_implementation") or v.get("overall")
            goal = v.get("objective_achievement") or v.get("overall")
            origin = "%s · verdict" % os.path.basename(js)
        if tech is None and d.get("technical_implementation"):
            tech = d["technical_implementation"]
            goal = d.get("verdict") or tech
            origin = "%s · technical_implementation" % os.path.basename(js)
        if tech is None:
            full = os.path.join(ROOT, doc)
            if os.path.isfile(full):
                head = io.open(full, encoding="utf-8").read()[:4000]
                hits = re.findall(r"\*\*(CONDITIONAL GO|GO|NO-GO)\*\*", head)
                if hits:
                    tech = hits[0]
                    goal = hits[-1]
                    origin = "%s · 본문 표기" % doc
        out[str(ph)] = {
            "technical_implementation": tech or "not_recorded",
            "objective_achievement": goal or "not_recorded",
            "verdict_source": origin or "판정이 문서에 명시돼 있지 않다",
            "note": ("작업은 끝났으나 GO/CONDITIONAL GO 판정을 문서에 "
                     "따로 적지 않은 단계다. 없는 판정을 지어내지 않는다.")
                    if tech is None else None,
        }
    return out


def write_csv(path, rows, cols):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


V_REL = "results/vortioxetine_full"  # --results-dir 로 덮어쓴다
# Phase 1(모델 검증) 결과 폴더. ASKCOS 원시 출력과 Parrot 재사용
# 조건이 여기 있다. 기본은 물질 폴더에서 "_full" 을 뗀 이름이다.
P1_REL = "results/vortioxetine"  # --phase1-dir 로 덮어쓴다


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out-dir", required=True)
    # 어느 물질의 결과를 통합할지. 기본값은 이 저장소가 분석한 물질이며,
    # 다른 물질을 분석할 때는 그 물질의 폴더를 준다. 한 물질의 결과를
    # 다른 물질의 결과로 쓰지 않기 위해서다.
    ap.add_argument("--results-dir", default="results/vortioxetine_full",
                    help="물질 결과 폴더 (저장소 기준 상대 경로)")
    ap.add_argument("--key-reactions", default=None,
                    help="비교할 핵심 반응 ID 를 쉼표로. "
                         "주지 않으면 자료에서 고른다")
    ap.add_argument("--phase1-dir", default=None,
                    help="Phase 1 결과 폴더. 기본은 물질 폴더에서 "
                         "'_full' 을 뗀 이름")
    args = ap.parse_args()
    ROOT = args.root
    global V_REL, P1_REL
    V_REL = args.results_dir.replace("\\", "/").rstrip("/")
    P1_REL = (args.phase1_dir.replace("\\", "/").rstrip("/")
              if args.phase1_dir
              else (V_REL[:-5] if V_REL.endswith("_full") else V_REL))
    V = os.path.join(ROOT, *V_REL.split("/")).replace("\\", "/")
    global KEY_REACTIONS
    explicit = ([r.strip() for r in args.key_reactions.split(",") if r.strip()]
                if args.key_reactions else None)
    KEY_REACTIONS, key_reason = pick_key_reactions(V, explicit)
    if explicit:
        key_reason = {r: "사용자가 지정" for r in KEY_REACTIONS}
    key_selection = {
        "reactions": list(KEY_REACTIONS),
        # 고른 반응의 사유만 남긴다. 후보 전체를 남기면
        # 어느 것이 선정됐는지 헷갈린다.
        "reason_by_reaction": {r: key_reason.get(r, "사유 미기재")
                               for r in KEY_REACTIONS},
        "candidates_considered": sorted(key_reason),
        "how": ("사용자가 --key-reactions 로 지정" if explicit else
                "자료에서 골랐다: 대표 경로가 쓰는 반응, 다른 모델과 공통인 "
                "반응, 문헌 근거가 있는 반응 순"),
        "note": "경로 순위를 다시 매기지 않았다. 경로 분석이 기록한 "
                "대표 경로를 그대로 쓴다.",
    }
    out = args.out_dir
    os.makedirs(out, exist_ok=True)

    problems = []
    audit_rows, p = audit(V, ROOT)
    problems += p
    verdicts = phase_verdicts(V, ROOT)
    ids, id_counts, p = identifiers(V)
    problems += p
    reactions = key_reactions(V, ROOT)
    models = model_manifest(V, ROOT)
    evidence, ev_counts, p = integrate_evidence(V, reactions)
    problems += p

    results = {
        "phase": 10,
        "purpose": "Phase 1~9 의 실제 결과를 하나의 구조로 묶는다. "
                   "새 모델을 돌리거나 새 결과를 만들지 않았다.",
        "phase_verdicts": verdicts,
        "key_reaction_selection": key_selection,
        "data_audit": audit_rows,
        "identifiers": {"counts": id_counts, "values": ids},
        "key_reactions": reactions,
        "model_execution": models,
        "rules": [
            "없는 값은 null 또는 상태값으로 둔다. 0 으로 채우지 않는다.",
            "다른 반응의 값을 가져와 빈칸을 채우지 않는다.",
            "문서의 숫자와 원본이 다르면 원본을 따른다.",
            "Phase 2 의 경로 순위를 바꾸지 않았다.",
            "MOPAC 이나 물성 결과를 기존 순위에 새 점수로 더하지 않았다.",
            "accepted_yield_percent 는 null 로 둔다.",
        ],
    }
    with open(os.path.join(out, "integrated_results.json"), "w",
              encoding="utf-8") as fh:
        json.dump(results, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(out, "model_execution_manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump(models, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(out, "integrated_evidence.json"), "w",
              encoding="utf-8") as fh:
        json.dump({"types": EVIDENCE_TYPES, "counts": ev_counts,
                   "total": len(evidence),
                   "separation_rule": "AI 예측 수율과 문헌 실험 수율을 "
                                      "하나의 수치 종류로 합치지 않는다.",
                   "evidence": evidence}, fh, ensure_ascii=False, indent=1)

    rows29 = []
    for r in reactions:
        qc = r["quantum_chemistry"]
        th = qc["thermochemistry"]
        sv = r["structure_visualization"]
        props = r["physicochemical_properties"]
        lit = r["literature"]
        rows29.append({
            "반응 ID": r["reaction_id"],
            "합성 전략": r["reaction_class"] or "not_available",
            "AiZynthFinder 경로": "%s (이 반응을 쓰는 경로 %d개)" % (
                r["route_id"] or "not_available",
                r["routes_using_count"]),
            "대표 경로 여부": r["route_role"] or "not_available",
            "ASKCOS 조건": _askcos_cell(r.get("askcos_condition")),
            "Parrot 조건": _cond_cell(r["condition_prediction"]),
            "AI 수율 원시 출력": _yield_cell(r["yield_model"]),
            "채택 AI 수율": "null (채택된 수율 없음)",
            "문헌 일치 수준": lit["best_structural_match_level"] or "not_available",
            "문헌 실험 수율": _lit_yield_cell(lit),
            "SynthEx 전략": _synthex_cell(r["synthex"], "strategy"),
            "SynthEx 실제 경로": _synthex_cell(r["synthex"], "route"),
            "형식 반응 엔탈피": (("%.3f kcal/mol" % th["delta_h_kcal_mol"])
                           if th.get("delta_h_kcal_mol") is not None
                           else "not_available"),
            "주요 원자 전하": "; ".join(
                "%s %s%s %+.3f e" % (a["molecule_id"], a["element"],
                                     a["mopac_index"], a["charge_e"])
                for a in qc["reaction_site_atoms"]
                if a["role"] == "reactant") or "not_available",
            "BP/MP (반응물)": _prop_cell(props, "reactant"),
            "BP/MP (생성물)": _prop_cell(props, "product"),
            "3D 접근성 (반응물)": "; ".join(
                "%s %s%s 4A내 %d개" % (s["molecule_id"], s["element"],
                                     s["atom_order"],
                                     s["nonbonded_heavy_within_4a"])
                for s in sv if s["role"] == "reactant") or "not_available",
            "주요 한계": "실험으로 확인하지 않았다. 채택된 AI 수율이 없다.",
        })
    write_csv(os.path.join(out, "key_reaction_comparison.csv"), rows29,
              list(rows29[0]) if rows29 else [])

    rows30 = [{
        "모델": m["model"], "역할": m["purpose"], "단계": m["phase"],
        "공식 출처": m["official_source"], "입력 형식": m["input_format"],
        "출력 항목": ", ".join(m["output_items"]),
        "실행 성공": _tri(m["execution_success"]),
        "유효 결과 확보": _tri(m["valid_results_obtained"]),
        "실험 검증": "아니오",
        "대상": m["targets"], "주요 결과": m["key_findings"],
        "한계": m["limitations"], "근거 파일": "; ".join(m["evidence_files"]),
    } for m in models["models"]]
    write_csv(os.path.join(out, "cross_model_comparison.csv"), rows30,
              list(rows30[0]))

    qc_props = {r["molecule_id"]: r for r in
                read_csv(V + "/quantum_chemistry/analysis/quantum_properties.csv")}
    prop = {m["molecule_id"]: m for m in
            load(V + "/physicochemical_properties/property_registry.json",
                 {}).get("molecules", [])}
    surf = {}
    for r in read_csv(V + "/structure_visualization/"
                          "reaction_site_accessibility.csv"):
        surf[r["molecule_id"]] = _float(r["molecule_surface_area_dsv_a2"])
    reg = load(V + "/quantum_chemistry/molecule_registry.json", {})
    rows31 = []
    for mol in reg.get("molecules", []):
        mid = mol["molecule_id"]
        q = qc_props.get(mid, {})
        p = prop.get(mid)
        rows31.append({
            "분자 ID": mid, "이름": mol.get("name"),
            "SMILES": mol.get("canonical_smiles"),
            "HOMO (eV)": q.get("homo_ev") or "not_available",
            "LUMO (eV)": q.get("lumo_ev") or "not_available",
            "Gap (eV)": q.get("homo_lumo_gap_ev") or "not_available",
            "쌍극자 (D)": q.get("dipole_total_debye") or "not_available",
            "BP 추정 (C)": (p["bp_estimated_c"] if p else "not_run"),
            "MP 추정 (C)": (p["mp_estimated_c"] if p else "not_run"),
            "log Kow 추정": (p["log_kow_estimated"] if p else "not_run"),
            "EPI 내장 실험값 일치": (("있음" if p["exp_db_matched"] else "없음")
                               if p else "not_run"),
            "DSV 분자 표면적 (A^2)": surf.get(mid, "not_run"),
        })
    write_csv(os.path.join(out, "molecule_properties_comparison.csv"), rows31,
              list(rows31[0]) if rows31 else [])

    summary = {
        "phase": 10,
        "data_audit": {"phases_checked": len(audit_rows), "problems": problems},
        "phase_verdicts": verdicts,
        "identifiers": id_counts,
        "key_reactions": [r["reaction_id"] for r in reactions],
        "models": {
            "total": len(models["models"]),
            "execution_success": sum(1 for m in models["models"]
                                     if m["execution_success"] is True),
            "valid_results": sum(1 for m in models["models"]
                                 if m["valid_results_obtained"] is True),
            "experimentally_verified": 0,
        },
        "evidence": {"total": len(evidence), "by_type": ev_counts},
        "preserved": {
            "route_ranking_unchanged": True,
            "yield_verdict_unchanged": True,
            "literature_levels_unchanged": True,
            "accepted_yield_percent": None,
            "note": "Phase 2 순위, Phase 4 수율 판정, Phase 5 문헌 등급을 "
                    "바꾸지 않았다.",
        },
        "tables": ["key_reaction_comparison.csv", "cross_model_comparison.csv",
                   "molecule_properties_comparison.csv"],
    }
    with open(os.path.join(out, "integrated_summary.json"), "w",
              encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)

    print("자료 점검: %d단계, 문제 %d건" % (len(audit_rows), len(problems)))
    for ph, v in sorted(verdicts.items(), key=lambda kv: int(kv[0])):
        print("  Phase %s  기술 %-16s 목표 %-16s (%s)"
              % (ph, v["technical_implementation"],
                 v["objective_achievement"], v["verdict_source"]))
    for pr in problems:
        print("  - %s" % pr)
    print("식별자: %s" % ", ".join("%s %d" % (k, v) for k, v in id_counts.items()))
    print("모델 %d종 (실행 성공 %d, 유효 결과 %d, 실험 검증 0)"
          % (summary["models"]["total"], summary["models"]["execution_success"],
             summary["models"]["valid_results"]))
    print("근거 %d건" % len(evidence))
    for t, c in ev_counts.items():
        if c:
            print("  %-48s %d" % (t, c))
    return 0


if __name__ == "__main__":
    sys.exit(main())
