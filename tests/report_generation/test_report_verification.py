# -*- coding: utf-8 -*-
"""보고서 검증 도구가 제 일을 하는지 본다.

이 시험은 Solar Pro4 가 쓴 보고서가 아직 없어도 돌아간다. 검사기 자체를
검사한다.
"""
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
S = os.path.join(ROOT, "skill", "synthesis-report", "scripts")
RESULTS_REL = "results/vortioxetine_full"
V = os.path.join(ROOT, *RESULTS_REL.split("/"))


def run(args, **kw):
    r = subprocess.run([sys.executable] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace",
                       cwd=ROOT, **kw)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


class 근거오염(unittest.TestCase):
    """검사기가 자기 출력을 근거로 인정하면 안 된다.

    실제로 있었던 일이다. 첫 실행에서 근거 없는 수치 22건을 찾아내
    그 목록을 results 안에 적었더니, 두 번째 실행이 그 목록을 근거로
    읽어 0건으로 통과시켰다. 틀린 보고서가 재실행만으로 합격한다.
    """

    def test_X1_같은_입력에_같은_결과가_나온다(self):
        rep = os.path.join(ROOT, "ai_synthesis_final_project_example",
                           "ai_synthesis_final_project_example", "report",
                           "report.md")
        if not os.path.isfile(rep):
            self.skipTest("예제 보고서가 없다")
        seen = []
        for _ in range(2):
            rc, out = run([os.path.join(S, "check_numbers.py"),
                           "--report", rep, "--dir", RESULTS_REL])
            m = re.search(r"근거를 찾지 못한 수치 (\d+)개", out)
            self.assertIsNotNone(m, "검사기 출력 형식이 바뀌었다")
            seen.append(int(m.group(1)))
        self.assertEqual(seen[0], seen[1],
                         "두 번 돌렸더니 결과가 달라졌다. 검사기가 "
                         "자기 출력을 근거로 읽고 있다")

    def test_X2_검사_출력_폴더를_근거에서_뺐다(self):
        src = io.open(os.path.join(S, "check_numbers.py"),
                      encoding="utf-8").read()
        self.assertIn("EXCLUDED_DIRS", src,
                      "근거 수집에서 뺄 폴더 목록이 없다")
        self.assertIn("report_generation", src,
                      "report_generation 을 근거에서 빼야 한다")

    def test_X3_심어_놓은_오염원을_근거로_읽지_않는다(self):
        """report_generation 안에 가짜 수치를 두고 통과하는지 본다."""
        probe = "918273.6455"
        vdir = os.path.join(V, "report_generation", "validation")
        os.makedirs(vdir, exist_ok=True)
        bait = os.path.join(vdir, "_오염시험.txt")
        rep = None
        try:
            io.open(bait, "w", encoding="utf-8").write(
                "가짜 근거 %s\n" % probe)
            fd, rep = tempfile.mkstemp(suffix=".md", text=True)
            os.close(fd)
            io.open(rep, "w", encoding="utf-8").write(
                "# 시험\n\n측정값은 %s 이다.\n" % probe)
            rc, out = run([os.path.join(S, "check_numbers.py"),
                           "--report", rep, "--dir", RESULTS_REL])
            self.assertIn(probe, out,
                          "report_generation 에 심어 둔 수치를 근거로 "
                          "인정했다. 되먹임이 막히지 않았다")
        finally:
            for p in (bait, rep):
                if p and os.path.isfile(p):
                    os.remove(p)


