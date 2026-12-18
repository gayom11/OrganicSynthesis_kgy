# -*- coding: utf-8 -*-
"""Phase 7 양자화학 파이프라인을 한 번에 실행한다 (§19).

MOPAC 을 쓸 수 없으면 양자화학 항목을 미계산으로 표시하고 나머지는 계속한다.
RDKit 서술자로 MOPAC 결과를 대체하지 않는다.
특정 물질이나 사용자 절대 경로를 하드코딩하지 않는다.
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


def run(step, args, log, optional=False):
    t0 = time.time()
    print("\n[%s]" % step)
    pr = subprocess.run([sys.executable, str(HERE / args[0])] + args[1:],
                        text=True, encoding="utf-8", errors="replace")
    ok = pr.returncode == 0
    log.append({"step": step, "script": args[0], "returncode": pr.returncode,
                "ok": ok, "optional": optional,
                "seconds": round(time.time() - t0, 2)})
    if not ok and not optional:
        print("  실패: %s (종료 코드 %d)" % (step, pr.returncode))
    return ok


def load_name_map(path):
    """SMILES -> 이름 대응표를 읽는다.

    두 가지 꼴을 모두 받는다.
      1) 납작한 대응표: {"CCO": "에탄올", ...}  (사람이 붙인 관용명)
      2) 이름 조회 결과: {"compounds": [{"canonical_smiles": ..,
         "iupac_name": ..}, ...]}  (PubChem 조회 산출물)
    새 물질에서는 2) 만 생기는데 1) 만 읽을 줄 알아서 이름이 통째로
    빠졌고, 아래 단계가 KeyError 로 죽었다.
    """
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        return {}
    if "compounds" in d and isinstance(d["compounds"], list):
        out = {}
        for c in d["compounds"]:
            if not isinstance(c, dict):
                continue
            nm = (c.get("iupac_name") or c.get("title")
                  or c.get("name"))
            if not nm:
                continue          # 조회 안 된 것의 이름을 만들지 않는다
            for key in ("canonical_smiles", "input_smiles", "smiles"):
                if c.get(key):
                    out.setdefault(c[key], nm)
        return out
    # 납작한 대응표. 값이 문자열인 항목만 쓴다.
    return {k: v for k, v in d.items() if isinstance(v, str)}


def main(a):
    out = Path(a.out_dir)
    for d in ("smoke_test/raw", "smoke_test/parsed", "structures/initial",
              "structures/optimized", "structures/export", "mopac_inputs",
              "raw_outputs", "analysis", "figures", "logs"):
        (out / d).mkdir(parents=True, exist_ok=True)

    mopac = a.mopac or os.environ.get("MOPAC_EXE")
    have = bool(mopac and Path(mopac).is_file())
    log = []
    if not have:
        print("MOPAC 실행 파일을 찾지 못했다: %s" % mopac)
        print("양자화학 항목을 미계산으로 표시하고 보고서 생성은 계속한다.")
        (out / "phase7_summary.json").write_text(json.dumps(
            {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "phase": 7, "verdict": "NOT_RUN",
             "reason": "MOPAC 실행 파일 없음",
             "report_can_continue": True,
             "substitution_policy": ("RDKit 서술자 등 다른 값으로 MOPAC 결과를 "
                                     "대체하지 않는다. 미계산으로 둔다.")},
            ensure_ascii=False, indent=1), encoding="utf-8")
        return 2

    sel = str(out / "molecule_selection_summary.json")
    ok = True
    ok &= run("smoke test", ["smoke_test_mopac.py", "--out-dir", str(out),
                             "--mopac", mopac], log)
    ok &= run("분자 선정", ["select_quantum_molecules.py",
                        "--reaction-registry", a.reaction_registry,
                        "--reactions", *a.reactions,
                        *(["--handoff-list", a.handoff_list] if a.handoff_list else []),
                        *(["--byproducts", *a.byproducts] if a.byproducts else []),
                        "--out", sel], log)
    if a.names:
        names = load_name_map(a.names)
        j = json.loads(Path(sel).read_text(encoding="utf-8"))
        for m in j["molecules"]:
            m["name"] = names.get(m["smiles"], m.get("name") or m["smiles"])
        j["name_source"] = "사람이 붙인 관용명이다. 표·그림 라벨로만 쓴다."
        Path(sel).write_text(json.dumps(j, ensure_ascii=False, indent=1),
                             encoding="utf-8")
    ok &= run("3D 구조 생성", ["prepare_mopac_structures.py",
                           "--registry", sel, "--out-dir", str(out)], log)
    ok &= run("MOPAC 계산", ["run_mopac.py", "--out-dir", str(out),
                           "--mopac", mopac, "--method", a.method,
                           *(["--force"] if a.force else [])], log)
    ok &= run("결과 파싱", ["parse_mopac_outputs.py", "--dir", str(out)], log)
    run("이전 단계 연결", ["build_phase_links.py",
                     "--reaction-registry", a.reaction_registry,
                     *(["--literature-match", a.literature_match]
                       if a.literature_match else []),
                     *(["--synthex-mapping", a.synthex_mapping]
                       if a.synthex_mapping else []),
                     *(["--synthex-routes", a.synthex_routes]
                       if a.synthex_routes else []),
                     "--reactions", *a.reactions,
                     "--out", str(out / "analysis" / "phase_links.json")],
        log, optional=True)
    ok &= run("통합 분석", ["analyze_quantum_properties.py", "--dir", str(out),
                        "--bond-changes", a.bond_changes,
                        "--reactions", *a.reactions,
                        "--phase-links",
                        str(out / "analysis" / "phase_links.json"),
                        *(["--equations", a.equations] if a.equations else [])],
                       log)
    run("그림 생성", ["make_quantum_figures.py", "--dir", str(out),
                  "--target-molecule", a.target_molecule,
                  *(["--compare-molecules", *a.compare_molecules]
                    if a.compare_molecules else [])], log, optional=True)
    ok &= run("구조 내보내기", ["export_structures.py", "--dir", str(out)], log)
    ok &= run("증거 묶음", ["build_phase7_package.py", "--dir", str(out),
                       "--target-molecule", a.target_molecule], log)

    (out / "logs" / "phase7_pipeline.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "mopac_available": have, "all_required_steps_ok": ok, "steps": log},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n%s  (총 %.1f초)" % ("파이프라인 완료" if ok else "일부 단계 실패",
                              sum(s["seconds"] for s in log)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--out-dir", required=True)
    p.add_argument("--reaction-registry", required=True)
    p.add_argument("--bond-changes", required=True)
    p.add_argument("--reactions", nargs="+", required=True)
    p.add_argument("--target-molecule", required=True)
    p.add_argument("--compare-molecules", nargs="*", default=None)
    p.add_argument("--handoff-list", default=None)
    p.add_argument("--byproducts", nargs="*", default=None)
    p.add_argument("--names", default=None, help="SMILES->관용명 JSON")
    p.add_argument("--equations", default=None,
                   help="원자 균형이 맞는 반응식 JSON (반응 엔탈피 계산용, 선택)")
    p.add_argument("--literature-match", default=None)
    p.add_argument("--synthex-mapping", default=None)
    p.add_argument("--synthex-routes", default=None)
    p.add_argument("--method", default="PM7")
    p.add_argument("--mopac", default=None)
    p.add_argument("--force", action="store_true")
    raise SystemExit(main(p.parse_args()))
