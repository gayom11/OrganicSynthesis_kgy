#!/usr/bin/env python
"""results/<이름>/raw/ 의 모델 원본 출력을 읽어 summary.json 과 tables/*.csv 를 만든다.

보고서를 쓰는 모델은 원본이 아니라 이 스크립트의 출력(summary.json, tables/)에서 수치를 가져온다.
표준 라이브러리만 사용한다.

교수님 예제의 collect_results.py 를 바탕으로 범용화했다. 바뀐 점은 docs/reuse_log.md 에 있다.
핵심 차이는 모델이 실행되지 않았거나 실패한 상태를 그대로 표현한다는 것이다. 원본 파일이 없으면
죽지 않고 해당 모델을 not_run/failed 로 기록하며, 없는 값을 만들어 채우지 않는다.

사용: python collect_results.py --dir results/vortioxetine
"""
import argparse
import csv
import json
from pathlib import Path

K0 = 273.15
# 물과 반응해 H2 를 내며 소모되는 수소화물 공여체
HYDRIDES = {"[NaH]", "[Li][AlH4]", "[H-].[Na+]", "[AlH4-].[Li+]", "[BH4-].[Na+]"}
WATER = {"O", "[OH2]"}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_json_or_none(path):
    p = Path(path)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return None


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


class Names:
    """확인된 이름만 쓴다. 없는 항목은 이름을 만들지 않고 목록에 남긴다.

    names.json 은 사람이 손으로 적은 한글 이름이다. 새 물질에는 아직 없을 수 있다.
    그때는 PubChem 조회 결과(raw/name_lookup.json)의 IUPAC 이름을 대신 쓰고, 한글 이름이
    없다는 사실을 따로 적는다. 이름을 지어내지는 않는다.
    """

    def __init__(self, path, lookup_path=None):
        data = read_json_or_none(path) or {}
        self.compounds = data.get("compounds", {})
        self.classes = data.get("reaction_classes", {})
        self.missing = set()
        self.missing_classes = set()
        self.names_file_present = bool(data)
        self.from_pubchem = {}
        lookup = read_json_or_none(lookup_path) if lookup_path else None
        for c in (lookup or {}).get("compounds", []):
            smiles, iupac = c.get("input_smiles"), c.get("iupac_name")
            if smiles and iupac and smiles not in self.compounds:
                self.from_pubchem[smiles] = {"en": iupac, "pubchem_cid": c.get("cid")}
        self.ko_missing = set()

    def ko(self, smiles):
        entry = self.compounds.get(smiles)
        if entry is not None:
            return entry["ko"]
        fallback = self.from_pubchem.get(smiles)
        if fallback is not None:
            # 한글 이름은 없지만 PubChem 이 확인해 준 이름은 있다
            self.ko_missing.add(smiles)
            return fallback["en"]
        self.missing.add(smiles)
        return None

    def comp(self, smiles):
        return {"smiles": smiles, "name_ko": self.ko(smiles)}

    def reaction_class(self, key):
        if key is None:
            return None
        if key not in self.classes:
            self.missing_classes.add(key)
            return None
        return self.classes[key]


def label(c):
    return c["name_ko"] or c["smiles"]


def split_reaction(rxn):
    left, right = rxn.split(">>")
    return left.split("."), right.split(".")


