# -*- coding: utf-8 -*-
"""Phase 2 경로 분석 전체를 한 번에 실행한다.

사용 예:
  python analyze_routes.py \
      --input-dir results/vortioxetine \
      --output-dir results/vortioxetine/route_analysis \
      --config config/route_analysis.yaml \
      --seed 42

기본 동작은 안전하게 둔다.
 - 원본(raw/) 은 읽기만 한다.
 - 출력 폴더에 이미 결과가 있으면 --overwrite 없이는 덮어쓰지 않는다.
 - --resume 은 이미 만들어진 산출물이 있는 단계를 건너뛴다.

보티옥세틴 전용 전략 해석을 뺀 나머지 기능은 다른 약물에도 쓸 수 있다.
"""
from __future__ import annotations

import argparse
import importlib
import os
import sys
import time
import traceback
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import routelib as R

# (단계 이름, 모듈, 이 단계가 만드는 대표 산출물)
STAGES = [
    ("normalize", "normalize_routes", ["normalized_routes.json",
                                       "molecule_registry.json"]),
    ("validate", "validate_routes", ["route_validation.json",
                                     "route_validation.csv"]),
    # classify 는 normalized_routes.json 에 반응 분류를 적어 넣는다.
    # deduplicate 가 그 내용을 unique_routes.json 으로 복사하므로
    # classify 가 반드시 먼저 와야 한다.
    ("classify", "classify_reactions", ["reaction_registry.json",
                                        "reaction_registry.csv"]),
    ("deduplicate", "deduplicate_routes", ["unique_routes.json",
                                           "deduplication_summary.json",
                                           "duplicate_mapping.csv"]),
    ("strategy", "classify_strategies", ["strategy_clusters.json",
                                         "strategy_summary.csv"]),
    ("metrics", "calculate_route_metrics", ["route_metrics.csv",
                                            "route_complexity_analysis.json"]),
    ("feasibility", "assess_feasibility", ["route_feasibility.csv",
                                           "chemical_review_notes.json"]),
    ("cluster", "cluster_routes", ["route_clusters.json",
                                   "route_similarity_matrix.csv"]),
    ("yield_screen", "screen_yield_domain",
     ["yield_domain_screening.csv", "yield_model_candidate_reactions.json"]),
    ("score", "score_routes", ["route_scoring.csv", "route_ranking.csv",
                               "scoring_breakdown.json"]),
    ("sensitivity", "analyze_sensitivity", ["ranking_sensitivity.csv",
                                            "sensitivity_summary.json"]),
    ("pareto", "analyze_pareto", ["pareto_analysis.json", "pareto_front.csv"]),
    ("select", "select_routes", ["selected_routes.json",
                                 "top_routes_comparison.csv"]),
    ("figures", "make_route_figures", ["figure_manifest.json"]),
    # build_report_package 가 아니다. Phase 10 에서 같은 이름의 통합 꾸러미
    # 작성기가 들어오면서 이 단계가 엉뚱한 모듈을 불렀고, 새 물질에서
    # TypeError 로 죽었다. 형제들과 이름을 맞춘 build_phase2_package 를 쓴다.
    ("package", "build_phase2_package", ["phase2_summary.json",
                                         "report_evidence.json"]),
    ("next_phase", "prepare_next_phase", ["phase3_reaction_list.json",
                                          "phase4_yield_candidates.json",
                                          "phase5_literature_targets.json",
                                          "phase7_9_molecule_list.json"]),
    ("verify", "verify_phase2", ["phase2_consistency.json"]),
]

# 단계별 추가 인자를 만드는 규칙
EXTRA_ARGS = {
    "deduplicate": lambda a: (["--strict-validation"] if a.strict_validation
                              else []),
    "validate": lambda a: (["--strict"] if a.strict_validation else []),
    "sensitivity": lambda a: ["--seed", str(a.seed)] +
                             (["--samples", str(a.mc_samples)]
                              if a.mc_samples else []),
    "yield_screen": lambda a: (["--bh-dataset", a.bh_dataset]
                               if a.bh_dataset else []),
    "figures": lambda a: ["--top-k", str(a.top_k)],
    "select": lambda a: ["--top-k", str(a.top_k)],
    "cluster": lambda a: (["--threshold", str(a.cluster_threshold)]
                          if a.cluster_threshold is not None else []),
}


