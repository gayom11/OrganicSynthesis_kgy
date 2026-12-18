"""Phase 9 — Discovery Studio Visualizer 분석 검증 테스트.

§40 의 Phase 9 항목을 따른다.
  A. 구조 파일 연결 정보
  B. 원자 매핑
  C. 좌표와 결합 보존
  D. 실제 도구 표기
  E. 사용자 조작 항목 처리
  F. 표면과 접근성 분류
"""

import csv
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SV = os.path.join(ROOT, "results", "vortioxetine_full", "structure_visualization")
QC = os.path.join(ROOT, "results", "vortioxetine_full", "quantum_chemistry")
sys.path.insert(0, os.path.join(ROOT, "skill", "synthesis-report", "scripts"))

import analyze_ds_structures as ADS  # noqa: E402


def load(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return json.load(fh)


def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


class TestA_Connectivity(unittest.TestCase):
    """Discovery Studio 가 읽은 연결 정보가 원본과 같은지."""

    @classmethod
    def setUpClass(cls):
        cls.raw = load(SV, "analysis", "ds_raw_output.json")
        cls.manifest = load(SV, "run_manifest.json")
        cls.val = load(SV, "structure_validation.json")

    def test_A1_all_molecules_opened(self):
        for mid, m in self.raw["molecules"].items():
            self.assertEqual(m["status"], "opened", "%s 를 열지 못했다" % mid)

    def test_A2_connectivity_matches_source(self):
        for m in self.val["molecules"]:
            c = m["checks"]["connectivity"]
            self.assertTrue(c["match"], "%s: 연결이 원본과 다르다" % m["molecule_id"])
            self.assertEqual(c["only_in_dsv"], [])
            self.assertEqual(c["only_in_source"], [])

    def test_A3_bond_count_matches(self):
        for m in self.val["molecules"]:
            c = m["checks"]["bond_count"]
            self.assertEqual(c["dsv"], c["source"], m["molecule_id"])

    def test_A4_no_bond_to_nonexistent_atom(self):
        for mid, m in self.raw["molecules"].items():
            n = m["atom_count"]
            for b in m["bonds"]:
                for k in ("atom1_id", "atom2_id"):
                    self.assertGreaterEqual(b[k], 1, mid)
                    self.assertLessEqual(b[k], n, mid)

    def test_A5_bond_lengths_physically_sane(self):
        """결합 길이가 화학적으로 말이 되는 범위인지."""
        for mid, m in self.raw["molecules"].items():
            for b in m["bonds"]:
                self.assertGreater(b["length_a"], 0.8,
                                   "%s: 결합 길이가 너무 짧다" % mid)
                self.assertLess(b["length_a"], 2.6,
                                "%s: 결합 길이가 너무 길다" % mid)

    def test_A6_xyz_not_used_for_connectivity(self):
        """XYZ 가 아니라 SDF 를 썼는지. XYZ 는 결합 차수를 담지 못한다."""
        for t in self.manifest["targets"]:
            self.assertTrue(t["source_file"].lower().endswith(".sdf"),
                            "%s: SDF 가 아닌 파일을 썼다" % t["molecule_id"])

    def test_A7_structures_preserved_in_results(self):
        for t in self.manifest["targets"]:
            p = os.path.join(SV, "structures", t["molecule_id"] + ".sdf")
            self.assertTrue(os.path.isfile(p), "구조 파일이 보존되지 않았다: %s" % p)


class TestB_AtomMapping(unittest.TestCase):
    """반응 자리 원자 번호가 Phase 7 과 어긋나지 않는지."""

    @classmethod
    def setUpClass(cls):
        cls.acc = rows(os.path.join(SV, "reaction_site_accessibility.csv"))
        cls.val = load(SV, "structure_validation.json")
        cls.p7_sites = load(QC, "analysis", "reaction_site_summary.json")

    def test_B1_atom_id_equals_file_order(self):
        for m in self.val["molecules"]:
            self.assertTrue(m["checks"]["atom_id_equals_file_order"]["match"],
                            "%s: 원자 Id 가 파일 순번과 다르다" % m["molecule_id"])

    def test_B2_element_matches_phase7(self):
        for r in self.acc:
            if r.get("status") != "measured":
                continue
            self.assertEqual(r["element_match"], "True",
                             "%s %s 원자 %s: 원소가 Phase 7 과 다르다"
                             % (r["reaction_id"], r["molecule_id"], r["atom_order"]))

    def test_B3_reactions_are_phase7_reactions(self):
        known = set(self.p7_sites["reactions"])
        for r in self.acc:
            self.assertIn(r["reaction_id"], known)

    def test_B4_ambiguous_mapping_preserved(self):
        """Phase 7 이 모호하다고 표시한 매핑을 확정으로 바꾸지 않았는지."""
        for r in self.acc:
            self.assertIn(r["ambiguous_mapping_phase7"], ("True", "False"),
                          "모호 표시가 사라졌다")

    def test_B5_conformer_recorded(self):
        for r in self.acc:
            if r.get("status") != "measured":
                continue
            self.assertTrue(r["conformer_id_phase7"],
                            "어떤 입체구조에서 나온 값인지 기록이 없다")

    def test_B6_site_atom_in_range(self):
        raw = load(SV, "analysis", "ds_raw_output.json")
        for r in self.acc:
            n = raw["molecules"][r["molecule_id"]]["atom_count"]
            self.assertGreaterEqual(int(r["atom_order"]), 1)
            self.assertLessEqual(int(r["atom_order"]), n)


class TestC_CoordinatesPreserved(unittest.TestCase):
    """MOPAC 구조를 그대로 썼는지."""

    @classmethod
    def setUpClass(cls):
        cls.val = load(SV, "structure_validation.json")
        cls.manifest = load(SV, "run_manifest.json")
        cls.summary = load(SV, "phase9_summary.json")

    def test_C1_coordinates_within_tolerance(self):
        for m in self.val["molecules"]:
            c = m["checks"]["coordinates"]
            self.assertTrue(c["match"],
                            "%s: 좌표가 원본과 다르다 (최대 %.3e Å)"
                            % (m["molecule_id"], c["max_abs_difference_a"]))

    def test_C2_no_reoptimization(self):
        self.assertTrue(self.summary["structure_validation"]["coordinates_identical"],
                        "Discovery Studio 가 구조를 다시 최적화했을 수 있다")

    def test_C3_structure_source_is_phase7(self):
        self.assertIn("MOPAC", self.summary["scope"]["structure_source"])
        self.assertIn("재계산하지 않았다", self.summary["scope"]["structure_source"])

    def test_C4_bond_orders_preserved(self):
        for m in self.val["molecules"]:
            c = m["checks"]["bond_orders_nonaromatic"]
            self.assertTrue(c["match"], "%s: %s" % (m["molecule_id"], c["mismatches"]))

    def test_C5_aromaticity_claim_is_honest(self):
        """방향족을 인식했다고 잘못 쓰지 않았는지."""
        for m in self.val["molecules"]:
            a = m["checks"]["aromaticity"]
            self.assertTrue(a["kekule_preserved"], m["molecule_id"])
            if a["dsv_aromatic_bond_count"] == 0:
                self.assertIn("다시 인식하지 않고", a["finding"])

    def test_C6_element_order_preserved(self):
        for m in self.val["molecules"]:
            self.assertTrue(m["checks"]["element_order"]["match"], m["molecule_id"])

    def test_C7_all_required_checks_pass(self):
        self.assertTrue(self.val["all_passed"])
        self.assertEqual(self.val["passed_count"], self.val["total_count"])


class TestD_ToolProvenance(unittest.TestCase):
    """어떤 값이 어느 도구에서 나왔는지 구분됐는지."""

    @classmethod
    def setUpClass(cls):
        cls.acc = load(SV, "analysis", "accessibility.json")
        cls.ev = load(SV, "report_evidence.json")
        cls.figs = load(SV, "figures", "figure_manifest.json")
        cls.vis = load(SV, "visualization_manifest.json")

    def test_D1_provenance_recorded(self):
        p = self.acc["value_provenance"]
        for key in ("discovery_studio_computed", "derived_by_arithmetic",
                    "from_phase7_mopac"):
            self.assertTrue(p[key], "%s 분류가 비어 있다" % key)

    def test_D2_derived_values_marked(self):
        self.assertIn("출력한 항목이 아니다", self.acc["derived_note"])

    def test_D3_shell_counts_are_derived_not_dsv(self):
        derived = " ".join(self.acc["value_provenance"]["derived_by_arithmetic"])
        self.assertIn("heavy_atoms_within", derived)
        dsv = " ".join(self.acc["value_provenance"]["discovery_studio_computed"])
        self.assertNotIn("heavy_atoms_within", dsv)

    def test_D4_every_evidence_names_actual_tool(self):
        for e in self.ev["evidence"]:
            self.assertTrue(e["actual_tool"], e["evidence_id"])
            self.assertTrue(e["source_file"], e["evidence_id"])
            self.assertTrue(e["source_locator"], e["evidence_id"])
            self.assertTrue(e["interpretation_limits"], e["evidence_id"])

    def test_D5_rdkit_figure_not_labelled_as_dsv(self):
        for g in self.figs["generated"]:
            if "RDKit" in g["actual_tool"] and "Discovery Studio" not in g["actual_tool"]:
                joined = " ".join(g["interpretation_limits"])
                self.assertIn("Discovery Studio 결과가 아니다", joined,
                              "%s: RDKit 그림임을 밝히지 않았다" % g["figure_id"])

    def test_D6_substitutes_declared(self):
        for sub in self.vis["substitutes"]:
            self.assertTrue(sub["actual_tool"])
            self.assertNotIn("Discovery Studio", sub["actual_tool"])

    def test_D7_evidence_types_are_phase9_types(self):
        allowed = {"structural_visualization", "qualitative_interpretation"}
        for e in self.ev["evidence"]:
            self.assertIn(e["evidence_type"], allowed, e["evidence_id"])

    def test_D8_no_yield_claim_in_evidence(self):
        for e in self.ev["evidence"]:
            text = "%s %s" % (e["value"], " ".join(e["interpretation_limits"]))
            self.assertNotIn("수율이 높", text.replace("수율이 높다는 근거가 되지 않는다", ""))


class TestE_UserActionHandling(unittest.TestCase):
    """못 한 일을 한 것처럼 쓰지 않았는지."""

    @classmethod
    def setUpClass(cls):
        cls.handoff = load(SV, "handoff_manifest.json")
        cls.vis = load(SV, "visualization_manifest.json")
        cls.summary = load(SV, "phase9_summary.json")
        cls.sw = load(SV, "software_manifest.json")
        cls.figs = load(SV, "figures", "figure_manifest.json")

    def test_E1_사용자_조작_항목의_상태가_실제와_맞는지(self):
        """보류면 보류로, 끝났으면 끝났다고. 원본을 보고 판단한다.

        상태를 시험 코드에 박아 두면, 나중에 항목이 끝났을 때
        맞는 기록을 틀렸다고 잡는다.
        """
        imgs = (self.vis.get("user_captured_images") or {}).get("items") or []
        if imgs:
            self.assertFalse(self.summary["user_action_required"],
                             "이미지를 얻었는데 아직 조작이 필요하다고 적혔다")
            self.assertEqual(self.vis.get("requires_user_action"), [])
        else:
            self.assertEqual(self.handoff["status"], "pending_user_action")
            self.assertTrue(self.summary["user_action_required"])

    def test_E2_pending_visualization_not_claimed_done(self):
        for v in self.vis["requires_user_action"]:
            self.assertEqual(v["status"], "보류")
            self.assertTrue(v["reason"])
            self.assertTrue(v["handoff"])

    def test_E3_completed_items_have_evidence_files(self):
        for v in self.vis["performed_by_agent"]:
            self.assertEqual(v["status"], "완료")
            p = os.path.join(SV, v["evidence"].replace("/", os.sep))
            self.assertTrue(os.path.isfile(p), "근거 파일이 없다: %s" % p)

    def test_E4_save_image_capability_recorded_as_false(self):
        self.assertFalse(self.sw["verified_capabilities"]["save_image_headless"])

    def test_E5_handoff_has_concrete_steps(self):
        self.assertTrue(self.handoff["user_steps"])
        self.assertTrue(self.handoff["command"])
        self.assertTrue(self.handoff["manual_alternative"])

    def test_E6_handoff_files_exist(self):
        pf = self.handoff["prepared_files"]
        for key in ("render_script", "job_file"):
            self.assertTrue(os.path.isfile(pf[key]),
                            "준비했다고 한 파일이 없다: %s" % pf[key])

    def test_E7_handoff_doc_exists(self):
        self.assertTrue(os.path.isfile(
            os.path.join(ROOT, "docs", "phase9_manual_handoff.md")))

    def test_E8_not_generated_figure_has_reason(self):
        for g in self.figs["not_generated"]:
            self.assertTrue(g["reason"])
            self.assertTrue(g["handoff"])

    def test_E9_판정이_이미지_확보_여부와_맞는지(self):
        """못 얻었으면 GO 로 쓰지 않고, 얻었으면 어떻게 얻었는지 남긴다."""
        imgs = (self.vis.get("user_captured_images") or {}).get("items") or []
        if not imgs:
            self.assertEqual(self.summary["verdict"], "CONDITIONAL GO")
            return
        self.assertEqual(self.summary["verdict"], "GO")
        # 판정을 올렸으면 왜 올렸는지 이력이 있어야 한다.
        hist = self.summary.get("verdict_history") or []
        self.assertTrue(hist, "판정을 바꿨는데 이력이 없다")
        self.assertTrue(any(h.get("verdict") == "CONDITIONAL GO" for h in hist))
        # SaveImage 가 실패했다면 그 사실이 남아 있어야 한다.
        out = self.summary.get("save_image_outcome") or {}
        self.assertTrue(out, "SaveImage 결과 기록이 없다")
        self.assertEqual(out.get("result"), "실패")
        self.assertIn("밝히지 못했다", out.get("root_cause", ""),
                      "모르는 원인을 아는 것처럼 적었다")

    def test_E10_registration_recorded_as_user_done(self):
        self.assertTrue(self.sw["registration_required_to_download"])
        self.assertIn("사용자가 직접", self.sw["registration_note"])


class TestF_SurfaceAndAccessibility(unittest.TestCase):
    """표면 종류와 접근성 값의 성격이 올바르게 분류됐는지."""

    @classmethod
    def setUpClass(cls):
        cls.raw = load(SV, "analysis", "ds_raw_output.json")
        cls.acc = load(SV, "analysis", "accessibility.json")
        cls.vis = load(SV, "visualization_manifest.json")
        cls.rows = rows(os.path.join(SV, "reaction_site_accessibility.csv"))

    def test_F1_surface_name_from_program(self):
        for mid, m in self.raw["molecules"].items():
            s = m.get("surface") or {}
            if s.get("created"):
                self.assertTrue(s["name_from_dsv"], mid)
                self.assertIn("용매 접근 가능 표면", s["note"])

    def test_F2_surface_not_called_sas(self):
        for v in self.vis["performed_by_agent"]:
            if "surface_name_from_dsv" in v:
                self.assertIn("바꿔 부르지 않는다", v["caution"])

    def test_F3_surface_not_called_electrostatic(self):
        ev = load(SV, "report_evidence.json")
        found = False
        for e in ev["evidence"]:
            joined = " ".join(e["interpretation_limits"])
            if "정전기 퍼텐셜" in joined:
                found = True
                self.assertIn("부르지 않는다", joined)
        self.assertTrue(found, "정전기 퍼텐셜 표면에 대한 주의가 없다")

    def test_F4_surface_area_is_molecule_level(self):
        """분자 전체 표면적을 반응 자리 노출 면적으로 쓰지 않았는지."""
        for r in self.rows:
            if r.get("status") != "measured":
                continue
            self.assertTrue(r["molecule_surface_area_dsv_a2"])
        figs = load(SV, "figures", "figure_manifest.json")
        g = next(x for x in figs["generated"] if x["figure_id"] == "P9-F1")
        joined = " ".join(g["interpretation_limits"])
        self.assertIn("반응 자리만의 노출 면적이 아니다", joined)

    def test_F5_quantitative_values_come_from_dsv(self):
        dsv = self.acc["value_provenance"]["discovery_studio_computed"]
        self.assertIn("nearest_nonbonded_heavy_a", dsv)
        self.assertIn("molecule_surface_area_dsv_a2", dsv)

    def test_F6_interpretation_limits_cover_prohibitions(self):
        joined = " ".join(self.acc["interpretation_limits"])
        for must in ("표면 노출", "수율", "활성화 에너지", "촉매", "입체구조"):
            self.assertIn(must, joined, "해석 한계에 %s 설명이 없다" % must)

    def test_F7_distances_are_positive_and_sane(self):
        for r in self.rows:
            if r.get("status") != "measured":
                continue
            d = float(r["nearest_nonbonded_heavy_a"])
            self.assertGreater(d, 1.0)
            self.assertLess(d, 12.0)

    def test_F8_shell_counts_monotonic(self):
        """반경이 커지면 개수가 줄지 않아야 한다."""
        for r in self.rows:
            if r.get("status") != "measured":
                continue
            a = int(r["nonbonded_heavy_within_3.0a"])
            b = int(r["nonbonded_heavy_within_4.0a"])
            c = int(r["nonbonded_heavy_within_5.0a"])
            self.assertLessEqual(a, b, r["molecule_id"])
            self.assertLessEqual(b, c, r["molecule_id"])

    def test_F9_sdf_reader_matches_dsv(self):
        """검증에 쓴 SDF 파서가 Discovery Studio 와 같은 원자 수를 읽는지."""
        manifest = load(SV, "run_manifest.json")
        for t in manifest["targets"]:
            atoms, bonds = ADS.read_sdf(t["source_file"])
            dsv = self.raw["molecules"][t["molecule_id"]]
            self.assertEqual(len(atoms), dsv["atom_count"], t["molecule_id"])
            self.assertEqual(len(bonds), dsv["bond_count"], t["molecule_id"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
