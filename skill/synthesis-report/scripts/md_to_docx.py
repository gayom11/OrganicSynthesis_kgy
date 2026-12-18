#!/usr/bin/env python
"""report.md(마크다운 일부)를 report.docx 로 바꾼다. python-docx 가 필요하다: pip install python-docx

지원하는 문법
  # 제목        ## 절        ### 소절
  문단(빈 줄로 구분)        - 목록        1. 번호 목록
  | 파이프 | 표 |           ![그림 캡션](경로){width=12}     (width 는 cm, 생략하면 15)
  **굵게**   `코드`         <!-- pagebreak -->

사용: python md_to_docx.py report/report.md report/report.docx
이미지 경로는 report.md 가 있는 폴더를 기준으로 읽는다.
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = "맑은 고딕"
TEAL = RGBColor(0x00, 0x6D, 0x70)
NAVY = RGBColor(0x16, 0x2B, 0x48)
GRAY = RGBColor(0x47, 0x59, 0x6B)


def set_font(style_or_run, name=FONT):
    style_or_run.font.name = name
    rpr = style_or_run.element.get_or_add_rPr() if hasattr(style_or_run.element, "get_or_add_rPr") else style_or_run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)


# 본문 글자 크기(pt). **이 값을 분량 맞추려고 줄이지 않는다.**
# 20쪽을 넘기면 글자 크기가 아니라 본문 내용을 줄인다.
BODY_PT = 11.0
# 아래 크기들은 본문 크기에서 끌어온다. 본문보다 제목이 작아지거나
# 표가 본문만큼 커지는 일이 없도록 한 곳에서 맞춘다.
CAPTION_PT = BODY_PT - 1.0      # 그림·표 설명
TABLE_PT = BODY_PT - 1.0        # 표 안 글자
TABLE_HEAD_PT = BODY_PT - 1.0   # 표 머리글
H2_PT = BODY_PT + 1.5
H1_PT = BODY_PT + 3.0
TITLE_PT = BODY_PT + 9.0


def setup(doc):
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    normal = doc.styles["Normal"]
    normal.font.size = Pt(BODY_PT)
    set_font(normal)
    normal.paragraph_format.space_after = Pt(2)
    normal.paragraph_format.line_spacing = 1.08
    for name, size, color in (("Title", TITLE_PT, NAVY),
                              ("Heading 1", H1_PT, TEAL),
                              ("Heading 2", H2_PT, NAVY)):
        st = doc.styles[name]
        st.font.size, st.font.bold = Pt(size), True
        st.font.color.rgb = color
        set_font(st)
        st.paragraph_format.space_before = Pt(7 if name != "Title" else 0)
        st.paragraph_format.space_after = Pt(4)
        st.paragraph_format.keep_with_next = True
    for name in ("List Bullet", "List Number"):
        set_font(doc.styles[name])


def add_runs(par, text, size=None, color=None, bold=None):
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run, is_bold = par.add_run(part[2:-2]), True
        elif part.startswith("`") and part.endswith("`"):
            run, is_bold = par.add_run(part[1:-1]), False
            set_font(run, "Consolas")
            run._element.get_or_add_rPr().find(qn("w:rFonts")).set(qn("w:eastAsia"), FONT)
        else:
            run, is_bold = par.add_run(part), False
        if is_bold or bold:
            run.bold = True
        if size:
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color
    return par


def shade(cell, hex_fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcpr.append(shd)


def line_width(text):
    """9pt 기준으로 한 줄의 폭(cm)을 근사한다."""
    total = 0.0
    for ch in text:
        if ord(ch) >= 0x1100:
            total += 0.33
        elif ch in "il.,:;|'!() ":
            total += 0.11
        elif ch.isupper() or ch in "mw@":
            total += 0.21
        else:
            total += 0.17
    return total


def column_widths(rows, total_cm=16.6):
    """내용 길이에 맞춰 열 너비(cm)를 정한다. 가장 긴 낱말은 줄바꿈 없이 들어가게 한다."""
    ideal, minimum = [], []
    for j in range(len(rows[0])):
        want = need = 0.0
        for r in rows:
            for line in re.sub(r"\*\*|`", "", r[j]).split("<br>"):
                want = max(want, line_width(line))
                for token in line.split():
                    need = max(need, min(line_width(token), 3.2))
        ideal.append(want + 0.4)
        minimum.append(need + 0.4)
    if sum(ideal) <= total_cm:
        return [w * total_cm / sum(ideal) for w in ideal]
    if sum(minimum) >= total_cm:
        return [w * total_cm / sum(minimum) for w in minimum]
    extra = total_cm - sum(minimum)
    spare = [max(i - m, 0.0) for i, m in zip(ideal, minimum)]
    return [m + extra * s / sum(spare) for m, s in zip(minimum, spare)]


def add_table(doc, rows):
    header, body = rows[0], rows[1:]
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for i, h in enumerate(header):
        cell = table.rows[0].cells[i]
        cell.text = ""
        add_runs(cell.paragraphs[0], h, size=TABLE_HEAD_PT,
                 bold=True)
        shade(cell, "D9EBEB")
    for r in body:
        cells = table.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = ""
            lines = v.split("<br>")
            for k, line in enumerate(lines):
                par = cells[i].paragraphs[0] if k == 0 else cells[i].add_paragraph()
                add_runs(par, line.strip(), size=TABLE_PT)
    widths = column_widths(rows)
    for j, w in enumerate(widths):
        table.columns[j].width = Cm(w)
    for ri, row in enumerate(table.rows):
        trpr = row._tr.get_or_add_trPr()
        # 한 행이 쪽 경계에서 반으로 갈리지는 않게 한다.
        trpr.append(OxmlElement("w:cantSplit"))
        if ri == 0:
            # 머리글은 표가 쪽을 넘어갈 때마다 다시 찍는다. 그래야
            # 둘째 쪽에서도 어느 열이 무엇인지 알 수 있다.
            trpr.append(OxmlElement("w:tblHeader"))
        for j, cell in enumerate(row.cells):
            cell.width = Cm(widths[j])
            for par in cell.paragraphs:
                par.paragraph_format.space_after = Pt(1)
                par.paragraph_format.line_spacing = 1.1
                # 머리글만 다음 행과 붙여 둔다. 예전에는 마지막 행을
                # 뺀 모든 행에 이것을 걸었는데, 그러면 표 전체가 한
                # 덩어리가 되어 남은 공간에 못 들어갈 때 통째로 다음
                # 쪽으로 밀렸다. 그 탓에 앞쪽에 반 쪽 넘게 비는 일이
                # 생겼다. 머리글이 반복되므로 갈려도 읽을 수 있다.
                if ri == 0:
                    par.paragraph_format.keep_with_next = True
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def keep_intro_with_next(doc):
    """표·그림 바로 앞의 문단이 다음 쪽에 혼자 남지 않도록 표·그림과 같은 쪽에 둔다."""
    for par in doc.paragraphs:
        nxt = par._p.getnext()
        if nxt is None or par.style.name.startswith(("Title", "Heading")):
            continue
        if nxt.tag == qn("w:tbl") or nxt.xpath(".//w:drawing") or (
                nxt.tag == qn("w:p") and nxt.xpath("./w:pPr/w:keepNext") and re.match(r"^(표) ?\d+[.:]", "".join(nxt.itertext()).strip())):
            par.paragraph_format.keep_with_next = True


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def convert(md_path, out_path):
    base = Path(md_path).parent
    lines = Path(md_path).read_text(encoding="utf-8").splitlines()
    doc = Document()
    setup(doc)
    i, buf = 0, []

    def flush():
        if buf:
            par = doc.add_paragraph()
            add_runs(par, " ".join(s.strip() for s in buf))
            if re.match(r"^(표|그림) ?\d+[.:]", buf[0].strip()):
                par.paragraph_format.keep_with_next = buf[0].strip().startswith("표")
                for r in par.runs:
                    r.font.size, r.bold = Pt(CAPTION_PT), True
            buf.clear()

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            flush(); i += 1; continue
        if s == "<!-- pagebreak -->":
            flush(); doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE); i += 1; continue
        m = re.match(r"^(#{1,3})\s+(.*)$", s)
        if m:
            flush()
            level = len(m.group(1))
            style = {1: "Title", 2: "Heading 1", 3: "Heading 2"}[level]
            par = doc.add_paragraph(style=style)
            add_runs(par, m.group(2))
            i += 1; continue
        m = re.match(r"^!\[(.*?)\]\((.*?)\)(\{width=([\d.]+)\})?$", s)
        if m:
            flush()
            width = float(m.group(4)) if m.group(4) else 15.0
            doc.add_picture(str(base / m.group(2)), width=Cm(width))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            doc.paragraphs[-1].paragraph_format.keep_with_next = True
            doc.paragraphs[-1].paragraph_format.line_spacing = 1.0   # 배수 줄간격이 그림 높이를 늘리지 않게 한다
            cap = doc.add_paragraph()
            add_runs(cap, m.group(1), size=9.5, color=GRAY)
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1; continue
        if s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                if not re.match(r"^\|[\s:|-]+\|$", lines[i].strip()):
                    rows.append(split_row(lines[i]))
                i += 1
            add_table(doc, rows); continue
        m = re.match(r"^(-|\d+\.)\s+(.*)$", s)
        if m:
            flush()
            par = doc.add_paragraph(style="List Bullet" if m.group(1) == "-" else "List Number")
            add_runs(par, m.group(2))
            par.paragraph_format.space_after = Pt(2)
            i += 1; continue
        buf.append(line); i += 1
    flush()
    # keep_intro_with_next(doc)  # 쪽 낭비 때문에 껐다. 아래 주석 참조.
    doc.save(out_path)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("사용: python md_to_docx.py report/report.md report/report.docx")
    convert(sys.argv[1], sys.argv[2])
    print("저장:", sys.argv[2])

# --- 서식에 관한 기록 -------------------------------------------------
#
# 이 파일은 교수님 예제의 md_to_docx.py 를 가져온 것이다. 원본은
# ai_synthesis_final_project_example/ 안에 그대로 있고 동결 기준에
# 들어 있다. 이 사본만 아래와 같이 고쳤다.
#
#   줄 간격        1.15  -> 1.08   (홑간격 1.0 보다는 여전히 넓다)
#   문단 뒤 간격   5pt   -> 3pt
#   제목 앞/뒤     14/6  -> 9/4pt
#   좌우 여백      2.2   -> 2.0cm  (위아래 1.8cm 은 그대로)
#   keep_intro_with_next  끔
#
# 글자 크기 10pt 와 위아래 여백은 건드리지 않았다. 그림과 그림 설명을
# 같은 쪽에 붙이는 것도 그대로다.
#
# 왜 껐는가. keep_intro_with_next 는 표·그림 바로 앞 문단을 표·그림과
# 같은 쪽에 붙인다. 그 탓에 '제목 + 들머리 문단 + 그림 + 그림 설명'이
# 한 덩어리가 되어, 앞쪽에 400pt 넘게 남아 있어도 통째로 다음 쪽으로
# 밀렸다. 실제로 3쪽에 469pt, 6쪽에 297pt, 18쪽에 209pt 가 비었다.
#
# 다만 이것만 끄면 오히려 24쪽이 됐다. 간격 조정과 함께여야 효과가
# 있었다. 측정값은 다음과 같다 (같은 원고, 그림 폭 12cm).
#
#   원본 그대로                       23쪽, 빈 공간 2,159pt
#   붙이기만 끔                       24쪽, 3,077pt
#   간격만 줄임                       23쪽, 2,559pt
#   간격 + 붙이기 끔                  22쪽, 1,671pt
#   간격 더 줄임 + 여백               21쪽, 2,147pt
#   위 전부 (지금 설정)               20쪽, 1,509pt
#
# 더 약한 조합(줄 간격 1.12, 여백 2.1cm)은 모두 22쪽이었다. 20쪽에
# 닿는 조합은 이것뿐이다.
# ---------------------------------------------------------------------
