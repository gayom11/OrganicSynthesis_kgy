# -*- coding: utf-8 -*-
"""경로 중복을 세 수준으로 나누어 분석한다.

Level 1 원본 표기 중복 : JSON key 순서, 반응물 배열 순서, SMILES 표기,
                        노드 저장 순서만 다른 경우
Level 2 구조적 완전 중복 : 그래프 전체 구조(분자 + 반응 연결)가 같은 경우
Level 3 반응 전략 유사성 : 완전 중복은 아니지만 핵심 반응·중간체를 공유하는 경우
                        (여기서는 제거하지 않고 관계만 기록한다)

원본 경로는 삭제하지 않는다. 분석 대상에서만 제외하고 매핑을 남긴다.

집계 항등식(서로 겹치지 않게 정의):
  원본 경로 수 = 고유 경로 수 + 완전 중복으로 제외한 수 + 기타 사유로 제외한 수

입력: normalized_routes.json , route_validation.json
출력: route_signatures.json , duplicate_mapping.csv , unique_routes.json ,
      deduplication_summary.json , deduplication_report.md
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R

EXCLUDE_STATUSES = ("invalid", "insufficient_data")


def level1_fingerprint(route):
    """표기·순서를 정규화하지 않은 '원본 그대로' 지문.

    canonical 서명과 달리 반응물 배열 순서와 원본 SMILES 표기를 그대로 쓴다.
    이 지문이 다른데 Level 2 서명이 같으면 '표기/순서만 다른 중복'이다.
    """
    parts = []
    for step in route["reactions"]:
        parts.append("%s>>%s" % (".".join(step["reactant_smiles"] or []),
                                 step["product_smiles"]))
    return R.sha256_text("||".join(parts))[:32]


def strategy_key(route):
    """Level 3 비교용. 핵심 반응 유형의 multiset 과 형성 결합 순서."""
    classes = tuple(sorted(s.get("reaction_class") or R.UNKNOWN
                           for s in route["reactions"]))
    # 정방향 순서(목표에서 먼 단계가 먼저)
    forward = tuple((s.get("reaction_class") or R.UNKNOWN)
                    for s in sorted(route["reactions"],
                                    key=lambda x: -(x["depth_from_target"] or 0)))
    return classes, forward


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="합성 경로 중복 제거")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--strict-validation", action="store_true",
                    help="valid_with_warnings 경로도 분석에서 제외한다")
    args = ap.parse_args(argv)

    out = args.output_dir
    doc = R.read_json(os.path.join(out, "normalized_routes.json"))
    routes = doc["routes"]
    val = R.read_json(os.path.join(out, "route_validation.json"))
    status = {r["route_id"]: r["validation_status"] for r in val["routes"]}

    registry = R.MoleculeRegistry()

    # 원본 트리를 다시 읽어 서명을 만든다 (정규화 과정에서 구조를 잃지 않도록)
    raw_doc = R.read_json(os.path.join(args.input_dir, "raw",
                                       "aizynth_routes_all.json"))
    trees = raw_doc["routes"]

    sigs = []
    for route, tree in zip(routes, trees):
        s_struct = R.route_signature(tree, registry, include_template=False)
        s_tmpl = R.route_signature(tree, registry, include_template=True)
        sigs.append(OrderedDict([
            ("route_id", route["route_id"]),
            ("original_rank", route["original_rank"]),
            ("original_route_id", route["original_route_id"]),
            ("validation_status", status.get(route["route_id"], R.UNKNOWN)),
            ("level1_fingerprint", level1_fingerprint(route)),
            ("canonical_signature", s_struct),
            ("route_hash", R.route_hash(s_struct)),
            ("canonical_signature_with_template", s_tmpl),
            ("route_hash_with_template", R.route_hash(s_tmpl)),
            ("total_reaction_count", route["total_reaction_count"]),
            ("original_route_score", route["original_route_score"]),
        ]))

    # --- 기타 사유 제외 (중복 판정 전에 먼저 적용) -----------------------
    bad_statuses = set(EXCLUDE_STATUSES)
    if args.strict_validation:
        bad_statuses.add("valid_with_warnings")
    excluded_other = [s for s in sigs if s["validation_status"] in bad_statuses]
    excluded_ids = {s["route_id"] for s in excluded_other}
    pool = [s for s in sigs if s["route_id"] not in excluded_ids]

    # --- Level 2: 구조적 완전 중복 ---------------------------------------
    groups = OrderedDict()
    for s in pool:
        groups.setdefault(s["route_hash"], []).append(s)

    mapping_rows = []
    unique_ids = []
    duplicate_ids = []
    for h, members in groups.items():
        # 대표는 원본 순위가 가장 앞선 경로
        members_sorted = sorted(members, key=lambda x: x["original_rank"])
        rep = members_sorted[0]
        unique_ids.append(rep["route_id"])
        for m in members_sorted:
            is_rep = m["route_id"] == rep["route_id"]
            if not is_rep:
                duplicate_ids.append(m["route_id"])
            # 표기만 다른지 / 템플릿까지 같은지 구분
            if is_rep:
                dtype = "representative"
                reason = "이 서명 그룹의 대표 경로"
            elif m["level1_fingerprint"] == rep["level1_fingerprint"]:
                dtype = "level1_identical_serialization"
                reason = "원본 표기까지 동일하다"
            elif m["route_hash_with_template"] == rep["route_hash_with_template"]:
                dtype = "level2_structural_duplicate"
                reason = ("분자·반응 연결 구조와 템플릿이 모두 같고 표기나 "
                          "배열 순서만 다르다")
            else:
                dtype = "level2_structural_duplicate_different_template"
                reason = ("분자·반응 연결 구조는 같지만 적용된 반응 템플릿이 다르다. "
                          "같은 전구체에서 같은 생성물을 만들므로 구조적으로는 "
                          "동일한 변환이다")
            mapping_rows.append(OrderedDict([
                ("original_route_id", m["route_id"]),
                ("representative_route_id", rep["route_id"]),
                ("duplicate_type", dtype),
                ("removal_reason", reason),
                ("canonical_signature", m["canonical_signature"]),
                ("route_hash", m["route_hash"]),
                ("route_hash_with_template", m["route_hash_with_template"]),
                ("comparison_basis",
                 "canonical isomeric SMILES + 반응물 집합 정렬 + 그래프 topology"),
                ("source_file", "raw/aizynth_routes_all.json"),
                ("source_index", m["original_route_id"]),
                ("original_rank", m["original_rank"]),
            ]))

    for s in excluded_other:
        mapping_rows.append(OrderedDict([
            ("original_route_id", s["route_id"]),
            ("representative_route_id", None),
            ("duplicate_type", "excluded_not_duplicate"),
            ("removal_reason", "구조 검증 상태가 %s 이라 분석에서 제외"
             % s["validation_status"]),
            ("canonical_signature", s["canonical_signature"]),
            ("route_hash", s["route_hash"]),
            ("route_hash_with_template", s["route_hash_with_template"]),
            ("comparison_basis", "route_validation.json"),
            ("source_file", "raw/aizynth_routes_all.json"),
            ("source_index", s["original_route_id"]),
            ("original_rank", s["original_rank"]),
        ]))

    # --- Level 3: 전략 유사성 (제거하지 않음) ------------------------------
    by_id = {r["route_id"]: r for r in routes}
    strat = OrderedDict()
    for rid in unique_ids:
        classes, forward = strategy_key(by_id[rid])
        strat.setdefault(("|".join(classes), "|".join(forward)), []).append(rid)
    level3 = [OrderedDict([
        ("reaction_class_multiset", k[0]),
        ("forward_class_order", k[1]),
        ("route_count", len(v)),
        ("route_ids", v),
    ]) for k, v in sorted(strat.items(), key=lambda x: -len(x[1]))]

    # 공통 중간체 기준 유사 관계
    inter = {}
    for rid in unique_ids:
        for sm in by_id[rid]["intermediate_smiles"]:
            inter.setdefault(sm, []).append(rid)
    shared_intermediates = [OrderedDict([
        ("intermediate_smiles", k), ("route_count", len(v)), ("route_ids", v)])
        for k, v in sorted(inter.items(), key=lambda x: -len(x[1])) if len(v) > 1]

    # --- 집계 ------------------------------------------------------------
    n_orig = len(sigs)
    n_unique = len(unique_ids)
    n_dup = len(duplicate_ids)
    n_other = len(excluded_other)
    identity_ok = (n_orig == n_unique + n_dup + n_other)

    dtype_counts = Counter(r["duplicate_type"] for r in mapping_rows)
    level1_only = sum(1 for r in mapping_rows
                      if r["duplicate_type"] == "level1_identical_serialization")

    summary = OrderedDict()
    summary["generated_at"] = R.utc_now()
    summary["strict_validation"] = bool(args.strict_validation)
    summary["original_route_count"] = n_orig
    summary["excluded_by_validation_count"] = n_other
    summary["exact_duplicate_count"] = n_dup
    summary["unique_route_count"] = n_unique
    summary["count_identity_holds"] = identity_ok
    summary["count_identity_expression"] = (
        "%d (원본) = %d (고유) + %d (완전 중복) + %d (검증 사유 제외)"
        % (n_orig, n_unique, n_dup, n_other))
    summary["duplicate_type_counts"] = OrderedDict(dtype_counts.most_common())
    summary["level1_identical_serialization_count"] = level1_only
    summary["distinct_structural_signature_count"] = len(groups)
    summary["distinct_signature_with_template_count"] = len(
        {s["route_hash_with_template"] for s in pool})
    summary["level3_strategy_group_count"] = len(level3)
    summary["level3_groups"] = level3
    summary["shared_intermediate_count"] = len(shared_intermediates)
    summary["shared_intermediates"] = shared_intermediates[:50]
    summary["method_notice"] = (
        "중복 판정은 입체화학을 보존한 canonical SMILES 와 그래프 topology 로 한다. "
        "문자열 유사성만으로 제거하지 않는다. 서로 다른 입체이성질체·protonation "
        "state·염/free base·위치이성질체는 같은 구조로 취급하지 않는다.")

    R.write_json(os.path.join(out, "route_signatures.json"), OrderedDict([
        ("generated_at", R.utc_now()),
        ("route_count", len(sigs)),
        ("signatures", sigs),
    ]))
    R.write_csv(os.path.join(out, "duplicate_mapping.csv"), mapping_rows)
    R.write_json(os.path.join(out, "deduplication_summary.json"), summary)

    unique_doc = OrderedDict()
    unique_doc["generated_at"] = R.utc_now()
    unique_doc["source"] = doc["source"]
    unique_doc["unique_route_count"] = n_unique
    unique_doc["selection_rule"] = ("같은 구조 서명 그룹에서 원본 순위가 가장 앞선 "
                                    "경로를 대표로 둔다")
    unique_doc["routes"] = [by_id[rid] for rid in unique_ids]
    R.write_json(os.path.join(out, "unique_routes.json"), unique_doc)

    lines = ["# 합성 경로 중복 제거 결과", "",
             "생성 시각: %s" % summary["generated_at"], "",
             "## 집계", "",
             "| 항목 | 경로 수 |", "|---|---:|",
             "| 원본 경로 | %d |" % n_orig,
             "| 구조 검증 사유로 제외 | %d |" % n_other,
             "| 구조적 완전 중복으로 제외 | %d |" % n_dup,
             "| 분석에 포함한 고유 경로 | %d |" % n_unique,
             "", "항등식: %s" % summary["count_identity_expression"],
             "", "일치 여부: **%s**" % ("맞음" if identity_ok else "틀림"),
             "", "## 중복 유형별", "",
             "| 유형 | 경로 수 |", "|---|---:|"]
    for k, v in dtype_counts.most_common():
        lines.append("| `%s` | %d |" % (k, v))
    lines += ["", "## Level 3 전략 유사성 (제거하지 않음)", "",
              "완전 중복이 아니어서 모두 분석에 남긴다. 반응 유형 구성과 정방향 "
              "순서가 같은 경로를 묶은 결과이다.", "",
              "| 반응 유형 구성 | 정방향 순서 | 경로 수 |", "|---|---|---:|"]
    for g in level3:
        lines.append("| %s | %s | %d |" % (g["reaction_class_multiset"],
                                           g["forward_class_order"],
                                           g["route_count"]))
    lines += ["", "## 여러 경로가 공유하는 중간체", "",
              "| 중간체 | 공유 경로 수 |", "|---|---:|"]
    for s in shared_intermediates[:20]:
        lines.append("| `%s` | %d |" % (s["intermediate_smiles"], s["route_count"]))
    if not shared_intermediates:
        lines.append("| (없음) | 0 |")
    lines += ["", "## 판정 기준", "", summary["method_notice"], ""]
    with open(os.path.join(out, "deduplication_report.md"), "w",
              encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print("원본 %d / 고유 %d / 완전 중복 %d / 검증 제외 %d  → 항등식 %s"
          % (n_orig, n_unique, n_dup, n_other, "맞음" if identity_ok else "틀림"))
    print("중복 유형: %s" % dict(dtype_counts))
    print("Level 3 전략 유사군: %d, 공유 중간체: %d종"
          % (len(level3), len(shared_intermediates)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
