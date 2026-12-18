# -*- coding: utf-8 -*-
"""정규화된 경로의 그래프 구조를 검증한다.

구조적 결함과 화학적 불확실성을 구분한다. 여기서는 구조만 본다.
역합성 결과는 정방향 실험 검증을 거친 합성법이 아니며, 원본 반응에는
시약·염기·촉매·부산물이 빠져 있을 수 있다. 따라서 단순 원자 수 불일치를
곧바로 반응 불가로 판정하지 않는다.

입력: <output-dir>/normalized_routes.json , <input-dir>/input.json
출력: route_validation.json / .csv / route_validation_report.md
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

STATUS_ORDER = ["valid", "valid_with_warnings", "insufficient_data", "invalid"]

# 검사 항목 정의. 코드와 보고서가 같은 목록을 쓰도록 한 곳에 둔다.
CHECKS = [
    ("target_matches_input", "목표 생성물이 입력 분자와 일치하는가"),
    ("all_structures_parsable", "모든 단계의 분자 구조를 해석할 수 있는가"),
    ("steps_connected", "각 반응의 생성물이 상위 반응의 반응물과 연결되는가"),
    ("no_cycle", "순환 또는 자기 참조가 없는가"),
    ("no_isolated_node", "목표 분자까지 연결되지 않는 고립 노드가 없는가"),
    ("leaf_stock_known", "모든 말단 물질의 재고 상태를 확인할 수 있는가"),
    ("repeated_compounds_explained", "같은 화합물의 반복 등장을 설명할 수 있는가"),
    ("solved_flag_consistent", "원본 solved 상태와 저장된 말단 정보가 일관적인가"),
    ("reactant_product_related", "반응물과 생성물의 구조적 관계를 확인할 수 있는가"),
    ("template_or_mapping_present", "원자 매핑 또는 반응 템플릿 정보가 있는가"),
]


def _heavy_atoms(smiles, registry):
    rec = registry.get(smiles)
    return rec.get("heavy_atom_count") if rec.get("parse_ok") else None


def validate_route(route, registry, target_canonical):
    """경로 하나를 검사한다. 결과는 항목별 True/False/None(판정 불가)."""
    res = OrderedDict()
    problems = []   # 구조적 결함
    warnings = []   # 주의 사항

    rxns = route["reactions"]

    # 1. 목표 분자 일치
    if target_canonical is None:
        res["target_matches_input"] = None
        warnings.append("입력 분자를 확인할 수 없어 목표 일치 여부를 판정하지 못했다")
    else:
        ok = route["target_canonical_smiles"] == target_canonical
        res["target_matches_input"] = ok
        if not ok:
            problems.append("목표 분자가 입력 분자와 다르다")

    # 2. 구조 해석
    bad = []
    for s in rxns:
        for sm in list(s["canonical_reactants"]) + [s["canonical_product"]]:
            if sm is None or not registry.get(sm)["parse_ok"]:
                bad.append(sm)
    res["all_structures_parsable"] = not bad
    if bad:
        problems.append("구조를 해석하지 못한 분자가 있다: %s" % ", ".join(map(str, bad[:3])))

    # 3. 단계 연결성 — 각 단계의 생성물은 목표이거나 다른 단계의 반응물이어야 한다
    products = [s["canonical_product"] for s in rxns]
    all_reactants = set()
    for s in rxns:
        all_reactants.update(s["canonical_reactants"])
    disconnected = [p for p in products
                    if p != route["target_canonical_smiles"] and p not in all_reactants]
    res["steps_connected"] = not disconnected
    if disconnected:
        problems.append("상위 단계와 연결되지 않는 생성물이 있다: %s"
                        % ", ".join(map(str, disconnected[:3])))

    # 4. 순환 — 어떤 분자가 자신의 전구체로 다시 나타나는가
    cyclic = [s["step_id"] for s in rxns
              if s["canonical_product"] in s["canonical_reactants"]]
    res["no_cycle"] = not cyclic
    if cyclic:
        problems.append("반응물과 생성물이 같은 단계가 있다: %s" % ", ".join(cyclic))

    # 5. 고립 노드 — 반응 수가 0인데 목표가 재고에 없는 경우 등
    if route["total_reaction_count"] == 0:
        res["no_isolated_node"] = None
        warnings.append("반응 단계가 없어 연결성을 판정할 수 없다")
    else:
        # 목표에서 역방향으로 도달 가능한 분자 집합을 만든다
        reachable = {route["target_canonical_smiles"]}
        changed = True
        while changed:
            changed = False
            for s in rxns:
                if s["canonical_product"] in reachable:
                    for r_ in s["canonical_reactants"]:
                        if r_ not in reachable:
                            reachable.add(r_)
                            changed = True
        orphan = [s["step_id"] for s in rxns
                  if s["canonical_product"] not in reachable]
        res["no_isolated_node"] = not orphan
        if orphan:
            problems.append("목표 분자에서 도달할 수 없는 단계가 있다: %s"
                            % ", ".join(orphan))

    # 6. 말단 재고 상태
    unknown_stock = [sm["canonical_smiles"] for sm in route["starting_materials"]
                     if sm["in_stock"] is None]
    res["leaf_stock_known"] = not unknown_stock
    if unknown_stock:
        warnings.append("재고 상태를 알 수 없는 말단 물질이 있다")

    # 7. 반복 등장 화합물
    counts = Counter()
    for s in rxns:
        counts.update(s["canonical_reactants"])
        if s["canonical_product"]:
            counts[s["canonical_product"]] += 1
    repeated = {k: v for k, v in counts.items() if v > 1}
    # 중간체가 한 단계의 생성물이면서 다음 단계의 반응물인 것은 정상이다.
    explained = {}
    for k, v in repeated.items():
        as_prod = sum(1 for s in rxns if s["canonical_product"] == k)
        as_react = sum(1 for s in rxns if k in s["canonical_reactants"])
        explained[k] = {"as_product": as_prod, "as_reactant": as_react,
                        "explained": as_prod >= 1 and as_react >= 1}
    unexplained = [k for k, v in explained.items() if not v["explained"]]
    res["repeated_compounds_explained"] = not unexplained
    if unexplained:
        warnings.append("반복 등장을 중간체로 설명할 수 없는 화합물이 있다: %s"
                        % ", ".join(unexplained[:3]))

    # 8. solved 상태 일관성
    solved = route["route_solved"]
    stock_flags = [sm["in_stock"] for sm in route["starting_materials"]]
    if not stock_flags or any(v is None for v in stock_flags):
        # 재고 상태를 모르는 말단이 있으면 '재고에 없음'으로 단정하지 않는다.
        all_in_stock = None
    else:
        all_in_stock = all(bool(v) for v in stock_flags)
    if solved is None or all_in_stock is None:
        res["solved_flag_consistent"] = None
        warnings.append("solved 상태를 대조할 정보가 부족하다")
    else:
        ok = bool(solved) == bool(all_in_stock)
        res["solved_flag_consistent"] = ok
        if not ok:
            problems.append("원본 solved 상태(%s)와 말단 재고 상태(%s)가 어긋난다"
                            % (solved, all_in_stock))

    # 9. 반응물-생성물 구조 관계
    #    생성물의 중원자 수가 반응물 합을 넘지 않는지만 본다.
    #    시약·촉매가 생략되므로 '적다'는 것은 결함이 아니다.
    rel_issues = []
    for s in rxns:
        hp = _heavy_atoms(s["canonical_product"], registry)
        hr = [_heavy_atoms(x, registry) for x in s["canonical_reactants"]]
        if hp is None or any(h is None for h in hr):
            rel_issues.append((s["step_id"], "판정 불가"))
            continue
        if hp > sum(hr):
            rel_issues.append((s["step_id"],
                               "생성물 중원자 %d > 반응물 합 %d" % (hp, sum(hr))))
    hard = [x for x in rel_issues if x[1] != "판정 불가"]
    if hard:
        res["reactant_product_related"] = False
        problems.append("반응물보다 생성물의 중원자가 많은 단계가 있다: %s"
                        % ", ".join("%s(%s)" % x for x in hard[:3]))
    elif rel_issues:
        res["reactant_product_related"] = None
        warnings.append("일부 단계의 구조 관계를 판정하지 못했다")
    else:
        res["reactant_product_related"] = True

    # 10. 템플릿/매핑 정보
    missing = [s["step_id"] for s in rxns
               if not s["template_identifier"] and
               s["atom_mapping_status"] != "available"]
    res["template_or_mapping_present"] = not missing
    if missing:
        warnings.append("템플릿·매핑 정보가 없는 단계가 있다: %s" % ", ".join(missing[:3]))

    # 단계별 경고 반영
    for s in rxns:
        for w in s["warnings"]:
            warnings.append("%s: %s" % (s["step_id"], w))

    # 상태 판정
    undetermined = [k for k, v in res.items() if v is None]
    if problems:
        status = "invalid"
    elif len(undetermined) >= 3:
        status = "insufficient_data"
    elif warnings or undetermined:
        status = "valid_with_warnings"
    else:
        status = "valid"

    return OrderedDict([
        ("route_id", route["route_id"]),
        ("original_rank", route["original_rank"]),
        ("validation_status", status),
        ("checks", res),
        ("structural_problems", problems),
        ("warnings", warnings),
        ("undetermined_checks", undetermined),
        ("repeated_compounds", explained),
    ])


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="합성 경로 그래프 구조 검증")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--strict", action="store_true",
                    help="valid_with_warnings 도 후속 분석에서 제외 후보로 표시한다")
    args = ap.parse_args(argv)

    norm_path = os.path.join(args.output_dir, "normalized_routes.json")
    doc = R.read_json(norm_path)
    routes = doc["routes"]

    # 입력 분자
    target_canonical = None
    target_source = None
    # 목표 분자는 여러 곳에 기록된다. 하나라도 있으면 목표 일치 검사를 한다.
    # raw/ 의 탐색 기록에도 목표가 있으므로, Phase 1 요약 파일이 없는 폴더에서도
    # 이 검사가 조용히 생략되지 않게 한다. 목표 일치는 가장 중요한 검사다.
    candidates = [
        ("validation.json", ("input", "smiles")),
        ("input.json", ("input", "smiles")),
        (os.path.join("raw", "aizynth_summary.json"), ("target_smiles",)),
        (os.path.join("raw", "aizynth_routes_all.json"), ("target_smiles",)),
    ]
    for cand, path in candidates:
        p = os.path.join(args.input_dir, cand)
        data = R.read_json_or_none(p)
        if not data:
            continue
        if len(path) == 2:
            smi = ((data.get(path[0]) or {}).get(path[1])
                   or data.get(path[1]))
        else:
            smi = data.get(path[0])
        if smi:
            from rdkit import Chem
            m = Chem.MolFromSmiles(smi)
            if m is not None:
                target_canonical = Chem.MolToSmiles(m)
                target_source = cand
                break

    registry = R.MoleculeRegistry()
    results = [validate_route(r, registry, target_canonical) for r in routes]

    by_status = Counter(r["validation_status"] for r in results)
    check_fail = Counter()
    check_undet = Counter()
    for r in results:
        for k, v in r["checks"].items():
            if v is False:
                check_fail[k] += 1
            elif v is None:
                check_undet[k] += 1

    out = OrderedDict()
    out["generated_at"] = R.utc_now()
    out["input_target_canonical_smiles"] = target_canonical
    out["input_target_source"] = target_source
    out["route_count"] = len(results)
    out["status_counts"] = OrderedDict(
        (s, by_status.get(s, 0)) for s in STATUS_ORDER)
    out["check_definitions"] = OrderedDict(CHECKS)
    out["check_failure_counts"] = OrderedDict(sorted(check_fail.items()))
    out["check_undetermined_counts"] = OrderedDict(sorted(check_undet.items()))
    out["strict_validation"] = bool(args.strict)
    out["notice"] = ("구조적 연결성 확인은 실험적 합성 가능성을 뜻하지 않는다. "
                     "시약·염기·촉매·부산물이 생략될 수 있으므로 원자 수 불일치만으로 "
                     "반응 불가로 판정하지 않았다.")
    out["routes"] = results

    R.write_json(os.path.join(args.output_dir, "route_validation.json"), out)

    rows = []
    for r in results:
        row = OrderedDict([
            ("route_id", r["route_id"]),
            ("original_rank", r["original_rank"]),
            ("validation_status", r["validation_status"]),
            ("structural_problem_count", len(r["structural_problems"])),
            ("warning_count", len(r["warnings"])),
            ("undetermined_check_count", len(r["undetermined_checks"])),
        ])
        for k, _ in CHECKS:
            v = r["checks"].get(k)
            row["check_" + k] = {True: "pass", False: "fail", None: "undetermined"}[v]
        rows.append(row)
    R.write_csv(os.path.join(args.output_dir, "route_validation.csv"), rows)

    # 보고서
    lines = ["# 합성 경로 구조 검증 결과", "",
             "생성 시각: %s" % out["generated_at"], "",
             "## 검사 대상", "",
             "- 경로 수: %d" % len(results),
             "- 입력 목표 분자(canonical): `%s`" % (target_canonical or "확인 불가"),
             "- 목표 분자 출처: %s" % (target_source or "없음"), "",
             "## 상태별 집계", "",
             "| 상태 | 경로 수 |", "|---|---:|"]
    for s in STATUS_ORDER:
        lines.append("| %s | %d |" % (s, by_status.get(s, 0)))
    lines += ["", "## 검사 항목별 결과", "",
              "| 항목 | 설명 | 실패 | 판정 불가 |", "|---|---|---:|---:|"]
    for k, desc in CHECKS:
        lines.append("| `%s` | %s | %d | %d |"
                     % (k, desc, check_fail.get(k, 0), check_undet.get(k, 0)))
    lines += ["", "## 해석상 주의", "", out["notice"], ""]

    bad = [r for r in results if r["structural_problems"]]
    lines += ["## 구조적 결함이 있는 경로", ""]
    if not bad:
        lines.append("없음.")
    else:
        for r in bad:
            lines.append("- **%s**: %s" % (r["route_id"],
                                           "; ".join(r["structural_problems"])))
    lines.append("")
    with open(os.path.join(args.output_dir, "route_validation_report.md"),
              "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print("경로 %d개 검증. " % len(results) +
          ", ".join("%s %d" % (s, by_status.get(s, 0)) for s in STATUS_ORDER
                    if by_status.get(s, 0)))
    if check_fail:
        print("실패한 검사 항목: %s" % dict(check_fail))
    if check_undet:
        print("판정 불가 항목: %s" % dict(check_undet))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