class 검증도구(unittest.TestCase):
    def test_Y1_필요한_스크립트가_모두_있다(self):
        for name in ("verify_report.py", "check_numbers.py", "check_pages.py",
                     "md_to_docx.py", "docx_to_pdf.ps1",
                     "build_opencode_package.py", "build_report_prompt.py"):
            self.assertTrue(os.path.isfile(os.path.join(S, name)),
                            "%s 가 없다" % name)

    def test_Y2_검증기는_본문을_고치지_않는다(self):
        src = io.open(os.path.join(S, "verify_report.py"),
                      encoding="utf-8").read()
        self.assertIn("본문을 고치지 않는다", src)
        # 보고서 파일에 쓰기를 하면 안 된다. 복사만 허용한다.
        for bad in ('open(a.report, "w"', "open(a.report, 'w'",
                    'open(md_final, "w"'):
            self.assertNotIn(bad, src,
                             "검증기가 보고서를 덮어쓰려 한다: %s" % bad)

    def test_Y3_합친_입력에_SKILL_전문이_들어간다(self):
        p = os.path.join(V, "report_generation", "solar_pro4_full_prompt.md")
        if not os.path.isfile(p):
            self.skipTest("합친 입력이 아직 없다")
        full = io.open(p, encoding="utf-8").read()
        skill = io.open(os.path.join(ROOT, "skill", "synthesis-report",
                                     "SKILL.md"), encoding="utf-8").read()
        # 요약이 아니라 전문이어야 한다.
        self.assertIn(skill.strip()[:400], full,
                      "SKILL.md 앞부분이 그대로 들어 있지 않다")
        self.assertIn(skill.strip()[-400:], full,
                      "SKILL.md 뒷부분이 잘렸다. 전문이 아니다")

    def test_Y4_입력_매니페스트가_작성자를_분명히_한다(self):
        p = os.path.join(V, "report_generation", "input_manifest.json")
        if not os.path.isfile(p):
            self.skipTest("매니페스트가 아직 없다")
        d = json.load(io.open(p, encoding="utf-8"))
        self.assertFalse(d["written_by_coding_agent"],
                         "본문은 코딩 에이전트가 쓰지 않는다")

    def test_Y5_쪽수는_Word_가_센_값을_먼저_믿는다(self):
        src = io.open(os.path.join(S, "check_pages.py"),
                      encoding="utf-8").read()
        self.assertIn("--word-pages", src)
        self.assertIn("가장 정확", src)


class 보고서구성(unittest.TestCase):
    def test_Z1_구성은_열세_절_열아홉_쪽이다(self):
        p = os.path.join(V, "integrated_analysis", "report_outline.json")
        o = json.load(io.open(p, encoding="utf-8"))
        self.assertEqual(len(o["sections"]), 13)
        self.assertEqual(o["planned_pages"], 19)
        self.assertLessEqual(o["planned_pages"], o["target_pages"])
        self.assertGreaterEqual(o["planned_pages"], 17,
                               "17~19쪽이 목표다")

    def test_Z2_그림_아홉개와_표_다섯개가_지시문에_들어간다(self):
        p = os.path.join(V, "integrated_analysis",
                         "solar_pro4_report_prompt.md")
        t = io.open(p, encoding="utf-8").read()
        for i in range(1, 10):
            self.assertIn("F%d" % i, t, "그림 F%d 가 지시문에 없다" % i)
        for i in range(1, 6):
            self.assertIn("T%d" % i, t, "표 T%d 가 지시문에 없다" % i)

    def test_Z3_지시문이_실제_그림_경로를_준다(self):
        p = os.path.join(V, "integrated_analysis",
                         "solar_pro4_report_prompt.md")
        t = io.open(p, encoding="utf-8").read()
        fm = json.load(io.open(os.path.join(V, "integrated_analysis",
                                            "figure_manifest.json"),
                               encoding="utf-8"))
        for f in fm["figures"]:
            self.assertIn(f["image_path"], t,
                          "%s 의 파일 경로가 지시문에 없다" % f["figure_id"])
            self.assertTrue(
                os.path.isfile(os.path.join(ROOT, *f["image_path"].split("/"))),
                "%s 파일이 실제로 없다" % f["figure_id"])