# ---------------------------------------------------------------------------------------------
def route_section(raw, names, steps):
    summary = read_json(raw / "aizynth_summary.json")
    plain = read_json_or_none(raw / "aizynth_plain_summary.json")
    catalog_raw = read_json_or_none(raw / "aizynth_catalog_stock.json") or {"entries": []}
    catalog = {e["smiles"]: e for e in catalog_raw.get("entries", [])}

    out_steps = []
    for st in steps:
        reactants, products = split_reaction(st["forward_reaction_smiles"])
        starting = []
        for smi in reactants:
            comp = names.comp(smi)
            if smi in catalog:
                comp["stock"] = "공급자 카탈로그 기록(%s %s)" % (
                    catalog[smi].get("catalog_source"), catalog[smi].get("catalog_product_id"))
            else:
                comp["stock"] = None   # 중간체면 아래에서 채우고, 아니면 선택된 재고로 표기한다
            starting.append(comp)
        out_steps.append({
            "forward_step": st["forward_step"],
            "id": st["unique_reaction_id"],
            "reaction_smiles": st["forward_reaction_smiles"],
            "reaction_class": st.get("supported_reaction_class"),
            "reaction_class_ko": names.reaction_class(st.get("supported_reaction_class")),
            "reaction_class_basis": st.get("supported_reaction_class_basis"),
            "reactants": starting,
            "products": [names.comp(s) for s in products],
            "policy_name": st.get("policy_name"),
            "policy_probability": (round(st["policy_probability"], 4)
                                   if st.get("policy_probability") is not None else None),
            "template_label": st.get("aizynth_template_label"),
            "retrosynthetic_depth": st.get("retrosynthetic_depth"),
        })

    stock_names = summary.get("selected_stock") or []
    primary_stock = stock_names[0] if stock_names else "선택된 재고"
    intermediates = {p["smiles"] for s in out_steps for p in s["products"]}
    for s in out_steps:
        for r in s["reactants"]:
            if r["smiles"] in intermediates:
                r["stock"] = "앞 단계 생성물"
            elif r["stock"] is None:
                r["stock"] = primary_stock

    stats = summary.get("statistics", {})
    section = {
        "target_smiles": summary["target_smiles"],
        "target_in_original_stock": summary.get("target_in_selected_stock_before_search"),
        "search": {
            "aizynthfinder_version": summary.get("environment", {}).get("aizynthfinder"),
            "policy": summary.get("selected_expansion_policy"),
            "iterations": summary.get("limits", {}).get("iteration_limit"),
            "time_limit_s": summary.get("limits", {}).get("time_limit"),
            "max_transforms": summary.get("limits", {}).get("max_transforms"),
            "seed": summary.get("seed"),
            "elapsed_seconds": summary.get("elapsed_seconds"),
            "routes_generated": stats.get("number_of_routes"),
            "routes_solved": stats.get("number_of_solved_routes"),
            "routes_exported": summary.get("route_count_exported"),
            "stock_solved_multistep_routes": summary.get("stock_solved_multistep_route_count"),
            "stock_sources": stock_names,
            "catalog_entries": summary.get("catalog_entry_count", 0),
            "catalog_supplement_used": summary.get("catalog_supplement_used", False),
            "selected_route_index": summary.get("selected_route_index"),
            "route_selection_criterion": summary.get("route_selection_criterion"),
            "graph_validation_pass": summary.get("selected_graph_validation_pass"),
        },
        "score_notice": summary.get("route_score_notice",
                                    "경로 점수와 정책 확률은 수율이 아니다."),
        "steps": out_steps,
    }
    if plain:
        pstats = plain.get("statistics", {})
        section["plain_run"] = {
            "policy": plain.get("selected_expansion_policy"),
            "stock": plain.get("selected_stock"),
            "iterations": plain.get("limits", {}).get("iteration_limit"),
            "time_limit_s": plain.get("limits", {}).get("time_limit"),
            "top_score": (round(pstats["top_score"], 4)
                          if pstats.get("top_score") is not None else None),
            "top_route_steps": pstats.get("number_of_steps"),
            "top_route_precursors": [names.comp(s) for s in
                                     (pstats.get("precursors_in_stock") or "").split(", ") if s],
            "routes_generated": pstats.get("number_of_routes"),
            "routes_solved": pstats.get("number_of_solved_routes"),
            "multistep_solved_routes": len(plain.get("multistep_solved_route_indices", [])),
            "maximum_solved_depth": plain.get("maximum_solved_depth"),
        }
    return section


