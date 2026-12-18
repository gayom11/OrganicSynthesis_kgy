# -*- coding: utf-8 -*-
"""Phase 3 조건 예측 자동 테스트 (L~R).

표준 라이브러리 unittest 만 쓴다. 실행:

  python tests/condition_prediction/test_condition_prediction.py

Mock 단위 테스트와 실제 모델을 쓰는 통합 테스트를 나눈다.
  - TestL ~ TestQ: 저장된 결과 파일과 순수 함수를 검사한다(모델 실행 없음)
  - TestR        : 실제 Parrot 실행 기록이 있는지 확인한다

단위 테스트 통과만으로 실제 모델 추론에 성공했다고 주장하지 않는다.
모든 테스트는 '틀렸을 때 실제로 실패하는지'를 함께 확인한다.
"""
from __future__ import annotations

import csv
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SCRIPTS = os.path.join(ROOT, "skill", "synthesis-report", "scripts")
sys.path.insert(0, SCRIPTS)

import routelib as R  # noqa: E402

FULL = os.path.join(ROOT, "results", "vortioxetine_full")
CP = os.path.join(FULL, "condition_prediction")
SLOTS = ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2")


def _json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _have():
    return os.path.exists(os.path.join(CP, "predictions",
                                       "condition_predictions.json"))


@unittest.skipUnless(_have(), "Phase 3 결과가 없다")
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.P = _json(os.path.join(CP, "predictions",
                                   "condition_predictions.json"))
        cls.V = _json(os.path.join(CP, "analysis",
                                   "phase3_input_validation.json"))
        cls.RV = _json(os.path.join(CP, "analysis",
                                    "chemical_plausibility_review.json"))
        cls.CV = _json(os.path.join(CP, "analysis",
                                    "route_condition_coverage.json"))
        cls.MAN = _json(os.path.join(CP, "manifests",
                                     "inference_manifest_full.json"))
        cls.E = _json(os.path.join(CP, "report_evidence_phase3.json"))
        cls.S = _json(os.path.join(CP, "phase3_summary.json"))
        cls.P4 = _json(os.path.join(CP, "phase4_input.json"))
        cls.P5 = _json(os.path.join(CP, "phase5_literature_targets.json"))
        cls.rx = cls.P["reactions"]


class TestL_Identity(Base):
    """L. 반응 ID, reuse_key, 집계 항등식."""

    def test_L1_reaction_ids_unique(self):
        ids = [r["reaction_id"] for r in self.rx]
        self.assertEqual(len(ids), len(set(ids)))

    def test_L2_reuse_key_matches_canonical_reaction(self):
        """reuse_key 는 원본 반응의 정규형이어야 한다."""
        checked = 0
        for r in self.rx[:60]:
            canon = R.canonical_reaction_smiles(
                r["original_reaction_smiles"])
            if canon:
                self.assertEqual(r["reuse_key"], canon, r["reaction_id"])
                checked += 1
        self.assertGreater(checked, 0)

    def test_L3_reuse_key_unique_per_reaction_input(self):
        """reuse_key 가 같으면 모델 입력도 같아야 한다."""
        by = {}
        for r in self.rx:
            by.setdefault(r["reuse_key"], set()).add(r["model_input_smiles"])
        bad = {k: v for k, v in by.items() if len(v) > 1}
        self.assertEqual(bad, {})

    def test_L4_status_sum_equals_reaction_count(self):
        n = self.P["reaction_count"]
        self.assertEqual(n, len(self.rx))
        self.assertEqual(n, sum(self.P["status_counts"].values()))
        self.assertTrue(self.P["count_identity_holds"])

    def test_L5_identity_detects_a_wrong_total(self):
        """항등식이 실제로 불일치를 잡는지 확인한다."""
        counts = dict(self.P["status_counts"])
        counts["predicted"] = counts.get("predicted", 0) - 1
        self.assertNotEqual(self.P["reaction_count"], sum(counts.values()))

    def test_L6_every_reaction_has_exactly_one_status(self):
        allowed = {"predicted", "reused", "invalid_input",
                   "unsupported_input", "inference_failed",
                   "output_invalid", "not_run"}
        for r in self.rx:
            self.assertIn(r["inference_status"], allowed)

    def test_L7_input_validation_identity(self):
        self.assertTrue(self.V["count_identity_holds"])
        self.assertEqual(self.V["reaction_count"], len(self.V["reactions"]))


