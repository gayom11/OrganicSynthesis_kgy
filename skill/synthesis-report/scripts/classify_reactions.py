# -*- coding: utf-8 -*-
"""고유 반응을 수집하고 결합 변화에 근거해 분류한다.

분류는 두 층으로 나눈다.

1. reaction_class  — 결합 변화에 근거한 일반 분류. 원자 매핑이 있으면 근거가 분명하다.
2. named_reaction_candidate — 'Buchwald-Hartwig amination' 같은 구체적 반응명.
   이름을 붙이려면 템플릿·기질·반응 중심의 근거가 모두 맞아야 하며,
   조건이 덜 맞으면 후보로만 두고 confidence 를 낮춘다.

C-N 결합이 생긴다는 이유만으로 모두 Buchwald-Hartwig 로 적지 않는다.
AiZynthFinder 자체 분류(classification)가 'Unrecognized' 인 경우에도
그 사실을 그대로 기록한다.

입력: <output-dir>/normalized_routes.json
출력: reaction_registry.json / .csv , reaction_classification.csv ,
      bond_change_analysis.json
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

CONFIDENCE = ("high", "medium", "low", "unknown")

# 일반 분류 이름
CLS_CN = "C-N 결합 형성"
CLS_CS = "C-S 결합 형성"
CLS_CC = "C-C 결합 형성"
CLS_CO = "C-O 결합 형성"
CLS_RING = "고리 형성 (C-N 2개)"
CLS_FGI = "작용기 변환"
CLS_OTHER = "기타 반응"
CLS_UNKNOWN = "반응 유형 미확인"


def _mol(smiles):
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    return Chem.MolFromSmiles(smiles) if smiles else None


def _has(smiles, smarts):
    from rdkit import Chem
    m = _mol(smiles)
    q = Chem.MolFromSmarts(smarts)
    if m is None or q is None:
        return None
    return m.HasSubstructMatch(q)


def substrate_features(smiles):
    """반응물의 작용기 특징을 조사한다. 판정 불가는 None."""
    f = OrderedDict()
    if _mol(smiles) is None:
        return None
    probes = [
        ("aryl_halide", "[c][F,Cl,Br,I]"),
        ("alkyl_halide", "[CX4][F,Cl,Br,I]"),
        ("aryl_thiol", "[c][SX2H1]"),
        ("thiol", "[SX2H1]"),
        ("aryl_amine", "[c][NX3;H1,H2]"),
        ("primary_amine", "[NX3;H2;!$(NC=O)]"),
        ("secondary_amine_cyclic", "[NX3;H1;R]"),
        ("secondary_amine", "[NX3;H1;!$(NC=O)]"),
        ("piperazine", "C1CNCCN1"),
        ("nitro", "[N+](=O)[O-]"),
        ("carbonyl", "[CX3]=[OX1]"),
        ("phenol", "[c][OX2H1]"),
        ("boronic", "[B]([OX2])[OX2]"),
        ("aromatic_ring", "c1ccccc1"),
    ]
    for name, sma in probes:
        f[name] = _has(smiles, sma)
    # SNAr 활성화기(강한 전자끌개)가 고리에 있는지
    f["ring_strong_ewg"] = _has(smiles, "[c]([N+](=O)[O-]),[c]C#N,[c]C(=O)")
    return f


def classify_bond_level(step):
    """결합 변화에서 일반 분류를 끌어낸다."""
    formed = step.get("formed_bond_types") or []
    broken = step.get("broken_bond_types") or []
    mapping = step.get("atom_mapping_status")

    if mapping != "available":
        return CLS_UNKNOWN, "unknown", "원자 매핑이 없어 결합 변화를 확인하지 못했다"

    c = Counter(formed)
    ev = "형성 결합 %s / 절단 결합 %s (원자 매핑 기반)" % (
        ",".join(formed) or "없음", ",".join(broken) or "없음")

    if not formed and not broken:
        return CLS_FGI, "low", ev + "; 매핑된 원자 사이의 결합 변화가 없다"
    if c.get("C-N", 0) >= 2:
        return CLS_RING, "high", ev
    if c.get("C-N", 0) == 1 and len(formed) == 1:
        return CLS_CN, "high", ev
    if c.get("C-S", 0) >= 1 and all(b == "C-S" for b in formed):
        return CLS_CS, "high", ev
    if c.get("C-C", 0) >= 1 and all(b == "C-C" for b in formed):
        return CLS_CC, "high", ev
    if c.get("C-O", 0) >= 1 and all(b == "C-O" for b in formed):
        return CLS_CO, "high", ev
    if formed:
        return CLS_OTHER, "medium", ev
    return CLS_FGI, "medium", ev


def _aromatic_center(step):
    """반응 중심의 탄소가 방향족인지 본다. 판정 불가면 None."""
    mapped = step.get("mapped_reaction_smiles")
    center = set(step.get("reaction_center_atoms") or [])
    if not mapped or ">>" not in mapped or not center:
        return None
    from rdkit import Chem
    prod = mapped.split(">>", 1)[0]
    m = Chem.MolFromSmiles(prod, sanitize=False)
    if m is None:
        return None
    try:
        Chem.SanitizeMol(m, Chem.SanitizeFlags.SANITIZE_ALL ^
                         Chem.SanitizeFlags.SANITIZE_KEKULIZE)
    except Exception:
        pass
    for a in m.GetAtoms():
        if a.GetAtomMapNum() in center and a.GetSymbol() == "C":
            if a.GetIsAromatic():
                return True
    return False


def name_candidates(step, cls, feats_by_reactant):
    """구체적 반응명 후보와 근거를 만든다.

    근거가 충분하지 않으면 빈 목록을 돌려준다. 억지로 이름을 붙이지 않는다.
    """
    out = []
    lg = (step.get("leaving_group_signature") or "").split(",")
    lg = [x for x in lg if x and x != "-"]
    aromatic = _aromatic_center(step)
    feats = [f for f in feats_by_reactant if f]

    def any_feat(key):
        return any(f.get(key) for f in feats)

    has_aryl_halide = any_feat("aryl_halide")
    has_aryl_amine = any_feat("aryl_amine")
    has_thiol = any_feat("thiol")
    has_cyclic_2ry_amine = any_feat("secondary_amine_cyclic")
    has_primary_amine = any_feat("primary_amine")
    has_dihalide = any_feat("alkyl_halide")
    strong_ewg = any_feat("ring_strong_ewg")

    halides = {"Br", "I", "Cl", "F"}
    lg_halide = sorted(set(lg) & halides)

    # --- 방향족 C-N -----------------------------------------------------
    if cls == CLS_CN and aromatic and has_aryl_halide and lg_halide:
        amine_kind = ("고리형 2차 아민" if has_cyclic_2ry_amine else
                      "1차 아민" if has_primary_amine else "아민")
        base_ev = ("방향족 반응 중심에서 C-N 결합 형성; 친전자체는 아릴 할라이드"
                   "(이탈기 %s); 친핵체는 %s" % ("/".join(lg_halide), amine_kind))
        if set(lg_halide) & {"Br", "I", "Cl"}:
            out.append({
                "name": "Buchwald-Hartwig amination (Pd 촉매 C-N 교차결합)",
                "confidence": "medium",
                "evidence": base_ev,
                "caveat": ("템플릿은 결합 변화만 규정하며 촉매·리간드·염기를 포함하지 "
                           "않는다. 같은 결합을 Ullmann 형 Cu 촉매 반응이나 활성화된 "
                           "고리에서의 SNAr 로도 만들 수 있으므로 단정할 수 없다."),
            })
            out.append({
                "name": "Ullmann 형 Cu 촉매 C-N 결합 형성",
                "confidence": "low",
                "evidence": base_ev,
                "caveat": "조건 예측 결과 없이는 Pd 계와 구분할 수 없다.",
            })
        if "F" in lg_halide:
            out.append({
                "name": "SNAr (친핵성 방향족 치환)",
                "confidence": "medium" if strong_ewg else "low",
                "evidence": base_ev + ("; 고리에 강한 전자끌개 확인됨" if strong_ewg
                                       else "; 고리에서 강한 전자끌개를 확인하지 못함"),
                "caveat": ("아릴 플루오라이드의 SNAr 는 보통 강한 전자끌개가 필요하다. "
                           "활성화기가 없으면 가혹한 조건이나 금속 촉매가 필요하다."),
            })
        if "Cl" in lg_halide:
            out.append({
                "name": "SNAr (친핵성 방향족 치환)",
                "confidence": "low",
                "evidence": base_ev,
                "caveat": "아릴 클로라이드는 활성화되지 않으면 SNAr 반응성이 낮다.",
            })

    # --- 방향족 C-S -----------------------------------------------------
    if cls == CLS_CS and aromatic and has_thiol:
        if lg_halide:
            ev = ("방향족 반응 중심에서 C-S 결합 형성; 아릴 할라이드(이탈기 %s) + 싸이올"
                  % "/".join(lg_halide))
            out.append({
                "name": "Ullmann 형 Cu 촉매 아릴 싸이오에터 형성 (C-S 교차결합)",
                "confidence": "medium",
                "evidence": ev,
                "caveat": ("Pd/Ni 촉매 C-S 결합이나 염기 조건의 SNAr 로도 같은 결합을 "
                           "만들 수 있다. 템플릿에 촉매 정보가 없다."),
            })
            if "F" in lg_halide:
                out.append({
                    "name": "SNAr 에 의한 싸이오에터 형성",
                    "confidence": "medium" if strong_ewg else "low",
                    "evidence": ev + ("; 강한 전자끌개 확인됨" if strong_ewg
                                      else "; 강한 전자끌개 미확인"),
                    "caveat": "싸이올레이트는 친핵성이 커서 활성화가 약해도 반응할 수 있으나 확정할 수 없다.",
                })
        elif "N" in lg:
            out.append({
                "name": "다이아조늄 경유 싸이오에터화 (Sandmeyer 형)",
                "confidence": "low",
                "evidence": ("C-S 결합이 형성되면서 방향족 탄소의 질소 치환기가 사라진다. "
                             "전구체가 아릴 아민이므로 다이아조화가 선행되어야 한다."),
                "caveat": ("템플릿 한 단계가 실제로는 다이아조화와 싸이올화 두 조작을 "
                           "합친 것이다. 단계 수가 실제보다 적게 보일 수 있다."),
            })

    # --- 고리 형성 (피페라진) -------------------------------------------
    if cls == CLS_RING and has_dihalide:
        amine = "아릴 아민" if has_aryl_amine else "아민"
        out.append({
            "name": "이중 N-알킬화에 의한 피페라진 고리 형성",
            "confidence": "medium",
            "evidence": ("C-N 결합 2개가 동시에 형성되며 친전자체는 알킬 다이할라이드"
                         "(이탈기 %s); 친핵체는 %s" % (",".join(lg) or "미확인", amine)),
            "caveat": ("분자간 과알킬화와 올리고머화가 경쟁한다. 고리화 수율은 보통 "
                       "희석 조건과 염기에 민감하다. 이 단계를 수율 관점에서 검증하려면 "
                       "실험 근거가 필요하다."),
        })

    return out


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="반응 수집 및 결합 변화 기반 분류")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    doc = R.read_json(os.path.join(args.output_dir, "normalized_routes.json"))
    routes = doc["routes"]
    target_canonical = (routes[0]["target_canonical_smiles"] if routes else None)

    # 고유 반응 수집: 정방향 정규 반응 SMILES + 템플릿으로 식별
    uniq = OrderedDict()
    for route in routes:
        for step in route["reactions"]:
            key = (step["reaction_smiles"], step["template_identifier"])
            if key not in uniq:
                uniq[key] = {"steps": [], "step": step}
            uniq[key]["steps"].append(step["step_id"])

    feats_cache = {}

    def feats(smi):
        if smi not in feats_cache:
            feats_cache[smi] = substrate_features(smi)
        return feats_cache[smi]

    registry_rows = []
    bond_rows = OrderedDict()
    class_counter = Counter()
    conf_counter = Counter()
    named_counter = Counter()

    for i, (key, info) in enumerate(uniq.items()):
        step = info["step"]
        rxn_id = "X%03d" % (i + 1)
        cls, conf, ev = classify_bond_level(step)
        reactant_feats = [feats(s) for s in step["canonical_reactants"]]
        cands = name_candidates(step, cls, reactant_feats)

        rec = OrderedDict()
        rec["reaction_id"] = rxn_id
        rec["reaction_smiles"] = step["reaction_smiles"]
        rec["canonical_reactants"] = step["canonical_reactants"]
        rec["canonical_product"] = step["canonical_product"]
        rec["template_identifier"] = step["template_identifier"]
        rec["reaction_template"] = step["reaction_template"]
        rec["template_library_occurrence"] = step["template_library_occurrence"]
        rec["policy_probability"] = step["policy_probability"]
        rec["policy_name"] = step["policy_name"]
        rec["model_classification"] = step["model_classification"]
        rec["model_classification_note"] = (
            "AiZynthFinder 의 반응 분류기가 유형을 인식하지 못했다"
            if (step["model_classification"] or "").strip().endswith("Unrecognized")
            else None)
        rec["reaction_class"] = cls
        rec["classification_confidence"] = conf
        rec["classification_evidence"] = ev
        rec["classification_basis"] = ("atom_mapped_bond_change"
                                       if step["atom_mapping_status"] == "available"
                                       else "unavailable")
        rec["aromatic_reaction_center"] = _aromatic_center(step)
        rec["formed_bond_types"] = step["formed_bond_types"]
        rec["broken_bond_types"] = step["broken_bond_types"]
        rec["bond_change_signature"] = step["bond_change_signature"]
        rec["leaving_group_signature"] = step["leaving_group_signature"]
        rec["reaction_center_atoms"] = step["reaction_center_atoms"]
        rec["atom_mapping_status"] = step["atom_mapping_status"]
        rec["atom_mapping_note"] = step["atom_mapping_note"]
        pg = R.protecting_group_action(step["canonical_reactants"],
                                       step["canonical_product"],
                                       target_canonical)
        rec["protecting_group_action"] = pg["action"]
        rec["protecting_group_introduced"] = pg["introduced"]
        rec["protecting_group_removed"] = pg["removed"]
        rec["protecting_group_confidence"] = pg["confidence"]
        rec["protecting_group_note"] = pg["note"]
        rec["protecting_group_target_motif_note"] = pg.get("target_motif_note")
        rec["motifs_present_in_target"] = pg.get("motifs_present_in_target")
        rec["named_reaction_candidates"] = cands
        rec["named_reaction_top"] = cands[0]["name"] if cands else None
        rec["named_reaction_confidence"] = cands[0]["confidence"] if cands else "unknown"
        rec["occurrence_step_count"] = len(info["steps"])
        rec["occurrence_step_ids"] = info["steps"]
        rec["occurrence_route_ids"] = sorted({s.split("-")[0] for s in info["steps"]})
        rec["occurrence_route_count"] = len(rec["occurrence_route_ids"])
        registry_rows.append(rec)

        bond_rows[rxn_id] = OrderedDict([
            ("reaction_id", rxn_id),
            ("reaction_smiles", step["reaction_smiles"]),
            ("atom_mapping_status", step["atom_mapping_status"]),
            ("mapped_reaction_smiles", step["mapped_reaction_smiles"]),
            ("formed_bonds", step["formed_bond_types"]),
            ("broken_bonds", step["broken_bond_types"]),
            ("bond_change_signature", step["bond_change_signature"]),
            ("leaving_group_signature", step["leaving_group_signature"]),
            ("reaction_center_atoms", step["reaction_center_atoms"]),
            ("note", step["atom_mapping_note"]),
        ])
        class_counter[cls] += 1
        conf_counter[conf] += 1
        if rec["named_reaction_top"]:
            named_counter[rec["named_reaction_top"]] += 1

    # 경로의 각 단계에 분류 결과를 되돌려 적는다
    by_key = {(r["reaction_smiles"], r["template_identifier"]): r
              for r in registry_rows}
    for route in routes:
        for step in route["reactions"]:
            r = by_key.get((step["reaction_smiles"], step["template_identifier"]))
            if r:
                step["reaction_id"] = r["reaction_id"]
                step["reaction_class"] = r["reaction_class"]
                step["classification_confidence"] = r["classification_confidence"]
                step["named_reaction_top"] = r["named_reaction_top"]
                step["named_reaction_confidence"] = r["named_reaction_confidence"]
                step["protecting_group_action"] = r["protecting_group_action"]
                step["protecting_group_confidence"] = r["protecting_group_confidence"]
    R.write_json(os.path.join(args.output_dir, "normalized_routes.json"), doc)

    # unique_routes.json 은 normalized_routes.json 의 경로를 복사해 만든다.
    # 이 단계가 중복 제거보다 나중에 실행되면 복사본이 낡은 채로 남으므로,
    # 이미 있으면 같은 분류 결과를 다시 적어 둔다.
    uniq_path = os.path.join(args.output_dir, "unique_routes.json")
    uniq = R.read_json_or_none(uniq_path)
    if uniq and uniq.get("routes"):
        by_rid = {rt["route_id"]: rt for rt in routes}
        for urt in uniq["routes"]:
            src = by_rid.get(urt["route_id"])
            if not src:
                continue
            src_steps = {s["step_id"]: s for s in src["reactions"]}
            for ustep in urt["reactions"]:
                s2 = src_steps.get(ustep["step_id"])
                if not s2:
                    continue
                for k in ("reaction_id", "reaction_class",
                          "classification_confidence", "named_reaction_top",
                          "named_reaction_confidence", "protecting_group_action",
                          "protecting_group_confidence"):
                    if k in s2:
                        ustep[k] = s2[k]
        R.write_json(uniq_path, uniq)

    out = args.output_dir
    R.write_json(os.path.join(out, "reaction_registry.json"), OrderedDict([
        ("generated_at", R.utc_now()),
        ("unique_reaction_count", len(registry_rows)),
        ("total_step_count", sum(r["occurrence_step_count"] for r in registry_rows)),
        ("reaction_class_distribution", OrderedDict(class_counter.most_common())),
        ("classification_confidence_distribution", OrderedDict(conf_counter.most_common())),
        ("named_reaction_candidate_distribution", OrderedDict(named_counter.most_common())),
        ("protecting_group_action_distribution",
         OrderedDict(Counter(r["protecting_group_action"]
                             for r in registry_rows).most_common())),
        ("notice", "구체적 반응명은 근거가 맞는 후보이며 실험으로 확인된 반응이 아니다. "
                   "결합 변화는 AiZynthFinder 가 제공한 원자 매핑에 근거한다."),
        ("reactions", registry_rows),
    ]))

    csv_fields = ["reaction_id", "reaction_smiles", "reaction_class",
                  "classification_confidence", "classification_basis",
                  "named_reaction_top", "named_reaction_confidence",
                  "protecting_group_action", "protecting_group_confidence",
                  "formed_bond_types", "broken_bond_types",
                  "leaving_group_signature", "aromatic_reaction_center",
                  "template_identifier", "template_library_occurrence",
                  "policy_probability", "model_classification",
                  "occurrence_step_count", "occurrence_route_count"]
    flat = []
    for r in registry_rows:
        row = dict(r)
        row["formed_bond_types"] = ",".join(r["formed_bond_types"] or [])
        row["broken_bond_types"] = ",".join(r["broken_bond_types"] or [])
        flat.append(row)
    R.write_csv(os.path.join(out, "reaction_registry.csv"), flat, csv_fields)

    cls_rows = []
    for r in registry_rows:
        for c in (r["named_reaction_candidates"] or [{"name": None,
                                                      "confidence": "unknown",
                                                      "evidence": None,
                                                      "caveat": None}]):
            cls_rows.append(OrderedDict([
                ("reaction_id", r["reaction_id"]),
                ("reaction_class", r["reaction_class"]),
                ("classification_confidence", r["classification_confidence"]),
                ("named_reaction_candidate", c["name"]),
                ("candidate_confidence", c["confidence"]),
                ("evidence", c["evidence"]),
                ("caveat", c["caveat"]),
            ]))
    R.write_csv(os.path.join(out, "reaction_classification.csv"), cls_rows)

    R.write_json(os.path.join(out, "bond_change_analysis.json"), OrderedDict([
        ("generated_at", R.utc_now()),
        ("method", "AiZynthFinder metadata.mapped_reaction_smiles 의 원자 매핑 번호를 "
                   "양쪽에서 비교해 형성·절단 결합을 구한다. 매핑 번호가 없는 원자가 "
                   "낀 결합은 비교에서 제외하고, 이탈기는 반응 중심의 이웃 중 "
                   "생성물에 대응이 없는 원자로 따로 찾는다."),
        ("atom_mapping_available_count",
         sum(1 for b in bond_rows.values() if b["atom_mapping_status"] == "available")),
        ("reaction_count", len(bond_rows)),
        ("reactions", list(bond_rows.values())),
    ]))

    print("고유 반응 %d종 (전체 단계 %d개)."
          % (len(registry_rows), sum(r["occurrence_step_count"] for r in registry_rows)))
    print("일반 분류: %s" % dict(class_counter))
    print("분류 신뢰도: %s" % dict(conf_counter))
    print("원자 매핑 가능: %d/%d"
          % (sum(1 for b in bond_rows.values() if b["atom_mapping_status"] == "available"),
             len(bond_rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
