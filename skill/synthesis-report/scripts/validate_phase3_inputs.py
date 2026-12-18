# -*- coding: utf-8 -*-
"""Phase 3 조건 예측 입력을 검증한다 (Phase 3 §4, §5).

phase3_reaction_list.json 의 고유 반응을 읽어 다음을 가른다.

  valid_for_model      모델에 그대로 넣을 수 있다
  needs_normalization  표기를 정규화하면 넣을 수 있다
  invalid_structure    구조를 해석할 수 없다
  incompatible_format  모델 입력 형식과 맞지 않는다
  reusable             Phase 1 결과를 재사용할 수 있다

원본 reaction SMILES 는 그대로 두고, 모델 입력용 값은 따로 저장한다.
원자 매핑이나 반응 방향을 바꾸지 않는다.

출력: phase3_input_validation.json / .csv
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

# Phase 1 에서 실제로 성공한 설정. 재사용 호환성 판정의 기준이다.
PHASE1_INFERENCE = OrderedDict([
    ("model_name", "Parrot"),
    ("repository", "https://github.com/wangxr0526/Parrot"),
    ("checkpoint", "outputs/Parrot_train_in_USPTO_Condition_enhance"),
    ("config", "configs/config_inference_use_uspto.yaml"),
    ("device", "cpu"),
    ("use_temperature", False),
])


def model_input_smiles(rxn_smiles):
    """모델에 넣을 반응 SMILES 를 만든다.

    Parrot 은 원자 매핑이 없는 반응물>>생성물 형식을 받는다. 원본은 건드리지
    않고 매핑만 지운 값을 따로 돌려준다. 구조를 해석할 수 없으면 None 이다.
    """
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    if not rxn_smiles or ">>" not in rxn_smiles:
        return None, "반응 SMILES 형식이 아니다 ('>>' 없음)"
    left, right = rxn_smiles.split(">>", 1)
    left = left.split(">")[0]

    def side(text):
        parts = []
        for piece in text.split("."):
            piece = piece.strip()
            if not piece:
                continue
            mol = Chem.MolFromSmiles(piece)
            if mol is None:
                return None, piece
            for a in mol.GetAtoms():
                a.SetAtomMapNum(0)
            parts.append(Chem.MolToSmiles(mol))
        return parts, None

    lp, bad = side(left)
    if lp is None:
        return None, "반응물 구조를 해석할 수 없다: %s" % bad
    rp, bad = side(right)
    if rp is None:
        return None, "생성물 구조를 해석할 수 없다: %s" % bad
    if not lp or not rp:
        return None, "반응물 또는 생성물이 비어 있다"
    # 반응물 순서는 모델 입력에서 의미가 없으므로 정렬해 재현성을 높인다.
    return "%s>>%s" % (".".join(sorted(lp)), ".".join(sorted(rp))), None


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="Phase 3 입력 검증")
    ap.add_argument("--input-dir", required=True,
                    help="route_analysis 를 포함한 결과 폴더")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--phase1-dir", default=None,
                    help="Phase 1 결과 폴더 (재사용 가능성 확인용)")
    args = ap.parse_args(argv)

    ra = os.path.join(args.input_dir, "route_analysis")
    lst = R.read_json(os.path.join(ra, "phase3_reaction_list.json"))
    uniq = R.read_json(os.path.join(ra, "unique_routes.json"))
    pareto = R.read_json_or_none(os.path.join(ra, "pareto_analysis.json")) or {}
    sel = R.read_json_or_none(os.path.join(ra, "selected_routes.json")) or {}
    pareto_ids = set(pareto.get("pareto_front_route_ids") or [])
    primary = (sel.get("primary_route") or {}).get("route_id")

    # 반응 -> 경로 연결
    routes_of = {}
    for rt in uniq["routes"]:
        for st in rt["reactions"]:
            rid = st.get("reaction_id")
            if rid:
                routes_of.setdefault(rid, []).append(rt["route_id"])

    # Phase 1 재사용 후보 확인
    p1_dir = args.phase1_dir or args.input_dir
    p1_status = R.read_json_or_none(os.path.join(p1_dir, "raw",
                                                 "parrot_status.json"))
    p1_ok = bool(p1_status and p1_status.get("status") == "success")
    p1_compat = OrderedDict()
    if p1_status:
        for key, want in (("checkpoint", PHASE1_INFERENCE["checkpoint"]),
                          ("config", PHASE1_INFERENCE["config"]),
                          ("device", PHASE1_INFERENCE["device"])):
            p1_compat[key] = OrderedDict([
                ("expected", want), ("found", p1_status.get(key)),
                ("match", p1_status.get(key) == want)])
        p1_compat["use_temperature"] = OrderedDict([
            ("expected", False), ("found", p1_status.get("use_temperature")),
            ("match", p1_status.get("use_temperature") is False)])
        p1_compat["returncode_zero"] = OrderedDict([
            ("expected", 0), ("found", p1_status.get("returncode")),
            ("match", p1_status.get("returncode") == 0)])
    all_compat = bool(p1_compat) and all(v["match"] for v in p1_compat.values())

    # Phase 1 출력이 실제로 있는 반응인지 확인한다
    p1_rows = {}
    praw = os.path.join(p1_dir, "raw", "parrot_raw.csv")
    if os.path.exists(praw):
        import csv as _csv
        with open(praw, encoding="utf-8-sig", newline="") as fh:
            cur = None
            for row in _csv.DictReader(fh):
                key = (row.get("rxn_smiles") or "").strip()
                if key:
                    cur = R.canonical_reaction_smiles(key) or key
                    p1_rows.setdefault(cur, [])
                if cur is not None:
                    p1_rows[cur].append(row)

    records = []
    for item in lst["reactions"]:
        rid = item["reaction_id"]
        original = item["forward_reaction_smiles"]
        mi, err = model_input_smiles(original)

        rec = OrderedDict()
        rec["reaction_id"] = rid
        rec["reuse_key"] = item["reuse_key"]
        rec["original_reaction_smiles"] = original
        rec["model_input_smiles"] = mi
        rec["input_changed_by_normalization"] = (mi is not None
                                                 and mi != original)
        rec["reaction_class"] = item["reaction_class"]
        rec["named_reaction_candidate"] = item.get("named_reaction_candidate")
        rec["named_reaction_is_candidate_only"] = True
        rec["classification_confidence"] = item.get("reaction_class") and \
            item.get("classification_confidence")
        rec["leaving_group"] = item.get("leaving_group")
        rec["atom_mapping_available"] = item.get("atom_mapping_available")
        rec["associated_route_ids"] = routes_of.get(rid, [])
        rec["used_in_route_count"] = item.get("used_in_route_count")
        rec["used_in_selected_route"] = item.get("used_in_selected_route")
        rec["in_primary_route"] = primary in routes_of.get(rid, [])
        rec["in_pareto_route"] = bool(set(routes_of.get(rid, [])) & pareto_ids)
        rec["priority_rank"] = None            # 아래에서 채운다
        rec["reactant_count"] = (len(item.get("reactants") or []))
        rec["review_aspects"] = item.get("review_aspects")

        # --- 재사용 판정 ---------------------------------------------
        reuse = OrderedDict()
        key = item["reuse_key"]
        has_p1 = bool(item.get("phase1_condition_prediction_exists"))
        output_present = key in p1_rows and len(p1_rows[key]) > 0
        # 재사용 가능 여부는 '실제 모델 출력이 있는가' 로 판정한다.
        # 목록의 표시값은 참고로만 두고, 다르면 그 사실을 기록한다.
        reuse["list_flag_says_exists"] = has_p1
        reuse["phase1_output_rows_found"] = len(p1_rows.get(key, []))
        reuse["inference_run_succeeded"] = p1_ok
        reuse["inference_config_compatible"] = all_compat
        reuse["reuse_key_matches_real_output"] = output_present
        reuse["list_flag_disagrees_with_output"] = (has_p1 != output_present)
        reuse["eligible"] = bool(output_present and p1_ok and all_compat)
        if not reuse["eligible"]:
            why = []
            if not output_present:
                why.append("이 반응에 대한 실제 조건 예측 출력이 없다")
            if has_p1 and not output_present:
                why.append("목록은 예측이 있다고 표시했으나 실제 출력을 "
                           "찾지 못했다 (목록 표시 오류)")
            if not p1_ok:
                why.append("Phase 1 실행 상태가 success 가 아니다")
            if not all_compat:
                why.append("추론 설정이 현재 기준과 호환되지 않는다")
            reuse["not_eligible_reasons"] = why
        rec["reuse"] = reuse

        # --- 상태 결정 -----------------------------------------------
        if reuse["eligible"]:
            rec["input_status"] = "reusable"
            rec["input_status_reason"] = ("Phase 1 에서 같은 반응을 같은 "
                                          "체크포인트·설정으로 추론한 결과가 있다")
        elif mi is None:
            rec["input_status"] = "invalid_structure"
            rec["input_status_reason"] = err
        elif rec["input_changed_by_normalization"]:
            rec["input_status"] = "needs_normalization"
            rec["input_status_reason"] = ("원본 표기를 모델 입력용으로 정규화했다 "
                                          "(원자 매핑 제거·정규 SMILES). 원본은 "
                                          "그대로 보존한다")
        else:
            rec["input_status"] = "valid_for_model"
            rec["input_status_reason"] = "원본을 그대로 모델에 넣을 수 있다"
        records.append(rec)

    # 우선순위: 대표 경로 > Pareto 경로 > 공유 경로 수 > ID
    order = sorted(records, key=lambda r: (
        not r["in_primary_route"], not r["in_pareto_route"],
        -(r["used_in_route_count"] or 0), r["reaction_id"]))
    for i, r in enumerate(order, 1):
        r["priority_rank"] = i

    counts = Counter(r["input_status"] for r in records)
    doc = OrderedDict()
    doc["generated_at"] = R.utc_now()
    doc["source_file"] = "route_analysis/phase3_reaction_list.json"
    doc["reaction_count"] = len(records)
    doc["declared_reaction_count"] = lst["reaction_count"]
    doc["count_matches_source"] = len(records) == lst["reaction_count"]
    doc["status_counts"] = OrderedDict(sorted(counts.items()))
    doc["reusable_count"] = counts.get("reusable", 0)
    doc["to_infer_count"] = sum(v for k, v in counts.items()
                                if k in ("valid_for_model",
                                         "needs_normalization"))
    doc["blocked_count"] = sum(v for k, v in counts.items()
                               if k in ("invalid_structure",
                                        "incompatible_format"))
    doc["declared_reuse_count"] = lst.get("reuse_from_phase1_count")
    doc["declared_to_run_count"] = lst.get("to_run_count")
    doc["reuse_count_matches_declaration"] = (
        doc["reusable_count"] == lst.get("reuse_from_phase1_count"))
    doc["to_run_count_matches_declaration"] = (
        doc["to_infer_count"] + doc["blocked_count"]
        == lst.get("to_run_count"))
    doc["count_identity_expression"] = (
        "%d (고유 반응) = %d (재사용) + %d (신규 추론 대상) + %d (입력 차단)"
        % (len(records), doc["reusable_count"], doc["to_infer_count"],
           doc["blocked_count"]))
    doc["count_identity_holds"] = (
        len(records) == doc["reusable_count"] + doc["to_infer_count"]
        + doc["blocked_count"])
    doc["phase1_inference"] = PHASE1_INFERENCE
    doc["phase1_compatibility_checks"] = p1_compat
    doc["phase1_compatible"] = all_compat
    doc["normalization_note"] = (
        "모델 입력용 SMILES 는 원자 매핑을 지우고 성분을 정규 SMILES 로 바꾼 뒤 "
        "반응물 순서를 정렬한 값이다. 반응 방향은 바꾸지 않았다. "
        "원본은 original_reaction_smiles 에 그대로 있다.")
    doc["unique_model_input_count"] = len(
        {r["model_input_smiles"] for r in records if r["model_input_smiles"]})
    doc["reactions"] = records
    # 다른 Phase 3 모듈과 같은 규약을 쓴다: --output-dir 은
    # condition_prediction 폴더이고, 분석 산출물은 그 아래 analysis/ 에 둔다.
    adir = os.path.join(args.output_dir, "analysis")
    os.makedirs(adir, exist_ok=True)
    R.write_json(os.path.join(adir, "phase3_input_validation.json"), doc)

    cols = ["reaction_id", "priority_rank", "input_status", "reaction_class",
            "named_reaction_candidate", "used_in_route_count",
            "in_primary_route", "in_pareto_route",
            "input_changed_by_normalization", "atom_mapping_available",
            "original_reaction_smiles", "model_input_smiles",
            "input_status_reason"]
    R.write_csv(os.path.join(adir, "phase3_input_validation.csv"),
                [OrderedDict((c, r.get(c)) for c in cols) for r in records])

    print("고유 반응 %d종 입력 검증." % len(records))
    for k, v in sorted(counts.items()):
        print("  %-20s %d" % (k, v))
    print("  집계 항등식: %s -> %s" % (doc["count_identity_expression"],
                                   "성립" if doc["count_identity_holds"]
                                   else "불성립"))
    print("  Phase 1 설정 호환: %s" % ("예" if all_compat else "아니오"))
    print("  서로 다른 모델 입력 %d개 (고유 반응 %d종)"
          % (doc["unique_model_input_count"], len(records)))
    if not doc["reuse_count_matches_declaration"]:
        print("  주의: 재사용 수가 목록 선언값(%s)과 다르다 -> %d"
              % (lst.get("reuse_from_phase1_count"), doc["reusable_count"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
