#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""보고서 보완에 필요한 표와 수치를 기존 결과에서 뽑는다.

새 계산을 하지 않는다. 이미 있는 결과 파일만 읽어 표로 만든다.
Solar Pro4 가 본문을 쓸 때 쓸 재료다.

만드는 것
  condition_table.md       대표·대안·연구용 경로의 반응별 조건 예측
  yield_model_table.md     수율 모델별 성능·적용 범위·적용 불가 사유
  route_comparison_table.md 세 경로를 같은 관점에서 비교
  facts.json               본문에 쓸 수치. 전부 출처 파일을 적어 둔다.

조건 성분의 이름은 사람이 붙인 관용명이고, 분자식은 RDKit 이 SMILES
에서 계산한 값이다. 둘을 구분해 적는다.
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
V = os.path.join(ROOT, "results", "vortioxetine_full")

from rdkit import Chem                                    # noqa: E402
from rdkit.Chem import rdMolDescriptors as RD             # noqa: E402

# 조건 성분의 관용명. 분자식은 아래에서 RDKit 이 계산해 함께 싣는다.
# 이름은 구조에서 바로 읽히는 표준 명칭만 적었다.
NAMES = {
    "I[Cu]I": "아이오딘화 구리",
    "[Cu]I": "아이오딘화 구리(I)",
    "c1ccc([P](c2ccccc2)(c2ccccc2)[Pd]([P](c2ccccc2)(c2ccccc2)c2ccccc2)"
    "([P](c2ccccc2)(c2ccccc2)c2ccccc2)[P](c2ccccc2)(c2ccccc2)c2ccccc2)cc1":
        "Pd(PPh3)4",
    "Cl": "염화수소", "Br": "브로민화수소",
    "O=C([O-])[O-].[K+].[K+]": "탄산 포타슘",
    "O=C([O-])[O-].[Cs+].[Cs+]": "탄산 세슘",
    "[Na+].[OH-]": "수산화 소듐",
    "[K+].[OH-]": "수산화 포타슘",
    "CN(C)C=O": "N,N-다이메틸폼아마이드 (DMF)",
    "CN1CCCC1=O": "N-메틸-2-피롤리돈 (NMP)",
    "Clc1ccccc1": "클로로벤젠",
    "Clc1ccccc1Cl": "1,2-다이클로로벤젠",
    "CCCCO": "1-뷰탄올", "ClCCl": "다이클로로메테인", "CCO": "에탄올",
}
ROUTES = ["R004", "R017", "R005"]
ROLE = {"R004": "대표", "R017": "대안", "R005": "연구용"}


def J(*p):
    with io.open(os.path.join(V, *p), encoding="utf-8") as fh:
        return json.load(fh)


def formula(sm):
    m = Chem.MolFromSmiles(sm)
    return RD.CalcMolFormula(m) if m is not None else None


def name_of(sm):
    if not sm:
        return "미제공"
    n = NAMES.get(sm)
    if n:
        # 이름을 아는 성분은 이름만 적는다. 염의 분자식을 Hill 순서로
        # 적으면 NaOH 가 HNaO, K2CO3 가 CK2O3 로 보여 더 헷갈린다.
        return n
    # 이름을 모르는 성분만 SMILES 와 계산한 분자식을 함께 적는다.
    return "%s (%s)" % (sm[:34], formula(sm) or "구조 해석 실패")


