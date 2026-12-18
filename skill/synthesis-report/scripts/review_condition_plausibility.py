# -*- coding: utf-8 -*-
"""예측 조건의 화학적 타당성을 규칙 기반으로 검토한다 (Phase 3 §12).

목적은 실험 성공 여부를 확정하는 것이 아니라, 문헌 검증이 필요한 조건을
찾아내는 것이다. 모든 판정에 근거와 제한사항을 함께 남긴다.

판정 상태
  not_contradicted        구조·일반 화학 규칙과 모순되지 않는다
  requires_review         추가 검토가 필요하다
  output_error            명백한 입출력 오류가 있다
  insufficient_information 판단에 필요한 정보가 부족하다

supported / experimentally_validated / confirmed 같은 표현은 쓰지 않는다.
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

SLOTS = ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2")

# 정규 SMILES -> 통용 이름. RDKit 정규화로 대조하므로 표기 차이에 영향받지 않는다.
KNOWN = {
    "CN(C)C=O": "DMF", "CS(C)=O": "DMSO", "CN1CCCC1=O": "NMP",
    "CO": "메탄올", "CCO": "에탄올", "O": "물", "Cc1ccccc1": "톨루엔",
    "c1ccncc1": "피리딘", "C1CCOC1": "THF", "CC#N": "아세토나이트릴",
    "ClCCl": "다이클로로메탄", "CC(C)=O": "아세톤", "CCOC(C)=O": "에틸아세테이트",
    "C1COCCOCCOCCOCCOCCO1": "18-crown-6",
    "[K+].[OH-]": "수산화칼륨", "[Na+].[OH-]": "수산화나트륨",
    "O=C([O-])[O-].[K+].[K+]": "탄산칼륨",
    "O=C([O-])[O-].[Na+].[Na+]": "탄산나트륨",
    "O=C([O-])[O-].[Cs+].[Cs+]": "탄산세슘",
    "CC(C)(C)[O-].[K+]": "칼륨 tert-뷰톡사이드",
    "CC(C)(C)[O-].[Na+]": "소듐 tert-뷰톡사이드",
    "[H-].[Na+]": "수소화나트륨", "Cl": "염화수소", "O=S(=O)(O)O": "황산",
    "CC(=O)O": "아세트산", "[Cu]": "구리", "[Cu]I": "아이오딘화 구리(I)",
    "[Cu]Br": "브로민화 구리(I)", "[Pd]": "팔라듐",
    "O=C(O)[C@@H]1CCCN1": "L-프롤린", "N": "암모니아",
    "CCN(CC)CC": "트라이에틸아민", "[Li+].[OH-]": "수산화리튬",
    "[Al+3].[H-].[H-].[H-].[H-].[Li+]": "수소화알루미늄리튬",
    "[BH4-].[Na+]": "수소화붕소나트륨",
}

STRONG_BASE = {"[K+].[OH-]", "[Na+].[OH-]", "[Li+].[OH-]", "[H-].[Na+]",
               "CC(C)(C)[O-].[K+]", "CC(C)(C)[O-].[Na+]"}
WEAK_BASE = {"O=C([O-])[O-].[K+].[K+]", "O=C([O-])[O-].[Na+].[Na+]",
             "O=C([O-])[O-].[Cs+].[Cs+]", "c1ccncc1", "CCN(CC)CC"}
ACIDS = {"Cl", "O=S(=O)(O)O", "CC(=O)O", "O=S(=O)(O)c1ccc(C)cc1"}
REDUCING = {"[BH4-].[Na+]", "[Al+3].[H-].[H-].[H-].[H-].[Li+]",
            "[H][H]", "[H-].[Na+]"}
# 결합 형성 반응에서 촉매로 기대되는 금속 원소
COUPLING_METALS = ("Cu", "Pd", "Ni", "Fe", "Co", "Ru", "Rh", "Ir", "Au", "Ag")
COUPLING_TYPES = ("C-N 결합 형성", "C-S 결합 형성", "C-O 결합 형성",
                  "고리 형성 (C-N 2개)")


def identify(smiles):
    """성분을 식별한다. 이름을 알면 이름, 모르면 분자식을 돌려준다."""
    from rdkit import Chem, RDLogger
    from rdkit.Chem import rdMolDescriptors
    RDLogger.DisableLog("rdApp.*")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None, None, False
    canon = Chem.MolToSmiles(mol)
    name = KNOWN.get(canon)
    return (name, rdMolDescriptors.CalcMolFormula(mol), True)


def has_metal(smiles):
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    return any(a.GetSymbol() in COUPLING_METALS for a in mol.GetAtoms())


def substrate_features(rxn_smiles):
    """기질의 작용기 중 조건과 충돌할 수 있는 것을 찾는다."""
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    out = {"free_thiol": False, "free_amine": False, "aryl_halide": False,
           "nitro": False, "carbonyl": False, "parsed": True}
    try:
        left = rxn_smiles.split(">>")[0]
    except Exception:
        out["parsed"] = False
        return out
    pats = {
        "free_thiol": "[SX2H1]",
        "free_amine": "[NX3;H1,H2;!$(NC=O);!$(N[a])]",
        "aryl_halide": "[c][F,Cl,Br,I]",
        "nitro": "[N+](=O)[O-]",
        "carbonyl": "[CX3]=[OX1]",
    }
    comp = [Chem.MolFromSmiles(p) for p in left.split(".") if p]
    if any(m is None for m in comp):
        out["parsed"] = False
        return out
    for key, sma in pats.items():
        q = Chem.MolFromSmarts(sma)
        out[key] = any(m.HasSubstructMatch(q) for m in comp if m)
    return out


def review_reaction(rec):
    """반응 하나의 조건을 검토한다."""
    findings = []
    conds = rec.get("predicted_conditions") or []
    rtype = rec.get("reaction_type")

    if not conds:
        return "insufficient_information", [OrderedDict([
            ("aspect", "조건 후보 없음"), ("severity", "high"),
            ("detail", "검토할 조건 후보가 없다"),
            ("basis", "predicted_conditions 가 비어 있다"),
            ("limitation", "추론 상태를 먼저 확인해야 한다")])], {}

    feats = substrate_features(rec.get("original_reaction_smiles") or "")
    unknown_names, unparsed = set(), set()
    identified = 0
    total_comp = 0

    for c in conds:
        comps = c.get("components") or {}
        present = [(s, v) for s, v in comps.items() if v]
        total_comp += len(present)
        vals = [v for _, v in present]

        # (1) 성분 식별 가능 여부 / (2) vocabulary 디코딩
        for slot, v in present:
            name, formula, ok = identify(v)
            if not ok:
                unparsed.add("%s=%s" % (slot, v))
            else:
                identified += 1
                if name is None:
                    unknown_names.add(v)

        # (3) 같은 성분 중복
        dup = [v for v, n in Counter(vals).items() if n > 1]
        if dup:
            findings.append(OrderedDict([
                ("aspect", "동일 성분 중복"), ("severity", "low"),
                ("rank", c["rank"]),
                ("detail", "같은 성분이 여러 슬롯에 들어 있다: %s"
                 % ", ".join(dup)),
                ("basis", "슬롯별 성분 SMILES 비교"),
                ("limitation", "모델 출력 형식의 문제일 수 있고 실제 조성이 "
                               "틀렸다고 단정할 수 없다")]))

        # (5) 슬롯 간 충돌: 강염기와 산이 함께 있다
        has_acid = [v for v in vals if v in ACIDS]
        has_base = [v for v in vals if v in STRONG_BASE]
        if has_acid and has_base:
            findings.append(OrderedDict([
                ("aspect", "조건 슬롯 간 충돌"), ("severity", "high"),
                ("rank", c["rank"]),
                ("detail", "강염기와 산이 같은 조건에 함께 있다: %s / %s"
                 % (", ".join(has_base), ", ".join(has_acid))),
                ("basis", "강염기·산 목록 대조"),
                ("limitation", "실제로는 순차 투입이나 후처리 단계일 수 "
                               "있으므로 문헌 확인이 필요하다")]))

    # (4) 반응 유형과 조건의 관계 — top-1 기준
    top = conds[0]["components"]
    top_vals = [v for v in top.values() if v]
    if rtype in COUPLING_TYPES:
        cat = top.get("catalyst1")
        metal_any = any(has_metal(v) for v in top_vals if v)
        base_any = any(v in STRONG_BASE or v in WEAK_BASE for v in top_vals)
        if not cat and not metal_any:
            findings.append(OrderedDict([
                ("aspect", "반응 유형과 조건의 관계"), ("severity", "medium"),
                ("rank", 1),
                ("detail", "%s 반응인데 top-1 조건에 금속 촉매가 없다" % rtype),
                ("basis", "촉매 슬롯이 비어 있고 다른 슬롯에도 전이금속이 "
                          "없다"),
                ("limitation", "SNAr 처럼 촉매 없이 진행하는 경로도 있으므로 "
                               "오류로 단정하지 않는다. 문헌 확인 대상이다")]))
        if not base_any:
            findings.append(OrderedDict([
                ("aspect", "반응 유형과 조건의 관계"), ("severity", "low"),
                ("rank", 1),
                ("detail", "%s 반응인데 top-1 조건에 염기가 없다" % rtype),
                ("basis", "염기 목록 대조"),
                ("limitation", "염기가 반드시 필요하다고 단정할 수 없다")]))

    # (6) 기질 작용기와 반응 환경
    if feats.get("free_thiol") and any(v in STRONG_BASE for v in top_vals):
        findings.append(OrderedDict([
            ("aspect", "기질 작용기와 조건"), ("severity", "low"),
            ("rank", 1),
            ("detail", "유리 싸이올 기질에 강염기 조건이 예측되었다"),
            ("basis", "SMARTS [SX2H1] 로 싸이올 검출, 강염기 목록 대조"),
            ("limitation", "싸이올레이트 생성은 C-S 짝지음에서 의도된 "
                           "경우가 많아 문제라고 단정할 수 없다")]))
    if rtype == "작용기 변환" and feats.get("carbonyl"):
        if not any(v in REDUCING for v in top_vals):
            findings.append(OrderedDict([
                ("aspect", "기질 작용기와 조건"), ("severity", "medium"),
                ("rank", 1),
                ("detail", "카보닐을 포함한 작용기 변환인데 top-1 조건에 "
                           "환원제가 없다"),
                ("basis", "SMARTS [CX3]=[OX1] 검출, 환원제 목록 대조"),
                ("limitation", "변환의 종류를 구조만으로 확정할 수 없어 "
                               "환원제가 필요한지도 단정할 수 없다")]))

    # (2) 디코딩 실패
    if unparsed:
        findings.append(OrderedDict([
            ("aspect", "조건 vocabulary 디코딩"), ("severity", "high"),
            ("detail", "성분을 구조로 해석할 수 없다: %s"
             % ", ".join(sorted(unparsed)[:5])),
            ("basis", "RDKit SMILES 파싱 실패"),
            ("limitation", "없음")]))

    # (10) 문헌 확인 필요 항목
    if unknown_names:
        findings.append(OrderedDict([
            ("aspect", "문헌 확인 필요"), ("severity", "low"),
            ("detail", "통용 이름을 확인하지 못한 성분 %d종 (예: %s)"
             % (len(unknown_names), ", ".join(sorted(unknown_names)[:3]))),
            ("basis", "내장 시약 사전에 없다"),
            ("limitation", "이름을 모른다는 것이지 잘못된 성분이라는 뜻이 "
                           "아니다")]))

    stats = OrderedDict([
        ("condition_count", len(conds)),
        ("component_instances", total_comp),
        ("identified_component_instances", identified),
        ("components_without_known_name", len(unknown_names)),
        ("unparsable_components", len(unparsed)),
        ("substrate_features", feats),
    ])

    # 판정은 화학적 모순 여부로 가른다. 성분의 통용 이름을 사전에서 찾지
    # 못한 것은 화학적 모순이 아니라 표기 문제이므로 판정을 바꾸지 않는다.
    # (모든 예측 조건은 문헌 검증이 필요하며, 그 사실은 반응별 차이가 아니라
    #  이 단계 전체의 제한사항으로 따로 기록한다.)
    NAMING_ONLY = "문헌 확인 필요"
    chem = [f for f in findings if f["aspect"] != NAMING_ONLY]
    sev = Counter(f["severity"] for f in chem)
    if any(f["aspect"] == "조건 vocabulary 디코딩" for f in chem):
        verdict = "output_error"
    elif sev.get("high") or sev.get("medium"):
        verdict = "requires_review"
    elif chem:
        verdict = "requires_review"
    else:
        verdict = "not_contradicted"
    return verdict, findings, stats


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="조건 화학적 타당성 검토")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    base = args.output_dir
    doc = R.read_json(os.path.join(base, "predictions",
                                   "condition_predictions.json"))

    out_rows, records = [], []
    for rec in doc["reactions"]:
        verdict, findings, stats = review_reaction(rec)
        r = OrderedDict()
        r["reaction_id"] = rec["reaction_id"]
        r["reaction_type"] = rec["reaction_type"]
        r["inference_status"] = rec["inference_status"]
        r["plausibility_verdict"] = verdict
        r["verdict_meaning"] = {
            "not_contradicted": "구조·일반 화학 규칙과 모순되는 점을 찾지 "
                                "못했다. 실험적으로 타당하다는 뜻이 아니다.",
            "requires_review": "추가 검토가 필요한 항목이 있다.",
            "output_error": "명백한 입출력 오류가 있다.",
            "insufficient_information": "판단에 필요한 정보가 부족하다.",
        }[verdict]
        r["finding_count"] = len(findings)
        r["high_severity"] = sum(1 for f in findings
                                 if f["severity"] == "high")
        r["medium_severity"] = sum(1 for f in findings
                                   if f["severity"] == "medium")
        r["low_severity"] = sum(1 for f in findings
                                if f["severity"] == "low")
        r["aspects"] = sorted({f["aspect"] for f in findings})
        r["verdict_driving_aspects"] = sorted(
            {f["aspect"] for f in findings if f["aspect"] != "문헌 확인 필요"})
        r["findings"] = findings
        r["statistics"] = stats
        r["literature_verification_status"] = "not_verified"
        r["literature_note"] = ("이번 단계에서 문헌이나 특허를 확인하지 "
                                "않았다. 조건은 모델 예측값일 뿐이다.")
        records.append(r)
        out_rows.append(OrderedDict([
            ("reaction_id", r["reaction_id"]),
            ("reaction_type", r["reaction_type"]),
            ("plausibility_verdict", verdict),
            ("finding_count", r["finding_count"]),
            ("high_severity", r["high_severity"]),
            ("medium_severity", r["medium_severity"]),
            ("low_severity", r["low_severity"]),
            ("aspects", "; ".join(r["aspects"])),
            ("literature_verification_status", "not_verified"),
        ]))

    counts = Counter(r["plausibility_verdict"] for r in records)
    aspects = Counter(a for r in records for a in r["aspects"])
    out = OrderedDict()
    out["generated_at"] = R.utc_now()
    out["reaction_count"] = len(records)
    out["verdict_counts"] = OrderedDict(sorted(counts.items()))
    out["aspect_counts"] = OrderedDict(aspects.most_common())
    out["review_purpose"] = ("실험 성공 여부를 확정하는 것이 아니라 추가 문헌 "
                             "검증이 필요한 조건을 찾는 것이다.")
    out["prohibited_terms_note"] = ("문헌이나 실험 근거가 없으므로 supported, "
                                    "experimentally_validated, confirmed 같은 "
                                    "표현을 쓰지 않는다.")
    out["verdict_rule"] = (
        "판정은 화학적 모순 여부로 가른다. 성분의 통용 이름을 사전에서 찾지 "
        "못한 것(검토 항목 '문헌 확인 필요')은 표기 문제이므로 판정을 바꾸지 "
        "않는다. not_contradicted 는 규칙 검사에서 모순을 찾지 못했다는 뜻이며 "
        "실험적 타당성을 뜻하지 않는다.")
    out["blanket_limitation"] = (
        "반응 %d종 전부가 모델 예측 조건이며 문헌으로 확인되지 않았다. "
        "판정과 무관하게 모든 조건이 문헌 검증 대상이다." % len(records))
    out["rule_basis"] = OrderedDict([
        ("known_reagent_dictionary_size", len(KNOWN)),
        ("coupling_types_checked", list(COUPLING_TYPES)),
        ("coupling_metals", list(COUPLING_METALS)),
        ("substrate_smarts", ["[SX2H1]", "[NX3;H1,H2;!$(NC=O);!$(N[a])]",
                              "[c][F,Cl,Br,I]", "[N+](=O)[O-]",
                              "[CX3]=[OX1]"]),
    ])
    out["reactions"] = records
    R.write_json(os.path.join(base, "analysis",
                              "chemical_plausibility_review.json"), out)
    R.write_csv(os.path.join(base, "analysis",
                             "chemical_plausibility_review.csv"), out_rows)

    print("조건 타당성 검토 %d종." % len(records))
    for k, v in sorted(counts.items()):
        print("  %-26s %d" % (k, v))
    print("  검토 항목별 발생 건수:")
    for k, v in aspects.most_common():
        print("    %-24s %d" % (k, v))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
