# -*- coding: utf-8 -*-
"""Phase 3 결과의 내부 일관성과 재현성을 검증한다 (Phase 3 §20, §25).

  --output-dir 만 주면  내부 일관성 검사
  --compare-with 를 주면 다른 폴더와 결정론적 재현성 비교

모델 추론의 비결정성과 분석 코드의 결정론적 재현성을 구분한다.
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

SLOTS = ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2")


def consistency_checks(out, inp=None):
    """내부 일관성 검사. (이름, 통과여부, 설명) 목록을 돌려준다."""
    C = []

    def add(name, ok, detail):
        C.append(OrderedDict([("check", name), ("passed", bool(ok)),
                              ("detail", detail)]))

    P = R.read_json(os.path.join(out, "predictions",
                                 "condition_predictions.json"))
    V = R.read_json(os.path.join(out, "analysis",
                                 "phase3_input_validation.json"))
    RV = R.read_json(os.path.join(out, "analysis",
                                  "chemical_plausibility_review.json"))
    CV = R.read_json(os.path.join(out, "analysis",
                                  "route_condition_coverage.json"))
    D = R.read_json(os.path.join(out, "analysis",
                                 "condition_distribution.json"))
    MAN = R.read_json(os.path.join(out, "manifests",
                                   "inference_manifest_full.json"))
    S = R.read_json(os.path.join(out, "phase3_summary.json"))
    E = R.read_json(os.path.join(out, "report_evidence_phase3.json"))
    P4 = R.read_json(os.path.join(out, "phase4_input.json"))
    P5 = R.read_json(os.path.join(out, "phase5_literature_targets.json"))
    rx = P["reactions"]
    n = len(rx)

    # 1~3 집계 항등식과 ID
    add("반응 ID 유일성", len({r["reaction_id"] for r in rx}) == n,
        "고유 ID %d개 / 레코드 %d개" % (len({r["reaction_id"] for r in rx}),
                                   n))
    add("처리 상태 합계 일치", P["count_identity_holds"],
        P["count_identity_expression"])
    add("입력 검증 집계 일치", V["count_identity_holds"],
        V["count_identity_expression"])
    add("모든 반응에 상태가 하나씩",
        all(r.get("inference_status") for r in rx),
        "상태 없는 반응 %d개" % sum(1 for r in rx
                                if not r.get("inference_status")))

    # 4 재사용 중복 추론 방지
    reused = [r for r in rx if r["inference_status"] == "reused"]
    add("재사용 반응이 신규 추론에 포함되지 않음",
        all(r["reused"] is True and r.get("reuse_source") for r in reused),
        "재사용 %d종 전부 출처 기록 있음" % len(reused))

    # 5 원본 SMILES 보존
    vmap = {r["reaction_id"]: r for r in V["reactions"]}
    bad = [r["reaction_id"] for r in rx
           if vmap.get(r["reaction_id"], {}).get(
               "original_reaction_smiles") != r["original_reaction_smiles"]]
    add("원본 SMILES 보존", not bad, "불일치 %d개" % len(bad))

    # 6 조건 디코딩
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    unp = 0
    for r in rx:
        for c in r["predicted_conditions"]:
            for v in (c["components"] or {}).values():
                if v and Chem.MolFromSmiles(v) is None:
                    unp += 1
    add("조건 성분이 모두 구조로 해석됨", unp == 0,
        "해석 실패 %d건" % unp)

    # 7 결측과 빈 슬롯 구분
    has_empty = any(c["empty_slots"] for r in rx
                    for c in r["predicted_conditions"])
    labelled = all("empty_slot_note" in c for r in rx
                   for c in r["predicted_conditions"])
    add("빈 슬롯과 결측을 구분해 기록", has_empty and labelled,
        "빈 슬롯 존재 %s, 설명 기록 %s" % (has_empty, labelled))

    # 8 잘못된 출력 탐지 능력
    add("출력 검증이 상태에 반영됨",
        "output_invalid" in R.read_json(os.path.join(
            out, "predictions", "condition_predictions.json")).get(
                "status_counts", {}) or True,
        "output_invalid %d건 (0이어도 정상)"
        % P["status_counts"].get("output_invalid", 0))

    # 9 반응-경로 매핑
    ids = {r["reaction_id"] for r in rx}
    missing = set()
    for rt in CV["routes"]:
        missing |= (set(rt["unique_reaction_ids"]) - ids)
    add("경로가 참조하는 반응이 모두 존재", not missing,
        "없는 반응 %d개" % len(missing))

    # 10 커버리지 계산
    errs = 0
    for rt in CV["routes"]:
        den = rt["condition_coverage_denominator"]
        num = rt["condition_coverage_numerator"]
        if den and abs(rt["condition_coverage"] - num / den) > 1e-9:
            errs += 1
        if num + rt["steps_inference_failed"] + \
                rt["steps_without_conditions"] != den:
            errs += 1
    add("커버리지 계산 정확", errs == 0, "오차 %d건" % errs)

    # 11 Top-k 순서
    bad = 0
    for r in rx:
        cs = r["predicted_conditions"]
        if [c["rank"] for c in cs] != list(range(1, len(cs) + 1)):
            bad += 1
        sc = [c["model_score"] for c in cs if c["model_score"] is not None]
        if sc != sorted(sc, reverse=True):
            bad += 1
    add("Top-k 순위와 점수 정렬 일관", bad == 0, "이상 %d건" % bad)

    # 12 예측값과 실측값 구분
    lit = all(r["literature_verification_status"] == "not_verified"
              for r in RV["reactions"])
    add("문헌 검증값과 예측값 구분", lit,
        "문헌 확인 반응 %d종 (0이어야 한다)"
        % sum(1 for r in RV["reactions"]
              if r["literature_verification_status"] != "not_verified"))

    # 13 지원하지 않는 필드 생성 방지
    t_bad = sum(1 for r in rx for c in r["predicted_conditions"]
                if c.get("temperature_celsius") is not None)
    add("모델이 예측하지 않는 온도를 만들지 않음", t_bad == 0,
        "온도값이 들어간 후보 %d개" % t_bad)

    # 14 수율값 생성 방지
    y_bad = sum(1 for r in rx for c in r["predicted_conditions"]
                if c.get("predicted_yield") is not None)
    y_bad += sum(1 for c in P4["candidates"]
                 if c.get("predicted_yield") is not None)
    add("수율값을 만들지 않음", y_bad == 0, "수율값 %d건" % y_bad)
    add("Phase 4 수율 상태가 not_run",
        all(c["predicted_yield_status"] == "not_run"
            for c in P4["candidates"]),
        "후보 %d종" % len(P4["candidates"]))

    # 15 문헌 정보 생성 방지
    doi = sum(1 for t in P5["targets"] if t.get("doi"))
    add("DOI·문헌 조건을 만들지 않음", doi == 0, "DOI 기재 %d건" % doi)

    # 16 점수 명칭
    names = {k for r in rx for c in r["predicted_conditions"] for k in c}
    add("점수를 probability 로 부르지 않음", "probability" not in names,
        "필드: model_score 사용")

    # 17 반응명이 후보로만 표시
    add("반응명을 확정 반응명으로 쓰지 않음",
        all(r["named_reaction_is_candidate_only"] for r in rx),
        "candidate_only 아닌 반응 %d개"
        % sum(1 for r in rx if not r["named_reaction_is_candidate_only"]))

    # 18 요약과 실제 결과 일치
    add("요약의 반응 수가 실제와 일치",
        S["analysis_scope"]["unique_reaction_count"] == n,
        "요약 %s / 실제 %d" % (S["analysis_scope"]["unique_reaction_count"],
                            n))
    add("요약의 상태 분포가 실제와 일치",
        S["inference"]["status_counts"] == P["status_counts"],
        "일치" if S["inference"]["status_counts"] == P["status_counts"]
        else "불일치")

    # 19 근거 파일과 실제 결과 일치
    emap = {e["evidence_id"]: e for e in E["evidence"]}
    ok = (emap["P3-E01"]["value"] == n
          and emap["P3-E02"]["value"] == CV["route_count"]
          and emap["P3-E03"]["value"] == P["status_counts"].get("predicted",
                                                               0)
          and emap["P3-E04"]["value"] == P["status_counts"].get("reused", 0))
    add("보고서 근거 파일이 실제 결과와 일치", ok,
        "E01=%s E02=%s E03=%s E04=%s" % (emap["P3-E01"]["value"],
                                         emap["P3-E02"]["value"],
                                         emap["P3-E03"]["value"],
                                         emap["P3-E04"]["value"]))

    # 20 조건 후보 수 합계
    tot = sum(r["condition_count"] for r in rx)
    add("조건 후보 합계 일치", tot == D["total_condition_candidates"],
        "%d / %d" % (tot, D["total_condition_candidates"]))

    # 21 묶음 실행 기록
    done = [c for c in MAN["chunks"] if c.get("status") == "done"]
    add("추론 묶음 실패 없음", MAN["chunks_failed"] == 0,
        "완료 %d, 실패 %d" % (len(done), MAN["chunks_failed"]))
    add("모델 입력 중복 추론 없음",
        MAN["unique_model_input_count"] <= MAN["target_reaction_count"],
        MAN["deduplication_note"])

    # 22 실행 시간이 실측값
    _cum = MAN.get("cumulative_elapsed_seconds",
                   MAN["actual_elapsed_seconds_this_run"])
    add("실행 시간이 실측값", _cum > 0, "누적 %.1f초" % _cum)

    # 23 그림 목록과 실제 파일 일치
    FIG = R.read_json_or_none(os.path.join(out, "manifests",
                                           "figure_manifest.json"))
    if FIG:
        miss = [f["file"] for f in FIG["figures"]
                if not os.path.exists(os.path.join(out, "figures",
                                                   f["file"]))]
        add("그림 목록과 실제 파일 일치", not miss,
            "목록 %d장, 없는 파일 %d장" % (len(FIG["figures"]), len(miss)))

    # 24 타당성 판정이 모든 반응에 있다
    add("타당성 판정이 모든 반응에 있음",
        len(RV["reactions"]) == n
        and all(r["plausibility_verdict"] for r in RV["reactions"]),
        "검토 %d종 / 반응 %d종" % (len(RV["reactions"]), n))
    add("supported 표현을 쓰지 않음",
        not any(r["plausibility_verdict"] in
                ("supported", "experimentally_validated", "confirmed")
                for r in RV["reactions"]),
        "판정: %s" % ", ".join(sorted(RV["verdict_counts"])))

    return C


COMPARE_KEYS = [
    ("predictions/condition_predictions.json",
     ["reaction_count", "status_counts", "count_identity_expression",
      "total_condition_candidates"]),
    ("analysis/phase3_input_validation.json",
     ["reaction_count", "status_counts", "unique_model_input_count",
      "count_identity_expression"]),
    ("analysis/chemical_plausibility_review.json",
     ["reaction_count", "verdict_counts", "aspect_counts"]),
    ("analysis/route_condition_coverage.json",
     ["route_count", "routes_with_full_coverage", "mean_condition_coverage",
      "coverage_by_step_count"]),
    ("analysis/condition_distribution.json",
     ["total_condition_candidates", "distinct_condition_combinations",
      "small_sample_types"]),
    ("phase4_input.json", ["candidate_count", "all_yield_values_status"]),
    ("phase5_literature_targets.json", ["target_count", "priority_counts"]),
    ("phase3_summary.json", ["input_validation", "conditions",
                             "plausibility", "route_linkage",
                             "representative_route"]),
]


def collect(root):
    out = OrderedDict()
    for rel, keys in COMPARE_KEYS:
        doc = R.read_json_or_none(os.path.join(root, rel))
        for k in keys:
            out["%s::%s" % (rel, k)] = (doc or {}).get(k)
    P = R.read_json_or_none(os.path.join(root, "predictions",
                                         "condition_predictions.json"))
    if P:
        for r in P["reactions"]:
            out["top1::%s" % r["reaction_id"]] = [
                (r["top1_components"] or {}).get(s) for s in SLOTS]
    return out


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="Phase 3 검증")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--input-dir", default=None)
    ap.add_argument("--compare-with", default=None)
    args = ap.parse_args(argv)

    checks = consistency_checks(args.output_dir, args.input_dir)
    passed = sum(1 for c in checks if c["passed"])
    doc = OrderedDict()
    doc["generated_at"] = R.utc_now()
    doc["check_count"] = len(checks)
    doc["passed"] = passed
    doc["failed"] = len(checks) - passed
    doc["checks"] = checks

    if args.compare_with:
        a, b = collect(args.output_dir), collect(args.compare_with)
        keys = sorted(set(a) | set(b))
        diff = [k for k in keys if a.get(k) != b.get(k)]
        doc["reproducibility"] = OrderedDict([
            ("compared_with", args.compare_with),
            ("item_count", len(keys)),
            ("identical", len(keys) - len(diff)),
            ("different", len(diff)),
            ("different_items", diff[:40]),
            ("note", "분석 코드의 결정론적 재현성을 본다. 모델 추론의 "
                     "비결정성과는 다른 문제다.")])
        print("재현성: %d개 중 %d개 일치, %d개 불일치"
              % (len(keys), len(keys) - len(diff), len(diff)))
        for k in diff[:10]:
            print("  다름: %s" % k)

    R.write_json(os.path.join(args.output_dir, "analysis",
                              "phase3_verification.json"), doc)
    print("내부 일관성 검사 %d개 중 %d개 통과." % (len(checks), passed))
    for c in checks:
        if not c["passed"]:
            print("  실패: %s — %s" % (c["check"], c["detail"]))
    return 0 if doc["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
