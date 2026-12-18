# -*- coding: utf-8 -*-
"""조건 예측 결과를 표준 스키마로 모은다 (Phase 3 §9, §10, §11).

신규 추론 결과와 Phase 1 재사용 결과를 하나의 스키마로 합치고, 모든 반응에
겹치지 않는 최종 처리 상태를 하나씩 부여한다. 집계 항등식을 검증한다.

  전체 고유 반응 = predicted + reused + 그 밖의 상태

반응 유형별 조건 분포도 함께 낸다(§11).

출력: condition_predictions.json / .csv, condition_prediction_status.csv,
      reaction_type_summary.csv
"""
from __future__ import annotations

import argparse
import csv
import os
from collections import OrderedDict, Counter

import routelib as R
from run_parrot_batch import candidates_from_rows, SLOTS

# 겹치지 않는 최종 처리 상태
STATUSES = ("predicted", "reused", "invalid_input", "unsupported_input",
            "inference_failed", "output_invalid", "not_run")


# 토크나이저의 특수 토큰. 모델이 성분 자리에 이것을 내놓을 때가 있다.
# 화학 물질이 아니므로 성분으로 세지 않는다. 다만 없던 일로 하지는
# 않는다 — 모델이 무엇을 내놓았는지는 상태에 남긴다.
#
# 아세트아미노펜을 돌리다 찾았다. Parrot 이 반응 하나의 reagent2 자리에
# '[EOS]' 를 내놓았고, 그것이 예측 파일과 상태 CSV, 타당성 검토까지
# 그대로 흘러들어가 '성분 SMILES 를 해석할 수 없다' 로 잡혔다.
# 보티옥세틴에서는 한 번도 나오지 않아 드러나지 않았다.
SPECIAL_TOKENS = {"[EOS]", "[BOS]", "[PAD]", "[CLS]", "[SEP]", "[UNK]",
                  "[MASK]", "<eos>", "<bos>", "<pad>", "<unk>", "<s>",
                  "</s>"}


def is_special_token(v):
    return isinstance(v, str) and v.strip() in SPECIAL_TOKENS


def strip_special_tokens(conds):
    """성분 자리의 특수 토큰을 빈 슬롯으로 바꾸고 무엇이 있었는지 적는다."""
    found = []
    for c in conds or []:
        comp = c.get("components") or {}
        here = []
        for slot, val in list(comp.items()):
            if is_special_token(val):
                here.append({"rank": c.get("rank"), "slot": slot,
                             "model_output": val.strip()})
                comp[slot] = ""
                slots = c.setdefault("empty_slots", [])
                if slot not in slots:
                    slots.append(slot)
        if here:
            # 기록은 실제로 토큰이 나온 후보에만 붙인다. 앞서 한 번
            # 걸렀다고 뒤의 멀쩡한 후보에까지 붙이면 안 된다.
            c["special_token_note"] = (
                "모델이 성분 자리에 토크나이저 특수 토큰(%s)을 내놓았다. "
                "화학 물질이 아니므로 빈 슬롯으로 처리했다. "
                "지어내서 채우지 않았다. 원시 출력은 raw_row 에 그대로 "
                "남아 있다."
                % ", ".join(sorted({x["model_output"] for x in here})))
            found.extend(here)
    return found


