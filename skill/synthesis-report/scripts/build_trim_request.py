# -*- coding: utf-8 -*-
"""분량이 넘쳤을 때 절별로 얼마나 줄여야 하는지 적은 수정 요청서를 만든다.

본문은 Solar Pro4 가 쓴다. 이 스크립트는 글자를 고치지 않는다. 어느 절이
몇 쪽인지 재서, 계획 쪽수와 견주어 '이 절에서 몇 쪽을 줄여라' 를 적을 뿐이다.

쪽수는 어림하지 않는다. section_pages.ps1 이 Word 로 직접 읽은 값을 쓴다.
글자 수로 나눠 어림하면 그림과 표의 높이가 빠져 긴 절을 잘못 짚는다.

한 번에 다 쓰게 하지 않는다. Solar Pro4 는 한 응답에 1만 토큰쯤에서
출력이 끊긴다. 끊기면 write 인자의 JSON 이 닫히지 않아 저장이 통째로
실패한다. 그래서 절을 묶음으로 나눠 요청한다.

사용:
  python build_trim_request.py --root <저장소> [--results-dir ...]
      [--measured validation/section_pages.txt] [--round N]
      [--target-max 19] [--batch 4]
"""
import argparse
import io
import json
import os
import re
import sys

DEFAULT_RESULTS_REL = "results/vortioxetine_full"


def load(path, default=None):
    try:
        return json.load(io.open(path, encoding="utf-8"))
    except Exception:
        return default


def read_measured(path):
    """section_pages.ps1 의 출력을 읽는다. SEC<탭>레벨<탭>쪽<탭>제목."""
    spans, total = [], None
    if not os.path.isfile(path):
        return spans, total
    for line in io.open(path, encoding="utf-8-sig"):
        parts = line.rstrip("\r\n").split("\t")
        if parts[0] == "TOTAL" and len(parts) >= 2:
            try:
                total = int(parts[1])
            except ValueError:
                pass
        elif parts[0] == "SEC" and len(parts) >= 4 and parts[1] == "1":
            m = re.match(r"^(\d+)\.", parts[3])
            if m:
                spans.append({"number": int(m.group(1)),
                              "title": parts[3].strip(),
                              "start_page": int(parts[2])})
    spans.sort(key=lambda r: r["number"])
    for i, r in enumerate(spans):
        end = spans[i + 1]["start_page"] if i + 1 < len(spans) else (total or r["start_page"])
        # 다음 절이 같은 쪽에서 시작하면 이 절은 그 쪽 안에서 끝난다.
        r["pages"] = max(end - r["start_page"], 0) or 0.5
    return spans, total


def split_report(path):
    """보고서를 절 번호별 본문으로 쪼갠다."""
    text = io.open(path, encoding="utf-8").read()
    lines = text.split("\n")
    idx = [(n, l) for n, l in enumerate(lines) if re.match(r"^## \d+\.", l)]
    out = {}
    for i, (n, l) in enumerate(idx):
        end = idx[i + 1][0] if i + 1 < len(idx) else len(lines)
        num = int(re.match(r"^## (\d+)\.", l).group(1))
        out[num] = "\n".join(lines[n:end]).rstrip()
    return out


# 그림 폭과, 그림 한 장이 차지하는 쪽수.
#
# 처음에 0.4 로 잡았다가 틀렸다. 그림 2장을 넣었더니 23쪽이 25쪽이
# 되었다. 그림 자체의 높이는 8~10cm(본문 26.1cm)지만, 페이지 끝에 안
# 들어가면 통째로 다음 장으로 밀리면서 그 자리가 여백으로 남는다.
#
# 측정 4점으로 맞췄다. 그림 수와 폭이 같은 두 점에서 쪽당 글자 수가
# 나온다: (29,733-23,104) / (23-19) = 1,657 자/쪽. 그 값으로 나머지
# 점을 풀면 그림 한 장의 몫이 나온다.
#
#   23,104자 그림7장 14cm -> 19쪽   장당 0.72쪽
#   29,733자 그림7장 14cm -> 23쪽   장당 0.72쪽
#   30,221자 그림9장 14cm -> 25쪽   장당 0.75쪽
#   30,221자 그림9장 12cm -> 23쪽   장당 0.53쪽
#
# 폭을 14 에서 12 로 줄이면 장당 0.73 에서 0.53 으로 내려간다. 그림
# 9장이면 1.8쪽이다. 본문을 한 글자도 안 건드리고 2쪽을 번다.
FIG_WIDTH_CM = 12
FIG_PAGES = 0.53


