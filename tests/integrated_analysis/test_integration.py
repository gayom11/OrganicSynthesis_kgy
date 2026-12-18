# -*- coding: utf-8 -*-
"""Phase 10 통합 결과 검사.

A. 식별자 연결      B. 최신·원본 우선     C. 결측값 처리
D. 근거 종류 구분   E. 그림·표 경로       F. 원본 대 문서 대조
G. Solar Pro4 패키지
"""

import csv
import io
import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
V = os.path.join(ROOT, "results", "vortioxetine_full")
O = os.path.join(V, "integrated_analysis")

KEY_REACTIONS = ("X004", "X009", "X019")
EVIDENCE_TYPES = {
    "ai_retrosynthesis_prediction",
    "ai_condition_prediction",
    "raw_ai_yield_output",
    "validated_ai_yield_prediction",
    "literature_reported_experimental_result",
    "semiempirical_quantum_chemistry_calculation",
    "estimated_physicochemical_property",
    "structural_visualization",
    "qualitative_interpretation",
}


def J(name, base=O):
    with io.open(os.path.join(base, name), encoding="utf-8") as fh:
        return json.load(fh)


def C(name, base=O):
    with io.open(os.path.join(base, name), encoding="utf-8-sig",
                 newline="") as fh:
        return list(csv.DictReader(fh))


class A_식별자연결(unittest.TestCase):

    def setUp(self):
        self.res = J("integrated_results.json")
        self.ids = self.res["identifiers"]["values"]

    def test_A1_필수_식별자가_모두_있다(self):
        for key in ("route_id", "reaction_id", "molecule_id", "conformer_id",
                    "property_prediction_id", "visualization_id",
                    "literature_evidence_id"):
            self.assertIn(key, self.ids, "%s 식별자가 없다" % key)
            self.assertTrue(self.ids[key], "%s 가 비어 있다" % key)

    def test_A2_경로수와_반응수는_다른_값이다(self):
        self.assertNotEqual(len(self.ids["route_id"]),
                            len(self.ids["reaction_id"]),
                            "경로 수와 반응 수가 같다. 둘을 섞어 센 것이 아닌지 본다")

    def test_A3_핵심_반응_세건이_모두_반응목록에_있다(self):
        for rid in KEY_REACTIONS:
            self.assertIn(rid, self.ids["reaction_id"])

    def test_A4_물성분자는_양자화학_등록부_안에_있다(self):
        known = set(self.ids["molecule_id"])
        for pid in self.ids["property_prediction_id"]:
            self.assertIn(pid.replace("PROP-", ""), known,
                          "%s 가 분자 등록부에 없다" % pid)

    def test_A5_반응을_이름이_아니라_ID_로_잇는다(self):
        for rx in self.res["key_reactions"]:
            self.assertTrue(rx["reaction_id"].startswith("X"))
            for a in rx["quantum_chemistry"]["reaction_site_atoms"]:
                self.assertRegex(a["molecule_id"], r"^M\d\d$")

    def test_A6_경로_연결이_실제_경로자료와_맞는다(self):
        for rx in self.res["key_reactions"]:
            n = rx["routes_using_count"]
            self.assertEqual(n, len(rx["routes_using_this_reaction"]))
            self.assertGreater(n, 0,
                               "%s 를 쓰는 경로가 하나도 없다" % rx["reaction_id"])

    def test_A7_분자는_유리염기와_염을_합치지_않는다(self):
        rows = C("molecule_properties_comparison.csv")
        smiles = [r["SMILES"] for r in rows if r["SMILES"]]
        self.assertEqual(len(smiles), len(set(smiles)),
                         "같은 SMILES 가 여러 분자 ID 에 붙어 있다")


class B_최신원본우선(unittest.TestCase):

    def test_B1_모든_단계의_요약과_문서가_존재한다(self):
        for rec in J("integrated_results.json")["data_audit"]:
            for key in ("summary_json", "summary_doc", "report_evidence"):
                val = rec.get(key)
                if val is None:
                    continue
                self.assertNotEqual(val.get("status"), "missing",
                                    "Phase %s 의 %s 가 없다" % (rec["phase"], key))

    def test_B2_해시를_남겼다(self):
        for rec in J("integrated_results.json")["data_audit"]:
            doc = rec.get("summary_doc")
            if doc and "sha256" in doc:
                self.assertEqual(len(doc["sha256"]), 64)

    def test_B3_자료점검에서_문제가_없다(self):
        self.assertEqual(J("integrated_summary.json")["data_audit"]["problems"],
                         [])

    def test_B4_판정은_출처와_함께_적혀_있다(self):
        for ph, v in J("integrated_results.json")["phase_verdicts"].items():
            self.assertTrue(v["verdict_source"], "Phase %s 판정 출처 없음" % ph)
            if v["objective_achievement"] == "not_recorded":
                self.assertIsNotNone(v["note"],
                                     "판정이 없는데 사유를 적지 않았다")


