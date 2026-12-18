# -*- coding: utf-8 -*-
"""Phase 2 경로 분석 자동 테스트 (A~J).

표준 라이브러리 unittest 만 쓴다. 실행:

  python tests/route_analysis/test_route_analysis.py
  python tests/route_analysis/test_route_analysis.py --verbose

테스트가 무엇을 확인하는지가 중요하다. 모든 테스트는 '통과하도록 맞춘 것'이
아니라 '틀렸을 때 실제로 실패하는지'를 같이 확인한다. 즉 일부러 틀린 입력을
넣어 코드가 그것을 잡아내는지 본다.
"""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SCRIPTS = os.path.join(ROOT, "skill", "synthesis-report", "scripts")
sys.path.insert(0, SCRIPTS)

import routelib as R  # noqa: E402

VORT = os.path.join(ROOT, "results", "vortioxetine")
VOUT = os.path.join(VORT, "route_analysis")
ACET_OUT = os.path.join(ROOT, "results", "acetaminophen", "route_analysis")

VORTIOXETINE = "c1ccc(Sc2ccccc2N2CCNCC2)c(C)c1C"  # 자리표시자, setUpClass 에서 교체


def _json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _have(path):
    return os.path.exists(path)


skip_no_results = unittest.skipUnless(
    _have(os.path.join(VOUT, "unique_routes.json")),
    "분석 결과가 없다. 먼저 analyze_routes.py 를 실행한다.")


# ===========================================================================
# A. 구조 서명 — 표기 차이에는 둔감하고 구조 차이에는 민감한가
# ===========================================================================
class TestA_Signature(unittest.TestCase):
    """서명이 '표기'가 아니라 '구조'를 본다는 것을 보인다."""

    @classmethod
    def setUpClass(cls):
        cls.reg = R.MoleculeRegistry()

    def _sig(self, tree):
        return R.route_signature(tree, self.reg)

    def _tree(self, target, children):
        return {"type": "mol", "smiles": target, "children": children}

    def _rxn(self, mols):
        return [{"type": "reaction", "smiles": "",
                 "children": [{"type": "mol", "smiles": m, "children": []}
                              for m in mols]}]

    def test_reactant_order_does_not_matter(self):
        """반응물 배열 순서만 다르면 같은 서명이어야 한다."""
        a = self._tree("CCO", self._rxn(["CC=O", "[H][H]"]))
        b = self._tree("CCO", self._rxn(["[H][H]", "CC=O"]))
        self.assertEqual(self._sig(a), self._sig(b))

    def test_non_canonical_smiles_does_not_matter(self):
        """같은 분자를 다르게 적어도 같은 서명이어야 한다."""
        a = self._tree("c1ccccc1O", self._rxn(["c1ccccc1Br"]))
        b = self._tree("Oc1ccccc1", self._rxn(["Brc1ccccc1"]))
        self.assertEqual(self._sig(a), self._sig(b))

    def test_different_intermediate_changes_signature(self):
        """중간체가 다르면 서명이 달라야 한다."""
        a = self._tree("CCO", self._rxn(["CC=O"]))
        b = self._tree("CCO", self._rxn(["CCBr"]))
        self.assertNotEqual(self._sig(a), self._sig(b))

    def test_stereoisomers_are_not_merged(self):
        """입체이성질체를 같은 구조로 합치면 안 된다 (금지 사항 4)."""
        a = self._tree("C[C@H](N)C(=O)O", self._rxn(["CC(=O)C(=O)O"]))
        b = self._tree("C[C@@H](N)C(=O)O", self._rxn(["CC(=O)C(=O)O"]))
        self.assertNotEqual(self._sig(a), self._sig(b))

    def test_salt_and_free_base_are_not_merged(self):
        """염과 유리염기를 같은 구조로 합치면 안 된다."""
        a = self._tree("CCN", self._rxn(["CCBr"]))
        b = self._tree("CCN.Cl", self._rxn(["CCBr"]))
        self.assertNotEqual(self._sig(a), self._sig(b))

    def test_positional_isomers_are_not_merged(self):
        """위치이성질체를 문자열 유사성으로 합치면 안 된다 (금지 사항 5)."""
        a = self._tree("Cc1ccccc1O", self._rxn(["Cc1ccccc1"]))
        b = self._tree("Cc1ccc(O)cc1", self._rxn(["Cc1ccccc1"]))
        self.assertNotEqual(self._sig(a), self._sig(b))

    def test_depth_matters(self):
        """같은 출발물질이라도 단계 수가 다르면 다른 경로다."""
        one = self._tree("CCO", self._rxn(["CCBr"]))
        two = self._tree("CCO", [{"type": "reaction", "smiles": "", "children": [
            self._tree("CCBr", self._rxn(["CC"]))]}])
        self.assertNotEqual(self._sig(one), self._sig(two))