def condition_section(raw, names, steps):
    """ASKCOS 와 Parrot 결과를 공통 스키마로 정규화한다. 없는 모델은 상태만 남긴다."""
    result = {"models": {}, "per_step": {}}

    askcos = read_json_or_none(raw / "askcos_raw.json")
    askcos_status = read_json_or_none(raw / "askcos_status.json")
    ask_by = {}
    if askcos is None:
        result["models"]["askcos"] = {
            "status": (askcos_status or {}).get("service_status", "not_run"),
            "detail": (askcos_status or {}).get("official_test", {}).get("error")
                      or (askcos_status or {}).get("health", {}).get("error")
                      or "원본 출력이 없다",
        }
    else:
        ask_by = {e["unique_reaction_id"]: e for e in askcos}
        ok = [e for e in askcos if e.get("status") == "real_inference"]
        result["models"]["askcos"] = {
            "status": "success" if len(ok) == len(askcos) else "partial",
            "endpoint": (askcos_status or {}).get("endpoint"),
            "model": (askcos_status or {}).get("model"),
            "steps_with_real_inference": len(ok),
            "temperature_unit_in_raw": "kelvin",
        }

    parrot_path = raw / "parrot_raw.csv"
    parrot_map = (read_json_or_none(raw / "parrot_step_map.json") or {}).get("map", {})
    parrot = {}
    if not parrot_path.exists():
        pstatus = read_json_or_none(raw / "parrot_status.json") or {}
        result["models"]["parrot"] = {"status": pstatus.get("status", "not_run"),
                                      "detail": pstatus.get("error", "원본 출력이 없다")}
    else:
        rows = list(csv.reader(parrot_path.open(encoding="utf-8-sig", newline="")))
        header, body = rows[0], rows[1:]
        cur = None
        for r in body:
            if r and r[0]:
                cur = r[0]
                parrot[cur] = []
            if cur is not None:
                parrot[cur].append(dict(zip(header, r)))
        pstatus = read_json_or_none(raw / "parrot_status.json") or {}
        result["models"]["parrot"] = {
            "status": "success",
            "checkpoint": pstatus.get("checkpoint"),
            "config": pstatus.get("config"),
            "predicts_temperature": pstatus.get("predicts_temperature", False),
            "reactions_with_output": len(parrot),
        }

    for st in steps:
        sid = st["unique_reaction_id"]
        entry = {"askcos": None, "parrot": None, "top1_common_components": []}

        ask = ask_by.get(sid)
        if ask and ask.get("status") == "real_inference" and ask.get("response"):
            ask_out = []
            for i, cand in enumerate(ask["response"][:3], 1):
                extras = [names.comp(a["smi_or_name"]) for a in cand.get("agents", [])
                          if a.get("role") != "REACTANT"]
                smis = {e["smiles"] for e in extras}
                flags = []
                if (smis & HYDRIDES) and (smis & WATER):
                    flags.append("수소화물과 물이 한 후보에 있다. 수소화물이 물과 반응해 "
                                 "H2 를 내며 소모된다.")
                ask_out.append({
                    "rank": i,
                    "components": extras,
                    "temperature_K": (round(cand["temperature"], 2)
                                      if cand.get("temperature") is not None else None),
                    "temperature_C": (round(cand["temperature"] - K0, 2)
                                      if cand.get("temperature") is not None else None),
                    "score": round(cand["score"], 5) if cand.get("score") is not None else None,
                    "review_flags": flags,
                })
            entry["askcos"] = ask_out
        elif ask:
            entry["askcos_status"] = ask.get("status")

        # Parrot 은 반응 SMILES 표기를 정규화하므로 run_parrot.py 가 남긴 대응표를 쓴다
        parrot_key = parrot_map.get(sid, st["forward_reaction_smiles"])
        rows_for_step = parrot.get(parrot_key)
        if rows_for_step:
            par_out = []
            for row in rows_for_step[:3]:
                slots = {k: names.comp(row[k]) for k in
                         ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2")
                         if row.get(k)}
                try:
                    rank = int(str(row.get("top-k", "")).split("-")[1])
                except (IndexError, ValueError):
                    rank = len(par_out) + 1
                par_out.append({"rank": rank, "slots": slots,
                                "score": float(row["scores"]) if row.get("scores") else None})
            entry["parrot"] = par_out

        if entry["askcos"] and entry["parrot"]:
            a_names = {c["name_ko"] for c in entry["askcos"][0]["components"] if c["name_ko"]}
            p_names = {c["name_ko"] for c in entry["parrot"][0]["slots"].values() if c["name_ko"]}
            entry["top1_common_components"] = sorted(a_names & p_names)
        result["per_step"][sid] = entry
    return result


