# -*- coding: utf-8 -*-
"""Phase 4 수율 예측 전체를 순서대로 실행한다.

각 단계는 따로 실행할 수도 있다. 이미 만들어진 산출물이 있으면 --skip-inference
로 추론을 건너뛰고 분석부터 다시 할 수 있다.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

STAGES = (
    "build_inputs", "infer_targets", "extract_eval", "infer_eval",
    "controls", "audit", "similarity", "assess", "consolidate",
    "figures", "manifest", "package", "verify",
)


def run(cmd, label):
    print("\n" + "=" * 70)
    print("[%s] %s" % (label, " ".join(str(c) for c in cmd[:3])))
    print("=" * 70, flush=True)
    t0 = time.time()
    r = subprocess.run([str(c) for c in cmd])
    el = time.time() - t0
    if r.returncode != 0:
        print("[%s] 실패 (종료 코드 %d, %.1f초)" % (label, r.returncode, el))
        return False
    print("[%s] 완료 (%.1f초)" % (label, el))
    return True


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Phase 4 전체 실행")
    ap.add_argument("--yield-dir", required=True)
    ap.add_argument("--route-analysis", required=True)
    ap.add_argument("--conditions", required=True,
                    help="Phase 3 condition_predictions.json")
    ap.add_argument("--ord-dir", required=True,
                    help="ORD 압축 해제 디렉터리")
    ap.add_argument("--repo", required=True, help="rxn_yields 저장소 경로")
    ap.add_argument("--model-python", default=sys.executable,
                    help="torch/transformers 가 있는 파이썬 (yieldbert 환경)")
    ap.add_argument("--drfp-python", default=sys.executable,
                    help="drfp 가 있는 파이썬")
    ap.add_argument("--analysis-python", default=sys.executable,
                    help="rdkit/matplotlib 이 있는 파이썬")
    ap.add_argument("--from-stage", default=STAGES[0], choices=STAGES)
    ap.add_argument("--only", nargs="*", choices=STAGES)
    args = ap.parse_args(argv)

    YD, RA = args.yield_dir, args.route_analysis
    RAW = os.path.join(YD, "raw")
    RM = os.path.join(YD, "raw_model_outputs")
    LG = os.path.join(YD, "logs")
    for d in (RAW, RM, LG, os.path.join(YD, "analysis"),
              os.path.join(YD, "predictions"), os.path.join(YD, "manifests"),
              os.path.join(YD, "figures")):
        os.makedirs(d, exist_ok=True)

    def S(name):
        return os.path.join(HERE, name)

    ord_test = os.path.join(
        args.ord_dir, "all_ord_reaction_uniq_with_attr20240506_v3_test.csv")

    plan = []
    # --conditions 는 파일이다. 폴더를 받으면 안에 있는 예측 파일로 푼다.
    # 폴더를 넘기는 실수가 실제로 있었고, 하위 단계 21개가 연쇄로 죽었다.
    if os.path.isdir(args.conditions):
        args.conditions = os.path.join(args.conditions, "predictions",
                                       "condition_predictions.json")

    plan.append(("build_inputs", [args.analysis_python, S("build_yield_inputs.py"),
                                  "--route-analysis", RA,
                                  "--conditions", args.conditions,
                                  "--output-dir", RAW]))
    for tier in ("tier1", "tier2", "all"):
        for v in ("no_reagent", "phase3_top1"):
            plan.append(("infer_targets", [
                args.model_python, S("run_reactiont5.py"),
                "--input", os.path.join(RAW, "yield_input_%s_%s.json" % (tier, v)),
                "--output", os.path.join(RM, "reactiont5_%s_%s.json" % (tier, v)),
                "--label", "%s/%s" % (tier, v)]))
    plan.append(("extract_eval", [args.analysis_python, "-I",
                                  S("extract_ord_eval_sets.py"),
                                  "--csv", ord_test, "--output-dir", RAW]))
    for b in ("general", "aryl_cs", "n_aryl_pz", "pz_ring"):
        plan.append(("infer_eval", [
            args.model_python, S("run_reactiont5.py"),
            "--input", os.path.join(RAW, "eval_input_ord_test_%s.json" % b),
            "--output", os.path.join(RM, "reactiont5_ord_test_%s.json" % b),
            "--label", "ORD test / %s" % b]))
    plan.append(("controls", [
        args.model_python, S("run_reactiont5.py"),
        "--input", os.path.join(RAW, "eval_input_controls.json"),
        "--output", os.path.join(RM, "reactiont5_controls.json"),
        "--label", "음성/양성 대조군"]))
    for ck in ("uspto_gram_smooth_random_test_epochs_2_pretrained",
               "uspto_milligram_smooth_random_test_epochs_2_pretrained"):
        plan.append(("controls", [
            args.model_python, S("run_yieldbert_uspto.py"),
            "--input", os.path.join(RAW, "yield_input_all_no_reagent.json"),
            "--output", os.path.join(RM, "yieldbert_%s.json" % ck),
            "--repo", args.repo, "--checkpoint", ck]))
    plan.append(("audit", [args.analysis_python, "-I", S("audit_yield_dataset.py"),
                           "--data-dir", args.ord_dir,
                           "--targets", os.path.join(RAW, "yield_input_all_no_reagent.json"),
                           "--bh-reference", os.path.join(RAW, "eval_input_bh_test1to4_heldout.json"),
                           "--output-dir", os.path.join(YD, "analysis")]))
    plan.append(("similarity", [args.drfp_python, S("compute_reaction_similarity.py"),
                                "--targets", os.path.join(RAW, "yield_input_all_no_reagent.json"),
                                "--reference", os.path.join(RAW, "eval_input_bh_test1_heldout.json"),
                                "--output", os.path.join(YD, "analysis", "nearest_neighbor_evidence.json")]))
    plan.append(("assess", [args.analysis_python, S("assess_yield_applicability.py"),
                            "--yield-dir", YD,
                            "--reaction-list", os.path.join(RA, "phase3_reaction_list.json")]))
    plan.append(("consolidate", [args.analysis_python, S("consolidate_yields.py"),
                                 "--yield-dir", YD, "--route-analysis", RA]))
    plan.append(("figures", [args.analysis_python, S("make_phase4_figures.py"),
                             "--yield-dir", YD]))
    # 실행 기록을 verify 앞에서 만든다. 만드는 코드가 없어서 새 물질에서는
    # verify 가 FileNotFoundError 로 죽었다. 보티옥세틴 것은 손으로
    # 만들어져 있었고 그 절차가 Skill 에 남지 않았다.
    plan.append(("manifest", [args.analysis_python, S("build_yield_manifest.py"),
                              "--yield-dir", args.yield_dir,
                              "--model-python", args.model_python]))
    # 꾸러미를 만든다. 이 단계가 run_phase4.py 의 계획에 아예 빠져 있어서
    # phase4_summary.json 이 생기지 않았고, 보고서 근거 8건이 값을 못
    # 찾았다. 보티옥세틴 때는 손으로 따로 돌렸다.
    plan.append(("package", [args.analysis_python,
                             S("build_phase4_package.py"),
                             "--yield-dir", args.yield_dir]))
    plan.append(("verify", [args.analysis_python, S("verify_phase4.py"),
                            "--yield-dir", YD, "--route-analysis", RA]))

    start = STAGES.index(args.from_stage)
    ok = failed = skipped = 0
    for stage, cmd in plan:
        if args.only and stage not in args.only:
            skipped += 1
            continue
        if not args.only and STAGES.index(stage) < start:
            skipped += 1
            continue
        if run(cmd, stage):
            ok += 1
        else:
            failed += 1
    print("\n" + "=" * 70)
    print("성공 %d / 실패 %d / 건너뜀 %d" % (ok, failed, skipped))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