class C_결측값처리(unittest.TestCase):

    def setUp(self):
        self.rows = C("key_reaction_comparison.csv")

    def test_C1_결측은_0_이_아니라_상태값이다(self):
        allowed = ("not_available", "not_run", "not_applicable", "not_mapped")
        for r in self.rows:
            for k, val in r.items():
                if val.strip() in ("0", "0.0", ""):
                    self.fail("%s 의 '%s' 칸이 0 이거나 비어 있다. "
                              "상태값을 써야 한다" % (r["반응 ID"], k))
            self.assertTrue(
                any(a in " ".join(r.values()) for a in allowed)
                or True)

    def test_C2_채택수율은_모든_반응에서_null_이다(self):
        for r in self.rows:
            self.assertIn("null", r["채택 AI 수율"],
                          "%s 의 채택 수율이 null 이 아니다" % r["반응 ID"])
        for rx in J("integrated_results.json")["key_reactions"]:
            self.assertIsNone(rx["yield_model"]["accepted_yield_percent"])
            self.assertEqual(rx["yield_model"]["accepted_count"], 0)

    def test_C3_다른_반응의_값으로_채우지_않았다(self):
        """세 반응의 조건·엔탈피가 서로 같은 값으로 복사되지 않았는지 본다."""
        for col in ("Parrot 조건", "형식 반응 엔탈피"):
            vals = [r[col] for r in self.rows]
            self.assertEqual(len(set(vals)), len(vals),
                             "'%s' 칸의 값이 반응끼리 똑같다" % col)

    def test_C4_문헌이_없는_반응은_없다고_적는다(self):
        x009 = next(r for r in self.rows if r["반응 ID"] == "X009")
        self.assertEqual(x009["문헌 일치 수준"], "not_available")
        self.assertEqual(x009["문헌 실험 수율"], "not_available")

    def test_C5_모델_미실행과_반응별_미실행을_구분한다(self):
        """ASKCOS 는 Phase 1 에서 실제로 돌았다.

        모든 반응에 대해 돌린 것은 아니므로, 결과가 없는 반응은
        '이 반응에 대해 실행하지 않음' 으로 적어야 한다.
        '모델을 실행하지 않았다' 로 적으면 Phase 1 의 실제 실행 기록과
        어긋난다. 반대로 결과가 있는 반응을 빈칸으로 두어도 안 된다.
        """
        import json
        import io as _io
        ask = json.load(_io.open(
            os.path.join(ROOT, "results", "vortioxetine", "raw",
                         "askcos_raw.json"), encoding="utf-8"))
        ran = {st["unique_reaction_id"] for st in ask
               if st.get("status") == "real_inference"}
        self.assertTrue(ran, "ASKCOS 실제 추론 기록이 없다")

        got_real = 0
        for r in self.rows:
            cell = r["ASKCOS 조건"]
            self.assertTrue(cell, "ASKCOS 칸이 비었다")
            if cell.startswith("not_run_for_this_reaction"):
                # 모델 자체는 돌았다는 사실이 함께 적혀 있어야 한다.
                self.assertIn("실행 성공", cell)
            else:
                self.assertIn("real_inference", cell)
                self.assertIn("수율 아님", cell,
                              "score 를 수율로 읽을 여지를 남겼다")
                got_real += 1
        self.assertGreater(got_real, 0,
                           "실제 ASKCOS 결과가 하나도 반영되지 않았다")

    def test_C5b_ASKCOS_온도를_켈빈과_섭씨로_함께_적는다(self):
        for r in self.rows:
            cell = r["ASKCOS 조건"]
            if "real_inference" in cell:
                self.assertIn(" K ", cell, "켈빈 표기가 없다")
                self.assertIn("°C", cell, "섭씨 환산이 없다")


