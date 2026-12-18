# -*- coding: utf-8 -*-
"""Solar Pro4 가 보고서 본문을 쓸 때 받을 지시문을 만든다.

이 스크립트는 **본문을 쓰지 않는다.** 지시문과 근거 묶음만 만든다.
본문은 Solar Pro4 가 쓴다.

지시문은 통합 패키지에서 뽑는다. 손으로 적지 않는다. 그래야 결과가
바뀌면 지시문도 따라 바뀐다.

사용:
  python build_report_prompt.py --root <저장소> [--results-dir results/<물질>]
"""
import argparse
import io
import json
import os

DEFAULT_RESULTS_REL = "results/vortioxetine_full"


def load(path, default=None):
    if not os.path.isfile(path):
        return default
    with io.open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _target_record(root, rel):
    """대상 물질의 식별 정보를 입력 기록에서 읽는다.

    통합 요약에는 이름이 없다. 분석을 시작할 때 적은 입력 기록을 본다.
    `<결과 폴더>` 와 그 원시 폴더, 그리고 Phase 1 폴더를 차례로 본다.
    """
    base = rel.split("/")[0] if "/" in rel else "results"
    stem = rel.split("/")[-1].replace("_full", "")
    candidates = [
        os.path.join(root, *rel.split("/"), "input.json"),
        os.path.join(root, base, stem, "input.json"),
        os.path.join(root, *rel.split("/"), "summary.json"),
        os.path.join(root, base, stem, "summary.json"),
    ]
    for path in candidates:
        d = load(path)
        if not isinstance(d, dict):
            continue
        rec = d.get("target") if isinstance(d.get("target"), dict) else d
        if rec.get("name") or rec.get("name_ko") or rec.get("smiles"):
            return _enrich_from_validation(rec, root, rel)
    return {}


def _enrich_from_validation(rec, root, rel):
    """input.json 에 식별 정보가 없으면 validation.json 에서 채운다.

    Phase 1 에서 만든 input.json 에는 이름과 SMILES 만 있다. 그때의
    validate_input.py 가 그렇게 적었기 때문이다. 원본은 고치지 않는다.
    대신 같은 폴더의 validation.json 에서 읽는다. 둘 다 그때의 기록이라
    값이 어긋나지 않는다.
    """
    if rec.get("formula") and rec.get("molecular_weight"):
        return rec
    base = rel.split("/")[0] if "/" in rel else "results"
    stem = rel.split("/")[-1].replace("_full", "")
    for path in (os.path.join(root, base, stem, "validation.json"),
                 os.path.join(root, *rel.split("/"), "validation.json")):
        v = load(path)
        if not isinstance(v, dict):
            continue
        st = v.get("structure") or {}
        if not st:
            continue
        out = dict(rec)
        out.setdefault("canonical_smiles", st.get("canonical_smiles"))
        out.setdefault("formula", st.get("molecular_formula"))
        if st.get("molecular_weight") is not None:
            out.setdefault("molecular_weight",
                           round(st["molecular_weight"], 2))
        out.setdefault("inchikey", st.get("inchikey"))
        sf = v.get("salt_form") or {}
        if sf.get("form"):
            out.setdefault("salt_form", sf["form"])
        out["identity_source"] = os.path.relpath(path, root).replace("\\", "/")
        return out
    return rec


