# -*- coding: utf-8 -*-
"""Phase 6 전체 실행. 교차 비교 모델 실행부터 비교·그림까지 한 번에 돈다.

교차 비교 모델이 실패해도 멈추지 않는다. 가능한 단계까지 수행하고 상태를 기록한다.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(cmd, label):
    print("\n[%s] %s" % (label, " ".join(str(c) for c in cmd[:3]) + " ..."))
    p = subprocess.run([str(c) for c in cmd], text=True)
    print("[%s] 종료코드 %d" % (label, p.returncode))
    return p.returncode


def main(a):
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    steps = []

    # 1. 교차 비교 모델 실행 (실패해도 계속)
    cmd = [py, HERE / "run_synthex.py", "--target", a.target,
           "--target-id", a.target_id, "--output-dir", out,
           "--repo", a.repo, "--uv", a.uv]
    if a.adapter:
        cmd += ["--adapter", a.adapter]
    if a.model:
        cmd += ["--model", a.model]
    if a.resume:
        cmd += ["--resume"]
    if a.force:
        cmd += ["--force"]
    rc = run(cmd, "1/3 SynthEx 실행")
    steps.append({"step": "run_synthex", "exit_code": rc})

    meta = {}
    mp = out / "raw" / "execution_metadata.json"
    if mp.is_file():
        meta = json.loads(mp.read_text(encoding="utf-8"))
    status = meta.get("status")
    print("\n추론 상태: %s" % status)

    # 2. 비교 (추론이 성공했을 때만. 없는 결과로 비교를 만들지 않는다)
    run_dir = meta.get("run_dir")
    if status == "success" and run_dir and Path(run_dir).is_dir():
        rc = run([py, HERE / "compare_synthex_routes.py",
                  "--run-dir", run_dir, "--out-dir", out,
                  "--input-json", out / "raw" / "synthex_input.json",
                  "--aizynth-routes", a.aizynth_routes], "2/3 교차 비교")
        steps.append({"step": "compare", "exit_code": rc})
    else:
        print("\n[2/3 교차 비교] 건너뜀 — 추론이 완료되지 않아 비교할 경로가 없다.")
        print("          기존 AiZynthFinder 결과는 그대로 쓸 수 있다.")
        steps.append({"step": "compare", "skipped": True,
                      "reason": "추론 상태가 success 가 아니다 (%s)" % status})

    # 3. 그림 (존재하는 결과만)
    rc = run([py, HERE / "make_phase6_figures.py", "--dir", out], "3/3 그림")
    steps.append({"step": "figures", "exit_code": rc})

    (out / "logs" / "phase6_pipeline.json").parent.mkdir(exist_ok=True)
    (out / "logs" / "phase6_pipeline.json").write_text(
        json.dumps({"ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "inference_status": status, "steps": steps,
                    "note": "교차 비교 모델 실패가 전체 파이프라인을 멈추지 않는다."},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nPhase 6 파이프라인 종료. 추론 상태=%s" % status)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--target", required=True)
    p.add_argument("--target-id", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--repo", default=os.environ.get("SYNTHEX_REPO"))
    p.add_argument("--uv", default=os.environ.get("SYNTHEX_UV", "uv"))
    p.add_argument("--adapter", default=None)
    p.add_argument("--model", default=None)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--force", action="store_true")
    p.add_argument("--aizynth-routes",
                   default="results/vortioxetine_full/route_analysis/normalized_routes.json")
    a = p.parse_args()
    if not a.repo:
        p.error("--repo 또는 SYNTHEX_REPO 가 필요하다")
    raise SystemExit(main(a))