class 그림번호(unittest.TestCase):
    """그림 번호가 나오는 차례와 맞는지 검사기가 잡아야 한다.

    한 번 놓쳤다. 4절에서 그림 3이 그림 2보다 먼저 나왔는데, 번호만
    보면 틀린 데가 없어 보여 Word 로 쪽을 재 보기 전까지 몰랐다.
    """

    def setUp(self):
        sys.path.insert(0, S)
        import verify_report
        self.vr = verify_report
        self.d = tempfile.mkdtemp()
        self.fig = os.path.join(self.d, "figures")
        os.makedirs(self.fig)
        for n in ("a.png", "b.png", "c.png"):
            io.open(os.path.join(self.fig, n), "w").write("x")

    def _check(self, body):
        rp = os.path.join(self.d, "r.md")
        io.open(rp, "w", encoding="utf-8", newline="\n").write(body)
        return self.vr.check_images(rp, self.d, self.d)

    def test_T1_차례가_맞으면_통과한다(self):
        r = self._check(
            "![그림 1. 가](figures/a.png)\n\n![그림 2. 나](figures/b.png)\n")
        self.assertEqual(r["numbers_out_of_order"], [])
        self.assertEqual(r["numbers_duplicated"], [])

    def test_T2_뒤집힌_번호를_잡는다(self):
        r = self._check(
            "![그림 2. 가](figures/a.png)\n\n![그림 1. 나](figures/b.png)\n")
        got = {(o["shown"], o["expected"], o["file"])
               for o in r["numbers_out_of_order"]}
        self.assertEqual(got, {(2, 1, "a.png"), (1, 2, "b.png")})

    def test_T3_겹치는_번호를_잡는다(self):
        """번호로 찾아 차례로 바꾸면 둘 다 3이 되는 일이 있다."""
        r = self._check(
            "![그림 3. 가](figures/a.png)\n\n![그림 3. 나](figures/b.png)\n")
        self.assertEqual(r["numbers_duplicated"], [3])

    def test_T4_번호_없는_설명을_잡는다(self):
        r = self._check("![분포도](figures/a.png)\n")
        self.assertEqual(r["captions_without_number"], ["a.png"])

    def test_T5_실제_보고서의_번호가_차례대로다(self):
        rep = os.path.join(ROOT, "report", "vortioxetine_synthesis_report.md")
        if not os.path.isfile(rep):
            self.skipTest("보고서가 아직 없다")
        r = self.vr.check_images(rep, ROOT,
                                 os.path.join(V, "integrated_analysis"))
        self.assertEqual(r["numbers_out_of_order"], [],
                         "그림 번호가 나오는 차례와 어긋난다")
        self.assertEqual(r["numbers_duplicated"], [])
        self.assertEqual(r["captions_without_number"], [])


