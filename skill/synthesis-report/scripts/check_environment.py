#!/usr/bin/env python
"""개발 환경을 조사해 구조화된 JSON으로 저장한다. 표준 라이브러리만 사용한다.

운영체제, CPU, RAM, GPU, CUDA, 디스크, Python, conda/micromamba, pip, Git, Docker, WSL,
모델별 환경 유무, 추가 분석 도구(MOPAC, EPI Suite, Discovery Studio Visualizer),
하네스(OpenCode, Pi, Feynman), Solar Pro4 접근 환경을 확인한다.

읽기만 하며 어떤 설정도 바꾸지 않는다.

사용: python check_environment.py --out results/<이름>/logs/environment.json
"""
import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# 모델별 독립 환경 이름 → 그 환경에서 있어야 하는 모듈
MODEL_ENVS = {
    "core": ["rdkit", "PIL", "matplotlib", "pandas", "docx"],
    "aizynth": ["aizynthfinder", "rdkit"],
    "yieldbert": ["torch", "transformers", "rxnfp"],
    "parrot": ["torch", "transformers"],
    "drfp": ["drfp", "sklearn"],
}
HARNESSES = ["opencode", "pi", "feynman", "claude"]
EXTRA_TOOLS = {
    "mopac": ["mopac", "MOPAC2016.exe", "mopac.exe"],
    "epi_suite": ["epiwin", "EPIWIN.exe", "epiweb"],
    "discovery_studio": ["DiscoveryStudioVisualizer", "BIOVIA"],
}
SOLAR_ENV_KEYS = ["UPSTAGE_API_KEY", "SOLAR_API_KEY", "UPSTAGE_API_BASE", "SOLAR_API_BASE"]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run(cmd, timeout=25):
    """명령을 실행하고 (found, output)을 돌려준다. 실행 파일이 없으면 found=False."""
    exe = cmd[0]
    if shutil.which(exe) is None:
        return False, None
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        return True, {"returncode": p.returncode, "output": out[:4000]}
    except subprocess.TimeoutExpired:
        return True, {"returncode": None, "output": "timeout after %ss" % timeout}
    except OSError as exc:
        return True, {"returncode": None, "output": "%s: %s" % (type(exc).__name__, exc)}


def tool(name, version_cmd):
    found, res = run(version_cmd)
    return {"found": found, "path": shutil.which(name), "probe": res}


def hardware():
    info = {
        "platform": platform.platform(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_cpu_count": os.cpu_count(),
        "hostname_resolves": True,
    }
    try:
        socket.gethostbyname("pubchem.ncbi.nlm.nih.gov")
    except OSError as exc:
        info["hostname_resolves"] = False
        info["dns_error"] = str(exc)
    # 물리 코어와 RAM은 표준 라이브러리로 직접 얻을 수 없어 OS 질의를 쓴다
    if platform.system() == "Windows":
        ps = ("$c=Get-CimInstance Win32_Processor;"
              "$s=Get-CimInstance Win32_ComputerSystem;"
              "$g=Get-CimInstance Win32_VideoController;"
              "[pscustomobject]@{cores=($c.NumberOfCores|Measure-Object -Sum).Sum;"
              "ram_bytes=$s.TotalPhysicalMemory;"
              "gpus=@($g|ForEach-Object{$_.Name})}|ConvertTo-Json -Compress")
        found, res = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], timeout=60)
        if found and res and res["returncode"] == 0:
            try:
                data = json.loads(res["output"])
                gpus = data.get("gpus") or []
                info["physical_cpu_cores"] = data.get("cores")
                info["ram_bytes"] = data.get("ram_bytes")
                info["ram_gb"] = round((data.get("ram_bytes") or 0) / 1024 ** 3, 2)
                info["gpus"] = [gpus] if isinstance(gpus, str) else list(gpus)
            except (ValueError, AttributeError) as exc:
                info["os_query_error"] = str(exc)
    usage = shutil.disk_usage(Path.home().anchor or "/")
    info["disk"] = {"root": Path.home().anchor or "/",
                    "total_gb": round(usage.total / 1024 ** 3, 1),
                    "free_gb": round(usage.free / 1024 ** 3, 1)}
    return info


def gpu_and_cuda(hw):
    gpus = hw.get("gpus", [])
    nvidia_found, nvidia = run(["nvidia-smi",
                                "--query-gpu=name,memory.total,driver_version",
                                "--format=csv,noheader"])
    rocm_found, rocm = run(["rocm-smi", "--showproductname"])
    nvcc_found, nvcc = run(["nvcc", "--version"])
    has_nvidia = bool(nvidia_found and nvidia and nvidia["returncode"] == 0)
    return {
        "detected_display_adapters": gpus,
        "nvidia_smi": {"found": nvidia_found, "probe": nvidia},
        "rocm_smi": {"found": rocm_found, "probe": rocm},
        "nvcc": {"found": nvcc_found, "probe": nvcc},
        "cuda_capable_gpu_present": has_nvidia,
        "inference_device": "cuda" if has_nvidia else "cpu",
        "note": (None if has_nvidia else
                 "CUDA GPU가 없다. 모든 추론을 CPU로 실행한다."),
    }


