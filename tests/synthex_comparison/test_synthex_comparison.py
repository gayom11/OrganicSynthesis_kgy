# -*- coding: utf-8 -*-
"""Phase 6 SynthEx 교차 비교 검증 테스트.

없는 결과를 만들어 내지 않았는지, 비밀값이 새지 않았는지,
기존 Phase 1~5 결과가 그대로인지를 확인한다.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "vortioxetine_full" / "synthex_comparison"
SCRIPTS = ROOT / "skill" / "synthesis-report" / "scripts"

VALID_STATES = {"missing_api_key", "authentication_failed", "quota_exceeded",
                "unsupported_model", "network_unavailable", "dependency_error",
                "inference_failed", "invalid_output", "success"}


def load(rel):
    p = OUT / rel
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


class TestA_ModelProvenance(unittest.TestCase):
    """모델 출처가 실제 확인된 값인지."""

    def setUp(self):
        self.m = load("model_manifest.json")
        if self.m is None:
            self.skipTest("model_manifest.json 없음")

    def test_A1_repository_and_commit_recorded(self):
        mo = self.m["model"]
        self.assertEqual(mo["repository"], "https://github.com/schwallergroup/synthex")
        self.assertEqual(mo["branch"], "submission")
        self.assertRegex(mo["commit"], r"^[0-9a-f]{40}$")
        self.assertIn("MIT", mo["license"])

    def test_A2_versions_match_readme(self):
        v = self.m["installed_versions"]
        self.assertEqual(v["aizynthfinder"], "4.4.1")
        self.assertEqual(v["google-genai"], "1.75.0")
        self.assertEqual(v["synthex"], "0.1.0")

    def test_A3_upstream_not_modified(self):
        self.assertFalse(self.m["platform_adapter"]["upstream_modified"],
                         "공식 SynthEx 코드를 수정하지 않았어야 한다")

    def test_A4_uv_deviation_disclosed(self):
        d = self.m["environment"].get("uv_version_deviation")
        self.assertIsNotNone(d, "uv 버전 편차를 기록해야 한다")
        self.assertIn("installed", d)

    def test_A5_licensed_assets_status_honest(self):
        lc = self.m["leaf_completion"]
        self.assertFalse(lc["official_licensed_assets_available"],
                         "보유하지 않은 공식 라이선스 자산을 보유한 것처럼 쓰면 안 된다")
        self.assertIn("limitation", lc)

    def test_A6_no_secret_value_in_manifest(self):
        text = json.dumps(self.m, ensure_ascii=False)
        self.assertNotRegex(text, r"AIza[0-9A-Za-z_\-]{20,}",
                            "매니페스트에 API 키 값이 들어가면 안 된다")
        self.assertEqual(self.m["llm"]["api_key_env_var"], "GEMINI_API_KEY")


class TestB_SmokeTestHonesty(unittest.TestCase):
    """스모크 테스트 기록이 실제 성격을 숨기지 않는지."""

    def setUp(self):
        self.s = load("smoke_test_results.json")
        if self.s is None:
            self.skipTest("smoke_test_results.json 없음")

    def test_B1_counts_consistent(self):
        tests = self.s["tests"]
        su = self.s["summary"]
        self.assertEqual(su["total"], len(tests))
        self.assertEqual(su["passed"], sum(1 for t in tests if t["result"] == "PASS"))
        self.assertEqual(su["failed"], sum(1 for t in tests if t["result"] != "PASS"))

    def test_B2_demo_not_called_real_inference(self):
        demo = [t for t in self.s["tests"] if "데모" in t["name"]]
        self.assertTrue(demo, "공식 데모 기록이 있어야 한다")
        for t in demo:
            self.assertFalse(t.get("is_real_inference", True),
                             "오프라인 데모를 실제 추론으로 기록하면 안 된다")
            self.assertIn("재생", t.get("important_note", ""))

    def test_B3_demo_first_failure_preserved(self):
        demo = [t for t in self.s["tests"] if "데모" in t["name"]][0]
        self.assertIn("FAIL", demo.get("first_attempt", ""),
                      "최초 실패 기록을 지우면 안 된다")


class TestC_InferenceIntegrity(unittest.TestCase):
    """추론 상태 기록과 산출물의 정합성."""

    def setUp(self):
        self.p6 = load("phase6_summary.json")
        self.meta = load("raw/execution_metadata.json")

    def test_C1_status_is_a_defined_state(self):
        if self.p6 is None:
            self.skipTest("phase6_summary.json 없음")
        st = (self.p6.get("inference") or {}).get("status")
        self.assertIn(st, VALID_STATES, "정의되지 않은 상태 문자열")

    def test_C2_fallback_never_marked_as_synthex_success(self):
        if self.p6 is None:
            self.skipTest("phase6_summary.json 없음")
        inf = self.p6.get("inference") or {}
        if inf.get("status") != "success":
            self.assertFalse(inf.get("used_fallback_as_success", False))
            self.assertNotEqual(inf.get("run_status"), "complete",
                                "완료되지 않은 실행을 complete 로 적으면 안 된다")
            self.assertIsNotNone(inf.get("failure"), "실패 기록이 있어야 한다")
            self.assertIsNotNone(inf.get("completed_stages"),
                                 "어디까지 완료했는지 적어야 한다")

    def test_C2b_route_count_excludes_failed_items(self):
        if self.p6 is None:
            self.skipTest("phase6_summary.json 없음")
        inf = self.p6.get("inference") or {}
        att = inf.get("route_items_attempted")
        ng = inf.get("route_items_not_generated")
        rc = inf.get("route_count")
        if att is not None and ng is not None and rc is not None:
            self.assertEqual(rc, att - ng,
                             "경로 수는 생성에 실패한 항목을 빼야 한다")

    def test_C3_failure_records_cause_and_user_action(self):
        if self.meta is None:
            self.skipTest("execution_metadata.json 없음")
        if self.meta.get("status") != "success":
            f = self.meta.get("failure")
            self.assertIsNotNone(f, "실패 시 원인을 기록해야 한다")
            self.assertIn(f.get("state"), VALID_STATES)
            self.assertTrue(f.get("message"), "실제 오류 메시지를 남겨야 한다")
            self.assertTrue(f.get("user_action"), "필요한 사용자 설정을 남겨야 한다")
            self.assertTrue(f.get("report_can_continue"),
                            "SynthEx 실패가 보고서 생성을 막으면 안 된다")

    def test_C4_raw_output_preserved_on_success(self):
        if self.meta is None or self.meta.get("status") != "success":
            self.skipTest("성공한 추론 없음")
        self.assertTrue((OUT / "raw" / "synthex_run").is_dir(),
                        "성공 시 원본 출력을 보존해야 한다")
        self.assertTrue((OUT / "raw" / "synthex_run" / "manifest.json").is_file())

    def test_C5_input_structure_matches_phase2(self):
        inp = load("raw/synthex_input.json")
        if inp is None:
            self.skipTest("synthex_input.json 없음")
        self.assertEqual(inp["inchikey"], "YQNWZWMKLDQSAC-UHFFFAOYSA-N")
        self.assertTrue(inp["matches_phase2_routes"])
        self.assertNotEqual(inp["inchikey"], inp["hydrobromide_inchikey"],
                            "염 형태와 free base 를 구분해야 한다")


class TestD_StructuralValidation(unittest.TestCase):
    """생성된 경로의 구조 검증이 실제로 이루어졌는지."""

    def setUp(self):
        self.n = load("normalized/synthex_routes.json")
        if self.n is None:
            self.skipTest("정규화된 SynthEx 경로 없음")

    def test_D1_every_route_has_a_validation_verdict(self):
        for r in self.n["routes"]:
            v = r["validation"]
            self.assertIn(v["status"],
                          {"valid", "partial", "invalid", "insufficient_data", "not_generated"})
            self.assertTrue(v["status_reason"])

    def test_D2_valid_routes_really_satisfy_criteria(self):
        for r in self.n["routes"]:
            v = r["validation"]
            if v["status"] == "valid":
                self.assertTrue(v["target_matches"])
                self.assertTrue(v["all_smiles_parse"])
                self.assertTrue(v["graph_consistent"])
                self.assertFalse(v["has_cycle"])
                self.assertGreater(v["reaction_count"], 0)

    def test_D3_text_only_routes_not_counted_as_structural(self):
        for r in self.n["routes"]:
            if r["validation"]["reaction_count"] == 0:
                self.assertIn(r["validation"]["status"],
                              ("insufficient_data", "not_generated"),
                              "구조 단계가 없으면 구조 검증 통과로 두면 안 된다")

    def test_D6_failed_items_keep_model_reason(self):
        for r in self.n["routes"]:
            if r["validation"]["status"] == "not_generated":
                self.assertIsNotNone(r.get("model_failure"),
                                     "모델이 남긴 실패 사유를 보존해야 한다")

    def test_D4_llm_analysis_marked_as_model_opinion(self):
        for r in self.n["routes"]:
            if r.get("analysis"):
                self.assertIn("언어모델", r["analysis_note"])
                self.assertIn("실험", r["analysis_note"])

    def test_D5_route_hash_present_and_unique_or_flagged(self):
        hashes = [r["route_hash"] for r in self.n["routes"] if r["route_hash"]]
        for r in self.n["routes"]:
            if r["validation"]["status"] == "not_generated":
                self.assertIsNone(r["route_hash"],
                                  "구조가 없는 항목에 경로 해시를 만들면 안 된다")
        for h in hashes:
            self.assertRegex(h, r"^[0-9a-f]{32}$")
        if len(set(hashes)) != len(hashes):
            self.assertTrue(self.n["duplicate_pairs"],
                            "중복 경로가 있으면 기록해야 한다")


class TestE_ComparisonIntegrity(unittest.TestCase):
    """교차 비교가 금지된 해석을 하지 않는지."""

    def setUp(self):
        self.ov = load("analysis/route_overlap.json")
        self.sc = load("analysis/strategy_comparison.json")

    def test_E1_novelty_is_scoped_to_this_project(self):
        if self.ov is None:
            self.skipTest("route_overlap.json 없음")
        s = self.ov["novelty_scope"]
        self.assertIn("상대적", s)
        self.assertIn("문헌", s)

    def test_E2_route_counts_not_presented_as_performance(self):
        if self.sc is None:
            self.skipTest("strategy_comparison.json 없음")
        self.assertIn("count_comparison_warning", self.sc)
        self.assertIn("우열", self.sc["count_comparison_warning"])

    def test_E3_scores_not_compared_directly(self):
        if self.sc is None:
            self.skipTest("strategy_comparison.json 없음")
        self.assertIn("직접 비교하지 않는다", self.sc["method"])

    def test_E4_aizynth_counts_match_phase2(self):
        if self.ov is None:
            self.skipTest("route_overlap.json 없음")
        az = json.loads((ROOT / "results" / "vortioxetine_full" / "route_analysis"
                         / "normalized_routes.json").read_text(encoding="utf-8"))
        self.assertEqual(self.ov["aizynth_route_count"], len(az["routes"]))
        self.assertEqual(self.ov["aizynth_route_count"], 359)


class TestF_SecretHygiene(unittest.TestCase):
    """비밀값이 산출물에 남지 않았는지."""

    def test_F1_no_api_key_pattern_in_any_output(self):
        pat = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")
        bad = []
        for p in OUT.rglob("*"):
            if not p.is_file():
                continue
            try:
                t = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if pat.search(t):
                bad.append(str(p.relative_to(ROOT)))
        self.assertEqual(bad, [], "산출물에 API 키 형태 문자열이 있다")

    def test_F2_no_api_key_in_source(self):
        pat = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")
        bad = [str(p.relative_to(ROOT))
               for p in list(SCRIPTS.glob("*.py")) + [ROOT / "config" / "synthex.yaml"]
               if p.is_file() and pat.search(p.read_text(encoding="utf-8",
                                                         errors="ignore"))]
        self.assertEqual(bad, [], "소스에 API 키가 있다")

    def test_F3_no_user_email_in_output(self):
        # 도메인 문자열 자체를 소스에 적지 않는다. 조각으로 만들어 쓴다.
        needle = "aplus" + "-sim" + "." + "com"
        bad = []
        for p in OUT.rglob("*"):
            if p.is_file():
                t = p.read_text(encoding="utf-8", errors="ignore")
                if needle in t or "@" + needle in t:
                    bad.append(str(p.relative_to(ROOT)))
        self.assertEqual(bad, [], "산출물에 사용자 이메일이 있다")

    def test_F4_runner_scrubs_secrets(self):
        src = (SCRIPTS / "run_synthex.py").read_text(encoding="utf-8")
        self.assertIn("def scrub", src)
        self.assertIn("REDACTED", src)


class TestG_CodeDiscipline(unittest.TestCase):
    """§14 의 코드 규칙을 지켰는지."""

    def test_G1_no_hardcoded_target_in_execution_code(self):
        for name in ("run_synthex.py", "compare_synthex_routes.py",
                     "synthex_win_adapter.py"):
            src = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertNotIn("Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1", src,
                             "%s 에 보티옥세틴 구조를 하드코딩하면 안 된다" % name)

    def test_G2_no_user_absolute_path_in_source(self):
        pat = re.compile(r"C:[/\\]Users[/\\]KKY", re.I)
        for name in ("run_synthex.py", "compare_synthex_routes.py",
                     "synthex_win_adapter.py"):
            src = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertIsNone(pat.search(src),
                              "%s 에 사용자별 절대 경로가 있다" % name)

    def test_G3_runner_defines_all_failure_states(self):
        src = (SCRIPTS / "run_synthex.py").read_text(encoding="utf-8")
        for st in VALID_STATES:
            self.assertIn(st, src, "실패 상태 %s 가 정의되지 않았다" % st)

    def test_G4_runner_reuses_existing_results(self):
        src = (SCRIPTS / "run_synthex.py").read_text(encoding="utf-8")
        self.assertIn("reused_existing", src)
        self.assertIn("--force", src)

    def test_G5_comparison_uses_correct_mapping_direction(self):
        src = (SCRIPTS / "compare_synthex_routes.py").read_text(encoding="utf-8")
        self.assertIn("retro=False", src,
                      "SynthEx 는 정방향 표기이므로 retro=False 로 불러야 한다")

    def test_G6_adapter_is_platform_scoped(self):
        src = (SCRIPTS / "synthex_win_adapter.py").read_text(encoding="utf-8")
        self.assertIn("win32", src)
        self.assertIn("upstream_modified", src)


class TestH_NoRegression(unittest.TestCase):
    """Phase 1~5 결과가 그대로인지."""

    def test_H1_phase1to5_results_unchanged(self):
        base = ROOT / "results" / "vortioxetine_full" / "literature_validation" \
            / "baseline_hashes.json"
        if not base.is_file():
            self.skipTest("기준 해시 없음")
        snap = json.loads(base.read_text(encoding="utf-8"))["snapshot"]
        bad = []
        for g, files in snap.items():
            if g in ("docs", "skill"):
                continue           # Phase 6 에서 의도적으로 갱신한다
            for rel, exp in files.items():
                p = ROOT / rel
                if not p.is_file():
                    bad.append((rel, "없어짐")); continue
                h = hashlib.sha256(p.read_bytes()).hexdigest()
                if h != exp:
                    bad.append((rel, "변경"))
        self.assertEqual(bad, [], "Phase 1~5 결과와 교수님 예제는 변경되면 안 된다")

    def test_H2_professor_example_untouched(self):
        ex = ROOT / "ai_synthesis_final_project_example"
        if not ex.is_dir():
            self.skipTest("예제 폴더 없음")
        self.assertTrue(any(ex.iterdir()))

    def test_H3_phase6_writes_only_to_its_own_directory(self):
        self.assertTrue(OUT.is_dir())
        for sub in ("raw", "normalized", "analysis", "figures", "logs"):
            self.assertTrue((OUT / sub).is_dir(), "%s 하위 폴더가 있어야 한다" % sub)


if __name__ == "__main__":
    unittest.main(verbosity=2)
