# -*- coding: utf-8 -*-
"""Phase 11 산출물 검증.

SKILL.md 가 범용 실행 지침서로서 갖춰야 할 것을 본다.
문장을 고정해 두고 비교하지 않는다. 그러면 문서를 고칠 때마다 깨진다.
**지금 상태를 읽어서 조건을 만족하는지** 본다.
"""
import csv
import io
import json
import os
import re
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SKILL = os.path.join(ROOT, "skill", "synthesis-report", "SKILL.md")
REFS = os.path.join(ROOT, "skill", "synthesis-report", "references")
SCRIPTS = os.path.join(ROOT, "skill", "synthesis-report", "scripts")
OPT = os.path.join(ROOT, "results", "vortioxetine_full", "skill_optimization")


def read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def load(path):
    with io.open(path, encoding="utf-8") as fh:
        return json.load(fh)


class SkillStructure(unittest.TestCase):

    def setUp(self):
        self.text = read(SKILL)

    def test_S1_스킬_문서가_짧아졌다(self):
        """범용 지침서는 매번 읽는 문서다. 길면 안 읽힌다."""
        m = load(os.path.join(OPT, "before_after_metrics.json"))
        before = m["skill_md"]["before"]["utf8_bytes"]
        after = m["skill_md"]["after"]["utf8_bytes"]
        self.assertLess(after, before,
                        "SKILL.md 가 Phase 11 이전보다 짧아져야 한다")
        # 파일을 바이트로 읽는다. 텍스트로 읽으면 CRLF 가 LF 로 바뀌어
        # 줄 수만큼 작게 나온다. 기록은 바이트 기준이다.
        actual = len(open(SKILL, "rb").read())
        # Phase 11 뒤에 고친 것이 있으면 current 에 적는다. Phase 11 의
        # after 는 그때의 측정값이라 덮어쓰지 않는다.
        now = m["skill_md"].get("current", {}).get("utf8_bytes", after)
        self.assertEqual(actual, now,
                         "기록한 크기가 실제 파일과 달라졌다. "
                         "SKILL.md 를 고쳤으면 before_after_metrics.json 의 "
                         "current 를 다시 적어야 한다")
        self.assertLess(actual, before,
                        "고치다 보니 Phase 11 이전보다 길어졌다")

    def test_S1b_하네스가_읽을_frontmatter_가_있다(self):
        """Skill 로딩에 name 과 description 이 필요하다.

        Phase 11 에서 SKILL.md 를 다시 쓰면서 frontmatter 를 떨어뜨렸다.
        그러면 OpenCode 같은 하네스가 Skill 을 보지 못하고, 교수님 재현도
        같은 이유로 실패한다. 교수님 예제에도 frontmatter 가 있다.
        """
        # 줄로 끊어서 본다. CRLF 와 LF 를 가리지 않는다.
        lines = self.text.splitlines()
        self.assertTrue(lines and lines[0].strip() == "---",
                        "SKILL.md 가 YAML frontmatter 로 시작해야 한다")
        head = self.text.split("---", 2)[1]
        for key in ("name:", "description:"):
            self.assertIn(key, head, "frontmatter 에 %s 가 없다" % key)
        desc = [l for l in head.splitlines()
                if l.startswith("description:")][0]
        self.assertGreater(len(desc), 60,
                           "description 이 너무 짧으면 하네스가 언제 쓸 "
                           "Skill 인지 판단하지 못한다")
        m = json.load(io.open(os.path.join(OPT, "before_after_metrics.json"),
                              encoding="utf-8"))
        self.assertTrue(m["skill_md"]["after"].get("has_frontmatter"),
                        "기록이 실제와 다르다. 측정을 다시 해야 한다")

    def test_S2_상세_방법론을_references_로_옮겼다(self):
        refs = [f for f in os.listdir(REFS) if f.endswith(".md")]
        self.assertGreaterEqual(len(refs), 10,
                                "단계별 참고 문서가 갖춰져야 한다")
        for f in refs:
            self.assertIn(f, self.text,
                          "SKILL.md 가 %s 를 부르지 않는다. "
                          "부르지 않는 문서는 읽히지 않는다" % f)

    def test_S3_참조가_전부_실존한다(self):
        rv = load(os.path.join(OPT, "reference_validation.json"))
        self.assertEqual(rv["references_missing"], 0,
                         "가리키는 파일이 없으면 Skill 을 받은 사람이 막힌다")
        self.assertEqual(rv["orphan_references"], [],
                         "SKILL.md 가 부르지 않는 참고 문서가 있다")

    def test_S4_금지_사항이_살아_있다(self):
        """줄였다고 규칙이 사라지면 안 된다."""
        prohibitions = re.findall(r"^\s*\d+\.\s+.*않는다", self.text, re.M)
        self.assertGreaterEqual(len(prohibitions), 40,
                                "금지 사항이 너무 적다. 합치다 빠뜨렸는지 본다")

    def test_S5_규칙_대조표가_있다(self):
        path = os.path.join(OPT, "rule_mapping.csv")
        self.assertTrue(os.path.isfile(path),
                        "옛 규칙이 어디로 갔는지 대조할 수 있어야 한다")
        rows = list(csv.DictReader(io.open(path, encoding="utf-8-sig")))
        self.assertGreater(len(rows), 100)
        lost = [r for r in rows if r["status_after"] == "lost"]
        self.assertEqual(lost, [], "없어진 규칙이 있다")


