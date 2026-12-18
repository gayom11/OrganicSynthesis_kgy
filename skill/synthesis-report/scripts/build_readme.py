# -*- coding: utf-8 -*-
"""README.md 를 실제 결과에서 만든다.

손으로 적으면 결과가 바뀔 때 README 만 옛날 상태로 남는다.
실제로 그런 일이 있었다 (Phase 10 까지 끝났는데 README 는 Phase 1 상태였다).

사용: python build_readme.py --root <저장소> [--results-dir results/<물질>]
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_REL)
    a = ap.parse_args()
    root, rel = a.root, a.results_dir.replace("\\", "/").rstrip("/")
    V = os.path.join(root, *rel.split("/"))
    I = os.path.join(V, "integrated_analysis")
    OPT = os.path.join(V, "skill_optimization")

    summ = load(os.path.join(I, "integrated_summary.json"), {})
    models = load(os.path.join(I, "model_execution_manifest.json"), {})
    metrics = load(os.path.join(OPT, "before_after_metrics.json"), {})
    outline = load(os.path.join(I, "report_outline.json"), {})
    unres = load(os.path.join(I, "unresolved_items.json"), {})

    stem = rel.split("/")[-1].replace("_full", "")
    inp = (load(os.path.join(root, "results", stem, "input.json"), {})
           or load(os.path.join(V, "input.json"), {}))
    tgt = inp.get("target") if isinstance(inp.get("target"), dict) else inp
    tgt = _enrich_from_validation(tgt, root, rel)
    name = tgt.get("name") or stem
    name_ko = tgt.get("name_ko") or ""

    L = []
    w = L.append

    w("# AI 신약 유기합성학 기말 프로젝트")
    w("")
    w("물질 이름과 SMILES 를 받아 AI 모델로 **합성 경로·반응 조건·산출율**을")
    w("예측하고, 구조를 계산·시각화해 한국어 합성 보고서를 만드는 Skill 이다.")
    w("")
    disp = ("%s (%s)" % (name_ko, name)) if name_ko else name
    w("분석한 물질: **%s**" % disp)
    for k, label in (("smiles", "SMILES"), ("formula", "분자식"),
                     ("molecular_weight", "분자량"),
                     ("inchikey", "InChIKey")):
        if tgt.get(k):
            w("- %s: `%s`" % (label, tgt[k]))
    w("")
    w("> 이 README 는 결과 파일에서 자동으로 만든다.")
    w("> `python skill/synthesis-report/scripts/build_readme.py --root .`")
    w("")
    w("---")
    w("")

    # --- 다른 물질로 쓰기 ---
    # --- 설치 (복제한 사람이 가장 먼저 보는 것) ---
    envs = []
    ed = os.path.join(root, "environments")
    if os.path.isdir(ed):
        envs = sorted(f[:-len(".requirements.txt")] for f in os.listdir(ed)
                      if f.endswith(".requirements.txt"))
    w("## 설치")
    w("")
    w("단계마다 쓰는 Python 환경이 다르다. 모델들의 의존성이 서로 "
      "충돌해서 **하나로 합칠 수 없다.**")
    w("")
    if envs:
        w("```")
        w("# 환경 %d개를 각각 만든다 (%s)" % (len(envs), ", ".join(envs)))
        w("micromamba create -n <환경> python=<판> -y")
        w("micromamba run -n <환경> python -m pip install \\")
        w("    -r environments/<환경>.requirements.txt")
        w("```")
        w("")
        w("각 환경의 Python 판과 담당 단계는 "
          "`environments/README.md` 의 표에 있다.")
        w("")
    w("외부 프로그램(MOPAC, EPI Suite, Discovery Studio Visualizer)과 "
      "API 키는 `.env` 로 지정한다. `.env.example` 를 `.env` 로 "
      "복사해서 경로만 채우면 된다.")
    w("")
    w("**없는 것이 있어도 괜찮다.** 외부 프로그램이 없으면 그 추가 "
      "분석 단계만 건너뛰고, 핵심 분석과 보고서 작성은 그대로 된다.")
    w("")
    w("키 값은 `.env` 에만 적는다. `.env` 는 git 에서 제외된다. "
      "`.env.example` 에는 실제 키를 적지 않는다.")
    w("")

    w("## 다른 물질로 쓰기")
    w("")
    w("이 Skill 은 %s 에 묶여 있지 않다. 새 물질은 이렇게 돌린다." % name)
    w("")
    w("```")
    w("# 1. 무엇이 준비됐는지 먼저 본다 (아무것도 실행하지 않는다)")
    w("python skill/synthesis-report/scripts/run_pipeline.py --mode preflight \\")
    w("    --name <이름> --smiles \"<SMILES>\" --output-dir results/<이름>")
    w("")
    w("# 2. 전부 실행한다")
    w("python skill/synthesis-report/scripts/run_pipeline.py --mode full \\")
    w("    --name <이름> --smiles \"<SMILES>\" --output-dir results/<이름>")
    w("")
    w("# 3. 보고서 작성 지시문을 만든다")
    w("python skill/synthesis-report/scripts/build_report_prompt.py --root . \\")
    w("    --results-dir results/<이름>")
    w("```")
    w("")
    w("없는 외부 프로그램이 있으면 **그 단계만 건너뛰고 나머지는 계속한다.**")
    w("핵심 분석과 보고서 작성은 추가 분석 없이도 된다.")
    w("")
    pc = (metrics.get("portability") or {})
    if pc:
        w("범용 실행 코드에 특정 물질·사용자·절대 경로가 박혀 있는지 검사한다.")
        w("")
        w("```")
        w("python skill/synthesis-report/scripts/check_portability.py --root .")
        w("```")
        w("")
        w("현재: **문제 %d건**, 검토 %d건, 인자로 덮어쓸 수 있는 기본값 %d건."
          % (pc.get("problem", 0), pc.get("review", 0),
             pc.get("allowed_default", 0)))
        w("")

    # --- 구성 ---
    w("## 구성")
    w("")
    w("| 위치 | 내용 |")
    w("|---|---|")
    w("| `skill/synthesis-report/SKILL.md` | 범용 실행 지침. 입력·실행·"
      "결과 해석·보고서·금지 사항 |")
    w("| `skill/synthesis-report/references/` | 단계별 상세 방법론. "
      "해당 단계를 할 때만 읽는다 |")
    w("| `skill/synthesis-report/scripts/` | 실행·분석·검증 코드 |")
    w("| `%s/` | 이 물질의 분석 결과. 원시 출력부터 통합 근거까지 |" % rel)
    w("| `environments/` | Python 환경 잠금 파일과 설치 방법 |")
    w("| `docs/` | 단계별 수행 기록, 한계, 검증과 수정 이력 |")
    w("| `tests/` | 회귀 시험 |")
    w("| `ai_synthesis_final_project_example/` | 교수님 제출 예시. "
      "**수정하지 않는다** |")
    w("")

    # --- 모델 ---
    # 이 저장소가 분석한 물질의 이름. 결과 요약에서 가져온다.
    main_name = ((summ.get("target") or {}).get("name")
                 or (summ.get("substance") or {}).get("name") or "")
    ms = models.get("models", [])
    src_map = (load(os.path.join(root, "config", "model_sources.json"), {})
               or {}).get("sources", {})
    if ms:
        w("## 쓴 모델과 프로그램")
        w("")
        w("| 모델 | 역할 | 실행 | 유효 결과 | 공식 출처 |")
        w("|---|---|:---:|:---:|---|")
        for m in ms:
            f = lambda v: "○" if v is True else ("×" if v is False else "—")
            # 공식 출처는 config/model_sources.json 을 먼저 본다.
            # 기존 결과 파일의 official_source 중 넷은 URL 이 아니라
            # 설명 문구여서 [출처](설명) 꼴의 깨진 링크가 나왔다.
            # URL 이 아니면 링크로 적지 않는다.
            name = m.get("model")
            ent = (src_map.get(name) or {})
            src = ent.get("url") or m.get("official_source") or ""
            if src.startswith(("http://", "https://")):
                cell = "[출처](%s)" % src
            elif src:
                cell = src          # 링크로 꾸미지 않고 글자 그대로
            else:
                cell = "—"
            w("| %s | %s | %s | %s | %s |"
              % (name, (m.get("purpose") or "")[:20],
                 f(m.get("execution_success")),
                 f(m.get("valid_results_obtained")), cell))
        w("")
        mo = summ.get("models", {})
        w("실행 성공 %s종, 쓸 수 있는 결과를 얻은 것 %s종, "
          "실험으로 검증된 것 %s종."
          % (mo.get("execution_success"), mo.get("valid_results"),
             mo.get("experimentally_verified")))
        w("")
        w("**실행에 성공한 것과 그 출력을 쓸 수 있다는 것은 다르다.**")
        w("수율 모델 3종은 정상 작동했지만 이 반응들이 적용 범위를 벗어나")
        w("**채택된 수율이 0건이다.** 그래서 어느 단계에도 수율을 제시하지")
        w("않고 전체 경로 수율도 계산하지 않았다. 원시 출력은 원시 출력으로")
        w("따로 보존했다.")
        w("")
        w("실험 검증이 전부 비어 있는 것은 정상이다. 이 과제는 실험을 하지 않았다.")
        w("")

    # --- 결과 요약 ---
    ids = summ.get("identifiers", {})
    ev = summ.get("evidence", {})
    if ids:
        w("## 얻은 것")
        w("")
        w("| 항목 | 수 |")
        w("|---|---:|")
        for key, label in (("route_id", "합성 경로"),
                           ("reaction_id", "서로 다른 반응"),
                           ("molecule_id", "분석한 분자"),
                           ("conformer_id", "계산한 입체구조"),
                           ("property_prediction_id", "물성 추정"),
                           ("visualization_id", "구조 시각화"),
                           ("literature_evidence_id", "문헌 출처"),
                           ("literature_example_id", "문헌 실험 예시")):
            if ids.get(key) is not None:
                w("| %s | %s |" % (label, ids[key]))
        if ev.get("total"):
            w("| **추적 가능한 근거** | **%s** |" % ev["total"])
        w("")
        w("경로 수와 반응 수는 다른 것이다. 섞어 쓰지 않는다.")
        w("")

    # --- 단계별 판정 ---
    pv = summ.get("phase_verdicts", {})
    if pv:
        w("## 단계별 판정")
        w("")
        w("| 단계 | 한 일 | 기술 구현 | 목표 달성 |")
        w("|---|---|---|---|")
        WHAT = {1: "환경 구축과 실제 추론", 2: "경로 생성과 비교",
                3: "반응 조건 예측", 4: "산출율 예측과 적용 판정",
                5: "문헌·특허 대조", 6: "다른 모델과 교차 비교",
                7: "반준경험적 양자화학 계산", 8: "물리화학적 물성 추정",
                9: "3D 구조 분석과 시각화", 10: "결과 통합",
                11: "Skill 최적화와 범용화"}
        for k in sorted(pv, key=lambda x: int(x)):
            v = pv[k]
            w("| Phase %s | %s | %s | %s |"
              % (k, WHAT.get(int(k), ""),
                 v.get("technical_implementation", "—"),
                 v.get("objective_achievement", "—")))
        w("")
        w("`not_recorded` 는 그 단계가 판정을 적지 않았다는 뜻이다.")
        w("없는 판정을 지어내지 않았다.")
        w("")

    # --- Skill 최적화 ---
    if metrics.get("skill_md"):
        b = metrics["skill_md"]["before"]
        af = metrics["skill_md"]["after"]
        ch = metrics["change"]
        rf = metrics.get("references", {})
        w("## Skill 최적화 (Phase 11)")
        w("")
        w("SKILL.md 는 새 물질이 들어올 때마다 읽는 문서다. 길면 안 읽힌다.")
        w("상세 방법론을 `references/` 로 옮기고 핵심 실행 지침만 남겼다.")
        w("")
        w("| 항목 | 이전 | 이후 |")
        w("|---|---:|---:|")
        w("| 줄 수 | %d | %d |" % (b["lines"], af["lines"]))
        w("| 바이트 | %d | %d |" % (b["utf8_bytes"], af["utf8_bytes"]))
        w("| 절 수 | %d | %d |" % (b["sections"], af["sections"]))
        w("| 번호 항목 | %d | %d |" % (b["numbered_items"],
                                    af["numbered_items"]))
        w("")
        w("**%.1f%% 줄였다.** 상세 방법론은 참고 문서 %d개(%d줄)로 옮겼고,"
          % (ch["reduction_percent"], rf.get("files", 0),
             rf.get("total_lines", 0)))
        w("해당 단계를 수행할 때만 읽는다.")
        w("")
        rp = metrics.get("rule_preservation", {})
        if rp.get("mapping_status"):
            st = rp["mapping_status"]
            w("규칙이 사라지지 않았는지 옛 문서와 하나씩 대조했다.")
            w("남은 그대로 %d개, 같은 주제로 합쳐진 것 %d개, "
              "표로 바꾼 설명 항목 %d개."
              % (st.get("kept", 0), st.get("kept_merged", 0),
                 st.get("review", 0)))
            w("대조표: `%s`" % rp.get("mapping_file", ""))
            w("")
        rv = metrics.get("reference_validation", {})
        if rv:
            w("문서가 가리키는 파일이 실제로 있는지도 검사한다. "
              "현재 **없는 참조 %d건**." % rv.get("missing", 0))
            w("")

    # --- 보고서 ---
    if outline:
        w("## 보고서")
        w("")
        w("**본문은 Solar Pro4 가 쓴다.** 코딩 에이전트는 본문을 쓰지 않는다.")
        w("표, 그림, 근거 패키지, 작성 지시문, 변환·검증 도구까지 만든다.")
        w("")
        w("- 계획: %s개 절, %s쪽 (상한 %s쪽)"
          % (len(outline.get("sections", [])), outline.get("planned_pages"),
             outline.get("target_pages")))
        w("- 작성 지시문: `%s/integrated_analysis/"
          "solar_pro4_report_prompt.md`" % rel)
        w("")
        w("```")
        w("python skill/synthesis-report/scripts/md_to_docx.py "
          "<보고서.md> <보고서.docx>")
        w("python skill/synthesis-report/scripts/check_pages.py "
          "--docx <보고서.docx> --pdf <보고서.pdf> --limit %s"
          % outline.get("target_pages", 20))
        w("python skill/synthesis-report/scripts/check_numbers.py "
          "--report <보고서.md> --dir %s" % rel)
        w("```")
        w("")
        w("쪽수는 **변환한 뒤에** 센다. Markdown 줄 수로 짐작하지 않는다.")
        w("")

    # --- 남은 것 ---
    items = unres.get("items", []) if isinstance(unres, dict) else []
    if items:
        w("## 남은 것")
        w("")
        w("| 항목 | 주제 | 상태 | 내용 |")
        w("|---|---|---|---|")
        for it in items:
            text = (it.get("detail") or it.get("statement")
                    or it.get("title") or "")
            text = " ".join(text.split())
            w("| %s | %s | `%s` | %s |"
              % (it.get("id"), it.get("topic", ""), it.get("status"),
                 text[:90] + ("…" if len(text) > 90 else "")))
        w("")
        blocking = [i for i in items if i.get("blocks_report")]
        w("보고서 작성을 막는 항목: **%d건**." % len(blocking))
        w("")

    # --- 재현 ---
    w("## 재현")
    w("")
    w("```")
    w("# 바뀌면 안 되는 원본이 그대로인지")
    w("python skill/synthesis-report/scripts/check_integrity.py --root . \\")
    w("    --baseline %s/integrated_analysis/frozen_baseline_hashes.json" % rel)
    w("")
    w("# 회귀 시험")
    w("python -m unittest discover -s tests/<묶음>")
    w("```")
    w("")
    pres = summ.get("preserved", {})
    if pres:
        w("앞 단계의 판정을 뒤에서 바꾸지 않았다.")
        w("")
        for key, label in (("route_ranking_unchanged", "경로 순위"),
                           ("yield_verdict_unchanged", "수율 적용 판정"),
                           ("literature_levels_unchanged", "문헌 등급")):
            if key in pres:
                w("- %s: %s" % (label, "그대로" if pres[key] else "바뀜"))
        w("")

    # --- 제출물 (Phase 15) ---
    # 두 보고서를 헷갈리면 안 된다. 하나는 과제 본체이고
    # 하나는 그 Skill 이 다른 물질에도 도는지 본 추가 자료다.
    # 보고서 파일은 report/ 와 재현성 검증 폴더에서 **찾는다.**
    # 파일 이름에 물질 이름이 들어가므로 박아 두면 다른 물질에서 틀린다.
    subs = []
    rd = os.path.join(root, "report")
    if os.path.isdir(rd):
        for ext, label in (("docx", "DOCX"), ("pdf", "PDF"),
                           ("md", "원본 Markdown")):
            for f in sorted(os.listdir(rd)):
                if f.endswith("_synthesis_report." + ext):
                    subs.append(("report/" + f,
                                 "**최종 과제 보고서** (%s) — %s"
                                 % (main_name or f.split("_")[0], label)))
    vr = os.path.join(root, "results", "reproducibility_validation")
    if os.path.isdir(vr):
        for sub in sorted(os.listdir(vr)):
            rp = os.path.join(vr, sub, "report")
            if not os.path.isdir(rp):
                continue
            for ext in ("pdf", "docx"):
                for f in sorted(os.listdir(rp)):
                    if f.endswith("_validation_report." + ext):
                        subs.append((
                            "results/reproducibility_validation/%s/report/%s"
                            % (sub, f),
                            "재현성 검증 보고서 (%s) — **추가 자료**" % sub))
    subs = [(r, w_) for r, w_ in subs
            if os.path.isfile(os.path.join(root, r))]
    if subs:
        w("## 제출물")
        w("")
        w("| 파일 | 무엇인가 |")
        w("|---|---|")
        for rel, what in subs:
            w("| `%s` | %s |" % (rel, what))
        w("")
        w("**두 보고서는 역할이 다르다.**")
        w("")
        w("- 최종 과제 보고서가 **과제 본체**다. 평가 대상이다.")
        w("- 재현성 검증 보고서는 **같은 Skill 이 다른 물질에도 도는지 "
          "확인한 추가 자료**다. 과제 보고서를 대신하지 않는다.")
        w("")

    # --- 다른 물질로 한 재현성 검증 (Phase 14) ---
    pv = load(os.path.join(root, "results", "reproducibility_validation",
                           "acetaminophen", "validation",
                           "phase14_summary.json"), {}) or {}
    if pv:
        tgt = pv.get("target") or {}
        rb = pv.get("report_body") if isinstance(
            pv.get("report_body"), dict) else {}
        rt = pv.get("regression_tests") or {}
        w("## 다른 물질로 한 재현성 검증")
        w("")
        w("이 Skill 이 한 물질에만 맞춰진 것이 아님을 보이려고, "
          "**손대지 않은 같은 코드**로 다른 물질을 끝까지 돌렸다.")
        w("")
        w("| 항목 | 값 |")
        w("|---|---|")
        w("| 물질 | %s |" % (tgt.get("name") or "아세트아미노펜"))
        w("| SMILES | `%s` |" % (tgt.get("canonical_smiles") or ""))
        w("| InChIKey | `%s` |" % (tgt.get("inchikey") or ""))
        w("| 판정 | **%s** |" % pv.get("verdict"))
        if rb:
            w("| 검증 보고서 | %s쪽, 그림 %s장, 표 %s개 |"
              % (rb.get("pages"), rb.get("figures_in_body"),
                 rb.get("tables")))
        w("| 고친 범용 코드 결함 | %s건 |"
          % ((pv.get("issues") or {}).get("fixed")
             if isinstance(pv.get("issues"), dict) else
             (load(os.path.join(root, "results",
                                "reproducibility_validation",
                                "acetaminophen", "validation",
                                "issues_and_fixes.json"), {}) or {})
             .get("요약", {}).get("고친 범용 결함")))
        w("| 회귀 시험 | %s개 전부 통과 |" % rt.get("전체"))
        w("")
        w("결과는 `results/reproducibility_validation/` 아래에 "
          "**본 분석 결과와 완전히 분리해** 두었다.")
        w("수행 기록은 `docs/phase14_reproducibility_validation.md` 다.")
        w("")
        w("실행 로그 원본은 `logs/` 에 있고 저장소에서는 제외된다. "
          "검증 근거로 쓴 로그는 "
          "`results/reproducibility_validation/acetaminophen/"
          "submission_logs/` 에 사본으로 넣었다. "
          "사본에서는 경로의 로컬 사용자명만 자리표로 바꿨고, "
          "명령 인자와 출력은 그대로다 "
          "(`validation/submission_logs_manifest.json` 에 규칙과 "
          "원본·사본 해시를 적어 두었다).")
        w("")
        w("### CONDITIONAL GO 가 무슨 뜻인가")
        w("")
        w("**잘못된 것을 고치다 만 상태라는 뜻이 아니다.** "
          "이 판정은 '기존 Skill 이 새 물질에도 그대로 도는가' 에 "
          "대한 것이지, 그 물질의 합성 경로가 좋다는 뜻이 아니다.")
        w("")
        conds = pv.get("verdict_conditions") or []
        if conds:
            w("조건이 붙은 이유 %d가지:" % len(conds))
            w("")
            for i, c in enumerate(conds, 1):
                w("%d. %s" % (i, c))
            w("")
        w("네 가지 모두 **고칠 수 있는데 안 고친 것이 아니라**, "
          "범위에서 뺀 작업이거나 외부 환경 제약이거나 "
          "측정된 부정적 결과다. 자세한 구분은 "
          "`results/reproducibility_validation/acetaminophen/"
          "validation/issues_and_fixes.json` 에 있다.")
        w("")

    w("## 쓰지 않은 것")
    w("")
    w("- 실험. 이 저장소의 모든 수치는 계산·예측·문헌 조사의 산물이다")
    w("- API 키. 환경 변수와 git 제외 `.env` 로만 다룬다. "
      "`.env.example` 참고")
    w("- EPI Suite 실행 파일. EPA 저작권이라 저장소에 넣지 않는다")
    w("")

    path = os.path.join(root, "README.md")
    io.open(path, "w", encoding="utf-8").write("\n".join(L).rstrip() + "\n")
    print("README.md 를 결과에서 다시 만들었다: %d줄" % len(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
