# -*- coding: utf-8 -*-
"""DOCX 의 쪽수를 센다.

Markdown 줄 수로 쪽수를 짐작하지 않는다. 변환한 뒤에 센다.

쪽수를 세는 방법은 셋이다.
0. **Word 가 직접 센 쪽수** — 가장 정확하다. docx_to_pdf.ps1 이
   Word COM 으로 열어 재배치한 뒤 센다. 교수님 예제에서 Word 가 센 6쪽이
   실제 PDF 6쪽과 일치함을 확인했다.
1. Word 가 기록해 둔 쪽수 (docProps/app.xml 의 Pages). 변환 직후에는
   이 값이 없거나 1 로 적혀 있다. python-docx 는 쪽 나눔을 계산하지 않기
   때문이다. **이 값을 그대로 믿지 않는다.**
2. Word 나 LibreOffice 로 한 번 열어 다시 저장하면 Word 가 쪽수를 적는다.

그래서 이 도구는 세 가지를 따로 보고한다.
  - 파일에 적힌 쪽수 (믿을 수 있는지 함께 표시)
  - 명시적 쪽 나눔 개수 (최소 쪽수의 하한)
  - 내용량으로 어림한 쪽수 (참고용. 단정하지 않는다)

PDF 가 있으면 PDF 를 센다. PDF 의 쪽수는 정확하다.

사용: python check_pages.py --docx <파일> [--pdf <파일>] [--limit 20]
"""
import argparse
import json
import os
import re
import zipfile


def recorded_pages(path):
    """파일에 적힌 쪽수를 읽는다. 없으면 None."""
    try:
        with zipfile.ZipFile(path) as z:
            if "docProps/app.xml" not in z.namelist():
                return None
            xml = z.read("docProps/app.xml").decode("utf-8", "replace")
    except (zipfile.BadZipFile, OSError):
        return None
    m = re.search(r"<Pages>(\d+)</Pages>", xml)
    return int(m.group(1)) if m else None


def pdf_pages(path):
    """PDF 의 쪽수를 센다. 이 값은 정확하다.

    쪽 트리의 /Count 를 먼저 보고, 없으면 /Type /Page 객체를 센다.
    """
    try:
        data = open(path, "rb").read()
    except OSError:
        return None
    counts = [int(x) for x in re.findall(rb"/Count\s+(\d+)", data)]
    if counts:
        return max(counts)
    n = len(re.findall(rb"/Type\s*/Page[^s]", data))
    return n or None


# 어림값 보정. 교수님 예제 1건으로 재어 본 값이다.
# 변환한 DOCX 의 어림값 4.3쪽에 대해 실제 PDF 가 6쪽이었다.
# **표본이 1건이므로 정확한 보정이 아니다.** 어림값을 어림값으로 쓴다.
CALIBRATION = 6.0 / 4.3
CALIBRATION_NOTE = ("교수님 예제 1건(어림 4.3쪽 대 실제 6쪽)으로 맞춘 "
                    "계수다. 표본이 1건이라 정확하지 않다.")