class CoreRulesSurvive(unittest.TestCase):
    """Phase 1~10 에서 정한 핵심 규칙이 새 SKILL.md 에도 있어야 한다.

    문장이 아니라 **뜻**이 있는지 본다. 표현은 바뀌어도 된다.
    """

    def setUp(self):
        self.text = read(SKILL)
        self.all_text = self.text + "".join(
            read(os.path.join(REFS, f)) for f in os.listdir(REFS)
            if f.endswith(".md"))

    def test_C1_수율_원시출력과_채택값_구분(self):
        for kw in ("raw_ai_yield_output", "validated_ai_yield_prediction"):
            self.assertIn(kw, self.all_text)
        self.assertIn("null", self.text,
                      "적용 범위 밖이면 채택 수율을 null 로 둔다는 규칙")

    def test_C2_실행성공과_유효결과_구분(self):
        self.assertIn("실행 성공", self.text)
        self.assertIn("유효 결과", self.text)
        self.assertIn("실험", self.text)

    def test_C3_모델점수를_수율로_읽지_않는다(self):
        self.assertRegex(self.text, r"점수.*(수율|확률)")

    def test_C4_보고서는_Solar_Pro4_가_쓴다(self):
        self.assertIn("Solar Pro4", self.text)
        self.assertRegex(self.text, r"본문.*Solar Pro4|Solar Pro4.*본문")

    def test_C5_미실행과_반응별_미실행을_구분한다(self):
        self.assertIn("not_run", self.text)
        self.assertIn("not_run_for_this_reaction", self.text)

    def test_C6_물리량_혼동_금지가_남아_있다(self):
        for kw in ("HOMO-LUMO", "활성화 에너지", "생성열", "log Kow"):
            self.assertIn(kw, self.all_text, "%s 규칙이 사라졌다" % kw)

    def test_C7_앞단계_판정을_바꾸지_않는다(self):
        self.assertRegex(self.text, r"(순위|판정).*(바꾸지|다시 매기지)")

    def test_C8_비밀값_규칙이_남아_있다(self):
        self.assertRegex(self.text, r"(존재 여부|키 값).*(기록|적지)")