def char_budget(bodies, total_pages, fig_count_now, fig_count_after,
                target_pages):
    """절마다 몇 자로 줄여야 하는지 센다.

    쪽수 목표를 그대로 주면 모델이 못 지킨다. 모델은 쪽을 셀 수 없다.
    실제로 '1쪽 줄인다' 고 했더니 2절이 33자 **늘어서** 돌아왔다.
    그래서 쪽수를 글자 수로 바꿔 준다. 글자 수는 모델이 셀 수 있다.

    잰 쪽수와 글자 수에서 쪽당 글자 수를 구하고, 목표 쪽수에서
    그림 자리를 뺀 만큼을 글자 수 예산으로 삼는다. 예산을 절마다
    지금 길이에 비례해 나눈다. 한 절만 크게 깎으면 그 절이 망가진다.
    """
    now_chars = {n: len(b) for n, b in bodies.items()}
    total_chars = sum(now_chars.values())
    text_pages_now = max(total_pages - FIG_PAGES * fig_count_now, 0.1)
    per_page = total_chars / text_pages_now
    budget = max(target_pages - FIG_PAGES * fig_count_after, 0.1) * per_page
    ratio = min(budget / max(total_chars, 1), 1.0)
    return {
        "per_page": per_page,
        "total_chars_now": total_chars,
        "budget_chars": budget,
        "ratio": ratio,
        "target": {n: int(round(c * ratio)) for n, c in now_chars.items()},
        "now": now_chars,
    }


def plan_renumber(bodies):
    """그림 번호가 나오는 차례와 어긋나면 고칠 짝을 돌려준다.

    4절에서 그림 3이 그림 2보다 먼저 나왔다. 매니페스트의 F 번호를
    그대로 쓰라고 했기 때문이다. F 번호는 식별자이지 보고서의 그림
    번호가 아니다. 읽는 차례와 번호가 어긋나면 읽기 나쁘다.
    """
    seq = []           # (절, 지금 번호, 그림 파일) 을 나오는 차례대로
    for n in sorted(bodies):
        for m in re.finditer(r"!\[\s*그림\s*(\d+)[^\]]*\]\(([^)]+?)\)",
                             bodies[n]):
            seq.append((n, int(m.group(1)), m.group(2).split("/")[-1]))
    out = {}
    for i, (n, cur, fname) in enumerate(seq, 1):
        if cur != i:
            out.setdefault(n, []).append((cur, i, fname))
    return out


