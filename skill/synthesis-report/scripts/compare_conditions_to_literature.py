"""Phase 5: Phase 3 조건 예측과 문헌 조건을 비교한다 (§11).

비교는 성분 범주 단위로 한다. 정확히 같은 분자인지(exact), 같은 범주인지
(class), 한쪽에만 있는지를 구분해 기록한다.

§11  문헌에만 있는 정보를 모델 예측 결과에 추가하지 않는다.
     서로 다른 출처의 조건을 합쳐 새 레시피를 만들지 않는다.
     일부 성분 일치를 전체 조건 예측 성공으로 주장하지 않는다.
"""
import argparse, csv, json, os, time
from rdkit import Chem, RDLogger
RDLogger.DisableLog('rdApp.*')

# 성분 범주 사전. 키는 canonical SMILES.
CLASSES = {
    # 용매
    "CN1CCCC1=O": ("solvent", "극성 비양성자성 (락탐)", "NMP"),
    "CN(C)C=O": ("solvent", "극성 비양성자성 (아마이드)", "DMF"),
    "CS(C)=O": ("solvent", "극성 비양성자성 (설폭사이드)", "DMSO"),
    "Cc1ccccc1": ("solvent", "비극성 방향족", "톨루엔"),
    "Cc1ccccc1C": ("solvent", "비극성 방향족", "o-자일렌"),
    "Clc1ccccc1": ("solvent", "할로겐화 방향족", "클로로벤젠"),
    "Clc1ccccc1Cl": ("solvent", "할로겐화 방향족", "o-다이클로로벤젠"),
    "CCCCO": ("solvent", "알코올", "n-부탄올"),
    "CCO": ("solvent", "알코올", "에탄올"),
    "ClCCl": ("solvent", "염소화 알칸", "다이클로로메테인"),
    "CC#N": ("solvent", "나이트릴", "아세토나이트릴"),
    "O": ("solvent", "물", "물"),
    "c1ccc2ncccc2c1": ("solvent", "방향족 아민", "퀴놀린"),
    "CCOC(C)=O": ("solvent", "에스터", "아세트산에틸"),
    # 염기
    "O=C([O-])[O-].[K+].[K+]": ("base", "탄산염", "K2CO3"),
    "O=C([O-])[O-].[Cs+].[Cs+]": ("base", "탄산염", "Cs2CO3"),
    "O=C([O-])[O-].[Na+].[Na+]": ("base", "탄산염", "Na2CO3"),
    "[K+].[OH-]": ("base", "수산화물", "KOH"),
    "[Na+].[OH-]": ("base", "수산화물", "NaOH"),
    "CC(C)(C)[O-].[Na+]": ("base", "알콕사이드", "NaOtBu"),
    "CC(C)(C)[O-].[K+]": ("base", "알콕사이드", "KOtBu"),
    "O=P([O-])([O-])[O-].[K+].[K+].[K+]": ("base", "인산염", "K3PO4"),
    "[H-].[Na+]": ("base", "수소화물", "NaH"),
    "CCN(CC)CC": ("base", "3차 아민", "트라이에틸아민"),
    "N": ("base", "암모니아", "암모니아"),
    # 촉매 / 리간드
    "I[Cu]I": ("catalyst", "구리", "CuI2 로 표기된 구리 요오다이드"),
    "[Cu]I": ("catalyst", "구리", "CuI"),
    "[Cu]": ("catalyst", "구리", "구리"),
    "[Cu]Cl": ("catalyst", "구리", "CuCl"),
    ("c1ccc([P](c2ccccc2)(c2ccccc2)[Pd]([P](c2ccccc2)(c2ccccc2)c2ccccc2)"
     "([P](c2ccccc2)(c2ccccc2)c2ccccc2)[P](c2ccccc2)(c2ccccc2)c2ccccc2)cc1"):
        ("catalyst", "팔라듐 (포스핀 리간드)", "Pd(PPh3)4"),
    # 산 / 첨가제
    "Cl": ("acid_or_additive", "염산 / 염산염", "HCl"),
    "Br": ("acid_or_additive", "브롬화수소 / 브롬산염", "HBr"),
    "O=S(=O)(O)O": ("acid_or_additive", "황산", "황산"),
    "CN(C)c1ccncc1": ("catalyst", "친핵성 촉매", "4-다이메틸아미노피리딘"),
    "[K+].[I-]": ("acid_or_additive", "요오드화물 첨가제", "KI"),
    "O=[N-]=O.[Na+]": ("acid_or_additive", "나이트로소화 시약", "NaNO2"),
}

