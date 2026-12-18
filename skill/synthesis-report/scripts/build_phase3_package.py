# -*- coding: utf-8 -*-
"""Phase 3 결과 패키지를 만든다 (Phase 3 §18, §19, §21).

  phase3_summary.json            단계 요약
  report_evidence_phase3.json    보고서 수치별 근거와 오용 주의사항
  model_metadata.json            모델·체크포인트·설정
  phase4_input.json              수율 모델 적용성 검토 입력 (수율값 없음)
  phase5_literature_targets.json 문헌 검증 대상 (문헌 내용은 비어 있음)

수율값을 만들지 않는다. 문헌 조건·DOI 를 기재하지 않는다.
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

SLOTS = ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2")
# Yield-BERT(Dreher-Doyle) 가 요구하는 입력 성분
YIELD_SCHEMA = ["아릴 할로젠화물", "아민", "Pd 촉매", "리간드", "염기", "첨가제"]
FIXED_AMINE = "Cc1ccc(N)cc1"


def ev(eid, name, value, unit, num, den, population, src_file, src_field,
       method, interp, misuse):
    return OrderedDict([
        ("evidence_id", eid), ("metric", name), ("value", value),
        ("unit", unit), ("numerator", num), ("denominator", den),
        ("population", population), ("source_file", src_file),
        ("source_field", src_field), ("calculation_method", method),
        ("interpretable_range", interp), ("misuse_warning", misuse)])


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="Phase 3 패키지 생성")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    base = args.output_dir
    ra = os.path.join(args.input_dir, "route_analysis")
    P = R.read_json(os.path.join(base, "predictions",
                                 "condition_predictions.json"))
    D = R.read_json(os.path.join(base, "analysis",
                                 "condition_distribution.json"))
    V = R.read_json(os.path.join(base, "analysis",
                                 "chemical_plausibility_review.json"))
    C = R.read_json(os.path.join(base, "analysis",
                                 "route_condition_coverage.json"))
    REP = R.read_json(os.path.join(base, "analysis",
                                   "representative_route_conditions.json"))
    MAN = R.read_json(os.path.join(base, "manifests",
                                   "inference_manifest_full.json"))
    FIG = R.read_json_or_none(os.path.join(base, "manifests",
                                           "figure_manifest.json")) or {}
    VAL = R.read_json(os.path.join(base, "analysis",
                                   "phase3_input_validation.json"))
    Y = R.read_json(os.path.join(ra, "phase4_yield_candidates.json"))
    pareto = R.read_json_or_none(os.path.join(ra,
                                              "pareto_analysis.json")) or {}
    pred_by = {r["reaction_id"]: r for r in P["reactions"]}
    rev_by = {r["reaction_id"]: r for r in V["reactions"]}
    n = P["reaction_count"]
    model = MAN["model"]

    # --- model_metadata.json -------------------------------------
    meta = OrderedDict()
    meta["generated_at"] = R.utc_now()
    meta["model"] = model
    meta["inference_config"] = MAN["inference_config"]
    meta["environment"] = MAN.get("environment")
    meta["performance_claims"] = OrderedDict([
        ("official_paper_or_developer_metrics", None),
        ("official_metrics_note",
         "공식 논문·저장소의 성능 수치를 이번 단계에서 확인하지 않았다. "
         "확인하지 않은 수치와 DOI 를 만들지 않는다."),
        ("project_own_validation",
         "Phase 1 에서 이 체크포인트로 실제 추론이 되는지 검증했다. "
         "조건 예측 정확도를 측정한 것은 아니다."),
        ("this_run_quality",
         OrderedDict([
             ("what_was_measured", "실행 가능성과 출력 품질"),
             # 물질 이름을 문장에 넣지 않는다. 어느 물질이든 성립하는
             # 사실이다 — 이 반응들에는 실측 조건 정답이 없다.
             ("reason", "이 경로의 반응들에는 실측 반응 조건 정답이 없으므로 "
                        "정확도·F1·RMSE 를 계산하지 않았다."),
             ("reactions_with_output", n),
             ("condition_candidates", D["total_condition_candidates"]),
             ("unparsable_components",
              sum(r["statistics"].get("unparsable_components", 0)
                  for r in V["reactions"])),
         ])),
    ])
    meta["score_semantics"] = OrderedDict([
        ("field", "model_score"),
        ("definition", "빔 서치 순위 점수"),
        ("is_probability", False), ("is_yield", False),
        ("naming_reason",
         "확률로 정의되어 있다는 근거를 확인하지 못했으므로 probability 대신 "
         "중립적인 model_score 를 쓴다."),
        ("top_k_difference_note",
         "Top-k 사이의 점수 차이는 분석할 수 있으나, 불확실성이나 신뢰도로 "
         "보정되어 있다는 근거가 없으므로 신뢰구간이나 성공 확률로 "
         "표현하지 않는다."),
    ])
    meta["not_predicted_fields"] = OrderedDict([
        ("temperature", "설정의 use_temperature 가 false 다"),
        ("time", "모델 출력 필드에 없다"),
        ("pressure", "모델 출력 필드에 없다"),
        ("yield", "조건 예측 모델이며 수율을 내놓지 않는다"),
    ])
    R.write_json(os.path.join(base, "manifests", "model_metadata.json"), meta)

    # --- phase4_input.json (§18) ----------------------------------
    cands = []
    ybyid = {r["reaction_id"]: r for r in Y["reactions"]}
    for rid in Y["candidate_reaction_ids"]:
        yr = ybyid[rid]
        p = pred_by.get(rid, {})
        top = (p.get("predicted_conditions") or [{}])[0]
        comps = top.get("components") or {}
        available, missing = [], []
        got_cat = bool(comps.get("catalyst1"))
        got_base = bool(comps.get("reagent1") or comps.get("reagent2"))
        avail_map = OrderedDict([
            ("아릴 할로젠화물", True),
            ("아민", True),
            ("Pd 촉매", got_cat),
            ("리간드", False),
            ("염기", got_base),
            ("첨가제", False),
        ])
        for k, v in avail_map.items():
            (available if v else missing).append(k)
        rec = OrderedDict()
        rec["reaction_id"] = rid
        rec["yield_model_candidate"] = True
        rec["forward_reaction_smiles"] = yr["forward_reaction_smiles"]
        rec["reaction_class"] = yr["reaction_class"]
        rec["phase2_status"] = yr["yield_bert_status"]
        rec["required_input_fields"] = list(YIELD_SCHEMA)
        rec["available_input_fields"] = available
        rec["missing_input_fields"] = missing
        rec["predicted_condition_source"] = OrderedDict([
            ("model", "Parrot"),
            ("checkpoint", model.get("checkpoint")),
            ("file", "predictions/condition_predictions.json"),
            ("rank_used", top.get("rank")),
            ("catalyst1", comps.get("catalyst1")),
            ("solvent1", comps.get("solvent1")),
            ("reagent1", comps.get("reagent1")),
            ("reagent2", comps.get("reagent2")),
            ("note", "Parrot 은 리간드와 첨가제를 별도 슬롯으로 내놓지 "
                     "않는다. 촉매 슬롯의 값이 리간드를 포함한 착물일 수 "
                     "있으나 자동으로 나눠 넣지 않았다.")])
        rec["domain_limitations"] = list(yr["limitation_reasons"])
        rec["training_fixed_substrate"] = OrderedDict([
            ("field", "아민"), ("fixed_value", FIXED_AMINE),
            ("this_reaction_matches", False),
            ("consequence", "학습 아민이 고정된 모델이므로 다른 아민 기질에 "
                            "대한 적용 가능성은 별도로 검토해야 한다.")])
        rec["preliminary_applicability"] = "still_not_applicable"
        rec["reasons"] = [
            "조건 예측으로 촉매·염기 후보를 얻었어도 학습 아민 고정 제약이 "
            "풀리지 않는다.",
            "리간드와 첨가제 슬롯은 모델 출력에 없어 여전히 비어 있다.",
            "빈 입력 항목을 임의로 채우지 않는다.",
        ]
        rec["next_required_action"] = (
            "Dreher-Doyle 학습 범위와 이 반응의 기질 차이를 정량적으로 "
            "기술하고, 모델 적용 불가를 근거와 함께 보고한다. 수율을 "
            "예측하지 않는다.")
        rec["predicted_yield"] = None
        rec["predicted_yield_status"] = "not_run"
        cands.append(rec)

    p4 = OrderedDict()
    p4["generated_at"] = R.utc_now()
    p4["purpose"] = ("Phase 4 수율 모델 적용성 평가 입력. 이번 단계에서 "
                     "수율 추론을 수행하지 않았다.")
    p4["candidate_count"] = len(cands)
    p4["source"] = "route_analysis/phase4_yield_candidates.json"
    p4["all_yield_values_status"] = "not_run"
    p4["prohibition_note"] = ("모든 수율값은 not_run 또는 null 로 둔다. "
                              "조건 예측으로 일부 입력을 얻었다고 해서 수율 "
                              "모델 적용성이 자동으로 확보되는 것은 아니다.")
    p4["candidates"] = cands
    R.write_json(os.path.join(base, "phase4_input.json"), p4)

    # --- phase5_literature_targets.json (§19) ---------------------
    pareto_ids = set(pareto.get("pareto_front_route_ids") or [])
    targets = []

    def add_target(rid, why, priority):
        p, v = pred_by.get(rid), rev_by.get(rid)
        if p is None:
            return
        top = (p["predicted_conditions"] or [{}])[0]
        targets.append(OrderedDict([
            ("reaction_id", rid), ("selection_reason", why),
            ("priority", priority),
            ("forward_reaction_smiles", p["original_reaction_smiles"]),
            ("reaction_type_candidate", p["reaction_type"]),
            ("named_reaction_candidate", p["named_reaction_candidate"]),
            ("named_reaction_is_candidate_only", True),
            ("predicted_top1_conditions",
             OrderedDict((s, (top.get("components") or {}).get(s))
                         for s in SLOTS)),
            ("plausibility_verdict",
             (v or {}).get("plausibility_verdict")),
            ("items_to_check_in_literature", [
                "이 변환에 대한 실제 보고 사례가 있는가",
                "보고된 촉매·용매·염기가 예측 조건과 겹치는가",
                "보고된 온도·시간 (모델은 예측하지 않는다)",
                "보고된 수율 (Phase 4 에서 다룬다)"]),
            ("literature_found", None),
            ("literature_conditions", None),
            ("literature_yield", None),
            ("doi", None),
            ("verification_status", "not_verified"),
        ]))

    seen = set()
    for st in (REP.get("steps") or []):
        if st["reaction_id"] not in seen:
            seen.add(st["reaction_id"])
            add_target(st["reaction_id"],
                       "대표 경로 %s 의 핵심 반응" % REP["route_id"], 1)
    for r in C["routes"]:
        if r["route_id"] in pareto_ids:
            for x in r["unique_reaction_ids"]:
                if x not in seen:
                    seen.add(x)
                    add_target(x, "주요 Pareto 경로 %s 의 반응"
                               % r["route_id"], 2)
    for rid in Y["candidate_reaction_ids"]:
        if rid not in seen:
            seen.add(rid)
            add_target(rid, "수율 모델 적용성 검토 대상", 3)
    unclear = [r for r in V["reactions"]
               if r["plausibility_verdict"] in ("requires_review",
                                                "output_error")
               and r["high_severity"] + r["medium_severity"] > 0]
    unclear.sort(key=lambda r: -(r["high_severity"] * 10
                                 + r["medium_severity"]))
    for r in unclear[:30]:
        if r["reaction_id"] not in seen:
            seen.add(r["reaction_id"])
            add_target(r["reaction_id"],
                       "조건의 화학적 타당성이 불명확 (%s)"
                       % "; ".join(r["verdict_driving_aspects"]), 4)

    p5 = OrderedDict()
    p5["generated_at"] = R.utc_now()
    p5["purpose"] = ("Phase 5 문헌 검증 대상 목록. 이번 단계에서 논문·특허의 "
                     "조건·수율·DOI 를 확인하지 않았으므로 해당 필드는 "
                     "비어 있다.")
    p5["target_count"] = len(targets)
    p5["priority_legend"] = OrderedDict([
        ("1", "대표 경로 핵심 반응"), ("2", "주요 Pareto 경로 반응"),
        ("3", "수율 모델 적용성 검토 대상"),
        ("4", "조건의 화학적 타당성이 불명확한 반응")])
    p5["priority_counts"] = OrderedDict(
        sorted(Counter(str(t["priority"]) for t in targets).items()))
    p5["separation_policy"] = ("문헌 검증 결과와 모델 예측 결과는 서로 다른 "
                               "필드에 두어 섞이지 않게 한다.")
    p5["targets"] = targets
    R.write_json(os.path.join(base, "phase5_literature_targets.json"), p5)

    # --- report_evidence_phase3.json (§21) ------------------------
    rates = P["rates"]
    E = []
    E.append(ev("P3-E01", "전체 고유 반응 수", n, "종", None, None,
                "Phase 2 전체 경로 분석의 고유 반응",
                "predictions/condition_predictions.json", "reaction_count",
                "Phase 2 reaction_registry 의 고유 반응 수",
                "반응의 가짓수",
                "반응 %d종을 경로 %d개라고 쓰지 않는다. 경로는 %d개다."
                % (n, n, C["route_count"])))
    E.append(ev("P3-E02", "합성경로 수", C["route_count"], "개", None, None,
                "Phase 2 전체 경로", "analysis/route_condition_coverage.json",
                "route_count", "unique_routes.json 의 경로 수",
                "경로의 가짓수", "반응 수와 혼동하지 않는다."))
    E.append(ev("P3-E03", "신규 조건 예측 성공",
                P["status_counts"].get("predicted", 0), "종", None, None,
                "신규 추론 대상", "predictions/condition_predictions.json",
                "status_counts.predicted", "상태가 predicted 인 반응 수",
                "모델이 조건을 출력한 반응 수",
                "실제 합성 성공 건수가 아니다."))
    E.append(ev("P3-E04", "Phase 1 결과 재사용",
                P["status_counts"].get("reused", 0), "종", None, None,
                "전체 고유 반응", "predictions/condition_predictions.json",
                "status_counts.reused",
                "체크포인트·설정이 같고 실제 출력이 있는 반응",
                "재사용 반응 수",
                "재사용을 신규 추론으로 세지 않는다."))
    for key, eid, label in (("overall_processed_rate", "P3-E05",
                             "전체 반응 기준 처리율"),
                            ("new_inference_success_rate", "P3-E06",
                             "신규 추론 성공률"),
                            ("valid_condition_output_rate", "P3-E07",
                             "유효 조건 출력 비율")):
        r_ = rates[key]
        E.append(ev(eid, label, r_["value"], "비율", r_["numerator"],
                    r_["denominator"], "전체 고유 반응 또는 추론 시도 반응",
                    "predictions/condition_predictions.json",
                    "rates.%s" % key, r_["definition"], "0~1",
                    "추론 성공률은 실제 화학 반응 성공률이 아니다. 분모를 "
                    "반드시 함께 쓴다."))
    E.append(ev("P3-E08", "조건 후보 총수", D["total_condition_candidates"],
                "개", None, None, "전체 고유 반응",
                "analysis/condition_distribution.json",
                "total_condition_candidates",
                "반응별 후보 수의 합 (반응당 %d개)"
                % (D["total_condition_candidates"] // n),
                "모델이 내놓은 조합의 수",
                "조합 수가 많다고 신뢰도가 높은 것이 아니다."))
    E.append(ev("P3-E09", "서로 다른 조건 조합",
                D["distinct_condition_combinations"], "개", None, None,
                "전체 조건 후보", "analysis/condition_distribution.json",
                "distinct_condition_combinations",
                "5개 슬롯 값의 조합을 문자열로 묶어 중복 제거",
                "조건 다양성의 지표",
                "다양성이 높다고 적합성이 높은 것이 아니다."))
    top1 = Counter()
    for r in P["reactions"]:
        if r["top1_components"]:
            top1[r["top1_components"].get("solvent1") or "(없음)"] += 1
    if top1:
        k, v = top1.most_common(1)[0]
        E.append(ev("P3-E10", "Top-1 조건에서 가장 많이 나온 용매", k, None,
                    v, n, "조건을 확보한 반응",
                    "predictions/condition_predictions.json",
                    "reactions[].top1_components.solvent1",
                    "Top-1 조건의 solvent1 값 빈도",
                    "모델의 추천 경향",
                    "출현 빈도를 반응 성공 확률로 쓰지 않는다."))
    vc = V["verdict_counts"]
    E.append(ev("P3-E11", "화학적 모순을 찾지 못한 반응",
                vc.get("not_contradicted", 0), "종",
                vc.get("not_contradicted", 0), n, "전체 고유 반응",
                "analysis/chemical_plausibility_review.json",
                "verdict_counts.not_contradicted",
                "규칙 기반 검토에서 모순 항목이 없던 반응",
                "규칙 검사 결과",
                "실험적으로 검증되었다는 뜻이 아니다. supported 로 쓰지 "
                "않는다."))
    E.append(ev("P3-E12", "추가 검토가 필요한 반응",
                vc.get("requires_review", 0), "종",
                vc.get("requires_review", 0), n, "전체 고유 반응",
                "analysis/chemical_plausibility_review.json",
                "verdict_counts.requires_review",
                "high/medium 또는 화학 관련 low 항목이 있는 반응",
                "검토 부담의 크기",
                "조건이 틀렸다는 확정이 아니다."))
    E.append(ev("P3-E13", "평균 조건 커버리지", C["mean_condition_coverage"],
                "비율", None, None, "경로 %d개" % C["route_count"],
                "analysis/route_condition_coverage.json",
                "mean_condition_coverage",
                "경로별 (조건 확보 단계 / 전체 단계) 의 평균", "0~1",
                "커버리지를 경로의 실험적 타당성으로 쓰지 않는다."))
    E.append(ev("P3-E14", "실제 실행 시간",
                MAN.get("cumulative_elapsed_seconds",
                        MAN["actual_elapsed_seconds_this_run"]),
                "초", None, None,
                "모델 입력 %d개" % MAN["unique_model_input_count"],
                "manifests/inference_manifest_full.json",
                "cumulative_elapsed_seconds",
                "묶음 %d개의 실행 시간 합" % MAN["chunks_completed"],
                "CPU 실행 비용",
                "예상 시간이 아니라 실측값이다."))
    E.append(ev("P3-E15", "대표 경로", REP["route_id"], None, None, None,
                "Phase 2 선정 결과",
                "analysis/representative_route_conditions.json", "route_id",
                "Phase 2 selected_routes.json 을 그대로 따름",
                "Phase 2 의 선정 결과",
                "Phase 3 조건 예측으로 대표 경로를 바꾸지 않았다."))
    E.append(ev("P3-E16", "수율 모델 적용성 검토 대상",
                p4["candidate_count"], "종", p4["candidate_count"], n,
                "전체 고유 반응", "phase4_input.json", "candidate_count",
                "Phase 2 선별 결과를 Phase 3 조건으로 다시 확인",
                "Phase 4 로 넘길 반응 수",
                "적용 가능하다는 뜻이 아니다. 전부 still_not_applicable "
                "이며 수율값은 not_run 이다."))

    misread = [
        "반응 %d종을 경로 %d개로 표현" % (n, n),
        "모델 추론 성공률을 실제 합성 성공률로 표현",
        "Top-1 조건의 출현 빈도를 반응 성공 확률로 표현",
        "조건 점수를 수율로 표현",
        "예측 조건을 실측 최적 조건으로 표현",
        "조건 커버리지를 경로의 실험적 타당성으로 표현",
        "구조 기반 반응명을 확정 반응명으로 표현",
        "공식 논문 성능을 자체 실험 성능으로 표현",
    ]
    EV = OrderedDict()
    EV["generated_at"] = R.utc_now()
    EV["phase"] = 3
    EV["evidence_count"] = len(E)
    EV["evidence"] = E
    EV["common_misreadings_to_avoid"] = misread
    EV["terminology"] = OrderedDict([
        ("model_score", "빔 서치 순위 점수. 확률도 수율도 아니다."),
        ("condition_coverage", "조건 후보를 확보한 단계의 비율. 실행 "
                               "가능성이 아니다."),
        ("not_contradicted", "규칙 검사에서 모순을 찾지 못했다는 뜻."),
        ("reaction_type", "구조 기반 분류 후보. 확정 반응명이 아니다."),
    ])
    EV["report_instruction_separation"] = (
        "이 파일은 실험 데이터이며 보고서 작성 지침이 아니다. 보고서 본문에 "
        "내부 작성 지시문을 그대로 넣지 않는다.")
    R.write_json(os.path.join(base, "report_evidence_phase3.json"), EV)

    # --- phase3_summary.json --------------------------------------
    S = OrderedDict()
    S["generated_at"] = R.utc_now()
    S["phase"] = 3
    # 물질 이름과 경로 수를 적어 두지 않는다. 자료에서 읽는다.
    # 전에는 "vortioxetine" 과 359 가 박혀 있어서, 다른 물질을 돌려도
    # 요약 파일이 보티옥세틴을 가리켰다.
    P2 = R.read_json_or_none(os.path.join(ra, "phase2_summary.json")) or {}
    tm = P2.get("target_molecule") or {}
    S["target"] = (tm.get("name") or tm.get("inchikey")
                   or tm.get("canonical_smiles")
                   or os.path.basename(args.input_dir.rstrip("/\\")))
    S["target_molecule"] = tm or None
    S["analysis_scope"] = OrderedDict([
        ("source_results_dir", os.path.basename(args.input_dir)),
        ("unique_reaction_count", n),
        ("route_count", C["route_count"]),
        ("note", "Phase 2 전체 경로(%s개) 분석 결과를 입력으로 썼다."
         % C["route_count"])])
    S["input_validation"] = OrderedDict([
        ("status_counts", VAL["status_counts"]),
        ("count_identity_expression", VAL["count_identity_expression"]),
        ("count_identity_holds", VAL["count_identity_holds"]),
        ("unique_model_input_count", VAL["unique_model_input_count"])])
    S["inference"] = OrderedDict([
        ("model", model),
        ("status_counts", P["status_counts"]),
        ("count_identity_expression", P["count_identity_expression"]),
        ("count_identity_holds", P["count_identity_holds"]),
        ("rates", rates),
        ("actual_elapsed_seconds",
         MAN.get("cumulative_elapsed_seconds",
                 MAN["actual_elapsed_seconds_this_run"])),
        ("seconds_per_model_input", MAN["seconds_per_model_input"]),
        ("chunks_completed", MAN["chunks_completed"]),
        ("chunks_failed", MAN["chunks_failed"])])
    S["conditions"] = OrderedDict([
        ("total_condition_candidates", D["total_condition_candidates"]),
        ("candidates_per_reaction", D["total_condition_candidates"] // n),
        ("distinct_combinations", D["distinct_condition_combinations"]),
        ("reaction_type_count", len(D["reaction_type_rows"])),
        ("small_sample_types", D["small_sample_types"])])
    S["plausibility"] = OrderedDict([
        ("verdict_counts", V["verdict_counts"]),
        ("aspect_counts", V["aspect_counts"]),
        ("literature_verified_count", 0)])
    S["route_linkage"] = OrderedDict([
        ("routes_with_full_coverage", C["routes_with_full_coverage"]),
        ("mean_condition_coverage", C["mean_condition_coverage"]),
        ("coverage_warning", C["coverage_warning"]),
        ("phase2_rank_policy", C["phase2_rank_policy"])])
    S["representative_route"] = OrderedDict([
        ("route_id", REP["route_id"]),
        ("step_count", REP.get("step_count")),
        ("condition_coverage", REP.get("condition_coverage")),
        ("unchanged_from_phase2", True)])
    S["phase4_handoff"] = OrderedDict([
        ("candidate_count", p4["candidate_count"]),
        ("all_yield_values_status", "not_run"),
        ("preliminary_applicability",
         sorted({c["preliminary_applicability"] for c in cands}))])
    S["phase5_handoff"] = OrderedDict([
        ("target_count", p5["target_count"]),
        ("priority_counts", p5["priority_counts"]),
        ("literature_checked", False)])
    S["figures"] = OrderedDict([
        ("count", FIG.get("figure_count")),
        ("priority_high", FIG.get("report_priority_high")),
        ("skipped", FIG.get("skipped_figures"))])
    S["prohibitions_observed"] = [
        "모델 추론 결과를 직접 만들지 않았다.",
        "누락된 조건을 임의로 채우지 않았다.",
        "모델 점수를 성공 확률이나 수율로 바꾸지 않았다.",
        "수율 예측값을 생성하지 않았다.",
        "논문·특허·DOI 를 기재하지 않았다.",
        "Phase 2 대표 경로를 바꾸지 않았다.",
        "실패 사례를 통계에서 빼지 않았다.",
    ]
    R.write_json(os.path.join(base, "phase3_summary.json"), S)

    print("패키지 생성 완료.")
    print("  근거 항목 %d개" % len(E))
    print("  Phase 4 입력 %d종 (적용성 %s, 수율 %s)"
          % (p4["candidate_count"],
             ", ".join(S["phase4_handoff"]["preliminary_applicability"]),
             p4["all_yield_values_status"]))
    print("  Phase 5 문헌 대상 %d종 %s"
          % (p5["target_count"], dict(p5["priority_counts"])))
    print("  그림 %s장 (우선 후보 %d장)"
          % (FIG.get("figure_count"),
             len(FIG.get("report_priority_high") or [])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
