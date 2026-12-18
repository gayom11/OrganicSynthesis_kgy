# -*- coding: utf-8 -*-
"""끊긴 보고서의 남은 절을 Solar Pro4 에게 이어 쓰게 할 지시문을 만든다.

출력 토큰 상한에 걸려 본문이 중간에 끊겼을 때 쓴다. 이미 쓴 절을 다시
쓰게 하지 않는다. 남은 절만 쓰게 한다.

코딩 에이전트는 본문을 쓰지 않는다. 이 스크립트도 본문을 쓰지 않는다.

사용:
  python build_continuation_prompt.py --root <저장소> \
      --done <이미 쓴 부분.md> --from-section 11
"""
import argparse
import io
import json
import os
import re

DEFAULT_RESULTS_REL = "results/vortioxetine_full"


def load(path, default=None):
    if not os.path.isfile(path):
        return default
    return json.load(io.open(path, encoding="utf-8"))


def measure_sections(text, measured_pages):
    """절마다 몇 쪽쯤 차지하는지 나눈다.

    Word 가 센 전체 쪽수를 글자 수와 그림 수로 나눠 배분한다.
    그림 한 장을 0.4쪽으로 본다. 어림이지만 어느 절이 긴지는 가린다.
    """
    L = text.splitlines()
    idx = [(n, l) for n, l in enumerate(L) if re.match(r"^## \d+\.", l)]
    rows = []
    for i, (n, l) in enumerate(idx):
        end = idx[i + 1][0] if i + 1 < len(idx) else len(L)
        body = "\n".join(L[n:end])
        rows.append({"order": int(re.match(r"^## (\d+)\.", l).group(1)),
                     "title": l[3:].strip(),
                     "chars": len(body),
                     "figures": len(re.findall(r"!\[", body))})
    fig_pages = sum(r["figures"] for r in rows) * 0.4
    text_pages = max(measured_pages - fig_pages, 0.1)
    per_char = text_pages / max(sum(r["chars"] for r in rows), 1)
    for r in rows:
        r["estimated_pages"] = round(r["chars"] * per_char
                                     + r["figures"] * 0.4, 1)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--done", required=True,
                    help="Solar Pro4 가 이미 쓴 부분 (.md)")
    ap.add_argument("--from-section", type=int, required=True,
                    help="이 번호부터 이어 쓴다")
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_REL)
    ap.add_argument("--measured-pages", type=float, default=None,
                    help="이미 쓴 부분을 변환해 Word 가 센 쪽수. "
                         "주면 절별 분량과 줄일 양을 알려준다")
    a = ap.parse_args()

    root = os.path.abspath(a.root)
    rel = a.results_dir.replace("\\", "/").rstrip("/")
    I = os.path.join(root, *rel.split("/"), "integrated_analysis")
    OUT = os.path.join(root, *rel.split("/"), "report_generation")
    os.makedirs(OUT, exist_ok=True)

    outline = load(os.path.join(I, "report_outline.json"), {})
    figures = load(os.path.join(I, "figure_manifest.json"), {})
    tables = load(os.path.join(I, "table_manifest.json"), {})
    limits = load(os.path.join(I, "limitations_summary.json"), {})

    done_text = io.open(a.done, encoding="utf-8").read()
    done_secs = re.findall(r"^## *(\d+)\. *(.+)$", done_text, re.M)
    todo = [s for s in outline.get("sections", [])
            if s["order"] >= a.from_section]

    L = []
    w = L.append
    w("# 보고서 이어 쓰기 — %d절부터" % a.from_section)
    w("")
    w("앞서 작성하신 본문이 **출력 토큰 상한에 걸려 중간에 끊겼습니다.**")
    w("")
    w("이미 쓰신 %d절까지는 그대로 보존했습니다. 다시 쓰지 마세요."
      % len(done_secs))
    w("")
    w("## 이미 쓴 절")
    w("")
    for num, title in done_secs:
        w("- %s. %s" % (num, title))
    w("")
    w("## 이번에 쓸 절")
    w("")
    w("| 절 | 제목 | 쪽 |")
    w("|---|---|---|")
    for s in todo:
        w("| %s | %s | %s |" % (s["order"], s["section"], s["page_budget"]))
    w("")
    w("**이 절들만** 쓰세요. 앞 절을 되풀이하지 마세요.")
    w("")

    for s in todo:
        w("### %s. %s (%s쪽)" % (s["order"], s["section"], s["page_budget"]))
        w("")
        for n in s.get("writing_notes", []):
            w("- %s" % n)
        ft = s.get("figures_tables") or []
        if ft:
            w("")
            w("넣을 그림·표: %s" % ", ".join(ft))
            for fid in ft:
                for f in figures.get("figures", []):
                    if f.get("figure_id") == fid:
                        w("  - %s `../%s`  ← report/ 기준이므로 "
                          "`../` 로 시작한다" % (fid, f.get("image_path")))
                for t in tables.get("tables", []):
                    if t.get("table_id") == fid:
                        w("  - %s `%s`" % (fid, t.get("file")))
        w("")

    lim_items = limits.get("limitations") or []
    if lim_items and any(s["order"] >= a.from_section for s in todo):
        w("## 반드시 적을 한계")
        w("")
        for item in lim_items:
            w("- **%s** %s" % (item.get("limitation_id", ""),
                               item.get("statement") or item.get("title", "")))
            if item.get("do_not_write"):
                w("  - 이렇게 쓰지 마세요: %s" % item["do_not_write"])
        w("")

    # 앞 절에서 고쳐야 할 것이 있으면 함께 알린다.
    triage = load(os.path.join(OUT, "validation", "part1_triage.json"), {})
    fixes = [r for r in (triage.get("real_issues") or [])
             if r.get("id") != "R1"]
    if fixes:
        w("## 앞 절에서 함께 고칠 것")
        w("")
        w("이미 쓰신 절의 내용은 검증을 통과했습니다. 수치 %s개를 "
          "확인했고 근거가 없는 값은 %s건이었습니다."
          % (triage.get("numbers", {}).get("checked", "?"),
             triage.get("numbers", {}).get("without_evidence", "?")))
        w("")
        w("다만 아래 두 가지만 고쳐 주세요.")
        w("")
        for r in fixes:
            w("- **%s** %s" % (r.get("id"), r.get("issue")))
            w("  - 고칠 방법: %s" % r.get("fix"))
        w("")
        w("`R2` 는 그림 경로입니다. 보고서가 `report/` 폴더에 저장되므로 "
          "`results/...` 로 시작하는 경로는 `../results/...` 가 되어야 "
          "합니다. 앞 절의 그림 7개가 해당합니다.")
        w("")
        w("고친 그림 줄만 따로 모아 "
          "`%s/report_generation/raw/fixed_image_paths.md` 에 저장해 "
          "주세요. 본문 전체를 다시 쓰지 마세요." % rel)
        w("")

    if a.measured_pages:
        rows = measure_sections(done_text, a.measured_pages)
        bud = {x["order"]: x["page_budget"]
               for x in outline.get("sections", [])}
        todo_pages = sum(x["page_budget"] for x in todo)
        limit = outline.get("target_pages", 20)
        projected = a.measured_pages + todo_pages
        w("## 분량 — 먼저 읽어 주세요")
        w("")
        w("이미 쓰신 %d절까지를 DOCX 로 변환해 Word 로 세어 보니 "
          "**%g쪽**입니다. 이 부분의 계획 분량은 %d쪽이었습니다."
          % (len(done_secs), a.measured_pages,
             sum(bud.get(int(n), 0) for n, _ in done_secs)))
        w("")
        w("남은 %d개 절이 계획대로 %d쪽이면 합계는 **약 %g쪽**이 되어 "
          "상한 %d쪽을 넘습니다."
          % (len(todo), todo_pages, projected, limit))
        w("")
        w("그래서 두 가지를 함께 해 주세요.")
        w("")
        w("1. 남은 절을 계획 분량 안에서 **짧게** 쓴다")
        w("2. 아래 표에서 계획보다 긴 절을 **줄인다**")
        w("")
        w("| 절 | 제목 | 계획 | 측정 | 차이 |")
        w("|---|---|---:|---:|---:|")
        for r in rows:
            b = bud.get(r["order"], 0)
            diff = round(r["estimated_pages"] - b, 1)
            mark = " ←줄이기" if diff >= 0.4 else ""
            w("| %d | %s | %d | %g | %+g%s |"
              % (r["order"], r["title"][:30], b, r["estimated_pages"],
                 diff, mark))
        w("")
        w("측정 쪽수는 Word 가 센 전체 %g쪽을 글자 수와 그림 수로 "
          "나눠 배분한 어림값입니다. 어느 절이 긴지 가리는 용도입니다."
          % a.measured_pages)
        w("")
        w("줄일 때는 이 순서로 하세요.")
        w("")
        w("1. 같은 내용을 두 번 설명한 곳")
        w("2. 본문과 표에 같은 수치를 중복해 적은 곳 (표만 남깁니다)")
        w("3. 목록을 길게 나열한 곳 (대표 몇 개만 남기고 전체는 "
          "저장소 파일을 가리킵니다)")
        w("")
        w("**줄이면 안 되는 것**: 그림, 표, 한계 서술, 'AI 예측이며 "
          "실험 결과가 아니다' 류의 단서. 글자 크기와 여백도 "
          "건드리지 마세요.")
        w("")
        w("줄인 절은 절 단위로 다시 저장해 주세요 "
          "(`section_08.md` 처럼). 고치지 않은 절은 그대로 두세요.")
        w("")

    w("## 저장 방법 — 중요")
    w("")
    w("지난번에 **본문 전체를 한 번의 `write` 호출에 담아 5회 모두 "
      "실패했습니다.** 인자가 너무 길어 JSON 파싱이 깨졌습니다.")
    w("")
    w("이번에는 **절 하나씩 따로 저장**하세요.")
    w("")
    w("```")
    for s in todo:
        w("write  %s/report_generation/raw/section_%02d.md   ← %s절만"
          % (rel, s["order"], s["order"]))
    w("```")
    w("")
    w("한 번에 한 절씩, 각각 별도 `write` 호출로 저장하세요. "
      "여러 절을 한 호출에 담지 마세요.")
    w("")
    w("저장이 끝나면 어느 파일에 무엇을 썼는지 알려 주세요. 합치는 "
      "일은 제가 합니다.")
    w("")
    w("## 하지 말 것")
    w("")
    w("- 이미 쓴 절을 다시 쓰지 마세요.")
    w("- 없는 수치를 만들지 마세요. 앞 절에서 쓴 값과 어긋나게 하지 "
      "마세요.")
    w("- 실제 확인한 출처 11건 밖의 문헌이나 DOI 를 적지 마세요.")
    w("- 본문 전체를 한 호출에 담지 마세요.")

    path = os.path.join(OUT, "continuation_prompt.md")
    io.open(path, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("이어 쓰기 지시문: %s"
          % os.path.relpath(path, root).replace("\\", "/"))
    print("  이미 쓴 절 %d개, 이번에 쓸 절 %d개"
          % (len(done_secs), len(todo)))
    for s in todo:
        print("    %s. %s (%s쪽)" % (s["order"], s["section"],
                                    s["page_budget"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