def build(root, rel):
    V = os.path.join(root, *rel.split("/"))
    I = os.path.join(V, "integrated_analysis")

    outline = load(os.path.join(I, "report_outline.json"), {})
    context = load(os.path.join(I, "integrated_summary.json"), {})
    evidence = load(os.path.join(I, "report_evidence.json"), {})
    figures = load(os.path.join(I, "figure_manifest.json"), {})
    tables = load(os.path.join(I, "table_manifest.json"), {})
    limits = load(os.path.join(I, "limitations_summary.json"), {})
    models = load(os.path.join(I, "model_execution_manifest.json"), {})

    target = _target_record(root, rel)
    name = (target.get("name_ko") or target.get("name") or "대상 물질")

    ev_items = evidence.get("evidence") if isinstance(evidence, dict) \
        else evidence
    ev_items = ev_items or []
    fig_items = figures.get("figures", []) if isinstance(figures, dict) else []
    tbl_items = tables.get("tables", []) if isinstance(tables, dict) else []
    lim_items = []
    if isinstance(limits, dict):
        lim_items = limits.get("items") or limits.get("limitations") or []
    elif isinstance(limits, list):
        lim_items = limits
    model_items = models.get("models", []) if isinstance(models, dict) else []

    L = []
    w = L.append

    w("# 보고서 작성 지시")
    w("")
    w("당신은 이 보고서의 **본문을 쓰는 사람**이다. 아래 자료는 이미 수행한")
    w("분석의 결과다. 새로 분석하거나 값을 만들어 내지 않는다.")
    w("")
    w("## 1. 대상")
    w("")
    w("- 물질: **%s**" % name)
    for k, label in (("smiles", "SMILES"), ("formula", "분자식"),
                     ("molecular_weight", "분자량"),
                     ("inchikey", "InChIKey"), ("salt_form", "염 형태")):
        if target.get(k):
            w("- %s: `%s`" % (label, target[k]))
    w("")

    w("## 2. 분량과 언어")
    w("")
    w("- 한국어로 쓴다.")
    w("- **%s쪽을 넘기지 않는다.** 계획된 분량은 %s쪽이다."
      % (outline.get("target_pages", 20), outline.get("planned_pages", "—")))
    w("- 목표 범위는 **17~19쪽**이다. 뒤에 하네스 비교 결과를 넣을 "
      "자리를 남겨 둔다.")
    w("- 글자 크기나 여백을 줄여 분량을 맞추지 않는다. 내용을 줄인다.")
    w("- 쪽수는 변환한 뒤에 센다. 분량이 넘치면 중복 설명부터 줄인다.")
    w("")

    w("## 3. 구성")
    w("")
    w("| 순서 | 절 | 쪽 | 그림·표 |")
    w("|---:|---|---:|---|")
    for s in outline.get("sections", []):
        ft = ", ".join(s.get("figures_tables") or []) or "—"
        w("| %s | %s | %s | %s |"
          % (s.get("order"), s.get("section"), s.get("page_budget"), ft))
    w("")
    w("절마다 지켜야 할 것:")
    w("")
    for s in outline.get("sections", []):
        notes = s.get("writing_notes") or []
        if notes:
            w("**%s. %s**" % (s.get("order"), s.get("section")))
            for n in notes:
                w("- %s" % n)
            w("")

    w("## 4. 쓸 수 있는 수치")
    w("")
    w("아래 %d개 항목만 본문의 수치로 쓴다. **여기 없는 숫자를 쓰지 않는다.**"
      % len(ev_items))
    w("각 항목의 해석 한계를 함께 지킨다.")
    w("")
    for e in ev_items:
        val = e.get("value")
        unit = (" " + e["unit"]) if e.get("unit") else ""
        w("### %s — %s" % (e.get("evidence_id"), e.get("claim")))
        w("")
        w("- 값: **%s%s**" % (val, unit))
        w("- 출처: `%s` → `%s`"
          % (e.get("source_file"), e.get("source_locator")))
        if e.get("correct_reading"):
            w("- 이렇게 읽는다: %s" % e["correct_reading"])
        if e.get("incorrect_reading"):
            w("- 이렇게 읽지 않는다: %s" % e["incorrect_reading"])
        for lim in (e.get("interpretation_limits") or []):
            w("- 한계: %s" % lim)
        w("")

    w("## 5. 그림")
    w("")
    w("본문에 그림을 넣을 때는 아래 문법을 그대로 쓴다. `width` 는 cm 다.")
    w("")
    w("```")
    w("![그림 N. 설명](<파일 경로>){width=14}")
    w("```")
    w("")
    w("경로는 보고서 파일이 있는 폴더를 기준으로 읽는다. 아래 경로는 "
      "저장소 최상위 기준이므로, 보고서를 `report/` 에 쓸 때는 앞에 "
      "`../` 를 붙인다.")
    w("")
    for f in fig_items:
        w("### %s — %s" % (f.get("figure_id"), f.get("title")))
        w("")
        w("- 파일: `%s`" % f.get("image_path"))
        w("- 만든 도구: %s" % f.get("actual_tool"))
        if f.get("caption_guidance"):
            w("- 설명에 꼭 넣을 것: %s" % f["caption_guidance"])
        for lim in (f.get("interpretation_limits") or []):
            w("- 해석 한계: %s" % lim)
        w("")
    if figures.get("caption_warning"):
        w("> **주의**: %s" % figures["caption_warning"])
        w("")
    w("## 6. 표")
    w("")
    w("표는 아래 파일의 내용을 Markdown 표로 옮겨 쓴다. 값을 바꾸지 않는다.")
    w("")
    for t in tbl_items:
        w("- **%s** %s" % (t.get("table_id"), t.get("title")))
        w("  - 파일: `%s`" % (t.get("file") or t.get("path")))
        if t.get("caption_guidance"):
            w("  - %s" % t["caption_guidance"])
    w("")

    w("## 7. 모델 실행 상태")
    w("")
    w("본문에 적을 때 **실행 성공과 유효 결과를 구분한다.**")
    w("")
    w("| 모델 | 실행 | 유효 결과 | 실험 검증 |")
    w("|---|:---:|:---:|:---:|")
    for m in model_items:
        f = lambda v: "○" if v is True else ("×" if v is False else "—")
        w("| %s | %s | %s | %s |"
          % (m.get("model"), f(m.get("execution_success")),
             f(m.get("valid_results_obtained")),
             f(m.get("experimentally_verified"))))
    w("")
    w("실험 검증이 전부 비어 있는 것은 정상이다. 이 과제는 실험을 하지 않았다.")
    w("")

    w("## 8. 반드시 적을 한계")
    w("")
    for l in lim_items:
        if not isinstance(l, dict):
            w("- %s" % l)
            continue
        w("- **%s** (%s) %s" % (l.get("id", ""), l.get("topic", ""),
                                l.get("statement", "")))
        if l.get("do_not_write"):
            w("  - 이렇게 쓰지 않는다: %s" % l["do_not_write"])
    w("")

    # 핵심 반응 식별자는 통합 결과에서 가져온다. 물질마다 다르다.
    _res = load(os.path.join(I, "integrated_results.json"), {})
    key_reactions = ((_res.get("key_reaction_selection") or {})
                     .get("reactions") or [])
    if not key_reactions:
        key_reactions = [k.get("reaction_id") for k in
                         (_res.get("key_reaction_comparison") or [])
                         if k.get("reaction_id")]

    w("## 8-2. 합성 경로를 읽기 쉽게 쓰는 법")
    w("")
    w("교수님 평가에서 합성 정보의 다양성과 분자 구조 이미지의 배점이 "
      "가장 크다. 대표 경로와 핵심 비교 반응은 다음을 갖춘다.")
    w("")
    w("- 반응물과 생성물의 구조 (그림으로. SMILES 문자열만 길게 "
      "늘어놓지 않는다)")
    w("- 중간체가 있으면 중간체 구조")
    w("- 형성되는 결합이 무엇인지")
    _ex = (key_reactions or [None])[0]
    w("- 반응 식별자 (%s)"
      % ("%s 처럼" % _ex if _ex else "표에 적힌 반응 ID"))
    w("- 확보한 조건 정보")
    w("- 수율의 **출처와 상태**")
    w("")
    w("조건과 수율을 반응 옆에 적을 때는 출처를 반드시 구분해 표시한다.")
    w("")
    w("| 표시 | 뜻 |")
    w("|---|---|")
    w("| AI 예측 조건 | 모델이 제안한 조건. 실험 조건이 아니다 |")
    w("| 문헌 보고 조건 | 논문·특허에 적힌 조건 |")
    w("| 모델 원시 출력 | 수율 모델이 뱉은 값. 채택하지 않았다 |")
    w("| 문헌 실험 수율 | 논문·특허가 보고한 실험 수율 |")
    w("| 채택 AI 수율: 없음 | 적용 범위를 통과한 값이 0건이다 |")
    w("")
    w("이 구분이 본문에서 한눈에 보여야 한다.")
    w("")
    w("## 9. 하지 말 것")
    w("")
    for rule in (outline.get("global_writing_rules") or []):
        w("- %s" % rule)
    w("- 근거 없이 '최적', '성공', '정확도 100%' 로 쓰지 않는다.")
    w("- AI 예측 수율과 문헌 실험 수율을 한 칸에 섞지 않는다.")
    w("- 모델 점수를 합성 성공 확률이나 수율로 바꾸어 쓰지 않는다.")
    w("- 위 4절에 없는 수치를 쓰지 않는다.")
    w("- 개발 과정과 오류 수정 기록을 본문에 늘어놓지 않는다.")
    w("- 잘 된 것만 쓰지 않는다. 안 된 것도 함께 쓴다.")
    w("")

    w("## 10. 끝낸 뒤")
    w("")
    w("본문을 Markdown 으로 쓴다. 그러면 아래로 변환하고 검사한다.")
    w("")
    w("```")
    w("python scripts/md_to_docx.py <보고서.md> <보고서.docx>")
    w("python scripts/check_pages.py --docx <보고서.docx> --limit %s"
      % outline.get("target_pages", 20))
    w("python scripts/check_numbers.py --report <보고서.md> --dir %s" % rel)
    w("```")

    return "\n".join(L) + "\n", {
        "evidence_items": len(ev_items),
        "figures": len(fig_items),
        "tables": len(tbl_items),
        "limitations": len(lim_items),
        "models": len(model_items),
        "sections": len(outline.get("sections", [])),
        "target_pages": outline.get("target_pages"),
        "target_name": name,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_REL)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    text, stats = build(a.root, a.results_dir.replace("\\", "/").rstrip("/"))
    out = a.out or os.path.join(a.root, *a.results_dir.split("/"),
                                "integrated_analysis",
                                "solar_pro4_report_prompt.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    io.open(out, "w", encoding="utf-8").write(text)

    meta = os.path.join(os.path.dirname(out), "report_generation_readiness.json")
    ready = {
        "writer": "Solar Pro4",
        "written_by_coding_agent": False,
        "note": "이 파일은 지시문과 근거 묶음이다. 본문이 아니다.",
        "prompt_file": os.path.relpath(out, a.root).replace("\\", "/"),
        "prompt_chars": len(text),
        "prompt_lines": text.count("\n"),
        "contents": stats,
        "ready": all([stats["evidence_items"], stats["figures"],
                      stats["sections"]]),
        "verification_commands": [
            "python scripts/md_to_docx.py <보고서.md> <보고서.docx>",
            "python scripts/check_pages.py --docx <보고서.docx> --limit %s"
            % stats["target_pages"],
            "python scripts/check_numbers.py --report <보고서.md> --dir %s"
            % a.results_dir,
        ],
    }
    with io.open(meta, "w", encoding="utf-8") as fh:
        json.dump(ready, fh, ensure_ascii=False, indent=1)

    print("보고서 지시문: %s" % os.path.relpath(out, a.root))
    print("  %d줄, %d자" % (ready["prompt_lines"], ready["prompt_chars"]))
    print("  근거 %d건, 그림 %d개, 표 %d개, 절 %d개, 한계 %d건"
          % (stats["evidence_items"], stats["figures"], stats["tables"],
             stats["sections"], stats["limitations"]))
    print("  대상: %s / 상한 %s쪽" % (stats["target_name"],
                                   stats["target_pages"]))
    print("  본문은 Solar Pro4 가 쓴다. 이 스크립트는 본문을 쓰지 않는다.")
    return 0 if ready["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
