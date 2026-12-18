# -*- coding: utf-8 -*-
"""Solar Pro4 가 절 단위로 쓴 글을 보고서 한 편으로 합친다.

합치기만 한다. **본문을 고치지 않는다.** 절 번호 순으로 이어 붙이고,
어느 파일에서 왔는지 기록한다.

쓰는 파일:
  <결과>/report_generation/raw/section_NN.md   절 하나씩
  <결과>/report_generation/raw/solar_pro4_part1_sections_1_10.md
                                               1차 산출물 (있으면)

section_NN.md 가 있으면 그것이 우선이다. 같은 번호가 1차 산출물에도
있으면 section_NN.md 로 갈음한다. Solar Pro4 가 줄여서 다시 쓴 것이기
때문이다.

사용: python assemble_report.py --root <저장소> [--results-dir ...] [--out ...]
"""
import argparse
import hashlib
import io
import json
import os
import re

DEFAULT_RESULTS_REL = "results/vortioxetine_full"


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def split_sections(text):
    """## N. 제목 단위로 쪼갠다."""
    L = text.splitlines()
    idx = [(n, l) for n, l in enumerate(L) if re.match(r"^## \d+\.", l)]
    out = {}
    head = "\n".join(L[:idx[0][0]]).rstrip() if idx else ""
    for i, (n, l) in enumerate(idx):
        end = idx[i + 1][0] if i + 1 < len(idx) else len(L)
        num = int(re.match(r"^## (\d+)\.", l).group(1))
        out[num] = "\n".join(L[n:end]).rstrip()
    return head, out


def fix_image_width(text, cm):
    """그림 폭을 하나로 맞춘다.

    경로와 같은 이유로 여기서 한다. 폭은 쪽수에 직접 걸린다 — 재 보니
    14cm 짜리 그림 한 장이 0.73쪽, 12cm 는 0.53쪽이었다. 절 파일을 쓰는
    쪽은 전체 쪽수를 모른다.

    12cm 는 사용자가 고른 값이다. 실제 원고에서는 9장 가운데 1장만
    12cm 이고 8장이 14cm 로 남아 있었다.
    """
    changed = []

    def one(m):
        head, w = m.group(1), m.group(2)
        if w is not None and abs(float(w) - cm) < 1e-9:
            return m.group(0)
        changed.append((w, cm))
        return "%s{width=%g}" % (head, cm)

    out = re.sub(r"(!\[[^\]]*\]\([^)]+?\))(?:\{width=([\d.]+)\})?",
                 one, text)
    return out, changed