def load_config(path):
    if not path or not os.path.exists(path):
        return {}
    try:
        import yaml
        with open(path, "r", encoding="utf-8") as fh:
            return yaml.safe_load(fh) or {}
    except Exception as exc:
        print("설정 파일을 읽지 못해 기본값을 쓴다: %s" % exc)
        return {}


def stage_done(out, products):
    return all(os.path.exists(os.path.join(out, p)) for p in products)


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(
        description="Phase 2 합성 경로 분석 (정규화·검증·중복 제거·분류·평가·선정)")
    ap.add_argument("--input-dir", required=True,
                    help="Phase 1 결과 폴더 (raw/ 를 포함한다)")
    ap.add_argument("--output-dir", default=None,
                    help="분석 결과 폴더. 기본값은 <input-dir>/route_analysis")
    ap.add_argument("--config", default=None, help="route_analysis.yaml 경로")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--mc-samples", type=int, default=None)
    ap.add_argument("--cluster-threshold", type=float, default=None)
    ap.add_argument("--bh-dataset", default=None,
                    help="수율 모델 학습 데이터 (있으면 기질 유사도를 계산한다)")
    ap.add_argument("--only", default=None,
                    help="쉼표로 구분한 실행할 단계 이름")
    ap.add_argument("--skip", default=None,
                    help="쉼표로 구분한 건너뛸 단계 이름")
    ap.add_argument("--skip-figures", action="store_true")
    ap.add_argument("--strict-validation", action="store_true",
                    help="valid_with_warnings 경로도 분석에서 제외한다")
    ap.add_argument("--resume", action="store_true",
                    help="이미 산출물이 있는 단계를 건너뛴다")
    ap.add_argument("--overwrite", action="store_true",
                    help="출력 폴더에 결과가 있어도 덮어쓴다")
    ap.add_argument("--check-only", action="store_true",
                    help="입력과 단계 구성을 점검만 하고 실행하지 않는다")
    ap.add_argument("--continue-on-error", action="store_true",
                    help="한 단계가 실패해도 뒤 단계를 계속 시도한다")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    # 설정 파일 값은 명령줄에서 주지 않은 항목에만 적용한다.
    for key, attr in (("seed", "seed"), ("top_k", "top_k"),
                      ("monte_carlo_samples", "mc_samples"),
                      ("cluster_threshold", "cluster_threshold"),
                      ("bh_dataset", "bh_dataset")):
        if key in cfg and getattr(args, attr) in (None, ap.get_default(attr)):
            setattr(args, attr, cfg[key])

    in_dir = os.path.abspath(args.input_dir)
    out_dir = os.path.abspath(args.output_dir or
                              os.path.join(in_dir, "route_analysis"))

    # --- 입력 점검 -------------------------------------------------------
    problems = []
    raw = os.path.join(in_dir, "raw")
    required = ["aizynth_routes_all.json", "aizynth_summary.json"]
    for f in required:
        if not os.path.exists(os.path.join(raw, f)):
            problems.append("필수 원본 파일이 없다: raw/%s" % f)
    if problems:
        for p in problems:
            print("오류: %s" % p)
        return 2

    only = set(x.strip() for x in args.only.split(",")) if args.only else None
    skip = set(x.strip() for x in args.skip.split(",")) if args.skip else set()
    if args.skip_figures:
        skip.add("figures")
    unknown = ((only or set()) | skip) - {s[0] for s in STAGES}
    if unknown:
        print("오류: 알 수 없는 단계 이름: %s" % ", ".join(sorted(unknown)))
        return 2

    plan = [s for s in STAGES
            if (only is None or s[0] in only) and s[0] not in skip]

    existing = os.path.isdir(out_dir) and os.listdir(out_dir)
    if existing and not (args.overwrite or args.resume or args.check_only):
        print("출력 폴더에 이미 결과가 있다: %s" % out_dir)
        print("기존 결과를 덮어쓰려면 --overwrite, 이어서 하려면 --resume 을 준다.")
        return 3

    print("입력 폴더 : %s" % in_dir)
    print("출력 폴더 : %s" % out_dir)
    print("seed=%s  top_k=%s  strict_validation=%s"
          % (args.seed, args.top_k, args.strict_validation))
    print("실행할 단계 (%d개): %s" % (len(plan), ", ".join(s[0] for s in plan)))

    if args.check_only:
        print("\n--check-only 이므로 실행하지 않는다.")
        for name, mod, products in plan:
            done = stage_done(out_dir, products)
            print("  %-13s %-26s %s" % (name, mod,
                                        "산출물 있음" if done else "산출물 없음"))
        return 0

    os.makedirs(out_dir, exist_ok=True)

    results = []
    failed = 0
    t_all = time.time()
    for name, modname, products in plan:
        if args.resume and stage_done(out_dir, products):
            print("\n[%s] 이미 산출물이 있어 건너뛴다." % name)
            results.append(OrderedDict([("stage", name), ("module", modname),
                                        ("status", "skipped_resume"),
                                        ("seconds", 0.0)]))
            continue
        print("\n[%s] %s" % (name, modname))
        t0 = time.time()
        if name == "verify":
            argv_stage = ["--output-dir", out_dir]
        else:
            argv_stage = ["--input-dir", in_dir, "--output-dir", out_dir]
            argv_stage += EXTRA_ARGS.get(name, lambda a: [])(args)
        try:
            mod = importlib.import_module(modname)
            importlib.reload(mod)
            code = mod.main(argv_stage)
            status = "success" if code in (0, None) else "failed"
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
            status = "success" if code == 0 else "failed"
        except Exception:
            traceback.print_exc()
            code, status = 1, "failed"
        dt = round(time.time() - t0, 3)
        results.append(OrderedDict([("stage", name), ("module", modname),
                                    ("status", status), ("exit_code", code),
                                    ("seconds", dt),
                                    ("products", products),
                                    ("products_present",
                                     stage_done(out_dir, products))]))
        if status != "success":
            failed += 1
            print("  -> 실패 (exit=%s)" % code)
            if not args.continue_on_error:
                break
        else:
            print("  -> 완료 (%.2fs)" % dt)

    run = OrderedDict()
    run["generated_at"] = R.utc_now()
    run["input_dir"] = os.path.basename(os.path.normpath(in_dir))
    run["output_dir"] = os.path.basename(os.path.normpath(out_dir))
    run["seed"] = args.seed
    run["top_k"] = args.top_k
    run["strict_validation"] = args.strict_validation
    run["cluster_threshold"] = args.cluster_threshold
    run["monte_carlo_samples"] = args.mc_samples
    run["bh_dataset_provided"] = bool(args.bh_dataset)
    run["environment"] = R.environment_record()
    run["stage_count"] = len(plan)
    run["success_count"] = sum(1 for r in results if r["status"] == "success")
    run["skipped_count"] = sum(1 for r in results
                               if r["status"] == "skipped_resume")
    run["failed_count"] = failed
    run["total_seconds"] = round(time.time() - t_all, 3)
    run["stages"] = results
    R.write_json(os.path.join(out_dir, "route_analysis_run.json"), run)

    print("\n%s" % ("=" * 64))
    print("단계 %d개 중 성공 %d / 건너뜀 %d / 실패 %d  (%.1f초)"
          % (len(plan), run["success_count"], run["skipped_count"], failed,
             run["total_seconds"]))
    if failed:
        print("실패한 단계: %s"
              % ", ".join(r["stage"] for r in results if r["status"] == "failed"))
    print("실행 기록: %s" % os.path.join(out_dir, "route_analysis_run.json"))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