class 참고문헌등록부(unittest.TestCase):
    """확인된 문헌을 '등록부에 없다' 고 하면 안 된다.

    실제로 있었던 일이다. 검사기가 열 이름을 'doi', 'patent_number' 로
    고정해 두었는데 등록부의 실제 열 이름은 'doi_or_patent_number' 였다.
    그래서 식별자 11개를 0개로 읽었고, 원문까지 확인한 문헌 11건이
    전부 '등록부에 없음' 으로 찍혔다. 날조를 잡으려던 검사가
    모두 날조라고 말했다.
    """

    def _check(self, csv_text, report_text):
        sys.path.insert(0, S)
        try:
            import importlib
            vr = importlib.import_module("verify_report")
            importlib.reload(vr)
        finally:
            sys.path.pop(0)
        d = tempfile.mkdtemp()
        ev = os.path.join(d, "literature_validation", "evidence")
        os.makedirs(ev)
        io.open(os.path.join(ev, "literature_registry.csv"), "w",
                encoding="utf-8", newline="").write(csv_text)
        rep = os.path.join(d, "report.md")
        io.open(rep, "w", encoding="utf-8", newline="").write(report_text)
        return vr.check_references(rep, d, d)

    def test_W1_열_이름이_달라도_식별자를_읽는다(self):
        """doi_or_patent_number 도 식별자 열로 본다."""
        csv_text = ("evidence_id,source_type,doi_or_patent_number,title\n"
                    "L01,patent,WO2007144005A1,예시 특허\n"
                    "L02,article,10.1021/jm101459g,예시 논문\n")
        r = self._check(csv_text, "WO2007144005A1 와 10.1021/jm101459g 를 확인했다.\n")
        self.assertEqual(r["registry_identifiers"], 2,
                         "등록부 식별자를 못 읽었다")
        self.assertEqual(r["dois_not_in_registry"], [])
        self.assertEqual(r["patents_not_in_registry"], [])
        self.assertEqual(r["verdict"], "확인됨")

    def test_W2_등록부에_없는_것은_여전히_걸러낸다(self):
        """느슨해졌는지 본다. 없는 식별자는 걸려야 한다."""
        csv_text = ("evidence_id,doi_or_patent_number,title\n"
                    "L01,WO2007144005A1,예시 특허\n")
        r = self._check(csv_text, "US1234567B2 와 10.9999/없는것 을 적었다.\n")
        self.assertIn("US1234567B2", r["patents_not_in_registry"],
                      "등록부에 없는 특허를 통과시켰다")
        self.assertEqual(r["verdict"], "등록부에 없는 식별자가 있다")

    def test_W3_패밀리_이름은_식별자로_쓰지_않는다(self):
        """patent_family_identifier 에는 식별자가 아니라 패밀리 이름이 들어있다."""
        csv_text = ("evidence_id,doi_or_patent_number,patent_family_identifier,title\n"
                    "L01,WO2007144005A1,FAM-LUNDBECK-2006,예시\n")
        r = self._check(csv_text, "WO2007144005A1\n")
        self.assertEqual(r["registry_identifiers"], 1,
                         "패밀리 이름까지 식별자로 셌다")

    def test_W4_실제_등록부를_읽어낸다(self):
        """시험용 가짜 파일이 아니라 이 과제의 등록부를 본다."""
        reg = os.path.join(V, "literature_validation", "evidence",
                           "literature_registry.csv")
        if not os.path.isfile(reg):
            self.skipTest("등록부가 없다")
        sys.path.insert(0, S)
        try:
            import importlib
            vr = importlib.import_module("verify_report")
            importlib.reload(vr)
        finally:
            sys.path.pop(0)
        rep = os.path.join(V, "report_generation", "raw",
                           "solar_pro4_part1_sections_1_10.md")
        if not os.path.isfile(rep):
            self.skipTest("본문이 없다")
        r = vr.check_references(rep, ROOT, V)
        self.assertGreaterEqual(r["registry_identifiers"], 10,
                                "등록부 식별자를 못 읽었다")