class GeneralPurpose(unittest.TestCase):

    def test_G1_물질을_인자로_받는다(self):
        text = read(os.path.join(SCRIPTS, "run_pipeline.py"))
        for arg in ("--name", "--smiles", "--output-dir", "--mode"):
            self.assertIn(arg, text)

    def test_G2_범용코드에_물질이_박혀_있지_않다(self):
        pc = load(os.path.join(OPT, "portability_check.json"))
        self.assertEqual(
            pc["counts"]["problem"], 0,
            "범용 실행 로직에 특정 물질·사용자·절대 경로가 박혀 있다:\n" +
            "\n".join("  %s:%s %s" % (p["file"], p["line"], p["text"])
                      for p in pc["problems"][:10]))

    def test_G3_핵심반응을_자료에서_고른다(self):
        text = read(os.path.join(SCRIPTS, "build_integration.py"))
        self.assertIn("def pick_key_reactions", text)
        self.assertNotRegex(
            text, r'KEY_REACTIONS\s*=\s*\[\s*"X',
            "핵심 반응을 코드에 적어 두면 다른 물질에서 틀린다")

    def test_G4_선정_사유를_기록한다(self):
        d = load(os.path.join(ROOT, "results", "vortioxetine_full",
                              "integrated_analysis",
                              "integrated_results.json"))
        sel = d.get("key_reaction_selection")
        self.assertIsNotNone(sel, "어떤 기준으로 골랐는지 남아야 한다")
        self.assertEqual(len(sel["reactions"]),
                         len(sel["reason_by_reaction"]))
        for rid, why in sel["reason_by_reaction"].items():
            self.assertNotEqual(why, "사유 미기재",
                                "%s 의 선정 사유가 없다" % rid)

    def test_G5_경로_순위를_다시_매기지_않았다(self):
        """자료에서 고르더라도 Phase 2 가 정한 대표 경로를 따라야 한다."""
        p2 = load(os.path.join(ROOT, "results", "vortioxetine_full",
                               "route_analysis", "phase2_summary.json"))
        rep = p2["selected_primary_route"]["route_id"]
        routes = load(os.path.join(ROOT, "results", "vortioxetine_full",
                                   "route_analysis",
                                   "normalized_routes.json"))
        rlist = routes.get("routes", routes)
        reps = [r for r in rlist if r["route_id"] == rep]
        self.assertEqual(len(reps), 1)
        rxns = [s["reaction_id"] if isinstance(s, dict) else s
                for s in reps[0]["reactions"]]
        d = load(os.path.join(ROOT, "results", "vortioxetine_full",
                              "integrated_analysis",
                              "integrated_results.json"))
        picked = d["key_reaction_selection"]["reactions"]
        self.assertTrue(
            set(rxns) & set(picked),
            "대표 경로의 반응이 비교 대상에 없다. 순위가 바뀌었는지 본다")


class EnvironmentReproducibility(unittest.TestCase):

    def test_E1_환경_잠금_파일이_있다(self):
        d = os.path.join(ROOT, "environments")
        files = [f for f in os.listdir(d) if f.endswith(".requirements.txt")]
        self.assertGreaterEqual(len(files), 6)

    def test_E2_synthex_는_uv_로_재현한다고_적었다(self):
        """pip freeze 로는 재현되지 않는다. 사실대로 적어야 한다."""
        t = read(os.path.join(ROOT, "environments",
                              "synthex.requirements.txt"))
        self.assertIn("uv", t)
        self.assertIn("uv.lock", t)

    def test_E3_mopac_단계는_python_있는_환경에서_돈다(self):
        """micromamba env 'mopac' 에는 python.exe 가 없다."""
        t = read(os.path.join(SCRIPTS, "run_pipeline.py"))
        m = re.search(r'\("mopac",\s*"([a-z0-9]+)"', t)
        self.assertIsNotNone(m)
        self.assertNotEqual(m.group(1), "mopac",
                            "mopac env 에는 python.exe 가 없다")

    def test_E4_env_예시에_실제_키가_없다(self):
        t = read(os.path.join(ROOT, ".env.example"))
        for line in t.splitlines():
            if "=" in line and not line.strip().startswith("#"):
                key, _, val = line.partition("=")
                if "KEY" in key.upper() or "TOKEN" in key.upper():
                    self.assertEqual(
                        val.strip(), "",
                        "%s 에 값이 적혀 있다. 저장소에 올라간다" % key)