# ===========================================================================
# B. 원자 매핑 결합 변화 — 형성/절단 결합과 이탈기를 바르게 읽는가
# ===========================================================================
class TestB_BondChanges(unittest.TestCase):

    def test_cs_bond_formation_with_iodide_leaving_group(self):
        rxn = ("[cH:1]1[cH:2][cH:3][c:4]([S:5][c:6]2[cH:7][cH:8][cH:9][cH:10]"
               "[c:11]2[Br:12])[cH:13][cH:14]1>>"
               "[cH:1]1[cH:2][cH:3][c:4]([SH:5])[cH:13][cH:14]1."
               "[I][c:6]1[cH:7][cH:8][cH:9][cH:10][c:11]1[Br:12]")
        ch = R.bond_changes_from_mapped_reaction(rxn)
        self.assertEqual(ch["atom_mapping_status"], "available")
        self.assertTrue(any("C-S" in str(b) for b in ch["formed_bonds"]),
                        "C-S 결합 형성을 찾지 못했다: %s" % ch["formed_bonds"])
        lg = R.leaving_groups_from_mapped_reaction(rxn)
        self.assertEqual(lg["leaving_group_signature"], "I")
        self.assertIn("I", [g["element"] for g in lg["leaving_groups"]])

    def test_symmetric_reaction_has_no_bond_change(self):
        """양쪽이 같으면 결합 변화가 없어야 한다 (거짓 양성 방지)."""
        rxn = "[CH3:1][OH:2]>>[CH3:1][OH:2]"
        ch = R.bond_changes_from_mapped_reaction(rxn)
        self.assertEqual(ch["formed_bonds"], [])
        self.assertEqual(ch["broken_bonds"], [])

    def test_unmapped_reaction_returns_unknown_not_a_guess(self):
        """매핑이 없으면 추측하지 않고 모른다고 해야 한다."""
        ch = R.bond_changes_from_mapped_reaction("CCO>>CC=O")
        self.assertEqual(ch["atom_mapping_status"], "unavailable")
        self.assertIsNone(ch["formed_bonds"])

    def test_malformed_input_does_not_crash(self):
        for bad in (None, "", "not a reaction", ">>", "A>>B"):
            ch = R.bond_changes_from_mapped_reaction(bad)
            self.assertIsInstance(ch, dict)
            self.assertIn("atom_mapping_status", ch)
            self.assertEqual(ch["atom_mapping_status"], "unavailable")


