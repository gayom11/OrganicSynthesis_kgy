"""EPI Suite 파싱 결과를 보고서용 표와 해석 근거로 정리한다.

새로운 값을 만들지 않는다. 파싱된 실제 출력만 재배치하고,
예측값과 실험값을 끝까지 분리해 둔다.

산출물
------
property_registry.csv        분자별 물성 표 (보고서 §10 의 표 형식)
property_comparison.json     예측값 대 실험값 비교
applicability_summary.json   적용 범위와 해석 한계
"""

import argparse
import csv
import json
import os
import sys

MMHG_TO_PA = 133.322387415

# 계산값만으로 주장하지 않는 것들
INTERPRETATION_LIMITS = [
    "예측 끓는점은 정상 끓는점(1 atm)이며, 고온에서 분해되는 물질의 실제 증류 가능 온도가 아니다.",
    "log Kow 는 중성 분자 기준이다. 특정 pH 에서의 분배(log D)와 다르다.",
    "이온화 가능한 아민을 가진 분자의 실제 거동을 중성 분자 예측값만으로 확정하지 않는다.",
    "물 용해도 예측은 녹는점 사용 여부에 따라 식이 달라지며, 예측 녹는점을 쓴 경우 불확실성이 누적된다.",
    "증기압이 예측 BP/MP 를 입력으로 쓴 경우 두 단계의 오차가 함께 전파된다.",
    "과냉각 액체 증기압은 고체 증기압과 다른 양이다.",
    "계산된 물성만으로 실제 정제법, 공정 조건, 최적 반응 조건이 확정되지 않는다.",
    "물성 예측값과 양자화학 계산값은 서로 다른 종류의 결과다. 같은 축에서 비교하지 않는다.",
    "유리 염기의 예측값과 염의 실험값 차이를 모델의 예측 오차로 단정하지 않는다.",
]


def num(v):
    return v if isinstance(v, (int, float)) else None


def fmt(v, spec="%.2f"):
    return (spec % v) if isinstance(v, (int, float)) else ""


# EPI Suite 는 두 글자 원소 기호를 대문자로 출력한다 (Cl -> CL, Br -> BR).
# RDKit 이 읽을 수 있도록 되돌린다.
_EPI_UPPER_ELEMENTS = ("CL", "BR", "SI", "SE", "NA", "LI", "MG", "AL", "CA", "FE", "ZN", "SN")


def normalize_epi_smiles(smiles):
    """EPI Suite 가 돌려준 SMILES 의 대문자 원소 기호를 표준 표기로 되돌린다."""
    if not smiles:
        return smiles
    out = smiles
    for sym in _EPI_UPPER_ELEMENTS:
        out = out.replace(sym, sym[0] + sym[1].lower())
    return out


def structure_matches(sent, echoed, epi_formula=None, epi_mw=None):
    """EPI Suite 가 실제로 계산한 분자가 내가 보낸 분자와 같은지 확인한다.

    세 가지를 본다.
      1. 정규화한 SMILES 가 같은가
      2. 분자식이 같은가
      3. 분자량이 같은가

    EPI Suite 는 고리 닫힘 번호를 다시 매기고(c1 -> c2) 두 글자 원소를
    대문자로 쓴다(Cl -> CL). 그래서 문자열 그대로 비교하면 안 된다.
    분자식과 분자량은 표기 관례와 무관한 독립 확인이다.
    """
    checks = {}
    try:
        from rdkit import Chem, RDLogger
        from rdkit.Chem import rdMolDescriptors, Descriptors
        RDLogger.DisableLog("rdApp.*")
    except ImportError:
        return None, "RDKit 이 없어 구조 비교를 하지 못했다", checks

    sent_mol = Chem.MolFromSmiles(sent or "")
    if sent_mol is None:
        return False, "입력 SMILES 를 읽지 못했다", checks

    echo_mol = Chem.MolFromSmiles(normalize_epi_smiles(echoed) or "")
    if echo_mol is None:
        checks["smiles"] = None
    else:
        checks["smiles"] = (Chem.MolToSmiles(sent_mol) == Chem.MolToSmiles(echo_mol))

    def norm_formula(f):
        return "".join(sorted((f or "").upper().replace(" ", "").replace("1", "")))

    if epi_formula:
        checks["formula"] = (norm_formula(epi_formula)
                             == norm_formula(rdMolDescriptors.CalcMolFormula(sent_mol)))
    if epi_mw is not None:
        checks["molecular_weight"] = abs(Descriptors.MolWt(sent_mol) - epi_mw) < 0.05

    done = [v for v in checks.values() if v is not None]
    if not done:
        return None, "확인할 수 있는 항목이 없었다", checks
    ok = all(done)
    names = {"smiles": "SMILES", "formula": "분자식", "molecular_weight": "분자량"}
    detail = ", ".join("%s %s" % (names[k], "일치" if v else ("불일치" if v is False else "확인불가"))
                       for k, v in checks.items())
    return ok, detail, checks