class ReportReadiness(unittest.TestCase):

    def setUp(self):
        self.d = os.path.join(ROOT, "results", "vortioxetine_full",
                              "integrated_analysis")

    def test_R1_변환기가_있다(self):
        self.assertTrue(os.path.isfile(
            os.path.join(SCRIPTS, "md_to_docx.py")))
        self.assertTrue(os.path.isfile(
            os.path.join(SCRIPTS, "check_pages.py")))

    @staticmethod
    def _converter_paths():
        return (os.path.join(SCRIPTS, "md_to_docx.py"),
                os.path.join(ROOT, "ai_synthesis_final_project_example",
                             "ai_synthesis_final_project_example", "skill",
                             "synthesis-report", "scripts", "md_to_docx.py"))

    def test_R2_예제_원본_변환기는_건드리지_않았다(self):
        """교수님 예제 안의 변환기는 바이트 그대로여야 한다.

        skill/ 안의 사본은 쪽수를 20쪽에 맞추려고 간격과 여백을 고쳤다.
        원본은 동결 기준에 들어 있고 그대로 둔다.
        """
        import hashlib
        _, theirs_path = self._converter_paths()
        theirs = open(theirs_path, "rb").read()
        self.assertEqual(
            hashlib.sha256(theirs).hexdigest(),
            "288dea406a7145313fc5206b21d350b46cdd20b214fecce2a816efe653d81ba3",
            "교수님 예제의 md_to_docx.py 가 바뀌었다")

    def test_R2b_사본은_기록된_서식_값만_다르다(self):
        """사본과 원본의 차이가 reuse_log 에 적은 것뿐인지 본다.

        글을 뽑아내는 논리(표·그림·제목 처리)는 같아야 한다. 다른 곳이
        생기면 이 시험이 잡는다.
        """
        mine_path, theirs_path = self._converter_paths()
        mine = io.open(mine_path, encoding="utf-8").read()
        theirs = io.open(theirs_path, encoding="utf-8").read()

        # 사본 끝에 붙인 기록은 떼고 견준다.
        mark = "# --- 서식에 관한 기록"
        self.assertIn(mark, mine, "사본에 서식 기록이 없다")
        stripped = mine.split(mark)[0].rstrip() + "\n"

        # 적어 둔 서식 값만 되돌린다.
        for now, was in (
                ("line_spacing = 1.08", "line_spacing = 1.15"),
                ("normal.paragraph_format.space_after = Pt(2)",
                 "normal.paragraph_format.space_after = Pt(5)"),
                ('Pt(7 if name != "Title" else 0)',
                 'Pt(14 if name != "Title" else 0)'),
                ("st.paragraph_format.space_after = Pt(4)",
                 "st.paragraph_format.space_after = Pt(6)"),
                ("sec.left_margin = sec.right_margin = Cm(2.0)",
                 "sec.left_margin = sec.right_margin = Cm(2.2)"),
                ("    # keep_intro_with_next(doc)  # 쪽 낭비 때문에 껐다."
                 " 아래 주석 참조.",
                 "    keep_intro_with_next(doc)")):
            self.assertIn(now, stripped, "사본에 %r 이 없다" % now)
            stripped = stripped.replace(now, was)

        # 글자 크기를 한 곳에서 정하도록 상수로 뺐다. 견줄 때는 원본의
        # 숫자 표기로 되돌린다.
        head = stripped.find("# 본문 글자 크기(pt)")
        tail = stripped.find("def setup(doc):")
        self.assertNotEqual(head, -1, "사본에 글자 크기 상수가 없다")
        stripped = stripped[:head] + stripped[tail:]
        for now, was in (
                ("normal.font.size = Pt(BODY_PT)",
                 "normal.font.size = Pt(10)"),
                ('for name, size, color in (("Title", TITLE_PT, NAVY),\n'
                 '                              ("Heading 1", H1_PT, TEAL),\n'
                 '                              ("Heading 2", H2_PT, NAVY)):',
                 'for name, size, color in (("Title", 20, NAVY),'
                 ' ("Heading 1", 14, TEAL), ("Heading 2", 11.5, NAVY)):'),
                ("add_runs(cell.paragraphs[0], h, size=TABLE_HEAD_PT,\n"
                 "                 bold=True)",
                 "add_runs(cell.paragraphs[0], h, size=9, bold=True)"),
                ("add_runs(par, line.strip(), size=TABLE_PT)",
                 "add_runs(par, line.strip(), size=9)"),
                # 표가 쪽을 넘어갈 수 있게 바꿨다. 원본은 머리글을 뺀
                # 모든 행을 다음 행에 붙여 표 전체를 한 덩어리로 묶는다.
                ("""        trpr = row._tr.get_or_add_trPr()
        # 한 행이 쪽 경계에서 반으로 갈리지는 않게 한다.
        trpr.append(OxmlElement("w:cantSplit"))
        if ri == 0:
            # 머리글은 표가 쪽을 넘어갈 때마다 다시 찍는다. 그래야
            # 둘째 쪽에서도 어느 열이 무엇인지 알 수 있다.
            trpr.append(OxmlElement("w:tblHeader"))
""",
                 """        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
"""),
                ("""                # 머리글만 다음 행과 붙여 둔다. 예전에는 마지막 행을
                # 뺀 모든 행에 이것을 걸었는데, 그러면 표 전체가 한
                # 덩어리가 되어 남은 공간에 못 들어갈 때 통째로 다음
                # 쪽으로 밀렸다. 그 탓에 앞쪽에 반 쪽 넘게 비는 일이
                # 생겼다. 머리글이 반복되므로 갈려도 읽을 수 있다.
                if ri == 0:""",
                 "                if ri < len(table.rows) - 1:"),
                ("r.font.size, r.bold = Pt(CAPTION_PT), True",
                 "r.font.size, r.bold = Pt(9.5), True")):
            self.assertIn(now, stripped, "사본에 %r 이 없다" % now)
            stripped = stripped.replace(now, was)

        self.assertEqual(stripped, theirs,
                         "서식 값 말고 다른 곳이 바뀌었다. reuse_log 를 "
                         "고치거나 되돌려라.")

    def test_R2c_본문_글자_크기는_11pt_로_고정이다(self):
        """글자를 작게 만들어 쪽수를 줄이지 않았는지 본다.

        본문 11pt 는 사용자가 정한 값이다. 쪽수가 넘치면 글자 크기가
        아니라 본문 내용을 줄인다. 그래서 여기서 값을 못 박는다.
        """
        mine_path, _ = self._converter_paths()
        mine = io.open(mine_path, encoding="utf-8").read()
        self.assertIn("BODY_PT = 11.0", mine, "본문 글자 크기가 11pt 가 아니다")
        self.assertIn("normal.font.size = Pt(BODY_PT)", mine,
                      "본문이 BODY_PT 를 쓰지 않는다")
        self.assertIn("sec.top_margin = sec.bottom_margin = Cm(1.8)", mine,
                      "위아래 여백이 바뀌었다")

        import importlib.util
        spec = importlib.util.spec_from_file_location("_conv", mine_path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        self.assertEqual(m.BODY_PT, 11.0)
        # 표와 설명 글은 본문보다 작고, 제목은 본문보다 커야 한다.
        for name in ("CAPTION_PT", "TABLE_PT", "TABLE_HEAD_PT"):
            v = getattr(m, name)
            self.assertLess(v, m.BODY_PT, "%s 가 본문보다 작지 않다" % name)
            self.assertGreaterEqual(v, m.BODY_PT - 2.0,
                                    "%s 가 본문보다 너무 작다" % name)
        self.assertLess(m.BODY_PT, m.H2_PT, "Heading 2 가 본문보다 작다")
        self.assertLess(m.H2_PT, m.H1_PT, "Heading 1 이 Heading 2 보다 작다")
        self.assertLess(m.H1_PT, m.TITLE_PT, "Title 이 Heading 1 보다 작다")

    def test_R3_지시문이_본문을_담지_않는다(self):
        r = load(os.path.join(self.d, "report_generation_readiness.json"))
        self.assertFalse(r["written_by_coding_agent"])
        self.assertEqual(r["writer"], "Solar Pro4")

    def test_R4_지시문이_쓸_수_있는_수치를_담는다(self):
        p = os.path.join(self.d, "solar_pro4_report_prompt.md")
        t = read(p)
        ev = load(os.path.join(self.d, "report_evidence.json"))
        items = ev["evidence"] if isinstance(ev, dict) else ev
        for e in items:
            self.assertIn(e["evidence_id"], t,
                          "%s 가 지시문에 없다" % e["evidence_id"])

    def test_R5_지시문이_한계를_담는다(self):
        t = read(os.path.join(self.d, "solar_pro4_report_prompt.md"))
        lim = load(os.path.join(self.d, "limitations_summary.json"))
        for l in lim["items"]:
            self.assertIn(l["statement"][:30], t,
                          "한계 %s 가 지시문에 없다" % l["id"])

    def test_R6_쪽수는_변환_뒤에_센다(self):
        t = read(os.path.join(SCRIPTS, "check_pages.py"))
        self.assertIn("pdf_pages", t, "PDF 쪽수가 가장 정확하다")
        self.assertIn("정확하지 않다", t,
                      "어림값을 정확한 값처럼 쓰면 안 된다")

    def test_R7_캡션이_어느_물질_것인지_적혀_있다(self):
        fm = load(os.path.join(self.d, "figure_manifest.json"))
        self.assertIn("captions_written_for", fm)
        self.assertTrue(fm["captions_match_analyzed_substance"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
