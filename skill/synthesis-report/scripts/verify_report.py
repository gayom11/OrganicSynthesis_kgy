# -*- coding: utf-8 -*-
"""Solar Pro4 가 쓴 보고서를 검증하고 DOCX·PDF 로 바꾼다.

이 스크립트는 **본문을 고치지 않는다.** 문제를 찾아 적을 뿐이다.
고칠 것이 있으면 Solar Pro4 에게 수정 요청을 보낸다.

하는 일, 순서대로:
  1. 보고서가 가리키는 그림·표 파일이 실제로 있는지
  2. 참고문헌이 실제 확인한 출처인지
  3. 수치가 결과 파일의 값과 맞는지 (check_numbers.py)
  4. DOCX 변환
  5. PDF 변환과 Word 가 센 쪽수
  6. 쪽수 판정

사용:
  python verify_report.py --root <저장소> --report <보고서.md> \
      [--results-dir results/<물질>] [--skip-convert]
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess

DEFAULT_RESULTS_REL = "results/vortioxetine_full"
PAGE_LIMIT = 20
TARGET_MIN, TARGET_MAX = 17, 19


def sha(path):
    return hashlib.sha256(io.open(path, "rb").read()).hexdigest()


def load(path, default=None):
    if not os.path.isfile(path):
        return default
    return json.load(io.open(path, encoding="utf-8"))


def check_images(report_path, root, I):
    """보고서가 넣은 그림 파일이 실제로 있는지 본다."""
    text = io.open(report_path, encoding="utf-8").read()
    base = os.path.dirname(os.path.abspath(report_path))
    refs = re.findall(r"!\[([^\]]*)\]\(([^)]+?)\)(?:\{[^}]*\})?", text)
    fm = load(os.path.join(I, "figure_manifest.json"), {})
    known = {os.path.basename(f["image_path"]): f
             for f in fm.get("figures", [])}

    rows, missing, unknown = [], [], []
    for caption, path in refs:
        clean = path.split()[0].strip("'\"")
        full = clean if os.path.isabs(clean) else os.path.join(base, clean)
        exists = os.path.isfile(full)
        name = os.path.basename(clean)
        fig = known.get(name)
        rows.append({"caption": caption[:70], "path": clean,
                     "exists": exists,
                     "figure_id": fig["figure_id"] if fig else None,
                     "in_manifest": bool(fig)})
        if not exists:
            missing.append(clean)
        elif not fig:
            unknown.append(clean)

    # 그림 설명에 적힌 표시 번호가 나오는 차례와 맞는지 본다.
    #
    # 한 번 어긋난 적이 있다. 매니페스트의 F-id 를 그대로 표시 번호로
    # 쓰라고 지시문에 적은 탓에 4절에서 그림 3이 그림 2보다 먼저 나왔다.
    # 번호만 보면 틀린 데가 없어 보여서 Word 로 쪽을 재 보기 전까지
    # 아무도 몰랐다.
    shown = []
    for caption, path in refs:
        m = re.match(r"\s*그림\s*(\d+)", caption)
        shown.append((int(m.group(1)) if m else None,
                      os.path.basename(path.split()[0].strip("'\""))))
    nums = [n for n, _ in shown if n is not None]
    out_of_order = [{"shown": n, "expected": i, "file": f}
                    for i, (n, f) in enumerate(shown, 1)
                    if n is not None and n != i]
    dup = sorted({n for n in nums if nums.count(n) > 1})
    no_number = [f for n, f in shown if n is None]

    used = {r["figure_id"] for r in rows if r["figure_id"]}
    all_ids = {f["figure_id"] for f in fm.get("figures", [])}
    return {
        "images_referenced": len(rows),
        "details": rows,
        "missing_files": missing,
        "not_in_manifest": unknown,
        "figure_ids_used": sorted(used),
        "figure_ids_unused": sorted(all_ids - used),
        "numbers_out_of_order": out_of_order,
        "numbers_duplicated": dup,
        "captions_without_number": no_number,
        "note": "매니페스트에 없는 그림은 어디서 왔는지 확인한다. "
                "쓰지 않은 그림이 있는 것은 잘못이 아니다.",
    }


def check_references(report_path, root, V):
    """참고문헌이 실제 확인한 출처인지 본다."""
    text = io.open(report_path, encoding="utf-8").read()
    reg = os.path.join(V, "literature_validation", "evidence",
                       "literature_registry.csv")
    known_ids, known_titles = set(), []
    if os.path.isfile(reg):
        import csv
        for row in csv.DictReader(io.open(reg, encoding="utf-8-sig")):
            # 열 이름을 고정하지 않는다. 물질이 바뀌면 등록부 열 이름도
            # 바뀔 수 있다. 이름에 doi/patent/identifier 가 들어간 열을
            # 전부 식별자로 본다. 처음에는 'doi','patent_number' 만 봤고,
            # 실제 열 이름이 'doi_or_patent_number' 여서 식별자 11개를
            # 0개로 읽었다. 그 탓에 확인된 문헌 11건이 전부 '등록부에
            # 없음' 으로 찍혔다.
            for key, v in row.items():
                if not key:
                    continue
                k = key.strip().lower()
                if not any(w in k for w in ("doi", "patent", "identifier")):
                    continue
                if "family" in k:          # 패밀리 이름은 식별자가 아니다
                    continue
                v = (v or "").strip()
                if v:
                    known_ids.add(v.lower())
            t = (row.get("title") or "").strip()
            if t:
                known_titles.append(t)

    # 보고서에 나온 DOI 와 특허 번호
    dois = set(m.lower() for m in re.findall(r"10\.\d{4,9}/[^\s)\]\",]+", text))
    patents = set(m.upper() for m in re.findall(
        r"\b(?:US|EP|WO|CN|KR|JP)\s?\d{6,}(?:\s?[A-Z]\d?)?\b", text))

    def norm(x):
        return re.sub(r"[\s\-]", "", x).lower().rstrip(".,;")

    known_norm = {norm(k) for k in known_ids}
    doi_unknown = [d for d in dois if norm(d) not in known_norm]
    pat_unknown = [p for p in patents if norm(p) not in known_norm]

    return {
        "registry_found": os.path.isfile(reg),
        "registry_identifiers": len(known_ids),
        "dois_in_report": sorted(dois),
        "patents_in_report": sorted(patents),
        "dois_not_in_registry": sorted(doi_unknown),
        "patents_not_in_registry": sorted(pat_unknown),
        "verdict": ("확인됨" if not doi_unknown and not pat_unknown
                    else "등록부에 없는 식별자가 있다"),
        "note": "등록부에 없는 식별자는 날조이거나 표기가 다른 것이다. "
                "원문과 대조해 확인한다.",
    }


def substance_slug(V, rel):
    """보고서 파일 이름에 쓸 물질 이름을 결과에서 가져온다.

    물질마다 달라야 한다. 고정해 두면 다른 물질로 돌렸을 때
    엉뚱한 이름의 파일이 나온다.
    """
    for cand in (os.path.join(V, "input.json"),
                 os.path.join(V, "validation.json")):
        if os.path.isfile(cand):
            try:
                d = json.load(io.open(cand, encoding="utf-8"))
            except Exception:
                continue
            for key in ("name", "substance", "substance_name", "compound"):
                v = d.get(key)
                if isinstance(v, str) and v.strip():
                    return re.sub(r"[^0-9A-Za-z_\-]+", "_",
                                  v.strip()).strip("_").lower()
    # 결과 폴더 이름에서 가져온다. results/<물질>_full 형태다.
    base = os.path.basename(rel.rstrip("/"))
    return re.sub(r"_full$", "", base) or "report"


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", **kw)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--report", required=True, help="Solar Pro4 가 쓴 .md")
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_REL)
    ap.add_argument("--skip-convert", action="store_true",
                    help="변환 없이 검사만 한다")
    ap.add_argument("--python", default=None)
    a = ap.parse_args()

    root = os.path.abspath(a.root)
    rel = a.results_dir.replace("\\", "/").rstrip("/")
    V = os.path.join(root, *rel.split("/"))
    I = os.path.join(V, "integrated_analysis")
    OUT = os.path.join(V, "report_generation")
    VAL = os.path.join(OUT, "validation")
    os.makedirs(VAL, exist_ok=True)
    S = os.path.join(root, "skill", "synthesis-report", "scripts")
    py = a.python or os.sys.executable

    if not os.path.isfile(a.report):
        print("보고서 파일이 없다: %s" % a.report)
        return 2

    report = {"report": os.path.relpath(a.report, root).replace("\\", "/"),
              "report_sha256": sha(a.report),
              "report_lines": len(io.open(a.report, encoding="utf-8")
                                  .read().splitlines())}

    print("보고서 검증: %s" % a.report)
    print("  %d줄, SHA-256 %s" % (report["report_lines"],
                                 report["report_sha256"][:16]))
    print()

    # --- 1. 그림 ---
    print("1. 그림")
    img = check_images(a.report, root, I)
    report["images"] = img
    print("   넣은 그림 %d개, 파일 없는 것 %d개, 매니페스트에 없는 것 %d개"
          % (img["images_referenced"], len(img["missing_files"]),
             len(img["not_in_manifest"])))
    for m in img["missing_files"]:
        print("     [없음] %s" % m)
    for u in img["not_in_manifest"]:
        print("     [출처 확인 필요] %s" % u)
    if img["figure_ids_unused"]:
        print("   쓰지 않은 그림: %s" % ", ".join(img["figure_ids_unused"]))
    if img["numbers_out_of_order"]:
        print("   번호가 나오는 차례와 어긋난 그림 %d개"
              % len(img["numbers_out_of_order"]))
        for o in img["numbers_out_of_order"]:
            print("     그림 %s -> 그림 %s 여야 한다  %s"
                  % (o["shown"], o["expected"], o["file"]))
        print("     번호가 아니라 파일 이름으로 찾아 고친다. 번호로 차례로"
              " 바꾸면 2와 3을 맞바꿀 때 둘 다 3이 된다.")
    if img["numbers_duplicated"]:
        print("   겹치는 번호: %s"
              % ", ".join("그림 %d" % n for n in img["numbers_duplicated"]))
    if img["captions_without_number"]:
        print("   번호 없는 그림 설명 %d개: %s"
              % (len(img["captions_without_number"]),
                 ", ".join(img["captions_without_number"])))
    if not (img["numbers_out_of_order"] or img["numbers_duplicated"]
            or img["captions_without_number"]):
        print("   번호 차례: 1~%d, 어긋남 없음" % img["images_referenced"])
    print()

    # --- 2. 참고문헌 ---
    print("2. 참고문헌")
    ref = check_references(a.report, root, V)
    report["references"] = ref
    print("   DOI %d건, 특허 %d건 / 등록부 식별자 %d건"
          % (len(ref["dois_in_report"]), len(ref["patents_in_report"]),
             ref["registry_identifiers"]))
    for d in ref["dois_not_in_registry"]:
        print("     [등록부에 없음] %s" % d)
    for p_ in ref["patents_not_in_registry"]:
        print("     [등록부에 없음] %s" % p_)
    print("   판정: %s" % ref["verdict"])
    print()

    # --- 3. 수치 ---
    print("3. 수치")
    rc, out = run([py, os.path.join(S, "check_numbers.py"),
                   "--report", a.report, "--dir", rel], cwd=root)
    io.open(os.path.join(VAL, "check_numbers_output.txt"), "w",
            encoding="utf-8").write(out)
    for line in out.splitlines():
        if line.strip():
            print("   " + line)
    m = re.search(r"문제 (\d+)건", out)
    report["number_check"] = {
        "problems": int(m.group(1)) if m else None,
        "exit_code": rc,
        "output_file": "report_generation/validation/check_numbers_output.txt",
    }
    print()

    if a.skip_convert:
        json.dump(report, io.open(os.path.join(VAL, "report_validation.json"),
                                  "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("변환은 건너뛰었다 (--skip-convert)")
        return 0

    # --- 4. DOCX ---
    print("4. DOCX 변환")
    stem = "%s_synthesis_report" % substance_slug(V, rel)
    rdir = os.path.join(root, "report")
    os.makedirs(rdir, exist_ok=True)
    md_final = os.path.join(rdir, stem + ".md")
    if os.path.abspath(a.report) != os.path.abspath(md_final):
        shutil.copy2(a.report, md_final)
        print("   본문을 제출 폴더로 복사: report/%s.md" % stem)
    docx = os.path.join(rdir, stem + ".docx")
    rc, out = run([py, os.path.join(S, "md_to_docx.py"), md_final, docx],
                  cwd=root)
    if rc != 0 or not os.path.isfile(docx):
        print("   변환 실패:")
        print("   " + out.strip()[:500])
        report["docx"] = {"ok": False, "error": out.strip()[:1000]}
        json.dump(report, io.open(os.path.join(VAL, "report_validation.json"),
                                  "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        return 1
    report["docx"] = {"ok": True, "path": "report/%s.docx" % stem,
                      "sha256": sha(docx), "bytes": os.path.getsize(docx)}
    print("   report/%s.docx  %d바이트" % (stem, os.path.getsize(docx)))
    print()

    # --- 5. PDF 와 Word 쪽수 ---
    print("5. PDF 변환과 쪽수")
    pdf = os.path.join(rdir, stem + ".pdf")
    ps1 = os.path.join(S, "docx_to_pdf.ps1")
    word_pages = None
    rc, out = run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                   "-File", ps1, "-In", docx.replace("/", "\\"),
                   "-Out", pdf.replace("/", "\\")], cwd=root)
    mp = re.search(r"PAGES=(\d+)", out)
    if mp:
        word_pages = int(mp.group(1))
        print("   Word 가 센 쪽수: %d" % word_pages)
    if os.path.isfile(pdf):
        report["pdf"] = {"ok": True, "path": "report/%s.pdf" % stem,
                         "sha256": sha(pdf), "bytes": os.path.getsize(pdf),
                         "word_counted_pages": word_pages}
        print("   report/%s.pdf  %d바이트" % (stem, os.path.getsize(pdf)))
    else:
        report["pdf"] = {"ok": False, "error": out.strip()[:1000],
                         "note": "Word 로 PDF 를 만들지 못했다. "
                                 "DOCX 는 있으므로 수동 변환할 수 있다."}
        print("   PDF 변환 실패:")
        print("   " + out.strip()[:400])
    print()

    # --- 6. 쪽수 판정 ---
    print("6. 쪽수 판정")
    cmd = [py, os.path.join(S, "check_pages.py"), "--docx", docx,
           "--limit", str(PAGE_LIMIT), "--target-min", str(TARGET_MIN),
           "--target-max", str(TARGET_MAX),
           "--out", os.path.join(VAL, "page_check.json")]
    if os.path.isfile(pdf):
        cmd += ["--pdf", pdf]
    if word_pages:
        cmd += ["--word-pages", str(word_pages)]
    rc, out = run(cmd, cwd=root)
    for line in out.splitlines():
        if line.strip():
            print("   " + line)
    report["pages"] = load(os.path.join(VAL, "page_check.json"), {})
    print()

    # --- 종합 ---
    problems = []
    if img["missing_files"]:
        problems.append("그림 파일 %d개를 찾지 못했다" % len(img["missing_files"]))
    if ref["dois_not_in_registry"] or ref["patents_not_in_registry"]:
        problems.append("등록부에 없는 문헌 식별자가 있다")
    if report["number_check"]["problems"]:
        problems.append("수치 문제 %d건" % report["number_check"]["problems"])
    pv = (report.get("pages") or {}).get("verdict", "")
    if pv.startswith("상한 초과"):
        problems.append("쪽수가 상한 %d쪽을 넘었다" % PAGE_LIMIT)

    report["problems"] = problems
    report["ready_to_submit"] = not problems
    json.dump(report, io.open(os.path.join(VAL, "report_validation.json"),
                              "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("=== 종합 ===")
    if problems:
        print("고쳐야 할 것 %d건:" % len(problems))
        for p_ in problems:
            print("  - %s" % p_)
        print()
        print("본문을 직접 고치지 않는다. Solar Pro4 에게 수정 요청을 보낸다.")
        print("수정 요청서: python %s --root . --report %s"
              % (os.path.join("skill", "synthesis-report", "scripts",
                              "build_revision_request.py"), a.report))
    else:
        print("찾은 문제 없음. 제출 가능한 상태다.")
    print()
    print("검증 기록: %s/report_validation.json"
          % os.path.relpath(VAL, root).replace("\\", "/"))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