class 합치기(unittest.TestCase):
    """절을 덮어쓸 때 옆 절이 사라지면 안 된다.

    실제로 그럴 뻔했다. 2차 실행에서 모델이 11·12·13절을 section_11.md
    한 파일에 썼다. 3차에서 11절만 그 파일에 다시 쓰면 12·13절이 통째로
    사라진다. 보존본을 모두 밑에 깔아야 한다.
    """

    def _raw(self, files):
        d = tempfile.mkdtemp()
        raw = os.path.join(d, "results", "vortioxetine_full",
                           "report_generation", "raw")
        os.makedirs(raw)
        for name, body in files.items():
            io.open(os.path.join(raw, name), "w", encoding="utf-8",
                    newline="\n").write(body)
        return d

    def test_V1_한_파일에_여러_절이_있어도_제자리에_들어간다(self):
        d = self._raw({
            "solar_pro4_part1_sections_1_10.md": "## 1. 하나\n\n가\n",
            "solar_pro4_part2_sections_11_13.md":
                "## 11. 열하나\n\n나\n\n## 12. 열둘\n\n다\n",
        })
        code, out = run([os.path.join(S, "assemble_report.py"), "--root", d])
        self.assertEqual(code, 0, out)
        for n in ("1절", "11절", "12절"):
            self.assertIn(n, out, "%s 가 안 들어갔다:\n%s" % (n, out))

    def test_V2_절_하나를_덮어써도_같은_파일의_다른_절이_남는다(self):
        """이것이 핵심이다. section_11.md 에 11절만 써도 12절은 남아야 한다."""
        d = self._raw({
            "solar_pro4_part2_sections_11_13.md":
                "## 11. 열하나\n\n옛글\n\n## 12. 열둘\n\n열둘 본문\n",
            "section_11.md": "## 11. 열하나\n\n줄여 쓴 글\n",
        })
        code, out = run([os.path.join(S, "assemble_report.py"), "--root", d])
        self.assertEqual(code, 0, out)
        rep = os.path.join(d, "report")
        md = [f for f in os.listdir(rep) if f.endswith(".md")][0]
        text = io.open(os.path.join(rep, md), encoding="utf-8").read()
        self.assertIn("줄여 쓴 글", text, "11절이 새 글로 안 바뀌었다")
        self.assertNotIn("옛글", text, "11절 옛 글이 남았다")
        self.assertIn("열둘 본문", text,
                      "12절이 사라졌다. 보존본을 밑에 깔지 않은 것이다")

    def _with_figure(self, body):
        """그림 파일이 실제로 있는 임시 저장소를 만든다."""
        d = self._raw({"solar_pro4_part1_sections_1_10.md": body})
        fig = os.path.join(d, "results", "vortioxetine_full",
                           "route_analysis", "figures")
        os.makedirs(fig)
        io.open(os.path.join(fig, "f1.png"), "w").write("x")
        return d

    def _report_text(self, d):
        rep = os.path.join(d, "report")
        md = [f for f in os.listdir(rep) if f.endswith(".md")][0]
        return io.open(os.path.join(rep, md), encoding="utf-8").read()

    def test_V4_그림_경로를_보고서_자리에_맞춘다(self):
        """report/ 안에서 열리려면 '../results/...' 여야 한다.

        실제 원고에서 9장 가운데 6장이 '../' 없이 저장돼 있었다.
        """
        d = self._with_figure(
            "## 1. 하나\n\n"
            "![그림 1. 가](results/vortioxetine_full/route_analysis/"
            "figures/f1.png){width=12}\n")
        code, out = run([os.path.join(S, "assemble_report.py"), "--root", d])
        self.assertEqual(code, 0, out)
        text = self._report_text(d)
        self.assertIn("(../results/vortioxetine_full/route_analysis/"
                      "figures/f1.png)", text, "경로를 안 고쳤다")

    def test_V5_없는_그림_경로는_손대지_않는다(self):
        """파일이 없으면 고치지 않는다. 검증기가 잡게 둔다."""
        d = self._raw({"solar_pro4_part1_sections_1_10.md":
                       "## 1. 하나\n\n![그림 1. 가](results/없는/것.png)\n"})
        run([os.path.join(S, "assemble_report.py"), "--root", d])
        self.assertIn("(results/없는/것.png)", self._report_text(d),
                      "없는 파일 경로를 건드렸다")

    def test_V6_그림_폭을_하나로_맞춘다(self):
        """폭은 쪽수에 직접 걸린다. 14cm 는 0.73쪽, 12cm 는 0.53쪽이었다."""
        d = self._with_figure(
            "## 1. 하나\n\n"
            "![그림 1. 가](../results/vortioxetine_full/route_analysis/"
            "figures/f1.png){width=14}\n")
        run([os.path.join(S, "assemble_report.py"), "--root", d])
        text = self._report_text(d)
        self.assertIn("{width=12}", text, "폭을 안 맞췄다")
        self.assertNotIn("{width=14}", text, "14cm 가 남았다")

    def test_V7_폭이_없던_그림에도_폭을_붙인다(self):
        """폭을 안 적으면 변환기 기본값 15cm 가 된다. 그러면 쪽수가 는다."""
        d = self._with_figure(
            "## 1. 하나\n\n"
            "![그림 1. 가](../results/vortioxetine_full/route_analysis/"
            "figures/f1.png)\n")
        run([os.path.join(S, "assemble_report.py"), "--root", d])
        self.assertIn("{width=12}", self._report_text(d),
                      "폭이 없는 그림에 폭을 안 붙였다")

    def test_V3_덮어쓴_절의_출처를_기록한다(self):
        d = self._raw({
            "solar_pro4_part2_sections_11_13.md":
                "## 11. 열하나\n\n옛글\n\n## 12. 열둘\n\n열둘 본문\n",
            "section_11.md": "## 11. 열하나\n\n줄여 쓴 글\n",
        })
        run([os.path.join(S, "assemble_report.py"), "--root", d])
        rec = json.load(io.open(
            os.path.join(d, "results", "vortioxetine_full",
                         "report_generation", "assembly_record.json"),
            encoding="utf-8"))
        self.assertFalse(rec.get("edited_by_coding_agent", True),
                         "본문을 고쳤다고 기록돼 있으면 안 된다")
        src = json.dumps(rec, ensure_ascii=False)
        self.assertIn("section_11.md", src)
        self.assertIn("solar_pro4_part2_sections_11_13.md", src)