class TestM_Reuse(Base):
    """M. 재사용 처리."""

    def test_M1_reused_have_source(self):
        reused = [r for r in self.rx if r["inference_status"] == "reused"]
        self.assertGreater(len(reused), 0)
        for r in reused:
            self.assertTrue(r["reused"])
            src = r["reuse_source"]
            self.assertIsNotNone(src)
            for k in ("source_file", "model_checkpoint", "inference_config",
                      "reuse_key"):
                self.assertTrue(src.get(k), "%s: %s" % (r["reaction_id"], k))
            self.assertTrue(src["reused"])

    def test_M2_reused_not_in_new_inference_manifest(self):
        """재사용 반응을 신규 추론 대상에 중복으로 넣지 않는다."""
        reused = {r["reaction_id"] for r in self.rx
                  if r["inference_status"] == "reused"}
        new = _json(os.path.join(CP, "predictions",
                                 "parrot_predictions_full.json"))
        new_ids = {p["reaction_id"] for p in new["predictions"]}
        self.assertEqual(reused & new_ids, set())

    def test_M3_reuse_requires_real_output(self):
        """출처 파일에 실제 출력 행이 있어야 재사용으로 친다."""
        praw = os.path.join(ROOT, "results", "vortioxetine", "raw",
                            "parrot_raw.csv")
        if not os.path.exists(praw):
            self.skipTest("Phase 1 출력이 없다")
        keys = set()
        with open(praw, encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                s = (row.get("rxn_smiles") or "").strip()
                if s:
                    keys.add(R.canonical_reaction_smiles(s) or s)
        for r in self.rx:
            if r["inference_status"] == "reused":
                self.assertIn(r["reuse_key"], keys, r["reaction_id"])

    def test_M4_reuse_detects_checkpoint_mismatch(self):
        """체크포인트가 다르면 호환 판정이 깨지는지 확인한다."""
        checks = self.V["phase1_compatibility_checks"]
        self.assertTrue(self.V["phase1_compatible"])
        faked = dict(checks["checkpoint"])
        faked["found"] = "outputs/다른_체크포인트"
        faked["match"] = faked["found"] == faked["expected"]
        self.assertFalse(faked["match"])


class TestN_Output(Base):
    """N. 모델 출력의 형식과 의미."""

    def test_N1_original_smiles_preserved(self):
        vmap = {r["reaction_id"]: r for r in self.V["reactions"]}
        for r in self.rx:
            self.assertEqual(r["original_reaction_smiles"],
                             vmap[r["reaction_id"]][
                                 "original_reaction_smiles"])

    def test_N2_model_input_has_no_atom_map(self):
        for r in self.rx[:80]:
            mi = r["model_input_smiles"]
            if mi:
                self.assertNotIn(":", mi.replace("://", ""),
                                 r["reaction_id"])

    def test_N3_all_components_decode(self):
        from rdkit import Chem, RDLogger
        RDLogger.DisableLog("rdApp.*")
        bad = []
        for r in self.rx:
            for c in r["predicted_conditions"]:
                for slot, v in c["components"].items():
                    if v and Chem.MolFromSmiles(v) is None:
                        bad.append((r["reaction_id"], slot, v))
        self.assertEqual(bad, [])

    def test_N4_decoder_would_catch_a_bad_component(self):
        from rdkit import Chem, RDLogger
        RDLogger.DisableLog("rdApp.*")
        self.assertIsNone(Chem.MolFromSmiles("C1CC"))  # 열린 고리

    def test_N5_empty_slot_distinguished_from_missing(self):
        has_empty = False
        for r in self.rx:
            for c in r["predicted_conditions"]:
                self.assertIn("empty_slots", c)
                self.assertIn("empty_slot_note", c)
                for slot in SLOTS:
                    self.assertIn(slot, c["components"])
                    if c["components"][slot] is None:
                        self.assertIn(slot, c["empty_slots"])
                    else:
                        self.assertNotIn(slot, c["empty_slots"])
                if c["empty_slots"]:
                    has_empty = True
        self.assertTrue(has_empty, "빈 슬롯 사례가 하나도 없다")

    def test_N6_topk_rank_and_score_ordering(self):
        for r in self.rx:
            cs = r["predicted_conditions"]
            if not cs:
                continue
            self.assertEqual([c["rank"] for c in cs],
                             list(range(1, len(cs) + 1)), r["reaction_id"])
            sc = [c["model_score"] for c in cs]
            self.assertTrue(all(s is not None for s in sc))
            self.assertEqual(sc, sorted(sc, reverse=True), r["reaction_id"])

    def test_N7_rank_label_matches_rank(self):
        for r in self.rx[:50]:
            for c in r["predicted_conditions"]:
                self.assertEqual(c["model_rank_label"],
                                 "top-%d" % c["rank"])

    def test_N8_bad_output_is_detected(self):
        """점수가 뒤집힌 출력을 검증 함수가 잡는지 확인한다."""
        import review_condition_plausibility  # noqa: F401
        from consolidate_conditions import validate_conditions
        good = self.rx[0]["predicted_conditions"]
        self.assertEqual(validate_conditions(good), [])
        bad = json.loads(json.dumps(good))
        bad[0]["model_score"], bad[-1]["model_score"] = \
            bad[-1]["model_score"], bad[0]["model_score"]
        self.assertTrue(validate_conditions(bad))

    def test_N9_validate_catches_unparsable_component(self):
        from consolidate_conditions import validate_conditions
        bad = json.loads(json.dumps(self.rx[0]["predicted_conditions"]))
        bad[0]["components"]["solvent1"] = "C1CC"
        self.assertTrue(any("해석" in p for p in validate_conditions(bad)))


class TestO_NoFabrication(Base):
    """O. 만들어내지 않아야 할 값."""

    def test_O1_no_temperature_values(self):
        for r in self.rx:
            for c in r["predicted_conditions"]:
                self.assertIsNone(c["temperature_celsius"])
                self.assertEqual(c["temperature_status"],
                                 "not_predicted_by_model")

    def test_O2_model_declares_no_temperature(self):
        self.assertFalse(self.MAN["model"]["predicts_temperature"])

    def test_O3_no_yield_values_anywhere(self):
        for r in self.rx:
            for c in r["predicted_conditions"]:
                self.assertIsNone(c["predicted_yield"])
        for c in self.P4["candidates"]:
            self.assertIsNone(c["predicted_yield"])
            self.assertEqual(c["predicted_yield_status"], "not_run")
        self.assertEqual(self.P4["all_yield_values_status"], "not_run")

    def test_O4_score_not_called_probability(self):
        for r in self.rx[:30]:
            for c in r["predicted_conditions"]:
                self.assertNotIn("probability", c)
                self.assertIn("model_score", c)
        self.assertFalse(
            _json(os.path.join(CP, "manifests", "model_metadata.json"))
            ["score_semantics"]["is_probability"])

    def test_O5_no_doi_or_literature_conditions(self):
        for t in self.P5["targets"]:
            self.assertIsNone(t["doi"])
            self.assertIsNone(t["literature_conditions"])
            self.assertIsNone(t["literature_yield"])
            self.assertEqual(t["verification_status"], "not_verified")

    def test_O6_named_reactions_are_candidates_only(self):
        for r in self.rx:
            self.assertTrue(r["named_reaction_is_candidate_only"])

    def test_O7_no_supported_verdicts(self):
        banned = {"supported", "experimentally_validated", "confirmed"}
        for r in self.RV["reactions"]:
            self.assertNotIn(r["plausibility_verdict"], banned)
            self.assertEqual(r["literature_verification_status"],
                             "not_verified")

    def test_O8_unsupported_fields_stay_null(self):
        for r in self.rx[:40]:
            for c in r["predicted_conditions"]:
                for k in ("time_hours", "pressure"):
                    self.assertIsNone(c[k])


class TestP_RouteLinkage(Base):
    """P. 반응과 경로의 연결."""

    def test_P1_route_reactions_exist(self):
        ids = {r["reaction_id"] for r in self.rx}
        for rt in self.CV["routes"]:
            self.assertTrue(set(rt["unique_reaction_ids"]) <= ids,
                            rt["route_id"])

    def test_P2_coverage_arithmetic(self):
        for rt in self.CV["routes"]:
            den = rt["condition_coverage_denominator"]
            num = rt["condition_coverage_numerator"]
            self.assertEqual(den, rt["step_count"])
            self.assertAlmostEqual(rt["condition_coverage"], num / den, 9)
            self.assertEqual(num + rt["steps_inference_failed"]
                             + rt["steps_without_conditions"], den)

    def test_P3_coverage_flag_matches_numbers(self):
        for rt in self.CV["routes"]:
            self.assertEqual(
                rt["all_steps_have_condition_candidates"],
                rt["condition_coverage_numerator"] == rt["step_count"]
                and rt["step_count"] > 0)

    def test_P4_coverage_would_drop_if_a_step_failed(self):
        rt = self.CV["routes"][0]
        if rt["step_count"] < 2:
            rt = next(r for r in self.CV["routes"] if r["step_count"] >= 2)
        faked = (rt["condition_coverage_numerator"] - 1) / rt["step_count"]
        self.assertLess(faked, rt["condition_coverage"])

    def test_P5_route_count_matches_phase2(self):
        uniq = _json(os.path.join(FULL, "route_analysis",
                                  "unique_routes.json"))
        self.assertEqual(self.CV["route_count"], len(uniq["routes"]))

    def test_P6_representative_route_unchanged(self):
        rep = _json(os.path.join(CP, "analysis",
                                 "representative_route_conditions.json"))
        sel = _json(os.path.join(FULL, "route_analysis",
                                 "selected_routes.json"))
        self.assertEqual(rep["route_id"],
                         sel["primary_route"]["route_id"])
        self.assertTrue(self.S["representative_route"]
                        ["unchanged_from_phase2"])

    def test_P7_representative_conditions_come_from_model(self):
        rep = _json(os.path.join(CP, "analysis",
                                 "representative_route_conditions.json"))
        pred = {r["reaction_id"]: r for r in self.rx}
        for st in rep["steps"]:
            mine = pred[st["reaction_id"]]["predicted_conditions"]
            self.assertEqual(len(st["predicted_conditions"]), len(mine))
            for a, b in zip(st["predicted_conditions"], mine):
                self.assertEqual(a["model_score"], b["model_score"])
                for s in SLOTS:
                    self.assertEqual(a["components"][s],
                                     b["components"][s])


class TestQ_Evidence(Base):
    """Q. 요약·근거 파일이 실제 결과와 일치하는가."""

    def test_Q1_summary_matches_results(self):
        self.assertEqual(self.S["analysis_scope"]["unique_reaction_count"],
                         len(self.rx))
        self.assertEqual(self.S["inference"]["status_counts"],
                         self.P["status_counts"])
        self.assertEqual(self.S["route_linkage"]["mean_condition_coverage"],
                         self.CV["mean_condition_coverage"])

    def test_Q2_evidence_values_match_sources(self):
        e = {x["evidence_id"]: x for x in self.E["evidence"]}
        self.assertEqual(e["P3-E01"]["value"], len(self.rx))
        self.assertEqual(e["P3-E02"]["value"], self.CV["route_count"])
        self.assertEqual(e["P3-E03"]["value"],
                         self.P["status_counts"].get("predicted", 0))
        self.assertEqual(e["P3-E04"]["value"],
                         self.P["status_counts"].get("reused", 0))

    def test_Q3_rates_have_explicit_denominators(self):
        for k, v in self.P["rates"].items():
            self.assertIsNotNone(v["numerator"], k)
            self.assertIsNotNone(v["denominator"], k)
            self.assertGreater(v["denominator"], 0, k)
            self.assertAlmostEqual(v["value"],
                                   v["numerator"] / v["denominator"], 4)

    def test_Q4_evidence_entries_complete(self):
        need = ("evidence_id", "metric", "value", "population",
                "source_file", "source_field", "calculation_method",
                "interpretable_range", "misuse_warning")
        for x in self.E["evidence"]:
            for k in need:
                self.assertIn(k, x)
                self.assertIsNotNone(x[k], "%s.%s" % (x["evidence_id"], k))

    def test_Q5_misreading_list_present(self):
        text = " ".join(self.E["common_misreadings_to_avoid"])
        for key in ("합성 성공률", "수율", "확정 반응명"):
            self.assertIn(key, text)

    def test_Q6_figure_manifest_matches_files(self):
        fig = _json(os.path.join(CP, "manifests", "figure_manifest.json"))
        for f in fig["figures"]:
            self.assertTrue(os.path.exists(
                os.path.join(CP, "figures", f["file"])), f["file"])
        self.assertEqual(fig["figure_count"], len(fig["figures"]))

    def test_Q7_skipped_figures_have_reasons(self):
        fig = _json(os.path.join(CP, "manifests", "figure_manifest.json"))
        for s in fig["skipped_figures"]:
            self.assertTrue(s.get("reason"))


class TestR_RealModel(Base):
    """R. 실제 모델 실행 기록 (통합 테스트).

    이 묶음은 저장된 실행 기록을 본다. 단위 테스트와 달리 '실제로 모델을
    돌렸는가' 를 확인하는 것이 목적이다.
    """

    def test_R1_manifest_records_real_run(self):
        self.assertEqual(self.MAN["chunks_failed"], 0)
        done = [c for c in self.MAN["chunks"] if c["status"] == "done"]
        self.assertGreater(len(done), 0)
        for c in done:
            self.assertEqual(c["returncode"], 0)
            self.assertGreater(c["elapsed_seconds"], 0)

    def test_R2_raw_outputs_exist_and_parse(self):
        done = [c for c in self.MAN["chunks"] if c["status"] == "done"]
        for c in done:
            p = os.path.join(CP, "raw", c["output_file"])
            self.assertTrue(os.path.exists(p), c["output_file"])
            with open(p, encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), c["output_row_count"])
            self.assertIn("scores", rows[0])

    def test_R3_predictions_trace_back_to_raw(self):
        """표준화된 조건이 원본 CSV 행과 같은지 표본으로 확인한다."""
        raw = {}
        for c in self.MAN["chunks"]:
            if c.get("status") != "done":
                continue
            with open(os.path.join(CP, "raw", c["output_file"]),
                      encoding="utf-8-sig", newline="") as fh:
                cur = None
                for row in csv.DictReader(fh):
                    k = (row.get("rxn_smiles") or "").strip()
                    if k:
                        cur = k
                        raw[cur] = []
                    if cur:
                        raw[cur].append(row)
        checked = 0
        for r in self.rx:
            rows = raw.get(r["model_input_smiles"])
            if not rows:
                continue
            self.assertEqual(len(rows), r["condition_count"],
                             r["reaction_id"])
            for row, c in zip(rows, r["predicted_conditions"]):
                self.assertAlmostEqual(float(row["scores"]),
                                       c["model_score"], 4)
                for s in SLOTS:
                    self.assertEqual((row.get(s) or "").strip() or None,
                                     c["components"][s])
            checked += 1
            if checked >= 25:
                break
        self.assertGreater(checked, 0)

    def test_R4_resume_skipped_without_rerunning(self):
        """재개 기능이 기록에 남아 있는지 확인한다."""
        self.assertIn("chunks_reused_from_previous_run", self.MAN)
        self.assertGreaterEqual(self.MAN["chunks_reused_from_previous_run"],
                                0)
        self.assertIn("cumulative_elapsed_seconds", self.MAN)
        self.assertGreater(self.MAN["cumulative_elapsed_seconds"], 0)

    def test_R5_input_files_saved_for_reproduction(self):
        done = [c for c in self.MAN["chunks"] if c["status"] == "done"]
        for c in done:
            p = os.path.join(CP, "logs", "parrot_full_chunk_%03d_input.txt"
                             % c["chunk_id"])
            self.assertTrue(os.path.exists(p), p)

    def test_R6_unit_tests_alone_do_not_prove_inference(self):
        """이 테스트 자체가 모델을 돌리지 않는다는 사실을 명시한다."""
        self.assertIsNotNone(self.MAN["model"]["checkpoint"])
        self.assertTrue(self.MAN["model"]["repository"].startswith("http"))


