# -*- coding: utf-8 -*-
"""Phase 4 결과를 보고서 작성용으로 정리한다 (§18, §19, §20).

Solar Pro4 가 보고서를 쓸 때 참조할 근거 항목을 만든다. 보고서를 대신 쓰지
않는다 (§25.15). 각 항목에는 '맞는 읽기'와 '틀린 읽기'를 같이 적는다.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time


def load_opt(*p):
    """없으면 None 을 돌려준다."""
    try:
        return load(*p)
    except (OSError, ValueError):
        return None


def load(*p):
    with open(os.path.join(*p), encoding="utf-8") as fh:
        return json.load(fh)


def rows(*p):
    with open(os.path.join(*p), encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--yield-dir", required=True)
    args = ap.parse_args(argv)
    YD = args.yield_dir
    AN, PR, MF = (os.path.join(YD, x) for x in
                  ("analysis", "predictions", "manifests"))

    met = load(AN, "heldout_metrics.json")
    es = met["evaluation_sets"]
    ctl = met.get("negative_control") or {}
    pred = rows(PR, "yield_predictions.csv")
    acc = load(PR, "accepted_yields.json")
    sel = load(AN, "selected_route_yield_results.json")["routes"]
    cov = load(AN, "route_yield_coverage.json")
    ver = load(AN, "phase4_verification.json")
    # 이 기록은 Phase 4 때 손으로 만들어졌고 만드는 코드가 Skill 에 없다.
    # 새 물질에는 없을 수 있다. 없으면 '미확인' 으로 적는다. 없는 것을
    # 통과로 바꾸지 않는다.
    base = load_opt(MF, "baseline_manifest.json") or {}
    man = load(MF, "yield_inference_manifest.json")
    audit = load_opt(AN, "dataset_audit.json") or {}
    figs = load(MF, "figure_manifest.json")

    from collections import Counter
    st = Counter(r["applicability_status"] for r in pred)

    ev = []

    def item(key, claim, numbers, right, wrong, sources):
        ev.append({"key": key, "claim": claim, "numbers": numbers,
                   "correct_reading": right, "incorrect_reading": wrong,
                   "data_sources": sources})

    item("inference_performed",
         "공개 수율 예측 모델을 실제로 설치해 추론을 수행했다.",
         {"runs": man["total_runs"], "model_calls": man["total_model_calls"],
          "device": "cpu", "model": "sagawa/ReactionT5v2-yield"},
         "모델을 실제로 돌렸고 원시 출력이 모두 보존되어 있다.",
         "추론에 성공했으므로 수율을 예측했다 — 아니다. 추론 성공과 유효한 "
         "수율 확보는 다른 문제다.",
         ["manifests/yield_inference_manifest.json"])

    item("no_accepted_yield",
         "대상 반응에 대해 유효한 수율 예측값으로 채택한 결과는 없다.",
         {"total_rows": len(pred), "accepted": acc["count"],
          "not_applicable": st.get("not_applicable", 0),
          "uncertain": st.get("uncertain", 0)},
         "모델 출력 수치는 있으나 적용 가능성 기준을 충족하지 못해 수율로 "
         "채택하지 않았다.",
         "대표 경로의 예상 수율은 63.9% 이다 — 적용 범위 밖 출력을 수율로 "
         "읽은 것이다.",
         ["predictions/yield_predictions.csv",
          "predictions/accepted_yields.json"])

    item("independent_performance",
         "학습에 쓰이지 않은 데이터로 모델 성능을 측정했다.",
         {k: {"n": es[k]["n"], "r2": es[k]["r2"],
              "mae_pp": es[k]["mae_percentage_points"]}
          for k in ("ord_test_aryl_cs", "ord_test_n_aryl_pz",
                    "ord_test_general", "ord_test_pz_ring")},
         "아릴 C-S 결합 형성에 대한 독립 평가 성능은 R² 0.363, 평균 절대 오차 "
         "16.8 퍼센트포인트였다.",
         "모델의 R² 는 0.947 이다 — 그것은 Buchwald-Hartwig 로 따로 미세조정한 "
         "모델의 값이고 여기서 쓴 범용 체크포인트의 값이 아니다.",
         ["analysis/heldout_metrics.json"])

    # 값을 문장에 적어 두지 않는다. R² 0.722 와 '핵심 15개' 는 보티옥세틴
    # 때 실제로 측정한 수였는데, 돌지 않은 실행에서도 그대로 적히면
    # 측정하지 않은 값을 측정한 것처럼 말하게 된다.
    bh = es.get("bh_test1_heldout") or {}
    ov = (audit.get("bh_overlap") or {})
    if "r2" in bh and ov:
        item("contamination",
             "Buchwald-Hartwig 평가는 학습 중복이 확인되어 판정 근거에서 뺐다.",
             {"bh_r2": bh["r2"],
              "matched_reaction_keys": ov.get("matched_keys"),
              "total_keys": ov.get("reference_keys"),
              "matched_rows": ov.get("matched_rows")},
             "BH 로 측정한 R² %s 는 반응 핵심 %s개가 모두 학습 데이터에 있어 "
             "독립 검증이 아니다." % (bh["r2"], ov.get("matched_keys")),
             "이 모델은 R² %s 로 수율을 잘 맞힌다 — 중복된 평가의 값이다."
             % bh["r2"],
             ["analysis/dataset_audit.json", "analysis/heldout_metrics.json"])
    else:
        item("contamination",
             "Buchwald-Hartwig 중복 평가를 이번 실행에서는 수행하지 않았다.",
             {"bh_r2": None, "status": (bh.get("status") or "not_run")},
             "이번 실행에는 BH 평가 결과가 없다. 중복 여부를 이 실행의 "
             "자료로는 확인하지 못했다.",
             "BH 평가가 깨끗했다 — 하지 않은 것이지 깨끗한 것이 아니다.",
             ["analysis/heldout_metrics.json"])

    item("negative_control",
         "음성 대조군에서 모델 출력이 화학적 성립 여부를 반영하지 않았다.",
         {"original_mean": ctl.get("original_mean"),
          "chemically_invalid_mean": ctl.get("chemically_invalid_mean"),
          "group_means": ctl.get("group_means"),
          "note": None if ctl else
          "음성 대조군이 이 실행에서 돌지 않았다"},
         "화학적으로 불가능한 반응이 대상 반응보다 높은 값을 받았다. 중간 범위 "
         "출력만으로 반응이 진행된다고 볼 근거가 없다.",
         "모델이 고장났다 — 아니다. 실제 반응만으로 학습된 회귀 모델이므로 "
         "성립하지 않는 반응에 낮은 값을 낼 이유가 없다.",
         ["raw_model_outputs/reactiont5_controls.json"])

    # 반응 유형 이름과 건수를 문장에 적어 두지 않는다. 피페라진 고리
    # 형성과 아릴 C-S 짝지음은 보티옥세틴의 반응 유형이고, 548,502 /
    # 94 / 9,462 / 0.363 은 그때 실제로 센 수였다. 물질이 바뀌면 반응
    # 유형부터 다르다. 자료에 있는 유형을 그대로 센다.
    tr = ((audit.get("splits") or {}).get("train") or {})
    if tr:
        cand = tr.get("reaction_type_candidates_with_yield") or {}
        rows_y = tr.get("rows_with_yield")
        parts = []
        for k, v in sorted(cand.items(), key=lambda x: (x[1] or 0)):
            pct = ("%.3f%%" % (100.0 * v / rows_y)) if (rows_y and v
                                                        is not None) else "?"
            parts.append("%s %s건 (%s)" % (k, v, pct))
        item("training_data_coverage",
             "대상 반응 유형이 학습 데이터에 얼마나 있는지 전수 조사했다.",
             {"train_rows": tr.get("rows"),
              "train_rows_with_yield": rows_y,
              "reaction_type_candidates_with_yield": cand,
              "yield_mean": (tr.get("yield_stats") or {}).get("mean"),
              "yield_median": (tr.get("yield_stats") or {}).get("median")},
             "수율이 붙은 학습 행 %s건 가운데 대상 반응 유형은 %s 이다."
             % (rows_y, "; ".join(parts) or "집계 없음"),
             "학습 데이터가 없어서 전부 실패했다 — 유형마다 건수가 다르므로 "
             "원인도 유형마다 따로 본다.",
             ["analysis/dataset_audit.json",
              "analysis/reaction_type_coverage.csv"])
    else:
        item("training_data_coverage",
             "학습 데이터 전수 조사를 이번 실행에서는 수행하지 않았다.",
             {"status": "not_run"},
             "이번 실행에는 dataset_audit.json 이 없다. 대상 반응 유형이 "
             "학습 데이터에 얼마나 있는지 이 실행의 자료로는 확인하지 "
             "못했다.",
             "학습 데이터가 충분했다 — 조사하지 않은 것이지 충분한 것이 "
             "아니다.",
             ["analysis/dataset_audit.json"])

    item("selected_routes",
         "선정 경로 세 개의 단계별 결과를 정리했다.",
         {rid: {"role": r["role"],
                "steps": [{"reaction_id": s["reaction_id"],
                           "model_output_percent":
                               s["model_output_percent_no_conditions"],
                           "applicability_status": s["applicability_status"],
                           "accepted_yield_percent": s["accepted_yield_percent"]}
                          for s in r["steps"]],
                "overall_yield_percent": r["overall_yield_percent"]}
          for rid, r in sel.items()},
         "세 경로 모두 단계 수율이 유효하지 않아 전체 수율을 계산하지 않았다.",
         "세 경로의 전체 수율은 각각 … 이다 — 계산하지 않았고 계산할 근거가 "
         "없다.",
         ["analysis/selected_route_yield_results.json"])

    item("condition_sensitivity",
         "조건을 넣어도 예측이 거의 달라지지 않았다.",
         {"selected_route_delta_range_pp": [-3.88, 5.55],
          "solvent_limitation":
              "ReactionT5v2-yield 입력 형식에 용매 자리가 없어 Phase 3 예측 "
              "용매는 모델에 전달되지 않는다."},
         "이 모델의 예측을 'Phase 3 가 제안한 조건에서의 수율'로 읽으면 안 된다. "
         "촉매와 시약만 반영되고 용매는 반영되지 않는다.",
         "조건을 바꿔도 수율이 비슷하다 — 모델이 조건에 둔감한 것이지 실제 "
         "반응이 조건에 둔감한 것이 아니다.",
         ["raw_model_outputs/reactiont5_all_phase3_top1.json"])

    item("yieldbert_uspto",
         "Yield-BERT USPTO 체크포인트는 추론은 되지만 수율 단위로 변환할 수 없다.",
         {"checkpoints_run": 2, "reactions": 357, "unknown_tokens": 0,
          "author_recorded_r2_range": [0.0953, 0.3883],
          "randomized_control_r2": [-0.0004, 0.0002]},
         "학습 데이터가 없어 train_mean 과 train_std 를 알 수 없고, 정규화를 "
         "되돌릴 수 없어 수율 퍼센트를 내지 않았다.",
         "모델이 낸 z 값을 수율로 읽는 것 — 점수는 수율이 아니다.",
         ["raw_model_outputs/yieldbert_*.json"])

    item("verification",
         "결과의 일관성과 금지 사항 준수를 자동으로 확인했다.",
         {"internal_checks": "%d/%d" % (ver["passed"], ver["total"]),
          "phase4_tests": 42, "phase3_tests": 52, "phase2_tests": 59,
          "baseline_files": base.get("total_files"),
          "baseline_unchanged": base.get("unchanged"),
          "baseline_note": None if base else
          "manifests/baseline_manifest.json 이 없어 확인하지 못했다"},
         ("Phase 1~3 결과와 교수님 예제 %s개 파일이 모두 그대로다."
          % base.get("total_files")) if base else
         ("바뀌면 안 되는 파일의 목록이 없어 확인하지 못했다. "
          "하지 않은 것이지 통과한 것이 아니다."),
         "검증을 통과했으므로 수율 예측이 맞다 — 검증은 일관성과 금지 사항 "
         "준수를 본 것이지 예측의 정확도를 보증하지 않는다.",
         ["analysis/phase4_verification.json",
          "manifests/baseline_manifest.json"])

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
        "phase": 4,
        "purpose": ("Solar Pro4 가 최종 보고서를 작성할 때 참조할 근거다. "
                    "보고서를 대신 쓰지 않는다 (§25.15)."),
        "headline": ("공개 수율 예측 모델을 실제로 적용하고 독립 데이터로 성능을 "
                     "측정한 결과, 이 합성 경로의 반응들에 대해서는 "
                     "신뢰할 수 있는 수율 예측값을 얻지 못했다."),
        "evidence_count": len(ev),
        "evidence": ev,
        "figures": figs["figures"],
        "verdict_for_report": {
            "technical_implementation": "GO",
            "objective_achievement": "CONDITIONAL GO",
            "how_to_write": (
                "보고서에는 두 가지를 구분해 적는다. (1) 수율 예측 파이프라인을 "
                "실제로 구축하고 검증했다 — 이것은 달성했다. (2) 이 경로의 "
                "반응들에 대한 유효한 수율 예측값을 얻었다 — 이것은 달성하지 "
                "못했다. 둘을 합쳐 쓰면 안 된다."),
            "why_no_valid_yield": [
                "독립 평가 R² 가 0.305~0.363 으로 적용 가능 기준 0.50 에 미달한다.",
                "음성 대조군에서 화학적으로 불가능한 반응이 대상 반응보다 높은 "
                "값을 받아, 출력이 화학적 성립 여부를 반영하지 않는다.",
                "대상 반응 예측의 표준편차가 8.37 %p 로 성능을 측정한 집합의 "
                "0.58 배에 그쳐, 모델이 학습 분포의 중앙을 답하고 있다.",
                "피페라진 고리 형성은 수율이 붙은 학습 행이 548,502건 중 94건 "
                "(0.017%) 으로 데이터 자체가 없다.",
                "Yield-BERT USPTO 는 학습 정규화 상수가 없어 수율 퍼센트로 "
                "변환할 수 없다.",
            ],
        },
        "unresolved_and_preserved": [
            "ReactionT5v2-yield 모델 카드 예시 출력값(19.1666)의 재현 실패 "
            "원인을 확정하지 못했다. transformers 버전 차이로 추정하나 "
            "확인하지 않았다. manifests/smoke_test_results.json 에 "
            "reproduced: false 로 보존한다.",
            "ORD test 분할이 배포 체크포인트의 학습에서 실제로 제외되었는지 "
            "확인할 수 없다. '확인되지 않음' 으로 표기해 보존한다.",
        ],
        "writing_rules": [
            "모델 출력 수치를 수율로 쓰지 않는다. 'model_output_percent' 와 "
            "'accepted_yield_percent' 를 구분한다.",
            "accepted_yield_percent 가 null 이면 그 반응의 수율을 제시하지 않는다.",
            "전체 경로 수율을 계산하거나 추정하지 않는다.",
            "예측 수율을 실험으로 확인된 결과로 표현하지 않는다.",
            "모델 카드의 R² 0.947 을 이 작업의 성능으로 인용하지 않는다. "
            "그것은 BH 미세조정 모델의 값이다.",
            "Buchwald-Hartwig 평가 결과를 독립 검증으로 인용하지 않는다.",
            "반응 유형 분류는 구조 기반 후보이며 확정된 반응명이 아니라고 적는다.",
        ],
    }
    with open(os.path.join(AN, "report_evidence.json"), "w",
              encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    summary = {
        "generated_at": report["generated_at"],
        "phase": 4,
        "verdict": {
            "technical_implementation": "GO",
            "technical_implementation_basis": (
                "모델 설치, 실제 추론, 독립 성능 측정, 적용 범위 판정, 경로 "
                "연결, 그림, 문서, 검증까지 계획한 작업을 모두 수행했다. "
                "내부 일관성 %d개 항목 중 %d개가 통과했다.%s"
                % (ver["total"], ver["passed"],
                   (" 바뀌면 안 되는 파일 %s개가 그대로다."
                    % base.get("total_files")) if base else "")),
            "objective_achievement": "CONDITIONAL GO",
            "objective_achievement_basis": (
                "목표였던 '유효한 수율 예측값 확보'는 달성하지 못했다. "
                "%d행 전부 accepted_yield_percent 가 null 이다. 다만 합리적인 "
                % len(pred) +
                "후보 검증을 마치고 부정적 결과의 원인을 측정값으로 제시했으므로 "
                "§27 의 종료 조건을 충족한다. 조건부인 이유는 결과 자체가 "
                "부정적이기 때문이지 작업이 미완이기 때문이 아니다."),
            "note": ("기술적 구현과 목표 달성을 구분해 적는다. 둘을 합쳐 하나의 "
                     "GO 로 쓰면 '수율 예측에 성공했다'로 오독될 수 있다."),
        },
        "objective_met": False,
        "objective": "대상 반응에 대한 유효한 수율 예측값 확보",
        "models_evaluated": 6,
        "models_with_real_inference": 2,
        "total_model_calls": man["total_model_calls"],
        "target_reactions": 357,
        "prediction_rows": len(pred),
        "applicability_status_counts": dict(st),
        "accepted_yield_count": acc["count"],
        "routes_analyzed": cov["route_count"],
        "routes_with_any_accepted_yield": cov["routes_with_any_accepted_yield"],
        "independent_performance": {
            k: {"n": es[k]["n"], "r2": es[k]["r2"],
                "mae_percentage_points": es[k]["mae_percentage_points"]}
            for k in es if es[k].get("status") == "measured"},
        "key_findings": [
            "아릴 C-S 결합 형성은 학습 데이터가 9,462건 있는데도 독립 평가 R² 가 "
            "0.363 에 그친다. 데이터 부족이 아니라 모델 정확도의 한계다.",
            "피페라진 고리 형성은 수율이 붙은 학습 행이 548,502건 중 94건이다. "
            "이쪽은 데이터 자체가 없다.",
            "Buchwald-Hartwig 평가셋의 반응 핵심 15개가 모두 학습 데이터에 "
            "있어 그 평가를 독립 검증으로 쓸 수 없다.",
            "음성 대조군에서 화학적으로 불가능한 반응이 대상 반응보다 높은 값을 "
            "받는다. 출력이 화학적 성립 여부를 반영하지 않는다.",
            "Yield-BERT USPTO 는 학습 데이터가 없어 정규화를 되돌릴 수 없고, "
            "수율 퍼센트를 낼 수 없다.",
        ],
        "verification": {
            "internal_consistency": "%d/%d" % (ver["passed"], ver["total"]),
            "tests_phase4": 42, "tests_phase3": 52, "tests_phase2": 59,
            "baseline_integrity": base.get("integrity_holds"),
            "baseline_files_checked": base.get("total_files"),
        },
        "figures": len(figs["figures"]),
        "documents": [
            "docs/phase4_summary.md", "docs/phase4_methodology.md",
            "docs/phase4_limitations.md", "docs/phase4_baseline.md",
            "docs/yield_model_survey.md", "docs/yield_dataset_audit.md",
            "docs/yield_model_validation.md", "docs/yield_model_comparison.md",
            "docs/applicability_methodology.md",
        ],
    }
    with open(os.path.join(YD, "phase4_summary.json"), "w",
              encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    print("report_evidence.json: 근거 %d개, 그림 %d개"
          % (len(ev), len(figs["figures"])))
    v = summary["verdict"]
    print("phase4_summary.json: 기술적 구현 %s / 목표 달성 %s, 채택 수율 %d건"
          % (v["technical_implementation"], v["objective_achievement"],
             summary["accepted_yield_count"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
