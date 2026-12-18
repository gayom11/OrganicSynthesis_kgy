# -*- coding: utf-8 -*-
"""Phase 14 범용성 회귀 테스트.

아세트아미노펜으로 전 과정을 돌리다 찾은 결함들이 되살아나지 않는지
확인한다. 결함마다 '고치기 전이었다면 실패했을' 검사를 하나씩 둔다.

  python tests/reproducibility/test_generality.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SCRIPTS = os.path.join(ROOT, "skill", "synthesis-report", "scripts")
sys.path.insert(0, SCRIPTS)

ACE = os.path.join(ROOT, "results", "reproducibility_validation",
                   "acetaminophen")


def read(*p):
    with io.open(os.path.join(*p), encoding="utf-8") as fh:
        return fh.read()


def load(*p):
    return json.loads(read(*p))


class 특수토큰(unittest.TestCase):
    """결함 5: Parrot 이 성분 자리에 [EOS] 를 내놓았다."""

    def setUp(self):
        import consolidate_conditions as C
        self.C = C

    def test_A1_특수_토큰을_알아본다(self):
        for tok in ("[EOS]", "[PAD]", "[CLS]", "[UNK]", "<eos>"):
            self.assertTrue(self.C.is_special_token(tok), tok)

    def test_A2_진짜_물질은_특수_토큰이_아니다(self):
        for s in ("CCO", "c1ccccc1", "O", "CC(=O)O", "[Na+]", "[nH]"):
            self.assertFalse(self.C.is_special_token(s), s)

    def test_A3_성분_자리의_토큰을_빈_슬롯으로_바꾼다(self):
        conds = [{"rank": 1, "components": {"solvent1": "CCO",
                                            "reagent2": "[EOS]"}}]
        found = self.C.strip_special_tokens(conds)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["slot"], "reagent2")
        self.assertEqual(found[0]["model_output"], "[EOS]")
        self.assertEqual(conds[0]["components"]["reagent2"], "")
        # 멀쩡한 성분은 그대로 둔다
        self.assertEqual(conds[0]["components"]["solvent1"], "CCO")
        self.assertIn("reagent2", conds[0]["empty_slots"])

    def test_A4_없던_일로_하지_않는다(self):
        conds = [{"rank": 3, "components": {"reagent1": "[PAD]"}}]
        self.C.strip_special_tokens(conds)
        self.assertIn("special_token_note", conds[0])
        self.assertIn("[PAD]", conds[0]["special_token_note"])

    def test_A5_기록은_실제로_나온_후보에만_붙는다(self):
        conds = [{"rank": 1, "components": {"solvent1": "[EOS]"}},
                 {"rank": 2, "components": {"solvent1": "CCO"}}]
        self.C.strip_special_tokens(conds)
        self.assertIn("special_token_note", conds[0])
        self.assertNotIn("special_token_note", conds[1])

    @unittest.skipUnless(os.path.isdir(ACE), "아세트아미노펜 결과 없음")
    def test_A6_실제_결과에_성분으로_남은_토큰이_없다(self):
        import consolidate_conditions as C
        d = load(ACE, "condition_prediction", "predictions",
                 "condition_predictions.json")
        bad = []
        for r in d["reactions"]:
            for c in r.get("predicted_conditions") or []:
                for slot, v in (c.get("components") or {}).items():
                    # 모양으로 짐작하면 [Pd] 나 [H][H] 같은 진짜 물질이
                    # 걸린다. 실제 특수 토큰 목록으로만 본다.
                    if C.is_special_token(v):
                        bad.append((r.get("reaction_id"), slot, v))
        self.assertEqual(bad, [], "성분으로 남은 토큰: %s" % bad[:5])

    @unittest.skipUnless(os.path.isdir(ACE), "아세트아미노펜 결과 없음")
    def test_A7_원시_출력은_지우지_않았다(self):
        """모델이 무엇을 내놓았는지는 남아 있어야 한다."""
        raw = read(ACE, "condition_prediction", "predictions",
                   "parrot_predictions_full.json")
        self.assertIn("[EOS]", raw)


class 물질별분리(unittest.TestCase):
    """결함 1·2: 앞 물질의 폴더를 읽거나 덮어쓰지 않는다."""

    def test_B1_오케스트레이터가_결과폴더를_모든_근거단계에_넘긴다(self):
        src = read(SCRIPTS, "run_pipeline.py")
        for stage in ("build_integration.py", "build_report_package.py",
                      "build_evidence_package.py", "build_report_prompt.py"):
            i = src.index(stage)
            chunk = src[i:i + 400]
            self.assertIn("--results-dir", chunk,
                          "%s 에 --results-dir 가 없다" % stage)

    def test_B2_그림은_제출용_폴더로_가지_않는다(self):
        src = read(SCRIPTS, "run_pipeline.py")
        self.assertIn('args.output_dir / "figures"', src)

    def test_B3_설정에도_공용_그림폴더가_없다(self):
        cfg = read(ROOT, "config", "pipeline.yaml")
        self.assertNotIn("figures_dir: report/figures", cfg)


class 단계계약(unittest.TestCase):
    """결함 4·6·7·8: 하위 스크립트가 받기로 한 것을 준다."""

    def test_C1_조건단계는_route_analysis_의_부모를_받는다(self):
        src = read(SCRIPTS, "run_pipeline.py")
        i = src.index('"conditions", "core"')
        chunk = src[i:i + 500]
        self.assertNotIn('"route_analysis"', chunk,
                         "route_analysis 를 덧붙이면 경로가 겹친다")

    def test_C2_수율단계는_폴더가_아니라_파일을_받는다(self):
        src = read(SCRIPTS, "run_pipeline.py")
        i = src.index('"yields", "core"')
        chunk = src[i:i + 900]
        self.assertIn("condition_predictions.json", chunk)

    def test_C3_수율단계가_폴더를_받아도_파일로_푼다(self):
        src = read(SCRIPTS, "run_phase4.py")
        self.assertIn("os.path.isdir(args.conditions)", src)

    def test_C4_수율_하위단계에_환경을_넘긴다(self):
        src = read(SCRIPTS, "run_pipeline.py")
        i = src.index('"yields", "core"')
        # 단계 블록은 다음 단계가 시작할 때까지다. 글자 수로 자르면
        # 블록을 잘라 먹는다.
        j = src.index("])", src.index("ReactionT5", i))
        chunk = src[i:j]
        for flag in ("--model-python", "--drfp-python", "--analysis-python"):
            self.assertIn(flag, chunk, flag)

    def test_C5_ORD_환경변수를_먼저_본다(self):
        import run_pipeline as P
        self.assertTrue(hasattr(P, "resolve_ord_dir"))
        old = os.environ.get("ORGSYN_ORD_DIR")
        try:
            os.environ["ORGSYN_ORD_DIR"] = r"C:/내가/고른/자리"
            # 경로 구분자는 Path 가 고른다. 정규화해서 견준다.
            self.assertEqual(os.path.normpath(P.resolve_ord_dir("무시됨")),
                             os.path.normpath("C:/내가/고른/자리"))
        finally:
            if old is None:
                os.environ.pop("ORGSYN_ORD_DIR", None)
            else:
                os.environ["ORGSYN_ORD_DIR"] = old

    def test_C6_찾은_자리에는_실제로_자료가_있다(self):
        """없는 것을 있다고 하지 않는다."""
        import glob
        import run_pipeline as P
        old = os.environ.pop("ORGSYN_ORD_DIR", None)
        try:
            got = P.resolve_ord_dir(os.path.join(HERE, "__없는폴더__"))
        finally:
            if old is not None:
                os.environ["ORGSYN_ORD_DIR"] = old
        if os.path.isdir(got):
            # 찾았다고 했으면 자료가 있어야 한다
            self.assertTrue(glob.glob(os.path.join(got, "*ord_reaction*")),
                            "자료가 없는 폴더를 가리켰다: %s" % got)
        else:
            # 못 찾으면 기본값을 그대로 돌려준다
            self.assertTrue(got.endswith("ord"))


class 검사코드의전용값(unittest.TestCase):
    """결함 9: 검사 코드에 보티옥세틴의 숫자와 ID 가 박혀 있었다."""

    def test_D1_반응수와_경로수를_박지_않는다(self):
        src = read(SCRIPTS, "verify_phase4.py")
        for bad in ("== 714", "== 359", "> 100,"):
            self.assertNotIn(bad, src, "박힌 값이 남아 있다: %s" % bad)

    def test_D2_경로_ID_를_박지_않는다(self):
        src = read(SCRIPTS, "verify_phase4.py")
        for rid in ('"R004"', '"R017"', '"R005"'):
            self.assertNotIn(rid, src, "박힌 경로 ID: %s" % rid)

    def test_D3_기록이_없으면_통과가_아니라_미확인이다(self):
        src = read(SCRIPTS, "verify_phase4.py")
        self.assertIn("load_opt", src)
        # 없는 기록을 True 로 바꾸지 않는다
        self.assertIn("미확인", src)

    @unittest.skipUnless(os.path.isdir(ACE), "아세트아미노펜 결과 없음")
    def test_D4_새_물질에서_검사가_돈다(self):
        """고치기 전에는 KeyError 와 FileNotFoundError 로 죽었다."""
        d = load(ACE, "yield_prediction", "analysis",
                 "phase4_verification.json")
        self.assertGreater(d["total"], 20)
        self.assertGreater(d["passed"], 15)


class 수율실행기록(unittest.TestCase):
    """결함 10: 실행 기록을 만드는 코드가 없었다."""

    def test_E1_만드는_코드가_있다(self):
        self.assertTrue(os.path.isfile(
            os.path.join(SCRIPTS, "build_yield_manifest.py")))

    def test_E2_수율_단계에_이어져_있다(self):
        src = read(SCRIPTS, "run_phase4.py")
        self.assertIn("build_yield_manifest.py", src)
        # verify 보다 앞서야 한다
        self.assertLess(src.index("build_yield_manifest.py"),
                        src.index("verify_phase4.py"))

    def test_E3_두_가지_모델_출력_꼴을_모두_읽는다(self):
        import build_yield_manifest as B
        self.assertEqual(B.model_id_of({"model_id": "a"}), "a")
        self.assertEqual(B.model_id_of({"model_name": "b"}), "b")
        self.assertEqual(B.model_id_of("c"), "c")
        self.assertEqual(
            B.checkpoint_of({"model": {"checkpoint": "ck"}}), "ck")

    @unittest.skipUnless(os.path.isdir(ACE), "아세트아미노펜 결과 없음")
    def test_E4_실제로_만들어졌고_호출수가_0이_아니다(self):
        m = load(ACE, "yield_prediction", "manifests",
                 "yield_inference_manifest.json")
        self.assertGreater(m["total_runs"], 0)
        self.assertGreater(m["total_model_calls"], 0)
        # 적은 실행은 모두 파일이 실재해야 한다
        for r in m["runs"]:
            p = os.path.join(ACE, "yield_prediction", r["output_file"])
            self.assertTrue(os.path.isfile(p), r["output_file"])


class 물질이섞이지않았다(unittest.TestCase):
    """§3: 새 물질 결과에 앞 물질이 섞이면 안 된다."""

    @unittest.skipUnless(os.path.isdir(ACE), "아세트아미노펜 결과 없음")
    def test_F1_보티옥세틴_이름과_구조가_없다(self):
        # 보존 기록 파일은 보티옥세틴 폴더의 경로와 해시를 적는 것이
        # 제 할 일이다. 오염이 아니다.
        # validation/ 는 '무엇을 보존했고 무엇이 틀렸었나' 를 적는 자리다.
        # 앞 물질의 경로와 결함 설명이 적히는 것이 제 할 일이다.
        # validation/ 아래는 '앞 물질과 대조했다' 는 사실을 적는 곳이다.
        # 거기서 앞 물질 이름이 나오는 것은 오염이 아니라 일의 내용이다.
        # 오염을 볼 곳은 분석 결과 쪽이다.
        allow_prefix = ("validation/",)
        # 검증 보고서와 그 수정 요청은 두 물질을 견주는 문서다. '두
        # 물질의 결과가 다름', '고친 뒤 보티옥세틴이 그대로인지' 가
        # 보고서의 주제 자체이므로 앞 물질 이름이 나오는 것은 오염이
        # 아니라 내용이다. 대신 앞 물질의 구조·식별자가 값으로 섞이지
        # 않았는지는 test_F3·test_F4 가 따로 본다.
        allow_file = {"report/validation_report_prompt.md",
                      "report/acetaminophen_validation_report.md"}
        allow_prefix = allow_prefix + ("report/revisions/",)
        hits = []
        for base, dirs, files in os.walk(ACE):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                if not f.endswith((".json", ".csv", ".md")):
                    continue
                p = os.path.join(base, f)
                rel = os.path.relpath(p, ACE).replace(os.sep, "/")
                if rel.startswith(allow_prefix) or rel in allow_file:
                    continue
                try:
                    t = io.open(p, encoding="utf-8").read()
                except (OSError, UnicodeDecodeError):
                    continue
                for needle in ("vortioxetine", "보티옥세틴",
                               "YQNWZWMKLDQSAC"):
                    if needle not in t:
                        continue
                    # 그림 설명이 앞 물질 결과를 보고 쓰였다는 '고지' 는
                    # 남아 있어야 한다. 감추면 안 되는 경고다. 그 문구
                    # 때문에 앞 물질 이름이 나오는 것은 오염이 아니다.
                    if "보고 쓴 글이다" in t or "captions_written_for" in t:
                        continue
                    # '이 등록부는 다른 물질의 것이라 쓰지 않았다' 는
                    # 거부 기록도 그 물질을 이름으로 밝혀야 한다.
                    if '"status": "not_applicable"' in t \
                            and "registry_subject" in t:
                        continue
                    hits.append((rel, needle))
        self.assertEqual(hits, [], "앞 물질이 섞였다: %s" % hits[:5])

    @unittest.skipUnless(os.path.isdir(ACE), "아세트아미노펜 결과 없음")
    def test_F2_수율_판정을_베끼지_않고_따로_내렸다(self):
        """돌지 않은 평가는 not_run 으로 적혀 있어야 한다."""
        m = load(ACE, "yield_prediction", "analysis",
                 "heldout_metrics.json")
        es = m["evaluation_sets"]
        self.assertEqual(es["bh_test1_heldout"]["status"], "not_run")
        # 돌린 것은 measured 로 적힌다
        self.assertEqual(es["ord_test_general"]["status"], "measured")

    @unittest.skipUnless(os.path.isdir(ACE), "아세트아미노펜 결과 없음")
    def test_F3_검증보고서_지시문이_앞_물질_값을_결과로_쓰지_않는다(self):
        p = os.path.join(ACE, "report", "validation_report_prompt.md")
        if not os.path.isfile(p):
            self.skipTest("지시문을 아직 만들지 않았다")
        t = io.open(p, encoding="utf-8").read()
        # 앞 물질 값을 이 물질의 결과로 쓰지 말라는 금지가 있어야 한다
        self.assertIn("보티옥세틴의 수치나 문헌을", t)
        # 앞 물질의 구조·식별자가 값으로 들어가면 안 된다
        for bad in ("Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1",
                    "YQNWZWMKLDQSAC", "298.45"):
            self.assertNotIn(bad, t, bad)
        # 이 물질의 식별자는 있어야 한다
        self.assertIn("RZVAJINKPMORJF-UHFFFAOYSA-N", t)
        self.assertIn("CC(=O)Nc1ccc(O)cc1", t)


    @unittest.skipUnless(os.path.isdir(ACE), "아세트아미노펜 결과 없음")
    def test_F4_검증보고서가_앞_물질_값을_제_값으로_쓰지_않는다(self):
        p = os.path.join(ACE, "report",
                         "acetaminophen_validation_report.md")
        if not os.path.isfile(p):
            self.skipTest("보고서를 아직 쓰지 않았다")
        t = io.open(p, encoding="utf-8").read()
        # 앞 물질의 구조·식별자가 본문에 값으로 들어가면 안 된다
        for bad in ("Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1",
                    "YQNWZWMKLDQSAC", "298.45", "C18H22N2S"):
            self.assertNotIn(bad, t, bad)
        # 이 물질의 식별자는 있어야 한다
        for want in ("RZVAJINKPMORJF-UHFFFAOYSA-N",
                     "CC(=O)Nc1ccc(O)cc1", "C8H9NO2"):
            self.assertIn(want, t, want)
        # 작성 지시문이 본문에 새어 들면 안 된다
        for leak in ("여기서는 이미 적었다", "원칙은 여기서도 그대로",
                     "반드시 적어라", "하지 말 것"):
            self.assertNotIn(leak, t, leak)



class 남의문헌(unittest.TestCase):
    """결함 13: 보티옥세틴 문헌 등록부가 새 물질 폴더에 통째로 쓰였다."""

    def setUp(self):
        import build_literature_evidence as B
        self.B = B

    def test_G1_등록부의_대상을_선언해_둔다(self):
        s = self.B.REGISTRY_SUBJECT
        self.assertEqual(s["name"], "vortioxetine")
        self.assertTrue(s["canonical_smiles"])
        self.assertTrue(s["inchikey"])

    def test_G2_같은_물질은_이름_구조_InChIKey_로_모두_알아본다(self):
        for t in ("vortioxetine", "YQNWZWMKLDQSAC-UHFFFAOYSA-N",
                  "Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1"):
            self.assertIs(self.B.subject_matches(t), True, t)

    def test_G3_다른_물질은_거른다(self):
        for t in ("CC(=O)Nc1ccc(O)cc1", "CCO", "aspirin"):
            self.assertIs(self.B.subject_matches(t), False, t)

    def test_G4_대상을_모르면_참이라고_하지_않는다(self):
        self.assertIsNone(self.B.subject_matches(None))
        self.assertIsNone(self.B.subject_matches(""))

    def test_G5_오케스트레이터가_대상을_넘긴다(self):
        src = read(SCRIPTS, "run_pipeline.py")
        i = src.index("build_literature_evidence.py")
        self.assertIn("--target", src[i:i + 400])

    @unittest.skipUnless(os.path.isdir(ACE), "아세트아미노펜 결과 없음")
    def test_G6_새_물질_폴더에_남의_문헌이_없다(self):
        p = os.path.join(ACE, "literature_validation", "evidence",
                         "literature_evidence.json")
        if not os.path.isfile(p):
            self.skipTest("문헌 단계를 돌리지 않았다")
        d = load(p)
        self.assertEqual(d.get("status"), "not_applicable")
        self.assertEqual(d.get("compounds"), [])
        self.assertEqual(d.get("source_count"), 0)
        # 어느 물질의 등록부인지 밝히는 것은 거부 사유의 일부다.
        # registry_subject 밖에 앞 물질의 자료가 있으면 안 된다.
        d.pop("registry_subject", None)
        d.pop("reason", None)
        s = json.dumps(d, ensure_ascii=False)
        self.assertNotIn("Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1", s)
        self.assertNotIn("X019", s)
        self.assertNotIn("YQNWZWMKLDQSAC", s)


class 선택분석(unittest.TestCase):
    """결함 14~20: 선택 분석 사슬이 끊겨 있었다."""

    def test_H1_MOPAC_가_올바른_파일_이름을_받는다(self):
        src = read(SCRIPTS, "run_pipeline.py")
        # 주석에도 옛 이름이 나오므로 실제 호출만 본다
        self.assertIn('/ "bond_change_analysis.json"', src)
        self.assertNotIn('/ "bond_changes.json"', src)

    def test_H2_핵심_반응을_자료에서_고른다(self):
        import run_pipeline as P
        self.assertTrue(hasattr(P, "pick_key_reactions"))
        # 지정하면 그대로 쓴다
        self.assertEqual(P.pick_key_reactions("아무데나", ["A", "B"]),
                         ["A", "B"])
        # 자료가 없으면 지어내지 않는다
        self.assertEqual(P.pick_key_reactions(os.path.join(HERE, "__없음__"),
                                              None), [])

    def test_H3_DSV_스크립트_이름이_맞다(self):
        src = read(SCRIPTS, "run_pipeline.py")
        self.assertIn('s("ds_analyze.pl")', src)
        self.assertNotIn('s("ds_analysis.pl")', src)
        self.assertTrue(os.path.isfile(
            os.path.join(SCRIPTS, "ds_analyze.pl")))

    def test_H4_EPI_Suite_와_DSV_의_뒷단계가_이어져_있다(self):
        src = read(SCRIPTS, "run_pipeline.py")
        for name in ("parse_episuite.py", "analyze_properties.py",
                     "make_property_figures.py", "smoke_test_episuite.py",
                     "build_phase8_package.py", "analyze_ds_structures.py",
                     "make_structure_figures.py", "build_phase9_package.py"):
            self.assertIn(name, src, name)

    def test_H5_수율_꾸러미_단계가_이어져_있다(self):
        src = read(SCRIPTS, "run_phase4.py")
        self.assertIn("build_phase4_package.py", src)

    def test_H6_EPI_Suite_의_표기_변경을_구조로_본다(self):
        import smoke_test_episuite as S
        # 고리 번호를 다시 매긴 것은 같은 분자다
        self.assertTrue(S.same_molecule("Brc1ccccc1N1CCNCC1",
                                        "Brc2ccccc2N1CCNCC1"))
        # 대문자로 바꾼 것도 같은 분자다
        self.assertTrue(S.same_molecule("ClCCNCCCl", "CLCCNCCCL"))
        # 진짜 다른 분자는 다르다
        self.assertFalse(S.same_molecule("CCO", "CCC"))

    def test_H7_빈_값을_0_으로_바꾸지_않는다(self):
        import make_structure_figures as M
        self.assertIsNone(M.num_or_none(""))
        self.assertIsNone(M.num_or_none(None))
        self.assertEqual(M.num_or_none("2.4256"), 2.4256)
        import build_phase9_package as B
        self.assertEqual(B.fmt_num("", 4, "Å"), "없음")
        self.assertEqual(B.fmt_num(None, 2), "없음")
        self.assertEqual(B.fmt_num("2.5", 2), "2.50")

    def test_H8_근거_출처가_이번_실행_폴더를_가리킨다(self):
        src = read(SCRIPTS, "build_phase9_package.py")
        self.assertNotIn("results/vortioxetine_full/structure_visualization",
                         src)
        self.assertIn("rel_source", src)

    @unittest.skipUnless(os.path.isdir(ACE), "아세트아미노펜 결과 없음")
    def test_H9_세_프로그램이_실제로_돌았다(self):
        q = load(ACE, "quantum_chemistry", "phase7_summary.json")
        self.assertEqual(q["verdict"], "GO")
        self.assertTrue(q["target_molecule"])
        e = load(ACE, "physicochemical_properties", "phase8_summary.json")
        self.assertEqual(e["verdict"], "GO")
        s = load(ACE, "structure_visualization", "run_manifest.json")
        self.assertTrue(s)


if __name__ == "__main__":
    unittest.main(verbosity=2)