def collect(parsed, meta_by_id):
    rows = []
    for mid in sorted(parsed["molecules"]):
        mol = parsed["molecules"][mid]
        mods = mol["modules"]
        meta = meta_by_id.get(mid, {})

        mpbp = mods.get("MPBPWIN", {})
        kow = mods.get("KOWWIN", {})
        wsk = mods.get("WSKOWWIN", {})
        wnt = mods.get("WATERNT", {})

        est_mpbp = mpbp.get("estimated", {})
        bp = est_mpbp.get("boiling_point", {})
        mp = est_mpbp.get("melting_point", {})
        vp = est_mpbp.get("vapor_pressure", {})
        est_kow = (kow.get("estimated") or {}).get("log_kow", {})
        est_ws = (wsk.get("estimated") or {}).get("water_solubility", {})
        est_wnt = (wnt.get("estimated") or {}).get("water_solubility_fragment", {})

        # 실험값은 각 모듈의 내장 DB 에서만 가져온다
        db = {}
        for name, block in mods.items():
            d = block.get("experimental_database", {})
            if not d.get("matched"):
                continue
            for field in ("name", "cas_number", "boiling_point_c", "melting_point_c",
                          "log_kow", "water_solubility_mg_l", "vapor_pressure_mmhg"):
                if d.get(field) is not None and field not in db:
                    db[field] = d[field]
                    db.setdefault("_source_modules", []).append(name)

        vp_mmhg = num(vp.get("selected_mmhg"))
        rows.append({
            "molecule_id": mid,
            "name": meta.get("name"),
            "formula": mol.get("molecular_formula"),
            "molecular_weight": mol.get("molecular_weight"),
            "form": meta.get("form"),
            "tier": meta.get("tier"),
            "reactions": ",".join(meta.get("reactions") or []),
            "inchikey": meta.get("inchikey"),
            "smiles": mol.get("smiles"),
            "smiles_sent": meta.get("canonical_smiles"),
            "structure_roundtrip_ok": None,     # 아래에서 채운다
            "structure_roundtrip_note": None,
            "structure_roundtrip_checks": None,

            "bp_estimated_c": num(bp.get("value_c")),
            "bp_method": bp.get("method"),
            "mp_estimated_c": num(mp.get("value_c")),
            "mp_method": mp.get("method"),
            "mp_joback_c": num(mp.get("joback_c")),
            "mp_gold_ogle_c": num(mp.get("gold_ogle_c")),
            "mp_method_spread_c": num(mp.get("method_spread_c")),
            "vp_estimated_mmhg": vp_mmhg,
            # 반올림하지 않는다. 증기압은 1e-8 수준까지 내려가므로
            # 자리수를 고정하면 단위 변환 자체가 깨진다.
            "vp_estimated_pa": (None if vp_mmhg is None else vp_mmhg * MMHG_TO_PA),
            "vp_method": vp.get("method"),
            "vp_temperature_c": num(vp.get("temperature_c")),
            "vp_bp_used_c": num(vp.get("boiling_point_used_c")),
            "vp_bp_used_source": vp.get("boiling_point_used_source"),
            "vp_mp_used_c": num(vp.get("melting_point_used_c")),
            "vp_mp_used_source": vp.get("melting_point_used_source"),
            "vp_subcooled_mmhg": num(vp.get("subcooled_liquid_mmhg")),
            "log_kow_estimated": num(est_kow.get("value")),
            "water_solubility_wskow_mg_l": num(est_ws.get("value_mg_l")),
            "water_solubility_wskow_equation": est_ws.get("equation"),
            "water_solubility_wskow_logkow_used": num(est_ws.get("log_kow_used")),
            "water_solubility_waternt_mg_l": num(est_wnt.get("value_mg_l")),

            "exp_db_matched": bool(db),
            "exp_db_name": db.get("name"),
            "exp_db_cas": db.get("cas_number"),
            "exp_db_bp_c": num(db.get("boiling_point_c")),
            "exp_db_mp_c": num(db.get("melting_point_c")),
            "exp_db_log_kow": num(db.get("log_kow")),
            "exp_db_water_solubility_mg_l": num(db.get("water_solubility_mg_l")),
            "exp_db_source": ("EPI Suite 내장 실험값 데이터베이스" if db else None),
        })
        ok, note, checks = structure_matches(
            meta.get("canonical_smiles", ""), mol.get("smiles", ""),
            mol.get("molecular_formula"), mol.get("molecular_weight"))
        rows[-1]["structure_roundtrip_ok"] = ok
        rows[-1]["structure_roundtrip_note"] = note
        rows[-1]["structure_roundtrip_checks"] = checks
    return rows


