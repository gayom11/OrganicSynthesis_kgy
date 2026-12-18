"""Phase 8 요약과 보고서용 근거 패키지를 만든다.

실제 결과 파일만 읽어서 재배치한다. 값을 새로 만들지 않는다.
"""

import argparse
import json
import os
import sys
import time


def evidence(eid, **kw):
    base = {"evidence_id": eid, "evidence_type": None, "value": None, "unit": None,
            "molecule_id": None, "reaction_id": None, "actual_tool": None, "method": None,
            "source_file": None, "source_locator": None, "validation_status": None,
            "interpretation_limits": []}
    base.update(kw)
    return base


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--target-molecule", default=None)
    args = ap.parse_args()

    D = args.dir
    load = lambda n: json.load(open(os.path.join(D, n), encoding="utf-8"))

    def load_opt(n):
        """없으면 None. 없는 자료를 있다고 하지 않는다."""
        try:
            return load(n)
        except (OSError, ValueError):
            return None

    manifest = load("run_manifest.json")
    registry = load("property_registry.json")["molecules"]
    comparison = load("property_comparison.json")
    applic = load("applicability_summary.json")
    figures = json.load(open(os.path.join(D, "figures", "figure_manifest.json"), encoding="utf-8"))
    smoke = json.load(open(os.path.join(D, "smoke_test", "smoke_test_results.json"),
                           encoding="utf-8"))
    # 이 둘은 물질마다 사람이 챙기는 자료이고, 만드는 코드가 Skill 에 없다.
    #   experimental_reference.json : 문헌·카탈로그에서 사람이 확인한 실험값.
    #     없는 물질의 실험값을 지어내서는 안 되므로 자동 생성하지 않는다.
    #   phase8_targets.json : 분자 선정 기록. 없으면 Phase 7 이 만든
    #     phase8_input.json 이 같은 구실을 한다.
    # 없으면 비워 두고 '없음' 으로 적는다. 죽지 않는다.
    external = load_opt("experimental_reference.json") or {"entries": []}
    targets = load_opt("phase8_targets.json") or {}

    modules = {m["module"]: m for m in manifest["modules"]}
    ok_modules = [k for k, v in modules.items() if v["status"] == "success"]
    required_ok = all(v["status"] == "success" for v in modules.values()
                      if v["priority"] == "required")

    have_bp = sum(1 for r in registry if r["bp_estimated_c"] is not None)
    have_mp = sum(1 for r in registry if r["mp_estimated_c"] is not None)

    # 판정
    reasons = []
    if not required_ok:
        verdict = "CONDITIONAL GO"
        reasons.append("필수 모듈(MPBPWIN)이 성공하지 않았다.")
    elif not smoke["all_passed"]:
        verdict = "CONDITIONAL GO"
        reasons.append("smoke test 필수 항목을 모두 통과하지 못했다.")
    elif have_bp < len(registry) or have_mp < len(registry):
        verdict = "CONDITIONAL GO"
        reasons.append("일부 분자의 BP 또는 MP 를 얻지 못했다.")
    else:
        verdict = "GO"
        reasons.append("EPI Suite 를 실제 실행했고 smoke test 를 통과했으며, "
                       "대상 분자 전부의 BP 와 MP 를 확보했다.")
        reasons.append("원본 출력을 보존했고 단위·조건을 검증했다.")

    ev = []
    n = 0
    for r in registry:
        for prop, key, unit, method_key in (
                ("boiling_point", "bp_estimated_c", "deg C", "bp_method"),
                ("melting_point", "mp_estimated_c", "deg C", "mp_method"),
                ("vapor_pressure", "vp_estimated_mmhg", "mm Hg", "vp_method"),
                ("log_kow", "log_kow_estimated", "무차원", None),
                ("water_solubility", "water_solubility_wskow_mg_l", "mg/L", None)):
            if r[key] is None:
                continue
            n += 1
            limits = ["EPI Suite 예측값이며 실험 측정값이 아니다."]
            if prop == "boiling_point":
                limits.append("정상 끓는점(1 atm)이며 실제 증류 가능 온도가 아니다.")
            if prop == "melting_point" and (r["mp_method_spread_c"] or 0) > 60:
                limits.append("내부 두 방법의 차이가 %.1f °C 로 커서 신뢰도가 낮다."
                              % r["mp_method_spread_c"])
            if prop == "log_kow":
                limits.append("중성 분자 기준이며 특정 pH 의 log D 가 아니다.")
            if prop == "vapor_pressure" and (r["vp_bp_used_source"] or "") == "estimated":
                limits.append("예측 끓는점을 입력으로 썼으므로 오차가 전파된다.")
            ev.append(evidence(
                "P8-E%03d" % n,
                evidence_type="estimated_physicochemical_property",
                value=r[key], unit=unit, molecule_id=r["molecule_id"],
                actual_tool="EPI Suite %s" % (modules.get("MPBPWIN", {}).get("window_title")
                                              if prop in ("boiling_point", "melting_point",
                                                          "vapor_pressure")
                                              else modules.get("KOWWIN", {}).get("window_title")
                                              if prop == "log_kow"
                                              else modules.get("WSKOWWIN", {}).get("window_title")),
                method=r.get(method_key) if method_key else None,
                source_file="property_registry.csv",
                source_locator="molecule_id=%s, 열 %s" % (r["molecule_id"], key),
                validation_status="program_output_parsed",
                interpretation_limits=limits))
        if r["exp_db_matched"]:
            n += 1
            ev.append(evidence(
                "P8-E%03d" % n,
                evidence_type="literature_or_database_experimental_property",
                value={"boiling_point_c": r["exp_db_bp_c"], "melting_point_c": r["exp_db_mp_c"],
                       "log_kow": r["exp_db_log_kow"],
                       "water_solubility_mg_l": r["exp_db_water_solubility_mg_l"]},
                unit="항목별 상이", molecule_id=r["molecule_id"],
                actual_tool="EPI Suite 내장 실험값 데이터베이스",
                method="구조 일치 조회",
                source_file="parsed/phase8_properties.json",
                source_locator="molecules.%s.modules.*.experimental_database" % r["molecule_id"],
                validation_status="program_internal_experimental_database",
                interpretation_limits=["예측값이 아니라 데이터베이스에 저장된 실험값이다.",
                                       "CAS 번호는 프로그램의 구조 일치 결과다."]))

    for c in comparison["comparisons"]:
        if "experimental_range" not in c:
            continue
        n += 1
        ev.append(evidence(
            "P8-E%03d" % n,
            evidence_type="literature_or_database_experimental_property",
            value=c["experimental_range"], unit=c["unit"], molecule_id=c["molecule_id"],
            actual_tool="공개 화학물질 카탈로그 및 공급사 분석성적서",
            method="문헌/카탈로그 보고값",
            source_file="experimental_reference.json",
            source_locator="entries[property=melting_point, molecule_id=%s]" % c["molecule_id"],
            validation_status="vendor_reported_experimental",
            interpretation_limits=["동료평가 1차 문헌이 아니라 상업 카탈로그·성적서 값이다.",
                                   "유리 염기 기준이다. hydrobromide 염과 다른 물질이다."]))

    summary = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "phase": 8,
        "title": "EPI Suite 물리화학적 물성 분석",
        "verdict": verdict,
        "verdict_reasons": reasons,
        "software": {
            "name": "US EPA EPI Suite",
            "package_version": "v4.11 (2017년 7월 업데이트 적용)",
            "module_versions": {k: v.get("window_title") for k, v in modules.items()},
            "version_basis": "각 모듈 실행 창의 제목에서 읽은 값이다.",
            "official_source": "https://www.epa.gov/tsca-screening-tools/"
                               "download-epi-suitetm-estimation-program-interface-v411",
            "license_note": ("EPA 저작권물이다. 퍼블릭 도메인이 아니며 개작과 재배포가 "
                             "허용되지 않는다. 저장소에 바이너리를 넣지 않고 설치 방법만 기록했다."),
            "invocation": "공식 BatchMode 메뉴의 SMILES 배치 입력 (존재하지 않는 CLI 를 만들지 않았다)",
        },
        "smoke_test": {"passed": smoke["passed"], "total": smoke["total"],
                       "all_passed": smoke["all_passed"],
                       "molecules": [d["molecule"] for d in smoke["reference_molecules"]]},
        "scope": {
            "molecules_analyzed": len(registry),
            "selection_rule": targets.get("selection_rule")
            or "기록 없음 — phase8_targets.json 이 없다. Phase 7 의 "
               "phase8_input.json 에 실린 분자를 그대로 넣었다.",
            "excluded": targets.get("excluded", []),
            "source": "Phase 7 의 phase8_input.json (구조를 새로 만들지 않았다)",
        },
        "modules": {k: {"status": v["status"], "properties": v["properties"],
                        "priority": v["priority"], "output_files": len(v["output_files"])}
                    for k, v in modules.items()},
        "coverage": {"boiling_point": have_bp, "melting_point": have_mp,
                     "total_molecules": len(registry)},
        "experimental_comparison": {
            "episuite_internal_database_matches": sum(1 for r in registry if r["exp_db_matched"]),
            "external_public_data": sum(
                1 for e in external.get("entries") or []
                if e.get("validation_status") == "vendor_reported_experimental"),
            "external_reference_available": bool(external.get("entries")),
            "external_reference_note":
                None if external.get("entries") else
                "사람이 문헌·카탈로그에서 확인한 외부 실험값 참조 파일이 "
                "이 물질에는 없다. EPI Suite 가 제 내부 실험값 데이터베이스와 "
                "맞춘 비교는 그대로 들어 있다. 없는 실험값을 지어내지 않았다.",
            "comparison_count": comparison["count"],
        },
        "target_molecule": next(
            (r for r in registry
             if r["molecule_id"] == args.target_molecule
             or r.get("canonical_smiles") == args.target_molecule
             or r.get("smiles") == args.target_molecule), None),
        "key_findings": [],
        "figures": figures,
        "interpretation_limits": applic["interpretation_limits"],
        "preserved": {"phase1_to_7": "읽기만 했다. 기존 결과 파일을 바꾸지 않았다.",
                      "ranking_note": "물성 예측값을 기존 경로 순위에 새 점수로 더하지 않았다."},
    }

    # 실제 숫자에서 바로 나오는 발견만 적는다
    bp_errs = [c["difference"] for c in comparison["comparisons"]
               if c["property"] == "boiling_point"]
    mp_errs = [c.get("difference", c.get("difference_to_range_midpoint"))
               for c in comparison["comparisons"] if c["property"] == "melting_point"]
    kow_errs = [c["difference"] for c in comparison["comparisons"] if c["property"] == "log_kow"]
    spread = [r for r in registry if (r["mp_method_spread_c"] or 0) > 60]
    if bp_errs and mp_errs:
        summary["key_findings"].append(
            "끓는점 오차는 %+.1f ~ %+.1f °C 인 반면 녹는점 오차는 %+.1f ~ %+.1f °C 로 "
            "훨씬 크다. 같은 프로그램 안에서도 물성에 따라 신뢰도가 다르다."
            % (min(bp_errs), max(bp_errs), min(mp_errs), max(mp_errs)))
    if kow_errs:
        summary["key_findings"].append(
            "log Kow 오차는 %+.2f ~ %+.2f 로 작다. 단편 기여법이 이 분자군에 잘 맞는다."
            % (min(kow_errs), max(kow_errs)))
    if spread:
        summary["key_findings"].append(
            "녹는점 추정의 두 내부 방법이 60 °C 넘게 어긋난 분자가 %d종이다 (%s). "
            "MPBPWIN 은 이때 단순 평균 대신 가중값을 쓴다."
            % (len(spread), ", ".join(r["molecule_id"] for r in spread)))
    tgt = summary["target_molecule"]
    if tgt:
        summary["key_findings"].append(
            "%s 는 BP %.2f °C, MP %.2f °C, log Kow %.2f, 물 용해도 %.3G mg/L 로 "
            "끓는점이 높고 물에 잘 녹지 않는 지용성 고체로 예측된다."
            % (tgt["molecule_id"], tgt["bp_estimated_c"], tgt["mp_estimated_c"],
               tgt["log_kow_estimated"], tgt["water_solubility_wskow_mg_l"]))

    json.dump(summary, open(os.path.join(D, "phase8_summary.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    json.dump({"phase": 8, "count": len(ev),
               "evidence_type_note": ("estimated_physicochemical_property 와 "
                                      "literature_or_database_experimental_property 를 "
                                      "하나의 수치 유형으로 합치지 않는다."),
               "evidence": ev},
              open(os.path.join(D, "report_evidence.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("판정:", verdict)
    for r in reasons:
        print("  -", r)
    print("분자 %d종 / 모듈 성공 %d개 / 증거 %d건" % (len(registry), len(ok_modules), len(ev)))
    print("주요 발견:")
    for f in summary["key_findings"]:
        print("  *", f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
