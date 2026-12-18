# -*- coding: utf-8 -*-
"""Phase 6 요약·보고서 근거·재현 정보를 만든다.

실제로 존재하는 결과만 적는다. 없는 항목은 null 로 두고 이유를 함께 남긴다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def load(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 16), b""):
            h.update(c)
    return h.hexdigest()


def main(a):
    O = Path(a.dir)
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    manifest = load(O / "model_manifest.json")
    smoke = load(O / "smoke_test_results.json")
    meta = load(O / "raw" / "execution_metadata.json") or {}
    smap = load(O / "analysis" / "strategy_to_reaction_mapping.json")
    vsum = load(O / "analysis" / "validation_summary.json")
    overlap = load(O / "analysis" / "route_overlap.json")
    integ = load(O / "analysis" / "phase1to5_integrity.json")
    chars = load(O / "analysis" / "model_characteristics.json")
    figman = load(O / "figures" / "figure_manifest.json")
    run_mf = load(O / "raw" / "synthex_run" / "manifest.json")

    az = load(ROOT / a.aizynth_routes)
    az_n = len(az["routes"]) if az else None

    status = meta.get("status")
    stages = meta.get("completed_stages") or (run_mf or {}).get("completed_stages")
    usage = meta.get("llm_usage") or (run_mf or {}).get("llm_usage")

    inference = {
        "status": status,
        "run_status": meta.get("run_status") or (run_mf or {}).get("status"),
        "completed_stages": stages,
        "model": (manifest or {}).get("llm", {}).get("model_used_for_this_run"),
        "llm_usage": usage,
        "stage_durations_seconds": meta.get("stage_durations_seconds")
                                   or (run_mf or {}).get("stage_durations_seconds"),
        # 모델이 실제로 구조를 낸 경로만 센다. 생성에 실패한 항목을 경로로 세지 않는다.
        "route_count": (vsum or {}).get("structurally_present", 0) or 0,
        "route_items_attempted": (vsum or {}).get("synthex_route_count", 0) or 0,
        "route_items_not_generated": (vsum or {}).get("not_generated", 0) or 0,
        "route_count_note": ("route_count 는 구조가 실제로 생성된 경로 수다. "
                             "전략마다 한 항목이 만들어지지만 생성에 실패한 항목은 "
                             "경로로 세지 않는다."),
        "strategy_count": len((smap or {}).get("strategies") or []),
        "used_fallback_as_success": False,
        "failure": meta.get("failure"),
    }

    summary = {
        "generated_at": now,
        "phase": 6,
        "title": "SynthEx 역합성 및 교차 모델 비교",
        "target": load(O / "raw" / "synthex_input.json"),
        "model_provenance": {
            "repository": (manifest or {}).get("model", {}).get("repository"),
            "branch": (manifest or {}).get("model", {}).get("branch"),
            "commit": (manifest or {}).get("model", {}).get("commit"),
            "license": (manifest or {}).get("model", {}).get("license"),
            "upstream_modified": (manifest or {}).get("platform_adapter", {})
                                 .get("upstream_modified"),
        },
        "smoke_test": {"total": (smoke or {}).get("summary", {}).get("total"),
                       "passed": (smoke or {}).get("summary", {}).get("passed"),
                       "note": "오프라인 데모는 저장된 응답 5건을 재생한다. 실제 추론이 아니다."},
        "inference": inference,
        "aizynthfinder": {"route_count": az_n,
                          "source": a.aizynth_routes,
                          "recomputed_in_phase6": False},
        "strategy_comparison": ({
            "strategy_count": len(smap["strategies"]),
            "matched_count": smap["matched_count"],
            "unmatched_count": smap["unmatched_count"],
            "matched_reaction_ids": [i for s in smap["strategies"]
                                     for i in s["matched_aizynth_reaction_ids"]],
            "method_note": smap["method"],
            "caveat": smap["caveat"],
        } if smap else None),
        "route_comparison": (vsum if vsum else {
            "available": False,
            "reason": "SynthEx 경로가 생성되지 않아 경로 수준 비교를 하지 못했다.",
        }),
        "novelty_scope": (overlap or {}).get("novelty_scope"),
        "model_characteristics_available": chars is not None,
        "figures": figman,
        "yield": {"accepted_any": False,
                  "note": "Phase 4 에서 유효한 수율 예측값을 얻지 못했다. "
                          "Phase 6 가 이를 바꾸지 않는다."},
        "regression": {"phase1to5_results_identical":
                       (integ or {}).get("results_and_example_changes") == 0,
                       "checked_files": (integ or {}).get("total"),
                       "results_and_example_changes":
                       (integ or {}).get("results_and_example_changes")},
    }
    (O / "phase6_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    # 재현 정보
    files = sorted(p for p in O.rglob("*") if p.is_file()
                   and p.name not in ("reproducibility.json",))
    repro = {
        "generated_at": now,
        "environment": (manifest or {}).get("environment"),
        "installed_versions": (manifest or {}).get("installed_versions"),
        "commands": (manifest or {}).get("official_commands_used"),
        "scripts": {n: sha(ROOT / "skill" / "synthesis-report" / "scripts" / n)
                    for n in ("run_synthex.py", "compare_synthex_routes.py",
                              "make_phase6_figures.py", "run_phase6.py",
                              "synthex_win_adapter.py", "build_phase6_package.py")
                    if (ROOT / "skill" / "synthesis-report" / "scripts" / n).is_file()},
        "outputs": {str(p.relative_to(O)).replace("\\", "/"): sha(p) for p in files},
        "deterministic_parts": [
            "전략→반응 매핑 (같은 레지스트리로 조회하므로 결정적)",
            "경로 구조 검증과 해시 (RDKit 정규화 기반)",
            "AiZynthFinder 측 집계 (기존 결과를 읽기만 한다)",
        ],
        "non_deterministic_parts": [
            "SynthEx 의 LLM 출력 (온도 0 이 아니고 외부 서비스에 의존한다)",
        ],
        "synthex_internal_provenance": ({
            "code_revision": run_mf.get("code_revision"),
            "config_sha256": run_mf.get("config_sha256"),
            "prompt_sha256": run_mf.get("prompt_sha256"),
            "input_sha256": run_mf.get("input_sha256"),
            "dependency_lock_sha256": run_mf.get("dependency_lock_sha256"),
            "external_assets": run_mf.get("external_assets"),
        } if run_mf else None),
    }
    (O / "reproducibility.json").write_text(
        json.dumps(repro, ensure_ascii=False, indent=1), encoding="utf-8")

    print("phase6_summary.json / reproducibility.json 작성")
    print("  추론 상태: %s | 완료 단계: %s" % (status, stages))
    print("  전략 %s개 중 기존 반응과 일치 %s개"
          % (summary["strategy_comparison"]["strategy_count"] if smap else 0,
             summary["strategy_comparison"]["matched_count"] if smap else 0))
    print("  SynthEx 경로 수: %s" % inference["route_count"])
    print("  Phase 1~5 결과 변경: %s건" % (integ or {}).get("results_and_example_changes"))
    print("  보존 파일 %d개" % len(files))
    return 0


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--dir", default="results/vortioxetine_full/synthex_comparison")
    p.add_argument("--aizynth-routes",
                   default="results/vortioxetine_full/route_analysis/normalized_routes.json")
    raise SystemExit(main(p.parse_args()))
