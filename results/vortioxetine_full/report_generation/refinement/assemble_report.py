#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Solar Pro4 가 절마다 쓴 글을 모아 보고서 한 편으로 만든다.

코딩 에이전트는 본문을 쓰지 않는다. 여기서 하는 일은 기계적인 것뿐이다.

  1. `sections/section_NN.md` 를 번호순으로 잇는다.
  2. 표 자리표(`{{TABLE_...}}`)를 미리 뽑아 둔 표 파일로 바꾼다.
  3. 바뀐 절이 없으면 기준본의 그 절을 그대로 쓴다.

표를 자리표로 두는 이유는 두 가지다. 긴 표를 편집 도구로 넣다가 JSON
파싱이 깨진 적이 있고, 표를 사람이 옮겨 적으면 숫자가 틀어질 수 있다.
표는 결과 파일에서 뽑은 그대로 들어가야 한다.
"""
import argparse
import io
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SEC = os.path.join(HERE, "sections")
BASE = os.path.join(HERE, "baseline", "vortioxetine_synthesis_report.md")

TABLES = {
    "{{TABLE_CONDITIONS}}": "condition_table.md",
    "{{TABLE_YIELD_MODELS}}": "yield_model_table.md",
    "{{TABLE_ROUTE_COMPARISON}}": "route_comparison_table.md",
}


def split_sections(text):
    """`## N. 제목` 을 경계로 나눈다. 앞머리는 0번으로 둔다."""
    out, cur, num = {}, [], 0
    for line in text.split("\n"):
        m = re.match(r"^##\s+(\d+)\.", line)
        if m:
            out[num] = "\n".join(cur).rstrip()
            num, cur = int(m.group(1)), [line]
        else:
            cur.append(line)
    out[num] = "\n".join(cur).rstrip()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    base = split_sections(io.open(BASE, encoding="utf-8").read())
    tbl = {k: io.open(os.path.join(HERE, v), encoding="utf-8").read()
           .rstrip() for k, v in TABLES.items()}

    parts, report = [], []
    head = base.get(0, "").strip()
    if head:
        parts.append(head)
    nums = sorted(n for n in base if n > 0)
    for n in nums:
        p = os.path.join(SEC, "section_%02d.md" % n)
        if os.path.isfile(p):
            body = io.open(p, encoding="utf-8").read().rstrip()
            src = "새로 씀"
        else:
            body = base[n]
            src = "기준본 그대로"
        used = []
        for k, v in tbl.items():
            if k in body:
                body = body.replace(k, v)
                used.append(k)
        parts.append(body)
        report.append((n, src, len(body), used))

    text = "\n\n".join(parts).rstrip() + "\n"
    left = re.findall(r"\{\{[A-Z_]+\}\}", text)
    print("  절 %d개 조립" % len(nums))
    for n, src, ln, used in report:
        print("    %2d절  %-12s %5d자%s"
              % (n, src, ln, ("  표 " + ", ".join(used)) if used else ""))
    print("  합계 %d자" % len(text))
    if left:
        print("  !! 바뀌지 않은 자리표가 남았다: %s" % sorted(set(left)))
    missing = [k for k in TABLES if k not in
               "".join(b for _, _, _, u in report for b in u)]
    if missing:
        print("  !! 넣지 못한 표: %s" % missing)
    if a.dry_run:
        print("  (시험 실행이라 저장하지 않았다)")
        return
    io.open(a.out, "w", encoding="utf-8", newline="\n").write(text)
    print("  저장: %s" % a.out)


if __name__ == "__main__":
    main()