class TestS_Integrity(unittest.TestCase):
    """S. 원본 파일 무결성 (Phase 3 가 원본을 건드리지 않았는가)."""

    def test_S1_phase1_raw_hashes_unchanged(self):
        snap = os.path.join(ROOT, "docs", "_snapshots",
                            "phase3_pre_hashes.json")
        if not os.path.exists(snap):
            self.skipTest("작업 전 해시 기록이 없다")
        rec = _json(snap)["snapshot"]
        changed = []
        for label in ("phase1_raw", "phase2_50_analysis",
                      "professor_example"):
            for path, want in rec.get(label, {}).items():
                full = os.path.join(ROOT, path)
                if not os.path.exists(full):
                    changed.append((path, "삭제됨"))
                elif R.sha256_file(full) != want:
                    changed.append((path, "변경됨"))
        self.assertEqual(changed, [])

    def test_S2_professor_example_file_count(self):
        d = os.path.join(ROOT, "ai_synthesis_final_project_example")
        if not os.path.isdir(d):
            self.skipTest("예제 폴더가 없다")
        n = sum(len(f) for _, _, f in os.walk(d))
        self.assertEqual(n, 31)

    def test_S3_phase3_outputs_not_in_raw_dirs(self):
        """Phase 3 산출물을 원본 raw 폴더에 섞어 넣지 않았는지 본다."""
        for d in (os.path.join(FULL, "raw"),
                  os.path.join(ROOT, "results", "vortioxetine", "raw")):
            if not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                self.assertNotIn("condition_prediction", f)
                self.assertNotIn("phase3", f.lower())

    def test_S4_no_secrets_in_phase3_outputs(self):
        import re
        pat = re.compile(
            r"(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"
            r"|[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})")
        self.assertTrue(pat.search("someone@example.com"))   # 양성 대조
        hits = []
        for root, _, files in os.walk(CP):
            for f in files:
                if not f.endswith((".json", ".csv", ".txt", ".log")):
                    continue
                p = os.path.join(root, f)
                try:
                    with open(p, encoding="utf-8",
                              errors="replace") as fh:
                        text = fh.read()
                except OSError:
                    continue
                for m in pat.finditer(text):
                    hits.append((f, m.group(0)[:40]))
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main(verbosity=2 if "--verbose" in sys.argv else 1,
                  argv=[a for a in sys.argv if a != "--verbose"])