# ===========================================================================
# C. 보호기 탐지 — 목표 분자에 남는 작용기는 보호기가 아니다
# ===========================================================================
class TestC_ProtectingGroups(unittest.TestCase):

    def test_boc_introduction_detected(self):
        a = R.protecting_group_action(["Nc1ccccc1"],
                                      "CC(C)(C)OC(=O)Nc1ccccc1")
        self.assertEqual(a["action"], "protecting_group_introduced")
        self.assertIn("Boc (N-tert-butoxycarbonyl)", a["introduced"])

    def test_boc_removal_detected(self):
        a = R.protecting_group_action(["CC(C)(C)OC(=O)Nc1ccccc1"],
                                      "Nc1ccccc1")
        self.assertEqual(a["action"], "protecting_group_removed")

    def test_no_change_is_none(self):
        a = R.protecting_group_action(["CCO"], "CCBr")
        self.assertEqual(a["action"], "none")

    def test_group_present_in_target_is_not_a_protecting_group(self):
        """아세트아미노펜의 N-아세틸은 목표 구조의 일부이지 보호기가 아니다."""
        target = "CC(=O)Nc1ccc(O)cc1"
        a = R.protecting_group_action(["Nc1ccc(O)cc1", "CC(=O)OC(C)=O"],
                                      target, target)
        self.assertEqual(a["action"], "none")
        self.assertIn("N-acetyl (amide)", a["motifs_present_in_target"])

    def test_target_awareness_does_not_hide_real_protection(self):
        """목표 인식이 진짜 보호기를 가리면 안 된다."""
        target = "CC(=O)Nc1ccc(O)cc1"
        a = R.protecting_group_action(["Nc1ccc(O)cc1"],
                                      "CC(C)(C)OC(=O)Nc1ccc(O)cc1", target)
        self.assertEqual(a["action"], "protecting_group_introduced")

    def test_unparsable_is_unknown_not_none(self):
        a = R.protecting_group_action(["$$$"], "###")
        self.assertEqual(a["action"], "unknown")


# ===========================================================================
# D. 경로 검증 — 망가뜨린 경로를 실제로 잡아내는가
# ===========================================================================
@skip_no_results
class TestD_Validation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import validate_routes
        cls.mod = validate_routes
        cls.norm = _json(os.path.join(VOUT, "normalized_routes.json"))

    def _status(self, mutate):
        doc = copy.deepcopy(self.norm)
        mutate(doc)
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "normalized_routes.json"), "w",
                      encoding="utf-8") as fh:
                json.dump(doc, fh)
            # molecule_registry 는 검증에 쓰이므로 같이 복사한다
            import shutil
            shutil.copy(os.path.join(VOUT, "molecule_registry.json"), td)
            self.mod.main(["--input-dir", VORT, "--output-dir", td])
            res = _json(os.path.join(td, "route_validation.json"))
        return res["routes"][0]["validation_status"], res["routes"][0]

    def test_unmodified_route_is_valid(self):
        status, _ = self._status(lambda d: None)
        self.assertEqual(status, "valid")

    def test_target_mismatch_is_invalid(self):
        def m(d):
            d["routes"][0]["target_canonical_smiles"] = "CCO"
        status, r = self._status(m)
        self.assertEqual(status, "invalid")

    def test_unparsable_smiles_is_invalid(self):
        def m(d):
            d["routes"][0]["reactions"][0]["canonical_reactants"][0] = "$$$"
        status, r = self._status(m)
        self.assertEqual(status, "invalid")
        self.assertIs(r["checks"]["all_structures_parsable"], False)

    def test_broken_step_linkage_is_invalid(self):
        def m(d):
            rt = next(r for r in d["routes"] if len(r["reactions"]) > 1)
            d["routes"] = [rt]
            rt["reactions"][0]["canonical_product"] = "CCCCCCCCO"
        status, _ = self._status(m)
        self.assertEqual(status, "invalid")

    def test_unknown_stock_is_not_called_out_of_stock(self):
        """재고 상태를 모르는 것과 재고에 없는 것은 다르다 (금지 사항 7)."""
        def m(d):
            d["routes"][0]["starting_materials"][0]["in_stock"] = None
        status, r = self._status(m)
        self.assertEqual(status, "valid_with_warnings")
        self.assertIsNone(r["checks"]["solved_flag_consistent"])

    def test_genuinely_out_of_stock_is_flagged(self):
        def m(d):
            d["routes"][0]["starting_materials"][0]["in_stock"] = False
        status, r = self._status(m)
        self.assertEqual(status, "invalid")
        self.assertIs(r["checks"]["solved_flag_consistent"], False)