class 중복찾기(unittest.TestCase):
    """같은 말을 두 번 한 문장을 찾아내야 한다.

    '줄여라' 는 통하지 않았다. 모델이 글자 수를 정확히 세서 보고하고도
    2자만 줄였다. 무엇을 뺄지 모르기 때문이다. 뺄 문장을 집어 줘야 한다.
    """

    def _fd(self):
        sys.path.insert(0, S)
        try:
            import importlib
            m = importlib.import_module("find_duplication")
            importlib.reload(m)
            return m
        finally:
            sys.path.pop(0)

    def test_U1_같은_문장을_찾는다(self):
        fd = self._fd()
        secs = {
            4: "## 4. 넷\n\n경로 순위는 Phase 2 결과 그대로이며 점수를 더하지 않았다.\n",
            11: "## 11. 열하나\n\n경로 순위는 Phase 2 결과 그대로이며 점수를 더하지 않았다.\n",
        }
        pairs = fd.find(secs, 0.62)
        self.assertEqual(len(pairs), 1, "같은 문장을 못 찾았다")
        self.assertEqual(pairs[0]["drop_section"], 11,
                         "11절 쪽을 빼야 한다. 거기가 모으는 자리다")
        self.assertEqual(pairs[0]["keep_section"], 4)

    def test_U2_다른_문장을_같다고_하지_않는다(self):
        fd = self._fd()
        secs = {
            4: "## 4. 넷\n\nAiZynthFinder는 고유 경로 359개를 내놓았고 전부 선형이었다.\n",
            5: "## 5. 다섯\n\nParrot은 조건 후보 5,355개를 내놓았고 문헌 확인은 0건이다.\n",
        }
        self.assertEqual(fd.find(secs, 0.62), [],
                         "뜻이 다른 문장을 같다고 했다")

    def test_U3_같은_절_안에서는_찾지_않는다(self):
        fd = self._fd()
        line = "경로 순위는 Phase 2 결과 그대로이며 점수를 더하지 않았다."
        secs = {4: "## 4. 넷\n\n%s\n\n%s\n" % (line, line)}
        self.assertEqual(fd.find(secs, 0.62), [],
                         "한 절 안의 되풀이는 이 도구가 볼 일이 아니다")

    def test_U4_짧은_문장은_세지_않는다(self):
        """짧은 문장은 우연히 닮는다. 25자 미만은 뺀다."""
        fd = self._fd()
        secs = {4: "## 4. 넷\n\n값이 없다.\n", 5: "## 5. 다섯\n\n값이 없다.\n"}
        self.assertEqual(fd.find(secs, 0.62), [])

    def test_U5_본문을_고치지_않는다(self):
        src = io.open(os.path.join(S, "find_duplication.py"),
                      encoding="utf-8").read()
        self.assertIn("본문을 고치지 않는다", src)
        for bad in ('"w"', "'w'"):
            # 기록 파일(--json) 말고 보고서를 여는 곳이 없어야 한다
            self.assertNotIn("open(path, %s" % bad, src,
                             "보고서를 쓰기로 연다")


if __name__ == "__main__":
    unittest.main(verbosity=2)