def fix_image_paths(text, root, out_dir):
    """그림 경로를 보고서가 놓이는 자리에서 열리도록 고친다.

    이것은 본문을 고치는 것이 아니다. 경로는 글이 아니라 파일 위치이고,
    보고서가 어느 폴더에 저장되는지는 합치는 이 단계에서만 안다. 절
    파일을 쓰는 쪽은 자기가 어디에 놓일지 모른다.

    실제로 섞여 있었다. 그림 9개 가운데 3개는 '../results/...' 인데
    6개는 '../' 가 빠진 'results/...' 였다. 보고서는 report/ 안에 있으니
    뒤의 6개는 열리지 않는다. 바뀐 자리는 기록에 남긴다.
    """
    changed = []

    def one(m):
        alt, path = m.group(1), m.group(2).strip()
        if re.match(r"^[a-z]+://", path):
            return m.group(0)
        # 저장소 뿌리에서 본 실제 파일을 찾는다.
        bare = re.sub(r"^(\.\./)+", "", path.replace("\\", "/"))
        abs_path = os.path.join(root, *bare.split("/"))
        if not os.path.isfile(abs_path):
            return m.group(0)        # 없는 파일은 손대지 않는다. 검증기가 잡는다.
        want = os.path.relpath(abs_path, out_dir).replace("\\", "/")
        if want == path:
            return m.group(0)
        changed.append((path, want))
        return "![%s](%s)" % (alt, want)

    return re.sub(r"!\[([^\]]*)\]\(([^)]+?)\)", one, text), changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_REL)
    ap.add_argument("--out", default=None,
                    help="저장할 .md. 기본은 report/<물질>_synthesis_report.md")
    ap.add_argument("--figure-width", type=float, default=12.0,
                    help="그림 폭(cm). 쪽수에 직접 걸린다. 기본 12.")
    a = ap.parse_args()

    root = os.path.abspath(a.root)
    rel = a.results_dir.replace("\\", "/").rstrip("/")
    RAW = os.path.join(root, *rel.split("/"), "report_generation", "raw")
    OUT = os.path.join(root, *rel.split("/"), "report_generation")

    if not os.path.isdir(RAW):
        print("raw 폴더가 없다: %s" % RAW)
        return 2

    sections, source_of, head = {}, {}, ""

    # 보존해 둔 산출물을 먼저 깐다. 파일 이름이 아니라 들어 있는 절
    # 번호로 자리를 잡으므로, 한 파일에 여러 절이 있어도 된다.
    #
    # 1차 산출물 하나만 깔던 때에는 문제가 있었다. 2차 산출물
    # (11~13절)이 section_11.md 한 파일에 들어왔는데, 3차에서 모델이
    # 그 파일에 11절만 다시 쓰면 12·13절이 사라졌다. 보존본을 모두
    # 밑에 깔아 그런 일이 없게 한다.
    for name in sorted(os.listdir(RAW)):
        if not re.match(r"^solar_pro4_part\d+_sections_.*\.md$", name):
            continue
        h, secs = split_sections(io.open(os.path.join(RAW, name),
                                        encoding="utf-8").read())
        for num, body in secs.items():
            sections[num] = body
            source_of[num] = name
        if h and not head:
            head = h

    # section_NN.md 로 덮는다
    for name in sorted(os.listdir(RAW)):
        m = re.match(r"^section_(\d+)\.md$", name)
        if not m:
            continue
        num = int(m.group(1))
        text = io.open(os.path.join(RAW, name), encoding="utf-8").read()
        h, secs = split_sections(text)
        if secs:
            for n2, body in secs.items():
                sections[n2] = body
                source_of[n2] = name
        else:
            # 제목 줄이 없으면 파일 전체를 그 절로 본다
            sections[num] = text.rstrip()
            source_of[num] = name
        if h and not head:
            head = h

    if not sections:
        print("합칠 절이 없다")
        return 2

    order = sorted(sections)
    parts = ([head] if head else []) + [sections[n] for n in order]
    report = "\n\n".join(p for p in parts if p).rstrip() + "\n"

    if a.out:
        out_path = os.path.abspath(a.out)
    else:
        try:
            import sys
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from build_opencode_package import target_record, substance_slug
            slug = substance_slug(target_record(root, rel), rel)
        except Exception:
            slug = os.path.basename(rel).replace("_full", "")
        out_path = os.path.join(root, "report", "%s_synthesis_report.md" % slug)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    report, path_fixes = fix_image_paths(report, root,
                                         os.path.dirname(out_path))
    report, width_fixes = fix_image_width(report, a.figure_width)
    io.open(out_path, "w", encoding="utf-8").write(report)

    record = {
     "image_path_fixes": [{"was": a, "now": b} for a, b in path_fixes],
     "image_width_fixes": [{"was": w, "now": c} for w, c in width_fixes],
     "figure_width_cm": a.figure_width,
     "assembled_from": [{"section": n, "file": source_of[n],
                         "chars": len(sections[n])} for n in order],
     "sections": len(order),
     "section_numbers": order,
     "missing_sections": [n for n in range(1, max(order) + 1)
                          if n not in sections],
     "chars": len(report),
     "lines": len(report.splitlines()),
     "sha256": sha(report),
     "output": os.path.relpath(out_path, root).replace("\\", "/"),
     "edited_by_coding_agent": False,
     "note": "이어 붙이기만 했다. 글자를 고치지 않았다. 본문은 "
             "Solar Pro4 가 썼다.",
    }
    json.dump(record, io.open(os.path.join(OUT, "assembly_record.json"), "w",
                              encoding="utf-8"), ensure_ascii=False, indent=1)

    print("보고서를 합쳤다: %s" % record["output"])
    print("  절 %d개, %d줄, %d자" % (len(order), record["lines"],
                                   record["chars"]))
    for n in order:
        print("    %2d절  %-42s %6d자"
              % (n, source_of[n], len(sections[n])))
    if record["missing_sections"]:
        print("  빠진 절: %s" % record["missing_sections"])
    print()
    print("기록: report_generation/assembly_record.json")
    print()
    print("다음: python skill/synthesis-report/scripts/verify_report.py "
          "--root . --report %s" % record["output"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
