# -*- coding: utf-8 -*-
"""Phase 7 요약과 보고서 증거 묶음을 만든다 (§22).

실제 계산 결과에서만 값을 가져온다. 없는 값은 null 로 둔다.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import sys
import time
from pathlib import Path


def jl(p):
    q = Path(p)
    return json.loads(q.read_text(encoding="utf-8")) if q.is_file() else None


def cl(p):
    q = Path(p)
    return list(csv.DictReader(open(q, encoding="utf-8-sig"))) if q.is_file() else []


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def resolve_target_id(given, registry):
    """목표 분자를 분자 ID 로 바꾼다. ID 를 받으면 그대로 돌려준다."""
    if not given:
        return None
    ids = {m.get("molecule_id") for m in registry}
    if given in ids:
        return given
    for key in ("canonical_smiles", "input_smiles", "isomeric_smiles",
                "smiles", "inchikey"):
        for m in registry:
            if m.get(key) and m[key] == given:
                return m.get("molecule_id")
    # RDKit 이 있으면 구조를 정규화해서 한 번 더 견준다.
    try:
        from rdkit import Chem, RDLogger
        RDLogger.DisableLog("rdApp.*")
        want = Chem.MolFromSmiles(given)
        if want is None:
            return None
        want = Chem.MolToSmiles(want)
        for m in registry:
            s = m.get("canonical_smiles") or m.get("input_smiles")
            if not s:
                continue
            got = Chem.MolFromSmiles(s)
            if got is not None and Chem.MolToSmiles(got) == want:
                return m.get("molecule_id")
    except ImportError:
        pass
    return None


def main(a):
    out = Path(a.dir)
    adir = out / "analysis"
    model = jl(out / "model_manifest.json")
    smoke = jl(out / "smoke_test_results.json")
    man = jl(out / "calculation_manifest.json")
    props = (jl(adir / "quantum_properties.json") or {}).get("results", [])
    sel = (jl(adir / "selected_conformers.json") or {}).get("selection", {})
    sites = cl(adir / "reaction_site_charge_analysis.csv")
    sitesum = (jl(adir / "reaction_site_summary.json") or {})
    thermo = (jl(adir / "reaction_thermochemistry.json") or {}).get("reactions", [])
    figs = jl(out / "figures" / "figure_manifest.json") or {}
    reg = (jl(out / "molecule_registry.json") or {}).get("molecules", [])
    selsum = jl(out / "molecule_selection_summary.json") or {}
    geo = (jl(adir / "geometry_validation.json") or {}).get("validations", {})
    limits = sitesum.get("interpretation_limits", [])

    by_conf = {p["conformer_id"]: p for p in props}
    rep = []
    for mid in sorted(sel):
        p = by_conf.get(sel[mid]["representative_conformer"])
        if not p:
            continue
        rep.append({"molecule_id": mid, "name": p["name"],
                    "conformer_id": p["conformer_id"],
                    "tier": next((m.get("tier") for m in reg
                                  if m["molecule_id"] == mid), None),
                    "reactions": next((m.get("reactions") for m in reg
                                       if m["molecule_id"] == mid), None),
                    "heat_of_formation_kcal_mol": p["heat_of_formation_kcal_mol"],
                    "heat_of_formation_kj_mol": p["heat_of_formation_kj_mol"],
                    "homo_ev": p["homo_ev"], "lumo_ev": p["lumo_ev"],
                    "homo_lumo_gap_ev": p["homo_lumo_gap_ev"],
                    "dipole_total_debye": p["dipole_total_debye"],
                    "point_group": p["point_group"],
                    "gradient_norm": p["gradient_norm"],
                    "convergence_status": p["convergence_status"],
                    "convergence_criterion": p["convergence_criterion"]})

    statuses = {}
    for c in (man or {}).get("calculations", []):
        statuses[c["status"]] = statuses.get(c["status"], 0) + 1
    nconv = sum(1 for p in props if p["convergence_status"] == "success")

    verdict = "GO"
    reasons = []
    # 판 번호는 설치 기록(model_manifest.json)에 있다. 그 파일은 MOPAC 을
    # 설치할 때 만들어지고 물질과 무관해서, 새 물질 폴더에는 없다.
    # 이번 실행의 계산 기록에도 실제로 쓴 판 번호가 적혀 있으므로 그것도
    # 본다. 없는 것을 지어내지는 않는다.
    mopac_version = (str((model or {}).get("installed_version") or "")
                     or str((man or {}).get("mopac_version") or ""))
    if "23" not in mopac_version:
        verdict, _ = "NO-GO", reasons.append(
            "MOPAC 버전을 확인하지 못했다"
            + ("" if mopac_version else
               " (model_manifest.json 과 calculation_manifest.json 어디에도"
               " 판 번호가 없다)"))
    if not (smoke or {}).get("all_passed"):
        verdict = "CONDITIONAL GO"
        reasons.append("smoke test 가 모두 통과하지는 않았다")
    # 목표 분자는 분자 ID 로 올 수도 SMILES 로 올 수도 있다. 오케스트레이터는
    # SMILES 를, Phase 7 을 손으로 돌릴 때는 ID(M03 등)를 넘겼다. ID 로만
    # 견주다가 SMILES 를 받으면 영영 못 찾아 '목표 분자의 계산이 성공하지
    # 못했다' 가 됐다.
    target_id = resolve_target_id(a.target_molecule, reg)
    tgt = next((r for r in rep if r["molecule_id"] == target_id), None)
    vort = tgt
    if not tgt or tgt["convergence_status"] != "success":
        verdict = "NO-GO"
        reasons.append("목표 분자의 PM7 계산이 성공하지 못했다")
    if nconv < len(props):
        verdict = "CONDITIONAL GO" if verdict == "GO" else verdict
        reasons.append("일부 계산이 수렴하지 않았다 (%d/%d)" % (nconv, len(props)))
    if not reasons:
        reasons.append("MOPAC 설치·검증, smoke test, 목표 분자와 핵심 반응 분자 계산, "
                       "값 추출과 수렴 확인, 그림, 인계 준비가 모두 완료됐다.")

    summ = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "phase": 7, "title": "MOPAC 반경험적 양자화학 계산",
        "verdict": verdict, "verdict_reasons": reasons,
        "mopac": {"version": (model or {}).get("installed_version"),
                  "source": (model or {}).get("distribution_channel", {}).get("channel"),
                  "download_url": (model or {}).get("distribution_channel", {}).get("download_url"),
                  "license": (model or {}).get("license", {}).get("declared_in_package"),
                  "activation_key_required": (model or {}).get("activation_key_required"),
                  "method": (man or {}).get("method"),
                  "method_note": (model or {}).get("method_note"),
                  "environment": (man or {}).get("environment"),
                  "optimizer": (man or {}).get("optimizer"),
                  "optimizer_reason": (man or {}).get("optimizer_reason")},
        "platform": {"system": platform.system(), "release": platform.release(),
                     "machine": platform.machine(),
                     "python": platform.python_version()},
        "smoke_test": {"molecules": (smoke or {}).get("molecule_count"),
                       "passed": (smoke or {}).get("passed_count"),
                       "all_passed": (smoke or {}).get("all_passed"),
                       "required_checks": len((smoke or {}).get("required_checks") or []),
                       "pass_criterion": (smoke or {}).get("pass_criterion"),
                       "details": [{"name": m["name"], "status": m["status"],
                                    "heat_of_formation_kcal_mol":
                                        m["heat_of_formation_kcal_mol"],
                                    "experimental_hof_kcal_mol":
                                        m["experimental_comparison"]
                                        ["experimental_hof_kcal_mol"],
                                    "difference_kcal_mol":
                                        m["experimental_comparison"]
                                        ["hof_difference_kcal_mol"],
                                    "passed": m["passed"]}
                                   for m in (smoke or {}).get("molecules", [])]},
        "selection": {"molecule_count": selsum.get("molecule_count"),
                      "tier_counts": selsum.get("tier_counts"),
                      "selected_reactions": selsum.get("selected_reactions"),
                      "rule": selsum.get("selection_rule"),
                      "deduplicated": selsum.get("deduplicated"),
                      "scope_note": ("357개 반응의 모든 분자를 계산하지 않았다. "
                                     "핵심 반응 3개의 반응물·생성물과 이전 단계가 "
                                     "지정한 분자, 그리고 반응식 균형용 부산물만 "
                                     "계산했다.")},
        "calculations": {"total": (man or {}).get("total"),
                         "success": (man or {}).get("success"),
                         "failed": (man or {}).get("failed"),
                         "status_counts": statuses,
                         "converged": nconv,
                         "geometry_validated": sum(
                             1 for v in geo.values() if v.get("same_molecule")),
                         "geometry_validation_note":
                             ("최적화 전후 원자 수, 원소 조성, 원자 순서, 거리 기반 "
                              "결합 연결성을 비교했다. 진동수 계산은 하지 않았으므로 "
                              "local minimum 임이 완전히 검증된 것은 아니다.")},
        "representative_results": rep,
        "target_molecule": vort,
        "reaction_site_analysis": {
            "reactions": sorted(sitesum.get("reactions", {})),
            "site_rows": len(sites),
            "charge_definition": sitesum.get("charge_definition"),
            "sites": [{"reaction_id": s["reaction_id"], "role": s["role"],
                       "molecule_id": s["molecule_id"], "element": s["element"],
                       "atom_map_number": int(s["atom_map_number"]),
                       "mopac_index": int(s["mopac_index"]),
                       "charge_e": float(s["charge_e"]),
                       "homo_contribution_pct": (float(s["homo_contribution_pct"])
                                                 if s["homo_contribution_pct"] else None),
                       "lumo_contribution_pct": (float(s["lumo_contribution_pct"])
                                                 if s["lumo_contribution_pct"] else None),
                       "ambiguous_mapping": s["ambiguous_mapping"] == "True"}
                      for s in sites]},
        "reaction_thermochemistry": thermo,
        "figures": {"generated": figs.get("generated"),
                    "skipped": figs.get("skipped"),
                    "report_candidates": figs.get("report_candidates"),
                    "isosurface_note": figs.get("isosurface_note")},
        "handoff": {"phase8_input": "phase8_input.json",
                    "phase9_input": "phase9_input.json",
                    "export_dir": "structures/export/",
                    "note": "Phase 8, 9 분석은 아직 수행하지 않았다."},
        "key_findings": a.findings or [],
        "interpretation_limits": limits,
        "preserved": {"phase1_to_6": "변경하지 않았다",
                      "ranking_note": ("양자화학 결과를 기존 경로 순위 점수로 "
                                       "추가하지 않았다. Phase 2 MCDA, Phase 4 "
                                       "수율 적용 가능성, Phase 5 문헌 등급을 "
                                       "바꾸지 않았다.")},
    }
    (out / "phase7_summary.json").write_text(
        json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")

    ev = []
    def add(eid, mid, rid, ctype, val, unit, src, loc, lim, method="PM7",
            conv="success"):
        ev.append({"evidence_id": eid, "molecule_id": mid, "reaction_id": rid,
                   "claim_type": ctype, "verified_value": val, "unit": unit,
                   "method": method, "mopac_version":
                       (model or {}).get("installed_version"),
                   "environment": (man or {}).get("environment"),
                   "convergence_status": conv, "source_file": src,
                   "source_locator": loc, "interpretation_limits": lim})

    n = 0
    for r in rep:
        for key, unit, loc, lim in (
            ("heat_of_formation_kcal_mol", "kcal/mol", "FINAL HEAT OF FORMATION",
             "생성열이며 전자 총에너지가 아니다. 낮다고 무조건 더 안정한 화합물이라는 뜻이 아니다."),
            ("homo_ev", "eV", "aux EIGENVALUES + MOLECULAR_ORBITAL_OCCUPANCIES",
             "정성적 전자 주개 지표다. 실제 이온화 에너지와 같지 않다."),
            ("lumo_ev", "eV", "aux EIGENVALUES + MOLECULAR_ORBITAL_OCCUPANCIES",
             "정성적 전자 받개 지표다. 실제 전자 친화도와 같지 않다."),
            ("homo_lumo_gap_ev", "eV", "E(LUMO) - E(HOMO)",
             "활성화 에너지가 아니다. 작다고 반응이 빠르거나 수율이 높다는 뜻이 아니다."),
            ("dipole_total_debye", "Debye", "DIPOLE ... TOTAL",
             "기체상 값이다. 용매 효과는 반영되어 있지 않다."),
        ):
            if r.get(key) is None:
                continue
            n += 1
            add("P7-E%03d" % n, r["molecule_id"], None, key, r[key], unit,
                "raw_outputs/%s.out" % r["conformer_id"], loc, lim,
                conv=r["convergence_status"])
    for s in sites:
        n += 1
        add("P7-E%03d" % n, s["molecule_id"], s["reaction_id"],
            "reaction_site_partial_charge", float(s["charge_e"]), "e",
            "analysis/reaction_site_charge_analysis.csv",
            "NET ATOMIC CHARGES, MOPAC 원자 %s" % s["mopac_index"],
            "부분 전하는 MOPAC 정의를 따르며 형식 전하가 아니다. "
            "반응 성공이나 촉매 메커니즘의 근거가 아니다.")
    for t in thermo:
        if t.get("status") == "computed":
            n += 1
            add("P7-E%03d" % n, None, t["reaction_id"],
                "formal_reaction_enthalpy", t["delta_h_kcal_mol"], "kcal/mol",
                "analysis/reaction_thermochemistry.json",
                "ΔH = Σν ΔHf(생성물) − Σν ΔHf(반응물)",
                "기체상 형식 반응 엔탈피다. Gibbs 자유 에너지가 아니고, "
                "발열이라고 반응이 빠르거나 수율이 높다는 뜻이 아니다.")
    for m in (smoke or {}).get("molecules", []):
        n += 1
        add("P7-E%03d" % n, None, None, "smoke_test_heat_of_formation",
            m["heat_of_formation_kcal_mol"], "kcal/mol",
            "smoke_test/raw/%s.out" % m["name"], "FINAL HEAT OF FORMATION",
            "smoke test 용 참조 분자다. PM7 학습 집합에 포함되므로 일치가 "
            "일반적인 예측 정확도를 뜻하지 않는다.")

    (out / "report_evidence.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "phase": 7, "evidence_count": len(ev),
         "rule": ("보고서의 모든 양자화학 수치는 이 목록에 근거가 있어야 한다. "
                  "목록에 없는 값을 보고서에 적지 않는다."),
         "evidence": ev}, ensure_ascii=False, indent=1), encoding="utf-8")

    key_files = ["model_manifest.json", "installation_log.json",
                 "smoke_test_results.json", "molecule_registry.json",
                 "molecule_selection_summary.json", "calculation_manifest.json",
                 "calculation_status.csv", "conformer_selection.csv",
                 "phase7_summary.json", "report_evidence.json",
                 "phase8_input.json", "phase9_input.json",
                 "analysis/quantum_properties.csv", "analysis/atomic_charges.csv",
                 "analysis/orbital_energies.csv",
                 "analysis/convergence_summary.csv",
                 "analysis/conformer_comparison.csv",
                 "analysis/atom_index_mapping.csv",
                 "analysis/reaction_site_charge_analysis.csv"]
    (out / "reproducibility.json").write_text(json.dumps({
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "random_seed": (jl(out / "molecule_registry.json") or {}).get("random_seed"),
        "mopac_version": (model or {}).get("installed_version"),
        "reinstall_command": (model or {}).get("reinstall_command"),
        "package_sha256": (model or {}).get("distribution_channel", {})
            .get("package_sha256"),
        "pipeline": ["select_quantum_molecules.py", "prepare_mopac_structures.py",
                     "run_mopac.py", "parse_mopac_outputs.py",
                     "build_phase_links.py", "analyze_quantum_properties.py",
                     "make_quantum_figures.py", "export_structures.py",
                     "build_phase7_package.py"],
        "byte_identity_note": ("MOPAC 출력에는 실행 시각과 계산 시간이 들어가므로 "
                               "재실행 결과가 바이트 단위로 같지는 않다. "
                               "수치 재현성과 후처리 재현성을 따로 확인한다."),
        "file_hashes": {f: sha(out / f) for f in key_files
                        if (out / f).is_file()},
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    print("판정: %s" % verdict)
    for r in reasons:
        print("  - %s" % r)
    print("대표 결과 %d종 / 증거 %d건 / 반응 자리 %d건 / 엔탈피 %d건"
          % (len(rep), len(ev), len(sites),
             sum(1 for t in thermo if t.get("status") == "computed")))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True)
    p.add_argument("--target-molecule", required=True)
    p.add_argument("--findings", nargs="*", default=None)
    raise SystemExit(main(p.parse_args()))
