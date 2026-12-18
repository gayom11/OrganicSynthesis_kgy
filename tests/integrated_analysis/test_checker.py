# -*- coding: utf-8 -*-
"""check_numbers.py 가 실제로 잘못된 문장을 잡는지 본다.

검사기를 고칠 때 조용히 꺼지는 일을 막는다. 일부러 틀리게 쓴 보고서와
올바르게 쓴 보고서를 같이 돌려, 잡아야 할 것을 잡고 멀쩡한 문장을
잡지 않는지 확인한다.
"""

import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
FIX = os.path.join(ROOT, "tests", "fixtures")
CHECKER = os.path.join(ROOT, "skill", "synthesis-report", "scripts",
                       "check_numbers.py")
RESULTS = os.path.join(ROOT, "results", "vortioxetine_full")


def run(report):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, CHECKER, "--report", report,
                        "--dir", RESULTS],
                       capture_output=True, text=True, encoding="utf-8",
                       env=env)
    m = re.search(r"수치의 뜻을 잘못 쓴 문장 (\d+)개", p.stdout or "")
    return int(m.group(1)) if m else -1


class H_검사기자체시험(unittest.TestCase):

    def test_H1_Phase7_나쁜_보고서_열두문장을_잡는다(self):
        self.assertEqual(run(os.path.join(FIX, "report_bad_phase7.md")), 12)

    def test_H2_Phase7_좋은_보고서는_오탐이_없다(self):
        self.assertEqual(run(os.path.join(FIX, "report_good_phase7.md")), 0)

    def test_H3_Phase8_10_나쁜_보고서_열세문장을_잡는다(self):
        self.assertEqual(run(os.path.join(FIX, "report_bad_phase8_10.md")), 13)

    def test_H4_Phase8_10_좋은_보고서는_오탐이_없다(self):
        self.assertEqual(run(os.path.join(FIX, "report_good_phase8_10.md")), 0)

    def test_H5_Phase8_9_10_요약문서가_모두_통과한다(self):
        for name in ("phase8_summary", "phase8_limitations",
                     "phase9_summary", "phase9_limitations",
                     "phase10_summary", "phase10_limitations"):
            path = os.path.join(ROOT, "docs", name + ".md")
            self.assertEqual(run(path), 0, "%s 에서 의미 오류가 나왔다" % name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