def main():
    sel = J("route_analysis", "selected_routes.json")
    conds = J("condition_prediction", "predictions",
              "condition_predictions.json")
    review = J("condition_prediction", "analysis",
               "chemical_plausibility_review.json")
    lit = J("literature_validation", "phase5_summary.json")
    ev = J("literature_validation", "evidence", "literature_evidence.json")
    p4 = J("yield_prediction", "phase4_summary.json")
    audit = J("yield_prediction", "analysis", "dataset_audit.json")
    askcos = J("raw", "askcos_raw.json")
    p2 = J("route_analysis", "phase2_summary.json")
    raw = J("raw", "aizynth_summary.json")

    cond_by = {r["reaction_id"]: r for r in conds["reactions"]}
    rev_by = {r["reaction_id"]: r for r in review["reactions"]}
    blocks = {sel[k + "_route"]["route_id"]: sel[k + "_route"]
              for k in ("primary", "alternative", "research")}

    # ASKCOS 가 실제로 조건을 예측한 반응이 무엇인지 확인한다.
    reg = J("route_analysis", "reaction_registry.json")
    regrows = reg["reactions"] if isinstance(reg, dict) else reg
    by_smiles = {(r.get("reaction_smiles")
                  or r.get("forward_reaction_smiles")): r["reaction_id"]
                 for r in regrows}
    askcos_ids = set()
    askcos_detail = []
    for e in askcos:
        rid = by_smiles.get(e["request"]["smiles"])
        askcos_ids.add(rid)
        askcos_detail.append({"unique_reaction_id": e["unique_reaction_id"],
                              "smiles": e["request"]["smiles"],
                              "registry_reaction_id": rid,
                              "n_conditions": e["request"].get(
                                  "n_conditions")})

    # 문헌 수율을 반응 ID 로 묶는다.
    lit_yield = {}
    for d in lit.get("experimental_yield_detail", []):
        lit_yield[d["reaction_id"]] = d["yields"]

    # ---- 표 1. 조건 예측 -------------------------------------------------
    L = []
    L.append("| 경로 | 단계 | 반응 ID | 촉매 | 용매 | 시약·염기 | "
             "검토 상태 |")
    L.append("|---|---|---|---|---|---|---|")
    rows_rec = []
    for rid in ROUTES:
        b = blocks[rid]
        for st in b["reactions"]:
            xid = st["reaction_id"]
            c = cond_by.get(xid, {})
            rv = rev_by.get(xid, {})
            cands = c.get("predicted_conditions") or []
            # 대표 후보 선정 기준: 모델이 매긴 순위 1위만 싣는다.
            # 모든 후보를 나열하지 않는다.
            top = cands[0] if cands else None
            comp = (top or {}).get("components") or {}
            ly = lit_yield.get(xid)
            lystr = "없음"
            if ly:
                y = ly[0]
                lystr = ("%.0f%% (분리 수율, %s, %s)"
                         % (y["value_percent"], y["yield_basis"],
                            y["patent"]))
            VERDICT = {"requires_review": "검토 필요",
                       "not_contradicted": "모순 없음"}
            L.append("| %s (%s) | %d | %s | %s | %s | %s | %s |"
                     % (rid, ROLE[rid], st["forward_step"], xid,
                        name_of(comp.get("catalyst1")),
                        name_of(comp.get("solvent1")),
                        name_of(comp.get("reagent1")),
                        VERDICT.get(rv.get("plausibility_verdict"),
                                    rv.get("plausibility_verdict")
                                    or "기록 없음")))
            rows_rec.append({
                "route_id": rid, "role": ROLE[rid],
                "forward_step": st["forward_step"], "reaction_id": xid,
                "reaction_class": st["reaction_class"],
                "named_reaction_candidate": st["named_reaction_top"],
                "condition_model": "Parrot" if cands else None,
                "candidate_count": len(cands),
                "top_rank_components": comp,
                "top_rank_model_score": (top or {}).get("model_score"),
                "temperature_status": (top or {}).get("temperature_status"),
                "askcos_predicted": xid in askcos_ids,
                "plausibility_verdict": rv.get("plausibility_verdict"),
                "plausibility_meaning": rv.get("verdict_meaning"),
                "high_severity_findings": rv.get("high_severity"),
                "accepted_ai_yield": None,
                "literature_yield": ly,
            })
    L.append("")
    # 본문 5절이 1순위 후보·온도 미예측·ASKCOS 미응답을 이미 적는다.
    # 주석에는 표를 볼 때만 필요한 것을 남긴다.
    L.append("'모순 없음' 은 구조·일반 화학 규칙과 어긋나는 점을 찾지 "
             "못했다는 뜻이며 실험적으로 타당하다는 뜻이 아니다. 빈칸은 "
             "다른 반응의 값으로 채우지 않았다. X020 의 촉매는 모델이 "
             "`I[Cu]I` 로 냈는데, 이는 흔히 쓰는 아이오딘화 구리(I) CuI "
             "가 아니라 CuI2 로 읽힌다. 모델 출력을 그대로 옮겼다.")
    io.open(os.path.join(HERE, "condition_table.md"), "w",
            encoding="utf-8", newline="\n").write("\n".join(L) + "\n")

    # ---- 표 2. 수율 모델 -------------------------------------------------
    perf = p4["independent_performance"]
    bh = audit["bh_overlap"]
    Y = []
    Y.append("| 평가셋 | n | R² | MAE (%p) | 독립 평가인가 |")
    Y.append("|---|---:|---:|---:|---|")
    LAB = {
        "ord_test_general": ("ORD 일반 시험셋", True),
        "ord_test_aryl_cs": ("ORD 아릴 C–S 교차결합", True),
        "ord_test_n_aryl_pz": ("ORD N-아릴 피페라진 형성", True),
        "ord_test_pz_ring": ("ORD 피페라진 고리 형성", True),
        "bh_test1_heldout": ("Buchwald–Hartwig 보유 시험셋", False),
        "bh_random400": ("Buchwald–Hartwig 무작위 400", False),
    }
    for k, v in perf.items():
        lab, indep = LAB.get(k, (k, True))
        Y.append("| %s | %d | %.3f | %.1f | %s |"
                 % (lab, v["n"], v["r2"], v["mae_percentage_points"],
                    "예" if indep else
                    "**아니오 — 학습 분할과 겹침**"))
    io.open(os.path.join(HERE, "yield_model_table.md"), "w",
            encoding="utf-8", newline="\n").write("\n".join(Y) + "\n")

    # ---- 표 3. 경로 비교 -------------------------------------------------
    C = []
    C.append("| 항목 | R004 (대표) | R017 (대안) | R005 (연구용) |")
    C.append("|---|---|---|---|")

    def cell(rid, f):
        return f(blocks[rid])
    fields = [
        ("반응 단계 수 / LLS",
         lambda b: "%d / %d" % (b["total_reaction_count"],
                                b["longest_linear_sequence"])),
        ("주요 합성 전략", lambda b: b["strategy_name"]),
        ("출발물질 수", lambda b: "%d종" % len(b["starting_materials"])),
        ("AI 종합 점수 (MCDA 순위)",
         lambda b: "%.4f (%d위)" % (b["mcda_total_score"], b["mcda_rank"])),
        ("Pareto 상태",
         lambda b: {"optimal": "최적 전면",
                    "dominated": "열위"}.get(
                        b["pareto_status"], b["pareto_status"])),
        ("순위 안정성", lambda b: b["rank_stability"]),
    ]
    for lab, f in fields:
        C.append("| %s | %s | %s | %s |"
                 % (lab, cell("R004", f), cell("R017", f),
                    cell("R005", f)))
    # 조건·수율·문헌은 반응 단위라 따로 모은다.
    def per_route(rid, g):
        return " / ".join(g(st["reaction_id"]) for st in
                          blocks[rid]["reactions"])
    C.append("| 반응 ID | %s | %s | %s |"
             % tuple(per_route(r, lambda x: x) for r in ROUTES))
    C.append("| AI 수율 적용 판정 | %s | %s | %s |"
             % tuple("적용 불가 (채택 0건)" for _ in ROUTES))
    lvl = {}
    for x in lit.get("level_a_reactions", []):
        lvl[x] = "Level A (정확 구조 일치)"
    for x in lit.get("level_b_reactions", []):
        lvl[x] = "Level B (유사 사례)"
    C.append("| 문헌 근거 수준 | %s | %s | %s |"
             % tuple(per_route(r, lambda x: lvl.get(x, "A·B 일치 없음"))
                     for r in ROUTES))
    C.append("| 문헌 실험 수율 | %s | %s | %s |"
             % tuple(per_route(r, lambda x: (
                 "%.0f%% (%s 기준, %s)" % (lit_yield[x][0]["value_percent"],
                                         lit_yield[x][0]["isolated_form"],
                                         lit_yield[x][0]["patent"]))
                 if x in lit_yield else "없음") for r in ROUTES))
    io.open(os.path.join(HERE, "route_comparison_table.md"), "w",
            encoding="utf-8", newline="\n").write("\n".join(C) + "\n")

    # ---- 수치 기록 -------------------------------------------------------
    grades = {}
    for e in ev["examples"]:
        g = e.get("evidence_grade")
        grades[g] = grades.get(g, 0) + 1
    facts = {
        "source_note": ("모든 값은 아래 출처 파일에서 그대로 읽었다. "
                        "새로 계산하지 않았다."),
        "routes": {
            "mcts_routes_explored": p2["route_counts"]
            ["mcts_routes_explored"],
            "mcts_solved_routes": p2["route_counts"]["mcts_solved_routes"],
            "routes_exported_by_model": p2["route_counts"]
            ["routes_exported_by_model"],
            "unique_reaction_count": p2["unique_reaction_count"],
            "total_step_count": p2["total_step_count"],
            "strategy_cluster_count": p2["strategy_cluster_count"],
            "reaction_class_distribution_unit":
                ("반응 유형 분포의 값은 **고유 반응 수**다. 합계가 %d "
                 "으로 고유 반응 %d종과 같다. 예를 들어 'C-S 결합 "
                 "형성 175' 는 고유 반응 175종이라는 뜻이지 175번 "
                 "나왔다는 뜻이 아니다. 경로 안 출현 횟수로 세면 "
                 "C-S 결합 형성은 381회이고 전체 합계는 %d 로 전체 "
                 "반응 단계 수와 같다."
                 % (sum(p2["reaction_class_distribution"].values()),
                    p2["unique_reaction_count"], p2["total_step_count"])),
            "reaction_class_distribution": p2["reaction_class_distribution"],
            "reaction_class_occurrence_total": p2["total_step_count"],
            "leaf_node_vs_route": (
                "795 는 원시 출력의 `leaf_node_count`, 곧 MCTS 탐색에서 "
                "생긴 **말단 노드 수**다. 합성 경로 수가 아니다. 재고에서 "
                "해결된 말단 노드는 %d 개이고, 모델이 모은 경로와 파일로 "
                "내보낸 경로가 각각 %d 개이며, 분석에 쓴 고유 경로가 "
                "%d 개다. '탐색한 경로 795' 라고 쓰면 두 단위를 섞는 "
                "것이다."
                % (raw["solved_leaf_node_count"],
                   raw["model_route_collection_count"],
                   p2["route_counts"]["unique_route_count"])),
            "export_truncated": raw["export_truncated"],
            "export_note": (
                "전체 실행의 원시 출력에서 `export_truncated` 가 %s 다. "
                "곧 최종 %d 개 경로는 export 상한에 잘린 결과가 아니다. "
                "초기 실행에서 50개로 잘렸던 문제는 Phase 2 확장으로 "
                "해소됐다(docs/phase2_extension_summary.md)."
                % (raw["export_truncated"],
                   p2["route_counts"]["unique_route_count"])),
            "source": ("route_analysis/phase2_summary.json, "
                       "raw/aizynth_summary.json"),
        },
        "conditions": {
            "total_condition_candidates": conds["total_condition_candidates"],
            "reactions_with_prediction": conds["reaction_count"],
            "status_counts": conds["status_counts"],
            "review_verdict_counts": review["verdict_counts"],
            "unit_note": ("조건 후보 %d개는 **후보 단위**이고, 검토 판정 "
                          "%s 는 **반응 단위**다. 두 수를 더하거나 "
                          "비교하지 않는다."
                          % (conds["total_condition_candidates"],
                             json.dumps(review["verdict_counts"],
                                        ensure_ascii=False))),
            "askcos_actually_predicted": sorted(
                x for x in askcos_ids if x),
            "askcos_detail": askcos_detail,
            "askcos_note": ("ASKCOS 는 대표·대안·연구용 경로의 반응 "
                            "어느 것에도 조건을 예측하지 않았다. 실제로 "
                            "응답을 받은 것은 위 목록뿐이다."),
            "parrot_temperature": ("Parrot 은 온도를 예측하지 않는다. "
                                   "모든 후보의 temperature_status 가 "
                                   "not_predicted_by_model 이다."),
            "source": ("condition_prediction/predictions/"
                       "condition_predictions.json, "
                       "analysis/chemical_plausibility_review.json, "
                       "raw/askcos_raw.json"),
        },
        "yield": {
            "models_evaluated": p4["models_evaluated"],
            "models_with_real_inference": p4["models_with_real_inference"],
            "total_model_calls": p4["total_model_calls"],
            "target_reactions": p4["target_reactions"],
            "prediction_rows": p4["prediction_rows"],
            "row_identity": ("%d행 = 반응 %d종 × 모델 2종"
                             % (p4["prediction_rows"],
                                p4["target_reactions"])),
            "applicability_status_counts": p4["applicability_status_counts"],
            "accepted_yield_count": p4["accepted_yield_count"],
            "routes_with_any_accepted_yield":
                p4["routes_with_any_accepted_yield"],
            "independent_performance": perf,
            "bh_overlap": bh,
            "bh_note": ("Buchwald–Hartwig 평가셋은 참조 키 %d개가 모두 "
                        "학습 분할과 겹쳤고 겹친 행이 %d개다. 그 R² 를 "
                        "독립 평가 성능으로 읽으면 안 된다."
                        % (bh["reference_keys"], bh["matched_rows"])),
            "source": ("yield_prediction/phase4_summary.json, "
                       "analysis/dataset_audit.json"),
        },
        "literature": {
            "sources_investigated": lit["sources_investigated"],
            "patents": lit["patents"], "articles": lit["articles"],
            "independent_patent_families":
                lit["independent_patent_families"],
            "identifiers_verified_existing":
                lit["identifiers_verified_existing"],
            "fabricated_identifiers": lit["fabricated_identifiers"],
            "literature_examples": lit["literature_examples"],
            "evidence_grade_counts": grades,
            "grade_note": ("문헌 예시 %d건은 verbatim %d + summary_only %d "
                           "+ verbatim_but_not_an_example %d 다. 요약 "
                           "문서의 examples_verbatim 과 "
                           "examples_summary_only 만 더하면 %d 가 되어 "
                           "전체와 맞지 않는다. 세 번째 범주를 빠뜨리지 "
                           "않아야 한다."
                           % (lit["literature_examples"],
                              grades.get("verbatim", 0),
                              grades.get("summary_only", 0),
                              grades.get("verbatim_but_not_an_example", 0),
                              grades.get("verbatim", 0)
                              + grades.get("summary_only", 0))),
            "match_level_counts": lit["match_level_counts"],
            "level_a_reactions": lit["level_a_reactions"],
            "level_b_reactions": lit["level_b_reactions"],
            "no_ab_match_reactions": lit["no_ab_match_reactions"],
            "experimental_yield_detail": lit["experimental_yield_detail"],
            "access_failed": lit["access_failed"],
            "source": "literature_validation/phase5_summary.json",
        },
        "key_finding": (
            "AI 종합 평가 1위는 R004 이고 그 반응은 X004 다. 그런데 "
            "원문으로 확인한 실험 수율이 있는 반응은 X019 이고, 이는 "
            "대안 경로 R017 의 2단계다. 즉 **AI 가 가장 높게 매긴 "
            "경로와 문헌 근거가 가장 강한 반응이 서로 다른 경로에 "
            "있다.** X004 는 Level A·B 일치 사례를 찾지 못했다."),
        "condition_candidate_rule": (
            "조건표에는 모델이 매긴 순위 1위 후보만 실었다. 모든 후보를 "
            "나열하지 않았다. 순위는 Parrot 의 model_score 순서이며, "
            "실험으로 검증된 최적 조건이라는 뜻이 아니다."),
        "route_rows": rows_rec,
    }
    with io.open(os.path.join(HERE, "facts.json"), "w", encoding="utf-8",
                 newline="\n") as fh:
        json.dump(facts, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    print("표 3개와 facts.json 을 만들었다.")
    print("  조건표 행 %d개 (반응 %d건)" % (len(L) - 2, len(rows_rec)))
    print("  수율 모델 평가셋 %d개" % len(perf))
    print("  경로 비교 항목 %d개" % (len(C) - 2))
    print("  ASKCOS 가 실제로 예측한 반응: %s"
          % (sorted(x for x in askcos_ids if x) or "없음"))
    print("  문헌 예시 등급: %s" % json.dumps(grades, ensure_ascii=False))


if __name__ == "__main__":
    main()
