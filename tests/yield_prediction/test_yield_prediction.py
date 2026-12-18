# -*- coding: utf-8 -*-
"""Phase 4 수율 예측 자동 검증 (§22).

A 모델 식별 / B 추론 실제성 / C 출력 의미 분리 / D 적용 범위 판정 일관성
E 학습 중복 공개 / F 경로 연결 / G 무결성 및 비밀 정보
"""
from __future__ import annotations

import csv
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
YD = os.path.join(ROOT, "results", "vortioxetine_full", "yield_prediction")
AN = os.path.join(YD, "analysis")
PR = os.path.join(YD, "predictions")
MF = os.path.join(YD, "manifests")
RM = os.path.join(YD, "raw_model_outputs")


def load(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return json.load(fh)


def rows(*parts):
    with open(os.path.join(*parts), encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


class TestA_ModelIdentity(unittest.TestCase):

    def test_A1_model_versions_recorded(self):
        mv = load(MF, "model_versions.json")
        rt = mv["models"]["ReactionT5v2-yield"]
        self.assertEqual(rt["model_id"], "sagawa/ReactionT5v2-yield")
        self.assertEqual(rt["license"], "MIT")
        self.assertTrue(rt["repository"].startswith("https://github.com/"))

    def test_A2_weight_hash_recorded(self):
        mv = load(MF, "model_versions.json")
        f = mv["models"]["ReactionT5v2-yield"]["files"]
        self.assertIn("pytorch_model.bin", f)
        self.assertRegex(f["pytorch_model.bin"]["sha256"], r"^[0-9a-f]{64}$")
        self.assertGreater(f["pytorch_model.bin"]["bytes"], 10 ** 8)

    def test_A3_no_invented_checkpoint_or_url(self):
        """없는 체크포인트나 API 주소를 만들어 내지 않는다 (§25.4)."""
        mv = load(MF, "model_versions.json")
        txt = json.dumps(mv, ensure_ascii=False)
        for bad in ("api.example", "localhost", "TODO", "PLACEHOLDER"):
            self.assertNotIn(bad, txt)
        local = mv["models"]["ReactionT5v2-yield"]["local_cache"]
        self.assertTrue(os.path.isdir(local), "기록된 캐시 경로가 실제로 있어야 한다")

    def test_A4_environment_recorded(self):
        env = load(MF, "model_versions.json")["environment"]
        for k in ("python", "torch", "transformers", "device"):
            self.assertTrue(env.get(k))
        self.assertEqual(env["device"], "cpu")


class TestB_InferenceIsReal(unittest.TestCase):

    def test_B1_raw_outputs_exist(self):
        man = load(MF, "yield_inference_manifest.json")
        self.assertGreater(man["total_runs"], 0)
        for r in man["runs"]:
            p = os.path.join(YD, r["output_file"].replace("/", os.sep))
            self.assertTrue(os.path.exists(p), "원시 출력이 있어야 한다: %s" % p)

    def test_B2_manifest_hashes_match(self):
        import hashlib
        man = load(MF, "yield_inference_manifest.json")
        for r in man["runs"]:
            p = os.path.join(YD, r["output_file"].replace("/", os.sep))
            h = hashlib.sha256()
            with open(p, "rb") as fh:
                for b in iter(lambda: fh.read(1 << 20), b""):
                    h.update(b)
            self.assertEqual(h.hexdigest(), r["sha256"],
                             "%s 의 해시가 매니페스트와 달라야 하지 않는다" % p)

    def test_B3_predictions_have_distinct_values(self):
        """모든 예측이 같은 값이면 추론이 실제로 돌지 않았다는 신호다."""
        d = load(RM, "reactiont5_all_no_reagent.json")
        vals = {p["raw_model_output"] for p in d["predictions"]}
        self.assertGreater(len(vals), 100)

    def test_B4_every_prediction_has_model_input(self):
        d = load(RM, "reactiont5_all_no_reagent.json")
        for p in d["predictions"]:
            self.assertTrue(p["model_input"].startswith("REACTANT:"))
            self.assertIn("PRODUCT:", p["model_input"])

    def test_B5_inference_config_recorded(self):
        d = load(RM, "reactiont5_all_no_reagent.json")
        c = d["inference_config"]
        self.assertEqual(c["padding"], "max_length")
        self.assertIsInstance(c["max_length"], int)
        self.assertIn("padding_note", c)

    def test_B6_counts_consistent(self):
        d = load(RM, "reactiont5_all_no_reagent.json")
        self.assertEqual(d["count"], len(d["predictions"]))


class TestC_OutputSemantics(unittest.TestCase):

    def test_C1_accepted_is_null_when_not_applicable(self):
        """적용 범위 밖 출력을 유효 수율로 채택하지 않는다 (§25.2)."""
        for r in rows(PR, "yield_predictions.csv"):
            if r["applicability_status"] != "applicable":
                self.assertIn(r["accepted_yield_percent"], ("", "None"),
                              "%s 는 채택되면 안 된다" % r["reaction_id"])

    def test_C2_model_output_preserved(self):
        for r in rows(PR, "yield_predictions.csv"):
            self.assertNotEqual(r["model_output_percent"], "",
                                "모델 출력값은 버리지 않고 보존한다")

    def test_C3_two_columns_are_distinct(self):
        hdr = rows(PR, "yield_predictions.csv")[0].keys()
        self.assertIn("model_output_percent", hdr)
        self.assertIn("accepted_yield_percent", hdr)

    def test_C4_accepted_yields_file_consistent(self):
        acc = load(PR, "accepted_yields.json")
        self.assertEqual(acc["count"], len(acc["items"]))
        for it in acc["items"]:
            self.assertEqual(it["applicability_status"], "applicable")

    def test_C5_rejected_keeps_reason(self):
        rej = load(PR, "rejected_predictions.json")
        self.assertEqual(rej["count"], len(rej["items"]))
        for it in rej["items"]:
            self.assertTrue(it["rejection_reason"].strip(),
                            "미채택 사유가 비어 있으면 안 된다")

    def test_C6_accepted_plus_rejected_equals_total(self):
        acc = load(PR, "accepted_yields.json")
        rej = load(PR, "rejected_predictions.json")
        self.assertEqual(acc["count"] + rej["count"],
                         len(rows(PR, "yield_predictions.csv")))

    def test_C7_yieldbert_uspto_declares_no_percent(self):
        """정규화 상수가 없으면 수율 퍼센트를 내지 않는다."""
        for fn in os.listdir(RM):
            if not fn.startswith("yieldbert_"):
                continue
            d = load(RM, fn)
            self.assertFalse(d["label_normalization"]["constants_available"])
            self.assertIsNone(d["label_normalization"]["train_mean"])
            for p in d["predictions"]:
                self.assertIsNone(p["yield_percent"])

    def test_C8_no_score_called_yield(self):
        """모델 점수를 수율로 해석하지 않는다 (§25.3)."""
        for fn in os.listdir(RM):
            if not fn.startswith("yieldbert_"):
                continue
            d = load(RM, fn)
            self.assertIn("수율 퍼센트가 아니다",
                          d["output_semantics"]["normalized_output_z"])


class TestD_ApplicabilityConsistency(unittest.TestCase):

    def test_D1_criteria_recorded(self):
        c = load(AN, "heldout_metrics.json")["criteria"]
        self.assertEqual(c["MIN_R2"], 0.50)
        self.assertEqual(c["MIN_EVAL_N"], 100)
        self.assertEqual(c["SPREAD_RATIO_MIN"], 0.70)

    def test_D2_status_values_valid(self):
        ok = {"applicable", "conditional", "uncertain",
              "not_applicable", "not_evaluated"}
        for r in rows(AN, "applicability_assessment.csv"):
            self.assertIn(r["applicability_status"], ok)

    def test_D3_rule_applied_consistently(self):
        """같은 관문 조합이면 같은 판정이 나와야 한다."""
        seen = {}
        for r in rows(AN, "applicability_assessment.csv"):
            key = (r["gate_G2_independent_performance"],
                   r["gate_G3_beats_threshold"],
                   r["gate_G4_separates_invalid"],
                   r["gate_G5_spread_comparable"],
                   r["input_ok"], r["not_clipped"])
            if key in seen:
                self.assertEqual(seen[key], r["applicability_status"],
                                 "관문 조합 %s 의 판정이 엇갈린다" % (key,))
            seen[key] = r["applicability_status"]

    def test_D4_threshold_not_moved_to_pass(self):
        """R2 기준을 측정값 아래로 낮춰 통과시키지 않았는지 본다 (§25.8)."""
        met = load(AN, "heldout_metrics.json")
        thr = met["criteria"]["MIN_R2"]
        for k, v in met["evaluation_sets"].items():
            if v.get("status") != "measured" or not v.get("independent_validation"):
                continue
            if v.get("r2") is not None and v["r2"] >= thr:
                self.fail("독립 평가 %s 의 R2 %.3f 가 기준을 넘는데 "
                          "채택 0건인 것은 모순이다" % (k, v["r2"]))

    def test_D5_uncertain_only_for_small_sample(self):
        for r in rows(AN, "applicability_assessment.csv"):
            if r["applicability_status"] == "uncertain":
                self.assertEqual(r["gate_G2_independent_performance"], "False")
                self.assertLess(int(r["evidence_n"]),
                                load(AN, "heldout_metrics.json")["criteria"]["MIN_EVAL_N"])

    def test_D6_negative_control_recorded(self):
        c = load(AN, "heldout_metrics.json")["negative_control"]
        self.assertEqual(c["status"], "measured")
        self.assertIn("원본", c["group_means"])
        self.assertIsNotNone(c["chemically_invalid_mean"])

    def test_D7_expected_error_present_for_every_row(self):
        for r in rows(PR, "yield_predictions.csv"):
            self.assertNotEqual(r["expected_absolute_error_percentage_points"],
                                "", "%s 에 예상 오차가 없다" % r["reaction_id"])


class TestE_ContaminationDisclosed(unittest.TestCase):

    def test_E1_bh_marked_as_contaminated(self):
        """학습과 평가 데이터의 중복을 숨기지 않는다 (§25.6)."""
        met = load(AN, "heldout_metrics.json")["evaluation_sets"]
        for k in ("bh_test1_heldout", "bh_random400"):
            self.assertFalse(met[k]["independent_validation"])
            self.assertIn("중복 확인됨", met[k]["contamination_check"])

    def test_E2_ord_test_marked_independent(self):
        met = load(AN, "heldout_metrics.json")["evaluation_sets"]
        for k in ("ord_test_general", "ord_test_aryl_cs"):
            self.assertTrue(met[k]["independent_validation"])

    def test_E3_contaminated_not_used_as_evidence(self):
        for r in rows(AN, "applicability_assessment.csv"):
            self.assertFalse(r["evidence_eval_set"].startswith("bh_"),
                             "중복이 확인된 집합을 판정 근거로 쓰면 안 된다")

    def test_E4_overlap_counts_recorded(self):
        a = load(AN, "dataset_audit.json")
        self.assertIn("bh_overlap", a)
        self.assertIn("target_overlap", a)
        self.assertGreater(a["bh_overlap"]["matched_keys"], 0,
                           "BH 중복이 실제로 발견되었음을 기록해야 한다")

    def test_E5_targets_not_in_training_with_yield(self):
        """대상 반응이 수율 라벨과 함께 train 분할에 있으면 예측이 암기일 수 있다.

        전체 감사 결과 356개 중 1개(X189, 나이트로 환원)가 test 분할에서
        발견되었으나 수율 라벨이 없었다. 수율 학습에 쓰이지 않았으므로 누출이
        아니다. 숨기지 않고 여기서 명시적으로 확인한다.
        """
        a = load(AN, "dataset_audit.json")
        leaked = []
        for key, m in a["target_overlap"]["matches"].items():
            for row in m["rows"]:
                if row["split"] == "train" and row.get("yield") is not None:
                    leaked.append((m["reaction_ids"], row["id"]))
        self.assertEqual(leaked, [],
                         "수율 라벨과 함께 학습 분할에 있는 대상 반응: %s" % leaked)

    def test_E6_target_overlap_disclosed(self):
        """발견된 중복을 결과 파일에 그대로 남겼는지 본다 (§25.6)."""
        a = load(AN, "dataset_audit.json")
        t = a["target_overlap"]
        self.assertIn("matches", t)
        for key, m in t["matches"].items():
            self.assertTrue(m["reaction_ids"])
            self.assertTrue(m["rows"])
            for row in m["rows"]:
                self.assertIn(row["split"], ("train", "valid", "test"))


class TestF_RouteLinkage(unittest.TestCase):

    def test_F1_selected_routes_present(self):
        d = load(AN, "selected_route_yield_results.json")["routes"]
        self.assertEqual(set(d.keys()), {"R004", "R017", "R005"})

    def test_F2_step_reaction_ids_match_phase3(self):
        rl = {i["reaction_id"]: i for i in load(
            ROOT, "results", "vortioxetine_full", "route_analysis",
            "phase3_reaction_list.json")["reactions"]}
        d = load(AN, "selected_route_yield_results.json")["routes"]
        for rid, r in d.items():
            for s in r["steps"]:
                self.assertIn(s["reaction_id"], rl)
                self.assertEqual(s["forward_reaction_smiles"],
                                 rl[s["reaction_id"]]["forward_reaction_smiles"],
                                 "다른 반응의 결과를 잘못 연결하면 안 된다 (§25.10)")

    def test_F3_overall_yield_is_null(self):
        d = load(AN, "selected_route_yield_results.json")["routes"]
        for rid, r in d.items():
            self.assertIsNone(r["overall_yield_percent"])
            self.assertTrue(r["overall_yield_note"].strip())

    def test_F4_coverage_counts_consistent(self):
        cov = load(AN, "route_yield_coverage.json")
        rs = rows(AN, "route_yield_summary.csv")
        self.assertEqual(cov["route_count"], len(rs))
        n = sum(1 for r in rs if int(r["reactions_with_accepted_yield"]) > 0)
        self.assertEqual(cov["routes_with_any_accepted_yield"], n)

    def test_F5_no_route_claims_yield_without_steps(self):
        for r in rows(AN, "route_yield_summary.csv"):
            if r["overall_route_yield_percent"] in ("", "None"):
                continue
            self.assertGreater(int(r["reactions_with_accepted_yield"]), 0)


class TestG_Integrity(unittest.TestCase):

    def test_G1_phase1to3_unchanged(self):
        """기존 Phase 1~3 원본을 덮어쓰지 않는다 (§25.12)."""
        m = load(MF, "baseline_manifest.json")
        self.assertTrue(m["integrity_holds"])
        self.assertEqual(m["changed"], 0)
        self.assertEqual(m["missing"], 0)

    def test_G2_professor_example_untouched(self):
        m = load(MF, "baseline_manifest.json")
        g = m["groups"]["professor_example"]
        self.assertEqual(g["changed"], 0)
        self.assertEqual(g["missing"], 0)

    def test_G3_no_secrets_in_outputs(self):
        """비밀 정보와 API 키를 기록하지 않는다 (§25.16)."""
        pats = [re.compile(p) for p in (
            r"sk-[A-Za-z0-9]{16,}", r"AIza[0-9A-Za-z_\-]{20,}",
            r"GEMINI_API_KEY\s*=\s*\S", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")]
        checked = 0
        for base, _, files in os.walk(YD):
            for fn in files:
                if not fn.endswith((".json", ".csv", ".log", ".md")):
                    continue
                p = os.path.join(base, fn)
                if os.path.getsize(p) > 60 * 10 ** 6:
                    continue
                with open(p, encoding="utf-8", errors="replace") as fh:
                    t = fh.read()
                checked += 1
                for pat in pats:
                    m = pat.search(t)
                    self.assertIsNone(m, "%s 에 비밀 정보로 보이는 값: %s"
                                      % (p, m.group(0) if m else ""))
        self.assertGreater(checked, 10)

    def test_G4_failed_model_not_marked_success(self):
        """실패한 모델을 성공으로 표시하지 않는다 (§25.14)."""
        c = rows(AN, "yield_model_comparison.csv")
        by = {r["model"]: r for r in c}
        self.assertEqual(by["DRFP + 회귀"]["inference_ran"], "False")
        self.assertEqual(by["DRFP + 회귀"]["applicability_verdict"],
                         "not_evaluated")
        self.assertEqual(by["Yield-BERT (USPTO)"]["produces_percent_scale"],
                         "False")

    def test_G5_smoke_test_mismatch_disclosed(self):
        s = load(MF, "smoke_test_results.json")
        self.assertFalse(s["official_example"]["reproduced"])
        self.assertIn("재현되지 않았으며", s["verdict"])

    def test_G6_verdict_is_two_part(self):
        """기술적 구현과 목표 달성을 구분해 기록했는지 본다.

        둘을 합쳐 하나의 GO 로 쓰면 '수율 예측에 성공했다'로 오독된다.
        """
        s = load(YD, "phase4_summary.json")
        v = s["verdict"]
        self.assertIsInstance(v, dict, "판정은 두 항목으로 나뉘어 있어야 한다")
        self.assertEqual(v["technical_implementation"], "GO")
        self.assertEqual(v["objective_achievement"], "CONDITIONAL GO")
        self.assertFalse(s["objective_met"])
        self.assertEqual(s["accepted_yield_count"], 0)

    def test_G7_unresolved_items_preserved(self):
        """확정하지 못한 항목을 지우지 않고 남겼는지 본다."""
        r = load(AN, "report_evidence.json")
        un = r["unresolved_and_preserved"]
        self.assertGreaterEqual(len(un), 2)
        self.assertTrue(any("19.1666" in x for x in un),
                        "모델 카드 예시값 재현 실패를 남겨야 한다")
        self.assertTrue(any("ORD test" in x for x in un),
                        "평가 분할 독립성 미확인을 남겨야 한다")

    def test_G8_no_fabricated_doi(self):
        s = load(MF, "model_versions.json")
        doi = s["models"]["ReactionT5v2-yield"]["paper_doi"]
        self.assertEqual(doi, "10.1186/s13321-025-01075-4")


if __name__ == "__main__":
    unittest.main(verbosity=2)