def measure(path):
    from docx import Document
    from docx.oxml.ns import qn

    doc = Document(path)
    breaks = len(doc.element.body.findall(
        ".//" + qn("w:br") + "[@" + qn("w:type") + "='page']"))

    # 내용량으로 어림한다. 본문 10pt, 줄간격 1.15, A4 에
    # 한 쪽당 들어가는 줄 수를 대략 44줄로 본다.
    LINES_PER_PAGE = 44
    CHARS_PER_LINE = 48          # 한글 기준
    lines = 0
    for par in doc.paragraphs:
        text = par.text.strip()
        if not text:
            lines += 0.4
            continue
        n = max(1, -(-len(text) // CHARS_PER_LINE))
        if par.style.name.startswith(("Title", "Heading")):
            n += 1.2             # 제목 앞뒤 여백
        lines += n
    for tbl in doc.tables:
        lines += len(tbl.rows) * 1.25 + 1.5
    images = len(doc.element.body.findall(".//" + qn("w:drawing")))
    lines += images * 13         # 그림 한 장이 차지하는 줄 수의 어림값

    return {
        "page_breaks": breaks,
        "paragraphs": len(doc.paragraphs),
        "tables": len(doc.tables),
        "images": images,
        "estimated_pages_raw": round(lines / LINES_PER_PAGE, 1),
        "estimated_pages": round(lines / LINES_PER_PAGE * CALIBRATION, 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", required=True)
    ap.add_argument("--pdf", default=None,
                    help="PDF 도 있으면 준다. 쪽수를 정확히 센다")
    ap.add_argument("--word-pages", type=int, default=None,
                    help="Word 가 센 쪽수 (docx_to_pdf.ps1 의 PAGES 값). "
                         "가장 정확하다")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--target-min", type=int, default=None,
                    help="권장 분량 하한. 넘기면 안 되는 값이 아니라 "
                         "목표 범위다")
    ap.add_argument("--target-max", type=int, default=None)
    ap.add_argument("--out")
    a = ap.parse_args()

    if not os.path.isfile(a.docx):
        print("파일이 없다: %s" % a.docx)
        return 2

    rec = recorded_pages(a.docx)
    m = measure(a.docx)
    exact = pdf_pages(a.pdf) if a.pdf else None
    # 변환 직후에는 Word 가 쪽수를 적지 않는다. 1 이면 믿지 않는다.
    rec_trusted = rec is not None and rec > 1

    verdict = "확인 필요"
    basis = "어림값"
    pages = m["estimated_pages"]
    if a.word_pages:
        pages, basis = a.word_pages, "Word 가 센 쪽수 (가장 정확)"
        verdict = "상한 이내" if a.word_pages <= a.limit else "상한 초과"
        if exact and exact != a.word_pages:
            verdict += " (주의: PDF 쪽수 %d 와 다르다)" % exact
    elif exact:
        pages, basis = exact, "PDF 쪽수 (정확)"
        verdict = "상한 이내" if exact <= a.limit else "상한 초과"
    elif rec_trusted:
        pages, basis = rec, "파일에 적힌 값"
        verdict = "상한 이내" if rec <= a.limit else "상한 초과"
    elif m["estimated_pages"] > a.limit * 1.15:
        verdict = "상한 초과 가능성 높음"
    elif m["estimated_pages"] <= a.limit * 0.85:
        verdict = "상한 이내로 보임"

    report = {
        "file": a.docx,
        "limit": a.limit,
        "word_counted_pages": a.word_pages,
        "pdf_pages_exact": exact,
        "recorded_pages": rec,
        "recorded_pages_trusted": rec_trusted,
        "page_breaks": m["page_breaks"],
        "minimum_pages_from_breaks": m["page_breaks"] + 1,
        "estimated_pages": m["estimated_pages"],
        "estimated_pages_raw": m["estimated_pages_raw"],
        "estimation_basis": "문단·표·그림의 양으로 어림한 값이다. "
                            "실제 쪽수가 아니다.",
        "calibration": CALIBRATION_NOTE,
        "paragraphs": m["paragraphs"],
        "tables": m["tables"],
        "images": m["images"],
        "pages_used_for_verdict": pages,
        "verdict_basis": basis,
        "verdict": verdict,
        "how_to_get_exact_count":
            "Word 나 LibreOffice 로 열어 다시 저장한 뒤 이 도구를 "
            "다시 돌린다. 그러면 파일에 적힌 쪽수를 쓸 수 있다.",
    }
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=1)

    print("쪽수 점검: %s" % a.docx)
    if a.word_pages:
        print("  Word 가 센 쪽수   : %d  (가장 정확)" % a.word_pages)
    if exact:
        print("  PDF 쪽수         : %d  (정확)" % exact)
    print("  파일에 적힌 쪽수 : %s%s"
          % (rec if rec is not None else "없음",
             "" if rec_trusted else "  (변환 직후라 믿을 수 없다)"))
    print("  쪽 나눔 개수     : %d  → 최소 %d쪽"
          % (m["page_breaks"], m["page_breaks"] + 1))
    print("  어림한 쪽수      : %.1f  (보정 전 %.1f / 문단 %d, 표 %d, 그림 %d)"
          % (m["estimated_pages"], m["estimated_pages_raw"],
             m["paragraphs"], m["tables"], m["images"]))
    print("  상한 %d쪽에 대한 판정: %s (%s)" % (a.limit, verdict, basis))
    if a.target_min and a.target_max and basis != "어림값":
        in_range = a.target_min <= pages <= a.target_max
        report["target_range"] = [a.target_min, a.target_max]
        report["in_target_range"] = in_range
        print("  목표 범위 %d~%d쪽: %s"
              % (a.target_min, a.target_max,
                 "들어옴" if in_range else
                 ("모자람" if pages < a.target_min else "넘침")))
    if not exact and not rec_trusted:
        print("  정확한 쪽수를 알려면 PDF 로 내보내 --pdf 로 주거나,")
        print("  Word 로 한 번 열어 저장한 뒤 다시 센다.")
    return 1 if verdict.startswith("상한 초과") else 0


if __name__ == "__main__":
    raise SystemExit(main())
