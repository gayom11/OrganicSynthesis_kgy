#!/usr/bin/env python
"""ASKCOS context_recommender 서비스에 경로 단계별 조건 후보를 요청하고 원본을 저장한다.

먼저 /health 와 저장소 README 의 공식 테스트 입력으로 서비스가 정상인지 확인한다.
그 다음에만 목표 물질 경로의 각 단계를 요청한다.

온도는 모델이 켈빈으로 돌려준다. 원본 값을 그대로 저장하고 변환하지 않는다(변환은 후처리에서 한다).
amt 는 단위가 정의되어 있지 않아 해석하지 않는다. score 는 수율이 아니다.
서비스가 없으면 status 를 not_run 으로 남기고 숫자를 만들지 않는다.

사용: python run_askcos.py --dir results/vortioxetine --url http://localhost:9901
"""
import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# 저장소 README 의 공식 예시 입력
OFFICIAL_TEST = {
    "smiles": "CC(=O)O.Fc1ccccc1Nc1cccc2ccccc12>>Cc1c2cccc(F)c2nc2c1ccc1ccccc12",
    "reagents": ["CC(=O)O"],
    "n_conditions": 10,
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def post(url, payload, timeout):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get(url, timeout):
    with urllib.request.urlopen(urllib.request.Request(url), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--url", default="http://localhost:9901")
    ap.add_argument("--model", default="FP", choices=["FP", "GRAPH"])
    ap.add_argument("--n-conditions", type=int, default=3)
    ap.add_argument("--timeout", type=float, default=180.0)
    args = ap.parse_args()

    raw = args.dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    endpoint = "%s/api/v2/condition/%s" % (args.url.rstrip("/"), args.model)
    health_url = "%s/health" % args.url.rstrip("/")

    meta = {"run_id": "askcos-%s" % datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
            "generated_at": now(),
            "repository": "https://gitlab.com/mlpds_mit/askcosv2/context_recommender",
            "endpoint": endpoint, "model": "v2 %s" % args.model,
            "request_fields": ["smiles", "reagents", "n_conditions"],
            "temperature_unit_in_response": "kelvin",
            "interpretation_notes": [
                "temperature 는 켈빈이다. 섭씨는 K - 273.15 로 환산한다.",
                "amt 는 단위가 정의되어 있지 않아 해석하지 않는다.",
                "role 이 REACTANT 인 성분만 반응물이고 나머지에는 역할이 없다.",
                "score 는 시약 점수의 곱이며 수율이 아니다.",
            ]}

    # ---- 서비스 점검 ----
    try:
        meta["health"] = get(health_url, 20)
    except Exception as exc:
        meta["health"] = {"error": "%s: %s" % (type(exc).__name__, exc)}
        meta["service_status"] = "unreachable"
        (raw / "askcos_status.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("ASKCOS 서비스에 닿지 못했다: %s" % meta["health"]["error"], file=sys.stderr)
        print("askcos_raw.json 을 만들지 않았다. 조건 후보를 지어내지 않는다.", file=sys.stderr)
        return 2

    try:
        official = post(endpoint, OFFICIAL_TEST, args.timeout)
        meta["official_test"] = {"request": OFFICIAL_TEST,
                                 "candidate_count": len(official),
                                 "first_candidate": official[0] if official else None,
                                 "status": "ok"}
        print("공식 테스트 입력 통과: 후보 %d개" % len(official))
    except Exception as exc:
        meta["official_test"] = {"request": OFFICIAL_TEST,
                                 "status": "failed",
                                 "error": "%s: %s" % (type(exc).__name__, exc)}
        meta["service_status"] = "health_ok_inference_failed"
        (raw / "askcos_status.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("공식 테스트 입력에서 실패했다: %s" % exc, file=sys.stderr)
        return 3

    # ---- 경로 단계 요청 ----
    steps = json.loads((raw / "route_reactions.json").read_text(encoding="utf-8"))
    steps.sort(key=lambda s: s["forward_step"])
    out, failures = [], 0
    for s in steps:
        payload = {"smiles": s["forward_reaction_smiles"], "reagents": [],
                   "n_conditions": args.n_conditions}
        entry = {"unique_reaction_id": s["unique_reaction_id"],
                 "forward_step": s["forward_step"],
                 "request": payload, "endpoint": endpoint}
        try:
            entry["response"] = post(endpoint, payload, args.timeout)
            entry["status"] = "real_inference"
            print("  %s %d단계: 후보 %d개" % (s["unique_reaction_id"], s["forward_step"],
                                           len(entry["response"])))
        except Exception as exc:
            entry["response"] = None
            entry["status"] = "failed"
            entry["error"] = "%s: %s" % (type(exc).__name__, exc)
            failures += 1
            print("  %s %d단계: 실패 %s" % (s["unique_reaction_id"], s["forward_step"], exc),
                  file=sys.stderr)
        out.append(entry)

    (raw / "askcos_raw.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    meta["service_status"] = "ok" if not failures else "partial"
    meta["step_count"] = len(out)
    meta["failed_step_count"] = failures
    (raw / "askcos_status.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("저장:", raw / "askcos_raw.json")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
