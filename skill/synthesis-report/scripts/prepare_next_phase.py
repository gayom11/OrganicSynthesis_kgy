# -*- coding: utf-8 -*-
"""다음 단계가 바로 쓸 수 있는 입력 목록을 만든다 (Phase 2 §29).

만드는 파일
  phase3_reaction_list.json      조건 예측 대상 고유 반응과 재사용 키
  phase4_yield_candidates.json   수율 분석 후보와 적용 불가 사유
  phase5_literature_targets.json 문헌 검증이 필요한 항목 (빈 칸으로 둔다)
  phase7_9_molecule_list.json    MOPAC / EPI Suite / DSV 대상 분자

여기서 결과를 만들어 내지 않는다. 실행하지 않은 계산의 값은 모두 null 로 두고
not_run 으로 표시한다.
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict

import routelib as R
import score_routes as S


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="다음 단계 입력 목록 생성")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    out = args.output_dir
    J = lambda n: R.read_json(os.path.join(out, n))

    rxn = J("reaction_registry.json")
    uniq = J("unique_routes.json")
    yld = J("yield_model_candidate_reactions.json")
    sel = J("selected_routes.json")
    feas = {r["reaction_id"]: r
            for r in S.read_csv_rows(os.path.join(out,
                                                  "reaction_feasibility.csv"))}
    reg_doc = J("molecule_registry.json")
    reg = {m["canonical_smiles"]: m for m in reg_doc["molecules"]}

    selected_ids = [sel[k + "_route"]["route_id"] for k in
                    ("primary", "alternative", "research")
                    if sel.get(k + "_route")]
    # 선정 경로에 쓰인 반응을 먼저 처리한다
    in_selected = set()
    route_by_id = {r["route_id"]: r for r in uniq["routes"]}
    for rid in selected_ids:
        for st in route_by_id[rid]["reactions"]:
            if st.get("reaction_id"):
                in_selected.add(st["reaction_id"])

    # --- Phase 3: 조건 예측 대상 -----------------------------------------
    # 조건 예측이 '있다'는 근거는 실제 조건 예측 산출물이어야 한다.
    # raw/route_reactions.json 은 AiZynthFinder 가 고른 경로의 단계 목록일 뿐
    # 조건 예측 결과가 아니다. 그 파일을 근거로 쓰면, 선택된 경로가 달라진
    # 폴더에서 엉뚱한 반응에 '예측 있음' 이 붙는다.
    already = {}
    praw = os.path.join(args.input_dir, "raw", "parrot_raw.csv")
    if os.path.exists(praw):
        import csv as _csv
        with open(praw, encoding="utf-8-sig", newline="") as fh:
            for row in _csv.DictReader(fh):
                sm = (row.get("rxn_smiles") or "").strip()
                if not sm:
                    continue
                key = R.canonical_reaction_smiles(sm) or sm
                already.setdefault(key, {"source_file": "raw/parrot_raw.csv",
                                         "model": "Parrot",
                                         "reaction_smiles": sm})

    items = []
    for r in rxn["reactions"]:
        key = R.canonical_reaction_smiles(r["reaction_smiles"]) \
            or r["reaction_smiles"]
        prev = already.get(key)
        items.append(OrderedDict([
            ("reaction_id", r["reaction_id"]),
            ("reuse_key", key),
            ("forward_reaction_smiles", r["reaction_smiles"]),
            ("reactants", r["canonical_reactants"]),
            ("product", r["canonical_product"]),
            ("reaction_class", r["reaction_class"]),
            ("named_reaction_candidate", r.get("named_reaction_top")),
            ("named_reaction_is_candidate_only", True),
            ("leaving_group", r.get("leaving_group_signature")),
            ("atom_mapping_available",
             r["atom_mapping_status"] == "available"),
            ("template_identifier", r.get("template_identifier")),
            ("policy_probability", r.get("policy_probability")),
            ("used_in_route_count", r.get("occurrence_route_count")),
            ("used_in_selected_route", r["reaction_id"] in in_selected),
            ("review_aspects",
             (feas.get(r["reaction_id"], {}).get("review_aspects") or "")),
            ("phase1_condition_prediction_exists", bool(prev)),
            ("phase1_source",
             None if not prev else OrderedDict([
                 ("file", prev.get("source_file")),
                 ("model", prev.get("model")),
                 ("reaction_smiles_in_source", prev.get("reaction_smiles"))])),
            ("condition_prediction_status",
             "reuse_phase1" if prev else "not_run"),
            ("predicted_conditions", None),
        ]))
    # 선정 경로에 쓰인 반응 → 사용 빈도 높은 반응 순으로
    items.sort(key=lambda x: (not x["used_in_selected_route"],
                              -(x["used_in_route_count"] or 0), x["reaction_id"]))

    R.write_json(os.path.join(out, "phase3_reaction_list.json"), OrderedDict([
        ("generated_at", R.utc_now()),
        ("purpose", "Phase 3 반응 조건 예측 대상 목록"),
        ("note", "조건 예측값은 이 파일에 없다. Phase 3 에서 실제로 실행한 뒤 "
                 "채운다. reuse_key 가 같은 반응은 다시 추론하지 않는다."),
        ("reaction_count", len(items)),
        ("reuse_from_phase1_count",
         sum(1 for i in items if i["phase1_condition_prediction_exists"])),
        ("to_run_count",
         sum(1 for i in items if i["condition_prediction_status"] == "not_run")),
        ("priority_rule", "선정 경로에 쓰인 반응, 그다음 여러 경로가 공유하는 반응"),
        ("reactions", items),
    ]))

    # --- Phase 4: 수율 분석 후보 -----------------------------------------
    ybyid = {r["reaction_id"]: r for r in yld["reactions"]}
    y_items = []
    for r in rxn["reactions"]:
        y = ybyid.get(r["reaction_id"], {})
        y_items.append(OrderedDict([
            ("reaction_id", r["reaction_id"]),
            ("forward_reaction_smiles", r["reaction_smiles"]),
            ("reaction_class", r["reaction_class"]),
            ("yield_bert_status", y.get("yield_bert_status")),
            ("drfp_status", y.get("drfp_status")),
            ("limitation_reasons", y.get("limitation_reasons")),
            ("screening_answers", y.get("screening_answers")),
            ("is_candidate",
             r["reaction_id"] in set(yld["candidate_reaction_ids"])),
            ("predicted_yield", None),
            ("predicted_yield_status", "not_run"),
        ]))
    R.write_json(os.path.join(out, "phase4_yield_candidates.json"), OrderedDict([
        ("generated_at", R.utc_now()),
        ("purpose", "Phase 4 수율 분석 대상 판단 근거"),
        ("model_domain", yld["model_domain"]),
        ("candidate_count", yld["candidate_count"]),
        ("candidate_reaction_ids", yld["candidate_reaction_ids"]),
        ("status_counts", yld["status_counts"]),
        ("decision",
         "후보가 없으면 수율을 예측하지 않고, 적용 불가 사유를 보고서에 적는다."
         if yld["candidate_count"] == 0 else
         "후보 반응에 한해 수율 모델을 적용하고, 적용 범위와 불확실성을 함께 적는다."),
        ("prohibition_note", "적용 기준을 느슨하게 바꾸어 후보를 늘리지 않는다. "
                             "수율 예측값을 추측해서 만들지 않는다."),
        ("reactions", y_items),
    ]))

    # --- Phase 5: 문헌 검증 대상 -----------------------------------------
    lit = []
    for r in rxn["reactions"]:
        if not (r["reaction_id"] in in_selected or r.get("named_reaction_top")):
            continue
        lit.append(OrderedDict([
            ("reaction_id", r["reaction_id"]),
            ("forward_reaction_smiles", r["reaction_smiles"]),
            ("reaction_class", r["reaction_class"]),
            ("named_reaction_candidate", r.get("named_reaction_top")),
            ("claim_to_verify",
             "이 기질 조합에서 %s 가 실제로 보고된 적이 있는가"
             % (r.get("named_reaction_top") or r["reaction_class"])),
            ("used_in_selected_route", r["reaction_id"] in in_selected),
            ("literature_reference", None),
            ("doi", None),
            ("verification_status", "not_verified"),
            ("note", "확인되지 않은 문헌이나 DOI 를 적지 않는다. 실제로 찾은 "
                     "것만 채운다."),
        ]))
    lit.sort(key=lambda x: (not x["used_in_selected_route"], x["reaction_id"]))
    R.write_json(os.path.join(out, "phase5_literature_targets.json"),
                 OrderedDict([
                     ("generated_at", R.utc_now()),
                     ("purpose", "Phase 5 문헌 검증 대상"),
                     ("target_count", len(lit)),
                     ("verified_count", 0),
                     ("targets", lit),
                 ]))

    # --- Phase 7~9: 분자 물성 계산 대상 ----------------------------------
    target_smiles = uniq["routes"][0]["target_canonical_smiles"]
    wanted = OrderedDict()
    wanted[target_smiles] = "목표 분자"
    for rid in selected_ids:
        rt = route_by_id[rid]
        for sm in rt["starting_materials"]:
            wanted.setdefault(sm["canonical_smiles"],
                              "선정 경로 %s 의 출발물질" % rid)
        for st in rt["reactions"]:
            p = st["canonical_product"]
            if p != target_smiles:
                wanted.setdefault(p, "선정 경로 %s 의 중간체" % rid)

    mols = []
    for sm, role in wanted.items():
        rec = reg.get(sm) or {}
        mols.append(OrderedDict([
            ("canonical_smiles", sm),
            ("inchikey", rec.get("inchikey")),
            ("role", role),
            ("molecular_formula", rec.get("molecular_formula")),
            ("molecular_weight", rec.get("molecular_weight")),
            ("heavy_atom_count", rec.get("heavy_atom_count")),
            ("mopac", OrderedDict([("status", "not_run"),
                                   ("heat_of_formation", None),
                                   ("homo", None), ("lumo", None),
                                   ("dipole", None)])),
            ("epi_suite", OrderedDict([("status", "not_run"),
                                       ("log_kow", None),
                                       ("water_solubility", None),
                                       ("biodegradation", None)])),
            ("discovery_studio_visualizer",
             OrderedDict([("status", "not_run"), ("figure_file", None)])),
        ]))
    R.write_json(os.path.join(out, "phase7_9_molecule_list.json"), OrderedDict([
        ("generated_at", R.utc_now()),
        ("purpose", "Phase 7~9 추가 분석(MOPAC, EPI Suite, DSV) 대상 분자"),
        ("molecule_count", len(mols)),
        ("programs_installed", False),
        ("note", "이 파일에는 계산 결과가 없다. 세 프로그램을 설치해 실제로 "
                 "실행하기 전에는 모든 값이 null 이고 상태는 not_run 이다. "
                 "실행하지 않은 결과를 보고서에 적지 않는다."),
        ("molecules", mols),
    ]))

    print("Phase 3 대상 반응 %d종 (Phase 1 재사용 %d, 새로 실행 %d)"
          % (len(items),
             sum(1 for i in items if i["phase1_condition_prediction_exists"]),
             sum(1 for i in items
                 if i["condition_prediction_status"] == "not_run")))
    print("Phase 4 수율 후보 %d종 / 전체 %d종"
          % (yld["candidate_count"], len(y_items)))
    print("Phase 5 문헌 검증 대상 %d건 (현재 검증 완료 0건)" % len(lit))
    print("Phase 7~9 대상 분자 %d종 (세 프로그램 모두 not_run)" % len(mols))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
