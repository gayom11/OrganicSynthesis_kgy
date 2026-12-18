# -*- coding: utf-8 -*-
"""Phase 5 문헌 검증 결과의 무결성 검사 (§20).

검사 묶음은 §20 의 다섯 항목에 대응한다.
  A 문헌 출처 검증    B 데이터 연결 검증    C 수치 검증
  D 기존 기능 회귀    E 재현성
"""
import csv
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LV = os.path.join(ROOT, "results", "vortioxetine_full", "literature_validation")
EV = os.path.join(LV, "evidence")
AN = os.path.join(LV, "analysis")
YD = os.path.join(ROOT, "results", "vortioxetine_full", "yield_prediction")
RA = os.path.join(ROOT, "results", "vortioxetine_full", "route_analysis")


def load(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return json.load(f)


def rows(*p):
    with open(os.path.join(*p), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class TestA_SourceIntegrity(unittest.TestCase):
    """문헌 출처가 실제로 존재하고 정확히 기록되었는가."""

    def test_A1_all_identifiers_verified_existing(self):
        v = load(EV, "source_verification.json")
        lit = load(EV, "literature_evidence.json")
        self.assertEqual(v["existence_confirmed"], len(lit["sources"]),
                         "모든 식별자의 실존이 확인되어야 한다")
        self.assertEqual(v["fabricated_identifier_count"], 0,
                         "조작된 식별자가 있으면 NO-GO 다 (§22.1)")

    def test_A2_identifier_format_is_plausible(self):
        lit = load(EV, "literature_evidence.json")
        pat = re.compile(r"^(US|EP|WO|CN|JP)\d{6,}[A-Z]?\d?$")
        doi = re.compile(r"^10\.\d{4,9}/\S+$")
        for s in lit["sources"]:
            i = s["doi_or_patent_number"]
            if s["source_type"] == "patent":
                self.assertRegex(i, pat, "특허번호 형식이 아니다: %s" % i)
            else:
                self.assertRegex(i, doi, "DOI 형식이 아니다: %s" % i)

    def test_A3_url_matches_identifier(self):
        lit = load(EV, "literature_evidence.json")
        for s in lit["sources"]:
            self.assertIn(s["doi_or_patent_number"].replace("D3RA", "D3RA"),
                          s["source_url"].replace("%2F", "/"),
                          "URL 과 식별자가 어긋난다: %s" % s["evidence_id"])

    def test_A4_patent_families_not_double_counted(self):
        v = load(EV, "source_verification.json")
        self.assertEqual(len(v["patent_family_dedup"]["duplicate_families"]), 0,
                         "같은 패밀리를 독립 근거로 두 번 세면 안 된다 (§5)")

    def test_A5_access_failures_disclosed(self):
        lit = load(EV, "literature_evidence.json")
        s5 = load(LV, "phase5_summary.json")
        self.assertEqual(len(lit["access_failed"]), s5["access_failed"])
        self.assertGreater(len(lit["access_failed"]), 0,
                           "접근 실패가 있었으므로 기록되어 있어야 한다 (§22.10)")
        for a in lit["access_failed"]:
            self.assertIn("미확보", a["status"])

    def test_A6_no_bypass_language(self):
        """우회 수단을 썼다는 기록이 없어야 한다 (§6, §22.11)."""
        blob = json.dumps(load(EV, "literature_evidence.json"), ensure_ascii=False)
        for bad in ("sci-hub", "scihub", "libgen", "우회하여", "우회해서"):
            self.assertNotIn(bad, blob.lower())

    def test_A7_full_text_count_consistent(self):
        lit = load(EV, "literature_evidence.json")
        s5 = load(LV, "phase5_summary.json")
        self.assertEqual(lit["full_text_confirmed_count"], s5["full_text_confirmed"])


class TestB_DataLinkage(unittest.TestCase):
    """경로·반응과 문헌 근거의 연결이 올바른가."""

    def test_B1_reaction_ids_exist_in_route_analysis(self):
        m = load(AN, "reaction_literature_match.json")
        reg = {r["reaction_id"] for r in
               load(RA, "phase3_reaction_list.json")["reactions"]}
        for p in m["per_reaction"]:
            self.assertIn(p["reaction_id"], reg,
                          "Phase 2 에 없는 반응 ID 다: %s" % p["reaction_id"])

    def test_B2_route_ids_are_the_selected_routes(self):
        sel = load(RA, "selected_routes.json")
        want = set()
        for k in ("primary_route", "alternative_route", "research_route"):
            v = sel[k]
            want.add(v["route_id"] if isinstance(v, dict) else v)
        m = load(AN, "reaction_literature_match.json")
        got = set()
        for p in m["per_reaction"]:
            got.update(p["route_id"].split("/"))
        self.assertEqual(got, want, "선정 경로 외의 경로를 섞지 않았어야 한다")

    def test_B3_match_level_is_recorded_for_every_comparison(self):
        rs = rows(AN, "literature_match_summary.csv")
        self.assertGreater(len(rs), 0)
        for r in rs:
            self.assertIn(r["structural_match_level"], set("ABCDU"))

    def test_B4_match_level_follows_the_stated_rule(self):
        """일치 수준이 기록된 사실로부터 규칙대로 도출되는가."""
        for r in rows(AN, "literature_match_summary.csv"):
            pi = r["product_identical"] == "True"
            same = r["same_bonds_formed"] == "True"
            lv = r["structural_match_level"]
            if lv == "A":
                self.assertTrue(pi, "Level A 인데 생성물이 다르다")
                self.assertTrue(same, "Level A 인데 형성 결합이 다르다")
            elif lv == "B":
                self.assertTrue(pi, "Level B 인데 생성물이 다르다")
                self.assertTrue(same, "Level B 인데 형성 결합이 다르다")
            elif lv == "C":
                self.assertFalse(pi and same,
                                 "생성물과 형성 결합이 모두 같으면 C 가 아니라 A 나 B 다")

    def test_B5_yield_linked_only_at_level_a(self):
        """§22.4 의 핵심. Level A 가 아닌 사례의 수율을 반응에 연결하면 안 된다."""
        m = load(AN, "reaction_literature_match.json")
        for p in m["per_reaction"]:
            if p["experimental_literature_yield"]:
                self.assertGreater(p["level_a_count"], 0,
                    "%s: Level A 사례 없이 실험 수율이 붙었다" % p["reaction_id"])
                ids = set(p["level_a_example_ids"])
                for y in p["experimental_literature_yield"]:
                    self.assertIn(y["example_id"], ids,
                        "%s: Level A 목록에 없는 예시의 수율이 붙었다" % p["reaction_id"])

    def test_B6_reference_only_examples_carry_no_yield(self):
        m = load(AN, "reaction_literature_match.json")
        for p in m["per_reaction"]:
            for r in p["reference_only_examples"]:
                self.assertNotIn("value_percent", r,
                    "참고 자료에 수율이 실려 있으면 안 된다")
                self.assertIn(r["level"], ("B", "C"))

    def test_B7_every_example_belongs_to_a_known_source(self):
        lit = load(EV, "literature_evidence.json")
        ids = {s["evidence_id"] for s in lit["sources"]}
        for e in lit["examples"]:
            self.assertIn(e["source"], ids)


class TestC_NumericIntegrity(unittest.TestCase):
    """수치의 뜻이 섞이지 않았는가."""

    def test_C1_purity_not_recorded_as_yield(self):
        """순도·전환율을 수율 칸에 넣지 않았는가 (§12)."""
        lit = load(EV, "literature_evidence.json")
        for e in lit["examples"]:
            if e["reported_yield"] is None:
                continue
            q = e["yield_quote"]
            self.assertTrue(
                re.search(r"yield|수율|%\)", q, re.I),
                "%s: 수율 인용문에 수율 표현이 없다" % e["example_id"])
            self.assertNotEqual(e["yield_definition"], "purity")

    def test_C2_yield_definition_always_stated(self):
        lit = load(EV, "literature_evidence.json")
        for e in lit["examples"]:
            self.assertIsNotNone(e["yield_definition"],
                "%s: 수율 종류를 밝혀야 한다 (§12)" % e["example_id"])

    def test_C3_not_reported_is_not_zero(self):
        """미보고를 0% 로 쓰지 않았는가 (§20)."""
        lit = load(EV, "literature_evidence.json")
        for e in lit["examples"]:
            if e["yield_definition"] == "not_reported":
                self.assertIsNone(e["reported_yield"],
                    "%s: 미보고인데 수치가 들어 있다" % e["example_id"])

    def test_C4_isolated_form_recorded(self):
        """염과 유리 염기를 구분해 기록했는가 (§8, §12)."""
        lit = load(EV, "literature_evidence.json")
        for e in lit["examples"]:
            if e["reported_yield"] is not None:
                self.assertTrue(e["isolated_form"],
                    "%s: 단리 형태를 밝혀야 한다" % e["example_id"])

    def test_C5_summary_only_yields_not_accepted(self):
        """원문 미확인 수율이 채택되면 안 된다 (§6, §22.2)."""
        m = load(AN, "reaction_literature_match.json")
        lit = load(EV, "literature_evidence.json")
        grade = {e["example_id"]: e["evidence_grade"] for e in lit["examples"]}
        for p in m["per_reaction"]:
            for y in p["experimental_literature_yield"] or []:
                self.assertEqual(grade[y["example_id"]], "verbatim",
                    "%s: 원문 미확인 수율을 채택했다" % y["example_id"])

    def test_C6_model_output_and_literature_kept_separate(self):
        """§22.5, §22.6. 세 값이 다른 열에 있어야 한다."""
        rs = rows(AN, "yield_evidence_summary.csv")
        for r in rs:
            self.assertIn("model_output_no_reagent", r)
            self.assertIn("accepted_yield_percent", r)
            self.assertIn("experimental_literature_yield", r)
            if r["experimental_literature_yield"]:
                self.assertNotEqual(r["experimental_literature_yield"],
                                    r["model_output_no_reagent"])

    def test_C7_no_statistics_from_tiny_sample(self):
        """§13. 소수 사례로 성능 지표를 계산하지 않았는가."""
        y = load(AN, "yield_evidence.json")
        s5 = load(LV, "phase5_summary.json")
        self.assertFalse(s5["yield_model"]["statistics_computed"])
        self.assertLessEqual(y["comparable_reaction_count"], 3)
        blob = json.dumps(y, ensure_ascii=False)
        self.assertNotRegex(blob, r'"r2"\s*:\s*[0-9]')

    def test_C8_no_overall_route_yield_computed(self):
        """§10, §12. 단계 수율을 곱해 전체 수율을 만들지 않았는가."""
        blob = json.dumps(load(AN, "report_evidence.json"), ensure_ascii=False)
        self.assertNotIn("overall_yield_percent", blob)
        s5 = json.dumps(load(LV, "phase5_summary.json"), ensure_ascii=False)
        self.assertNotIn("overall_yield_percent", s5)


class TestD_NoRegression(unittest.TestCase):
    """기존 Phase 1~4 결과를 훼손하지 않았는가 (§22.9)."""

    def test_D1_accepted_yield_still_all_null(self):
        rs = rows(YD, "predictions", "yield_predictions.csv")
        nn = [r for r in rs if r["accepted_yield_percent"] not in ("", "None")]
        self.assertEqual(len(nn), 0,
            "Phase 5 가 accepted_yield_percent 를 바꾸면 안 된다")
        self.assertEqual(len(rs), 714)

    def test_D2_phase4_verdict_unchanged(self):
        p4 = load(YD, "phase4_summary.json")
        self.assertEqual(p4["verdict"]["technical_implementation"], "GO")
        self.assertEqual(p4["verdict"]["objective_achievement"], "CONDITIONAL GO")
        self.assertEqual(p4["accepted_yield_count"], 0)

    def test_D3_applicability_thresholds_not_loosened(self):
        """§13, §21. 수율을 얻으려고 기준을 낮추지 않았는가."""
        cfg = os.path.join(ROOT, "config", "yield_prediction.yaml")
        with open(cfg, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("0.50", text)
        self.assertIn("100", text)
        self.assertIn("0.70", text)

    def test_D4_phase5_states_verdict_preserved(self):
        y = load(AN, "yield_evidence.json")
        self.assertFalse(y["phase4_verdict_preserved"]["changed_in_phase5"])

    def test_D5_route_ranking_not_modified(self):
        """§10. 대표 경로를 바꾸지 않았는가."""
        sel = load(RA, "selected_routes.json")
        pr = sel["primary_route"]
        self.assertEqual(pr["route_id"] if isinstance(pr, dict) else pr, "R004")


class TestE_Reproducibility(unittest.TestCase):
    """저장된 근거로부터 분석이 재생성되는가 (§20)."""

    def test_E1_counts_match_between_files(self):
        lit = load(EV, "literature_evidence.json")
        s5 = load(LV, "phase5_summary.json")
        self.assertEqual(s5["sources_investigated"], len(lit["sources"]))
        self.assertEqual(s5["literature_examples"], len(lit["examples"]))
        self.assertEqual(s5["examples_verbatim"],
                         sum(1 for e in lit["examples"]
                             if e["evidence_grade"] == "verbatim"))

    def test_E2_match_counts_match_csv(self):
        m = load(AN, "reaction_literature_match.json")
        self.assertEqual(m["comparison_count"],
                         len(rows(AN, "literature_match_summary.csv")))

    def test_E3_figures_exist(self):
        fm = load(AN, "figure_manifest.json")
        for f in fm["figures"]:
            self.assertTrue(os.path.exists(os.path.join(LV, "figures", f["file"])),
                            "그림 파일이 없다: %s" % f["file"])

    def test_E4_report_evidence_items_have_required_fields(self):
        """§18 필수 필드."""
        need = ("evidence_id", "claim_type", "source_type", "verified_value",
                "unit", "source_url", "source_locator", "match_level",
                "verification_status", "interpretation_limits")
        for it in load(AN, "report_evidence.json")["evidence_items"]:
            for k in need:
                self.assertIn(k, it, "근거 항목에 %s 가 없다" % k)
            self.assertTrue(it["interpretation_limits"],
                            "해석 제한은 비워 둘 수 없다")

    def test_E5_writing_rules_cover_the_six_errors(self):
        """§18 이 열거한 여섯 가지 오류가 서술 규칙에 반영되었는가."""
        txt = " ".join(load(AN, "report_evidence.json")["writing_rules"])
        for kw in ("문헌 실험 수율", "유사", "재현", "원시 출력", "조건 예측",
                   "경로 전체"):
            self.assertIn(kw, txt, "서술 규칙에 '%s' 관련 항목이 없다" % kw)

    def test_E6_level_a_claim_matches_data(self):
        s5 = load(LV, "phase5_summary.json")
        m = load(AN, "reaction_literature_match.json")
        got = [p["reaction_id"] for p in m["per_reaction"] if p["level_a_count"] > 0]
        self.assertEqual(sorted(s5["level_a_reactions"]), sorted(got))

    def test_E7_verdict_is_conditional_go_with_reasons(self):
        s5 = load(LV, "phase5_summary.json")
        self.assertEqual(s5["verdict"]["overall"], "CONDITIONAL GO")
        self.assertGreater(len(s5["verdict"]["conditional_reasons"]), 0,
                           "조건부 판정이면 이유를 밝혀야 한다")

    def test_E8_independence_claim_is_negative(self):
        """§14. 이 비교를 독립적 외부 검증이라고 부르지 않았는가."""
        s5 = load(LV, "phase5_summary.json")
        self.assertFalse(s5["independence"]["is_independent_external_validation"])
        v = load(EV, "source_verification.json")
        self.assertFalse(v["training_data_overlap"]["is_independent_external_validation"])
        self.assertEqual(v["training_data_overlap"]["literature_example_overlap"],
                         "unknown")


if __name__ == "__main__":
    unittest.main(verbosity=2)