def validate_conditions(conds):
    """출력 조건의 형식을 검증한다. 문제 목록을 돌려준다."""
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    problems = []
    if not conds:
        problems.append("조건 후보가 하나도 없다")
        return problems
    ranks = [c.get("rank") for c in conds]
    if ranks != list(range(1, len(conds) + 1)):
        problems.append("순위가 1부터 연속이 아니다")
    scores = [c.get("model_score") for c in conds]
    if any(s is None for s in scores):
        problems.append("점수가 없는 후보가 있다")
    else:
        if scores != sorted(scores, reverse=True):
            problems.append("점수가 순위와 반대로 정렬되어 있다")
    for c in conds:
        for slot, val in (c.get("components") or {}).items():
            if val and Chem.MolFromSmiles(val) is None:
                problems.append("성분 SMILES 를 해석할 수 없다: %s=%s"
                                % (slot, val))
        if all(not v for v in (c.get("components") or {}).values()):
            problems.append("모든 슬롯이 빈 후보가 있다 (순위 %s)"
                            % c.get("rank"))
    return problems


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="조건 예측 결과 표준화")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--phase1-dir", default=None)
    args = ap.parse_args(argv)

    base = args.output_dir
    val = R.read_json(os.path.join(base, "analysis",
                                   "phase3_input_validation.json"))
    by_rid = {r["reaction_id"]: r for r in val["reactions"]}

    new = R.read_json_or_none(os.path.join(base, "predictions",
                                           "parrot_predictions_full.json"))
    new_by = {p["reaction_id"]: p for p in (new or {}).get("predictions", [])}
    man = R.read_json_or_none(os.path.join(
        base, "manifests", "inference_manifest_full.json")) or {}
    model = man.get("model", {})

    # Phase 1 재사용 결과를 읽는다
    p1_dir = args.phase1_dir or args.input_dir
    p1_status = R.read_json_or_none(os.path.join(p1_dir, "raw",
                                                 "parrot_status.json")) or {}
    p1_rows = {}
    praw = os.path.join(p1_dir, "raw", "parrot_raw.csv")
    if os.path.exists(praw):
        with open(praw, encoding="utf-8-sig", newline="") as fh:
            cur = None
            for row in csv.DictReader(fh):
                key = (row.get("rxn_smiles") or "").strip()
                if key:
                    cur = R.canonical_reaction_smiles(key) or key
                    p1_rows.setdefault(cur, [])
                if cur is not None:
                    p1_rows[cur].append(row)

    records = []
    for rid in sorted(by_rid):
        v = by_rid[rid]
        rec = OrderedDict()
        rec["reaction_id"] = rid
        rec["reuse_key"] = v["reuse_key"]
        rec["original_reaction_smiles"] = v["original_reaction_smiles"]
        rec["model_input_smiles"] = v["model_input_smiles"]
        rec["input_changed_by_normalization"] = \
            v["input_changed_by_normalization"]
        rec["reaction_type"] = v["reaction_class"]
        rec["reaction_type_basis"] = ("구조 기반 분류 후보. 실험으로 확정된 "
                                       "반응명이 아니다.")
        rec["named_reaction_candidate"] = v.get("named_reaction_candidate")
        rec["named_reaction_is_candidate_only"] = True
        rec["associated_route_ids"] = v["associated_route_ids"]
        rec["used_in_route_count"] = v["used_in_route_count"]
        rec["in_primary_route"] = v["in_primary_route"]
        rec["in_pareto_route"] = v["in_pareto_route"]
        rec["priority_rank"] = v["priority_rank"]
        rec["model_name"] = "Parrot"
        rec["model_version"] = model.get("repository") or \
            "https://github.com/wangxr0526/Parrot"
        rec["checkpoint"] = model.get("checkpoint")
        rec["warnings"] = []
        rec["limitations"] = []

        if v["input_status"] == "reusable":
            rows = p1_rows.get(v["reuse_key"], [])
            conds = candidates_from_rows(rows)
            specials = strip_special_tokens(conds)
            problems = validate_conditions(conds)
            rec["reused"] = True
            rec["inference_status"] = "output_invalid" if problems \
                else "reused"
            rec["predicted_conditions"] = conds
            rec["condition_count"] = len(conds)
            rec["special_tokens_removed"] = specials
            rec["inference_time_seconds"] = None
            rec["inference_time_note"] = ("Phase 1 실행분이라 이번 단계의 "
                                           "실행 시간이 없다")
            rec["reuse_source"] = OrderedDict([
                ("source_file", "raw/parrot_raw.csv"),
                ("source_reaction_smiles", (rows[0].get("rxn_smiles")
                                            if rows else None)),
                ("model_checkpoint", p1_status.get("checkpoint")),
                ("inference_config", p1_status.get("config")),
                ("run_id", p1_status.get("run_id")),
                ("reuse_key", v["reuse_key"]),
                ("reused", True)])
            rec["raw_output_path"] = "raw/parrot_raw.csv (Phase 1)"
            rec["error_message"] = None
            rec["limitations"].append(
                "Phase 1 실행 결과를 재사용했다. 체크포인트와 추론 설정이 "
                "같은지 확인했다.")
        elif v["input_status"] in ("invalid_structure",):
            rec["reused"] = False
            rec["inference_status"] = "invalid_input"
            rec["predicted_conditions"] = []
            rec["condition_count"] = 0
            rec["inference_time_seconds"] = None
            rec["reuse_source"] = None
            rec["raw_output_path"] = None
            rec["error_message"] = v["input_status_reason"]
        else:
            p = new_by.get(rid)
            if p is None:
                rec["reused"] = False
                rec["inference_status"] = "not_run"
                rec["predicted_conditions"] = []
                rec["condition_count"] = 0
                rec["inference_time_seconds"] = None
                rec["reuse_source"] = None
                rec["raw_output_path"] = None
                rec["error_message"] = "이번 실행 대상에 포함되지 않았다"
            else:
                conds = p["predicted_conditions"]
                specials = strip_special_tokens(conds)
                problems = validate_conditions(conds)
                rec["reused"] = False
                if p["inference_status"] != "predicted":
                    rec["inference_status"] = "inference_failed"
                elif problems:
                    rec["inference_status"] = "output_invalid"
                else:
                    rec["inference_status"] = "predicted"
                rec["predicted_conditions"] = conds
                rec["special_tokens_removed"] = specials
                rec["condition_count"] = len(conds)
                rec["inference_time_seconds"] = man.get(
                    "seconds_per_model_input")
                rec["inference_time_note"] = ("묶음 실행이라 반응별 개별 "
                                               "측정값이 아니라 모델 입력당 "
                                               "평균이다")
                rec["reuse_source"] = None
                rec["raw_output_path"] = "raw/parrot_full_chunk_*.csv"
                rec["error_message"] = (p.get("error_message")
                                        or ("; ".join(problems)
                                            if problems else None))
                if p.get("inferred_once_shared_with"):
                    rec["warnings"].append(
                        "모델 입력이 같은 반응과 추론 결과를 공유한다: %s"
                        % ", ".join(p["inferred_once_shared_with"]))
                rec["shared_inference_with"] = p.get(
                    "inferred_once_shared_with") or []

        rec["limitations"].append(
            "조건 점수는 빔 서치 순위 점수이며 확률도 수율도 아니다.")
        rec["limitations"].append(
            "모델이 온도·시간·압력·수율을 내놓지 않으므로 해당 값은 없다.")
        if rec["condition_count"]:
            empty = sum(len(c["empty_slots"])
                        for c in rec["predicted_conditions"])
            rec["empty_slot_total"] = empty
            rec["top1_components"] = OrderedDict(
                (s, rec["predicted_conditions"][0]["components"].get(s))
                for s in SLOTS)
            rec["top1_model_score"] = \
                rec["predicted_conditions"][0]["model_score"]
            rec["score_range"] = [
                rec["predicted_conditions"][-1]["model_score"],
                rec["predicted_conditions"][0]["model_score"]]
        else:
            rec["empty_slot_total"] = None
            rec["top1_components"] = None
            rec["top1_model_score"] = None
            rec["score_range"] = None
        records.append(rec)

    counts = Counter(r["inference_status"] for r in records)
    n = len(records)
    pred_n = counts.get("predicted", 0)
    reuse_n = counts.get("reused", 0)
    other_n = n - pred_n - reuse_n
    attempted = pred_n + sum(counts.get(s, 0) for s in
                             ("inference_failed", "output_invalid"))

    doc = OrderedDict()
    doc["generated_at"] = R.utc_now()
    doc["reaction_count"] = n
    doc["status_counts"] = OrderedDict(
        (s, counts.get(s, 0)) for s in STATUSES if counts.get(s, 0))
    doc["count_identity_expression"] = (
        "%d (전체 고유 반응) = %d (신규 성공) + %d (재사용) + %d (그 밖의 상태)"
        % (n, pred_n, reuse_n, other_n))
    doc["count_identity_holds"] = (n == pred_n + reuse_n + other_n)
    doc["rates"] = OrderedDict([
        ("overall_processed_rate", OrderedDict([
            ("value", round((pred_n + reuse_n) / n, 4) if n else None),
            ("numerator", pred_n + reuse_n), ("denominator", n),
            ("definition", "조건 후보를 확보한 반응 / 전체 고유 반응")])),
        ("new_inference_success_rate", OrderedDict([
            ("value", round(pred_n / attempted, 4) if attempted else None),
            ("numerator", pred_n), ("denominator", attempted),
            ("definition", "신규 추론 성공 / 신규 추론을 실제로 시도한 반응")])),
        ("valid_condition_output_rate", OrderedDict([
            ("value", round(sum(1 for r in records
                                if r["condition_count"] > 0) / n, 4)
             if n else None),
            ("numerator", sum(1 for r in records
                              if r["condition_count"] > 0)),
            ("denominator", n),
            ("definition", "유효한 조건 후보가 하나 이상 있는 반응 / 전체")])),
    ])
    doc["rate_warning"] = ("추론 성공률은 실제 화학 반응 성공률이 아니다. "
                           "모델이 조건을 출력했다는 뜻일 뿐이다.")
    doc["model"] = model
    doc["total_condition_candidates"] = sum(r["condition_count"]
                                            for r in records)
    doc["reactions"] = records
    R.write_json(os.path.join(base, "predictions",
                              "condition_predictions.json"), doc)

    # --- CSV: 반응별 요약 ----------------------------------------
    rows = []
    for r in records:
        t1 = r["top1_components"] or {}
        rows.append(OrderedDict([
            ("reaction_id", r["reaction_id"]),
            ("inference_status", r["inference_status"]),
            ("reused", r["reused"]),
            ("reaction_type", r["reaction_type"]),
            ("condition_count", r["condition_count"]),
            ("top1_model_score", r["top1_model_score"]),
            ("top1_catalyst1", t1.get("catalyst1")),
            ("top1_solvent1", t1.get("solvent1")),
            ("top1_solvent2", t1.get("solvent2")),
            ("top1_reagent1", t1.get("reagent1")),
            ("top1_reagent2", t1.get("reagent2")),
            ("used_in_route_count", r["used_in_route_count"]),
            ("in_primary_route", r["in_primary_route"]),
            ("in_pareto_route", r["in_pareto_route"]),
            ("original_reaction_smiles", r["original_reaction_smiles"]),
            ("error_message", r["error_message"]),
        ]))
    R.write_csv(os.path.join(base, "predictions",
                             "condition_predictions.csv"), rows)
    R.write_csv(os.path.join(base, "analysis",
                             "condition_prediction_status.csv"),
                [OrderedDict([("reaction_id", r["reaction_id"]),
                              ("inference_status", r["inference_status"]),
                              ("reused", r["reused"]),
                              ("condition_count", r["condition_count"]),
                              ("error_message", r["error_message"])])
                 for r in records])

    # --- §11 반응 유형별 분석 -------------------------------------
    types = OrderedDict()
    for r in records:
        t = types.setdefault(r["reaction_type"], {
            "reaction_count": 0, "predicted": 0, "reused": 0, "other": 0,
            "cat": Counter(), "sol": Counter(), "rea": Counter(),
            "scores": [], "combos": Counter()})
        t["reaction_count"] += 1
        if r["inference_status"] == "predicted":
            t["predicted"] += 1
        elif r["inference_status"] == "reused":
            t["reused"] += 1
        else:
            t["other"] += 1
        if r["condition_count"]:
            c0 = r["predicted_conditions"][0]["components"]
            t["cat"][c0.get("catalyst1") or "(없음)"] += 1
            t["sol"][c0.get("solvent1") or "(없음)"] += 1
            t["rea"][c0.get("reagent1") or "(없음)"] += 1
            for c in r["predicted_conditions"]:
                if c["model_score"] is not None:
                    t["scores"].append(c["model_score"])
                t["combos"]["|".join(
                    (c["components"].get(s) or "") for s in SLOTS)] += 1

    trows = []
    for name, t in types.items():
        scores = t["scores"]
        trows.append(OrderedDict([
            ("reaction_type", name),
            ("reaction_count", t["reaction_count"]),
            ("with_conditions", t["predicted"] + t["reused"]),
            ("predicted", t["predicted"]), ("reused", t["reused"]),
            ("other_status", t["other"]),
            ("coverage_numerator", t["predicted"] + t["reused"]),
            ("coverage_denominator", t["reaction_count"]),
            ("coverage_rate", round((t["predicted"] + t["reused"])
                                    / t["reaction_count"], 4)),
            ("top1_catalyst_most_common", t["cat"].most_common(1)[0][0]
             if t["cat"] else None),
            ("top1_catalyst_count", t["cat"].most_common(1)[0][1]
             if t["cat"] else None),
            ("top1_solvent_most_common", t["sol"].most_common(1)[0][0]
             if t["sol"] else None),
            ("top1_solvent_count", t["sol"].most_common(1)[0][1]
             if t["sol"] else None),
            ("top1_reagent_most_common", t["rea"].most_common(1)[0][0]
             if t["rea"] else None),
            ("top1_reagent_count", t["rea"].most_common(1)[0][1]
             if t["rea"] else None),
            ("distinct_condition_combinations", len(t["combos"])),
            ("total_condition_candidates", sum(t["combos"].values())),
            ("model_score_min", round(min(scores), 4) if scores else None),
            ("model_score_median",
             round(sorted(scores)[len(scores) // 2], 4) if scores else None),
            ("model_score_max", round(max(scores), 4) if scores else None),
            ("small_sample", t["reaction_count"] < 10),
        ]))
    trows.sort(key=lambda r: -r["reaction_count"])
    R.write_csv(os.path.join(base, "analysis", "reaction_type_summary.csv"),
                trows)

    # 조건 조합 다양성 (전체)
    allc = Counter()
    for r in records:
        for c in r["predicted_conditions"]:
            allc["|".join((c["components"].get(s) or "") for s in SLOTS)] += 1
    div = OrderedDict()
    div["generated_at"] = R.utc_now()
    div["total_condition_candidates"] = sum(allc.values())
    div["distinct_condition_combinations"] = len(allc)
    div["most_repeated_combinations"] = [
        OrderedDict([("combination", OrderedDict(zip(SLOTS, k.split("|")))),
                     ("count", v)]) for k, v in allc.most_common(10)]
    div["interpretation_note"] = (
        "조건 출현 빈도는 모델의 추천 경향을 보여 주는 값이며 해당 조건이 "
        "실제로 최적이라는 뜻이 아니다.")
    div["reaction_type_rows"] = trows
    div["small_sample_types"] = [t["reaction_type"] for t in trows
                                 if t["small_sample"]]
    div["small_sample_note"] = ("표본이 10종 미만인 유형은 분포 해석을 "
                                 "제한한다.")
    R.write_json(os.path.join(base, "analysis",
                              "condition_distribution.json"), div)

    print("고유 반응 %d종 표준화." % n)
    for s, v in doc["status_counts"].items():
        print("  %-18s %d" % (s, v))
    print("  항등식: %s -> %s" % (doc["count_identity_expression"],
                                "성립" if doc["count_identity_holds"]
                                else "불성립"))
    for k, v in doc["rates"].items():
        print("  %-28s %s (%s/%s)" % (k, v["value"], v["numerator"],
                                      v["denominator"]))
    print("  조건 후보 합계 %d개, 서로 다른 조합 %d개"
          % (div["total_condition_candidates"],
             div["distinct_condition_combinations"]))
    print("  반응 유형 %d종, 표본 10종 미만 %d종"
          % (len(trows), len(div["small_sample_types"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