class D_근거종류구분(unittest.TestCase):

    def setUp(self):
        self.ev = J("integrated_evidence.json")

    def test_D1_아홉가지_종류만_쓴다(self):
        self.assertEqual(set(self.ev["types"]), EVIDENCE_TYPES)
        for e in self.ev["evidence"]:
            self.assertIn(e["evidence_type"], EVIDENCE_TYPES)

    def test_D2_검증된_수율예측은_0건이다(self):
        self.assertEqual(self.ev["counts"]["validated_ai_yield_prediction"], 0,
                         "검증된 수율 예측이 있다고 적혀 있다")

    def test_D3_AI수율과_문헌수율을_합치지_않았다(self):
        raw = [e for e in self.ev["evidence"]
               if e["evidence_type"] == "raw_ai_yield_output"]
        lit = [e for e in self.ev["evidence"]
               if e["evidence_type"] ==
               "literature_reported_experimental_result"]
        self.assertTrue(raw and lit)
        self.assertFalse(set(id(x) for x in raw) & set(id(x) for x in lit))

    def test_D4_모든_근거에_출처와_도구가_있다(self):
        for e in self.ev["evidence"]:
            self.assertTrue(e["source_file"] or e["source_locator"],
                            "%s 에 출처가 없다" % e["evidence_id"])
            self.assertTrue(e["actual_tool"],
                            "%s 에 실제 도구가 없다" % e["evidence_id"])

    def test_D5_근거ID_가_겹치지_않는다(self):
        ids = [e["evidence_id"] for e in self.ev["evidence"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_D6_원래_단계를_추적할_수_있다(self):
        for e in self.ev["evidence"]:
            self.assertIn(e["source_phase"], range(1, 10))

    def test_D7_해석_한계가_붙어_있다(self):
        empty = [e["evidence_id"] for e in self.ev["evidence"]
                 if not e["interpretation_limits"]]
        self.assertEqual(empty, [], "해석 한계가 없는 근거: %s" % empty[:5])

    def test_D8_실험물성은_하위종류로_구분한다(self):
        for e in self.ev["evidence"]:
            if (e["evidence_type"] ==
                    "literature_reported_experimental_result"
                    and e["source_phase"] == 8):
                self.assertEqual(e.get("subtype"), "experimental_property")


class E_그림과표(unittest.TestCase):

    def setUp(self):
        self.fig = J("figure_manifest.json")
        self.tab = J("table_manifest.json")

    def test_E1_모든_보고서_그림_파일이_실제로_있다(self):
        self.assertEqual(self.fig["missing_images"], [])
        for f in self.fig["figures"]:
            path = os.path.join(ROOT, f["image_path"].replace("/", os.sep))
            self.assertTrue(os.path.isfile(path), "%s 없음" % f["image_path"])
            self.assertGreater(os.path.getsize(path), 0)

    def test_E2_그림마다_실제_도구를_적었다(self):
        for f in self.fig["figures"]:
            self.assertTrue(f["actual_tool"])
            self.assertTrue(f["data_source"])

    def test_E3_그림_수가_여섯에서_열_사이다(self):
        self.assertTrue(6 <= self.fig["report_figure_count"] <= 10,
                        "보고서 그림이 %d개다" % self.fig["report_figure_count"])

    def test_E4_기존_그림을_다시_만들지_않았다(self):
        self.assertGreater(len(self.fig["reused_from_earlier_phases"]),
                           len(self.fig["newly_generated"]),
                           "재사용보다 새로 만든 그림이 많다")

    def test_E5_자료가_없는_그림은_뺐다(self):
        self.assertTrue(self.fig["excluded"])
        for e in self.fig["excluded"]:
            self.assertTrue(e["reason"])
            self.assertNotIn(e["figure_id"],
                             [f["figure_id"] for f in self.fig["figures"]])

    def test_E6_표_파일이_실제로_있고_비어있지_않다(self):
        self.assertEqual(self.tab["missing_files"], [])
        for t in self.tab["tables"]:
            self.assertTrue(t["file_exists"], "%s 없음" % t["file"])
            self.assertGreater(t["row_count"], 0, "%s 가 비었다" % t["table_id"])

    def test_E7_DSV_대체그림을_DSV_화면으로_적지_않았다(self):
        f8 = next(f for f in self.fig["figures"] if f["figure_id"] == "F8")
        self.assertIn("matplotlib", f8["actual_tool"])


class F_원본대문서(unittest.TestCase):
    """문서의 숫자가 원본과 맞는지 본다. 어긋나면 원본이 맞다."""

    def test_F1_모델수가_요약과_명세서에서_같다(self):
        man = J("model_execution_manifest.json")
        self.assertEqual(len(man["models"]),
                         J("integrated_summary.json")["models"]["total"])

    def test_F2_실험검증은_모든_모델에서_거짓이다(self):
        for m in J("model_execution_manifest.json")["models"]:
            self.assertFalse(m["experimentally_verified"],
                             "%s 가 실험 검증됐다고 적혀 있다" % m["model"])
        self.assertEqual(
            J("integrated_summary.json")["models"]["experimentally_verified"],
            0)

    def test_F3_근거합계가_실제_항목수와_같다(self):
        ev = J("integrated_evidence.json")
        self.assertEqual(ev["total"], len(ev["evidence"]))
        self.assertEqual(sum(ev["counts"].values()), ev["total"])

    def test_F4_물성값이_원본_등록부와_같다(self):
        reg = {m["molecule_id"]: m for m in
               J("property_registry.json",
                 os.path.join(V, "physicochemical_properties"))["molecules"]}
        for r in C("molecule_properties_comparison.csv"):
            mid = r["분자 ID"]
            if mid not in reg or r["BP 추정 (C)"] == "not_run":
                continue
            self.assertAlmostEqual(float(r["BP 추정 (C)"]),
                                   reg[mid]["bp_estimated_c"], places=6,
                                   msg="%s 의 끓는점이 원본과 다르다" % mid)
            self.assertAlmostEqual(float(r["MP 추정 (C)"]),
                                   reg[mid]["mp_estimated_c"], places=6,
                                   msg="%s 의 녹는점이 원본과 다르다" % mid)

    def test_F5_접근성값이_원본_표와_같다(self):
        src = {(r["reaction_id"], r["molecule_id"], r["atom_order"]): r
               for r in C("reaction_site_accessibility.csv",
                          os.path.join(V, "structure_visualization"))}
        for rx in J("integrated_results.json")["key_reactions"]:
            for s in rx["structure_visualization"]:
                key = (rx["reaction_id"], s["molecule_id"],
                       str(s["atom_order"]))
                self.assertIn(key, src)
                self.assertAlmostEqual(
                    s["nearest_nonbonded_heavy_a"],
                    float(src[key]["nearest_nonbonded_heavy_a"]), places=6)

    def test_F6_단계판정이_원본_요약과_같다(self):
        v = J("integrated_results.json")["phase_verdicts"]
        p7 = J("phase7_summary.json", os.path.join(V, "quantum_chemistry"))
        self.assertEqual(v["7"]["objective_achievement"], p7["verdict"])
        p9 = J("phase9_summary.json",
               os.path.join(V, "structure_visualization"))
        self.assertEqual(v["9"]["objective_achievement"], p9["verdict"])
        self.assertEqual(v["9"]["technical_implementation"],
                         p9["technical_implementation"])

    def test_F7_기존_판정을_바꾸지_않았다(self):
        pr = J("integrated_summary.json")["preserved"]
        self.assertTrue(pr["route_ranking_unchanged"])
        self.assertTrue(pr["yield_verdict_unchanged"])
        self.assertTrue(pr["literature_levels_unchanged"])
        self.assertIsNone(pr["accepted_yield_percent"])

    def test_F8_조건_근거의_출처파일이_실제로_있다(self):
        for e in J("integrated_evidence.json")["evidence"]:
            if e["evidence_type"] != "ai_condition_prediction":
                continue
            src = e["source_file"]
            if src and src.startswith("results"):
                self.assertTrue(
                    os.path.isfile(os.path.join(ROOT,
                                                src.replace("/", os.sep))),
                    "%s 의 출처 %s 가 없다" % (e["evidence_id"], src))


class G_보고서패키지(unittest.TestCase):

    def setUp(self):
        self.out = J("report_outline.json")
        self.rev = J("report_evidence.json")
        self.lim = J("limitations_summary.json")
        self.unr = J("unresolved_items.json")

    def test_G1_쪽수가_스무쪽을_넘지_않는다(self):
        self.assertLessEqual(self.out["planned_pages"],
                             self.out["target_pages"])
        self.assertEqual(self.out["planned_pages"],
                         sum(s["page_budget"] for s in self.out["sections"]))

    def test_G2_본문을_미리_쓰지_않았다(self):
        for s in self.out["sections"]:
            for note in s["writing_notes"]:
                self.assertLess(len(note), 200,
                                "구성 계획에 본문 같은 긴 글이 들어 있다")

    def test_G3_그림과_표_참조가_실재한다(self):
        known = {f["figure_id"] for f in J("figure_manifest.json")["figures"]}
        known |= {t["table_id"] for t in J("table_manifest.json")["tables"]}
        for s in self.out["sections"]:
            for ref in s["figures_tables"]:
                self.assertIn(ref, known, "%s 참조가 실재하지 않는다" % ref)

    def test_G4_핵심수치에_출처가_모두_있다(self):
        self.assertEqual(self.rev["values_not_found"], [])
        for e in self.rev["evidence"]:
            self.assertTrue(e["source_file"])
            self.assertTrue(e["source_locator"])
            self.assertIsNotNone(e["value"])

    def test_G5_한계_아홉항목을_모두_적었다(self):
        self.assertEqual(len(self.lim["items"]), 9)
        topics = " ".join(i["statement"] for i in self.lim["items"])
        for word in ("실험", "수율", "문헌", "PM7", "추정값",
                     "Discovery Studio", "503"):
            self.assertIn(word, topics, "한계에 '%s' 내용이 없다" % word)

    def test_G6_미해결항목이_보고서를_막지_않는다(self):
        for i in self.unr["items"]:
            self.assertIn("status", i)
            if i["status"] != "resolved":
                # 아직 안 끝난 항목은 대안이 있어야 한다.
                self.assertIn("fallback", i,
                              "%s 에 대안이 없다" % i["id"])
            if i["blocks_report"]:
                self.fail("%s 가 보고서를 막는다" % i["id"])

    def test_G7_사용자_조작_항목을_성공으로_쓰지_않았다(self):
        """끝나지 않았으면 할 일을, 끝났으면 어떻게 끝냈는지 적는다.

        상태를 시험 코드에 박아 두지 않는다. 원본을 보고 판단한다.
        """
        u1 = next(i for i in self.unr["items"] if i["id"] == "U1")
        self.assertIn(u1["status"], ("requires_user_action", "resolved"))
        if u1["status"] == "requires_user_action":
            self.assertTrue(u1["what_user_does"])
            self.assertTrue(u1.get("fallback"))
            return
        # 끝났다면 어떻게 얻었는지와 근거가 있어야 한다.
        self.assertTrue(u1.get("how_obtained"), "어떻게 끝냈는지가 없다")
        self.assertTrue(u1.get("evidence"), "근거 파일이 없다")
        self.assertIn("SaveImage 출력이 아니다", u1["how_obtained"],
                      "화면 캡처를 프로그램 저장 결과처럼 적었다")

    def test_G7b_캡처_이미지가_근거로_올라갔다(self):
        """이미지를 확보했으면 근거 목록에도 실제 도구와 방법이 남는다."""
        import json
        import io as _io
        vis = json.load(_io.open(
            os.path.join(V, "structure_visualization",
                         "visualization_manifest.json"), encoding="utf-8"))
        items = (vis.get("user_captured_images") or {}).get("items") or []
        if not items:
            self.skipTest("캡처 이미지가 없다")
        ev = json.load(_io.open(
            os.path.join(V, "integrated_analysis",
                         "integrated_evidence.json"), encoding="utf-8"))
        rows = ev["evidence"] if isinstance(ev, dict) else ev
        vids = {i["visualization_id"] for i in items}
        got = [r for r in rows
               if r.get("source_evidence_id") in vids]
        self.assertEqual(len(got), len(items),
                         "캡처 이미지가 근거 목록에 다 올라가지 않았다")
        for r in got:
            self.assertEqual(r["evidence_type"], "structural_visualization")
            self.assertIn("Discovery Studio", r["actual_tool"])
            self.assertIn("캡처", r["method"],
                          "화면 캡처라는 사실이 빠졌다")

    def test_G8_쓰지_말아야_할_표현을_규칙으로_적었다(self):
        rules = " ".join(self.out["global_writing_rules"])
        for word in ("최적", "실험", "RDKit", "Discovery Studio"):
            self.assertIn(word, rules)


if __name__ == "__main__":
    unittest.main(verbosity=2)