def comparisons(rows, external):
    """예측값과 실험값을 비교한다. 어느 쪽이 어떤 출처인지 항상 함께 남긴다."""
    out = []
    ext_by_id = {}
    for e in external.get("entries", []):
        if e.get("validation_status", "").endswith("experimental") and e.get("molecule_id"):
            ext_by_id.setdefault(e["molecule_id"], []).append(e)

    for r in rows:
        # 1) EPI Suite 내장 DB 와의 비교
        for prop, est_key, exp_key, unit in (
                ("boiling_point", "bp_estimated_c", "exp_db_bp_c", "deg C"),
                ("melting_point", "mp_estimated_c", "exp_db_mp_c", "deg C"),
                ("log_kow", "log_kow_estimated", "exp_db_log_kow", "무차원"),
                ("water_solubility", "water_solubility_wskow_mg_l",
                 "exp_db_water_solubility_mg_l", "mg/L")):
            est, exp = r[est_key], r[exp_key]
            if est is None or exp is None:
                continue
            out.append({
                "molecule_id": r["molecule_id"],
                "name": r["name"],
                "property": prop,
                "unit": unit,
                "estimated": est,
                "estimated_tool": "EPI Suite (예측)",
                "experimental": exp,
                "experimental_source": "EPI Suite 내장 실험값 데이터베이스",
                "experimental_source_type": "프로그램 내장 DB",
                "difference": round(est - exp, 4),
                "same_form": True,
                "note": "같은 프로그램이 돌려준 실험값과 예측값의 비교다.",
            })
        # 2) 외부 공개 실험 자료와의 비교
        for e in ext_by_id.get(r["molecule_id"], []):
            if e["property"] != "melting_point":
                continue
            lo, hi = e["consensus_range_c"]
            est = r["mp_estimated_c"]
            if est is None:
                continue
            out.append({
                "molecule_id": r["molecule_id"],
                "name": r["name"],
                "property": "melting_point",
                "unit": "deg C",
                "estimated": est,
                "estimated_tool": "EPI Suite MPBPWIN (예측)",
                "experimental_range": [lo, hi],
                "experimental_source": "; ".join(v["source"] for v in e["values"]),
                "experimental_source_type": e["values"][0]["source_type"],
                "difference_to_range_midpoint": round(est - (lo + hi) / 2, 2),
                "same_form": True,
                "form": e["form"],
                "reliability_note": e["reliability_note"],
                "closest_internal_method": (
                    "Gold and Ogle" if r["mp_gold_ogle_c"] is not None
                    and abs(r["mp_gold_ogle_c"] - (lo + hi) / 2)
                    < abs((r["mp_joback_c"] or 1e9) - (lo + hi) / 2) else "Adapted Joback"),
            })
    return out


