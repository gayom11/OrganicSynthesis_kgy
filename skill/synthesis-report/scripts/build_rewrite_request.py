# -*- coding: utf-8 -*-
"""절을 통째로 다시 쓰게 하는 지시문을 만든다.

앞서 쓰던 방식은 버렸다. '몇 자 이하로 줄여라' 라고만 하면 모델이
Edit 를 되풀이하며 조사와 수식어를 3~5자씩 깎는다. 실제로 Edit 를
409번 불러 125자를 줄였고, 2,028자까지 내려갔다가 2,046자로 되올라
갔다. 수렴하지 않는다.

그래서 이렇게 바꿨다.

  - Edit 를 쓰지 않는다. 절을 읽고 문단 구조를 다시 짜서 Write 한 번에
    저장한다.
  - 글자 수는 하나의 값이 아니라 범위로 준다.
  - 절마다 최초 1회, 필요하면 수정 1회까지만. 못 맞추면 그대로 두고
    사유를 적는다.
  - 같은 수치가 여러 번 나오는 것을 그대로 지킬 필요는 없다.

절마다 얼마나 줄일지는 그 절이 무슨 일을 하는지로 가른다. 배경·요약·
방법·재현성·참고문헌은 많이 줄이고, 합성 경로·조건·수율·문헌 검증·
양자화학·물성·구조 분석은 적게 줄인다. 어느 쪽인지는 개요에 적힌 절
제목으로 가린다. 물질 이름이나 절 번호를 코드에 박지 않는다.

사용:
  python build_rewrite_request.py --root <저장소> [--results-dir ...]
      [--report <보고서.md>] [--target-pages 20] [--batch 3]
"""
import argparse
import io
import json
import os
import re
import sys

DEFAULT_RESULTS_REL = "results/vortioxetine_full"
FIG_WIDTH_CM = 12
FIG_PAGES = 0.53      # 12cm 그림 한 장의 쪽수. 측정 4점으로 맞춘 값.

# 절이 무슨 일을 하는지로 가른다. 제목에 이 낱말이 있으면 그 무리다.
COMPRESS_HARD = ("요약", "표지", "목적", "범위", "방법", "모델과",
                 "종합", "결론", "재현", "참고문헌", "서론", "개요")
PRESERVE = ("경로", "조건", "수율", "문헌 검증", "양자", "MOPAC", "물성",
            "EPI", "구조", "접근성", "시각화", "비교")


def load(path, default=None):
    try:
        return json.load(io.open(path, encoding="utf-8"))
    except Exception:
        return default


def split_sections(text):
    L = text.split("\n")
    idx = [(n, l) for n, l in enumerate(L) if re.match(r"^## \d+\.", l)]
    out, titles = {}, {}
    for i, (n, l) in enumerate(idx):
        end = idx[i + 1][0] if i + 1 < len(idx) else len(L)
        num = int(re.match(r"^## (\d+)\.", l).group(1))
        out[num] = "\n".join(L[n:end]).rstrip()
        titles[num] = l.lstrip("# ").strip()
    return out, titles


def classify(title):
    """이 절을 많이 줄일지 적게 줄일지 고른다."""
    t = title.lower()
    hard = any(w.lower() in t for w in COMPRESS_HARD)
    keep = any(w.lower() in t for w in PRESERVE)
    if hard and not keep:
        return "hard"
    if keep and not hard:
        return "light"
    if hard and keep:
        # 둘 다 걸리면 보존 쪽으로 기운다. 과학 내용이 든 절이다.
        return "light"
    return "medium"