def emit_batch_prompts(root, rel, OUT, bodies, spans, planned, figs,
                       fig_section, unused, typos, per_batch, cb,
                       dup_by_sec=None):
    fig_renumber = plan_renumber(bodies)
    dup_by_sec = dup_by_sec or {}
    """절 본문을 품은 묶음별 지시문을 쓴다.

    모델이 앞 대화를 기억하지 못해도 이 파일 하나로 일할 수 있게 한다.
    세 번째 실행에서 모델은 지시문을 읽지 않고 이전 지시문에서 할 일을
    다시 지어냈다. 본문을 지시문 안에 넣으면 지어낼 거리가 없다.
    """
    # 고칠 거리가 있는 절만 고른다. 멀쩡한 절을 다시 쓰게 하면 쓸데없이
    # 토큰을 쓰고, 다시 쓰는 사이에 내용이 어긋날 수 있다.
    need = {}
    for r in spans:
        n, jobs = r["number"], []
        body = bodies.get(n, "")
        now_c, tgt_c = cb["now"].get(n, 0), cb["target"].get(n, 0)
        if body and now_c - tgt_c >= 60:
            jobs.append("**%s자 이하로 줄인다** (지금 %s자, %s자를 덜어낸다)"
                        % (format(tgt_c, ","), format(now_c, ","),
                           format(now_c - tgt_c, ",")))
        bad = [m for m in re.findall(r"!\[[^\]]*\]\((results/[^)]+)\)", body)]
        for b in bad:
            jobs.append("그림 경로를 `../%s` 로 바꾼다 (`../` 가 빠졌다)" % b)
        rn = fig_renumber.get(n, [])
        if rn:
            jobs.append("그림 번호를 나오는 차례대로 다시 매긴다. "
                        "어느 그림인지는 **파일 이름**으로 가린다 "
                        "(번호끼리 맞바꾸면 헷갈린다):")
            for cur_n, want_n, fname in rn:
                jobs.append("  `%s` 가 들어간 그림 → **그림 %d** "
                            "(지금 그림 %d)" % (fname, want_n, cur_n))
        wrong_w = re.findall(r"\{width=(\d+)\}", body)
        if any(int(x) != FIG_WIDTH_CM for x in wrong_w):
            jobs.append("그림 폭을 `{width=%d}` 로 바꾼다 (%s장)"
                        % (FIG_WIDTH_CM,
                           sum(1 for x in wrong_w
                               if int(x) != FIG_WIDTH_CM)))
        for fid in unused:
            if fig_section.get(fid, "").startswith("%d." % n):
                f = figs[fid]
                jobs.append("빠진 그림 **%s** 넣기 — "
                            "`![그림 %s. <설명>](../%s){width=14}`"
                            % (fid, fid[1:], f.get("image_path")))
                jobs.append("  설명에 쓸 것: %s"
                            % (f.get("caption_guidance") or ""))
        for ln, wrong, right in typos:
            if body and wrong in body:
                jobs.append("철자를 고친다: `%s` → `%s`" % (wrong, right))
        # 한국어 자리에 영어 낱말이 끼어든 곳. 파일 경로나 URL 안의
        # 영어는 건드리면 안 되므로, 앞뒤가 한글인 것만 고른다.
        intruders = sorted(set(
            m.group(0) for m in re.finditer(
                r"(?:(?<=[가-힣])|(?<=[가-힣] ))(prediction\w*)"
                r"|(prediction\w*)(?=[가-힣])", body)))
        if intruders:
            jobs.append("한국어 자리에 끼어든 영어를 되돌린다 — "
                        "%s → '예측' (경로와 URL 안의 영어는 그대로 둔다)"
                        % ", ".join("`%s`" % x for x in intruders))
        # 같은 문장이 여러 짝으로 걸리면 한 번만 적는다.
        dups, seen_txt = [], set()
        for dd in dup_by_sec.get(n, []):
            key = dd["drop_text"].strip()
            if key in seen_txt:
                continue
            seen_txt.add(key)
            dups.append(dd)
        if dups:
            # 11절은 각 절의 한계를 모으는 자리다. 통째로 지우라고 하면
            # 개요가 시킨 일을 못 하게 된다. 줄이라고만 한다.
            if n == 11:
                jobs.append("아래 %d문장은 다른 절에 **같은 말이 그대로** "
                            "있습니다. 11절은 한계를 모으는 자리이니 "
                            "항목을 없애지는 말고, 되풀이를 걷어내 "
                            "'어느 절에 적었다' 로 줄입니다 (약 %s자):"
                            % (len(dups),
                               format(sum(len(d["drop_text"])
                                          for d in dups), ",")))
            else:
                jobs.append("아래 %d문장은 다른 절에 같은 말이 이미 "
                            "있습니다. **여기서 뺍니다** (약 %s자):"
                            % (len(dups),
                               format(sum(len(d["drop_text"])
                                          for d in dups), ",")))
            for dd in dups:
                jobs.append("  \u201c%s\u201d — %d절에 있음"
                            % (dd["drop_text"][:90], dd["keep_section"]))
        if jobs:
            need[n] = {"title": r["title"], "jobs": jobs, "body": body,
                       "dup_chars": sum(len(d["drop_text"]) for d in dups)}

    nums = sorted(need)
    batches = [nums[i:i + per_batch] for i in range(0, len(nums), per_batch)]
    d = os.path.join(OUT, "revisions", "prompts")
    if not os.path.isdir(d):
        os.makedirs(d)
    written = []
    for bi, b in enumerate(batches, 1):
        L, w = [], None
        L = []
        w = L.append
        if len(b) == 1:
            n0 = b[0]
            w("# 보고서 수정 — %s (%d / %d)"
              % (need[n0]["title"], bi, len(batches)))
        else:
            w("# 보고서 수정 — %d묶음 / 전체 %d묶음" % (bi, len(batches)))
        w("")
        w("> **읽기 전용입니다. 이 파일을 고쳐 쓰지 마세요.**")
        w(">")
        w("> 이것은 지시문입니다. 산출물이 아닙니다. 저장할 곳은 아래에 "
          "적힌 `raw/section_NN.md` 뿐입니다. "
          "`%s/report_generation/revisions/` 에는 아무것도 저장하지 "
          "않습니다." % rel)
        w(">")
        w("> 앞 대화에서 받은 다른 지시문(`continuation_prompt.md`, "
          "`trim_request_01.md`)은 모두 끝난 일입니다. 이 파일만 "
          "따르세요. 11~13절은 이미 썼습니다. 다시 쓰지 않습니다.")
        w(">")
        w("> 고칠 절의 **지금 본문을 아래에 그대로 넣어 두었습니다.** "
          "기억에 기대지 말고 그 글을 고쳐 주세요.")
        w("")
        w("## 이 묶음에서 할 일")
        w("")
        w("아래 %d개 절을 고쳐, **절마다 파일 하나로** 저장합니다."
          % len(b))
        w("")
        for n in b:
            w("- %d절 → `%s/report_generation/raw/section_%02d.md`"
              % (n, rel, n))
        w("")
        w("전체로는 **%s자에서 %s자로**, 약 %d%% 줄여야 합니다. "
          "그래야 %g쪽이 됩니다. 절마다 같은 비율로 줄이므로 어느 한 "
          "절만 크게 깎이지 않습니다."
          % (format(int(cb["total_chars_now"]), ","),
             format(int(cb["budget_chars"]), ","),
             round((1 - cb["ratio"]) * 100), cb["target_pages"]))
        w("")
        w("## 공통으로 지킬 것")
        w("")
        w("- 근거가 있는 수치를 빼서 분량을 맞추지 않습니다. 한계와 "
          "금지 표현도 그대로 둡니다. 수치 151개는 전부 근거가 "
          "확인됐습니다.")
        w("- 줄일 것은 같은 말을 두 번 한 문장, 앞 절에서 이미 말한 "
          "배경, 표로 이미 보여 준 내용을 다시 풀어 쓴 문단입니다.")
        w("- 글자 크기와 여백은 건드리지 않습니다. 글을 읽기 어렵게 "
          "만들어 분량을 맞추지 않습니다. (그림 폭은 아래에서 따로 "
          "정합니다. 그림은 줄여도 읽힙니다.)")
        w("- 새 수치나 새 출처를 만들지 않습니다.")
        w("- **한국어로 씁니다.** 원문에 한국어로 적힌 낱말을 영어로 "
          "바꾸지 않습니다. '예측' 을 'prediction' 으로 바꾸는 식의 "
          "치환이 지난번에 11군데 있었습니다. 고유명사와 "
          "`not_applicable` 같은 필드 이름은 원문 그대로 둡니다.")
        w("- 글자 수는 `## N. 제목` 줄부터 그 절 끝까지, 표와 그림 "
          "설명을 포함해 셉니다. 공백도 한 자로 셉니다.")
        w("- **그림 폭을 `{width=%d}` 로 적습니다.** 지금 `{width=14}` 로 "
          "되어 있는 것을 모두 바꿉니다. 그림 9장을 그대로 두면서 "
          "2쪽을 버는 방법입니다. 그림을 빼지 않습니다."
          % FIG_WIDTH_CM)
        w("- 각 파일은 `## N. 제목` 으로 시작합니다. 앞뒤에 다른 설명을 "
          "붙이지 않습니다.")
        if len(b) == 1:
            # 한 절만 맡길 때는 출력 여유가 있다. 세고, 넘으면 다시
            # 줄이게 한다. 세 번 연속으로 '줄였습니다' 라고 보고하면서
            # 실제로는 안 줄인 일이 있었다. 3절은 오히려 7자 늘었다.
            w("- **저장하기 전에 글자 수를 세세요.** 목표를 넘으면 더 "
              "줄이고 다시 세세요. 목표 이하가 될 때까지 되풀이합니다. "
              "넘은 채로 저장하지 않습니다.")
            w("- 세는 법 (PowerShell). 경로는 그대로 쓰면 됩니다:")
            w("")
            w("  ```")
            w("  powershell -NoProfile \"[System.IO.File]::ReadAllText("
              "'%s').Length\""
              % os.path.join(root, *rel.split("/"), "report_generation",
                             "raw", "section_%02d.md" % b[0]))
            w("  ```")
            w("")
            w("- 다 되면 **센 글자 수를 알려 주세요.** 목표를 못 맞췄으면 "
              "맞췄다고 하지 말고, 몇 자까지 줄였는지 그대로 적어 "
              "주세요. 제가 확인합니다.")
        else:
            w("- 한 응답에 전부 담으려 하지 마세요. 출력이 1만 토큰쯤에서 "
              "끊기면 저장이 통째로 실패합니다. 절 하나를 쓰고 바로 "
              "저장하고, 다음 절로 넘어가세요.")
        w("")
        for n in b:
            rec = need[n]
            w("---")
            w("")
            w("## %s" % rec["title"])
            w("")
            w("저장할 곳: `%s/report_generation/raw/section_%02d.md`"
              % (rel, n))
            w("")
            w("고칠 것:")
            w("")
            for j in rec["jobs"]:
                w("- %s" % j)
            w("")
            w("지금 본문:")
            w("")
            w("````markdown")
            w(rec["body"])
            w("````")
            w("")
        w("---")
        w("")
        w("## 다 쓰면")
        w("")
        w("저장한 파일 이름만 알려 주세요. 제가 합쳐서 쪽수를 다시 "
          "재겠습니다. 보고서를 직접 합치거나 변환하지 않아도 됩니다.")
        path = os.path.join(d, "trim_prompt_batch_%d.md" % bi)
        io.open(path, "w", encoding="utf-8", newline="\n").write(
            "\n".join(L) + "\n")
        written.append((path, b, len("\n".join(L))))
    return written, need


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_REL)
    ap.add_argument("--measured", default=None,
                    help="section_pages.ps1 출력 파일. 기본은 validation/section_pages.txt")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--target-max", type=float, default=19.0)
    ap.add_argument("--hard-limit", type=float, default=20.0)
    ap.add_argument("--batch", type=int, default=4, help="한 번에 요청할 절 수")
    ap.add_argument("--emit-prompts", action="store_true",
                    help="절 본문을 품은 묶음별 지시문을 따로 쓴다")
    a = ap.parse_args()

    root = os.path.abspath(a.root)
    rel = a.results_dir.replace("\\", "/").rstrip("/")
    V = os.path.join(root, *rel.split("/"))
    OUT = os.path.join(V, "report_generation")
    I = os.path.join(V, "integrated_analysis")

    measured = a.measured or os.path.join(OUT, "validation", "section_pages.txt")
    spans, total = read_measured(measured)
    if not spans or not total:
        print("잰 쪽수가 없다. 먼저 section_pages.ps1 을 돌린다: %s" % measured)
        return 2

    outline = load(os.path.join(I, "report_outline.json"), {}) or {}
    # 개요의 열 이름을 고정하지 않는다. order/number, page_budget/pages 를
    # 모두 받는다. 처음에는 number/pages 만 보다가 실제 이름이
    # order/page_budget 여서 계획 쪽수를 전부 못 읽었다.
    planned = {}
    for s in (outline.get("sections") or []):
        num = None
        for k in ("order", "number", "index"):
            v = s.get(k)
            if isinstance(v, int):
                num = v
                break
            if isinstance(v, str) and v.strip().rstrip(".").isdigit():
                num = int(v.strip().rstrip("."))
                break
        if num is None:
            m = re.match(r"^(\d+)", str(s.get("section") or s.get("title") or ""))
            num = int(m.group(1)) if m else None
        if num is None:
            continue
        for k in ("page_budget", "pages", "page_count"):
            if s.get(k) is not None:
                planned[num] = s[k]
                break

    # 그림 매니페스트에서 아직 안 쓴 그림을 찾는다.
    fm = load(os.path.join(I, "figure_manifest.json"), {}) or {}
    figs = {f["figure_id"]: f for f in fm.get("figures", [])}

    # 그림이 어느 절에 들어가는지는 개요가 안다. 매니페스트에는 절
    # 번호가 없다. 개요의 figures_tables 를 뒤집어 그림 -> 절 로 만든다.
    fig_section = {}
    for s in (outline.get("sections") or []):
        num = s.get("order")
        for fid in (s.get("figures_tables") or []):
            if fid not in fig_section and isinstance(num, int):
                fig_section[fid] = "%d. %s" % (num, s.get("section") or "")

    report_md = None
    for cand in (os.path.join(root, "report"),):
        if os.path.isdir(cand):
            for n in sorted(os.listdir(cand)):
                if n.endswith(".md"):
                    report_md = os.path.join(cand, n)
                    break
    used_paths = set()
    if report_md:
        txt = io.open(report_md, encoding="utf-8").read()
        used_paths = {p.replace("\\", "/").lstrip("./")
                      for p in re.findall(r"!\[[^\]]*\]\(([^)]+?)\)\{?", txt)}
        used_paths = {re.sub(r"^\.\./", "", p) for p in used_paths}
    unused = [fid for fid, f in sorted(figs.items())
              if (f.get("image_path") or "").replace("\\", "/") not in used_paths]

    over = [r for r in spans if planned.get(r["number"]) is not None
            and r["pages"] > planned[r["number"]]]
    under = [r for r in spans if planned.get(r["number"]) is not None
             and r["pages"] < planned[r["number"]]]
    must_cut = max(total - a.target_max, 0)
    sum_over = sum(r["pages"] - planned[r["number"]] for r in over)

    # 보고서에서 찾은 철자 오류를 그대로 보여 준다. 본문은 고치지
    # 않는다. 어디가 틀렸는지 알려 줄 뿐이다.
    typos = []
    if report_md:
        rtxt = io.open(report_md, encoding="utf-8").read()
        for wrong, right in (("USPTo", "USPTO"),):
            for ln, line in enumerate(rtxt.split("\n"), 1):
                if wrong in line:
                    typos.append((ln, wrong, right))

    L = []
    w = L.append
    w("# 보고서 분량 수정 요청 (%d차)" % a.round)
    w("")
    # 3차 실행에서 모델이 이 파일 자체를 덮어썼다. 경로를 보고
    # '내가 쓸 산출물' 로 여긴 것이다. 제목 바로 뒤에 못을 박는다.
    w("> **읽기 전용입니다. 이 파일을 고쳐 쓰지 마세요.**")
    w(">")
    w("> 이것은 당신에게 드리는 **지시문**입니다. 산출물이 아닙니다. "
      "`%s/report_generation/revisions/` 에는 아무것도 저장하지 않습니다. "
      "저장할 곳은 아래 '저장하는 법' 에 적힌 `raw/section_NN.md` 뿐입니다."
      % rel)
    w(">")
    w("> 앞서 받은 `continuation_prompt.md` 는 끝난 일입니다. 11~13절은 "
      "이미 썼고 검증도 마쳤습니다. 그 지시문으로 돌아가지 마세요. "
      "이 파일이 최신입니다.")
    w("")
    w("보고서를 합쳐 Word 로 변환해 쪽수를 쟀습니다. **%d쪽**입니다. "
      "상한은 %g쪽이고 목표 범위는 %g쪽 이하입니다. "
      "**약 %.0f쪽을 줄여야 합니다.**"
      % (total, a.hard_limit, a.target_max, must_cut))
    if sum_over:
        w("")
        w("아래 표가 시키는 대로 다 줄이면 약 %g쪽이 됩니다. "
          "빠진 그림 %d장을 다시 넣으면 약 %g쪽입니다."
          % (total - sum_over, len(unused), total - sum_over + 0.4 * len(unused)))
    w("")
    w("어림값이 아닙니다. Word 가 쪽 번호를 직접 돌려준 값입니다.")
    w("")
    w("## 절마다 잰 쪽수")
    w("")
    w("| 절 | 시작 쪽 | 잰 쪽수 | 계획 쪽수 | 조치 |")
    w("|---|---:|---:|---:|---|")
    for r in spans:
        p = planned.get(r["number"])
        if p is None:
            act = "그대로"
        elif r["pages"] > p:
            act = "**%g쪽 줄인다**" % (r["pages"] - p)
        elif r["pages"] < p:
            act = "짧다. 늘리지 않는다"
        else:
            act = "그대로"
        w("| %s | %d | %g | %s | %s |"
          % (r["title"], r["start_page"], r["pages"],
             "%s" % p if p is not None else "-", act))
    w("")
    w("## 줄이는 방법")
    w("")
    w("- 수치와 단서는 남깁니다. 줄일 것은 같은 말을 두 번 한 문장, "
      "앞 절에서 이미 말한 배경, 표로 이미 보여 준 내용을 다시 풀어 "
      "쓴 문단입니다.")
    w("- 근거가 있는 수치를 빼서 분량을 맞추지 않습니다. 한계와 금지 표현도 "
      "그대로 둡니다.")
    w("- 글자 크기나 여백을 줄이는 방법은 쓰지 않습니다. 변환 설정은 고정입니다.")
    w("- 계획보다 짧은 절을 늘려 균형을 맞추지 않습니다. 전체를 줄이는 것이 "
      "목적입니다.")
    if under:
        w("- 이미 짧은 절: %s. 손대지 않습니다."
          % ", ".join(r["title"].split(".")[0] + "절" for r in under))
    w("")

    if unused:
        w("## 빠진 그림")
        w("")
        w("매니페스트에 있는데 보고서에 넣지 않은 그림이 %d개입니다. "
          "그림 번호가 중간에 건너뜁니다." % len(unused))
        w("")
        for fid in unused:
            f = figs[fid]
            w("- **%s** — `../%s`" % (fid, f.get("image_path")))
            w("  - 들어갈 절: %s"
              % (fig_section.get(fid) or "해당 내용이 있는 절"))
            w("  - 설명에 쓸 것: %s" % (f.get("caption_guidance") or ""))
        w("")
        w("그림 번호는 매니페스트의 F 번호와 같게 매깁니다. F1 은 그림 1, "
          "F3 은 그림 3 입니다. 번호를 건너뛰지 않습니다.")
        w("")

    w("## 그림 경로")
    w("")
    w("보고서는 `report/` 에 저장합니다. 그림 경로는 그 파일을 기준으로 "
      "풀립니다. 그래서 `results/...` 가 아니라 **`../results/...`** 로 "
      "적어야 합니다. 지금 넣은 그림 경로에 `../` 가 빠져 있습니다.")
    w("")
    w("```")
    w("![그림 N. 설명](../results/.../figures/xxx.png){width=14}")
    w("```")
    w("")

    w("## 저장하는 법 — 중요")
    w("")
    w("한 응답에 보고서 전체를 쓰려고 하면 출력이 1만 토큰쯤에서 끊깁니다. "
      "끊기면 write 인자의 JSON 이 닫히지 않아 저장이 통째로 실패합니다. "
      "1차 실행에서 다섯 번 모두 그렇게 실패했습니다.")
    w("")
    w("그러니 **절 하나를 파일 하나로** 저장합니다.")
    w("")
    batches = []
    nums = [r["number"] for r in spans]
    for i in range(0, len(nums), max(a.batch, 1)):
        batches.append(nums[i:i + max(a.batch, 1)])
    for bi, b in enumerate(batches, 1):
        w("%d. **%d번째 요청**: %s절을 %s저장합니다."
          % (bi, bi, ", ".join(str(n) for n in b),
             "각각 " if len(b) > 1 else ""))
        for n in b:
            w("   - `%s/report_generation/raw/section_%02d.md`" % (rel, n))
    w("")
    w("이번 응답에서는 **%s절만** 씁니다. 나머지는 제가 이어서 요청합니다."
      % ", ".join(str(n) for n in batches[0]))
    w("")
    w("각 파일은 `## N. 제목` 으로 시작합니다. 앞뒤에 다른 설명을 붙이지 "
      "않습니다. 합치는 일은 `assemble_report.py` 가 합니다.")
    w("")

    if typos:
        w("## 철자")
        w("")
        for ln, wrong, right in typos:
            w("- %d줄: `%s` → `%s`" % (ln, wrong, right))
        w("")

    w("## 고치지 않을 것")
    w("")
    # 검증 기록에는 지적 건수만 있다. 확인한 수치 개수는
    # check_numbers 의 출력 파일 첫 줄에 있다.
    nchecked = None
    nout = os.path.join(OUT, "validation", "check_numbers_output.txt")
    if os.path.isfile(nout):
        m = re.search(u"확인한 수치 (\\d+)개",
                      io.open(nout, encoding="utf-8").read())
        if m:
            nchecked = int(m.group(1))
    if nchecked:
        w("- 수치는 전부 근거가 확인됐습니다 (%d개, 근거 없는 값 0개). "
          "값을 바꾸지 않습니다." % nchecked)
    else:
        w("- 수치는 근거를 확인했습니다. 값을 바꾸지 않습니다.")
    w("- 참고문헌 11건은 전부 등록부에서 확인했습니다. 빼지 않습니다.")
    w("- 한계·금지 표현은 그대로 둡니다. 검사기가 지적한 문장은 모두 "
      "'그렇게 주장하지 않는다' 는 부정문이었고, 오탐으로 기록했습니다.")

    d = os.path.join(OUT, "revisions")
    if not os.path.isdir(d):
        os.makedirs(d)
    path = os.path.join(d, "trim_request_%02d.md" % a.round)
    io.open(path, "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")

    rec = {
        "written_by_coding_agent_for_model": True,
        "edited_report_text": False,
        "measured_total_pages": total,
        "target_max_pages": a.target_max,
        "hard_limit_pages": a.hard_limit,
        "must_cut_pages": must_cut,
        "sections": spans,
        "planned_pages": planned,
        "sections_over_budget": [r["number"] for r in over],
        "sections_under_budget": [r["number"] for r in under],
        "unused_figures": unused,
        "note": "쪽수는 Word 가 센 값이다. 본문은 고치지 않았다.",
    }
    io.open(os.path.join(OUT, "validation", "trim_plan.json"), "w",
            encoding="utf-8", newline="\n").write(
        json.dumps(rec, ensure_ascii=False, indent=1))

    if a.emit_prompts:
        if not report_md:
            print("보고서가 없다. 묶음 지시문을 만들지 못한다.")
        else:
            bodies = split_report(report_md)
            figs_now = len(re.findall(r"!\[", io.open(
                report_md, encoding="utf-8").read()))
            cb = char_budget(bodies, total, figs_now,
                             figs_now + len(unused), a.target_max)
            cb["target_pages"] = a.target_max
            # 뺄 문장을 찾아 넘긴다. '줄여라' 만으로는 안 줄었다.
            dup_by_sec = {}
            try:
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                import find_duplication as fd
                for pr in fd.find(bodies, 0.62):
                    dup_by_sec.setdefault(pr["drop_section"], []).append(pr)
            except Exception as e:
                print("  중복 찾기를 건너뛴다: %s" % e)
            written, need = emit_batch_prompts(
                root, rel, OUT, bodies, spans, planned, figs, fig_section,
                unused, typos, max(a.batch, 1), cb, dup_by_sec)
            print("  쪽당 %d자 (잰 값). 전체 %s자 -> %s자, %d%% 줄임"
                  % (cb["per_page"], format(int(cb["total_chars_now"]), ","),
                     format(int(cb["budget_chars"]), ","),
                     round((1 - cb["ratio"]) * 100)))
            print("묶음 지시문 %d개:" % len(written))
            for path_, b, size in written:
                print("  %s  — %s절, %d자"
                      % (os.path.relpath(path_, root).replace("\\", "/"),
                         ", ".join(str(n) for n in b), size))
            print("  고칠 절 %d개: %s"
                  % (len(need), ", ".join("%d" % n for n in sorted(need))))
            skipped = [r["number"] for r in spans if r["number"] not in need]
            print("  그대로 두는 절: %s"
                  % (", ".join(str(n) for n in skipped) or "없음"))

    print("수정 요청서: %s" % os.path.relpath(path, root).replace("\\", "/"))
    print("  잰 쪽수 %d, 목표 %g 이하 → 약 %.0f쪽 줄인다" % (total, a.target_max, must_cut))
    print("  계획보다 긴 절: %s" % (", ".join("%d절(+%g)" % (r["number"], r["pages"] - planned[r["number"]]) for r in over) or "없음"))
    print("  안 쓴 그림: %s" % (", ".join(unused) or "없음"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