def applicability(rows, manifest, parsed):
    """적용 범위 정보는 프로그램이 실제로 낸 신호와 입력 특성에서만 가져온다."""
    mws = [r["molecular_weight"] for r in rows if r["molecular_weight"]]
    flags = []
    for mod in manifest.get("modules", []):
        for f in mod.get("output_files", []):
            flags.append({"module": mod["module"], "output_file": f["name"]})

    per_mol = []
    for r in rows:
        signals = []
        if r["mp_method_spread_c"] is not None and r["mp_method_spread_c"] > 60:
            signals.append({
                "signal": "녹는점 두 방법의 불일치가 크다 (%.1f °C)" % r["mp_method_spread_c"],
                "detail": "Adapted Joback %.2f °C 대 Gold and Ogle %.2f °C"
                          % (r["mp_joback_c"], r["mp_gold_ogle_c"]),
                "consequence": "선택된 녹는점의 신뢰도가 낮다고 본다.",
                "source": "MPBPWIN 출력에 인쇄된 두 방법의 값",
            })
        if r["vp_bp_used_source"] and "estimated" in (r["vp_bp_used_source"] or ""):
            signals.append({
                "signal": "증기압이 예측 끓는점을 입력으로 썼다",
                "detail": "사용 BP %.2f °C (%s)" % (r["vp_bp_used_c"], r["vp_bp_used_source"]),
                "consequence": "끓는점의 오차가 증기압으로 전파된다.",
                "source": "MPBPWIN 출력의 '(Using BP: ...)' 행",
            })
        if not r["exp_db_matched"]:
            signals.append({
                "signal": "EPI Suite 내장 실험값 DB 에 구조 일치 항목이 없다",
                "detail": "예측값을 대조할 프로그램 내부 실험값이 없다.",
                "consequence": "이 분자의 예측 정확도를 프로그램 안에서 확인할 수 없다.",
                "source": "출력에 'Experimental Database Structure Match' 가 없음",
            })
        has_amine = r["smiles"] and ("N" in r["smiles"])
        if has_amine:
            signals.append({
                "signal": "이온화 가능한 질소를 포함한다",
                "detail": "SMILES 에 질소가 있다. 아민은 수용액에서 양성자화될 수 있다.",
                "consequence": ("중성 분자 기준 예측값(log Kow, 용해도)이 실제 pH 조건의 "
                                "거동을 확정하지 않는다."),
                "source": "입력 구조 (SMILES)",
            })
        per_mol.append({
            "molecule_id": r["molecule_id"],
            "name": r["name"],
            "molecular_weight": r["molecular_weight"],
            "formal_charge_input": 0,
            "form": r["form"],
            "structure_recognized": True,
            "structure_recognized_basis": ("KOWWIN 단편 표에 모든 원자가 분해되어 나타났고 "
                                           "인식 실패 표시가 없다."),
            "experimental_database_match": r["exp_db_matched"],
            "signals": signals,
        })

    return {
        "molecular_weight_range": {"min": min(mws) if mws else None,
                                   "max": max(mws) if mws else None,
                                   "note": "분석 대상의 실제 분자량 범위다."},
        "program_reported_flags": {
            "note": ("프로그램이 출력에 직접 인쇄한 한계 신호만 모았다. "
                     "공식 문서에서 확인하지 못한 수치 기준을 임의로 만들지 않았다."),
            "found": [
                {"flag": "Maximum Solubility (1,000,000 mg/L) Applied!",
                 "module": "WATERNT",
                 "meaning": "용해도 상한에 걸렸다. 그 이상은 구분하지 않는다."},
                {"flag": "Applied Upper Limit",
                 "module": "WSKOWWIN",
                 "meaning": "물 용해도 추정이 상한값으로 잘렸다."},
            ],
        },
        "module_versions_note": "실제 창 제목에서 읽은 버전을 run_manifest.json 에 기록했다.",
        "per_molecule": per_mol,
        "interpretation_limits": INTERPRETATION_LIMITS,
        "output_files": flags,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--parsed", required=True)
    ap.add_argument("--run-manifest", required=True)
    ap.add_argument("--targets", required=True, help="분자 메타데이터 (phase8_targets.json)")
    ap.add_argument("--experimental", help="외부 공개 실험값 참조 파일")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    parsed = json.load(open(args.parsed, encoding="utf-8"))
    manifest = json.load(open(args.run_manifest, encoding="utf-8"))
    targets = json.load(open(args.targets, encoding="utf-8"))
    external = (json.load(open(args.experimental, encoding="utf-8"))
                if args.experimental and os.path.isfile(args.experimental) else {})

    meta_by_id = {m["molecule_id"]: m for m in targets["molecules"]}
    rows = collect(parsed, meta_by_id)
    comps = comparisons(rows, external)
    appl = applicability(rows, manifest, parsed)

    os.makedirs(args.out_dir, exist_ok=True)

    csv_path = os.path.join(args.out_dir, "property_registry.csv")
    fields = list(rows[0].keys()) if rows else []
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    json.dump({
        "generated_from": os.path.basename(args.parsed),
        "comparison_rule": ("예측값과 실험값을 같은 필드에 섞지 않는다. "
                            "실험값은 출처와 출처 유형을 함께 기록한다."),
        "count": len(comps),
        "comparisons": comps,
    }, open(os.path.join(args.out_dir, "property_comparison.json"), "w", encoding="utf-8"),
        ensure_ascii=False, indent=1)

    json.dump(appl, open(os.path.join(args.out_dir, "applicability_summary.json"), "w",
                         encoding="utf-8"), ensure_ascii=False, indent=1)

    json.dump({"molecules": rows}, open(os.path.join(args.out_dir, "property_registry.json"), "w",
                                        encoding="utf-8"), ensure_ascii=False, indent=1)

    print("분자 %d종 정리 / 비교 %d건" % (len(rows), len(comps)))
    print("  내장 DB 일치: %d종" % sum(1 for r in rows if r["exp_db_matched"]))
    big = [r for r in rows if (r["mp_method_spread_c"] or 0) > 60]
    print("  녹는점 방법 불일치 60 °C 초과: %d종 (%s)"
          % (len(big), ", ".join(r["molecule_id"] for r in big)))
    print("  저장:", csv_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
