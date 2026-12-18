# -*- coding: utf-8 -*-
"""반응 단계와 경로의 화학적 타당성·불확실성을 평가한다.

구조적 연결성이 확인되었다고 해서 실험적으로 합성 가능하다고 단정하지 않는다.
근거가 없으면 보수적으로 평가한다. 조건 예측이 가능하다는 이유만으로
타당성이 검증되었다고 표시하지 않는다.

평가 상태:
  supported                 실험 근거까지 확인된 경우 (이 Phase 에서는 부여하지 않는다)
  plausible_but_unverified  구조적 근거는 분명하나 실험 검증이 없다
  requires_review           경쟁 반응·선택성 등 검토가 필요한 요인이 있다
  unsupported               구조적 근거가 어긋난다
  insufficient_data         판정할 정보가 부족하다

입력: unique_routes.json , reaction_registry.json , route_validation.json
출력: reaction_feasibility.csv , route_feasibility.csv , chemical_review_notes.json
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

STATUS_RANK = {
    "unsupported": 0,
    "insufficient_data": 1,
    "requires_review": 2,
    "plausible_but_unverified": 3,
    "supported": 4,
}

# 템플릿 선례가 적다고 볼 기준 (USPTO 라이브러리 내 등장 횟수)
LOW_PRECEDENT_OCCURRENCE = 50


def _has(smiles, smarts):
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    m = Chem.MolFromSmiles(smiles) if smiles else None
    q = Chem.MolFromSmarts(smarts) if smarts else None
    if m is None or q is None:
        return None
    return m.HasSubstructMatch(q)


def _count(smiles, smarts):
    from rdkit import Chem
    m = Chem.MolFromSmiles(smiles) if smiles else None
    q = Chem.MolFromSmarts(smarts) if smarts else None
    if m is None or q is None:
        return None
    return len(m.GetSubstructMatches(q))


def assess_reaction(rec):
    """반응 하나의 타당성을 평가한다. 규칙마다 근거를 남긴다.

    규칙은 구조·결합 변화에 근거하므로 특정 약물에 한정되지 않는다.
    """
    findings = []       # 검토가 필요한 요인
    supports = []       # 구조적 근거
    reactants = rec.get("canonical_reactants") or []
    product = rec.get("canonical_product")
    cls = rec.get("reaction_class")
    lg = (rec.get("leaving_group_signature") or "")
    lg_set = {x for x in lg.split(",") if x and x != "-"}
    occ = rec.get("template_library_occurrence")
    named = rec.get("named_reaction_top") or ""

    # --- 구조적 근거 ----------------------------------------------------
    if rec.get("atom_mapping_status") == "available":
        supports.append({
            "aspect": "결합 변화 근거",
            "detail": "원자 매핑으로 형성·절단 결합을 확인했다 (%s)"
                      % (rec.get("bond_change_signature") or R.UNKNOWN),
        })
    if rec.get("classification_confidence") == "high":
        supports.append({
            "aspect": "반응 분류 신뢰도",
            "detail": "결합 변화 기반 일반 분류의 신뢰도가 high 이다 (%s)" % cls,
        })
    if isinstance(occ, int) and occ >= LOW_PRECEDENT_OCCURRENCE:
        supports.append({
            "aspect": "템플릿 선례",
            "detail": "USPTO 템플릿 라이브러리 등장 횟수 %d 회" % occ,
        })

    # --- 검토 요인 ------------------------------------------------------
    if isinstance(occ, int) and occ < LOW_PRECEDENT_OCCURRENCE:
        findings.append({
            "aspect": "템플릿 선례 부족",
            "detail": "템플릿 등장 횟수가 %d 회로 적다. 일반화하기 어렵다." % occ,
            "severity": "medium",
        })

    # 황 함유 기질 + 금속 촉매 교차결합 → 촉매 피독 우려
    sulfur_in_substrate = any(_has(s, "[#16]") for s in reactants)
    metal_coupling = ("Buchwald" in named) or ("Ullmann" in named) or \
                     ("교차결합" in named)
    if sulfur_in_substrate and metal_coupling:
        findings.append({
            "aspect": "촉매 피독 가능성",
            "detail": ("기질에 황이 있고 제안된 반응명이 금속 촉매 교차결합이다. "
                       "싸이올·싸이오에터는 Pd/Cu 촉매에 배위해 활성을 떨어뜨릴 수 "
                       "있다. 촉매·리간드 선택과 당량 검토가 필요하다."),
            "severity": "medium",
        })

    # 친핵체에 반응 가능한 자리가 둘 이상 → 선택성 우려
    for s in reactants:
        nh_cyclic = _count(s, "[NX3;H1;R]")
        if nh_cyclic and nh_cyclic >= 2 and cls == "C-N 결합 형성":
            findings.append({
                "aspect": "위치선택성 / 과반응",
                "detail": ("친핵체 `%s` 에 반응 가능한 고리 NH 가 %d 개 있다. "
                           "이중 아릴화(bis-arylation)가 경쟁한다. 당량 조절이나 "
                           "한쪽 질소의 보호가 필요할 수 있다." % (s, nh_cyclic)),
                "severity": "high",
            })
        elif nh_cyclic and nh_cyclic >= 2:
            findings.append({
                "aspect": "위치선택성 / 과반응",
                "detail": ("친핵체 `%s` 에 반응 가능한 고리 NH 가 %d 개 있다. "
                           "과반응 가능성을 검토해야 한다." % (s, nh_cyclic)),
                "severity": "medium",
            })

    # 생성물에 유리 NH 가 남아 후속 단계에 간섭할 가능성
    if product and _has(product, "[NX3;H1;R]"):
        findings.append({
            "aspect": "후속 반응과의 양립 가능성",
            "detail": ("생성물에 유리 고리 NH 가 남는다. 이후 금속 촉매 단계에서 "
                       "배위하거나 추가 반응할 수 있어 단계 순서를 검토해야 한다."),
            "severity": "low",
        })

    # SNAr 후보인데 활성화기가 없는 경우
    if "SNAr" in named:
        strong_ewg = any(_has(s, "[c][N+](=O)[O-]") or _has(s, "[c]C#N") or
                         _has(s, "[c]C(=O)") for s in reactants)
        if not strong_ewg:
            findings.append({
                "aspect": "SNAr 활성화 부족",
                "detail": ("SNAr 후보이지만 방향족 고리에서 강한 전자끌개를 "
                           "확인하지 못했다. 활성화가 없으면 가혹한 조건이나 "
                           "금속 촉매가 필요하다."),
                "severity": "high",
            })

    # 다이아조늄 경유 — 템플릿 한 단계가 여러 조작을 합친 경우
    if "다이아조" in named or "Sandmeyer" in named:
        findings.append({
            "aspect": "단계 수 과소 표시",
            "detail": ("아릴 아민에서 출발하므로 다이아조화와 치환 두 조작이 "
                       "필요하다. 템플릿 한 단계가 실제 조작 수보다 적게 보인다. "
                       "다이아조늄 중간체의 안정성과 취급도 검토해야 한다."),
            "severity": "high",
        })

    # 이중 알킬화 고리화 — 분자간 경쟁
    if cls == "고리 형성 (C-N 2개)":
        findings.append({
            "aspect": "중간체 안정성 / 경쟁 반응",
            "detail": ("이중 N-알킬화로 고리를 만든다. 분자간 과알킬화와 "
                       "올리고머화가 경쟁하므로 희석 조건과 염기 선택이 중요하다. "
                       "4차 암모늄 형성도 가능하다."),
            "severity": "high",
        })

    # 반응성이 낮은 이탈기
    if "Cl" in lg_set and ("SNAr" in named or "교차결합" in named or
                           "Buchwald" in named or "Ullmann" in named):
        findings.append({
            "aspect": "이탈기 반응성",
            "detail": ("아릴 클로라이드는 브로마이드·아이오다이드보다 산화적 "
                       "첨가가 느리다. 활성 리간드나 높은 온도가 필요할 수 있다."),
            "severity": "low",
        })
    if "F" in lg_set and ("교차결합" in named or "Buchwald" in named or
                          "Ullmann" in named):
        findings.append({
            "aspect": "이탈기 적합성",
            "detail": ("아릴 플루오라이드는 금속 촉매 교차결합의 기질로 거의 쓰이지 "
                       "않는다. 이 결합은 SNAr 쪽이 더 그럴듯하다."),
            "severity": "medium",
        })

    # --- 상태 판정 ------------------------------------------------------
    if rec.get("atom_mapping_status") != "available" or cls is None:
        status = "insufficient_data"
        reason = "결합 변화를 확인할 수 없어 타당성을 판정하지 못했다"
    elif cls == "반응 유형 미확인":
        status = "insufficient_data"
        reason = "반응 유형을 확인하지 못했다"
    elif any(f["severity"] == "high" for f in findings):
        status = "requires_review"
        reason = "검토가 필요한 중대한 요인이 있다"
    elif findings:
        status = "requires_review"
        reason = "검토가 필요한 요인이 있다"
    else:
        status = "plausible_but_unverified"
        reason = ("구조적 근거는 분명하지만 실험 검증이나 조건 예측 결과가 없다")

    return OrderedDict([
        ("reaction_id", rec["reaction_id"]),
        ("reaction_smiles", rec["reaction_smiles"]),
        ("reaction_class", cls),
        ("named_reaction_top", rec.get("named_reaction_top")),
        ("feasibility_status", status),
        ("status_reason", reason),
        ("structural_support", supports),
        ("review_findings", findings),
        ("high_severity_count", sum(1 for f in findings if f["severity"] == "high")),
        ("medium_severity_count", sum(1 for f in findings if f["severity"] == "medium")),
        ("low_severity_count", sum(1 for f in findings if f["severity"] == "low")),
        ("condition_prediction_linked", False),
        ("literature_verification_status", "not_performed"),
    ])


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="화학적 타당성 및 불확실성 평가")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)

    out = args.output_dir
    rxn_doc = R.read_json(os.path.join(out, "reaction_registry.json"))
    uniq = R.read_json(os.path.join(out, "unique_routes.json"))
    routes = uniq["routes"]

    assessments = [assess_reaction(r) for r in rxn_doc["reactions"]]
    by_id = {a["reaction_id"]: a for a in assessments}

    # Phase 1 에서 확보한 조건 예측 결과를 해당 반응에만 연결한다.
    # 정규화된 반응이 정확히 일치할 때만 연결하고, 다른 경로에 옮기지 않는다.
    linked = []
    phase1_steps = R.read_json_or_none(
        os.path.join(args.input_dir, "raw", "route_reactions.json"))
    phase1_rxn_smiles = set()
    if isinstance(phase1_steps, list):
        items = phase1_steps
    elif isinstance(phase1_steps, dict):
        items = phase1_steps.get("reactions") or phase1_steps.get("steps") or []
    else:
        items = []
    registry = R.MoleculeRegistry()
    for it in items:
        if not isinstance(it, dict):
            continue
        rs = (it.get("forward_reaction_smiles") or it.get("reaction_smiles")
              or it.get("smiles"))
        if not rs or ">>" not in rs:
            continue
        lhs, rhs = rs.split(">>", 1)
        key = ".".join(sorted(registry.canonical(x) for x in lhs.split("."))) + \
            ">>" + registry.canonical(rhs)
        phase1_rxn_smiles.add(key)
    for a in assessments:
        if a["reaction_smiles"] in phase1_rxn_smiles:
            a["condition_prediction_linked"] = True
            a["condition_prediction_note"] = (
                "Phase 1 에서 이 반응에 대해 ASKCOS·Parrot 조건 예측을 실행했다. "
                "조건을 예측할 수 있다는 사실이 반응의 타당성을 검증하지는 않는다.")
            linked.append(a["reaction_id"])

    # 경로 단위 집계
    route_rows = []
    for route in routes:
        sts = []
        high = med = low = 0
        for s in route["reactions"]:
            a = by_id.get(s.get("reaction_id"))
            if not a:
                sts.append("insufficient_data")
                continue
            sts.append(a["feasibility_status"])
            high += a["high_severity_count"]
            med += a["medium_severity_count"]
            low += a["low_severity_count"]
        worst = min(sts, key=lambda x: STATUS_RANK.get(x, 1)) if sts else "insufficient_data"
        route_rows.append(OrderedDict([
            ("route_id", route["route_id"]),
            ("original_rank", route["original_rank"]),
            ("step_count", len(route["reactions"])),
            ("route_feasibility_status", worst),
            ("step_status_counts", ";".join(
                "%s=%d" % (k, v) for k, v in sorted(Counter(sts).items()))),
            ("high_severity_finding_count", high),
            ("medium_severity_finding_count", med),
            ("low_severity_finding_count", low),
            ("total_finding_count", high + med + low),
            ("plausible_step_count", sum(1 for s in sts
                                         if s == "plausible_but_unverified")),
            ("requires_review_step_count", sum(1 for s in sts
                                               if s == "requires_review")),
            ("insufficient_data_step_count", sum(1 for s in sts
                                                 if s == "insufficient_data")),
            ("condition_prediction_linked_step_count", sum(
                1 for s in route["reactions"]
                if (by_id.get(s.get("reaction_id")) or {}).get("condition_prediction_linked"))),
        ]))

    rxn_rows = []
    for a in assessments:
        rxn_rows.append(OrderedDict([
            ("reaction_id", a["reaction_id"]),
            ("reaction_smiles", a["reaction_smiles"]),
            ("reaction_class", a["reaction_class"]),
            ("named_reaction_top", a["named_reaction_top"]),
            ("feasibility_status", a["feasibility_status"]),
            ("status_reason", a["status_reason"]),
            ("high_severity_count", a["high_severity_count"]),
            ("medium_severity_count", a["medium_severity_count"]),
            ("low_severity_count", a["low_severity_count"]),
            ("review_aspects", ";".join(f["aspect"] for f in a["review_findings"])),
            ("structural_support_count", len(a["structural_support"])),
            ("condition_prediction_linked", a["condition_prediction_linked"]),
            ("literature_verification_status", a["literature_verification_status"]),
        ]))
    R.write_csv(os.path.join(out, "reaction_feasibility.csv"), rxn_rows)
    R.write_csv(os.path.join(out, "route_feasibility.csv"), route_rows)

    status_counts = Counter(a["feasibility_status"] for a in assessments)
    aspect_counts = Counter(f["aspect"] for a in assessments
                            for f in a["review_findings"])

    R.write_json(os.path.join(out, "chemical_review_notes.json"), OrderedDict([
        ("generated_at", R.utc_now()),
        ("reaction_count", len(assessments)),
        ("status_counts", OrderedDict(status_counts.most_common())),
        ("review_aspect_counts", OrderedDict(aspect_counts.most_common())),
        ("condition_prediction_linked_reactions", linked),
        ("evaluation_rules", [
            "원자 매핑으로 결합 변화를 확인할 수 있으면 구조적 근거로 삼는다",
            "템플릿 등장 횟수가 %d 회 미만이면 선례 부족으로 본다" % LOW_PRECEDENT_OCCURRENCE,
            "황 함유 기질과 금속 촉매 교차결합이 겹치면 촉매 피독을 검토 요인으로 둔다",
            "친핵체에 반응 가능한 자리가 둘 이상이면 위치선택성·과반응을 검토 요인으로 둔다",
            "SNAr 후보인데 강한 전자끌개가 없으면 활성화 부족으로 둔다",
            "다이아조늄 경유 반응은 조작 수가 과소 표시된 것으로 둔다",
            "이중 N-알킬화 고리화는 분자간 경쟁 반응을 검토 요인으로 둔다",
            "아릴 플루오라이드를 금속 촉매 교차결합 기질로 제안하면 적합성을 낮게 본다",
        ]),
        ("notices", [
            "이 Phase 에서는 supported 상태를 부여하지 않았다. 실험 근거나 문헌 "
            "검증을 수행하지 않았기 때문이다.",
            "ASKCOS·Parrot 에서 조건을 예측할 수 있다는 이유만으로 반응의 타당성이 "
            "검증되었다고 표시하지 않았다.",
            "Phase 1 조건 예측 결과는 정규화된 반응이 정확히 일치하는 단계에만 "
            "연결했다. 다른 경로로 옮기지 않았다.",
            "검토 요인은 구조적 근거에 따른 의견이며 실험 결과가 아니다.",
        ]),
        ("reactions", assessments),
    ]))

    print("반응 %d종 타당성 평가: %s"
          % (len(assessments), dict(status_counts)))
    print("경로 상태: %s" % dict(Counter(r["route_feasibility_status"]
                                       for r in route_rows)))
    print("Phase 1 조건 예측이 연결된 반응: %d종 %s" % (len(linked), linked))
    print("주요 검토 요인: %s" % dict(aspect_counts.most_common(5)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