def plan(bodies, titles, total_pages, fig_count, target_pages):
    """절마다 글자 수 범위를 정한다."""
    now = {n: len(b) for n, b in bodies.items()}
    total = sum(now.values())
    per_page = total / max(total_pages - FIG_PAGES * fig_count, 0.1)
    budget = max(target_pages - FIG_PAGES * fig_count, 0.1) * per_page
    need = max(total - budget, 0)

    kinds = {n: classify(titles.get(n, "")) for n in now}
    # 많이 줄이는 절에서 전부 덜어낸다. 과학 내용이 든 절은 손대지
    # 않는다. 0.12 를 주면 절마다 60~110자가 나오는데, 그만큼을 위해
    # 그 절을 통째로 다시 쓰게 하면 호출만 늘고 멀쩡한 본문이 상할 수
    # 있다. 0 으로 두면 그 절은 아예 요청에 들어가지 않는다.
    weight = {"hard": 1.0, "medium": 0.45, "light": 0.0}
    wsum = sum(now[n] * weight[kinds[n]] for n in now) or 1
    out = {}
    for n in sorted(now):
        cut = need * (now[n] * weight[kinds[n]]) / wsum
        tgt = int(round(now[n] - cut))
        lo = int(round(tgt * 0.93))
        hi = int(round(tgt * 1.05))
        out[n] = {"now": now[n], "kind": kinds[n], "target": tgt,
                  "low": lo, "high": hi,
                  "cut": now[n] - tgt,
                  "title": titles.get(n, "")}
    return {"per_page": per_page, "total_now": total, "budget": budget,
            "need": need, "target_pages": target_pages, "sections": out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_REL)
    ap.add_argument("--report", default=None)
    ap.add_argument("--measured", default=None)
    ap.add_argument("--target-pages", type=float, default=20.0)
    ap.add_argument("--batch", type=int, default=3)
    a = ap.parse_args()

    root = os.path.abspath(a.root)
    rel = a.results_dir.replace("\\", "/").rstrip("/")
    V = os.path.join(root, *rel.split("/"))
    OUT = os.path.join(V, "report_generation")
    I = os.path.join(V, "integrated_analysis")

    report = a.report
    if not report:
        rdir = os.path.join(root, "report")
        cands = sorted(f for f in os.listdir(rdir)) if os.path.isdir(rdir) else []
        cands = [f for f in cands if f.endswith(".md")]
        if not cands:
            print("보고서를 찾지 못했다")
            return 2
        report = os.path.join("report", cands[0])
    rpath = report if os.path.isabs(report) else os.path.join(root, report)
    text = io.open(rpath, encoding="utf-8").read()
    bodies, titles = split_sections(text)
    fig_count = len(re.findall(r"!\[", text))

    measured = a.measured or os.path.join(OUT, "validation", "section_pages.txt")
    total_pages = None
    if os.path.isfile(measured):
        for line in io.open(measured, encoding="utf-8-sig"):
            p = line.rstrip("\r\n").split("\t")
            if p[0] == "TOTAL":
                total_pages = int(p[1])
    if not total_pages:
        print("잰 쪽수가 없다. section_pages.ps1 을 먼저 돌린다.")
        return 2

    pl = plan(bodies, titles, total_pages, fig_count, a.target_pages)

    # 뺄 문장(다른 절과 겹치는 것)을 찾아 같이 준다.
    dup_by_sec = {}
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import find_duplication as fd
        for pr in fd.find(bodies, 0.62):
            dup_by_sec.setdefault(pr["drop_section"], []).append(pr)
    except Exception as e:
        print("  중복 찾기를 건너뛴다: %s" % e)

    nums = [n for n in sorted(pl["sections"])
            if pl["sections"][n]["cut"] >= 40]
    batches = [nums[i:i + max(a.batch, 1)]
               for i in range(0, len(nums), max(a.batch, 1))]

    d = os.path.join(OUT, "revisions", "rewrite")
    if not os.path.isdir(d):
        os.makedirs(d)
    for old in os.listdir(d):
        if re.match(r"^rewrite_\d+\.md$", old):
            os.remove(os.path.join(d, old))

    written = []
    for bi, b in enumerate(batches, 1):
        L = []
        w = L.append
        w("# 보고서 재작성 — %d / %d" % (bi, len(batches)))
        w("")
        w("> **읽기 전용입니다. 이 파일을 고쳐 쓰지 마세요.**")
        w(">")
        w("> 저장할 곳은 아래에 적힌 `raw/section_NN.md` 뿐입니다. "
          "앞 대화에서 받은 다른 지시문은 모두 끝난 일입니다. "
          "이 파일만 따르세요.")
        w("")
        w("## 가장 중요한 것 — 어떻게 작업하는가")
        w("")
        w("- **`Edit` 도구를 쓰지 마세요.** 문장을 조금씩 고치는 방식은 "
          "통하지 않습니다. 지난번에 `Edit` 를 409번 불러 125자를 "
          "줄였고, 2,028자까지 내려갔다가 2,046자로 되올라갔습니다.")
        w("- 절을 끝까지 읽고 **문단 구조를 다시 짜세요.** 문장을 "
          "남겨 두고 깎는 것이 아니라, 요약해서 새로 씁니다.")
        w("- 다 쓴 절을 **`Write` 한 번으로** 저장하세요.")
        w("- 조사나 수식어를 글자 수 때문에 고치지 마세요. "
          "('추가로 수행한' → '추가' 같은 것)")
        w("- **절마다 한 번 쓰고, 필요하면 한 번만 더 고칩니다.** "
          "범위에 못 들어가면 되풀이하지 말고, 그대로 두고 몇 자인지와 "
          "왜 더 못 줄였는지 적어 주세요.")
        w("")
        w("## 무엇을 줄이는가")
        w("")
        w("먼저 줄입니다:")
        w("")
        w("- 연구 배경과 일반적인 설명")
        w("- 여러 절에서 되풀이되는 결과")
        w("- 모델 설치와 디버깅 과정")
        w("- 다른 절에 이미 있는 한계 설명")
        w("- 표에 있는 수치를 본문에서 다시 풀어 쓴 문단")
        w("- 지나치게 상세한 재현성 설명")
        w("")
        w("반드시 남깁니다:")
        w("")
        w("- 대표 경로와 대안 경로")
        w("- 반응 조건 비교")
        w("- 수율 예측 검증 결과와 문헌 실험 수율")
        w("- 그림과 그림 설명 (빼지 않습니다)")
        w("- MOPAC 결과, EPI Suite 끓는점·녹는점, "
          "Discovery Studio 구조·접근성 분석")
        w("- 핵심 결론과 출처, 단위, 한계 서술")
        w("")
        w("## 지킬 것")
        w("")
        w("- 새 수치나 새 출처를 만들지 않습니다. 값을 바꾸지 않습니다.")
        w("- **같은 수치가 여러 번 나오던 것을 그대로 지킬 필요는 "
          "없습니다.** 한 번만 적고 나머지는 빼도 됩니다. 단위와 "
          "출처는 남은 자리에 반드시 붙입니다.")
        w("- 한계와 금지 표현은 뜻을 지킵니다. 문장을 짧게 바꾸는 것은 "
          "괜찮지만 '…가 아니다', '…로 쓰지 않는다' 를 없애지 않습니다.")
        w("- **한국어로 씁니다.** 한국어 낱말을 영어로 바꾸지 않습니다.")
        w("- 그림 폭은 `{width=%d}` 로 적습니다. 그림 경로는 "
          "`../results/...` 로 시작합니다." % FIG_WIDTH_CM)
        w("- 글자 크기나 여백을 줄이는 방법은 쓰지 않습니다.")
        w("- 각 파일은 `## N. 제목` 으로 시작합니다.")
        w("")
        w("## 전체 사정")
        w("")
        w("지금 보고서는 Word 로 재서 **%d쪽**입니다. 상한은 "
          "**%g쪽**입니다. 본문 %s자를 %s자쯤으로 줄이면 들어갑니다."
          % (total_pages, a.target_pages,
             format(int(pl["total_now"]), ","),
             format(int(pl["budget"]), ",")))
        w("")
        w("배경·요약·방법·결론·재현성·참고문헌 쪽을 많이 줄이고, "
          "합성 경로·조건·수율·문헌 검증·양자화학·물성·구조 분석은 "
          "거의 그대로 둡니다.")
        w("")
        for n in b:
            s = pl["sections"][n]
            w("---")
            w("")
            w("## %s" % s["title"])
            w("")
            w("저장할 곳: `%s/report_generation/raw/section_%02d.md`"
              % (rel, n))
            w("")
            w("**지금 %s자 → 목표 %s ~ %s자** (%s자쯤 덜어냅니다)"
              % (format(s["now"], ","), format(s["low"], ","),
                 format(s["high"], ","), format(s["cut"], ",")))
            w("")
            w("")
            w("범위 안이면 됩니다. **아래쪽에 가까울수록 좋습니다** — "
              "상한 %g쪽에 여유를 남기기 위해서입니다."
              % a.target_pages)
            w("")
            w("이 절은 %s." % {"hard": "많이 줄이는 쪽입니다",
                              "medium": "보통으로 줄이는 쪽입니다",
                              "light": "거의 그대로 두는 쪽입니다. "
                                       "과학 내용이 들어 있습니다"}[s["kind"]])
            dups, seen = [], set()
            for dd in dup_by_sec.get(n, []):
                if dd["drop_text"].strip() in seen:
                    continue
                seen.add(dd["drop_text"].strip())
                dups.append(dd)
            if dups:
                w("")
                w("다른 절에 같은 말이 이미 있는 문장 %d개 "
                  "(약 %s자). 여기서는 빼거나 '%d절 참조' 로 "
                  "줄일 수 있습니다:"
                  % (len(dups),
                     format(sum(len(x["drop_text"]) for x in dups), ","),
                     dups[0]["keep_section"]))
                w("")
                for dd in dups:
                    w("- “%s” — %d절에 있음"
                      % (dd["drop_text"][:85], dd["keep_section"]))
            w("")
            w("지금 본문:")
            w("")
            w("````markdown")
            w(bodies[n])
            w("````")
            w("")
        w("---")
        w("")
        w("## 끝나면")
        w("")
        w("저장한 파일과 **각 절의 글자 수**를 알려 주세요. 범위에 "
          "못 들어간 절이 있으면 맞췄다고 하지 말고, 몇 자인지와 왜 더 "
          "못 줄였는지 그대로 적어 주세요. 합치기와 변환은 제가 합니다.")
        path = os.path.join(d, "rewrite_%d.md" % bi)
        io.open(path, "w", encoding="utf-8", newline="\n").write(
            "\n".join(L) + "\n")
        written.append((path, b, len("\n".join(L))))

    rec = {"target_pages": a.target_pages, "measured_pages": total_pages,
           "figures": fig_count, "chars_per_page": round(pl["per_page"]),
           "total_now": int(pl["total_now"]), "budget": int(pl["budget"]),
           "need_cut": int(pl["need"]),
           "sections": pl["sections"],
           "edited_report": False,
           "note": "본문은 고치지 않았다. 지시문만 만들었다."}
    io.open(os.path.join(OUT, "validation", "rewrite_plan.json"), "w",
            encoding="utf-8", newline="\n").write(
        json.dumps(rec, ensure_ascii=False, indent=1))

    print("잰 쪽수 %d, 목표 %g쪽, 쪽당 %d자" % (total_pages, a.target_pages,
                                              pl["per_page"]))
    print("본문 %s자 -> %s자 (%s자 덜어냄)"
          % (format(int(pl["total_now"]), ","), format(int(pl["budget"]), ","),
             format(int(pl["need"]), ",")))
    print()
    print("%-4s %-28s %-6s %9s %14s %8s"
          % ("절", "제목", "무리", "지금", "목표 범위", "덜어낼"))
    for n in sorted(pl["sections"]):
        s = pl["sections"][n]
        print("%-4d %-28s %-6s %9s %14s %8s"
              % (n, s["title"][3:][:26], s["kind"], format(s["now"], ","),
                 "%s~%s" % (format(s["low"], ","), format(s["high"], ",")),
                 format(s["cut"], ",")))
    print()
    for path, b, size in written:
        print("  %s — %s절, %s자"
              % (os.path.relpath(path, root).replace("\\", "/"),
                 ", ".join(str(x) for x in b), format(size, ",")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
