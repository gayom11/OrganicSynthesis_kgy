# -*- coding: utf-8 -*-
"""Phase 2 결과의 재현성과 내부 일관성을 검사한다.

두 가지를 한다.

1. --compare-with 를 주면 두 분석 결과 폴더의 핵심 항목을 비교한다.
   시각·경로 같은 메타데이터는 빼고 분석 결과만 본다.
2. 한 폴더 안에서 수치들이 서로 맞는지 검사한다.
   (집계 항등식, CSV 와 JSON 의 일치, 그림과 데이터의 일치 등)

출력: phase2_reproducibility.json / phase2_consistency.json
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict

import routelib as R
import score_routes as S

# 재현되어야 하는 핵심 항목. (이름, 파일, 읽는 함수)
def _get(doc, path):
    cur = doc
    for part in path.split("."):
        if cur is None:
            return None
        if isinstance(cur, list):
            try:
                cur = cur[int(part)]
                continue
            except (ValueError, IndexError):
                return None
        cur = cur.get(part)
    return cur


COMPARE_ITEMS = [
    ("원본 경로 수", "deduplication_summary.json", "original_route_count"),
    ("유효 경로 수", "route_validation.json", "status_counts.valid"),
    ("완전 중복 경로 수", "deduplication_summary.json", "exact_duplicate_count"),
    ("고유 경로 수", "deduplication_summary.json", "unique_route_count"),
    ("집계 항등식 성립", "deduplication_summary.json", "count_identity_holds"),
    ("서로 다른 구조 서명 수", "deduplication_summary.json",
     "distinct_structural_signature_count"),
    ("고유 반응 수", "reaction_registry.json", "unique_reaction_count"),
    ("전체 단계 수", "reaction_registry.json", "total_step_count"),
    ("반응 유형 분포", "reaction_registry.json", "reaction_class_distribution"),
    ("전략군 수", "strategy_clusters.json", "strategy_cluster_count"),
    ("군집 수", "route_clusters.json", "cluster_count"),
    ("군집 임계값", "route_clusters.json", "threshold"),
    ("전략군 일치도", "route_clusters.json",
     "strategy_cluster_agreement_fraction"),
    ("타당성 상태 분포", "chemical_review_notes.json", "status_counts"),
    ("수율 적용 상태 분포", "yield_model_candidate_reactions.json",
     "status_counts"),
    ("수율 후보 반응 수", "yield_model_candidate_reactions.json",
     "candidate_count"),
    ("평가 통과 경로 수", "scoring_breakdown.json", "prefilter.passed_count"),
    ("순위 기여 못 하는 지표", "scoring_breakdown.json",
     "non_contributing_metrics"),
    ("Pareto 최적 경로", "pareto_analysis.json", "pareto_front_route_ids"),
    ("시나리오별 1위", "sensitivity_summary.json", "scenario_top1_routes"),
    ("순위 안정성 분포", "sensitivity_summary.json", "stability_distribution"),
    ("대표 경로", "selected_routes.json", "primary_route.route_id"),
    ("대표 경로 점수", "selected_routes.json", "primary_route.mcda_total_score"),
    ("대안 경로", "selected_routes.json", "alternative_route.route_id"),
    ("연구용 경로", "selected_routes.json", "research_route.route_id"),
    ("Phase 1 경로 순위", "representative_route_decision.json",
     "phase1_route_mcda_rank"),
]

# 경로별로 비교할 CSV 열
COMPARE_CSV = [
    ("route_metrics.csv", "route_id",
     ["total_reaction_count", "longest_linear_sequence",
      "unique_starting_material_count", "sm_sa_score_max",
      "data_completeness_fraction"]),
    ("route_scoring.csv", "route_id", ["rank", "total_score"]),
    ("route_signatures.json", None, None),   # 특별 처리
]


def collect(dirpath):
    """비교에 쓸 값을 모은다."""
    out = OrderedDict()
    for label, fname, path in COMPARE_ITEMS:
        doc = R.read_json_or_none(os.path.join(dirpath, fname))
        out[label] = _get(doc, path) if doc else None
    # 경로 서명
    sig = R.read_json_or_none(os.path.join(dirpath, "route_signatures.json"))
    if sig:
        out["경로 서명 전체"] = {s["route_id"]: s["route_hash"]
                              for s in sig["signatures"]}
    # 경로별 지표·점수
    for fname, key, cols in COMPARE_CSV:
        if cols is None:
            continue
        p = os.path.join(dirpath, fname)
        if not os.path.exists(p):
            out[fname] = None
            continue
        rows = S.read_csv_rows(p)
        out[fname] = {r[key]: {c: r.get(c) for c in cols} for r in rows}
    return out


def compare(a, b):
    diffs = []
    same = 0
    for k in a:
        va, vb = a.get(k), b.get(k)
        if va == vb:
            same += 1
        else:
            detail = None
            if isinstance(va, dict) and isinstance(vb, dict):
                keys = set(va) | set(vb)
                detail = {kk: {"a": va.get(kk), "b": vb.get(kk)}
                          for kk in sorted(keys)
                          if va.get(kk) != vb.get(kk)}
                detail = dict(list(detail.items())[:10])
            diffs.append(OrderedDict([("item", k), ("a", va if not isinstance(va, dict) else "(dict)"),
                                      ("b", vb if not isinstance(vb, dict) else "(dict)"),
                                      ("differing_entries", detail)]))
    return same, diffs


# ---------------------------------------------------------------------------
# 내부 일관성 검사
# ---------------------------------------------------------------------------
def consistency_checks(d):
    checks = []

    def add(name, ok, detail):
        checks.append(OrderedDict([("check", name),
                                   ("passed", bool(ok)),
                                   ("detail", detail)]))

    J = lambda n: R.read_json_or_none(os.path.join(d, n))
    C = lambda n: (S.read_csv_rows(os.path.join(d, n))
                   if os.path.exists(os.path.join(d, n)) else [])

    dedup = J("deduplication_summary.json") or {}
    n_orig = dedup.get("original_route_count")
    n_uniq = dedup.get("unique_route_count")
    n_dup = dedup.get("exact_duplicate_count")
    n_exc = dedup.get("excluded_by_validation_count")
    if None not in (n_orig, n_uniq, n_dup, n_exc):
        add("집계 항등식 (원본 = 고유 + 중복 + 제외)",
            n_orig == n_uniq + n_dup + n_exc,
            "%d = %d + %d + %d" % (n_orig, n_uniq, n_dup, n_exc))

    norm = J("normalized_routes.json") or {}
    uniq = J("unique_routes.json") or {}
    add("정규화 경로 수와 원본 경로 수 일치",
        norm.get("route_count") == n_orig,
        "normalized=%s dedup_original=%s" % (norm.get("route_count"), n_orig))
    add("고유 경로 파일의 경로 수 일치",
        uniq.get("unique_route_count") == n_uniq == len(uniq.get("routes") or []),
        "declared=%s listed=%s dedup=%s" % (uniq.get("unique_route_count"),
                                            len(uniq.get("routes") or []), n_uniq))

    rxn = J("reaction_registry.json") or {}
    total_steps_declared = rxn.get("total_step_count")
    total_steps_actual = sum(len(r["reactions"]) for r in (norm.get("routes") or []))
    add("반응 단계 수 합계 일치",
        total_steps_declared == total_steps_actual,
        "registry=%s normalized=%s" % (total_steps_declared, total_steps_actual))

    add("고유 반응 수와 CSV 행 수 일치",
        rxn.get("unique_reaction_count") == len(C("reaction_registry.csv")),
        "json=%s csv=%s" % (rxn.get("unique_reaction_count"),
                            len(C("reaction_registry.csv"))))

    metrics = C("route_metrics.csv")
    add("경로 지표 행 수와 고유 경로 수 일치",
        len(metrics) == n_uniq, "csv=%d unique=%s" % (len(metrics), n_uniq))

    scoring = C("route_scoring.csv")
    ranking = C("route_ranking.csv")
    add("평가 CSV 와 순위 CSV 행 수 일치",
        len(scoring) == len(ranking),
        "scoring=%d ranking=%d" % (len(scoring), len(ranking)))
    ids_s = {r["route_id"] for r in scoring}
    ids_r = {r["route_id"] for r in ranking}
    add("평가 CSV 와 순위 CSV 의 경로 ID 집합 일치", ids_s == ids_r,
        "차집합 %s" % sorted(ids_s ^ ids_r)[:5])

    # 전략군 배정 합계
    strat = J("strategy_clusters.json") or {}
    cl_sum = sum(c["route_count"] for c in (strat.get("clusters") or []))
    add("전략군 경로 수 합계와 고유 경로 수 일치", cl_sum == n_uniq,
        "clusters=%d unique=%s" % (cl_sum, n_uniq))

    # 선정 경로가 실제로 존재하는가
    sel = J("selected_routes.json") or {}
    known = {r["route_id"] for r in (uniq.get("routes") or [])}
    for role in ("primary", "alternative", "research"):
        blk = sel.get(role + "_route")
        if blk:
            add("선정 경로 %s 가 고유 경로에 존재" % role,
                blk["route_id"] in known, blk["route_id"])

    # 요약 파일과 원본 수치 일치
    summ = J("phase2_summary.json") or {}
    rc = summ.get("route_counts") or {}
    add("요약의 고유 경로 수가 중복 제거 결과와 일치",
        rc.get("unique_route_count") == n_uniq,
        "summary=%s dedup=%s" % (rc.get("unique_route_count"), n_uniq))
    add("요약의 고유 반응 수가 반응 등기부와 일치",
        summ.get("unique_reaction_count") == rxn.get("unique_reaction_count"),
        "summary=%s registry=%s" % (summ.get("unique_reaction_count"),
                                    rxn.get("unique_reaction_count")))
    sp = summ.get("selected_primary_route") or {}
    add("요약의 대표 경로가 선정 결과와 일치",
        sp.get("route_id") == ((sel.get("primary_route") or {}).get("route_id")),
        "summary=%s selected=%s" % (sp.get("route_id"),
                                    (sel.get("primary_route") or {}).get("route_id")))

    # 수율 예측값이 만들어지지 않았는지
    yld = J("yield_model_candidate_reactions.json") or {}
    produced = [r["reaction_id"] for r in (yld.get("reactions") or [])
                if r.get("predicted_yield") is not None]
    add("수율 예측값이 생성되지 않았다", not produced,
        "생성된 수율 %d건" % len(produced))

    # 그림이 실제로 존재하는가
    man = J("figure_manifest.json") or {}
    missing = []
    for k, v in (man.get("figures") or {}).items():
        if not os.path.exists(os.path.join(d, "figures", v["file"])):
            missing.append(v["file"])
    add("manifest 에 적힌 그림 파일이 모두 존재", not missing,
        "없는 파일 %s" % missing[:5])

    # 선정 경로 그림이 선정 결과와 맞는가
    for role, figkey in (("primary", "figure_14"), ("alternative", "figure_15"),
                         ("research", "figure_16")):
        blk = sel.get(role + "_route")
        fig = (man.get("figures") or {}).get(figkey)
        if blk and fig:
            rid = (fig.get("data") or {}).get("route_id")
            add("%s 그림의 경로 ID 가 선정 결과와 일치" % role,
                rid == blk["route_id"],
                "figure=%s selected=%s" % (rid, blk["route_id"]))

    # 근거 파일의 값이 원본과 일치
    evi = J("report_evidence.json") or {}
    bad = []
    for e in (evi.get("evidence") or []):
        if e["claim_type"] == "route_count" and \
                e["source_field"] == "unique_route_count":
            if e["verified_value"] != n_uniq:
                bad.append(e["evidence_id"])
        if e["claim_type"] == "reaction_count" and \
                e["source_field"] == "unique_reaction_count":
            if e["verified_value"] != rxn.get("unique_reaction_count"):
                bad.append(e["evidence_id"])
    add("근거 파일의 수치가 원본과 일치", not bad, "불일치 %s" % bad)

    # 가중치 합
    sb = J("scoring_breakdown.json") or {}
    add("평가 가중치 합이 1.0", abs((sb.get("weight_sum") or 0) - 1.0) < 1e-9,
        "weight_sum=%s" % sb.get("weight_sum"))
    sens = J("sensitivity_summary.json") or {}
    bad_w = [k for k, v in (sens.get("scenarios") or {}).items()
             if v.get("weight_sum") != 100]
    add("모든 시나리오의 가중치 합이 100", not bad_w, "틀린 시나리오 %s" % bad_w)

    return checks


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="Phase 2 재현성·일관성 검사")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--compare-with", default=None,
                    help="비교할 다른 분석 결과 폴더")
    args = ap.parse_args(argv)

    d = args.output_dir
    checks = consistency_checks(d)
    passed = sum(1 for c in checks if c["passed"])
    cons = OrderedDict([
        ("generated_at", R.utc_now()),
        ("target_dir", os.path.basename(os.path.normpath(d))),
        ("check_count", len(checks)),
        ("passed_count", passed),
        ("failed_count", len(checks) - passed),
        ("checks", checks),
    ])
    R.write_json(os.path.join(d, "phase2_consistency.json"), cons)
    print("내부 일관성 검사 %d개 중 %d개 통과." % (len(checks), passed))
    for c in checks:
        if not c["passed"]:
            print("  실패: %s — %s" % (c["check"], c["detail"]))

    rc = 0 if passed == len(checks) else 1

    if args.compare_with:
        a = collect(args.compare_with)
        b = collect(d)
        same, diffs = compare(a, b)
        rep = OrderedDict([
            ("generated_at", R.utc_now()),
            ("reference_dir", os.path.basename(
                os.path.normpath(args.compare_with))),
            ("target_dir", os.path.basename(os.path.normpath(d))),
            ("excluded_from_comparison",
             ["generated_at", "실행 경로", "소요 시간 등 메타데이터"]),
            ("item_count", len(a)),
            ("identical_count", same),
            ("different_count", len(diffs)),
            ("reproducible", len(diffs) == 0),
            ("differences", diffs),
        ])
        R.write_json(os.path.join(d, "phase2_reproducibility.json"), rep)
        print("\n재현성 비교: 항목 %d개 중 %d개 일치, %d개 불일치."
              % (len(a), same, len(diffs)))
        for diff in diffs[:10]:
            print("  다름: %s  (기준=%s / 대상=%s)"
                  % (diff["item"], diff["a"], diff["b"]))
            if diff["differing_entries"]:
                for k, v in list(diff["differing_entries"].items())[:3]:
                    print("      %s: %s -> %s" % (k, v["a"], v["b"]))
        if diffs:
            rc = 1
        else:
            print("  핵심 분석 결과가 모두 같다.")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
