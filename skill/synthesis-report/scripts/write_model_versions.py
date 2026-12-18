#!/usr/bin/env python
"""실제 실행 결과 파일을 읽어 raw/model_versions.json 을 만든다.

실행 여부를 추측하지 않는다. 각 모델의 원본 출력 또는 상태 파일이 있는지 확인하고,
있으면 그 파일에 적힌 버전·체크포인트를 그대로 옮긴다. 없으면 not_run 으로 둔다.

실행 상태: success / partial / failed / not_run
적용 상태: applicable / uncertain / not_applicable / not_evaluated

사용: python write_model_versions.py --dir results/vortioxetine [--config config/models.yaml]
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def read(path):
    p = Path(path)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, type=Path)
    args = ap.parse_args()
    raw = args.dir / "raw"

    aiz = read(raw / "aizynth_summary.json")
    ask_status = read(raw / "askcos_status.json")
    ask_raw = read(raw / "askcos_raw.json")
    par_status = read(raw / "parrot_status.json")
    yb = read(raw / "yieldbert_route_results.json")
    dr = read(raw / "drfp_route_results.json")

    out = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "device": "cpu",
           "status_vocabulary": {
               "execution": ["success", "partial", "failed", "not_run"],
               "applicability": ["applicable", "uncertain", "not_applicable", "not_evaluated"]}}

    env = (aiz or {}).get("environment", {})
    out["aizynthfinder"] = {
        "role": "합성 경로",
        "repository": "https://github.com/MolecularAI/aizynthfinder",
        "version": env.get("aizynthfinder"),
        "rdkit": env.get("rdkit"),
        "onnxruntime": env.get("onnxruntime"),
        "python": env.get("python"),
        "checkpoint": ["uspto_model.onnx", "uspto_templates.csv.gz", "zinc_stock.hdf5"],
        "checkpoint_source": "aizynthfinder download_public_data (Zenodo 7797465 / 7341155, figshare 23086469)",
        "checkpoint_sha256": env.get("data_file_sha256"),
        "training_data": "USPTO 반응 템플릿",
        "command": env.get("command"),
        "run_id": env.get("run_id"),
        "seed": (aiz or {}).get("seed"),
        "execution_status": "success" if aiz else "not_run",
        "applicability_status": "applicable" if aiz else "not_evaluated",
        "executed": bool(aiz),
    }

    sx = read(raw / "synthex_status.json")
    out["synthex"] = {
        "role": "합성 경로",
        "repository": "https://github.com/schwallergroup/synthex/tree/submission",
        "commit": (sx or {}).get("commit", "e4ff392ef0e9bdd58799922444901d6e76e5e6fd"),
        "branch": "submission",
        "requires_external_llm": True,
        "external_llm": (sx or {}).get("external_llm"),
        "installation_check": (sx or {}).get("installation_check", {}).get("status", "not_run"),
        "installation_check_meaning": (sx or {}).get("installation_check", {}).get("meaning"),
        "run_id": (sx or {}).get("run_id"),
        "execution_status": (sx or {}).get("execution_status", "not_run"),
        "applicability_status": "not_evaluated",
        "executed": False,
        "not_run_reason": (sx or {}).get("target_inference", {}).get(
            "reason",
            "새 목표 물질의 경로 생성에 외부 LLM API 키와 호출 비용이 필요하다. "
            "오프라인 데모의 응답은 시뮬레이션이라 실제 예측으로 쓰지 않는다."),
    }

    ask_ok = bool(ask_raw) and all(e.get("status") == "real_inference" for e in ask_raw)
    out["askcos_context_recommender"] = {
        "role": "합성 조건",
        "repository": "https://gitlab.com/mlpds_mit/askcosv2/context_recommender",
        "commit": "d3422bf7681d6dd62abec214ac2ddbb319d6031f",
        "model": (ask_status or {}).get("model"),
        "endpoint": (ask_status or {}).get("endpoint"),
        "request_fields": ["smiles", "reagents", "n_conditions"],
        "temperature_unit": "kelvin",
        "official_test_status": (ask_status or {}).get("official_test", {}).get("status"),
        "run_id": (ask_status or {}).get("run_id"),
        "execution_status": ("success" if ask_ok else
                             ("partial" if ask_raw else
                              (ask_status or {}).get("service_status", "not_run"))),
        "applicability_status": "applicable" if ask_ok else "not_evaluated",
        "executed": bool(ask_raw),
    }

    out["parrot"] = {
        "role": "합성 조건",
        "repository": "https://github.com/wangxr0526/Parrot",
        "commit": "0fb2325567e21011589641544e32427c8244e2a9",
        "checkpoint": (par_status or {}).get("checkpoint"),
        "config": (par_status or {}).get("config"),
        "predicts_temperature": (par_status or {}).get("predicts_temperature"),
        "run_id": (par_status or {}).get("run_id"),
        "command": (par_status or {}).get("command"),
        "windows_adaptation": (par_status or {}).get("staging_reason"),
        "execution_status": (par_status or {}).get("status", "not_run"),
        "applicability_status": ("applicable" if (par_status or {}).get("status") == "success"
                                 else "not_evaluated"),
        "executed": bool(par_status and par_status.get("status") in ("success", "partial")),
    }

    yb_apply = (yb or {}).get("applicable_route_step_count")
    out["yield_bert"] = {
        "role": "산출율",
        "repository": "https://github.com/rxn4chemistry/rxn_yields",
        "commit": "d9e6b87ce1b881978490d68bfc00021e3b48127a",
        "checkpoint": (yb or {}).get("checkpoint"),
        "checkpoint_sha256": (yb or {}).get("checkpoint_sha256"),
        "training_data": (yb or {}).get("training_data"),
        "training_data_sha256": (yb or {}).get("training_data_sha256"),
        "training_reaction_class": (yb or {}).get("training_reaction_class"),
        "training_input_schema": (yb or {}).get("training_input_schema"),
        "held_out_evaluation": (yb or {}).get("held_out_evaluation"),
        "run_id": (yb or {}).get("run_id"),
        "seed": (yb or {}).get("seed"),
        "versions": (yb or {}).get("versions"),
        "execution_status": "success" if yb else "not_run",
        "applicability_status": ("applicable" if yb_apply else
                                 ("not_applicable" if yb else "not_evaluated")),
        "applicable_route_step_count": yb_apply,
        "executed": bool(yb),
    }

    dr_apply = (dr or {}).get("applicable_route_step_count")
    out["drfp"] = {
        "role": "산출율",
        "repository": "https://github.com/reymond-group/drfp",
        "commit": "f3b713446a3c869d56d1f40ae4884e5ade796c83",
        "note": "DRFP 는 반응 지문 생성 도구이며 수율은 함께 학습시킨 랜덤 포레스트가 낸다.",
        "dataset": (dr or {}).get("dataset"),
        "dataset_sha256": (dr or {}).get("dataset_sha256"),
        "encoding": (dr or {}).get("encoding"),
        "regressor": (dr or {}).get("random_forest"),
        "training_input_schema": (dr or {}).get("training_input_schema"),
        "held_out_control": (dr or {}).get("held_out_control"),
        "run_id": (dr or {}).get("run_id"),
        "versions": (dr or {}).get("versions"),
        "execution_status": "success" if dr else "not_run",
        "applicability_status": ("applicable" if dr_apply else
                                 ("not_applicable" if dr else "not_evaluated")),
        "applicable_route_step_count": dr_apply,
        "executed": bool(dr),
    }

    (raw / "model_versions.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("model_versions.json 생성:", raw / "model_versions.json")
    for k, v in out.items():
        if isinstance(v, dict) and "execution_status" in v:
            print("  %-28s 실행 %-8s 적용 %s"
                  % (k, v["execution_status"], v.get("applicability_status")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
