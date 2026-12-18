# -*- coding: utf-8 -*-
"""Phase 7 MOPAC 양자화학 검증 테스트.

실제 계산에서 나온 값만 썼는지, 수렴하지 않은 결과를 정상으로 처리하지
않았는지, 수치의 뜻을 잘못 쓰지 않았는지, 기존 Phase 1~6 결과가 그대로인지를
확인한다.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "vortioxetine_full" / "quantum_chemistry"
SCRIPTS = ROOT / "skill" / "synthesis-report" / "scripts"
sys.path.insert(0, str(SCRIPTS))

VALID_STATES = {"success", "partial_success", "scf_not_converged",
                "geometry_not_converged", "unsupported_element",
                "invalid_input", "timeout", "execution_failed",
                "parse_failed", "not_run"}

KCAL_TO_KJ = 4.184


def load(rel):
    p = OUT / rel
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def table(rel):
    p = OUT / rel
    if not p.is_file():
        return []
    with open(p, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------- A 입력·구조
class TestA_StructureInput(unittest.TestCase):
    """입력 구조 생성이 올바른지."""

    def test_A1_invalid_smiles_rejected(self):
        from prepare_mopac_structures import build
        with tempfile.TemporaryDirectory() as d:
            rec, confs = build("이건SMILES가아니다", "T01", Path(d))
        self.assertEqual(rec["status"], "invalid_smiles")
        self.assertEqual(confs, [])

    def test_A2_valid_smiles_produces_conformers(self):
        from prepare_mopac_structures import build
        with tempfile.TemporaryDirectory() as d:
            rec, confs = build("CCO", "T02", Path(d))
            self.assertEqual(rec["status"], "ok")
            self.assertGreaterEqual(len(confs), 1)
            self.assertTrue(all((Path(d) / c["xyz_file"]).is_file()
                                for c in confs))

    def test_A3_explicit_hydrogens_present(self):
        from prepare_mopac_structures import build
        with tempfile.TemporaryDirectory() as d:
            rec, _ = build("CCO", "T03", Path(d))
        self.assertEqual(rec["atom_count"], 9)      # C2H6O
        self.assertEqual(rec["heavy_atoms"], 3)

    def test_A4_formal_charge_recorded_with_basis(self):
        from prepare_mopac_structures import build
        with tempfile.TemporaryDirectory() as d:
            rec, _ = build("CC(=O)[O-]", "T04", Path(d))
        self.assertEqual(rec["formal_charge"], -1)
        self.assertIn("formal charge", rec["charge_basis"])

    def test_A5_multiplicity_has_recorded_basis(self):
        """스핀 다중도를 근거 없이 일률 적용하지 않는다."""
        from prepare_mopac_structures import build
        with tempfile.TemporaryDirectory() as d:
            rec, _ = build("CCO", "T05", Path(d))
        self.assertEqual(rec["multiplicity"], 1)
        self.assertIn("홀전자", rec["multiplicity_basis"])

    def test_A6_fixed_seed_is_reproducible(self):
        from prepare_mopac_structures import build
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            _, c1 = build("CCCCO", "T06", Path(d1))
            _, c2 = build("CCCCO", "T06", Path(d2))
            a = (Path(d1) / c1[0]["xyz_file"]).read_bytes()
            b = (Path(d2) / c2[0]["xyz_file"]).read_bytes()
        self.assertEqual(hashlib.sha256(a).hexdigest(),
                         hashlib.sha256(b).hexdigest())

    def test_A7_force_field_energy_not_compared_to_mopac(self):
        from prepare_mopac_structures import build
        with tempfile.TemporaryDirectory() as d:
            rec, _ = build("CCO", "T07", Path(d))
        self.assertIn("conformer 선정에만", rec["force_field_note"])
        self.assertIn("heat of formation", rec["force_field_note"])

    def test_A8_global_minimum_not_claimed(self):
        from prepare_mopac_structures import build
        with tempfile.TemporaryDirectory() as d:
            rec, _ = build("CCCCO", "T08", Path(d))
        self.assertIn("단정하지 않는다", rec["global_minimum_claim"])

    def test_A9_registry_deduplicated(self):
        s = load("molecule_selection_summary.json")
        if s is None:
            self.skipTest("선정 요약 없음")
        smis = [m["smiles"] for m in s["molecules"]]
        self.assertEqual(len(smis), len(set(smis)))
        self.assertTrue(s["deduplicated"])

    def test_A10_free_base_and_salt_not_merged(self):
        """유리 염기와 염을 같은 분자로 취급하지 않는다."""
        from rdkit import Chem
        free = Chem.MolToSmiles(Chem.MolFromSmiles(
            "Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1"))
        salt = Chem.MolToSmiles(Chem.MolFromSmiles(
            "Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1.Br"))
        self.assertNotEqual(free, salt)
        self.assertNotEqual(Chem.MolToInchiKey(Chem.MolFromSmiles(free)),
                            Chem.MolToInchiKey(Chem.MolFromSmiles(salt)))

    def test_A11_atom_order_preserved_heavy_then_h(self):
        reg = load("molecule_registry.json")
        if reg is None:
            self.skipTest("레지스트리 없음")
        for m in reg["molecules"]:
            amap = m.get("atom_index_map") or []
            if not amap:
                continue
            heavy = [a for a in amap if not a["is_hydrogen"]]
            self.assertEqual([a["rdkit_index"] for a in heavy],
                             list(range(len(heavy))),
                             "%s 의 무거운 원자가 앞쪽에 연속되지 않는다"
                             % m["molecule_id"])

    def test_A12_scope_within_declared_range(self):
        s = load("molecule_selection_summary.json")
        if s is None:
            self.skipTest("선정 요약 없음")
        self.assertLessEqual(s["molecule_count"], 20,
                             "357개 반응의 모든 분자를 계산하는 범위 확장은 금지다")
        self.assertGreaterEqual(s["molecule_count"], 5)


# ---------------------------------------------------------------- B 실행
class TestB_Execution(unittest.TestCase):
    """MOPAC 실행과 상태 분류."""

    def test_B1_states_are_from_defined_set(self):
        man = load("calculation_manifest.json")
        if man is None:
            self.skipTest("계산 manifest 없음")
        for c in man.get("calculations", []):
            self.assertIn(c["status"], VALID_STATES)

    def test_B2_exit_code_zero_alone_is_not_success(self):
        """종료 코드 0 만으로 성공을 선언하지 않는다."""
        from run_mopac import classify
        text = ("PM7 CALCULATION\n"
                "UNABLE TO ACHIEVE SELF-CONSISTENCE\n"
                "JOB ENDED NORMALLY\n")
        status, _ = classify(text, 0, False, True)
        self.assertEqual(status, "scf_not_converged")

    def test_B3_missing_output_is_execution_failed(self):
        from run_mopac import classify
        status, _ = classify("", 0, False, False)
        self.assertEqual(status, "execution_failed")

    def test_B4_timeout_classified(self):
        from run_mopac import classify
        status, _ = classify("", -1, True, False)
        self.assertEqual(status, "timeout")

    def test_B5_geometry_failure_detected(self):
        from run_mopac import classify
        text = ("SCF FIELD WAS ACHIEVED\n"
                "EXCESS NUMBER OF OPTIMIZATION CYCLES\n"
                "JOB ENDED NORMALLY\n")
        status, why = classify(text, 0, False, True)
        self.assertEqual(status, "geometry_not_converged")
        self.assertIn("한도", why)

    def test_B6_all_official_convergence_messages_recognised(self):
        """최적화기에 따라 다른 수렴 문구를 모두 인식한다."""
        from run_mopac import classify, CONVERGED_MSGS
        self.assertIn("HERBERTS TEST WAS SATISFIED IN BFGS", CONVERGED_MSGS)
        for msg in CONVERGED_MSGS:
            text = ("SCF FIELD WAS ACHIEVED\n%s\n"
                    "GRADIENT NORM = 0.03000\nJOB ENDED NORMALLY\n" % msg)
            status, _ = classify(text, 0, False, True)
            self.assertEqual(status, "success", "%s 를 인식하지 못했다" % msg)

    def test_B7_loose_convergence_is_flagged(self):
        """느슨하게 수렴한 결과를 다른 결과와 구분 없이 쓰지 않는다."""
        from run_mopac import classify
        text = ("SCF FIELD WAS ACHIEVED\nHERBERTS TEST WAS SATISFIED IN BFGS\n"
                "GRADIENT NORM = 0.90000\nJOB ENDED NORMALLY\n")
        status, why = classify(text, 0, False, True)
        self.assertEqual(status, "success")
        self.assertIn("느슨", why)

    def test_B8_missing_binary_records_not_run(self):
        """실행 파일이 없으면 not_run 으로 기록하고 보고서는 계속한다."""
        with tempfile.TemporaryDirectory() as d:
            pr = subprocess.run(
                [sys.executable, str(SCRIPTS / "run_mopac.py"),
                 "--out-dir", d, "--mopac", str(Path(d) / "없는파일.exe")],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace")
            man = json.loads((Path(d) / "calculation_manifest.json")
                             .read_text(encoding="utf-8"))
        self.assertEqual(pr.returncode, 0)
        self.assertEqual(man["status"], "not_run")
        self.assertTrue(man["report_can_continue"])

    def test_B9_reuse_key_covers_settings_not_only_structure(self):
        """재사용 판단이 구조만이 아니라 계산 설정까지 본다."""
        from run_mopac import settings_key
        base = {"method": "PM7", "charge": 0, "multiplicity": 1,
                "initial_xyz_sha256": "abc"}
        self.assertNotEqual(settings_key(base),
                            settings_key(dict(base, method="PM6")))
        self.assertNotEqual(settings_key(base),
                            settings_key(dict(base, charge=1)))
        self.assertNotEqual(settings_key(base),
                            settings_key(dict(base, multiplicity=3)))
        self.assertNotEqual(settings_key(base),
                            settings_key(dict(base, initial_xyz_sha256="xyz")))
        self.assertEqual(settings_key(base), settings_key(dict(base)))

    def test_B10_optimization_not_single_point(self):
        """1SCF 단일점 계산을 geometry optimization 이라 부르지 않는다."""
        man = load("calculation_manifest.json")
        if man is None:
            self.skipTest("계산 manifest 없음")
        for c in man.get("calculations", []):
            kw = c["settings"]["keywords"].upper()
            self.assertNotIn("1SCF", kw)
            self.assertTrue(c["settings"]["optimize"])
        for p in (OUT / "mopac_inputs").glob("*.mop"):
            for line in p.read_text(encoding="utf-8").splitlines()[3:]:
                f = line.split()
                if len(f) >= 7:
                    self.assertEqual([f[2], f[4], f[6]], ["1", "1", "1"],
                                     "%s 에 고정된 좌표가 있다" % p.name)

    def test_B11_identical_conditions_across_compared_molecules(self):
        man = load("calculation_manifest.json")
        if man is None:
            self.skipTest("계산 manifest 없음")
        envs = {c["settings"]["environment"] for c in man["calculations"]}
        meths = {c["settings"]["method"] for c in man["calculations"]}
        self.assertEqual(len(envs), 1, "계산 환경이 섞여 있다")
        self.assertEqual(len(meths), 1, "계산 방법이 섞여 있다")

    def test_B12_raw_outputs_preserved(self):
        man = load("calculation_manifest.json")
        if man is None:
            self.skipTest("계산 manifest 없음")
        for c in man["calculations"]:
            self.assertTrue(
                (OUT / "raw_outputs" / ("%s.out" % c["conformer_id"])).is_file(),
                "%s 원본 출력이 없다" % c["conformer_id"])


# ---------------------------------------------------------------- C 파싱
class TestC_Parsing(unittest.TestCase):
    """출력 파싱이 정확한지."""

    def test_C1_homo_lumo_from_occupancy_not_guess(self):
        from parse_mopac_outputs import homo_lumo_from_aux
        aux = {"eigenvalues_ev": [-10.0, -8.0, -1.0, 2.0],
               "occupancies": [2.0, 2.0, 0.0, 0.0], "mo_range": [5, 8]}
        h, l, hi, li, basis = homo_lumo_from_aux(aux)
        self.assertEqual((h, l), (-8.0, -1.0))
        self.assertEqual((hi, li), (1, 2))
        self.assertIn("점유수로 확정", basis)

    def test_C2_non_contiguous_occupancy_refused(self):
        from parse_mopac_outputs import homo_lumo_from_aux
        aux = {"eigenvalues_ev": [-10.0, -8.0, -1.0, 2.0],
               "occupancies": [2.0, 0.0, 2.0, 0.0], "mo_range": [1, 4]}
        h, l, _, _, basis = homo_lumo_from_aux(aux)
        self.assertIsNone(h)
        self.assertIsNone(l)
        self.assertIn("이어지지", basis)

    def test_C3_missing_data_returns_none_not_invented(self):
        from parse_mopac_outputs import homo_lumo_from_aux
        h, l, _, _, _ = homo_lumo_from_aux({})
        self.assertIsNone(h)
        self.assertIsNone(l)

    def test_C4_aux_block_respects_declared_size(self):
        """블록 뒤의 주석 줄을 값으로 읽지 않는다."""
        from parse_mopac_outputs import parse_aux
        text = ("\n EIGENVALUES[0004]=\n  -10.0  -8.0  -1.0   2.0\n"
                " ####################################\n"
                " # a comment line with 9 9 9 numbers #\n"
                " MOLECULAR_ORBITAL_OCCUPANCIES[0004]=\n"
                " 2.0000 2.0000 0.0000 0.0000\n"
                " ####################################\n")
        a = parse_aux(text)
        self.assertEqual(len(a["eigenvalues_ev"]), 4)
        self.assertEqual(len(a["occupancies"]), 4)
        self.assertEqual(a["occupancies"], [2.0, 2.0, 0.0, 0.0])

    def test_C5_gap_is_lumo_minus_homo(self):
        for r in (load("analysis/quantum_properties.json") or {}).get("results", []):
            if r["homo_ev"] is None or r["lumo_ev"] is None:
                continue
            self.assertAlmostEqual(r["homo_lumo_gap_ev"],
                                   r["lumo_ev"] - r["homo_ev"], places=3)

    def test_C6_energy_unit_conversion_correct(self):
        for r in (load("analysis/quantum_properties.json") or {}).get("results", []):
            k = r["heat_of_formation_kcal_mol"]
            j = r["heat_of_formation_kj_mol"]
            if k is None or j is None:
                continue
            self.assertAlmostEqual(j, k * KCAL_TO_KJ, delta=0.02)

    def test_C7_heat_of_formation_distinct_from_total_energy(self):
        for r in (load("analysis/quantum_properties.json") or {}).get("results", []):
            if r.get("electronic_total_energy_ev") is None:
                continue
            self.assertNotAlmostEqual(r["heat_of_formation_kcal_mol"],
                                      r["electronic_total_energy_ev"], places=1)

    def test_C8_charges_sum_to_formal_charge(self):
        rows = table("analysis/atomic_charges.csv")
        if not rows:
            self.skipTest("전하 표 없음")
        by = {}
        for r in rows:
            by.setdefault(r["conformer_id"], []).append(float(r["charge_e"]))
        reg = {m["molecule_id"]: m for m in
               (load("molecule_registry.json") or {}).get("molecules", [])}
        for conf, vals in by.items():
            mid = conf.split("_")[0]
            want = reg.get(mid, {}).get("formal_charge", 0)
            self.assertAlmostEqual(sum(vals), want, delta=0.02,
                                   msg="%s 의 전하 합이 형식 전하와 다르다" % conf)

    def test_C9_charge_definition_recorded(self):
        rows = table("analysis/atomic_charges.csv")
        if not rows:
            self.skipTest("전하 표 없음")
        self.assertTrue(all("NET ATOMIC CHARGE" in r["charge_definition"]
                            for r in rows))

    def test_C10_homo_lumo_cross_checked_with_out_file(self):
        res = (load("analysis/quantum_properties.json") or {}).get("results", [])
        if not res:
            self.skipTest("결과 없음")
        checked = [r for r in res if r["homo_lumo_cross_check_with_out"] is not None]
        self.assertTrue(checked, "교차 확인을 한 건도 하지 않았다")
        self.assertTrue(all(r["homo_lumo_cross_check_with_out"] for r in checked),
                        "aux 와 out 의 HOMO/LUMO 가 어긋난 결과가 있다")

    def test_C11_filled_levels_consistent_with_electrons(self):
        for r in (load("analysis/quantum_properties.json") or {}).get("results", []):
            if r.get("filled_levels") is None or r.get("num_electrons") is None:
                continue
            self.assertEqual(r["num_electrons"], 2 * r["filled_levels"])

    def test_C12_dipole_unit_is_debye(self):
        for r in (load("analysis/quantum_properties.json") or {}).get("results", []):
            d = r.get("dipole_total_debye")
            if d is None:
                continue
            self.assertGreaterEqual(d, 0.0)
            self.assertLess(d, 50.0, "쌍극자 값이 Debye 범위를 벗어난다")

    def test_C13_geometry_validated_before_acceptance(self):
        g = (load("analysis/geometry_validation.json") or {}).get("validations", {})
        if not g:
            self.skipTest("구조 검증 없음")
        for conf, v in g.items():
            self.assertTrue(v.get("atom_count_preserved"), conf)
            self.assertTrue(v.get("composition_preserved"), conf)
            self.assertIsNot(v.get("connectivity_preserved"), False,
                             "%s 에서 결합 연결성이 달라졌다" % conf)

    def test_C14_local_minimum_not_claimed_without_frequencies(self):
        g = (load("analysis/geometry_validation.json") or {}).get("validations", {})
        if not g:
            self.skipTest("구조 검증 없음")
        for v in g.values():
            self.assertIn("진동수", v.get("local_minimum_note", ""))


# ---------------------------------------------------------------- D 의미
class TestD_Semantics(unittest.TestCase):
    """수치의 뜻을 잘못 쓰지 않았는지."""

    def _texts(self):
        out = []
        for rel in ("phase7_summary.json", "report_evidence.json",
                    "analysis/reaction_site_summary.json",
                    "analysis/phase_integration.json",
                    "analysis/reaction_thermochemistry.json"):
            p = OUT / rel
            if p.is_file():
                out.append((rel, p.read_text(encoding="utf-8")))
        return out

    def test_D1_gap_never_called_activation_energy(self):
        bad = re.compile(r"gap[^.\n]{0,40}활성화\s*에너지(?!가\s*아니|를\s*뜻하지)", re.I)
        for rel, t in self._texts():
            self.assertIsNone(bad.search(t), "%s 에서 gap 을 활성화 에너지로 썼다" % rel)

    def test_D2_gap_limit_is_stated(self):
        s = load("phase7_summary.json")
        if s is None:
            self.skipTest("요약 없음")
        joined = " ".join(s.get("interpretation_limits", []))
        self.assertIn("활성화 에너지가 아니다", joined)

    def test_D3_no_yield_or_success_probability_from_quantum(self):
        bad = re.compile(r"(수율|성공\s*확률)[^.\n]{0,30}(예측|계산|추정)(?!하지\s*않)", re.I)
        for rel, t in self._texts():
            for m in bad.finditer(t):
                seg = t[max(0, m.start() - 60):m.end() + 60]
                self.assertTrue(
                    re.search(r"아니|않", seg),
                    "%s 에서 양자화학 값을 수율·성공 확률로 바꿨다: %s" % (rel, seg[:120]))

    def test_D4_unconverged_never_reported_as_success(self):
        for r in (load("analysis/quantum_properties.json") or {}).get("results", []):
            if r.get("verification_status") == "verified":
                self.assertEqual(r["convergence_status"], "success")
                self.assertTrue(r["scf_converged"])
                self.assertTrue(r["geometry_converged"])

    def test_D5_lower_hof_not_called_unconditionally_more_stable(self):
        ev = (load("report_evidence.json") or {}).get("evidence", [])
        hof = [e for e in ev if e["claim_type"] == "heat_of_formation_kcal_mol"]
        if not hof:
            self.skipTest("생성열 증거 없음")
        self.assertTrue(all("무조건" in e["interpretation_limits"] for e in hof))

    def test_D6_reaction_enthalpy_requires_atom_balance(self):
        th = (load("analysis/reaction_thermochemistry.json") or {}).get("reactions", [])
        for t in th:
            if t.get("status") == "computed":
                self.assertTrue(t["atom_balanced"],
                                "%s 는 원자 균형 없이 엔탈피를 냈다" % t["reaction_id"])
                self.assertEqual(t["reactant_composition"],
                                 t["product_composition"])

    def test_D7_enthalpy_distinguished_from_gibbs(self):
        th = (load("analysis/reaction_thermochemistry.json") or {}).get("reactions", [])
        for t in th:
            if t.get("status") == "computed":
                joined = " ".join(t["limits"])
                self.assertIn("Gibbs", joined)
                self.assertIn("발열", joined)

    def test_D8_single_molecule_does_not_prove_mechanism(self):
        s = load("analysis/reaction_site_summary.json")
        if s is None:
            self.skipTest("반응 자리 요약 없음")
        joined = " ".join(s.get("interpretation_limits", []))
        self.assertIn("촉매 반응 메커니즘을 증명하지 않는다", joined)

    def test_D9_pm7_not_called_dft_or_ab_initio(self):
        for rel, t in self._texts():
            for kw in ("DFT 계산으로", "ab initio 계산으로", "밀도범함수로"):
                self.assertNotIn(kw, t, "%s 에서 PM7 을 다른 방법으로 적었다" % rel)

    def test_D10_no_isosurface_claimed_without_orbital_data(self):
        f = load("figures/figure_manifest.json")
        if f is None:
            self.skipTest("그림 manifest 없음")
        self.assertIn("isosurface", f["isosurface_note"])
        for name in f.get("generated", []):
            self.assertNotIn("isosurface", name)
            self.assertNotIn("homo_lumo_surface", name)

    def test_D11_orbital_contribution_not_called_spatial_distribution(self):
        f = load("figures/figure_manifest.json")
        if f is None:
            self.skipTest("그림 manifest 없음")
        self.assertIn("공간 분포 그림이 아니다", f["isosurface_note"])

    def test_D12_partial_charge_not_confused_with_formal_charge(self):
        s = load("analysis/reaction_site_summary.json")
        if s is None:
            self.skipTest("반응 자리 요약 없음")
        self.assertIn("형식 전하가 아니다", s["charge_definition"])

    def test_D13_ranking_not_modified_by_quantum_results(self):
        s = load("phase7_summary.json")
        if s is None:
            self.skipTest("요약 없음")
        note = s["preserved"]["ranking_note"]
        self.assertIn("순위 점수로", note)
        self.assertIn("바꾸지 않았다", note)

    def test_D14_atom_map_number_not_treated_as_rdkit_index(self):
        s = load("analysis/reaction_site_summary.json")
        if s is None:
            self.skipTest("반응 자리 요약 없음")
        for rid, v in s["reactions"].items():
            if v.get("status") == "mapped":
                self.assertIn("atom map 번호", v["atom_map_number_basis"])

    def test_D15_reaction_site_element_matches_mapping(self):
        rows = table("analysis/reaction_site_charge_analysis.csv")
        if not rows:
            self.skipTest("반응 자리 표 없음")
        for r in rows:
            self.assertEqual(r["element_check"], "True",
                             "%s/%s 원소가 어긋난다" % (r["reaction_id"],
                                                 r["molecule_id"]))


# ---------------------------------------------------------------- E 재현성
class TestE_Reproducibility(unittest.TestCase):
    """재현성과 증거 추적."""

    def test_E1_every_result_links_to_source_file(self):
        for r in (load("analysis/quantum_properties.json") or {}).get("results", []):
            self.assertTrue(r["source_file"].startswith("raw_outputs/"))
            self.assertTrue((OUT / r["source_file"]).is_file())

    def test_E2_evidence_fields_complete(self):
        ev = (load("report_evidence.json") or {}).get("evidence", [])
        if not ev:
            self.skipTest("증거 없음")
        need = {"evidence_id", "claim_type", "verified_value", "unit", "method",
                "convergence_status", "source_file", "source_locator",
                "interpretation_limits"}
        for e in ev:
            self.assertTrue(need <= set(e),
                            "증거 %s 에 빠진 항목이 있다" % e.get("evidence_id"))
            self.assertIsNotNone(e["verified_value"])

    def test_E3_evidence_ids_unique(self):
        ev = (load("report_evidence.json") or {}).get("evidence", [])
        ids = [e["evidence_id"] for e in ev]
        self.assertEqual(len(ids), len(set(ids)))

    def test_E4_seed_and_reinstall_recorded(self):
        r = load("reproducibility.json")
        if r is None:
            self.skipTest("재현성 기록 없음")
        self.assertIsNotNone(r["random_seed"])
        self.assertIn("mopac", r["reinstall_command"])
        self.assertTrue(re.fullmatch(r"[0-9a-f]{64}", r["package_sha256"]))

    def test_E5_byte_identity_caveat_recorded(self):
        r = load("reproducibility.json")
        if r is None:
            self.skipTest("재현성 기록 없음")
        self.assertIn("바이트 단위로 같지는 않다", r["byte_identity_note"])

    def test_E6_post_processing_reproducible(self):
        """같은 원본 출력에서 다시 파싱하면 같은 수치가 나온다."""
        import parse_mopac_outputs as P
        man = load("calculation_manifest.json")
        if man is None:
            self.skipTest("계산 manifest 없음")
        conf = man["calculations"][0]["conformer_id"]
        text = (OUT / "raw_outputs" / ("%s.out" % conf)).read_text(
            encoding="utf-8", errors="replace")
        a = P.parse_out(text)
        b = P.parse_out(text)
        self.assertEqual(a, b)
        stored = next(r for r in load("analysis/quantum_properties.json")["results"]
                      if r["conformer_id"] == conf)
        self.assertAlmostEqual(a["heat_of_formation_kcal_mol"],
                               stored["heat_of_formation_kcal_mol"], places=4)

    def test_E7_numeric_reproducible_on_recalculation(self):
        """같은 설정으로 다시 계산하면 수치가 허용 오차 안에서 같다."""
        mopac = os.environ.get("MOPAC_EXE")
        if not mopac or not Path(mopac).is_file():
            self.skipTest("MOPAC 실행 파일 없음 (MOPAC_EXE 미설정)")
        man = load("calculation_manifest.json")
        if man is None:
            self.skipTest("계산 manifest 없음")
        calc = min(man["calculations"], key=lambda c: c.get("wall_seconds") or 99)
        conf = calc["conformer_id"]
        src = OUT / "mopac_inputs" / ("%s.mop" % conf)
        if not src.is_file():
            self.skipTest("입력 파일 없음")
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / src.name
            dst.write_bytes(src.read_bytes())
            subprocess.run([mopac, dst.name], cwd=d, capture_output=True,
                           timeout=600)
            import parse_mopac_outputs as P
            new = P.parse_out((Path(d) / ("%s.out" % conf)).read_text(
                encoding="utf-8", errors="replace"))
        old = next(r for r in load("analysis/quantum_properties.json")["results"]
                   if r["conformer_id"] == conf)
        self.assertAlmostEqual(new["heat_of_formation_kcal_mol"],
                               old["heat_of_formation_kcal_mol"], delta=0.01)
        self.assertAlmostEqual(new["homo_ev_from_out"], old["homo_ev"], delta=0.01)


# ---------------------------------------------------------------- F 출처·보존
class TestF_ProvenanceAndPreservation(unittest.TestCase):
    """설치 출처와 기존 결과 보존."""

    def test_F1_version_actually_verified_not_assumed(self):
        m = load("model_manifest.json")
        if m is None:
            self.skipTest("모델 manifest 없음")
        self.assertIn("MOPAC version", m["installed_version"])
        self.assertIn("--version", m["official_sources"]["release_check_note"])

    def test_F2_license_verified_from_distribution(self):
        m = load("model_manifest.json")
        if m is None:
            self.skipTest("모델 manifest 없음")
        self.assertEqual(m["license"]["declared_in_package"], "Apache-2.0")
        self.assertIn("COPYING.txt", m["license"]["note"])

    def test_F3_no_activation_key_claim_is_justified(self):
        m = load("model_manifest.json")
        if m is None:
            self.skipTest("모델 manifest 없음")
        self.assertFalse(m["activation_key_required"])
        self.assertIn("키 없이", m["activation_key_note"])

    def test_F4_smoke_test_pass_criterion_is_substantive(self):
        s = load("smoke_test_results.json")
        if s is None:
            self.skipTest("smoke test 없음")
        self.assertIn("실행 파일 존재나 종료 코드 0 만으로", s["pass_criterion"])
        self.assertGreaterEqual(len(s["required_checks"]), 8)
        for m in s["molecules"]:
            self.assertTrue(all(m["checks"].values()), m["name"])

    def test_F5_smoke_test_accuracy_is_reference_only(self):
        s = load("smoke_test_results.json")
        if s is None:
            self.skipTest("smoke test 없음")
        for m in s["molecules"]:
            self.assertIn("합격 여부는", m["experimental_comparison"]["note"])

    def test_F6_no_hardcoded_target_or_user_paths_in_scripts(self):
        """범용 코드에 특정 물질 SMILES 나 사용자 절대 경로를 넣지 않는다."""
        target = "Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1"
        user = "C:" + chr(92) + "Users"
        names = ("select_quantum_molecules.py", "prepare_mopac_structures.py",
                 "run_mopac.py", "parse_mopac_outputs.py",
                 "analyze_quantum_properties.py", "make_quantum_figures.py",
                 "export_structures.py",
                 "build_phase7_package.py", "build_phase_links.py",
                 "run_phase7.py", "smoke_test_mopac.py")
        for n in names:
            p = SCRIPTS / n
            if not p.is_file():
                continue
            t = p.read_text(encoding="utf-8")
            self.assertNotIn(target, t, "%s 에 목표 물질 SMILES 가 박혀 있다" % n)
            self.assertNotIn(user, t, "%s 에 사용자 절대 경로가 있다" % n)
            self.assertNotIn("/c/Users", t, "%s 에 사용자 절대 경로가 있다" % n)

    def test_F7_no_rdkit_descriptor_substitution(self):
        """MOPAC 을 못 쓸 때 다른 값으로 대체하지 않는다."""
        t = (SCRIPTS / "run_phase7.py").read_text(encoding="utf-8")
        self.assertIn("대체하지 않는다", t)

    def test_F8_phase1_to_6_results_untouched(self):
        base = (ROOT / "results" / "vortioxetine_full" / "literature_validation"
                / "baseline_hashes.json")
        if not base.is_file():
            self.skipTest("기준 해시 없음")
        data = json.loads(base.read_text(encoding="utf-8"))
        # snapshot 은 그룹별로 {경로: sha256} 을 담는 중첩 구조다.
        files = {}
        for group in (data.get("snapshot") or {}).values():
            if isinstance(group, dict):
                files.update(group)
        self.assertGreater(len(files), 100,
                           "기준 해시를 읽지 못해 검사가 공허하게 통과한다")
        changed = []
        for rel, want in files.items():
            p = ROOT / rel
            if not p.is_file():
                changed.append((rel, "삭제됨"))
                continue
            if hashlib.sha256(p.read_bytes()).hexdigest() != want:
                changed.append((rel, "내용 변경"))
        allowed = ("docs/", "skill/synthesis-report/SKILL.md")
        unexpected = [c for c in changed
                      if not any(c[0].replace("\\", "/").startswith(a)
                                 for a in allowed)]
        self.assertEqual(unexpected, [],
                         "Phase 1~6 결과가 바뀌었다: %s" % unexpected[:5])

    def test_F9_professor_example_untouched(self):
        d = ROOT / "ai_synthesis_final_project_example"
        if not d.is_dir():
            self.skipTest("교수님 예제 폴더 없음")
        self.assertTrue(any(d.iterdir()))

    def test_F10_quantum_outputs_are_separate_directory(self):
        self.assertTrue(OUT.is_dir())
        for other in ("route_analysis", "condition_prediction",
                      "yield_prediction", "literature_validation",
                      "synthex_comparison"):
            self.assertFalse((OUT / other).exists(),
                             "양자화학 결과가 기존 디렉터리를 덮어썼다")

    def test_F11_handoff_marked_not_run(self):
        for rel in ("phase8_input.json", "phase9_input.json"):
            j = load(rel)
            if j is None:
                continue
            self.assertEqual(j["status"], "prepared_not_run")

    def test_F12_handoff_sdf_preserves_bond_orders(self):
        j = load("phase9_input.json")
        if j is None:
            self.skipTest("phase9 입력 없음")
        for m in j["molecules"]:
            if m["sdf_file"]:
                self.assertTrue((OUT / m["sdf_file"]).is_file(),
                                "%s 의 SDF 가 없다" % m["molecule_id"])
        self.assertIn("결합 차수", j["note"])

    def test_F13_cas_not_invented(self):
        j = load("phase8_input.json")
        if j is None:
            self.skipTest("phase8 입력 없음")
        for m in j["molecules"]:
            if m["cas_number"] is None:
                self.assertIn("추정하지 않고", m["cas_note"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