# ===========================================================================
# E. 집계 항등식과 내부 일관성 — 실제 산출물에 대해
# ===========================================================================
@skip_no_results
class TestE_Consistency(unittest.TestCase):

    def test_vortioxetine_all_consistency_checks_pass(self):
        import verify_phase2
        checks = verify_phase2.consistency_checks(VOUT)
        failed = [c for c in checks if not c["passed"]]
        self.assertEqual(failed, [], "실패한 일관성 검사: %s"
                         % [c["check"] for c in failed])
        self.assertGreaterEqual(len(checks), 20)

    def test_count_identity(self):
        d = _json(os.path.join(VOUT, "deduplication_summary.json"))
        self.assertEqual(
            d["original_route_count"],
            d["unique_route_count"] + d["exact_duplicate_count"]
            + d["excluded_by_validation_count"])
        self.assertTrue(d["count_identity_holds"])

    def test_route_count_matches_actual_source_file(self):
        """경로 수를 '확인 없이 주장'하지 않는다 (금지 사항 1)."""
        raw = _json(os.path.join(VORT, "raw", "aizynth_routes_all.json"))
        norm = _json(os.path.join(VOUT, "normalized_routes.json"))
        self.assertEqual(len(raw["routes"]), norm["route_count"])

    def test_no_fabricated_routes(self):
        """없는 경로를 만들어 수를 맞추지 않는다 (금지 사항 2)."""
        raw = _json(os.path.join(VORT, "raw", "aizynth_routes_all.json"))
        uniq = _json(os.path.join(VOUT, "unique_routes.json"))
        self.assertLessEqual(len(uniq["routes"]), len(raw["routes"]))
        ranks = set()
        for rt in uniq["routes"]:
            self.assertIsNotNone(rt.get("original_rank"))
            self.assertIsNotNone(rt.get("original_route_id"))
            self.assertLessEqual(rt["original_rank"], len(raw["routes"]))
            ranks.add(rt["original_rank"])
        # 같은 원본을 두 번 세어 수를 부풀리지 않았는지 본다
        self.assertEqual(len(ranks), len(uniq["routes"]))


# ===========================================================================
# F. 수율 — 예측값을 만들어 내지 않는가
# ===========================================================================
@skip_no_results
class TestF_YieldDiscipline(unittest.TestCase):

    def test_no_predicted_yield_is_produced(self):
        """수율 예측값을 생성하거나 추측하지 않는다 (금지 사항 8)."""
        y = _json(os.path.join(VOUT, "yield_model_candidate_reactions.json"))
        for r in y["reactions"]:
            self.assertIsNone(r.get("predicted_yield"))

    def test_out_of_domain_reactions_are_not_candidates(self):
        """적용 기준을 느슨하게 바꾸지 않는다 (금지 사항 9)."""
        y = _json(os.path.join(VOUT, "yield_model_candidate_reactions.json"))
        ids = set(y["candidate_reaction_ids"])
        checked = 0
        for r in y["reactions"]:
            if r["yield_bert_status"] == "likely_out_of_domain":
                self.assertNotIn(r["reaction_id"], ids,
                                 "적용 범위 밖인데 후보에 넣었다: %s"
                                 % r["reaction_id"])
                # 범위 밖 판정에는 반드시 이유가 적혀 있어야 한다
                self.assertTrue(r["limitation_reasons"],
                                "판정 이유가 없다: %s" % r["reaction_id"])
                checked += 1
        self.assertGreater(checked, 0, "범위 밖 반응이 하나도 없어 검사가 비었다")

    def test_summary_states_no_yield_produced(self):
        s = _json(os.path.join(VOUT, "phase2_summary.json"))
        self.assertIs(s["yield_domain_screening"]["predicted_yields_produced"],
                      False)


