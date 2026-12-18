"""Phase 9 산출물 묶음 생성.

실제로 수행한 것과 사용자 조작이 필요한 것을 분명히 나눈다.
"""

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys


SOURCE_ROOT = ""


def rel_source(suffix):
    """근거의 출처 경로를 이번 실행의 결과 폴더로 적는다.

    전에는 'results/vortioxetine_full/...' 이 박혀 있어서, 다른 물질을
    돌려도 근거가 보티옥세틴 파일을 가리켰다. 읽는 사람이 엉뚱한 파일을
    열게 된다.
    """
    return (SOURCE_ROOT + "/" + suffix.lstrip("/")) if SOURCE_ROOT else suffix


def fmt_num(v, digits, unit=""):
    """숫자면 자릿수를 맞춰 적고, 없으면 '없음' 이라고 적는다."""
    if v is None or str(v).strip() == "":
        return "없음"
    try:
        s = ("%%.%df" % digits) % float(v)
    except (TypeError, ValueError):
        return str(v)
    return (s + " " + unit).strip() if unit else s


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def ds_version(ds_root):
    """설치본에서 확인할 수 있는 버전 정보만 기록한다."""
    info = {"install_path": ds_root}
    build = os.path.join(ds_root, "buildinfo.txt")
    if os.path.isfile(build):
        with open(build, encoding="utf-8", errors="replace") as fh:
            info["buildinfo"] = fh.read().strip()
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\"
             "CurrentVersion\\Uninstall\\*','HKLM:\\SOFTWARE\\WOW6432Node\\"
             "Microsoft\\Windows\\CurrentVersion\\Uninstall\\*' "
             "-ErrorAction SilentlyContinue | Where-Object { $_.DisplayName "
             "-like '*Discovery Studio*' } | Select-Object DisplayName,"
             "DisplayVersion,Publisher | ConvertTo-Json -Compress"],
            capture_output=True, text=True, errors="replace", timeout=90)
        if out.stdout.strip():
            info["registry"] = json.loads(out.stdout)
    except Exception as exc:
        info["registry_error"] = str(exc)
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--qc-dir", required=True)
    ap.add_argument("--ds-root", required=True)
    ap.add_argument("--work-dir", required=True)
    args = ap.parse_args()
    # 결과 폴더(= structure_visualization 의 부모)를 저장소 기준 상대
    # 경로로 적어 둔다.
    global SOURCE_ROOT
    SOURCE_ROOT = os.path.dirname(os.path.normpath(args.dir)).replace(
        os.sep, "/")

    d = args.dir
    manifest = load(os.path.join(d, "run_manifest.json"))
    validation = load(os.path.join(d, "structure_validation.json"))
    acc = load(os.path.join(d, "analysis", "accessibility.json"))
    figs = load(os.path.join(d, "figures", "figure_manifest.json"))
    p7 = load(os.path.join(args.qc_dir, "phase7_summary.json"))

    # ---- 구조 파일을 결과 폴더에 보존 ----
    sdir = os.path.join(d, "structures")
    os.makedirs(sdir, exist_ok=True)
    kept = []
    for t in manifest["targets"]:
        dst = os.path.join(sdir, t["molecule_id"] + ".sdf")
        shutil.copy2(t["source_file"], dst)
        kept.append(os.path.basename(dst))

    # ---- software_manifest.json ----
    sw = {
        "program": "BIOVIA Discovery Studio Visualizer",
        "vendor": "Dassault Systemes BIOVIA",
        "official_source": "https://discover.3ds.com/discovery-studio-visualizer-download",
        "registration_required_to_download": True,
        "registration_note": "공식 내려받기 쪽은 이름과 소속을 적는 등록 양식을 "
                             "요구한다. 설치와 등록은 사용자가 직접 수행했다. "
                             "이 작업에서는 개인 정보를 다루지 않았다.",
        "license": "무료 Visualizer. 유료 기능은 쓰지 않았고 우회하지 않았다.",
        "installation": ds_version(args.ds_root),
        "automation_interface": {
            "name": "DiscoveryScript (Perl)",
            "perl": "설치본에 들어 있는 perl 5.36.3",
            "modules": "lib/vendor_perl/5.36.3 (MdmDiscoveryScript 등)",
            "headless_supported": True,
            "headless_note": "설치본을 고치지 않고 작업 폴더에 DynaLoader 용 "
                             "auto/ 트리를 만들어 모듈을 읽게 했다.",
            "gui_control": "UI Automation 으로 메뉴를, Win32 로 파일 대화상자를 다뤘다.",
        },
        "verified_capabilities": {
            "open_structure_files": True,
            "atom_and_bond_properties": True,
            "three_d_coordinates": True,
            "molecule_surface_area": True,
            "solid_surface_creation": True,
            "distance_monitors": True,
            "save_image_headless": False,
            "save_image_in_client": "조건부 — 화면이 실제로 그려져 있어야 한다",
        },
        "unverified": [
            "정전기 퍼텐셜 표면에 실제 전하 데이터를 연결하는 기능은 확인하지 않았다.",
            "용매 접근 가능 표면(SAS)을 따로 만드는 기능은 확인하지 않았다.",
        ],
    }
    with open(os.path.join(d, "software_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(sw, fh, ensure_ascii=False, indent=1)

    # ---- visualization_manifest.json ----
    vis = {
        "performed_by_agent": [
            {"visualization_id": "P9-V1",
             "description": "MOPAC 최적화 구조를 Discovery Studio 로 읽어 "
                            "원자·결합·좌표·연결을 원본과 대조했다.",
             "actual_tool": "BIOVIA Discovery Studio Visualizer (DiscoveryScript)",
             "evidence": "structure_validation.json",
             "status": "완료"},
            {"visualization_id": "P9-V2",
             "description": "분자 표면을 만들고 프로그램이 붙인 표면 이름과 "
                            "부피를 기록했다.",
             "actual_tool": "BIOVIA Discovery Studio Visualizer (CreateSolidSurface)",
             "evidence": "analysis/ds_raw_output.json",
             "status": "완료",
             "surface_name_from_dsv": "Soft Interpolated Charge Surface",
             "caution": "이 이름을 용매 접근 가능 표면이나 정전기 퍼텐셜 표면으로 "
                        "바꿔 부르지 않는다."},
            {"visualization_id": "P9-V3",
             "description": "반응 자리 원자에서 다른 원자까지의 거리를 "
                            "거리 모니터로 측정했다.",
             "actual_tool": "BIOVIA Discovery Studio Visualizer (CreateDistanceMonitor)",
             "evidence": "reaction_site_accessibility.csv",
             "status": "완료"},
        ],
        "requires_user_action": [
            {"visualization_id": "P9-V4",
             "description": "보고서용 3D 화면 이미지 (공-막대 모형, 반응 자리 이름표)",
             "actual_tool": "BIOVIA Discovery Studio Visualizer (SaveImage)",
             "status": "보류",
             "reason": "SaveImage 는 클라이언트 화면이 실제로 그려져 있을 때만 "
                       "파일을 만든다. 이 작업 세션에서는 창을 앞으로 가져올 수 "
                       "없어(SetForegroundWindow 실패, SendInput 차단) "
                       "화면이 그려지지 않았다.",
             "handoff": "docs/phase9_manual_handoff.md"},
        ],
        "substitutes": [
            {"figure_id": "P9-F2",
             "actual_tool": "RDKit",
             "note": "RDKit 이 그린 2D 구조다. Discovery Studio 결과가 아니다."},
        ],
    }
    with open(os.path.join(d, "visualization_manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump(vis, fh, ensure_ascii=False, indent=1)

    # ---- handoff_manifest.json ----
    handoff = {
        "status": "pending_user_action",
        "why": "Discovery Studio 의 SaveImage 는 클라이언트 화면이 실제로 그려져 "
               "있어야 파일을 만든다. 백그라운드 세션에서는 창을 앞으로 가져올 수 "
               "없어 이 조건을 만들지 못했다.",
        "evidence_of_attempt": {
            "script_ran_in_client": True,
            "proof": "ds_render.pl 이 클라이언트 안에서 실행되어 대상 분자(M03), "
                     "원자 수(43), 반응 자리(6,7,12,13,14)를 정확히 기록했다.",
            "one_image_succeeded_earlier": "사용자가 창을 띄워 둔 상태에서는 "
                                           "SaveImage(path,'png') 가 실제로 "
                                           "파일을 만들었다 (45,875 bytes).",
            "blocked_calls": ["SetForegroundWindow -> False", "SendInput -> 0"],
        },
        "user_steps": [
            "Discovery Studio Visualizer 창을 클릭해 앞으로 가져온다.",
            "아래 명령을 실행한다 (작업 폴더와 스크립트는 이미 준비돼 있다).",
            "실행 중에는 Discovery Studio 창을 계속 앞에 둔다.",
            "끝나면 out 폴더의 PNG 를 results 폴더로 옮긴다.",
        ],
        "prepared_files": {
            "work_dir": args.work_dir,
            "render_script": os.path.join(args.work_dir, "ds_render.pl"),
            "job_file": os.path.join(args.work_dir, "ds_render_job.json"),
            "input_structures": os.path.join(args.work_dir, "in"),
            "output_dir": os.path.join(args.work_dir, "out"),
        },
        "command": (
            'python skill/synthesis-report/scripts/run_ds_render.py '
            '--pid <DS 프로세스 ID> --work-dir "%s" '
            '--ps-open "<ds_open.ps1 경로>" --ps-clear "<ds_clear_modals.ps1 경로>"'
            % args.work_dir),
        "manual_alternative": [
            "Discovery Studio Visualizer 에서 File > Open 으로 "
            "structures/M03.sdf 를 연다.",
            "분자를 선택하고 View > Display Style 에서 Ball and Stick 을 고른다.",
            "File > Save As 에서 파일 형식을 PNG 로 하여 저장한다.",
            "M01, M02, M04, M05, M06, M07 에 대해 같은 절차를 반복한다.",
        ],
        "blocks_phase10": False,
        "note": "이 항목이 비어 있어도 Phase 10 통합은 진행할 수 있다. "
                "실제 계산 결과는 모두 확보했다.",
    }
    with open(os.path.join(d, "handoff_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(handoff, fh, ensure_ascii=False, indent=1)

    # ---- report_evidence.json ----
    rows = acc["rows"]
    ev, n = [], 0

    def add(**kw):
        nonlocal n
        n += 1
        kw.setdefault("evidence_id", "P9-E%03d" % n)
        ev.append(kw)

    for v in validation["molecules"]:
        c = v["checks"]
        add(evidence_type="structural_visualization",
            molecule_id=v["molecule_id"], reaction_id=None, route_id=None,
            value=("원자 %s개, 결합 %s개, 좌표 최대 차이 %.2e Å"
                   % (c["atom_count"]["dsv"], c["bond_count"]["dsv"],
                      c["coordinates"]["max_abs_difference_a"])),
            unit=None,
            actual_tool="BIOVIA Discovery Studio Visualizer (DiscoveryScript)",
            method="MOPAC PM7 최적화 SDF 를 읽어 원본과 대조",
            source_file=rel_source("structure_visualization/structure_validation.json"),
            source_locator="molecules[molecule_id=%s]" % v["molecule_id"],
            source_url=None,
            validation_status="verified" if v["all_required_passed"] else "failed",
            interpretation_limits=[
                "구조를 올바르게 읽었다는 확인이지 반응성에 대한 근거가 아니다.",
                "Discovery Studio 는 이 파일의 결합을 방향족으로 다시 인식하지 "
                "않고 SDF 의 Kekule 표기를 유지했다.",
            ])

    for r in rows:
        if r.get("status") != "measured":
            continue
        add(evidence_type="structural_visualization",
            molecule_id=r["molecule_id"], reaction_id=r["reaction_id"],
            route_id=None,
            # 4.0 Å 안에 비결합 중원자가 없는 자리는 거리가 비어 있다.
            # 작은 분자에서 실제로 그렇다. '없음' 으로 적는다. 0 으로
            # 바꾸지 않는다 — 거리가 0 이라는 뜻이 되어 버린다.
            value=("원자 %s(%s): 결합 %s개, 가장 가까운 비결합 중원자 %s, "
                   "4.0 Å 안 비결합 중원자 %s개, 분자 표면적 %s Å^2"
                   % (r["atom_order"], r["element_dsv"], r["bond_count_dsv"],
                      fmt_num(r.get("nearest_nonbonded_heavy_a"), 4, "Å"),
                      r["nonbonded_heavy_within_4.0a"],
                      fmt_num(r.get("molecule_surface_area_dsv_a2"), 2))),
            unit="Å / Å^2",
            actual_tool="BIOVIA Discovery Studio Visualizer "
                        "(CreateDistanceMonitor, Molecule.SurfaceArea)",
            method="MOPAC PM7 대표 입체구조에서 거리와 표면적을 계산",
            source_file=rel_source("structure_visualization/reaction_site_accessibility.csv"),
            source_locator="molecule_id=%s, reaction_id=%s, atom_order=%s"
                           % (r["molecule_id"], r["reaction_id"], r["atom_order"]),
            source_url=None,
            validation_status="verified",
            interpretation_limits=acc["interpretation_limits"])

    add(evidence_type="qualitative_interpretation",
        molecule_id=None, reaction_id=None, route_id=None,
        value="Discovery Studio 가 만든 표면의 이름은 "
              "'Soft Interpolated Charge Surface' 였다.",
        unit=None,
        actual_tool="BIOVIA Discovery Studio Visualizer (CreateSolidSurface)",
        method="프로그램이 붙인 표면 이름을 그대로 기록",
        source_file=rel_source("structure_visualization/analysis/ds_raw_output.json"),
        source_locator="molecules[*].surface.name_from_dsv",
        source_url=None, validation_status="verified",
        interpretation_limits=[
            "이 표면을 용매 접근 가능 표면(SAS)이라고 부르지 않는다.",
            "실제 전하 데이터를 연결하지 않았으므로 정전기 퍼텐셜 표면이라고 "
            "부르지 않는다.",
            "표면 그림만으로 정량적인 접근성 수치를 주장하지 않는다.",
        ])

    with open(os.path.join(d, "report_evidence.json"), "w", encoding="utf-8") as fh:
        json.dump({"phase": 9, "count": len(ev), "evidence": ev},
                  fh, ensure_ascii=False, indent=1)

    # ---- phase9_summary.json ----
    reasons = []
    ok_struct = validation["all_passed"]
    if ok_struct:
        reasons.append("Discovery Studio 를 실제로 실행해 핵심 분자 %d종의 구조를 "
                       "읽고 MOPAC 원본과 모두 일치함을 확인했다."
                       % validation["total_count"])
    reasons.append("반응 자리 %d건의 거리와 표면적을 Discovery Studio 가 계산한 "
                   "값으로 확보했다." % len([r for r in rows
                                           if r.get("status") == "measured"]))
    reasons.append("보고서용 3D 화면 이미지는 클라이언트 화면이 그려져 있어야 "
                   "저장되므로 사용자 조작 항목으로 남겼다.")
    verdict = "CONDITIONAL GO" if ok_struct else "NO-GO"

    summary = {
        "phase": 9,
        "verdict": verdict,
        "verdict_reasons": reasons,
        "technical_implementation": "GO" if ok_struct else "NO-GO",
        "report_image_goal": "CONDITIONAL GO",
        "software": {
            "program": "BIOVIA Discovery Studio Visualizer",
            "version_source": sw["installation"].get("registry"),
            "buildinfo": sw["installation"].get("buildinfo"),
            "interface": "DiscoveryScript (Perl)",
        },
        "scope": {
            "molecules": [t["molecule_id"] for t in manifest["targets"]],
            "reactions": manifest["priority_reactions"],
            "structure_source": "Phase 7 MOPAC PM7 최적화 구조 (재계산하지 않았다)",
            "conformer_note": "Phase 7 이 고른 대표 입체구조 하나만 다뤘다.",
        },
        "structure_validation": {
            "passed": validation["passed_count"],
            "total": validation["total_count"],
            "checks": validation["molecules"][0]["required_checks"]
            if validation["molecules"] else [],
            "coordinates_identical": all(
                m["checks"]["coordinates"]["max_abs_difference_a"] == 0.0
                for m in validation["molecules"] if m.get("checks")),
            "aromaticity_finding": "Discovery Studio 는 SDF 의 Kekule 표기를 "
                                   "유지했고 결합을 방향족으로 다시 인식하지 않았다.",
        },
        "accessibility": {
            "sites_measured": len([r for r in rows if r.get("status") == "measured"]),
            "value_provenance": acc["value_provenance"],
            "derived_note": acc["derived_note"],
        },
        "figures": {
            "generated": [g["figure_id"] for g in figs["generated"]],
            "not_generated": [g["figure_id"] for g in figs["not_generated"]],
        },
        "user_action_required": handoff["status"] == "pending_user_action",
        "preserved": {
            "phase7_verdict_unchanged": p7["verdict"],
            "note": "Phase 1~8 의 결과를 바꾸지 않았다. 경로 순위와 수율 판정, "
                    "문헌 등급에 어떤 점수도 더하지 않았다.",
        },
        "interpretation_limits": acc["interpretation_limits"],
        "structures_kept": kept,
        "evidence_count": len(ev),
    }
    with open(os.path.join(d, "phase9_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)

    print("판정: %s" % verdict)
    for r in reasons:
        print("  - %s" % r)
    print("근거 %d건, 구조 파일 %d개 보존" % (len(ev), len(kept)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