def canon(s):
    if not s:
        return None
    m = Chem.MolFromSmiles(s)
    return Chem.MolToSmiles(m) if m else s

# CLASSES 의 키를 RDKit canonical 형태로 정규화한다. 손으로 적은 SMILES 와
# 모델/문헌이 내놓는 SMILES 의 표기가 달라 미분류로 새는 것을 막는다.
CANON_CLASSES = {}
for _k, _v in CLASSES.items():
    _c = canon(_k)
    if _c is None:
        raise ValueError("성분 사전의 SMILES 파싱 실패: %s" % _k)
    CANON_CLASSES[_c] = _v

def describe(smiles):
    c = canon(smiles)
    if c in CANON_CLASSES:
        role, klass, name = CANON_CLASSES[c]
        return dict(smiles=c, role=role, category=klass, common_name=name)
    return dict(smiles=c, role="unclassified", category="미분류: %s" % c,
                common_name=None)

# --------------------------------------------------------------------------
# 문헌 조건. 각 항목은 (대상 반응, 문헌 예시) 쌍에 대응한다.
# evidence_grade 는 해당 조건 기재를 원문 그대로 확인했는지 여부다.
# --------------------------------------------------------------------------
LIT_CONDITIONS = [
 dict(reaction_id="X019", example_id="L07-CB", structural_match_level="A",
      evidence_grade="verbatim",
      catalyst=[], solvent=["Cc1ccccc1", "O"], base=["O=C([O-])[O-].[Na+].[Na+]"],
      additive=["[K+].[I-]"], acid=[],
      temperature="환류 (톨루엔/물 2상)", time="30 h",
      note="비스(2-클로로에틸)아민은 염산염으로 투입된다. 즉 HCl 은 시약이 아니라 "
           "기질의 짝이온이고, Na2CO3 가 반응 중 생성되는 HCl 을 중화한다."),
 dict(reaction_id="X019", example_id="L08-DESC", structural_match_level="A",
      evidence_grade="verbatim_but_not_an_example",
      catalyst=[], solvent=["CN1CCCC1=O"], base=[], additive=[], acid=[],
      temperature="80-180 C (바람직하게는 100-150 C)", time=None,
      note="명세서의 일반적 서술이며 개별 실시예가 아니다. 용매는 고리형 아마이드(NMP)."),
 dict(reaction_id="X020", example_id="L05-EX2", structural_match_level="B",
      evidence_grade="summary_only",
      catalyst=["[Cu]I"], solvent=["CS(C)=O"], base=["O=C([O-])[O-].[K+].[K+]"],
      additive=[], acid=[],
      temperature="120 C", time="16 h",
      note="기질 극성이 반대다 (문헌은 2-아미노싸이오페놀 + 아릴 요오다이드, "
           "대상 반응은 싸이오페놀 + 2-아이오도아닐린). 조건 기재는 요약본 경유로 미확인."),
 dict(reaction_id="X004", example_id="L01-EX23", structural_match_level="C",
      evidence_grade="verbatim",
      catalyst=["c1ccc([P](c2ccccc2)(c2ccccc2)[Pd]([P](c2ccccc2)(c2ccccc2)c2ccccc2)"
                "([P](c2ccccc2)(c2ccccc2)c2ccccc2)[P](c2ccccc2)(c2ccccc2)c2ccccc2)cc1"],
      solvent=["Cc1ccccc1"], base=["CC(C)(C)[O-].[Na+]"], additive=[], acid=[],
      temperature="환류 (톨루엔)", time="5 h",
      note="Pd 원은 Pd(dba)2 이고 리간드는 rac-BINAP 이다. 본 사전에 Pd(dba)2/BINAP "
           "항목이 없어 팔라듐 촉매 범주 대표값으로 Pd(PPh3)4 의 SMILES 를 넣었다. "
           "따라서 이 행의 촉매는 '팔라듐 + 포스핀 리간드' 범주 비교로만 읽어야 하고 "
           "정확한 분자 일치로 읽으면 안 된다. 구조 일치 수준은 C 이므로 조건 비교도 "
           "참고용이다."),
 dict(reaction_id="X004", example_id="L09-EX6", structural_match_level="C",
      evidence_grade="verbatim",
      catalyst=["[Cu]Cl"], solvent=["CN(C)C=O"], base=["O=C([O-])[O-].[K+].[K+]"],
      additive=[], acid=[],
      temperature="100 C", time="9 h",
      note="Cu 촉매 원팟. 구조 일치 수준 C (결합 2개를 한 번에 형성)."),
 dict(reaction_id="X005", example_id="L05-EX6", structural_match_level="C",
      evidence_grade="summary_only",
      catalyst=[], solvent=["CC#N"], base=["[K+].[OH-]"],
      additive=["O=[N-]=O.[Na+]"], acid=[],
      temperature="70 C", time="16 h",
      note="2,4-다이메틸아닐린을 NaNO2 로 다이아조화한 뒤 싸이올과 반응시킨다. "
           "대상 반응 X005 는 아닐린과 싸이올을 직접 결합시키는 것으로 기재되어 있어 "
           "생성물이 다르다 (구조 일치 수준 C). 다만 '아닐린을 C-S 결합의 아릴 공여체로 "
           "쓰려면 다이아조화가 필요하다' 는 점을 보여주는 사례다."),
]

