"""phase8_summary.md 안의 물성 표를 결과 파일에서 다시 만든다.

손으로 숫자를 옮겨 적지 않는다. 문서와 원본이 어긋나면 원본을 따른다.
표의 머리글 줄을 찾아 그 아래 본문 줄만 갈아 끼우고, 나머지 글은 건드리지 않는다.
"""

import argparse
import io
import json
import os
import sys

MARK_MAIN = "| 분자 ID | 관련 반응 |"
MARK_COMPARE = "| 분자 | 물성 | 예측값 |"
MARK_MP = "| 분자 | Adapted Joback |"

PROP_LABEL = {
    "melting_point": "녹는점",
    "boiling_point": "끓는점",
    "log_kow": "log Kow",
    "water_solubility": "물 용해도",
    "vapor_pressure": "증기압",
}


def load(path):
    with io.open(path, encoding="utf-8") as fh:
        return json.load(fh)


def g(v, fmt="%.4G"):
    """값이 없으면 숫자를 지어내지 않고 빈칸 표시를 쓴다."""
    return "-" if v is None else fmt % v


def main_table(mols, reactions_of):
    rows = []
    for m in mols:
        mid = m["molecule_id"]
        src = ("EPI Suite 예측 + 내장 실험 DB" if m.get("exp_db_matched")
               else "EPI Suite 예측")
        rows.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            mid, reactions_of.get(mid, "-"),
            g(m.get("bp_estimated_c"), "%.2f"),
            g(m.get("mp_estimated_c"), "%.2f"),
            g(m.get("vp_estimated_mmhg")),
            g(m.get("log_kow_estimated"), "%.2f"),
            g(m.get("water_solubility_wskow_mg_l")),
            src))
    return rows


def compare_table(comparisons):
    rows = []
    for c in comparisons:
        exp = c.get("experimental", c.get("experimental_value"))
        if exp is None and c.get("experimental_range"):
            lo, hi = c["experimental_range"]
            exp_s = "%g~%g" % (lo, hi)
        else:
            exp_s = g(exp, "%.2f" if c["property"] == "log_kow" else "%.4G")
        diff = c.get("difference")
        if diff is None:
            diff = c.get("difference_to_range_midpoint")
        fmt = "%.2f" if c["property"] == "log_kow" else "%.4G"
        rows.append("| %s | %s | %s | %s | %s | %s |" % (
            c["molecule_id"], PROP_LABEL.get(c["property"], c["property"]),
            g(c.get("estimated"), fmt), exp_s, g(diff, "%+.2f"),
            (c.get("experimental_source_type") or "-")))
    return rows


def mp_table(mols):
    rows = [m for m in mols if m.get("mp_method_spread_c") is not None]
    rows.sort(key=lambda m: -m["mp_method_spread_c"])
    return ["| %s | %s | %s | %s | %s | %s |" % (
        m["molecule_id"], g(m.get("mp_joback_c"), "%.2f"),
        g(m.get("mp_gold_ogle_c"), "%.2f"), g(m.get("mp_estimated_c"), "%.2f"),
        g(m.get("mp_method_spread_c"), "%.2f"), m.get("mp_method") or "-")
        for m in rows]


def replace_body(lines, marker, new_rows):
    """머리글 줄과 구분선 다음의 표 본문만 갈아 끼운다."""
    for i, line in enumerate(lines):
        if line.startswith(marker):
            j = i + 2  # 머리글 + 구분선
            k = j
            while k < len(lines) and lines[k].lstrip().startswith("|"):
                k += 1
            return lines[:j] + new_rows + lines[k:], k - j
    raise SystemExit("표 머리글을 찾지 못했다: %s" % marker)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--doc", default="docs/phase8_summary.md")
    ap.add_argument("--results-dir", default="results/vortioxetine_full",
                    help="결과 폴더. 다른 물질은 그 물질의 폴더를 준다")
    args = ap.parse_args()
    V = os.path.join(args.root, *args.results_dir.replace("\\", "/")
                     .split("/"), "physicochemical_properties")

    reg = load(os.path.join(V, "property_registry.json"))
    mols = reg["molecules"]
    cmp_ = load(os.path.join(V, "property_comparison.json"))["comparisons"]
    targets = load(os.path.join(V, "phase8_targets.json"))
    tlist = targets.get("molecules", targets if isinstance(targets, list) else [])
    reactions_of = {}
    for t in tlist:
        if not isinstance(t, dict):
            continue
        rx = t.get("reactions") or t.get("related_reactions") or []
        reactions_of[t.get("molecule_id")] = ",".join(rx) if rx else "-"

    path = os.path.join(args.root, args.doc)
    lines = io.open(path, encoding="utf-8").read().splitlines()
    total = 0
    for marker, rows in ((MARK_MAIN, main_table(mols, reactions_of)),
                         (MARK_COMPARE, compare_table(cmp_)),
                         (MARK_MP, mp_table(mols))):
        lines, old_n = replace_body(lines, marker, rows)
        print("%-28s 기존 %d행 -> 새로 %d행" % (marker[:26], old_n, len(rows)))
        total += len(rows)
    io.open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("%s 의 표 본문 %d행을 결과 파일에서 다시 만들었다."
          % (args.doc, total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