def yield_section(raw, steps):
    """두 수율 모델의 원시 출력과 적용 판정을 모은다. 적용 가능한 모델이 없으면 보고 수율은 null."""
    yb = read_json_or_none(raw / "yieldbert_route_results.json")
    dr = read_json_or_none(raw / "drfp_route_results.json")
    met = read_json_or_none(raw / "drfp_heldout_metrics.json")
    audit = read_json_or_none(raw / "drfp_dataset_audit.json")

    def index(payload):
        if not payload:
            return {}
        return {r.get("step_id") or r.get("unique_step_id"): r
                for r in payload.get("route_step_results", [])}

    yb_by, dr_by = index(yb), index(dr)
    per_step = {}
    for st in steps:
        sid = st["unique_reaction_id"]
        a, b = yb_by.get(sid), dr_by.get(sid)
        applicable = {"yieldbert": bool(a and a.get("applicable_as_yield_prediction")),
                      "drfp": bool(b and b.get("applicable_as_yield_prediction"))}
        reported, reported_by = None, None
        if applicable["yieldbert"]:
            reported, reported_by = round(a["raw_model_output_percent"], 2), "yieldbert"
        elif applicable["drfp"]:
            reported, reported_by = round(b["raw_model_output_percent"], 2), "drfp"
        per_step[sid] = {
            "forward_step": st["forward_step"],
            "yieldbert_raw_percent": (round(a["raw_model_output_percent"], 2) if a else None),
            "yieldbert_status": (a.get("status") if a else "not_run"),
            "yieldbert_reaction_type_in_domain": (a.get("reaction_type_in_domain") if a else None),
            "yieldbert_input_schema_match": (a.get("input_schema_match") if a else None),
            "yieldbert_max_similarity": (
                (a.get("substrate_similarity") or {}).get("max_similarity_to_training") if a else None),
            "yieldbert_reason": (a.get("applicability_reason") if a else None),
            "drfp_raw_percent": (round(b["raw_model_output_percent"], 2) if b else None),
            "drfp_status": (b.get("status") if b else "not_run"),
            "drfp_tree_std_pp": (
                round(b["tree_prediction_standard_deviation_percentage_points"], 2) if b else None),
            "drfp_max_similarity": (
                (b.get("substrate_similarity") or {}).get("max_similarity_to_training") if b else None),
            "drfp_reason": (b.get("applicability_reason") if b else None),
            "applicable": applicable,
            "reported_yield_percent": reported,
            "reported_by_model": reported_by,
        }

    checks = {}
    if yb:
        controls = []
        for c in yb.get("held_out_in_domain_controls", []):
            controls.append({"label": c.get("label"),
                             "true_percent": round(c["true_yield_percent"], 2),
                             "predicted_percent": round(c["predicted_yield_percent"], 2),
                             "abs_error_pp": round(c["absolute_error_percentage_points"], 2)})
        flips = []
        for i in range(len(controls)):
            for j in range(i + 1, len(controls)):
                ti, tj = controls[i]["true_percent"], controls[j]["true_percent"]
                pi, pj = controls[i]["predicted_percent"], controls[j]["predicted_percent"]
                if (ti - tj) * (pi - pj) < 0:
                    flips.append([controls[i]["label"], controls[j]["label"]])
        ev = yb.get("held_out_evaluation", {})
        checks["yieldbert"] = {
            "status": "success",
            "model": yb.get("model"),
            "checkpoint": yb.get("checkpoint"),
            "training_reaction_class": yb.get("training_reaction_class"),
            "training_input_schema": yb.get("training_input_schema"),
            "held_out_samples": ev.get("heldout_samples"),
            "held_out_mae_pp": (round(ev["mae_percentage_points"], 2)
                                if ev.get("mae_percentage_points") is not None else None),
            "held_out_rmse_pp": (round(ev["rmse_percentage_points"], 2)
                                 if ev.get("rmse_percentage_points") is not None else None),
            "held_out_r2": round(ev["r2"], 4) if ev.get("r2") is not None else None,
            "train_samples": ev.get("train_samples"),
            "in_domain_controls": controls,
            "rank_flips": flips,
            "applicable_route_step_count": yb.get("applicable_route_step_count"),
        }
    else:
        checks["yieldbert"] = {"status": "not_run", "detail": "원본 출력이 없다"}

    if met:
        checks["drfp_random_forest"] = {
            "status": "success",
            "dataset": met.get("dataset"),
            "train_plus_validation_samples": met.get("train_plus_validation_samples"),
            "test_samples": met.get("test_samples"),
            "fingerprint_bits": met.get("fingerprint_dimensions"),
            "random_forest_trees": met.get("random_forest_trees"),
            "mae_pp": round(met["drfp_random_forest_mae_percentage_points"], 2),
            "rmse_pp": (round(met["drfp_random_forest_rmse_percentage_points"], 2)
                        if met.get("drfp_random_forest_rmse_percentage_points") is not None else None),
            "r2": round(met["drfp_random_forest_r2"], 4),
            "mean_baseline_mae_pp": round(met["mean_baseline_mae_percentage_points"], 2),
            "training_input_schema": met.get("training_input_schema"),
        }
        if audit:
            checks["drfp_random_forest"]["dataset_audit"] = {
                "source_rows": audit.get("source_rows"),
                "unique_reaction_smiles": audit.get("unique_reaction_smiles"),
                "duplicate_rows": audit.get("duplicate_rows"),
                "reaction_smiles_overlap_train_test": audit.get("reaction_smiles_overlap_train_test"),
                "test_rows_whose_reaction_appears_in_train":
                    audit.get("test_rows_whose_reaction_appears_in_train"),
                "repeated_reaction_mean_std_pp": round(
                    audit["repeated_reaction_yield_spread"]["mean_std_percentage_points"], 2),
                "repeated_reaction_max_range_pp": round(
                    audit["repeated_reaction_yield_spread"]["max_range_percentage_points"], 2),
            }
    else:
        checks["drfp_random_forest"] = {"status": "not_run", "detail": "평가 지표 파일이 없다"}

    return {
        "per_step": per_step,
        "checks": checks,
        "reported_yield_available": any(v["reported_yield_percent"] is not None
                                        for v in per_step.values()),
        "ranking_permitted": bool((yb or {}).get("route_ranking_permitted")
                                  or (dr or {}).get("route_ranking_permitted")),
        "total_route_yield_computed": False,
        "total_route_yield_note": "단계별 수율이 검증되지 않아 전체 경로 수율을 계산하지 않았다.",
    }


