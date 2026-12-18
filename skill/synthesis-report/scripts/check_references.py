# -*- coding: utf-8 -*-
"""SKILL.md 와 references 가 가리키는 파일이 실제로 있는지 본다.

가리키는 파일이 없으면 Skill 을 받은 사람이 그 자리에서 막힌다.
`<물질>`, `<이름>` 같은 자리표시자는 건너뛴다.

사용: python check_references.py --root <저장소> [--out <json>]
"""
import argparse
import io
import json
import os
import re

SKILL_DIR = "skill/synthesis-report"
PLACEHOLDER = re.compile(r"<[^>]+>|\{[^}]+\}")

# 문서에서 경로를 뽑는 자리
PATTERNS = [
    re.compile(r"`([A-Za-z0-9_./-]+\.(?:py|pl|md|json|csv|yaml|yml|txt))`"),
    re.compile(r"\]\(([A-Za-z0-9_./-]+\.(?:py|pl|md|json|csv|yaml|yml|txt))\)"),
    re.compile(r"^\s*python\s+([A-Za-z0-9_./-]+\.py)", re.M),
]

# 결과 폴더 안의 산출물은 분석을 돌려야 생긴다. 없어도 잘못이 아니다.
PRODUCED = re.compile(r"^results/|/results/|^report/|^runs/")

# 분석이 만드는 파일의 이름. 문서는 폴더 없이 이름만 적기도 한다.
# 이 이름들은 결과 폴더 안에 생기므로 지금 없다고 잘못이 아니다.
PRODUCED_NAMES = {
    "input.json", "summary.json", "names.json", "step_notes.md",
    "report_outline.json", "report_evidence.json", "figure_manifest.json",
    "table_manifest.json", "limitations_summary.json",
    "integrated_summary.json", "integrated_results.json",
    "integrated_evidence.json", "model_execution_manifest.json",
    "solar_pro4_report_prompt.md", "report_generation_readiness.json",
    "unresolved_items.json", "handoff_manifest.json",
    "literature_evidence.json", "source_verification.json",
    "unique_routes.json", "representative_route_decision.json",
    "model_manifest.json", "manifest.json", "strategies.json",
    "property_registry.json", "molecule_registry.json",
    "reaction_registry.csv", "visualization_manifest.json",
    # 모델이 받아 오는 파일. 체크포인트 폴더에 있다.
    "tokenizer.json", "config.json",
}


def resolve(root, ref):
    """문서가 적은 경로를 실제 파일 위치로 바꿔 본다.

    문서는 Skill 폴더를 기준으로 적기도 하고 저장소를 기준으로 적기도 한다.
    둘 다 본다.
    """
    cands = [
        os.path.join(root, SKILL_DIR, ref),
        os.path.join(root, ref),
        os.path.join(root, SKILL_DIR, "scripts", os.path.basename(ref)),
        os.path.join(root, SKILL_DIR, "references", os.path.basename(ref)),
        os.path.join(root, "environments", os.path.basename(ref)),
        os.path.join(root, "scripts", os.path.basename(ref)),
        os.path.join(root, "config", os.path.basename(ref)),
    ]
    for c in cands:
        if os.path.exists(c):
            return os.path.relpath(c, root).replace("\\", "/")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()

    docs = [os.path.join(SKILL_DIR, "SKILL.md")]
    ref_dir = os.path.join(a.root, SKILL_DIR, "references")
    if os.path.isdir(ref_dir):
        docs += [SKILL_DIR + "/references/" + f
                 for f in sorted(os.listdir(ref_dir)) if f.endswith(".md")]

    found, missing, produced = [], [], []
    seen = set()
    for doc in docs:
        path = os.path.join(a.root, *doc.split("/"))
        if not os.path.isfile(path):
            missing.append({"doc": doc, "ref": doc,
                            "why": "문서 자체가 없다"})
            continue
        text = io.open(path, encoding="utf-8").read()
        refs = set()
        for pat in PATTERNS:
            refs |= set(pat.findall(text))
        for ref in sorted(refs):
            if PLACEHOLDER.search(ref):
                continue
            key = (doc, ref)
            if key in seen:
                continue
            seen.add(key)
            hit = resolve(a.root, ref)
            if hit:
                found.append({"doc": doc, "ref": ref, "at": hit})
            elif PRODUCED.search(ref) or os.path.basename(ref) in PRODUCED_NAMES:
                produced.append({"doc": doc, "ref": ref,
                                 "why": "분석을 돌리면 생기는 산출물이다"})
            else:
                missing.append({"doc": doc, "ref": ref,
                                "why": "파일을 찾지 못했다"})

    # references 가 SKILL.md 에서 실제로 불리는지도 본다
    skill_text = io.open(os.path.join(a.root, SKILL_DIR, "SKILL.md"),
                         encoding="utf-8").read()
    orphan = []
    if os.path.isdir(ref_dir):
        for f in sorted(os.listdir(ref_dir)):
            if f.endswith(".md") and f not in skill_text:
                orphan.append(f)

    report = {
        "documents_checked": len(docs),
        "references_found": len(found),
        "references_missing": len(missing),
        "produced_by_analysis": len(produced),
        "orphan_references": orphan,
        "missing": missing,
        "note": "결과 폴더 안의 파일은 분석을 돌려야 생긴다. "
                "없다고 잘못이 아니다.",
    }
    if a.out:
        os.makedirs(os.path.dirname(a.out), exist_ok=True)
        with io.open(a.out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=1)

    print("참고 자료 점검: 문서 %d개" % len(docs))
    print("  실제로 있는 참조 : %d" % len(found))
    print("  분석이 만드는 것 : %d" % len(produced))
    print("  찾지 못한 참조   : %d" % len(missing))
    for m in missing:
        print("    [없음] %s → %s  (%s)" % (m["doc"], m["ref"], m["why"]))
    if orphan:
        print("  SKILL.md 가 부르지 않는 참고 문서: %s" % ", ".join(orphan))
    return 1 if missing or orphan else 0


if __name__ == "__main__":
    raise SystemExit(main())