def micromamba_binary():
    """PATH에 없어도 사용자 로컬 설치본을 찾는다."""
    cand = [shutil.which("micromamba"), shutil.which("mamba"), shutil.which("conda")]
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "micromamba" / "Library" / "bin" / "micromamba.exe"
    if local.exists():
        cand.append(str(local))
    return [c for c in cand if c]


def env_pythons(mamba_root):
    """모델별 환경의 python 실행 파일 경로를 찾는다."""
    found = {}
    if not mamba_root:
        return found
    envs = Path(mamba_root) / "envs"
    for name in MODEL_ENVS:
        for rel in ("python.exe", "bin/python"):
            p = envs / name / rel
            if p.exists():
                found[name] = str(p)
                break
    return found


def probe_env_modules(python_path, modules):
    """해당 환경에서 모듈 import 가능 여부와 버전을 확인한다."""
    code = (
        "import importlib,json\n"
        "mods=%r\n"
        "out={}\n"
        "for m in mods:\n"
        "    try:\n"
        "        mod=importlib.import_module(m)\n"
        "        out[m]=getattr(mod,'__version__',None) or 'imported'\n"
        "    except Exception as e:\n"
        "        out[m]='ERROR: %%s: %%s'%%(type(e).__name__,e)\n"
        "import sys\n"
        "out['_python']=sys.version.split()[0]\n"
        "print(json.dumps(out))\n" % modules)
    try:
        p = subprocess.run([python_path, "-I", "-c", code], capture_output=True, text=True,
                           timeout=180, encoding="utf-8", errors="replace")
        if p.returncode == 0 and p.stdout.strip():
            return json.loads(p.stdout.strip().splitlines()[-1])
        return {"_error": ((p.stderr or p.stdout) or "")[-800:]}
    except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
        return {"_error": "%s: %s" % (type(exc).__name__, exc)}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=None, help="결과 JSON 경로")
    ap.add_argument("--quick", action="store_true", help="모델 환경 모듈 확인을 건너뛴다")
    args = ap.parse_args()

    hw = hardware()
    report = {
        "checked_at": now(),
        "checker_python": {"version": sys.version.split()[0], "executable": sys.executable},
        "hardware": hw,
        "gpu": gpu_and_cuda(hw),
        "tools": {
            "python": tool("python", ["python", "--version"]),
            "pip": tool("pip", ["pip", "--version"]),
            "git": tool("git", ["git", "--version"]),
            "docker": tool("docker", ["docker", "--version"]),
            "docker_daemon": {"probe": run(["docker", "info", "--format", "{{.ServerVersion}}"])[1]},
            "wsl": tool("wsl", ["wsl", "--list", "--quiet"]),
            "node": tool("node", ["node", "--version"]),
        },
        "conda_like": {"candidates": micromamba_binary()},
        "harnesses": {h: {"found": shutil.which(h) is not None, "path": shutil.which(h)}
                      for h in HARNESSES},
        "extra_analysis_tools": {
            key: {"found": any(shutil.which(c) for c in cands),
                  "path": next((shutil.which(c) for c in cands if shutil.which(c)), None),
                  "note": "PATH에서만 찾았다. GUI 전용 설치는 별도 확인이 필요하다."}
            for key, cands in EXTRA_TOOLS.items()},
        "solar_pro4": {
            "env_keys_present": {k: bool(os.environ.get(k)) for k in SOLAR_ENV_KEYS},
            "any_key_present": any(os.environ.get(k) for k in SOLAR_ENV_KEYS),
            "note": "키 값 자체는 기록하지 않는다.",
        },
    }

    root = os.environ.get("MAMBA_ROOT_PREFIX") or str(Path(os.environ.get("LOCALAPPDATA", "")) / "micromamba")
    report["conda_like"]["mamba_root_prefix"] = root
    pys = env_pythons(root)
    model_envs = {}
    for name, mods in MODEL_ENVS.items():
        entry = {"required_modules": mods, "python": pys.get(name),
                 "env_exists": name in pys}
        if entry["env_exists"] and not args.quick:
            probe = probe_env_modules(pys[name], mods)
            entry["modules"] = probe
            entry["ready"] = all(not str(probe.get(m, "ERROR")).startswith("ERROR")
                                 and m in probe for m in mods)
        else:
            entry["ready"] = False
        model_envs[name] = entry
    report["model_environments"] = model_envs

    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
        print("환경 정보 저장:", args.out)
    else:
        print(text)

    g = report["gpu"]
    print("OS %s | 논리 CPU %s | RAM %s GB | 여유 디스크 %s GB"
          % (hw["platform"], hw.get("logical_cpu_count"), hw.get("ram_gb"),
             hw["disk"]["free_gb"]))
    print("추론 장치: %s (CUDA GPU %s)" % (g["inference_device"], g["cuda_capable_gpu_present"]))
    for name, e in model_envs.items():
        print("환경 %-10s 존재 %-5s 준비 %-5s" % (name, e["env_exists"], e["ready"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