# ===========================================================================
# G. 평가·민감도 — 가중치를 조작하지 않았는가, 점수를 확률로 쓰지 않는가
# ===========================================================================
@skip_no_results
class TestG_Scoring(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.sb = _json(os.path.join(VOUT, "scoring_breakdown.json"))
        cls.sens = _json(os.path.join(VOUT, "sensitivity_summary.json"))

    def test_weights_sum_to_one(self):
        self.assertAlmostEqual(self.sb["weight_sum"], 1.0, places=9)

    def test_every_scenario_weight_sums_to_100(self):
        for name, sc in self.sens["scenarios"].items():
            self.assertEqual(sc["weight_sum"], 100, "시나리오 %s" % name)

    def test_weight_notice_is_present(self):
        """가중치가 검증된 최적값이 아님을 밝혀야 한다 (금지 사항 11·12)."""
        self.assertIn("연구자가 정의", self.sb["weight_notice"])

    def test_degenerate_metrics_are_excluded_not_silently_used(self):
        """모든 경로에서 값이 같은 지표는 순위에 쓰지 않는다."""
        ncm = self.sb["non_contributing_metrics"]
        self.assertGreater(len(ncm), 0)
        for m in ncm:
            self.assertIsInstance(m, str)
        # 기여하지 못하는 지표는 어느 경로에서도 점수 차이를 만들지 않아야 한다
        degen = set(ncm)
        for rid, blk in self.sb["routes"].items():
            for crit in blk["criteria"].values():
                for name in (crit.get("metrics") or {}):
                    if name in degen:
                        self.assertIn("normalized_excluded",
                                      str(crit["metrics"][name]) + "excluded",
                                      "제외 사유가 기록되지 않았다")
                        break

    def test_scores_are_bounded_0_1(self):
        import score_routes as S
        rows = S.read_csv_rows(os.path.join(VOUT, "route_scoring.csv"))
        for r in rows:
            v = float(r["total_score"])
            self.assertGreaterEqual(v, 0.0)
            self.assertLessEqual(v, 1.0)

    def test_monte_carlo_is_seeded_and_reproducible(self):
        """같은 씨앗이면 같은 결과가, 다른 씨앗이면 그럴듯한 결과가 나와야 한다."""
        import shutil
        import analyze_sensitivity as A

        def run(seed):
            td = tempfile.mkdtemp()
            for n in os.listdir(VOUT):
                src = os.path.join(VOUT, n)
                if os.path.isfile(src) and n.endswith((".csv", ".json")):
                    shutil.copy(src, td)
            A.main(["--input-dir", VORT, "--output-dir", td,
                    "--seed", str(seed), "--samples", "200"])
            out = _json(os.path.join(td, "sensitivity_summary.json"))
            shutil.rmtree(td, ignore_errors=True)
            return out["top1_frequency"]

        a, b = run(42), run(42)
        self.assertEqual(a, b, "같은 씨앗인데 Top-1 빈도가 다르다")
        c = run(7)
        self.assertIsInstance(c, dict)
        self.assertGreater(len(c), 0)

    def test_top1_frequency_is_labelled_as_not_a_probability(self):
        s = _json(os.path.join(VOUT, "phase2_summary.json"))
        self.assertIn("확률이 아니다",
                      s["sensitivity_analysis"]["note"])


# ===========================================================================
# H. 타당성 — 실험 근거 없이 'supported' 를 주지 않는가
# ===========================================================================
@skip_no_results
class TestH_Feasibility(unittest.TestCase):

    def test_no_reaction_is_marked_supported(self):
        """정성적 판단을 실험 결과로 표시하지 않는다 (금지 사항 12)."""
        rv = _json(os.path.join(VOUT, "chemical_review_notes.json"))
        self.assertNotIn("supported", rv["status_counts"])

    def test_no_fabricated_literature_or_doi(self):
        """확인되지 않은 문헌이나 DOI 를 만들지 않는다 (금지 사항 10)."""
        import re
        doi = re.compile(r"10\.\d{4,9}/\S+")
        for name in os.listdir(VOUT):
            if not name.endswith((".json", ".csv", ".md")):
                continue
            with open(os.path.join(VOUT, name), encoding="utf-8") as fh:
                hits = doi.findall(fh.read())
            self.assertEqual(hits, [], "%s 에 출처 미확인 DOI 가 있다: %s"
                             % (name, hits[:3]))

    def test_findings_have_severity_and_basis(self):
        import score_routes as S
        rows = S.read_csv_rows(os.path.join(VOUT, "reaction_feasibility.csv"))
        self.assertGreater(len(rows), 0)
        for r in rows:
            self.assertIn(r["feasibility_status"],
                          ("requires_review", "likely_problematic",
                           "insufficient_information"))
            self.assertTrue(r["status_reason"].strip(),
                            "상태만 있고 근거가 없다: %s" % r["reaction_id"])


# ===========================================================================
# I. 일반성 — 다른 분자에도 돌아가는가 (대상 특화 코드가 섞이지 않았는가)
# ===========================================================================
@unittest.skipUnless(_have(os.path.join(ACET_OUT, "unique_routes.json")),
                     "아세트아미노펜 분석 결과가 없다")
class TestI_Generality(unittest.TestCase):

    def test_pipeline_ran_on_a_different_molecule(self):
        run = _json(os.path.join(ACET_OUT, "route_analysis_run.json"))
        self.assertEqual(run["failed_count"], 0)
        self.assertGreaterEqual(run["success_count"], 15)

    def test_target_specific_module_not_applied_to_other_molecule(self):
        """보티옥세틴 전용 해석이 다른 분자에 잘못 붙으면 안 된다."""
        s = _json(os.path.join(ACET_OUT, "strategy_clusters.json"))
        self.assertIsNone(s["target_specific_module"])
        for c in s["clusters"]:
            self.assertEqual(c["strategy_name_source"], "generic_algorithm")

    def test_vortioxetine_module_is_applied_to_vortioxetine(self):
        if not _have(os.path.join(VOUT, "strategy_clusters.json")):
            self.skipTest("보티옥세틴 결과 없음")
        s = _json(os.path.join(VOUT, "strategy_clusters.json"))
        self.assertEqual(s["target_specific_module"], "strategy_vortioxetine")

    def test_consistency_checks_pass_on_other_molecule(self):
        import verify_phase2
        failed = [c for c in verify_phase2.consistency_checks(ACET_OUT)
                  if not c["passed"]]
        self.assertEqual(failed, [], "실패: %s" % [c["check"] for c in failed])

    def test_different_molecule_gives_different_chemistry(self):
        """같은 결과가 나오면 분석이 입력을 안 보고 있다는 뜻이다."""
        a = _json(os.path.join(ACET_OUT, "reaction_registry.json"))
        v = _json(os.path.join(VOUT, "reaction_registry.json"))
        self.assertNotEqual(a["unique_reaction_count"],
                            v["unique_reaction_count"])
        self.assertNotEqual(set(a["reaction_class_distribution"]),
                            set(v["reaction_class_distribution"]))


# ===========================================================================
# J. 회귀 — Phase 1 원본과 교수님 예제를 건드리지 않았는가
# ===========================================================================
class TestJ_Regression(unittest.TestCase):

    PHASE1_RAW = ["aizynth_routes_all.json", "aizynth_summary.json",
                  "route_reactions.json", "yieldbert_route_results.json"]

    def test_phase1_raw_files_still_exist(self):
        """Phase 1 원본을 수정하거나 삭제하지 않는다 (금지 사항 3)."""
        for name in self.PHASE1_RAW:
            p = os.path.join(VORT, "raw", name)
            self.assertTrue(os.path.exists(p), "%s 가 없다" % name)

    def test_phase1_raw_files_are_readable_json(self):
        for name in self.PHASE1_RAW:
            p = os.path.join(VORT, "raw", name)
            if os.path.exists(p):
                self.assertIsInstance(_json(p), (dict, list),
                                      "%s 를 JSON 으로 읽지 못했다" % name)

    def test_phase2_writes_only_into_route_analysis(self):
        """Phase 2 산출물이 raw/ 를 오염시키지 않았는지 본다."""
        raw_dir = os.path.join(VORT, "raw")
        if not os.path.isdir(raw_dir):
            self.skipTest("raw 폴더 없음")
        phase2_names = {"normalized_routes.json", "unique_routes.json",
                        "route_metrics.csv", "phase2_summary.json",
                        "route_scoring.csv", "selected_routes.json"}
        for name in os.listdir(raw_dir):
            self.assertNotIn(name, phase2_names,
                             "Phase 2 파일이 raw/ 에 들어갔다: %s" % name)

    def test_professor_example_untouched(self):
        """교수님 예제 폴더를 수정·삭제하지 않는다."""
        ex = os.path.join(ROOT, "ai_synthesis_final_project_example")
        if not os.path.isdir(ex):
            self.skipTest("예제 폴더 없음")
        n = sum(len(f) for _, _, f in os.walk(ex))
        self.assertEqual(n, 31, "예제 파일 수가 31개가 아니다 (%d개)" % n)

    def test_no_api_keys_in_analysis_outputs(self):
        """API 키·개인정보를 산출물에 넣지 않는다 (금지 사항 18)."""
        import re
        # 실제 비밀값이나 메일 주소를 이 파일에 적지 않는다. 형태로만 찾는다.
        secrets = re.compile(
            r"(AIza[0-9A-Za-z_\-]{30,}|sk-[A-Za-z0-9]{20,}|"
            r"up_[A-Za-z0-9]{20,}|"
            r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})")
        checked = 0
        for out in (VOUT, ACET_OUT):
            if not os.path.isdir(out):
                continue
            for name in os.listdir(out):
                if not name.endswith((".json", ".csv", ".md", ".yaml")):
                    continue
                with open(os.path.join(out, name), encoding="utf-8",
                          errors="replace") as fh:
                    hit = secrets.search(fh.read())
                checked += 1
                self.assertIsNone(hit, "%s 에 비밀값으로 보이는 문자열이 있다"
                                  % name)
        self.assertGreater(checked, 0)

    def test_phase2_scripts_contain_no_hardcoded_secrets(self):
        import re
        secrets = re.compile(r"(AIza[0-9A-Za-z_\-]{30,}|sk-[A-Za-z0-9]{20,}|"
                             r"up_[A-Za-z0-9]{20,})")
        for name in os.listdir(SCRIPTS):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(SCRIPTS, name), encoding="utf-8",
                      errors="replace") as fh:
                self.assertIsNone(secrets.search(fh.read()),
                                  "%s 에 비밀값이 하드코딩되어 있다" % name)