def main(a):
    cp = json.load(open(os.path.join(a.cond_dir, "predictions",
                                     "condition_predictions.json"), encoding="utf-8"))
    rx = {r["reaction_id"]: r for r in cp["reactions"]}
    match = json.load(open(os.path.join(a.lit_dir, "analysis",
                                        "reaction_literature_match.json"), encoding="utf-8"))
    per = {p["reaction_id"]: p for p in match["per_reaction"]}

    rows, detail = [], []
    for lc in LIT_CONDITIONS:
        rid = lc["reaction_id"]
        r = rx[rid]
        lit_items = {}
        for field in ("catalyst", "solvent", "base", "additive", "acid"):
            for s in lc[field]:
                d = describe(s)
                lit_items.setdefault(d["category"], []).append(d)
        lit_cats = set(lit_items)

        # 모델 후보 15개를 순위별로 훑으며 범주 일치를 찾는다
        best_rank_for_cat = {}
        model_cats_top1 = set()
        for cand in r["predicted_conditions"]:
            comp = cand["components"]
            got = {}
            for k in ("catalyst1", "catalyst2", "solvent1", "solvent2",
                      "reagent1", "reagent2"):
                v = comp.get(k)
                if v:
                    d = describe(v)
                    got.setdefault(d["category"], []).append(d)
            if cand["rank"] == 1:
                model_cats_top1 = set(got)
            for cat in got:
                if cat in lit_cats and cat not in best_rank_for_cat:
                    best_rank_for_cat[cat] = dict(
                        rank=cand["rank"],
                        model_species=[x["common_name"] or x["smiles"] for x in got[cat]],
                        literature_species=[x["common_name"] or x["smiles"]
                                            for x in lit_items[cat]],
                        exact_molecule_match=bool(
                            {x["smiles"] for x in got[cat]} &
                            {x["smiles"] for x in lit_items[cat]}))

        matched_in_top1 = sorted(lit_cats & model_cats_top1)
        matched_anywhere = sorted(best_rank_for_cat)
        missing = sorted(lit_cats - set(best_rank_for_cat))
        model_only_top1 = sorted(model_cats_top1 - lit_cats)
        better_below_top1 = sorted(c for c in best_rank_for_cat
                                   if best_rank_for_cat[c]["rank"] > 1)

        rows.append(dict(
            reaction_id=rid, route_role=per[rid]["route_role"],
            example_id=lc["example_id"],
            patent=next((e for e in [lc["example_id"].split("-")[0]]), None),
            structural_match_level=lc["structural_match_level"],
            condition_evidence_grade=lc["evidence_grade"],
            literature_categories="; ".join(sorted(lit_cats)),
            matched_in_top1="; ".join(matched_in_top1),
            matched_in_top15="; ".join(matched_anywhere),
            missing_from_all_15="; ".join(missing),
            model_top1_extra="; ".join(model_only_top1),
            lower_rank_closer_than_top1="; ".join(better_below_top1),
            literature_temperature=lc["temperature"], literature_time=lc["time"],
            model_temperature=r["predicted_conditions"][0]["temperature_status"],
            model_time=r["predicted_conditions"][0]["time_hours"],
            model_yield=r["predicted_conditions"][0]["predicted_yield"]))
        detail.append(dict(
            reaction_id=rid, example_id=lc["example_id"],
            structural_match_level=lc["structural_match_level"],
            condition_evidence_grade=lc["evidence_grade"],
            literature_components={k: [dict(name=x["common_name"], smiles=x["smiles"])
                                       for x in v] for k, v in lit_items.items()},
            category_agreement=best_rank_for_cat,
            missing_from_all_15=missing,
            literature_note=lc["note"]))

    an = os.path.join(a.lit_dir, "analysis")
    with open(os.path.join(an, "condition_comparison_summary.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    doc = dict(generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               method="성분을 범주로 환원해 비교한다. 정확한 분자 일치는 "
                      "exact_molecule_match 로 따로 표시한다.",
               model=dict(name=cp["model"] if isinstance(cp["model"], str) else cp["model"],
                          candidates_per_reaction=15),
               model_unsupported_fields=["temperature_celsius", "time_hours", "pressure",
                                         "predicted_yield"],
               model_unsupported_note="사용한 Parrot 체크포인트는 온도, 시간, 압력, 수율을 "
                   "예측하지 않는다. 문헌에는 이 값들이 있으므로 비교 자체가 불가능한 "
                   "항목이다. 모델이 틀린 것이 아니라 출력하지 않는 항목이다.",
               interpretation_limit="일부 성분 범주가 일치한다고 해서 전체 조건을 맞혔다는 "
                   "뜻이 아니다. 당량, 농도, 투입 순서, 온도 프로파일, 후처리는 비교하지 "
                   "않았고 모델도 출력하지 않는다 (§11).",
               comparisons=detail)
    json.dump(doc, open(os.path.join(an, "condition_comparison.json"), "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in rows:
        print("%-5s %-7s vs %-9s [구조 %s / 조건근거 %s]"
              % (r["reaction_id"], r["route_role"], r["example_id"],
                 r["structural_match_level"], r["condition_evidence_grade"]))
        print("   문헌 범주      : %s" % r["literature_categories"])
        print("   top-1 일치     : %s" % (r["matched_in_top1"] or "없음"))
        print("   top-15 내 일치 : %s" % (r["matched_in_top15"] or "없음"))
        print("   15개 전부 누락 : %s" % (r["missing_from_all_15"] or "없음"))
        print("   하위후보가더가까움: %s" % (r["lower_rank_closer_than_top1"] or "없음"))
        print()
    return doc

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lit-dir", default="results/vortioxetine_full/literature_validation")
    ap.add_argument("--cond-dir", default="results/vortioxetine_full/condition_prediction")
    main(ap.parse_args())
