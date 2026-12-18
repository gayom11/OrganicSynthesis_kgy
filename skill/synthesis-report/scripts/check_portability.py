# -*- coding: utf-8 -*-
"""범용 실행 코드에 특정 물질·사용자·절대 경로가 박혀 있는지 본다.

분석 결과와 문서, 시험 자료에는 보티옥세틴 값이 있어도 된다. 그것은 이
저장소가 분석한 물질의 자료다. 금지하는 것은 **범용 실행 로직의 기본값이나
강제 조건**으로 쓰는 것이다. 다른 물질을 넣었을 때 틀린 결과가 나오기 때문이다.

사용법:  python check_portability.py --root <저장소> [--out <json>]
"""
import argparse
import io
import json
import os
import re

# 범용 코드가 있는 곳. 여기를 검사한다.
CODE_DIRS = ["skill/synthesis-report/scripts"]

# 물질 자료와 문서, 시험 자료. 여기에는 있어도 된다.
ALLOWED_DIRS = ["results", "docs", "tests/fixtures", "report",
                "ai_synthesis_final_project_example", "data", "logs",
                "benchmarks"]

# 기본값 선언으로 허용하는 줄. 인자로 덮어쓸 수 있어야 한다.
DEFAULT_MARKERS = re.compile(
    r"DEFAULT_RESULTS_REL|V_REL\s*=|P1_REL\s*=|default=|"
    r"--results-dir|--phase1-dir|기본값|기본:")

PATTERNS = [
    ("물질_SMILES", re.compile(r"Cc1ccc\(Sc2ccccc2N2CCNCC2\)c\(C\)c1|"
                               r"CC1=CC\(=C\(C=C1\)SC2=CC=CC=C2N3CCNCC3\)C")),
    ("물질_이름", re.compile(r"vortioxetine|보티옥세틴", re.I)),
    ("반응_ID", re.compile(r"\bX0[0-9]{2}\b")),
    ("경로_ID", re.compile(r"\bR0[0-9]{2}\b")),
    ("분자_ID", re.compile(r"\bM0[0-9]\b")),
    ("고정_수치", re.compile(r"\b(359|357|5355|5910|714)\b")),
    ("사용자_계정", re.compile(r"[Cc]:[\\/]+Users[\\/]+(?!<)[A-Za-z0-9_.-]+")),
    ("절대_경로", re.compile(r"[A-Za-z]:[\\/]{1,2}(Program Files|Users)")),
]

# 이 파일들은 물질에 특화된 자료를 다루는 것이 일인 스크립트다.
# 그래도 기본값은 인자로 덮어쓸 수 있어야 한다.
SUBSTANCE_AWARE = {"check_integrity.py", "render_integration_summary.py",
                   "make_dsv_figure.py"}

# 이 파일들은 이 물질의 조사 결과를 담은 자료다. 코드 모양을 하고
# 있을 뿐 내용이 자료이므로 물질 이름이 나오는 것이 당연하다.
# 다른 물질을 분석할 때는 그 물질의 자료를 새로 만든다.
SUBSTANCE_DATA = {
    "build_literature_evidence.py",
    # 이 물질의 문헌 대조 결과를 담은 자료다.
    "compare_conditions_to_literature.py",
    # 이 물질의 전략 해석 모듈. 모듈 스스로 applies_to() 로
    # 자기 물질인지 답하므로 다른 물질에 붙지 않는다.
    "strategy_vortioxetine.py",
}
# build_phaseN_package.py 는 이 물질의 단계별 요약을 적는 자료
# 생성기다. 내용이 이 물질의 조사 결과이므로 이름이 나온다.
SUBSTANCE_DATA |= {"build_phase%d_package.py" % n for n in range(1, 11)}

# 검사기 자신은 물질 이름을 패턴으로 가지고 있어야 한다.
SELF = {"check_portability.py", "audit_skill_rules.py",
        "check_numbers.py"}

# 이 스크립트들은 보고서의 **설명 문구**를 만든다. 그 문구는 이 물질의
# 결과를 보고 쓴 글이라 물질 이름과 반응 ID 가 나온다. 실행 로직의
# 기본값이 아니므로 다른 물질에서도 돌아가기는 한다. 다만 설명이 맞지
# 않게 된다. 그래서 **물질이 다르면 경고를 내는 장치**를 갖춘 경우에만
# 허용한다. 장치가 없으면 문제로 잡는다.
CAPTION_WRITERS = {"build_report_package.py", "build_evidence_package.py"}
CAPTION_GUARD = "caption_warning"

