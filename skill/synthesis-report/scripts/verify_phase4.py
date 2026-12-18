# -*- coding: utf-8 -*-
"""Phase 4 결과의 내부 일관성과 금지 사항 준수를 확인한다 (§22, §23, §25)."""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys


def load(*p):
    with open(os.path.join(*p), encoding="utf-8") as fh:
        return json.load(fh)


def load_opt(*p):
    """없으면 None 을 돌려준다.

    기록이 없을 때 죽는 대신 '미확인' 으로 남기려고 쓴다. 없는 기록을
    통과로 바꾸지는 않는다 — 미확인은 실패로 센다.
    """
    try:
        return load(*p)
    except (OSError, ValueError):
        return None


def rows(*p):
    with open(os.path.join(*p), encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--yield-dir", required=True)
    ap.add_argument("--route-analysis", required=True)
    args = ap.parse_args(argv)

    YD = args.yield_dir
    AN, PR, MF, RM = (os.path.join(YD, x) for x in
                      ("analysis", "predictions", "manifests",
                       "raw_model_outputs"))
    checks = []

    def ck(name, ok, detail=""):
        checks.append({"check": name, "passed": bool(ok), "detail": str(detail)})

    pred = rows(PR, "yield_predictions.csv")
    ass = rows(AN, "applicability_assessment.csv")
    met = load(AN, "heldout_metrics.json")
    comp = rows(AN, "yield_model_comparison.csv")
    sel = load(AN, "selected_route_yield_results.json")["routes"]
    rsum = rows(AN, "route_yield_summary.csv")
    cov = load(AN, "route_yield_coverage.json")
    acc = load(PR, "accepted_yields.json")
    rej = load(PR, "rejected_predictions.json")
    man = load(MF, "yield_inference_manifest.json")
    # 이 둘은 Phase 4 때 손으로 만들어졌고 만드는 코드가 Skill 에 없다.
    # 새 물질에서는 없을 수 있다. 없으면 미확인으로 남긴다.
    base = load_opt(MF, "baseline_manifest.json")
    rl = {i["reaction_id"]: i for i in load(
        args.route_analysis, "phase3_reaction_list.json")["reactions"]}

    # --- 개수 일관성 ---
    ck("예측 행 수 = 적용성 판정 행 수", len(pred) == len(ass),
       "%d vs %d" % (len(pred), len(ass)))
    ck("채택 + 미채택 = 전체", acc["count"] + rej["count"] == len(pred),
       "%d + %d = %d" % (acc["count"], rej["count"], len(pred)))
    # 357, 714 는 보티옥세틴의 수였다. 물질이 바뀌면 틀린다.
    # 지켜야 할 성질은 '행 수 = 반응 종수 x 조건변형 종수' 이다.
    n_rx = len({r["reaction_id"] for r in pred})
    variants = {r.get("condition_variant") for r in pred}
    variants.discard(None)
    n_var = len(variants) or 1
    ck("예측 행 수 = 반응 종수 x 조건변형 종수",
       len(pred) == n_rx * n_var,
       "%d = %d x %d" % (len(pred), n_rx, n_var))
    ck("모든 반응 ID 가 Phase 3 목록에 있다",
       all(r["reaction_id"] in rl for r in pred))

    # --- 금지 사항 ---
    bad = [r for r in pred if r["applicability_status"] != "applicable"
           and r["accepted_yield_percent"] not in ("", "None")]
    ck("§25.2 적용 범위 밖 출력을 수율로 채택하지 않음", not bad, len(bad))

    empty = [r for r in pred if not r["model_output_percent"]]
    ck("모델 출력값을 모두 보존", not empty, len(empty))

    noreason = [r for r in pred if r["applicability_status"] != "applicable"
                and not r["rejection_reason"].strip()]
    ck("§25.14 미채택 사유를 모두 기록", not noreason, len(noreason))

    bh_used = [r for r in ass if r["evidence_eval_set"].startswith("bh_")]
    ck("§25.6 중복 확인된 집합을 판정 근거로 쓰지 않음", not bh_used, len(bh_used))

    es = met["evaluation_sets"]
    # BH 집합이 돌지 않은 실행도 있다. 그때 independent_validation 항목
    # 자체가 없어서 KeyError 로 죽었다. 돌지 않은 것은 미확인으로 남긴다.
    # 돌지 않은 것을 통과로 바꾸지 않는다.
    bh_keys = ("bh_test1_heldout", "bh_random400")
    bh_not_run = [k for k in bh_keys
                  if (es.get(k) or {}).get("status") != "measured"]
    if bh_not_run:
        ck("§25.6 BH 평가의 중복을 공개", False,
           "미확인 — %s 가 돌지 않았다 (status=%s)"
           % (", ".join(bh_not_run),
              (es.get(bh_not_run[0]) or {}).get("status")))
    else:
        ck("§25.6 BH 평가의 중복을 공개",
           all(not es[k].get("independent_validation") for k in bh_keys))

    thr = met["criteria"]["MIN_R2"]
    ck("§25.8 판정 기준을 사후에 바꾸지 않음 (기준 R2 = 0.50)", thr == 0.50, thr)

    # 적용 가능 판정이 0건인 것이 측정값과 모순되지 않는지
    indep = {k: v for k, v in es.items()
             if v.get("status") == "measured" and v.get("independent_validation")}
    over = [k for k, v in indep.items()
            if v.get("r2") is not None and v["r2"] >= thr]
    ck("독립 평가 R2 가 기준을 넘는 집합이 없다 (채택 0건과 일관)",
       not over, over)

    # --- 전체 수율 ---
    bad_overall = [rid for rid, r in sel.items()
                   if r["overall_yield_percent"] is not None]
    ck("유효 단계 수율 없이 전체 경로 수율을 내지 않음", not bad_overall,
       bad_overall)

    # --- 경로 연결 ---
    mism = []
    for rid, r in sel.items():
        for s in r["steps"]:
            if s["forward_reaction_smiles"] != rl[s["reaction_id"]]["forward_reaction_smiles"]:
                mism.append(s["reaction_id"])
    ck("§25.10 다른 반응의 결과를 연결하지 않음", not mism, mism)

    # R004/R017/R005 는 보티옥세틴의 경로 ID 였다. 상류 선정 결과와
    # 맞추는 것이 지켜야 할 성질이다.
    srj = load_opt(args.route_analysis, "selected_routes.json") or {}
    want = {srj[k]["route_id"] for k in
            ("primary_route", "alternative_route", "research_route")
            if isinstance(srj.get(k), dict) and srj[k].get("route_id")}
    if want:
        ck("선정 경로가 상류 선정 결과와 같다", set(sel) == want,
           "수율쪽 %s / 경로분석쪽 %s" % (sorted(sel), sorted(want)))
    else:
        ck("선정 경로가 상류 선정 결과와 같다", False,
           "미확인 — route_analysis/selected_routes.json 에서 선정 경로를 "
           "읽지 못했다")
    # 359 도 보티옥세틴의 수였다. 두 집계가 서로 맞는지만 본다.
    ck("경로 수가 두 집계에서 일치", cov["route_count"] == len(rsum),
       "%d / %d" % (cov["route_count"], len(rsum)))

    # --- 추론 실제성 ---
    missing = [r["output_file"] for r in man["runs"]
               if not os.path.exists(os.path.join(YD, r["output_file"]))]
    ck("§25.1 모든 원시 모델 출력이 실재", not missing, missing)
    ck("모델 호출 합계가 0보다 크다", man["total_model_calls"] > 0,
       man["total_model_calls"])

    d = load(RM, "reactiont5_all_no_reagent.json")
    # 100 이라는 문턱은 반응 357개를 전제했다. 반응이 적은 물질에서는
    # 멀쩡한 추론도 걸린다. '거의 모든 값이 서로 다르다' 로 본다.
    uniq = len({p["raw_model_output"] for p in d["predictions"]})
    tot = len(d["predictions"])
    ck("예측값이 서로 다르다 (추론이 실제로 돌았다)",
       tot > 0 and uniq >= max(2, int(tot * 0.5)),
       "서로 다른 값 %d / 전체 %d" % (uniq, tot))
    ck("입력 절단 0건", d["truncated_count"] == 0, d["truncated_count"])

    # --- USPTO 정규화 ---
    for fn in sorted(os.listdir(RM)):
        if fn.startswith("yieldbert_"):
            u = load(RM, fn)
            ck("§25.3 USPTO z값을 수율로 바꾸지 않음 (%s)" % fn[:34],
               not u["label_normalization"]["constants_available"] and
               all(p["yield_percent"] is None for p in u["predictions"]))

    # --- 모델 비교 ---
    by = {r["model"]: r for r in comp}
    ck("§25.14 수행하지 않은 모델을 성공으로 적지 않음",
       by["DRFP + 회귀"]["inference_ran"] == "False" and
       by["DRFP + 회귀"]["applicability_verdict"] == "not_evaluated")

    # --- 무결성 ---
    if base is None:
        ck("§25.12 Phase 1~3 및 교수님 예제 무결", False,
           "미확인 — manifests/baseline_manifest.json 이 없다. 이 기록을 "
           "만드는 코드가 Skill 에 없다")
    else:
        ck("§25.12 Phase 1~3 및 교수님 예제 무결", base["integrity_holds"],
           "변경 %d / 없음 %d" % (base["changed"], base["missing"]))

    # --- smoke test 공개 ---
    # 모델 카드 재현 결과는 물질과 무관한 모델의 성질이다. 물질마다 다시
    # 조사하지 않는다. 기록이 없으면 없다고 적는다.
    st = load_opt(MF, "smoke_test_results.json")
    if st is None:
        ck("모델 카드 예시값 불일치를 숨기지 않음", False,
           "미확인 — manifests/smoke_test_results.json 이 없다. 모델 카드 "
           "재현 조사는 물질과 무관하며 이 실행에서 수행하지 않았다")
    else:
        ck("모델 카드 예시값 불일치를 숨기지 않음",
           st["official_example"]["reproduced"] is False)

    passed = sum(1 for c in checks if c["passed"])
    doc = {"total": len(checks), "passed": passed,
           "failed": len(checks) - passed,
           "all_passed": passed == len(checks), "checks": checks}
    with open(os.path.join(AN, "phase4_verification.json"), "w",
              encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)

    for c in checks:
        print("%s %s%s" % ("OK  " if c["passed"] else "실패", c["check"],
                           ("  [%s]" % c["detail"]) if c["detail"] else ""))
    print("\n내부 일관성 %d/%d" % (passed, len(checks)))
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