# ===========================================================================
# K. 경로 export 제한 보완 — 잘림 방지와 수치 구분
# ===========================================================================
FULL = os.path.join(ROOT, "results", "vortioxetine_full")
FULL_OUT = os.path.join(FULL, "route_analysis")


@unittest.skipUnless(_have(os.path.join(FULL, "raw", "aizynth_summary.json")),
                     "전체 export 재실행 결과가 없다")
class TestK_FullExport(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.aiz = _json(os.path.join(FULL, "raw", "aizynth_summary.json"))

    def test_export_was_not_truncated(self):
        """경로가 잘리지 않았는지 확인한다."""
        self.assertIs(self.aiz["export_truncated"], False)
        self.assertIsNone(self.aiz["export_limit"])

    def test_three_route_counts_are_recorded_separately(self):
        """뜻이 다른 세 수치를 따로 기록해야 한다."""
        for key in ("leaf_node_count", "solved_leaf_node_count",
                    "model_route_collection_count", "route_count_exported"):
            self.assertIn(key, self.aiz, "%s 가 기록되지 않았다" % key)
            self.assertIsInstance(self.aiz[key], int)
        # 말단 노드 수는 solved 말단 노드 수 이상이어야 한다
        self.assertGreaterEqual(self.aiz["leaf_node_count"],
                                self.aiz["solved_leaf_node_count"])
        # 저장한 경로 수는 모델이 모아 준 경로 수를 넘을 수 없다
        self.assertLessEqual(self.aiz["route_count_exported"],
                             self.aiz["model_route_collection_count"])
        self.assertIn("route_count_notice", self.aiz)

    def test_exported_count_matches_saved_trees(self):
        """기록된 수와 실제 저장된 트리 수가 같아야 한다."""
        raw = _json(os.path.join(FULL, "raw", "aizynth_routes_all.json"))
        self.assertEqual(len(raw["routes"]), self.aiz["route_count_exported"])

    def test_route_count_is_not_forced_to_a_target_number(self):
        """특정 숫자(362)에 맞추려고 경로를 늘리거나 줄이지 않았는지 본다."""
        raw = _json(os.path.join(FULL, "raw", "aizynth_routes_all.json"))
        self.assertEqual(len(raw["routes"]),
                         self.aiz["model_route_collection_count"])

    @unittest.skipUnless(_have(os.path.join(FULL_OUT, "unique_routes.json")),
                         "전체 경로 분석 결과가 없다")
    def test_full_analysis_is_consistent(self):
        import verify_phase2
        failed = [c for c in verify_phase2.consistency_checks(FULL_OUT)
                  if not c["passed"]]
        self.assertEqual(failed, [], "실패: %s" % [c["check"] for c in failed])

    @unittest.skipUnless(_have(os.path.join(FULL_OUT, "route_validation.json")),
                         "전체 경로 검증 결과가 없다")
    def test_target_check_is_not_silently_skipped(self):
        """목표 일치 검사가 조용히 생략되면 안 된다.

        Phase 1 요약 파일이 없는 폴더에서도 raw/ 에 기록된 목표 분자를 찾아
        검사해야 한다. 이 검사는 가장 중요한 검증 항목이다.
        """
        v = _json(os.path.join(FULL_OUT, "route_validation.json"))
        self.assertIsNotNone(v.get("input_target_canonical_smiles"),
                             "목표 분자를 찾지 못했다")
        undetermined = [r["route_id"] for r in v["routes"]
                        if r["checks"].get("target_matches_input") is not True]
        self.assertEqual(undetermined, [],
                         "목표 일치가 확인되지 않은 경로 %d개" % len(undetermined))

    @unittest.skipUnless(_have(os.path.join(FULL_OUT,
                                            "redundancy_adjusted_ranking.json")),
                         "중복 보정 순위가 없다")
    def test_redundancy_adjusted_ranking_exists_and_is_documented(self):
        d = _json(os.path.join(FULL_OUT, "redundancy_adjusted_ranking.json"))
        self.assertEqual(d["excluded_criterion"]["key"], "model_score")
        self.assertIsNotNone(d["spearman_vs_baseline"])
        self.assertIn("reason", d["excluded_criterion"])

    @unittest.skipUnless(_have(os.path.join(FULL_OUT,
                                            "yield_model_candidate_reactions.json")),
                         "수율 판정 결과가 없다")
    def test_still_no_yield_predicted_even_with_candidates(self):
        """후보가 생겨도 수율 예측값을 만들면 안 된다."""
        y = _json(os.path.join(FULL_OUT, "yield_model_candidate_reactions.json"))
        for r in y["reactions"]:
            self.assertIsNone(r.get("predicted_yield"))


if __name__ == "__main__":
    R.setup_console()
    unittest.main(verbosity=2)