# ---------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, type=Path,
                    help="results/<이름> 폴더 (raw/, names.json, input.json 이 있어야 한다)")
    args = ap.parse_args()
    root = args.dir
    raw = root / "raw"
    names = Names(root / "names.json", raw / "name_lookup.json")
    inp = read_json(root / "input.json")
    steps = sorted(read_json(raw / "route_reactions.json"), key=lambda s: s["forward_step"])

    route = route_section(raw, names, steps)
    assert route["target_smiles"] == inp["smiles"], "입력 SMILES와 경로 탐색의 목표 SMILES가 다르다"
    conditions = condition_section(raw, names, steps)
    yields = yield_section(raw, steps)

    validation = read_json_or_none(raw / "route_validation.json")
    summary = {
        "target": {"name": inp["name"], "name_ko": inp.get("name_ko"), "smiles": inp["smiles"]},
        "route": route,
        "route_validation": ({"all_checks_passed": validation.get("all_checks_passed"),
                              "problems": validation.get("problems"),
                              "final_product_matches_target":
                                  validation.get("final_product_matches_target"),
                              "unparsed_smiles": validation.get("unparsed_smiles"),
                              "not_verified": validation.get("not_verified")}
                             if validation else None),
        "conditions": conditions,
        "yields": yields,
        "models": read_json_or_none(raw / "model_versions.json") or {},
        "names_missing": sorted(names.missing),
        "names_file_present": names.names_file_present,
        "korean_name_missing": sorted(names.ko_missing),
        "reaction_classes_missing": sorted(names.missing_classes),
    }
    (root / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    tables = root / "tables"
    tables.mkdir(exist_ok=True)

    write_csv(tables / "route_steps.csv",
              ["forward_step", "id", "reaction_class_ko", "reactants", "product",
               "policy_probability", "aizynth_template_label", "reactant_stock"],
              [[s["forward_step"], s["id"], s["reaction_class_ko"] or "미확인",
                " + ".join(label(r) for r in s["reactants"]),
                " + ".join(label(p) for p in s["products"]),
                s["policy_probability"], s["template_label"],
                "; ".join("%s: %s" % (label(r), r["stock"]) for r in s["reactants"])]
               for s in route["steps"]])

    rows = []
    for s in route["steps"]:
        c = conditions["per_step"][s["id"]]
        if c["askcos"]:
            for a in c["askcos"]:
                rows.append([s["forward_step"], "ASKCOS", a["rank"],
                             " + ".join(label(x) for x in a["components"]),
                             "" if a["temperature_C"] is None else "%.2f" % a["temperature_C"],
                             "" if a["score"] is None else "%.5f" % a["score"],
                             " ".join(a["review_flags"])])
        else:
            rows.append([s["forward_step"], "ASKCOS", "", "실행하지 않음", "", "",
                         conditions["models"]["askcos"].get("detail", "")])
        if c["parrot"]:
            for p in c["parrot"]:
                comps = ", ".join("%s: %s" % (k, label(v)) for k, v in p["slots"].items())
                rows.append([s["forward_step"], "Parrot", p["rank"], comps, "",
                             "" if p["score"] is None else "%g" % p["score"], ""])
        else:
            rows.append([s["forward_step"], "Parrot", "", "실행하지 않음", "", "",
                         conditions["models"]["parrot"].get("detail", "")])
    write_csv(tables / "conditions_top3.csv",
              ["forward_step", "model", "rank", "components", "temperature_C", "score",
               "review_flags"], rows)

    def fmt(v, spec="%.2f"):
        return "" if v is None else spec % v

    write_csv(tables / "yields.csv",
              ["forward_step", "id", "yieldbert_raw_percent", "drfp_raw_percent",
               "drfp_tree_std_pp", "yieldbert_reaction_type_in_domain",
               "yieldbert_input_schema_match", "yieldbert_applicable", "drfp_applicable",
               "reported_yield_percent"],
              [[s["forward_step"], s["id"],
                fmt(yields["per_step"][s["id"]]["yieldbert_raw_percent"]),
                fmt(yields["per_step"][s["id"]]["drfp_raw_percent"]),
                fmt(yields["per_step"][s["id"]]["drfp_tree_std_pp"]),
                yields["per_step"][s["id"]]["yieldbert_reaction_type_in_domain"],
                yields["per_step"][s["id"]]["yieldbert_input_schema_match"],
                yields["per_step"][s["id"]]["applicable"]["yieldbert"],
                yields["per_step"][s["id"]]["applicable"]["drfp"],
                "예측하지 못함" if yields["per_step"][s["id"]]["reported_yield_percent"] is None
                else yields["per_step"][s["id"]]["reported_yield_percent"]]
               for s in route["steps"]])

    chk = yields["checks"]
    mrows = []
    yb = chk["yieldbert"]
    if yb["status"] == "success":
        mrows.append(["Yield-BERT", "held-out 반응 수", yb["held_out_samples"]])
        mrows.append(["Yield-BERT", "held-out MAE(%p)", fmt(yb["held_out_mae_pp"])])
        mrows.append(["Yield-BERT", "held-out RMSE(%p)", fmt(yb["held_out_rmse_pp"])])
        mrows.append(["Yield-BERT", "held-out R²", fmt(yb["held_out_r2"], "%.4f")])
        for c in yb["in_domain_controls"]:
            mrows.append(["Yield-BERT", "대조 %s: 실측 / 예측 / 절대 오차(%%p)" % c["label"],
                          "%.2f / %.2f / %.2f" % (c["true_percent"], c["predicted_percent"],
                                                  c["abs_error_pp"])])
        mrows.append(["Yield-BERT", "순위가 뒤바뀐 쌍",
                      ", ".join("-".join(p) for p in yb["rank_flips"]) or "없음"])
        mrows.append(["Yield-BERT", "경로에서 적용 가능한 단계 수", yb["applicable_route_step_count"]])
    else:
        mrows.append(["Yield-BERT", "실행 상태", yb["status"]])

    d = chk["drfp_random_forest"]
    if d["status"] == "success":
        mrows += [["DRFP + 랜덤 포레스트", "학습+검증 반응 수", d["train_plus_validation_samples"]],
                  ["DRFP + 랜덤 포레스트", "시험 반응 수", d["test_samples"]],
                  ["DRFP + 랜덤 포레스트", "MAE(%p)", fmt(d["mae_pp"])],
                  ["DRFP + 랜덤 포레스트", "RMSE(%p)", fmt(d["rmse_pp"])],
                  ["DRFP + 랜덤 포레스트", "R²", fmt(d["r2"], "%.4f")],
                  ["DRFP + 랜덤 포레스트", "평균 예측 기준 MAE(%p)", fmt(d["mean_baseline_mae_pp"])]]
        aud = d.get("dataset_audit")
        if aud:
            mrows += [["DRFP 데이터 점검", "원본 행 수 / 고유 반응 수",
                       "%s / %s" % (aud["source_rows"], aud["unique_reaction_smiles"])],
                      ["DRFP 데이터 점검", "학습·시험에 함께 나오는 반응 수",
                       aud["reaction_smiles_overlap_train_test"]],
                      ["DRFP 데이터 점검", "시험 행 가운데 학습에도 있는 반응의 행 수",
                       aud["test_rows_whose_reaction_appears_in_train"]],
                      ["DRFP 데이터 점검", "같은 반응의 수율 표준편차 평균(%p)",
                       fmt(aud["repeated_reaction_mean_std_pp"])],
                      ["DRFP 데이터 점검", "같은 반응의 수율 최대 폭(%p)",
                       fmt(aud["repeated_reaction_max_range_pp"])]]
    else:
        mrows.append(["DRFP + 랜덤 포레스트", "실행 상태", d["status"]])
    write_csv(tables / "model_checks.csv", ["model", "check", "value"], mrows)

    print("summary.json, tables/ 생성:", root)
    print("  경로 단계 %d개, 조건 모델 상태 %s, 수율 보고 가능 %s"
          % (len(route["steps"]),
             {k: v["status"] for k, v in conditions["models"].items()},
             yields["reported_yield_available"]))
    if names.missing:
        print("names.json 에 없는 화합물(이름을 만들지 않았다):", ", ".join(sorted(names.missing)))
    if names.missing_classes:
        print("names.json 에 없는 반응 유형:", ", ".join(sorted(names.missing_classes)))


if __name__ == "__main__":
    main()
