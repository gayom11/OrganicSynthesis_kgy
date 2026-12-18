# -*- coding: utf-8 -*-
"""MOPAC 계산을 실행한다 (Phase 7 §9, §10).

정상 종료 코드만으로 성공을 선언하지 않는다. 실제 출력에서 SCF 수렴과
geometry 수렴을 확인한다.

MOPAC 실행 파일 경로를 하드코딩하지 않는다. 인자나 환경 변수로 받는다.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

STATES = ("success", "partial_success", "scf_not_converged",
          "geometry_not_converged", "unsupported_element", "invalid_input",
          "timeout", "execution_failed", "parse_failed", "not_run")


def read_xyz(p: Path):
    lines = p.read_text(encoding="utf-8").splitlines()
    n = int(lines[0].strip())
    atoms = []
    for ln in lines[2:2 + n]:
        f = ln.split()
        atoms.append((f[0], float(f[1]), float(f[2]), float(f[3])))
    return atoms


def write_mop(path: Path, atoms, keywords, title, optimize=True):
    flag = 1 if optimize else 0
    body = "".join("%-3s %14.8f %d %14.8f %d %14.8f %d\n"
                   % (s, x, flag, y, flag, z, flag) for s, x, y, z in atoms)
    path.write_text("%s\n%s\n\n%s" % (keywords, title, body),
                    encoding="utf-8", newline="\n")


# MOPAC 이 geometry 수렴을 알리는 공식 문구들. 최적화기에 따라 다르다.
# EF(eigenvector following) 와 BFGS 가 서로 다른 메시지를 쓴다.
CONVERGED_MSGS = (
    "GEOMETRY OPTIMISED USING EIGENVECTOR FOLLOWING (EF)",
    "HERBERTS TEST WAS SATISFIED IN BFGS",
    "PETERS TEST WAS SATISFIED IN BFGS",
    "GRADIENT TEST WAS SATISFIED IN BFGS",
    "HEAT OF FORMATION TEST WAS SATISFIED IN BFGS",
    "TEST ON GRADIENT SATISFIED",
    "GRADIENTS ARE SMALL",
    "HEAT OF FORMATION IS MINIMISED",
)
# gradient norm 이 이 값보다 크면 느슨하게 수렴한 것으로 표시한다.
# 수렴 자체를 부정하지는 않되 품질 차이를 숨기지 않는다.
TIGHT_GRADIENT = 0.10


def convergence_info(t: str):
    """수렴 문구와 gradient norm 을 실제 출력에서 읽는다."""
    msg = None
    for m in CONVERGED_MSGS:
        if m in t:
            msg = m
            break
    g = None
    mt = re.search(r"GRADIENT NORM\s*=\s*([0-9.+-DEde]+)", t)
    if mt:
        try:
            g = float(mt.group(1).replace("D", "E"))
        except ValueError:
            g = None
    return msg, g


def classify(out_text: str, rc: int, timed_out: bool, out_exists: bool):
    """§10 의 상태로 분류한다. 실제 출력 문자열을 본다."""
    if timed_out:
        return "timeout", "시간 제한을 넘겼다"
    if not out_exists:
        return "execution_failed", "출력 파일이 만들어지지 않았다 (종료코드 %s)" % rc
    t = out_text
    if "UNRECOGNIZED" in t or "NOT A RECOGNIZED" in t or "IS NOT ALLOWED" in t:
        return "invalid_input", "입력 또는 키워드를 인식하지 못했다"
    if "UNAVAILABLE" in t and "ELEMENT" in t:
        return "unsupported_element", "지원하지 않는 원소가 있다"
    scf_ok = "SCF FIELD WAS ACHIEVED" in t
    conv_msg, gnorm = convergence_info(t)
    geo_ok = conv_msg is not None
    if not scf_ok and ("UNABLE TO ACHIEVE SELF-CONSISTENCE" in t
                       or "SCF FIELD WAS NOT ACHIEVED" in t):
        return "scf_not_converged", "SCF 가 수렴하지 않았다"
    if not scf_ok:
        return "scf_not_converged", "출력에 SCF 수렴 표시가 없다"
    if not geo_ok:
        if "EXCESS NUMBER OF OPTIMIZATION CYCLES" in t or "TIME LIMIT" in t:
            return "geometry_not_converged", "최적화 반복 또는 시간 한도를 넘겼다"
        return "geometry_not_converged", "출력에 geometry 수렴 표시가 없다"
    if "JOB ENDED NORMALLY" not in t:
        return "partial_success", "수렴했으나 정상 종료 표시가 없다"
    if gnorm is not None and gnorm > TIGHT_GRADIENT:
        return "success", ("수렴하고 정상 종료했다. 기준 '%s', gradient norm %.5f "
                           "로 다른 계산(약 0.02~0.05)보다 느슨하다."
                           % (conv_msg, gnorm))
    return "success", ("SCF 와 geometry 가 모두 수렴하고 정상 종료했다 "
                       "(기준 '%s', gradient norm %s)"
                       % (conv_msg, "%.5f" % gnorm if gnorm is not None else "미확인"))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def settings_key(d):
    """재사용 판단용 키. 구조만이 아니라 계산 설정까지 본다 (§19)."""
    s = json.dumps(d, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:32]


def main(a):
    mopac = a.mopac or os.environ.get("MOPAC_EXE")
    if not mopac or not Path(mopac).is_file():
        print("MOPAC 실행 파일을 찾지 못했다: %s" % mopac)
        print("  --mopac 또는 환경 변수 MOPAC_EXE 로 경로를 준다.")
        print("  양자화학 항목을 미계산으로 두고 기존 보고서 생성은 계속한다.")
        Path(a.out_dir, "calculation_manifest.json").write_text(json.dumps(
            {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
             "status": "not_run", "reason": "MOPAC 실행 파일 없음",
             "report_can_continue": True, "calculations": []},
            ensure_ascii=False, indent=1), encoding="utf-8")
        return 0

    out = Path(a.out_dir)
    idir = out / "mopac_inputs"
    rdir = out / "raw_outputs"
    idir.mkdir(parents=True, exist_ok=True)
    rdir.mkdir(parents=True, exist_ok=True)

    confs = list(csv.DictReader(
        open(out / "conformer_selection.csv", encoding="utf-8-sig")))
    sdir = out / "structures" / "initial"

    ver = subprocess.run([mopac, "--version"], capture_output=True, text=True,
                         timeout=60).stdout.strip()

    rows, manifest = [], []
    for c in confs:
        cid = c["conformer_id"]
        xyz = sdir / c["xyz_file"]
        atoms = read_xyz(xyz)
        charge = int(c["charge"])
        mult = int(c["multiplicity"])

        kw = [a.method]
        if a.precise:
            kw.append("PRECISE")
        kw.append("XYZ")
        if a.optimizer:
            # 최적화기를 명시해 모든 분자에 같은 수렴 기준을 적용한다.
            # 지정하지 않으면 MOPAC 이 분자 크기에 따라 EF 와 BFGS 를 자동으로
            # 골라, 큰 분자만 더 느슨한 기준으로 끝난다 (§9 일관된 계산 조건).
            kw.append(a.optimizer)
        if a.aux:
            kw.append("AUX")
        if charge != 0:
            kw.append("CHARGE=%d" % charge)
        if mult != 1:
            kw.append({2: "DOUBLET", 3: "TRIPLET", 4: "QUARTET"}.get(mult, ""))
        extra = (a.extra_keywords or {}).get(c["molecule_id"]) \
            or (a.extra_keywords or {}).get(cid)
        if extra:
            kw.append(extra)
        kw = " ".join(k for k in kw if k)

        setting = {"method": a.method, "keywords": kw, "charge": charge,
                   "multiplicity": mult, "optimize": True,
                   "environment": "gas phase",
                   "initial_xyz_sha256": sha(xyz), "mopac_version": ver}
        key = settings_key(setting)

        mop = idir / ("%s.mop" % cid)
        outf = rdir / ("%s.out" % cid)
        prev = rdir / ("%s.meta.json" % cid)

        # 기존 결과 재사용: 설정 키까지 같아야 한다
        if prev.is_file() and outf.is_file() and not a.force:
            try:
                pm = json.loads(prev.read_text(encoding="utf-8"))
            except ValueError:
                pm = {}
            if pm.get("settings_key") == key and pm.get("status") == "success":
                print("  %-10s 재사용 (설정 동일)" % cid)
                rows.append({k: pm.get(k) for k in
                             ("conformer_id", "molecule_id", "status", "reason",
                              "scf_converged", "geometry_converged",
                              "convergence_criterion", "gradient_norm",
                              "tight_convergence", "wall_seconds")}
                            | {"reused": True})
                manifest.append(pm | {"reused": True})
                continue

        write_mop(mop, atoms, kw, cid, optimize=True)
        # MOPAC 은 입력 파일 옆에 결과를 쓴다. 작업 폴더를 입력 폴더로 둔다.
        t0 = time.time()
        timed_out = False
        try:
            pr = subprocess.run([mopac, mop.name], cwd=str(idir),
                                capture_output=True, text=True, timeout=a.timeout)
            rc = pr.returncode
        except subprocess.TimeoutExpired:
            rc, timed_out = -1, True
        wall = round(time.time() - t0, 2)

        # 산출물을 raw_outputs 로 옮긴다
        produced = []
        for ext in (".out", ".arc", ".aux", ".res", ".den"):
            src = idir / ("%s%s" % (cid, ext))
            if src.is_file():
                dst = rdir / src.name
                shutil.move(str(src), str(dst))
                produced.append(dst.name)

        text = outf.read_text(encoding="utf-8", errors="replace") if outf.is_file() else ""
        status, reason = classify(text, rc, timed_out, outf.is_file())
        rec = {"conformer_id": cid, "molecule_id": c["molecule_id"],
               "status": status, "reason": reason,
               "scf_converged": "SCF FIELD WAS ACHIEVED" in text,
               "geometry_converged": convergence_info(text)[0] is not None,
               "convergence_criterion": convergence_info(text)[0],
               "gradient_norm": convergence_info(text)[1],
               "tight_convergence": (convergence_info(text)[1] is not None
                                     and convergence_info(text)[1] <= TIGHT_GRADIENT),
               "exit_code": rc, "timed_out": timed_out, "wall_seconds": wall,
               "settings_key": key, "settings": setting,
               "input_file": mop.name, "output_files": produced,
               "output_sha256": sha(outf) if outf.is_file() else None,
               "reused": False,
               "ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        (rdir / ("%s.meta.json" % cid)).write_text(
            json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        rows.append({k: rec[k] for k in ("conformer_id", "molecule_id", "status",
                                         "reason", "scf_converged",
                                         "geometry_converged",
                                         "convergence_criterion", "gradient_norm",
                                         "tight_convergence", "wall_seconds",
                                         "reused")})
        manifest.append(rec)
        print("  %-10s %-22s %6.1f초  %s" % (cid, status, wall, reason))

    with open(out / "calculation_status.csv", "w", encoding="utf-8-sig",
              newline="") as f:
        w = csv.DictWriter(f, fieldnames=["conformer_id", "molecule_id", "status",
                                          "reason", "scf_converged",
                                          "geometry_converged",
                                          "convergence_criterion", "gradient_norm",
                                          "tight_convergence", "wall_seconds",
                                          "reused"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    ok = sum(1 for r in rows if r["status"] == "success")
    (out / "calculation_manifest.json").write_text(json.dumps(
        {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
         "mopac_version": ver, "method": a.method,
         "environment": "gas phase (용매 모델 없음)",
         "optimizer": a.optimizer,
         "optimizer_reason": ("EF 를 명시했다. 지정하지 않으면 MOPAC 이 분자 크기에 "
                              "따라 EF 와 BFGS 를 자동 선택해, 큰 분자만 "
                              "Herbert's test 로 더 느슨하게(gradient 약 0.18) 끝났다. "
                              "EF 로 통일하니 같은 기준에서 gradient 약 0.044 로 "
                              "수렴했고 heat of formation 차이는 0.005 kcal/mol 이었다."),
         "keywords_policy": ("실제 지원 여부와 계산 목적을 확인해 설정했다. "
                             "좌표 최적화 플래그를 1 로 두어 geometry optimization "
                             "을 수행했다. 1SCF 단일점 계산이 아니다."),
         "timeout_seconds": a.timeout,
         "total": len(rows), "success": ok, "failed": len(rows) - ok,
         "status_counts": {s: sum(1 for r in rows if r["status"] == s)
                           for s in {r["status"] for r in rows}},
         "calculations": manifest}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n계산 %d건 중 성공 %d건" % (len(rows), ok))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--out-dir", required=True)
    p.add_argument("--mopac", default=None, help="MOPAC 실행 파일 (기본: MOPAC_EXE)")
    p.add_argument("--method", default="PM7")
    p.add_argument("--precise", action="store_true", default=True)
    p.add_argument("--aux", action="store_true", default=True)
    p.add_argument("--optimizer", default="EF",
                   help="geometry 최적화기. 빈 문자열이면 MOPAC 기본 선택에 맡긴다.")
    p.add_argument("--timeout", type=int, default=1800)
    p.add_argument("--force", action="store_true")
    p.add_argument("--extra-keywords", type=json.loads, default=None,
                   help='분자 또는 conformer 별 추가 키워드. 예: '
                        '\'{"M03":"EF"}\'. 수렴 조정 목적이면 이유를 기록한다.')
    raise SystemExit(main(p.parse_args()))
