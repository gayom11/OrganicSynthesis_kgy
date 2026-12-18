# -*- coding: utf-8 -*-
"""Phase 3 조건 예측 파이프라인을 순서대로 실행한다 (Phase 3 §22).

단계 순서가 중요하다. 앞 단계의 출력이 뒤 단계의 입력이다.
이미 끝난 추론 묶음은 다시 실행하지 않는다(재개 지원).
"""
from __future__ import annotations

import argparse
import importlib
import os
import time

import routelib as R

STAGES = [
    ("validate_inputs", "validate_phase3_inputs"),
    ("infer", "run_parrot_batch"),
    ("consolidate", "consolidate_conditions"),
    ("review", "review_condition_plausibility"),
    ("link_routes", "link_route_conditions"),
    ("figures", "make_phase3_figures"),
    ("package", "build_phase3_package"),
    ("verify", "verify_phase3"),
]


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="Phase 3 전체 실행")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True,
                    help="condition_prediction 폴더")
    ap.add_argument("--phase1-dir", default=None)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--python", required=True)
    ap.add_argument("--adapter", default="parrot_windows_adapter.py")
    ap.add_argument("--chunk-size", type=int, default=40)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--skip", default="", help="건너뛸 단계 이름 (쉼표)")
    args = ap.parse_args(argv)

    out = os.path.abspath(args.output_dir)
    inp = os.path.abspath(args.input_dir)
    p1 = os.path.abspath(args.phase1_dir) if args.phase1_dir else inp
    for sub in ("raw", "predictions", "analysis", "figures", "logs",
                "manifests"):
        os.makedirs(os.path.join(out, sub), exist_ok=True)

    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    extra = {
        "validate_inputs": ["--phase1-dir", p1],
        "consolidate": ["--phase1-dir", p1],
        "infer": ["--repo", os.path.abspath(args.repo),
                  "--python", args.python,
                  "--adapter", os.path.abspath(args.adapter),
                  "--chunk-size", str(args.chunk_size),
                  "--batch-size", str(args.batch_size), "--tag", "full"],
    }

    t_all = time.time()
    ok = 0
    for i, (name, mod) in enumerate(STAGES, 1):
        if name in skip:
            print("[%d/%d] %-16s 건너뜀" % (i, len(STAGES), name))
            continue
        if name == "verify":
            argv_s = ["--output-dir", out, "--input-dir", inp]
        else:
            argv_s = ["--input-dir", inp, "--output-dir", out]
            argv_s += extra.get(name, [])
        print("\n[%d/%d] %s" % (i, len(STAGES), name))
        t0 = time.time()
        rc = importlib.import_module(mod).main(argv_s)
        print("    -> 종료 코드 %s, %.1f초" % (rc, time.time() - t0))
        if rc not in (0, None):
            print("단계 %s 가 실패해 중단한다." % name)
            return rc
        ok += 1
    print("\n%d개 단계 완료, 전체 %.1f초" % (ok, time.time() - t_all))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
