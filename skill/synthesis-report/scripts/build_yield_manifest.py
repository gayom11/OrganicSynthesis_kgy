# -*- coding: utf-8 -*-
"""수율 모델 추론 실행 기록(yield_inference_manifest.json)을 만든다.

왜 있나
-------
이 파일은 verify_phase4.py 와 build_phase4_package.py 가 읽는다. 그런데
만드는 코드가 프로젝트 어디에도 없었다. 보티옥세틴 것은 Phase 4 를 돌리던
2026-12-15 21:23 에 손으로 만들어졌고, 그 절차가 Skill 에 남지 않았다.
그래서 새 물질로 돌리면 verify 단계가 FileNotFoundError 로 죽는다.
아세트아미노펜으로 전 과정을 돌려 보다 찾았다.

무엇을 하나
-----------
raw_model_outputs 폴더에 실제로 떨어진 출력 파일만 훑어서 모은다. 각
파일이 스스로 적어 둔 label, model, count, elapsed_seconds,
inference_config, generated_at 을 그대로 옮기고 sha256 을 계산한다.
없는 실행은 적지 않는다. 값을 추정하거나 채워 넣지 않는다.
"""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from datetime import datetime, timezone


def load(path):
    with io.open(path, encoding="utf-8") as fh:
        return json.load(fh)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def model_id_of(m):
    """모델 항목은 문자열일 수도 사전일 수도 있다.

    ReactionT5 쪽은 model_id 를, Yield-BERT 쪽은 model_name 을 쓴다.
    둘 다 받는다.
    """
    if isinstance(m, dict):
        return (m.get("model_id") or m.get("model_name") or m.get("id")
                or m.get("name"))
    return m


def checkpoint_of(d):
    """체크포인트는 최상위에 있기도 하고 model 안에 있기도 하다."""
    if d.get("checkpoint"):
        return d["checkpoint"]
    m = d.get("model")
    if isinstance(m, dict):
        v = m.get("checkpoint") or m.get("checkpoint_name")
        if isinstance(v, dict):
            return v.get("name") or v.get("id")
        return v
    return None


def probe_environment(python_exe):
    """모델을 돌린 해석기에 직접 판 번호를 물어본다.

    손으로 적지 않는다. 물어볼 수 없으면 없다고 적는다.
    """
    if not python_exe or not os.path.isfile(python_exe):
        return None
    code = ("import sys;v=[];\n"
            "v.append('Python %d.%d.%d' % sys.version_info[:3])\n"
            "try:\n"
            " import torch;v.append('torch '+torch.__version__)\n"
            "except Exception: pass\n"
            "try:\n"
            " import transformers;v.append('transformers '"
            "+transformers.__version__)\n"
            "except Exception: pass\n"
            "print(', '.join(v))")
    try:
        r = subprocess.run([python_exe, "-c", code], capture_output=True,
                           text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    # 환경 이름은 micromamba 의 envs/<이름>/python.exe 꼴에서 읽는다.
    parts = Path(python_exe).parts
    name = parts[parts.index("envs") + 1] if "envs" in parts else None
    vers = r.stdout.strip()
    return ("micromamba %s (%s)" % (name, vers)) if name else vers


def entry(root, rel):
    """출력 파일 하나를 실행 기록 한 줄로 바꾼다."""
    path = os.path.join(root, rel)
    try:
        d = load(path)
    except (ValueError, OSError):
        return None
    if not isinstance(d, dict):
        return None
    return {
        "output_file": rel.replace(os.sep, "/"),
        "sha256": sha256(path),
        "label": d.get("label"),
        "model": model_id_of(d.get("model")),
        "checkpoint": checkpoint_of(d),
        "count": d.get("count"),
        "elapsed_seconds": d.get("elapsed_seconds"),
        "inference_config": d.get("inference_config"),
        "generated_at": d.get("generated_at"),
    }


def environment_note(yield_dir, python_exe=None):
    """실행 환경을 적는다. 해석기에 직접 묻고, 안 되면 기록을 본다."""
    probed = probe_environment(python_exe)
    if probed:
        return probed
    p = os.path.join(yield_dir, "manifests", "model_versions.json")
    if os.path.isfile(p):
        try:
            mv = load(p)
        except (ValueError, OSError):
            mv = None
        if isinstance(mv, dict):
            for key in ("environment", "env", "environment_note"):
                if mv.get(key):
                    return mv[key]
    return "기록 없음 — model_versions.json 에 환경 항목이 없다"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--yield-dir", required=True,
                    help="yield_prediction 폴더")
    ap.add_argument("--raw-subdir", default="raw_model_outputs")
    ap.add_argument("--model-python", default=None,
                    help="모델을 돌린 Python. 판 번호를 직접 물어본다")
    ap.add_argument("--output", default=None,
                    help="기본값: <yield-dir>/manifests/"
                         "yield_inference_manifest.json")
    args = ap.parse_args(argv)

    raw_root = os.path.join(args.yield_dir, args.raw_subdir)
    if not os.path.isdir(raw_root):
        sys.stderr.write("원시 출력 폴더가 없다: %s\n" % raw_root)
        return 2

    rels = []
    for base, _dirs, files in os.walk(raw_root):
        for f in sorted(files):
            if f.endswith(".json"):
                rels.append(os.path.relpath(os.path.join(base, f),
                                            args.yield_dir))
    rels.sort()

    runs = []
    skipped = []
    for rel in rels:
        e = entry(args.yield_dir, rel)
        if e is None:
            skipped.append(rel.replace(os.sep, "/"))
        else:
            runs.append(e)

    calls = sum(r["count"] for r in runs if isinstance(r["count"], int))
    man = {
        "generated_at": datetime.now(timezone.utc).isoformat(
            timespec="seconds"),
        "note": ("수율 모델 추론 실행 기록이다. raw_model_outputs 에 실제로 "
                 "남은 출력 파일만 모았다. 돌지 않은 실행은 적지 않는다."),
        "total_runs": len(runs),
        "total_model_calls": calls,
        "device": next((r["inference_config"].get("device")
                        for r in runs
                        if isinstance(r.get("inference_config"), dict)
                        and r["inference_config"].get("device")), None),
        "environment": environment_note(args.yield_dir,
                                        args.model_python),
        "runs": runs,
    }
    if skipped:
        man["skipped_files"] = skipped
        man["skipped_note"] = ("사전 꼴이 아니거나 읽을 수 없어 실행 기록으로 "
                               "옮기지 못한 파일이다. 지우지 않고 남겨 둔다.")

    out = args.output or os.path.join(args.yield_dir, "manifests",
                                      "yield_inference_manifest.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with io.open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print("실행 기록 %d건, 모델 호출 %d회 -> %s"
          % (len(runs), calls, out))
    if skipped:
        print("  옮기지 못한 파일 %d개" % len(skipped))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