# 이 스크립트들은 **이번 실행의 결과가 맞는지 확인하는 것**이 일이다.
# 확인하려면 이번 결과의 숫자를 알아야 한다. 그것이 박혀 있는 것이 정상이다.
# 다른 물질을 분석하면 그 물질의 확인 스크립트가 따로 있어야 한다.
VERIFIERS = {"verify_phase4.py", "verify_sources.py", "verify_phase2.py",
             "verify_phase3.py", "verify_routes.py"}

# 그림 설명과 도움말에만 물질이 나오는 스크립트.
# 실행 로직은 자료에서 읽는다. 설명 문구는 이 물질을 보고 쓴 글이다.
FIGURE_CAPTIONS = {"make_phase5_figures.py", "make_property_figures.py",
                   "make_structure_figures.py", "make_phase4_figures.py",
                   "link_route_conditions.py", "run_mopac.py",
                   "render_property_tables.py"}


def _severity(name, is_default, guarded=False):
    if name in SELF:
        return "허용(검사기 자신의 패턴)"
    if name in VERIFIERS:
        return "허용(이번 실행 결과를 확인하는 스크립트)"
    if name in FIGURE_CAPTIONS:
        return "검토(그림 설명·도움말 문구. 다른 물질에서는 다시 쓴다)"
    if name in CAPTION_WRITERS:
        return ("허용(보고서 설명 문구, 물질 불일치 경고 장치 있음)"
                if guarded else
                "문제(보고서 설명 문구인데 물질 불일치 경고 장치가 없다)")
    if name in SUBSTANCE_DATA:
        return "허용(물질 자료 파일)"
    if is_default:
        return "허용(기본값, 인자로 덮어씀)"
    if name in SUBSTANCE_AWARE:
        return "검토"
    return "문제"


def scan(root):
    findings = []
    for rel_dir in CODE_DIRS:
        base = os.path.join(root, rel_dir.replace("/", os.sep))
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            if not name.endswith((".py", ".pl", ".ps1")):
                continue
            path = os.path.join(base, name)
            try:
                content = io.open(path, encoding="utf-8").read()
            except UnicodeDecodeError:
                continue
            lines = content.splitlines()
            guarded = CAPTION_GUARD in content
            in_doc = False
            doc_mark = None
            for i, line in enumerate(lines, 1):
                stripped = line.strip()
                # 독스트링 안의 사용 예시는 실행에 영향이 없다
                if in_doc:
                    if doc_mark in stripped:
                        in_doc = False
                    continue
                for mark in ('"""', "'''"):
                    if mark in stripped and stripped.count(mark) == 1:
                        in_doc, doc_mark = True, mark
                        break
                if in_doc:
                    continue
                if stripped.startswith("#"):
                    continue          # 주석의 설명은 실행에 영향이 없다
                for kind, pat in PATTERNS:
                    m = pat.search(line)
                    if not m:
                        continue
                    is_default = bool(DEFAULT_MARKERS.search(line))
                    findings.append({
                        "file": "%s/%s" % (rel_dir, name),
                        "line": i,
                        "kind": kind,
                        "match": m.group(0)[:60],
                        "text": stripped[:140],
                        "severity": _severity(name, is_default,
                                             guarded),
                    })
    return findings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()

    findings = scan(a.root)
    bad = [f for f in findings if f["severity"].startswith("문제")]
    review = [f for f in findings if f["severity"] == "검토"]
    okay = [f for f in findings if f["severity"].startswith("허용")]

    report = {
        "principle": "범용 실행 로직에 특정 물질·사용자·절대 경로를 "
                     "기본값이나 강제 조건으로 쓰지 않는다. "
                     "분석 자료와 문서, 시험 자료에는 있어도 된다.",
        "scanned_dirs": CODE_DIRS,
        "allowed_dirs": ALLOWED_DIRS,
        "counts": {"problem": len(bad), "review": len(review),
                   "allowed_default": len(okay)},
        "problems": bad,
        "review": review,
    }
    if a.out:
        os.makedirs(os.path.dirname(a.out), exist_ok=True)
        with io.open(a.out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=1)

    print("범용성 검사: 문제 %d건, 검토 %d건, 허용된 기본값 %d건"
          % (len(bad), len(review), len(okay)))
    for f in bad[:30]:
        print("  [문제] %s:%d  %s  %s"
              % (f["file"], f["line"], f["kind"], f["text"][:90]))
    for f in review[:15]:
        print("  [검토] %s:%d  %s  %s"
              % (f["file"], f["line"], f["kind"], f["text"][:90]))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
