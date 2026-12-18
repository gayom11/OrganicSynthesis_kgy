"""Phase 8 — EPI Suite 물성 분석 검증 테스트.

§40 의 Phase 8 항목을 따른다.
  A. 물성 입력 구조 검증
  B. BP/MP 파싱
  C. 단위 변환
  D. 물질 형태 구분
  E. 실제 프로그램 실패 처리
  F. 예측값과 실험값 구분
"""

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(ROOT, "skill", "synthesis-report", "scripts")
RESULTS = os.path.join(ROOT, "results", "vortioxetine_full", "physicochemical_properties")
QC = os.path.join(ROOT, "results", "vortioxetine_full", "quantum_chemistry")
sys.path.insert(0, SCRIPTS)

import parse_episuite as PE  # noqa: E402
import run_episuite as RE  # noqa: E402


def load(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return json.load(fh)


class TestA_StructureInput(unittest.TestCase):
    """입력 구조가 Phase 7 과 같고, 배치 형식 규칙을 지키는지."""

    @classmethod
    def setUpClass(cls):
        cls.targets = load(RESULTS, "phase8_targets.json")
        cls.p7 = load(QC, "phase8_input.json")
        cls.registry = load(RESULTS, "property_registry.json")["molecules"]

    def test_A1_targets_come_from_phase7(self):
        p7_ids = {m["molecule_id"] for m in self.p7["molecules"]}
        for m in self.targets["molecules"]:
            self.assertIn(m["molecule_id"], p7_ids,
                          "Phase 7 에 없는 분자를 새로 만들었다: %s" % m["molecule_id"])

    def test_A2_smiles_identical_to_phase7(self):
        p7 = {m["molecule_id"]: m["canonical_smiles"] for m in self.p7["molecules"]}
        for m in self.targets["molecules"]:
            self.assertEqual(m["canonical_smiles"], p7[m["molecule_id"]],
                             "%s 의 SMILES 가 Phase 7 과 다르다" % m["molecule_id"])

    def test_A3_exclusions_have_reasons(self):
        for e in self.targets["excluded"]:
            self.assertTrue(e.get("reason"), "제외 사유가 비어 있다: %s" % e["molecule_id"])

    def test_A4_batch_format_no_space_in_identifier(self):
        """공식 형식: SMILES 다음 첫 공백까지가 구조다. 식별자에 공백이 있으면 안 된다."""
        for m in self.targets["molecules"]:
            self.assertNotIn(" ", m["molecule_id"])
            self.assertNotIn(" ", m["canonical_smiles"])

    def test_A5_write_batch_input_rejects_space_in_smiles(self):
        with self.assertRaises(ValueError):
            RE.write_batch_input([{"smiles": "C C", "molecule_id": "X"}],
                                 os.path.join(RESULTS, "logs", "_test_reject.smi"))

    def test_A6_echoed_structure_is_same_molecule(self):
        """프로그램이 돌려준 구조가 내가 넣은 것과 같은 분자여야 한다.

        EPI Suite 는 고리 닫힘 번호를 다시 매겨 출력한다
        (Brc1ccccc1N1CCNCC1 -> Brc2ccccc2N1CCNCC1).
        문자열이 아니라 정규화한 구조로 비교해야 한다.
        """
        for r in self.registry:
            self.assertTrue(r["structure_roundtrip_ok"],
                            "%s: %s" % (r["molecule_id"], r["structure_roundtrip_note"]))

    def test_A6b_roundtrip_check_actually_ran(self):
        """구조 비교가 건너뛰어지지 않았는지 (RDKit 부재 등).

        SMILES, 분자식, 분자량 세 가지를 모두 확인해야 한다.
        """
        for r in self.registry:
            self.assertIsNotNone(r["structure_roundtrip_ok"],
                                 "%s: 구조 비교를 수행하지 못했다" % r["molecule_id"])
            checks = r["structure_roundtrip_checks"]
            for key in ("smiles", "formula", "molecular_weight"):
                self.assertIs(checks.get(key), True,
                              "%s: %s 확인이 통과하지 않았다" % (r["molecule_id"], key))

    def test_A6c_uppercase_element_symbols_handled(self):
        """EPI Suite 가 Cl 을 CL 로 출력해도 구조 비교가 성립해야 한다.

        M07 (bis(2-chloroethyl)amine) 에서 실제로 겪은 문제다.
        """
        import analyze_properties as AP
        self.assertEqual(AP.normalize_epi_smiles("CLCCNCCCL"), "ClCCNCCCl")
        self.assertEqual(AP.normalize_epi_smiles("BRc1ccccc1"), "Brc1ccccc1")

    def test_A7_all_targets_present_in_results(self):
        got = {r["molecule_id"] for r in self.registry}
        want = {m["molecule_id"] for m in self.targets["molecules"]}
        self.assertEqual(got, want, "입력과 결과의 분자 집합이 다르다")


class TestB_Parsing(unittest.TestCase):
    """BP/MP 파싱이 실제 원본 출력과 일치하는지."""

    @classmethod
    def setUpClass(cls):
        cls.parsed = load(RESULTS, "parsed", "phase8_properties.json")
        cls.registry = {r["molecule_id"]: r for r in
                        load(RESULTS, "property_registry.json")["molecules"]}
        cls.raw_dir = os.path.join(RESULTS, "raw")

    def test_B1_every_molecule_has_bp_and_mp(self):
        for mid, r in self.registry.items():
            self.assertIsNotNone(r["bp_estimated_c"], "%s: 끓는점이 없다" % mid)
            self.assertIsNotNone(r["mp_estimated_c"], "%s: 녹는점이 없다" % mid)

    def test_B2_values_appear_in_raw_output(self):
        """파싱한 값이 원본 파일에 실제로 있는 문자열이어야 한다."""
        raw = open(os.path.join(self.raw_dir, "MPBPWIN_BATCH01.OUT"),
                   encoding="utf-8", errors="replace").read()
        for mid, r in self.registry.items():
            self.assertIn("%.2f" % r["bp_estimated_c"], raw,
                          "%s 의 끓는점 %.2f 가 원본에 없다" % (mid, r["bp_estimated_c"]))

    def test_B3_record_count_matches_input(self):
        for mod, n in self.parsed["record_counts"].items():
            self.assertEqual(n, len(self.registry),
                             "%s 의 레코드 수가 분자 수와 다르다" % mod)

    def test_B4_no_coverage_gap(self):
        self.assertEqual(self.parsed["coverage"]["missing"], [])
        self.assertEqual(self.parsed["coverage"]["unexpected"], [])

    def test_B5_experimental_block_not_shifted(self):
        """실험 DB 블록이 다른 분자에 붙지 않았는지.

        EPI Suite 는 실험값 블록을 SMILES 행 '앞'에 인쇄한다.
        잘못 자르면 직전 분자에 붙는다. 실제로 겪은 결함이다.
        """
        raw = open(os.path.join(self.raw_dir, "MPBPWIN_BATCH01.OUT"),
                   encoding="utf-8", errors="replace").read()
        records = PE.split_records(raw)
        for head, body in records:
            if not head.strip():
                continue
            # 머리말 안에 SMILES 행이 들어가면 경계가 잘못된 것이다
            self.assertNotIn("SMILES :", head)
            # 본문에는 자기 SMILES 가 정확히 하나만 있어야 한다
            self.assertEqual(body.count("SMILES :"), 1)

    def test_B6_mp_method_spread_matches_two_methods(self):
        for mid, r in self.registry.items():
            if r["mp_joback_c"] is None or r["mp_gold_ogle_c"] is None:
                continue
            self.assertAlmostEqual(
                r["mp_method_spread_c"], abs(r["mp_joback_c"] - r["mp_gold_ogle_c"]),
                places=2, msg="%s: 방법 불일치 폭 계산이 맞지 않는다" % mid)

    def test_B7_selected_mp_between_two_methods(self):
        for mid, r in self.registry.items():
            if r["mp_joback_c"] is None or r["mp_gold_ogle_c"] is None:
                continue
            lo, hi = sorted((r["mp_joback_c"], r["mp_gold_ogle_c"]))
            self.assertGreaterEqual(r["mp_estimated_c"], lo - 0.01, mid)
            self.assertLessEqual(r["mp_estimated_c"], hi + 0.01, mid)


class TestC_Units(unittest.TestCase):
    """단위와 조건이 값과 함께 기록됐는지."""

    @classmethod
    def setUpClass(cls):
        cls.parsed = load(RESULTS, "parsed", "phase8_properties.json")
        cls.registry = {r["molecule_id"]: r for r in
                        load(RESULTS, "property_registry.json")["molecules"]}

    def test_C1_bp_unit_and_condition_recorded(self):
        for mid, mol in self.parsed["molecules"].items():
            bp = mol["modules"]["MPBPWIN"]["estimated"]["boiling_point"]
            self.assertEqual(bp["unit"], "deg C")
            self.assertIn("1 atm", bp["condition"]["value"])
            self.assertFalse(bp["condition"]["printed_in_output"],
                             "출력에 압력이 인쇄되지 않는다는 사실을 기록해야 한다")

    def test_C2_vapor_pressure_mmhg_to_pa(self):
        """mm Hg -> Pa 변환이 1 mmHg = 133.322387415 Pa 와 맞는지."""
        for mid, r in self.registry.items():
            if r["vp_estimated_mmhg"] is None:
                continue
            self.assertAlmostEqual(
                r["vp_estimated_pa"] / r["vp_estimated_mmhg"], 133.322387415,
                places=6, msg="%s: 증기압 단위 변환이 틀렸다" % mid)

    def test_C3_vapor_pressure_temperature_recorded(self):
        for mid, mol in self.parsed["molecules"].items():
            vp = mol["modules"]["MPBPWIN"]["estimated"]["vapor_pressure"]
            self.assertIsNotNone(vp["temperature_c"], "%s: 증기압 온도가 없다" % mid)

    def test_C4_vapor_pressure_input_source_recorded(self):
        """증기압이 어떤 BP 를 썼는지, 그게 실험값인지 예측값인지 기록돼야 한다."""
        for mid, r in self.registry.items():
            self.assertIsNotNone(r["vp_bp_used_source"], "%s: 사용 BP 출처가 없다" % mid)
            self.assertIn(r["vp_bp_used_source"], ("exp database", "estimated"))

    def test_C5_log_kow_is_dimensionless_and_not_log_d(self):
        for mid, mol in self.parsed["molecules"].items():
            k = mol["modules"]["KOWWIN"]["estimated"]["log_kow"]
            self.assertIn("무차원", k["unit"])
            self.assertIn("log D", k["definition_note"])

    def test_C6_water_solubility_unit_and_temperature(self):
        for mid, mol in self.parsed["molecules"].items():
            w = mol["modules"]["WSKOWWIN"]["estimated"]["water_solubility"]
            self.assertEqual(w["unit"], "mg/L")
            self.assertIsNotNone(w["temperature_c"])

    def test_C7_subcooled_vp_distinguished(self):
        for mid, mol in self.parsed["molecules"].items():
            vp = mol["modules"]["MPBPWIN"]["estimated"]["vapor_pressure"]
            self.assertIn("다른 양", vp["subcooled_liquid_note"])


class TestD_SubstanceForm(unittest.TestCase):
    """유리 염기와 염을 구분하는지."""

    @classmethod
    def setUpClass(cls):
        cls.ext = load(RESULTS, "experimental_reference.json")
        cls.targets = load(RESULTS, "phase8_targets.json")
        cls.comparison = load(RESULTS, "property_comparison.json")

    def test_D1_all_targets_are_neutral_free_base(self):
        for m in self.targets["molecules"]:
            self.assertEqual(m["formal_charge"], 0, m["molecule_id"])
            self.assertIn("free base", m["form"])

    def test_D2_salt_recorded_as_separate_substance(self):
        salts = [e for e in self.ext["entries"] if e.get("form") == "hydrobromide salt"]
        self.assertTrue(salts, "염 형태 기록이 없다")
        for s in salts:
            self.assertIsNone(s["molecule_id"],
                              "염을 계산 대상 분자 ID 에 묶으면 안 된다")
            self.assertEqual(s["validation_status"], "reference_only")

    def test_D3_free_base_and_salt_have_different_cas(self):
        free = next(e for e in self.ext["entries"]
                    if e.get("cas_number") and e.get("form") == "free base")
        salt = next(e for e in self.ext["entries"]
                    if e.get("cas_number") and e.get("form") == "hydrobromide salt")
        self.assertNotEqual(free["cas_number"], salt["cas_number"])

    def test_D4_comparisons_only_between_same_form(self):
        for c in self.comparison["comparisons"]:
            self.assertTrue(c.get("same_form"),
                            "서로 다른 물질 형태를 비교했다: %s" % c["molecule_id"])

    def test_D5_no_invented_cas(self):
        """CAS 는 출처가 있는 것만 쓴다."""
        for m in self.targets["molecules"]:
            if m.get("cas_number"):
                self.assertTrue(m.get("cas_note"), "%s: CAS 출처 기록이 없다" % m["molecule_id"])


class TestE_FailureHandling(unittest.TestCase):
    """실제 프로그램 실패를 성공으로 표시하지 않는지."""

    @classmethod
    def setUpClass(cls):
        cls.manifest = load(RESULTS, "run_manifest.json")
        cls.smoke = load(RESULTS, "smoke_test", "smoke_test_results.json")

    def test_E1_status_values_are_known(self):
        allowed = {RE.STATUS_SUCCESS, RE.STATUS_PARTIAL, RE.STATUS_NO_OUTPUT,
                   RE.STATUS_LAUNCH_FAILED, RE.STATUS_DIALOG_FAILED,
                   RE.STATUS_TIMEOUT, RE.STATUS_NOT_RUN}
        for m in self.manifest["modules"]:
            self.assertIn(m["status"], allowed)

    def test_E2_success_requires_output_files(self):
        for m in self.manifest["modules"]:
            if m["status"] == RE.STATUS_SUCCESS:
                self.assertTrue(m["output_files"],
                                "%s: 출력 파일 없이 성공으로 표시됐다" % m["module"])

    def test_E3_success_criterion_recorded(self):
        text = self.manifest["success_criterion"]
        self.assertIn("종료 코드", text)
        self.assertIn("파싱", text)

    def test_E4_smoke_pass_criterion_rejects_install_only(self):
        self.assertIn("설치", self.smoke["pass_criterion"])
        self.assertIn("통과가 아니다", self.smoke["pass_criterion"])

    def test_E5_smoke_all_required_checks_passed(self):
        self.assertTrue(self.smoke["all_passed"])
        self.assertEqual(self.smoke["passed"], self.smoke["total"])

    def test_E6_window_title_recorded_as_version_basis(self):
        for m in self.manifest["modules"]:
            if m["status"] == RE.STATUS_SUCCESS:
                self.assertTrue(m["window_title"],
                                "%s: 실제 창 제목(버전 근거)이 없다" % m["module"])

    def test_E7_no_fabricated_cli(self):
        """존재하지 않는 CLI 를 쓴 것처럼 기록하지 않았는지."""
        for m in self.manifest["modules"]:
            self.assertIn("메뉴", m["invocation"])

    def test_E8_batch_options_verified_not_assumed(self):
        mp = next(m for m in self.manifest["modules"] if m["module"] == "MPBPWIN")
        self.assertTrue(mp["batch_options"], "배치 옵션 상태를 확인하지 않았다")
        for label, state in mp["batch_options"].items():
            self.assertIsInstance(state, bool)


class TestF_EstimatedVsExperimental(unittest.TestCase):
    """예측값과 실험값이 끝까지 분리됐는지."""

    @classmethod
    def setUpClass(cls):
        cls.parsed = load(RESULTS, "parsed", "phase8_properties.json")
        cls.registry = {r["molecule_id"]: r for r in
                        load(RESULTS, "property_registry.json")["molecules"]}
        cls.evidence = load(RESULTS, "report_evidence.json")
        cls.comparison = load(RESULTS, "property_comparison.json")
        cls.summary = load(RESULTS, "phase8_summary.json")
        cls.ext = load(RESULTS, "experimental_reference.json")

    def test_F1_separate_fields(self):
        for mid, mol in self.parsed["molecules"].items():
            for mod, block in mol["modules"].items():
                self.assertIn("estimated", block)
                self.assertIn("experimental_database", block)

    def test_F2_registry_keeps_them_apart(self):
        for mid, r in self.registry.items():
            self.assertIn("bp_estimated_c", r)
            self.assertIn("exp_db_bp_c", r)
            if not r["exp_db_matched"]:
                self.assertIsNone(r["exp_db_bp_c"])
                self.assertIsNone(r["exp_db_mp_c"])

    def test_F3_evidence_types_distinct(self):
        types = {e["evidence_type"] for e in self.evidence["evidence"]}
        self.assertIn("estimated_physicochemical_property", types)
        self.assertIn("literature_or_database_experimental_property", types)

    def test_F4_every_evidence_names_actual_tool(self):
        for e in self.evidence["evidence"]:
            self.assertTrue(e["actual_tool"], e["evidence_id"])
            self.assertTrue(e["source_file"], e["evidence_id"])
            self.assertTrue(e["source_locator"], e["evidence_id"])

    def test_F5_estimated_evidence_says_not_measured(self):
        for e in self.evidence["evidence"]:
            if e["evidence_type"] != "estimated_physicochemical_property":
                continue
            joined = " ".join(e["interpretation_limits"])
            self.assertIn("실험 측정값이 아니다", joined, e["evidence_id"])

    def test_F6_no_rdkit_value_labelled_as_episuite(self):
        """RDKit 등 다른 도구 값을 EPI Suite 결과로 표시하지 않았는지."""
        for e in self.evidence["evidence"]:
            tool = (e["actual_tool"] or "")
            if "EPI Suite" in tool:
                self.assertNotIn("RDKit", tool)
            self.assertNotIn("MolLogP", tool)

    def test_F7_comparison_records_source_type(self):
        for c in self.comparison["comparisons"]:
            self.assertTrue(c.get("experimental_source"))
            self.assertTrue(c.get("experimental_source_type"))
            self.assertTrue(c.get("estimated_tool"))

    def test_F8_predicted_external_values_excluded(self):
        """외부 자료 중 예측값은 검증 근거에서 빠져야 한다."""
        for e in self.ext["entries"]:
            vals = e.get("values") or []
            kinds = {v.get("measurement") for v in vals}
            if kinds and kinds <= {"predicted", "calculated"}:
                self.assertEqual(e["validation_status"], "not_available", e["property"])
                self.assertTrue(e.get("exclusion_reason"))

    def test_F9_external_predicted_bp_not_used_as_validation(self):
        used = {(c["molecule_id"], c["property"]) for c in self.comparison["comparisons"]
                if c.get("experimental_source_type") == "상업 카탈로그"}
        self.assertNotIn(("M03", "boiling_point"), used,
                         "예측 끓는점을 실험 검증값으로 썼다")

    def test_F10_summary_does_not_merge_counts(self):
        ec = self.summary["experimental_comparison"]
        self.assertIn("episuite_internal_database_matches", ec)
        self.assertIn("external_public_data", ec)

    def test_F11_no_ranking_added_to_previous_phases(self):
        note = self.summary["preserved"]["ranking_note"]
        self.assertIn("새 점수로 더하지 않았다", note)

    def test_F12_interpretation_limits_present(self):
        limits = " ".join(self.summary["interpretation_limits"])
        for must in ("log D", "정상 끓는점", "염"):
            self.assertIn(must, limits, "해석 한계에 %s 설명이 없다" % must)


class TestG_Figures(unittest.TestCase):
    """그림이 실제 계산값만 쓰는지."""

    @classmethod
    def setUpClass(cls):
        cls.fig = load(RESULTS, "figures", "figure_manifest.json")

    def test_G1_files_exist(self):
        for g in self.fig["generated"]:
            for f in g["files"]:
                self.assertTrue(os.path.isfile(os.path.join(RESULTS, "figures", f)),
                                "그림 파일이 없다: %s" % f)

    def test_G2_png_and_svg(self):
        for g in self.fig["generated"]:
            exts = {f.rsplit(".", 1)[1] for f in g["files"]}
            self.assertEqual(exts, {"png", "svg"}, g["figure_id"])

    def test_G3_actual_tool_and_source_named(self):
        for g in self.fig["generated"]:
            self.assertTrue(g["actual_tool"])
            self.assertTrue(g["data_source"])
            self.assertTrue(g["interpretation_limits"])

    def test_G4_no_fabricated_figure_policy(self):
        self.assertIn("실제 계산값이 없는 항목은 그리지 않는다", self.fig["policy"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
