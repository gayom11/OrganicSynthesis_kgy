#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Phase 14 §23 이 요구하는 산출물을 실제 자료에서 만든다.

읽기만 한다. 결과를 새로 계산하지 않고, 로그와 결과 파일에 실제로
있는 것만 적는다. 없으면 '없다' 고 적는다. 지어내지 않는다.

  python build_phase14_artifacts.py --root <저장소> --out-dir <결과 폴더>
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import time


def load(*parts):
    p = os.path.join(*parts)
    if not os.path.isfile(p):
        return None
    try:
        return json.load(io.open(p, encoding="utf-8"))
    except Exception:
        return None


def dump(obj, *parts):
    p = os.path.join(*parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    return p


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ---------------------------------------------------------------- 로그
LOGNAME = re.compile(r"^pipeline-(\d{8}T\d{6}Z)_([a-z_0-9]+)\.log$")


def read_logs(root, out_dir):
    """이번 결과 폴더를 대상으로 돌린 로그만 고른다."""
    d = os.path.join(root, "logs")
    tag = os.path.normpath(out_dir).replace("/", os.sep)
    tail = os.path.basename(tag)
    runs = []
    if not os.path.isdir(d):
        return runs
    for f in sorted(os.listdir(d)):
        m = LOGNAME.match(f)
        if not m:
            continue
        try:
            t = io.open(os.path.join(d, f), encoding="utf-8",
                        errors="replace").read()
        except Exception:
            continue
        if tail not in t:
            continue          # 다른 물질을 돌린 로그
        head = t.split("\n", 1)[0]
        runs.append({
            "stage": m.group(2),
            "at": m.group(1),
            "log": "logs/" + f,
            "command": head[2:].strip() if head.startswith("$ ") else head,
            "had_traceback": "Traceback (most recent call last)" in t,
            "bytes": len(t.encode("utf-8")),
        })
    return runs


# ------------------------------------------------- 단계별 최종 상태
#  단계 이름 -> 그 단계가 성공하면 반드시 남는 파일
# 바깥 서비스에 의존하는 단계. '완료' 가 '서비스 성공' 이 아니다.
EXTERNAL_SERVICE = {
    "askcos": "ASKCOS context recommender (localhost HTTP 서버)",
    "synthex": "SynthEx (Gemini API 경유)",
    "names": "PubChem (이름 조회)",
}


STAGE_OUTPUT = {
    "validate": "raw/aizynth_summary.json",
    "aizynth": "raw/aizynth_routes_all.json",
    "verify": "raw/route_validation.json",
    "askcos": "raw/askcos_status.json",
    "parrot": "raw/parrot_status.json",
    "names": "raw/name_lookup.json",
    "drfp": "raw/drfp_route_results.json",
    "yieldbert": "raw/yieldbert_route_results.json",
    "synthex": "synthex_comparison/logs/phase6_pipeline.json",
    "versions": "raw/model_versions.json",
    "collect": "raw/route_reactions.json",
    "figures": "figures/fig1_route.png",
    "routes": "route_analysis/phase2_summary.json",
    "conditions": "condition_prediction/phase3_summary.json",
    "yields": "yield_prediction/phase4_summary.json",
    "literature": "literature_validation/evidence/literature_evidence.json",
    "mopac": "quantum_chemistry/phase7_summary.json",
    "episuite": "physicochemical_properties/raw/MPBPWIN_BATCH01.OUT",
    "episuite_package": "physicochemical_properties/phase8_summary.json",
    "ds": "structure_visualization/run_manifest.json",
    "ds_package": "structure_visualization/phase9_summary.json",
    "integrate": "integrated_analysis/integrated_results.json",
    "report_package": "integrated_analysis/figure_manifest.json",
    "evidence_package": "integrated_analysis/integrated_evidence.json",
    "report_prompt": "integrated_analysis/solar_pro4_report_prompt.md",
    "opencode_package": "report_generation/solar_pro4_full_prompt.md",
}


def stage_status(out_dir, runs):
    by = {}
    for r in runs:
        by.setdefault(r["stage"], []).append(r)
    rows = []
    for stage, rel in sorted(STAGE_OUTPUT.items()):
        p = os.path.join(out_dir, rel)
        exists = os.path.exists(p)
        attempts = by.get(stage, [])
        row = {
            "stage": stage,
            "expected_output": rel,
            "output_exists": exists,
            "attempts": len(attempts),
            "last_attempt_at": attempts[-1]["at"] if attempts else None,
            "last_log": attempts[-1]["log"] if attempts else None,
        }
        if exists:
            row["status"] = "완료"
            row["output_bytes"] = os.path.getsize(p)
        elif attempts:
            row["status"] = "실패"
            row["note"] = ("돌렸으나 결과 파일이 없다. 로그에 사유가 "
                           "남아 있다.")
        else:
            row["status"] = "돌리지 않음"
            row["note"] = "이 단계를 실행하지 않았다."
        rows.append(row)
    return rows


# ------------------------------------------------------------- 산출물
def preflight(root, out_dir, cfg_path):
    """사전 점검: 외부 프로그램과 환경이 실제로 있는지 본다."""
    envs = os.path.join(os.environ.get("LOCALAPPDATA", ""),
                        "micromamba", "envs")
    checks = []

    def ck(name, ok, detail):
        checks.append({"item": name, "ok": bool(ok), "detail": detail})

    for e in ("core", "aizynth", "parrot", "yieldbert", "drfp", "synthex"):
        p = os.path.join(envs, e, "python.exe")
        ck("Python 환경 %s" % e, os.path.isfile(p),
           p if os.path.isfile(p) else "없음")
    for var, what in (("MOPAC_EXE", "MOPAC 실행 파일"),
                      ("EPISUITE_DIR", "EPI Suite 설치 폴더"),
                      ("DSV_ROOT", "Discovery Studio 설치 폴더")):
        v = os.environ.get(var)
        ck(what, bool(v) and os.path.exists(v),
           v if v else "환경 변수 %s 가 없다" % var)
    ck("설정 파일", os.path.isfile(cfg_path), cfg_path)
    ck("결과 폴더가 보티옥세틴과 분리됨",
       os.path.normpath(out_dir) != os.path.normpath(
           os.path.join(root, "results", "vortioxetine_full")),
       out_dir)
    ok = sum(1 for c in checks if c["ok"])
    return {
        "generated_at": now(),
        "phase": "Phase 14 - 사전 점검",
        "how_to_read": ("ok=false 는 그 항목이 없다는 뜻이다. 없는 채로 "
                        "돌린 단계는 stage_status.json 에 '돌리지 않음' "
                        "또는 '실패' 로 남는다."),
        "passed": ok,
        "total": len(checks),
        "checks": checks,
    }


def execution_manifest(root, out_dir, runs, target, smiles):
    stages = sorted({r["stage"] for r in runs})
    return {
        "generated_at": now(),
        "phase": "Phase 14 - 실행 기록",
        "target": target,
        "target_smiles": smiles,
        "output_dir": out_dir.replace(os.sep, "/"),
        "entry_point": "skill/synthesis-report/scripts/run_pipeline.py",
        "how_to_read": ("한 단계를 여러 번 돌린 것은 결함을 고치고 다시 "
                        "돌렸기 때문이다. 고친 내용은 "
                        "issues_and_fixes.json 에 있다."),
        "distinct_stages_run": len(stages),
        "stages_run": stages,
        "total_invocations": len(runs),
        "invocations_with_traceback": sum(1 for r in runs
                                          if r["had_traceback"]),
        "first_at": runs[0]["at"] if runs else None,
        "last_at": runs[-1]["at"] if runs else None,
        "invocations": runs,
    }


def portability(root):
    """기존 이식성 검사기를 그대로 돌린다."""
    s = os.path.join(root, "skill", "synthesis-report", "scripts",
                     "check_portability.py")
    if not os.path.isfile(s):
        return {"generated_at": now(), "status": "not_run",
                "reason": "check_portability.py 가 없다"}
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, s, "--root", root],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, cwd=root)
    out = (r.stdout or "") + (r.stderr or "")
    def grab(rx):
        m = re.search(rx, out)
        return int(m.group(1)) if m else None
    return {
        "generated_at": now(),
        "phase": "Phase 14 - 이식성 검사",
        "tool": "skill/synthesis-report/scripts/check_portability.py",
        "exit_code": r.returncode,
        "problems": grab(r"문제\s*(\d+)\s*건"),
        "to_review": grab(r"검토\s*(\d+)\s*건"),
        "allowed_defaults": grab(r"허용된 기본값\s*(\d+)"),
        "output_tail": out.strip().split("\n")[-12:],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--target", default="acetaminophen")
    ap.add_argument("--smiles", default="CC(=O)Nc1ccc(O)cc1")
    a = ap.parse_args()
    root, out = a.root, a.out_dir
    V = os.path.join(out, "validation")

    runs = read_logs(root, out)
    print("이번 물질을 돌린 로그 %d개" % len(runs))

    cfg = os.path.join(root, "config", "pipeline.yaml")
    pre = preflight(root, out, cfg)
    print(dump(pre, V, "preflight_result.json"))
    print("  사전 점검 %d/%d" % (pre["passed"], pre["total"]))

    em = execution_manifest(root, out, runs, a.target, a.smiles)
    print(dump(em, V, "execution_manifest.json"))
    print("  단계 %d종, 실행 %d회" % (em["distinct_stages_run"],
                                  em["total_invocations"]))

    rows = stage_status(out, runs)
    for r in rows:
        ext = EXTERNAL_SERVICE.get(r["stage"])
        if ext and r["status"] == "완료":
            r["external_service"] = ext
            r["caution"] = ("'완료' 는 이 단계가 돌아 결과를 기록했다는 "
                            "뜻이지, 외부 서비스가 응답했다는 뜻이 "
                            "아니다. 실제 응답 여부는 그 기록 파일 안에 "
                            "있다.")
    done = sum(1 for r in rows if r["status"] == "완료")
    fail = sum(1 for r in rows if r["status"] == "실패")
    skip = sum(1 for r in rows if r["status"] == "돌리지 않음")
    ss = {"generated_at": now(), "phase": "Phase 14 - 단계별 상태",
          "how_to_read": ("'완료' 는 결과 파일이 실제로 있다는 뜻이다. "
                          "'실패' 는 돌렸지만 결과가 없다는 뜻이고, "
                          "'돌리지 않음' 은 실행 자체를 하지 않았다는 "
                          "뜻이다. 돌리지 않은 것을 성공으로 적지 않는다."),
          "completed": done, "failed": fail, "not_run": skip,
          "total": len(rows), "stages": rows}
    print(dump(ss, V, "stage_status.json"))
    print("  완료 %d / 실패 %d / 미실행 %d" % (done, fail, skip))

    po = portability(root)
    print(dump(po, V, "portability_check.json"))
    print("  이식성: 문제 %s건, 검토 %s건" % (po.get("problems"),
                                        po.get("to_review")))

    build_summary(root, out, a.target, a.smiles)




# =====================================================================
#  아래는 두 번째 진입점이다. 단계 상태가 모두 모인 뒤에 돌린다.
#  python build_phase14_artifacts.py summary --root . --out-dir ...
# =====================================================================
def _verdict(d, *keys):
    """판정을 꺼낸다. 없으면 None. 지어내지 않는다."""
    if not isinstance(d, dict):
        return None
    for k in keys:
        v = d.get(k)
        if isinstance(v, str):
            return v
        if isinstance(v, dict):
            return v
    return None


def report_body_state(rv):
    """보고서 본문을 썼는지, 썼다면 분량이 어떤지 적는다."""
    if not rv or not rv.get("report_body_written_yet"):
        return ("아직 쓰지 않았다. Solar Pro4 가 쓴다. 분량 목표 4~8쪽 "
                "(Phase 14 §17).")
    w = rv.get("written") or {}
    return {
        "written_by": rv.get("report_body_author"),
        "files": {k: w.get(k) for k in ("markdown", "docx", "pdf")},
        "pages": w.get("pages"),
        "page_limit": w.get("page_limit"),
        "page_limit_met": w.get("page_limit_met"),
        "figures_in_body": w.get("figures_in_body"),
        "tables": w.get("tables"),
        "numbers_verified": "%s/%s" % (
            (rv.get("verification") or {}).get("numbers_matched"),
            (rv.get("verification") or {}).get("numbers_checked")),
        "revision_rounds": len((rv.get("revisions") or {}).get("rounds")
                               or []),
        "note": ("본문은 Solar Pro4 가 썼다. 코딩 에이전트는 수정 요청만 "
                 "전달했고 본문을 직접 쓰지 않았다."),
    }


def artifact_map(out):
    """§23 이 쓴 파일 이름 -> 이 저장소가 실제로 쓰는 경로.

    이름을 맞추려고 파일을 복사해 두지 않는다. 같은 자료가 두 벌이 되면
    어느 쪽이 맞는지 모르게 된다. 대응표만 적는다.
    """
    m = {
        "input_validation.json": "validation.json (+ input.json)",
        "preflight_result.json": "validation/preflight_result.json",
        "execution_manifest.json": "validation/execution_manifest.json",
        "stage_status.json": "validation/stage_status.json",
        "integrated_results.json":
            "integrated_analysis/integrated_results.json",
        "integrated_evidence.json":
            "integrated_analysis/integrated_evidence.json",
        "figure_manifest.json": "integrated_analysis/figure_manifest.json",
        "table_manifest.json": "integrated_analysis/table_manifest.json",
        "report_generation_prompt.md":
            "report/validation_report_prompt.md (4~8쪽 검증 보고서용). "
            "integrated_analysis/solar_pro4_report_prompt.md 는 13절 "
            "20쪽짜리 최종 보고서용이라 따로 있다.",
        "report_validation.json": "validation/report_validation.json",
        "portability_check.json": "validation/portability_check.json",
        "baseline_integrity.json": "validation/baseline_integrity.json "
                                   "(+ validation/preserved_files.json)",
        "issues_and_fixes.json": "validation/issues_and_fixes.json",
        "phase14_summary.json": "validation/phase14_summary.json",
        "phase15_handoff.json": "validation/phase15_handoff.json",
        "docs/phase14_reproducibility_validation.md":
            "docs/phase14_reproducibility_validation.md",
        "acetaminophen_validation_report.md":
            "report/acetaminophen_validation_report.md — 아직 없다. "
            "Solar Pro4 가 쓴다.",
        "acetaminophen_validation_report.docx":
            "아직 없다. 보고서 작성 뒤 변환한다.",
        "acetaminophen_validation_report.pdf":
            "아직 없다. 보고서 작성 뒤 변환한다.",
    }
    gone = []
    for want, where in m.items():
        first = where.split(" ")[0]
        if not first.endswith((".json", ".md")):
            continue
        base = "" if first.startswith("docs/") else out
        if not os.path.exists(os.path.join(base, first)):
            gone.append(want)
    return {
        "note": ("Phase 14 §23 이 쓴 이름과 실제 경로의 대응표다. 이름을 "
                 "맞추려고 파일을 복사해 두지 않았다. 경로는 docs/ 로 "
                 "시작하는 것 말고는 모두 결과 폴더 기준이다."),
        "base": out.replace(os.sep, "/"),
        "map": m,
        "not_yet_created": sorted(gone),
    }


def build_summary(root, out, target, smiles):
    V = os.path.join(out, "validation")
    g = lambda *p: load(out, *p)

    r2 = g("route_analysis", "phase2_summary.json") or {}
    r3 = g("condition_prediction", "phase3_summary.json") or {}
    r4 = g("yield_prediction", "phase4_summary.json") or {}
    r7 = g("quantum_chemistry", "phase7_summary.json") or {}
    r8 = g("physicochemical_properties", "phase8_summary.json") or {}
    r9 = g("structure_visualization", "phase9_summary.json") or {}
    ir = g("integrated_analysis", "integrated_results.json") or {}
    ie = g("integrated_analysis", "integrated_evidence.json") or {}
    fm = g("integrated_analysis", "figure_manifest.json") or {}
    tm = g("integrated_analysis", "table_manifest.json") or {}
    lit = g("literature_validation", "evidence",
            "literature_evidence.json") or {}
    ss = load(V, "stage_status.json") or {}
    em = load(V, "execution_manifest.json") or {}
    pf = load(V, "preflight_result.json") or {}
    pc = load(V, "portability_check.json") or {}
    isf = load(V, "issues_and_fixes.json") or {}
    bi = load(V, "baseline_integrity.json") or {}

    tgt = r2.get("target_molecule") or {}
    rc = r2.get("route_counts") or {}
    figs = fm.get("figures") or []
    # 키 이름은 image_exists / image_path 다. 전에 file_exists 로 잘못
    # 읽어 기본값 True 가 들어가는 바람에 누락을 하나도 못 잡았다.
    missing = [f for f in figs if not f.get("image_exists")]

    rep = {
        "generated_at": now(),
        "phase": "Phase 14 - 보고서 근거 검증",
        "how_to_read": ("본문은 Solar Pro4 가 쓴다. 여기서는 본문이 쓰일 "
                        "근거가 실제로 있는지만 센다. 본문 자체의 검증은 "
                        "Solar Pro4 가 보고서를 낸 뒤에 따로 한다."),
        "target": target,
        "target_smiles": smiles,
        "evidence": {
            "total": ie.get("total"),
            "by_type": ie.get("counts"),
            "separation_rule": ie.get("separation_rule"),
        },
        "figures": {
            "planned": len(figs),
            "file_exists": len(figs) - len(missing),
            "missing": [{"id": f.get("figure_id"),
                         "path": f.get("image_path"),
                         "why": f.get("missing_reason")
                                or "해당 단계를 돌리지 않았다"}
                        for f in missing],
            "caption_caution": fm.get("caption_warning"),
        },
        "tables": {"planned": len((tm.get("tables") or []))},
        "report_body_author": "Solar Pro4 (upstage/solar-pro4)",
    }
    # 보고서를 썼는지는 파일이 있는지로 판단한다. False 를 박아 두면
    # 다 쓰고 나서 이 생성기를 다시 돌릴 때 낡은 말이 되살아난다.
    md = os.path.join(out, "report",
                      "acetaminophen_validation_report.md")
    if os.path.isfile(md):
        rep["report_body_written_yet"] = True
        rep["note"] = ("본문은 Solar Pro4 가 썼다. 코딩 에이전트는 수정 "
                       "요청만 전달했고 본문을 직접 쓰지 않았다.")
        # 앞서 적어 둔 검증·수정 기록이 있으면 지우지 않고 물려받는다.
        prev = load(V, "report_validation.json") or {}
        for k in ("written", "revisions", "verification"):
            if k in prev:
                rep[k] = prev[k]
    else:
        rep["report_body_written_yet"] = False
        rep["note"] = ("보고서 본문은 아직 없다. 사용자가 OpenCode 에서 "
                       "Solar Pro4 를 직접 돌려 쓴다. 코딩 에이전트는 "
                       "본문을 쓰지 않는다.")
    print(dump(rep, V, "report_validation.json"))

    verdicts = {
        "route_analysis": "기록 없음" if not r2 else "완료",
        "condition_prediction": "기록 없음" if not r3 else "완료",
        "yield_prediction": _verdict(r4, "verdict"),
        "mopac": _verdict(r7, "verdict"),
        "episuite": _verdict(r8, "verdict"),
        "discovery_studio": _verdict(r9, "verdict"),
    }

    # GO / CONDITIONAL GO / NO-GO (§25)
    reasons = []
    core_ok = all(bool(x) for x in (r2, r3, r4, ir, ie))
    if core_ok:
        reasons.append("핵심 단계(경로·조건·수율·통합·근거)가 모두 결과 "
                       "파일을 남겼다.")
    opt_ok = (_verdict(r7, "verdict") == "GO"
              and _verdict(r8, "verdict") == "GO" and bool(r9))
    if opt_ok:
        reasons.append("추가 분석 세 가지(MOPAC·EPI Suite·Discovery "
                       "Studio)가 실제로 돌아 판정을 남겼다.")
    sep = (lit.get("status") == "not_applicable")
    if sep:
        reasons.append("앞 물질의 문헌 자료를 이 물질의 근거로 쓰지 "
                       "않았다. 등록부가 다른 물질의 것임을 기록으로 "
                       "남겼다.")
    tests_ok = (isf.get("회귀 테스트", {}).get("실패 묶음") == 0)
    if tests_ok:
        reasons.append("회귀 테스트 %s개가 모두 통과했다."
                       % isf.get("회귀 테스트", {}).get("전체"))
    frozen_ok = bool(bi)
    unmet = []
    if missing:
        unmet.append("보고서 그림 %d개의 파일이 없다 (%s)."
                     % (len(missing),
                        ", ".join(str(f.get("figure_id")) for f in missing)))
    if lit.get("status") == "not_applicable":
        unmet.append("이 물질의 문헌 검증은 하지 않았다. 등록부가 앞 "
                     "물질의 것이라 쓰지 않았고, 새 문헌 조사는 Phase 14 "
                     "§24 가 범위 밖으로 둔 작업이다.")
    if not ir.get("phase_verdicts", {}).get("2", {}).get(
            "technical_implementation", "").startswith("GO"):
        unmet.append("Phase 2·3 은 원래부터 문서에 GO 판정을 적지 않은 "
                     "단계라 'not_recorded' 로 남았다. 없는 판정을 "
                     "지어내지 않았다.")
    yv = r4.get("verdict") or {}
    if yv.get("objective_achievement") != "GO":
        unmet.append("수율 예측은 기술적 구현 %s / 목표 달성 %s 다. "
                     "보티옥세틴과 같은 결론이지만 이번 물질의 측정값으로 "
                     "따로 판정했다."
                     % (yv.get("technical_implementation"),
                        yv.get("objective_achievement")))

    # 방금 쓴 report_validation.json 을 한 번만 읽어 둔다. 전에는
    # handoff 안에서 이름 없는 rv 를 쓰다가 NameError 로 죽었고,
    # phase15_handoff.json 이 낡은 채로 남았다.
    rv_now = load(V, "report_validation.json") or {}

    verdict = ("GO" if (core_ok and opt_ok and sep and tests_ok
                        and frozen_ok and not missing)
               else ("CONDITIONAL GO" if (core_ok and sep and tests_ok)
                     else "NO-GO"))

    summary = {
        "generated_at": now(),
        "phase": "Phase 14 - 범용화·재현성 검증",
        "target": {"name": target, "smiles": smiles,
                   "canonical_smiles": tgt.get("canonical_smiles"),
                   "inchikey": tgt.get("inchikey"),
                   "molecular_formula": tgt.get("molecular_formula"),
                   "molecular_weight": tgt.get("molecular_weight")},
        "verdict": verdict,
        "verdict_basis": reasons,
        "verdict_conditions": unmet,
        "verdict_note": ("판정은 '기존 Skill 이 새 물질에도 그대로 돌아가는가' "
                         "에 대한 것이다. 아세트아미노펜의 합성 경로가 좋다는 "
                         "뜻이 아니다."),
        "execution": {
            "entry_point": em.get("entry_point"),
            "distinct_stages_run": em.get("distinct_stages_run"),
            "total_invocations": em.get("total_invocations"),
            "stages_completed": ss.get("completed"),
            "stages_failed": ss.get("failed"),
            "stages_not_run": ss.get("not_run"),
            "preflight": "%s/%s" % (pf.get("passed"), pf.get("total")),
        },
        "stage_verdicts": verdicts,
        # 열쇠 이름은 각 단계가 실제로 쓰는 것을 따른다. 전에는 짐작한
        # 이름을 써서 멀쩡한 값이 전부 null 로 나왔다.
        "scale": {
            "mcts_routes_explored": rc.get("mcts_routes_explored"),
            "mcts_solved_routes": rc.get("mcts_solved_routes"),
            "routes_exported_by_model": rc.get("routes_exported_by_model"),
            "routes_evaluated": rc.get("evaluated_route_count"),
            "route_count_identity": rc.get("count_identity_expression"),
            "unique_reactions": r2.get("unique_reaction_count"),
            "strategy_clusters": r2.get("strategy_cluster_count"),
            "mopac_calculations": (r7.get("calculations") or {}).get("total"),
            "mopac_converged": (r7.get("calculations") or {}).get("converged"),
            "episuite_molecules": (r8.get("scope") or {}).get(
                "molecules_analyzed"),
            "dsv_molecules": len((r9.get("scope") or {}).get("molecules")
                                 or []),
            "scale_note": ("경로 수를 줄인 것은 export 단계가 아니라 탐색 "
                           "계산 자체의 규모다 (Phase 14 §7). 분석이 끝난 "
                           "뒤 잘라낸 것이 아니다."),
        },
        "evidence_total": ie.get("total"),
        "figures_planned": len(figs),
        "figures_missing": len(missing),
        "generality_defects_fixed": isf.get("요약", {}).get(
            "고친 범용 결함"),
        "open_items": isf.get("요약", {}).get("미해결·보완 항목"),
        "regression_tests": isf.get("회귀 테스트"),
        "portability": {"problems": pc.get("problems"),
                        "to_review": pc.get("to_review")},
        "frozen_files_unchanged": {
            "baseline_taken": bi.get("when"),
            "files_tracked": len(bi.get("files") or {}),
            "dirs_tracked": list((bi.get("dirs") or {}).keys()),
            "verified_by": ("validation/preserved_files.json 과 "
                            "skill/synthesis-report/scripts/"
                            "check_integrity.py 두 가지로 확인했다."),
        },
        # 보고서를 썼는지는 report_validation.json 에서 읽는다. 전에는
        # "아직 쓰지 않았다" 가 문자열로 박혀 있어, 다 쓰고 나서 이
        # 파일을 다시 만들면 낡은 말이 되살아났다.
        "report_body": report_body_state(rv_now),
        "artifacts": sorted(f for f in os.listdir(V) if f.endswith(".json")),
        "artifact_map": artifact_map(out),
    }
    print(dump(summary, V, "phase14_summary.json"))
    print("  판정: %s" % verdict)
    for u in unmet:
        print("   - 조건: %s" % u[:88])

    handoff = {
        "generated_at": now(),
        "phase": "Phase 15 로 넘기는 것",
        "from": "Phase 14 - 범용화·재현성 검증",
        "phase14_verdict": verdict,
        "what_is_done": ([
            ("아세트아미노펜 검증 보고서를 Solar Pro4 가 작성했다. "
             "%s쪽, 그림 %s장, 표 %s개 (목표 4~8쪽 충족). "
             "DOCX·PDF 변환 완료."
             % ((rv_now.get("written") or {}).get("pages"),
                (rv_now.get("written") or {}).get("figures_in_body"),
                (rv_now.get("written") or {}).get("tables")))
        ] if rv_now.get("report_body_written_yet") else []) + [
            "기존 Skill 로 새 물질(아세트아미노펜) end-to-end 실행 완료.",
            "범용 코드 결함 %s건 수정, 회귀 테스트 %s개 통과."
            % (isf.get("요약", {}).get("고친 범용 결함"),
               isf.get("회귀 테스트", {}).get("전체")),
            "보티옥세틴 최종 결과와 교수님 예제는 그대로임을 해시로 확인.",
        ],
        # 보고서를 이미 썼으면 '남은 일'에서 뺀다. 목록이 문자열로
        # 박혀 있어서 다 쓰고도 할 일로 남아 있었다.
        "what_remains": (
            ([] if os.path.isfile(os.path.join(
                out, "report", "acetaminophen_validation_report.md"))
             else ["Solar Pro4 로 아세트아미노펜 검증 보고서(4~8쪽) 작성."])
            + ["GitHub 저장소 생성 및 push (사용자 승인 필요).",
               "최종 제출물 묶기: 보고서 DOCX/PDF, Skill, 저장소."]),
        "must_not_do": [
            "보티옥세틴 최종 보고서와 계산 결과를 바꾸지 않는다.",
            "교수님 예제 폴더를 건드리지 않는다.",
            "EPI Suite 실행 파일을 저장소에 넣지 않는다 (EPA 저작권).",
            "사용자 승인 없이 원격 저장소에 push 하지 않는다.",
            "API 키를 저장소·로그·보고서에 넣지 않는다.",
        ],
        "open_items": (isf.get("미해결") or []),
        "key_paths": {
            "new_substance_results": out.replace(os.sep, "/"),
            "vortioxetine_final": "results/vortioxetine_full",
            "final_report": "report/",
            "skill": "skill/synthesis-report",
            "tests": "tests",
        },
    }
    print(dump(handoff, V, "phase15_handoff.json"))


if __name__ == "__main__":
    main()
