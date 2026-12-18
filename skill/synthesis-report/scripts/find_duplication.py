# -*- coding: utf-8 -*-
"""보고서에서 같은 말을 두 번 한 문장을 찾는다.

'줄여라' 는 통하지 않았다. 모델은 글자 수를 정확히 세서 보고하고도
2자만 줄였다. 무엇을 뺄지 모르기 때문이다. 그래서 뺄 문장을 콕 집어
준다.

뒤에 나오는 절의 문장을 뺄 후보로 본다. 앞 절이 먼저 설명하고 뒤
절이 되풀이하는 꼴이 많기 때문이다. 다만 11절(종합 논의)은 각 절의
한계를 모아 놓은 자리이므로, 11절 쪽을 빼라고 한다.

판단은 사람이 한다. 이 스크립트는 후보만 적는다. 본문을 고치지 않는다.

사용: python find_duplication.py --root <저장소> --report <보고서.md>
        [--threshold 0.62] [--json <경로>]
"""
import argparse
import difflib
import io
import json
import os
import re


def split_sections(text):
    L = text.split("\n")
    idx = [(n, l) for n, l in enumerate(L) if re.match(r"^## \d+\.", l)]
    out = {}
    for i, (n, l) in enumerate(idx):
        end = idx[i + 1][0] if i + 1 < len(idx) else len(L)
        out[int(re.match(r"^## (\d+)\.", l).group(1))] = "\n".join(L[n:end])
    return out


def sentences(text, min_len=25):
    """문장으로 쪼갠다. 그림과 표는 뺀다."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    out = []
    for s in re.split(r"(?<=다[.])\s+|\n", text):
        s = s.strip(" -*|#")
        if len(s) >= min_len and not s.startswith("|"):
            out.append(s)
    return out


def find(secs, threshold):
    items = [(n, s) for n in sorted(secs) for s in sentences(secs[n])]
    pairs = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a[0] == b[0]:
                continue
            r = difflib.SequenceMatcher(None, a[1], b[1]).ratio()
            if r >= threshold:
                # 뺄 쪽을 고른다. 11절은 모아 놓는 자리라 11절 쪽을 뺀다.
                if a[0] == 11:
                    drop, keep = a, b
                elif b[0] == 11:
                    drop, keep = b, a
                else:
                    drop, keep = (b, a) if b[0] > a[0] else (a, b)
                pairs.append({"similarity": round(r, 3),
                              "drop_section": drop[0], "drop_text": drop[1],
                              "keep_section": keep[0], "keep_text": keep[1]})
    pairs.sort(key=lambda p: (-p["similarity"], p["drop_section"]))
    return pairs


def default_out(root, results_dir, report_path):
    """기록을 어디에 둘지 고른다. 물질 이름을 코드에 박지 않는다.

    --results-dir 를 주면 그것을 쓴다. 없으면 보고서 파일 이름
    (<물질>_synthesis_report.md)에서 물질을 떼어 results/<물질>_full
    또는 results/<물질> 가운데 있는 쪽을 쓴다. 둘 다 없으면 보고서가
    있는 폴더에 둔다.
    """
    if results_dir:
        base = os.path.join(root, *results_dir.replace("\\", "/").split("/"))
    else:
        stem = os.path.basename(report_path)
        stem = re.sub(r"_synthesis_report\.md$", "", stem)
        stem = re.sub(r"\.md$", "", stem)
        base = None
        for cand in ("%s_full" % stem, stem):
            d = os.path.join(root, "results", cand)
            if os.path.isdir(d):
                base = d
                break
        if base is None:
            return os.path.join(os.path.dirname(report_path),
                                "duplication.json")
    return os.path.join(base, "report_generation", "validation",
                        "duplication.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--threshold", type=float, default=0.62)
    ap.add_argument("--results-dir", default=None,
                    help="결과 폴더. 없으면 보고서 이름에서 찾는다.")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()

    path = a.report if os.path.isabs(a.report) else os.path.join(a.root, a.report)
    secs = split_sections(io.open(path, encoding="utf-8").read())
    pairs = find(secs, a.threshold)

    by_sec = {}
    for p in pairs:
        by_sec.setdefault(p["drop_section"], []).append(p)

    print("닮은 문장 짝 %d개 (유사도 %.2f 이상)" % (len(pairs), a.threshold))
    print("절마다 뺄 후보:")
    saved = 0
    for n in sorted(by_sec):
        chars = sum(len(p["drop_text"]) for p in by_sec[n])
        saved += chars
        print("  %2d절  %2d문장  %s자" % (n, len(by_sec[n]), format(chars, ",")))
    print("  빼면 줄어드는 양: 약 %s자" % format(saved, ","))

    rec = {"threshold": a.threshold, "pairs": pairs,
           "chars_if_dropped": saved,
           "note": "후보만 적는다. 본문은 고치지 않았다. 어느 쪽을 뺄지는 "
                   "11절이면 11절, 아니면 뒤에 나오는 절로 정했다."}
    out = a.json or os.path.join(default_out(a.root, a.results_dir, path))
    d = os.path.dirname(out)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    io.open(out, "w", encoding="utf-8", newline="\n").write(
        json.dumps(rec, ensure_ascii=False, indent=1))
    print("기록: %s" % os.path.relpath(out, a.root).replace("\\", "/"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
