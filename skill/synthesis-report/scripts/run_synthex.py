# -*- coding: utf-8 -*-
"""SynthEx 범용 실행기 (Phase 6 §14, §16).

어떤 물질에도 쓸 수 있다. 대상 구조를 하드코딩하지 않는다.
API 키와 사용자별 절대 경로를 소스에 적지 않는다. 전부 환경 변수나 인자로 받는다.

실패하더라도 전체 파이프라인을 멈추지 않는다. 실패 상태를 분류해 기록하고,
호출한 쪽이 기존 AiZynthFinder 결과로 계속 진행할 수 있게 한다 (§16).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

# §16 이 정한 실패 상태
STATES = ("missing_api_key", "authentication_failed", "quota_exceeded",
          "unsupported_model", "network_unavailable", "dependency_error",
          "inference_failed", "invalid_output", "success")

# 오류 메시지를 실패 상태로 분류하는 규칙. 위에서부터 먼저 맞는 것을 쓴다.
_CLASSIFY = [
    ("authentication_failed", r"API key not valid|invalid.{0,20}api key|PERMISSION_DENIED|"
                              r"UNAUTHENTICATED|401|403"),
    ("quota_exceeded",        r"RESOURCE_EXHAUSTED|quota|rate limit|429"),
    ("unsupported_model",     r"not found.{0,30}model|model.{0,30}not found|"
                              r"NOT_FOUND|unsupported model|404"),
    ("network_unavailable",   r"ConnectionError|Temporary failure in name resolution|"
                              r"getaddrinfo|Network is unreachable|timed? out"),
    ("dependency_error",      r"ModuleNotFoundError|ImportError|No module named"),
    ("invalid_output",        r"digest mismatch|ValidationError|JSONDecodeError|"
                              r"invalid .*json"),
]


# 서비스 쪽 일시적 용량 부족. §16 의 상태 목록에는 별도 항목이 없으므로
# inference_failed 로 분류하되 재시도 가능하다는 사실을 따로 기록한다.
_TRANSIENT = r"503|UNAVAILABLE|high demand|overloaded|try again later|temporarily"


def is_transient(text: str) -> bool:
    return bool(re.search(_TRANSIENT, text, re.I))


def classify(text: str) -> str:
    # 일시적 서비스 오류를 할당량 초과나 인증 실패로 오진하지 않는다.
    if is_transient(text) and not re.search(r"RESOURCE_EXHAUSTED|API key", text, re.I):
        return "inference_failed"
    for state, pattern in _CLASSIFY:
        if re.search(pattern, text, re.I):
            return state
    return "inference_failed"


def scrub(text: str, secrets) -> str:
    """로그와 결과에서 비밀값을 지운다 (§6, §16)."""
    for s in secrets:
        if s:
            text = text.replace(s, "<REDACTED>")
    # 혹시 남은 Google API 키 형태도 지운다
    return re.sub(r"AIza[0-9A-Za-z_\-]{20,}", "<REDACTED>", text)


def preflight(repo: Path, config: Path, key_env: str):
    """호출 전에 확인할 수 있는 것은 전부 확인한다. 유료 호출 전에 막는다."""
    problems = []
    if not repo.is_dir():
        problems.append(("dependency_error", "저장소를 찾을 수 없다: %s" % repo))
        return problems
    if not (repo / config).is_file():
        problems.append(("dependency_error", "설정 파일이 없다: %s" % (repo / config)))
    if not (repo / ".venv").is_dir():
        problems.append(("dependency_error",
                         "가상환경이 없다. 'uv sync --frozen --extra manuscript' 가 필요하다."))
    if not os.environ.get(key_env) and not (repo / ".env").is_file():
        problems.append(("missing_api_key",
                         "%s 가 설정되지 않았고 .env 도 없다. "
                         ".env 를 만들고 %s=<키> 를 넣는다." % (key_env, key_env)))
    return problems


def run(a):
    repo = Path(a.repo).resolve()
    out = Path(a.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for sub in ("raw", "logs"):
        (out / sub).mkdir(exist_ok=True)
    secrets = [os.environ.get(a.key_env, "")]
    env_file = repo / ".env"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith(a.key_env + "=") and line.split("=", 1)[1].strip():
                secrets.append(line.split("=", 1)[1].strip())

    meta = dict(
        tool="SynthEx", target_id=a.target_id, target_smiles=a.target,
        model=a.model, config=a.config,
        repo_commit=None, started_at=None, finished_at=None,
        duration_seconds=None, status=None, exit_code=None,
        run_dir=None, reused_existing=False,
        adapter_used=bool(a.adapter), command=None, failure=None)

    # 커밋 기록
    try:
        meta["repo_commit"] = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=30).stdout.strip() or None
    except Exception:
        pass

    run_dir = repo / a.run_subdir / a.target_id

    # 기존 결과 재사용 (§14).
    # 완료되지 않은 실행을 성공으로 기록하지 않는다 (§16).
    if run_dir.is_dir() and (run_dir / "manifest.json").is_file() and not a.force:
        try:
            m = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        except ValueError:
            m = {}
        meta["completed_stages"] = m.get("completed_stages")
        meta["run_status"] = m.get("status")
        meta["llm_usage"] = m.get("llm_usage")
        meta["stage_durations_seconds"] = m.get("stage_durations_seconds")
        meta["code_revision"] = m.get("code_revision")
        meta["reused_existing"] = True
        meta["run_dir"] = str(run_dir)
        print("기존 실행 결과를 재사용한다: %s" % run_dir)
        print("  다시 호출하려면 --force. 유료 API 를 불필요하게 반복 호출하지 않는다.")
        if m.get("status") == "complete":
            meta["status"] = "success"
            print("  실행 상태: complete")
        else:
            f = m.get("failure") or {}
            msg = scrub(str(f.get("message") or ""), secrets)
            state = classify(msg) if msg else "inference_failed"
            transient = is_transient(msg)
            meta["status"] = state
            meta["failure"] = dict(
                stage=f.get("stage"), state=state,
                transient=transient, retryable=transient,
                message=msg[-2000:],
                completed_stages=m.get("completed_stages"),
                user_action=("제공자 쪽 일시적 용량 부족이다. --resume 으로 완료된 "
                             "단계를 재사용하며 다시 시도한다."
                             if transient else _user_action(state, a.key_env)),
                report_can_continue=True,
                report_note="SynthEx 없이 기존 AiZynthFinder 결과로 보고서 생성을 계속한다.")
            print("  실행 상태: %s (완료 단계 %s) -> %s"
                  % (m.get("status"), m.get("completed_stages"), state))
        _save(out, meta, run_dir, secrets)
        return 0

    problems = preflight(repo, Path(a.config), a.key_env)
    if problems:
        state, msg = problems[0]
        meta.update(status=state, failure=dict(
            stage="preflight", state=state, message=msg,
            all_problems=[dict(state=s, message=m) for s, m in problems],
            user_action=_user_action(state, a.key_env),
            report_can_continue=True,
            report_note="SynthEx 없이 기존 AiZynthFinder 결과로 보고서 생성을 계속한다."))
        print("실행 전 점검 실패 [%s]: %s" % (state, msg))
        _save(out, meta, None, secrets)
        return 0 if a.allow_failure else 1

    cmd = [str(a.uv), "run", "--no-sync", "--env-file", ".env"]
    if a.adapter:
        cmd += ["python", str(Path(a.adapter).resolve()), "--"]
    else:
        cmd += ["synthex"]
    cmd += ["plan", a.target, "--target-id", a.target_id,
            "--config", a.config, "--output", str(Path(a.run_subdir) / a.target_id)]
    if a.model:
        cmd += ["--model", a.model]
    if a.resume:
        cmd += ["--resume"]
    if a.strategy_count:
        cmd += ["--strategy-count", str(a.strategy_count)]
    meta["command"] = " ".join(cmd[:4] + ["..."])  # 전체 경로는 기록하지 않는다

    t0 = time.time()
    meta["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print("SynthEx 실행: target=%s model=%s" % (a.target_id, a.model))
    proc = subprocess.run(cmd, cwd=str(repo), capture_output=True, text=True,
                          timeout=a.timeout)
    meta["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    meta["duration_seconds"] = round(time.time() - t0, 1)
    meta["exit_code"] = proc.returncode

    log = scrub((proc.stdout or "") + "\n" + (proc.stderr or ""), secrets)
    (out / "logs" / "synthex_run.log").write_text(log, encoding="utf-8")

    # 단계별 완료 상황을 기록한다. 부분 완료를 성공으로 쓰지 않는다.
    mf = run_dir / "manifest.json"
    if mf.is_file():
        try:
            m = json.loads(mf.read_text(encoding="utf-8"))
            meta["completed_stages"] = m.get("completed_stages")
            meta["run_status"] = m.get("status")
            meta["llm_usage"] = m.get("llm_usage")
            meta["stage_durations_seconds"] = m.get("stage_durations_seconds")
            meta["code_revision"] = m.get("code_revision")
        except ValueError:
            pass

    if proc.returncode == 0 and mf.is_file() and meta.get("run_status") == "complete":
        meta.update(status="success", run_dir=str(run_dir))
        print("성공 (%.1f초). 결과: %s" % (meta["duration_seconds"], run_dir))
    else:
        state = classify(log)
        transient = is_transient(log)
        meta.update(status=state, failure=dict(
            stage="inference", state=state,
            transient=transient,
            retryable=transient,
            message=scrub(log, secrets)[-2000:],
            user_action=("제공자 쪽 일시적 용량 부족이다. --resume 으로 완료된 단계를 "
                         "재사용하며 다시 시도한다."
                         if transient else _user_action(state, a.key_env)),
            report_can_continue=True,
            report_note="SynthEx 없이 기존 AiZynthFinder 결과로 보고서 생성을 계속한다."))
        print("실패 [%s] (종료코드 %s)" % (state, proc.returncode))

    _save(out, meta, run_dir if meta["status"] == "success" else None, secrets)
    return 0 if (meta["status"] == "success" or a.allow_failure) else 1


def _user_action(state, key_env):
    return {
        "missing_api_key": "%s 를 환경 변수 또는 저장소의 .env 에 설정한다. "
                           "키 값을 저장소나 로그에 기록하지 않는다." % key_env,
        "authentication_failed": "키가 유효한지, 해당 모델 접근 권한이 있는지 확인한다.",
        "quota_exceeded": "할당량 또는 요금제를 확인하고 잠시 후 다시 시도한다.",
        "unsupported_model": "--model 로 지정한 이름이 제공자가 지원하는 모델인지 확인한다.",
        "network_unavailable": "네트워크 연결을 확인한다.",
        "dependency_error": "'uv sync --python 3.11 --frozen --extra manuscript' 로 "
                            "환경을 설치한다.",
        "invalid_output": "출력 형식이 예상과 다르다. 플랫폼 어댑터가 필요한지 확인한다.",
        "inference_failed": "로그의 실제 오류 메시지를 확인한다.",
    }.get(state, "로그를 확인한다.")


def _save(out: Path, meta, run_dir, secrets):
    (out / "raw" / "execution_metadata.json").write_text(
        scrub(json.dumps(meta, ensure_ascii=False, indent=1), secrets), encoding="utf-8")
    if run_dir and Path(run_dir).is_dir():
        # 디렉터리를 지우고 다시 만들지 않는다. OneDrive 같은 동기화 폴더에서
        # rmtree 가 PermissionError 로 실패한다. 파일 단위로 덮어쓴다.
        src = Path(run_dir)
        dest = out / "raw" / "synthex_run"
        dest.mkdir(parents=True, exist_ok=True)
        copied = 0
        for sp in src.rglob("*"):
            if not sp.is_file():
                continue
            dp = dest / sp.relative_to(src)
            dp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(sp, dp)
            # 비밀값이 섞여 있으면 지운다
            try:
                t = dp.read_text(encoding="utf-8")
                c = scrub(t, secrets)
                if c != t:
                    dp.write_text(c, encoding="utf-8", newline="")
            except (UnicodeDecodeError, OSError):
                pass
            copied += 1
        # 원본에 없는데 보존본에만 남은 파일은 알린다. 조용히 지우지 않는다.
        extra = [str(dp.relative_to(dest)) for dp in dest.rglob("*")
                 if dp.is_file() and not (src / dp.relative_to(dest)).is_file()]
        if extra:
            print("  주의: 이전 실행에서 남은 파일 %s" % ", ".join(extra))
        print("  원본 출력 보존: %s (%d개 파일)" % (dest, copied))


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="SynthEx 범용 실행기")
    p.add_argument("--target", required=True, help="대상 SMILES")
    p.add_argument("--target-id", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--repo", default=os.environ.get("SYNTHEX_REPO"),
                   help="SynthEx 저장소 경로 (기본: 환경 변수 SYNTHEX_REPO)")
    p.add_argument("--uv", default=os.environ.get("SYNTHEX_UV", "uv"))
    p.add_argument("--config", default="configs/synthex.manuscript.yml")
    p.add_argument("--model", default=None)
    p.add_argument("--strategy-count", type=int, default=None)
    p.add_argument("--run-subdir", default="runs")
    p.add_argument("--adapter", default=None, help="플랫폼 어댑터 스크립트 경로")
    p.add_argument("--key-env", default="GEMINI_API_KEY")
    p.add_argument("--timeout", type=int, default=7200)
    p.add_argument("--force", action="store_true", help="기존 결과가 있어도 다시 호출")
    p.add_argument("--resume", action="store_true",
                   help="완료된 단계를 재사용하고 실패한 단계부터 이어서 실행한다. "
                        "일시적 서비스 오류 뒤 불필요한 재호출을 막는다.")
    p.add_argument("--allow-failure", action="store_true", default=True,
                   help="실패해도 0 으로 종료한다 (파이프라인 중단 방지)")
    a = p.parse_args(argv)
    if not a.repo:
        p.error("--repo 또는 환경 변수 SYNTHEX_REPO 가 필요하다")
    return run(a)


if __name__ == "__main__":
    raise SystemExit(main())
