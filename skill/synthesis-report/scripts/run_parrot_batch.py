# -*- coding: utf-8 -*-
"""Parrot 반응 조건 예측을 묶음 단위로 실행한다 (Phase 3 §6, §7, §8).

Phase 1 에서 검증된 실행 방식을 그대로 쓴다.
  - 저장소: Parrot (wangxr0526/Parrot)
  - 체크포인트/설정: Phase 1 과 동일
  - Windows 대응: parrot_windows_adapter.py (parallel_apply -> 직렬 apply)
  - 입출력은 저장소 안 ASCII 경로(staging)에 두고 끝난 뒤 복사한다

같은 모델 입력은 한 번만 추론하고 결과를 여러 reaction_id 에 연결한다.
묶음별로 결과를 저장하므로 중단 후 재개할 수 있다. 이미 끝난 묶음은
다시 실행하지 않는다.

모델이 내놓지 않는 값(온도·시간·압력·수율)은 만들지 않는다.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import time
from collections import OrderedDict

import routelib as R

SLOTS = ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2")
CONFIG_REL = "configs/config_inference_use_uspto.yaml"
CHECKPOINT = "outputs/Parrot_train_in_USPTO_Condition_enhance"


def read_beam_config(repo):
    """설정 파일의 슬롯별 빔 폭을 읽는다. 후보 수의 상한을 정하는 값이다."""
    path = os.path.join(repo, CONFIG_REL)
    beams, in_beam = OrderedDict(), False
    try:
        for line in open(path, encoding="utf-8"):
            s = line.strip()
            if s.startswith("beam:"):
                in_beam = True
                continue
            if in_beam:
                if s and not s[0].isdigit():
                    break
                if ":" in s:
                    k, v = s.split(":", 1)
                    v = v.split("#")[0].strip()
                    if v.isdigit():
                        beams[k.strip()] = int(v)
    except OSError:
        return None
    return beams or None


def parse_output_csv(path):
    """반응별 후보 목록으로 묶는다. 첫 열은 각 반응의 첫 행에만 채워져 있다."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    grouped, cur = OrderedDict(), None
    for row in rows:
        key = (row.get("rxn_smiles") or "").strip()
        if key:
            cur = key
            grouped[cur] = []
        if cur is not None:
            grouped[cur].append(row)
    return grouped, len(rows)


def candidates_from_rows(rows):
    """CSV 행을 조건 후보로 바꾼다. 빈 슬롯과 결측을 구분해 기록한다."""
    out = []
    for i, row in enumerate(rows, 1):
        cond = OrderedDict()
        cond["rank"] = i
        label = (row.get("top-k") or "").strip()
        cond["model_rank_label"] = label or None
        comps, empty = OrderedDict(), []
        for s in SLOTS:
            raw = row.get(s)
            if raw is None:
                comps[s] = None                # 모델 출력에 열 자체가 없다
            else:
                v = raw.strip()
                comps[s] = v or None
                if not v:
                    empty.append(s)
        cond["components"] = comps
        cond["empty_slots"] = empty
        cond["empty_slot_note"] = ("빈 슬롯은 모델이 그 자리에 성분을 내놓지 "
                                   "않았다는 뜻이며, 해당 성분이 필요 없다는 "
                                   "판단이 아니다.")
        score = (row.get("scores") or "").strip()
        try:
            cond["model_score"] = float(score) if score else None
        except ValueError:
            cond["model_score"] = None
        cond["model_score_definition"] = ("빔 서치 순위 점수. 확률도 수율도 "
                                          "아니다.")
        # 모델이 내놓지 않는 항목은 만들지 않고 없음으로 둔다
        cond["temperature_celsius"] = None
        cond["temperature_status"] = "not_predicted_by_model"
        for extra in ("time_hours", "pressure", "predicted_yield"):
            cond[extra] = None
        cond["raw_row"] = OrderedDict((k, row.get(k)) for k in row)
        out.append(cond)
    return out


def run_chunk(args, chunk_id, inputs, stage_root, logs_dir):
    """한 묶음을 실제로 추론한다. 출력 CSV 경로와 실행 기록을 돌려준다."""
    stage = os.path.join(stage_root, "chunk_%03d" % chunk_id)
    os.makedirs(stage, exist_ok=True)
    in_txt = os.path.join(stage, "input.txt")
    out_csv = os.path.join(stage, "output.csv")
    with open(in_txt, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(inputs) + "\n")

    rel_in = os.path.relpath(in_txt, args.repo).replace("\\", "/")
    rel_out = os.path.relpath(out_csv, args.repo).replace("\\", "/")
    cmd = [args.python, os.path.abspath(args.adapter),
           "--config_path", CONFIG_REL,
           "--input_path", rel_in, "--output_path", rel_out,
           "--num_workers", str(args.num_workers),
           "--inference_batch_size", str(args.batch_size),
           "--gpu", str(args.gpu), "--repo", os.path.abspath(args.repo)]

    t0 = time.time()
    proc = subprocess.run(cmd, cwd=args.repo, capture_output=True, text=True,
                          encoding="utf-8", errors="replace",
                          timeout=args.timeout)
    elapsed = time.time() - t0

    log = os.path.join(logs_dir, "parrot_chunk_%03d.log" % chunk_id)
    with open(log, "w", encoding="utf-8") as f:
        f.write("command: %s\n\n--- stdout ---\n%s\n--- stderr ---\n%s"
                % (" ".join(cmd), proc.stdout or "", proc.stderr or ""))

    rec = OrderedDict()
    rec["chunk_id"] = chunk_id
    rec["input_count"] = len(inputs)
    rec["returncode"] = proc.returncode
    rec["elapsed_seconds"] = round(elapsed, 2)
    rec["log_file"] = os.path.basename(log)
    rec["command"] = " ".join(cmd)
    rec["output_exists"] = os.path.exists(out_csv)
    return out_csv, in_txt, rec


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="Parrot 조건 예측 묶음 실행")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--repo", required=True, help="Parrot 저장소 경로")
    ap.add_argument("--python", required=True, help="parrot 환경 python.exe")
    ap.add_argument("--adapter", required=True,
                    help="parrot_windows_adapter.py 경로")
    ap.add_argument("--chunk-size", type=int, default=40)
    ap.add_argument("--num-workers", type=int, default=1)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--gpu", type=int, default=-1)
    ap.add_argument("--timeout", type=int, default=7200)
    ap.add_argument("--limit", type=int, default=0,
                    help="앞에서 N개만 실행한다 (파일럿용, 0=전체)")
    ap.add_argument("--tag", default="full", help="실행 이름 (pilot/full)")
    ap.add_argument("--reaction-ids", default=None,
                    help="쉼표로 구분한 reaction_id 만 실행한다 (파일럿용)")
    ap.add_argument("--max-retries", type=int, default=1)
    args = ap.parse_args(argv)

    base = args.output_dir
    raw_dir = os.path.join(base, "raw")
    logs_dir = os.path.join(base, "logs")
    man_dir = os.path.join(base, "manifests")
    for d in (raw_dir, logs_dir, man_dir):
        os.makedirs(d, exist_ok=True)

    val = R.read_json(os.path.join(base, "analysis",
                                   "phase3_input_validation.json"))
    todo = [r for r in val["reactions"]
            if r["input_status"] in ("valid_for_model", "needs_normalization")]
    todo.sort(key=lambda r: r["priority_rank"])
    if args.reaction_ids:
        want = {x.strip() for x in args.reaction_ids.split(",") if x.strip()}
        picked = [r for r in todo if r["reaction_id"] in want]
        missing = sorted(want - {r["reaction_id"] for r in picked})
        if missing:
            print("주의: 대상 목록에 없는 reaction_id %s" % ", ".join(missing))
        todo = picked
    if args.limit:
        todo = todo[:args.limit]

    # 같은 모델 입력은 한 번만 추론한다
    by_input = OrderedDict()
    for r in todo:
        by_input.setdefault(r["model_input_smiles"], []).append(r)
    inputs = list(by_input.keys())

    manifest_path = os.path.join(man_dir, "inference_manifest_%s.json"
                                 % args.tag)
    man = R.read_json_or_none(manifest_path) or OrderedDict()
    man.setdefault("tag", args.tag)
    man.setdefault("started_at", R.utc_now())
    man.setdefault("chunks", [])
    done_chunks = {c["chunk_id"]: c for c in man["chunks"]
                   if c.get("status") == "done"}

    beams = read_beam_config(args.repo)
    nominal = 1
    for v in (beams or {}).values():
        nominal *= v
    man["model"] = OrderedDict([
        ("model_name", "Parrot"),
        ("repository", "https://github.com/wangxr0526/Parrot"),
        ("checkpoint", CHECKPOINT),
        ("config", CONFIG_REL),
        ("device", "cpu" if args.gpu < 0 else "gpu:%d" % args.gpu),
        ("beam_widths_per_slot", beams),
        ("nominal_candidate_upper_bound", nominal if beams else None),
        ("candidate_count_note",
         "후보 수는 top_k 한 개의 값이 아니라 슬롯별 빔 폭의 곱이 상한이다. "
         "유효하지 않거나 중복된 조합이 빠지므로 실제 후보 수는 더 적을 수 "
         "있다. Phase 1 에서 검증된 설정을 그대로 쓰고 빔 폭을 바꾸지 않았다."),
        ("predicts_temperature", False),
        ("temperature_reason",
         "설정의 dataset_args.use_temperature 가 false 다."),
        ("condition_slots", list(SLOTS)),
        ("score_definition", "빔 서치 순위 점수. 확률이나 수율이 아니다."),
    ])
    man["inference_config"] = OrderedDict([
        ("num_workers", args.num_workers),
        ("inference_batch_size", args.batch_size),
        ("gpu", args.gpu), ("chunk_size", args.chunk_size),
        ("adapter", os.path.basename(args.adapter)),
        ("python", args.python),
    ])
    man["target_reaction_count"] = len(todo)
    man["unique_model_input_count"] = len(inputs)
    man["deduplication_note"] = (
        "모델 입력이 같은 반응은 한 번만 추론하고 결과를 각 reaction_id 에 "
        "연결한다. 반응 %d종 -> 모델 입력 %d개."
        % (len(todo), len(inputs)))

    stage_root = os.path.join(args.repo, "test_files",
                              "_phase3_%s" % args.tag)
    chunks = [inputs[i:i + args.chunk_size]
              for i in range(0, len(inputs), args.chunk_size)]
    print("대상 반응 %d종 -> 모델 입력 %d개 -> 묶음 %d개 (묶음당 최대 %d)"
          % (len(todo), len(inputs), len(chunks), args.chunk_size))
    if done_chunks:
        print("  이미 끝난 묶음 %d개는 건너뛴다." % len(done_chunks))

    results, new_chunks, total_elapsed = OrderedDict(), [], 0.0
    completed = reused_chunk = failed = 0
    for ci, chunk in enumerate(chunks, 1):
        saved_csv = os.path.join(raw_dir, "parrot_%s_chunk_%03d.csv"
                                 % (args.tag, ci))
        if ci in done_chunks and os.path.exists(saved_csv):
            grouped, _ = parse_output_csv(saved_csv)
            for k, rows in grouped.items():
                results[k] = rows
            reused_chunk += 1
            new_chunks.append(done_chunks[ci])
            print("  묶음 %03d: 이미 완료 (%d 반응) - 건너뜀"
                  % (ci, len(chunk)))
            continue

        rec, out_csv = None, None
        for attempt in range(1, args.max_retries + 2):
            out_csv, in_txt, rec = run_chunk(args, ci, chunk, stage_root,
                                             logs_dir)
            rec["attempt"] = attempt
            if rec["returncode"] == 0 and rec["output_exists"]:
                break
            if attempt <= args.max_retries:
                print("  묶음 %03d 실패(코드 %s) - 재시도 %d/%d"
                      % (ci, rec["returncode"], attempt, args.max_retries))
        total_elapsed += rec["elapsed_seconds"]

        if rec["returncode"] == 0 and rec["output_exists"]:
            shutil.copyfile(out_csv, saved_csv)
            shutil.copyfile(in_txt, os.path.join(
                logs_dir, "parrot_%s_chunk_%03d_input.txt" % (args.tag, ci)))
            grouped, nrows = parse_output_csv(saved_csv)
            for k, rows in grouped.items():
                results[k] = rows
            rec["status"] = "done"
            rec["output_file"] = os.path.basename(saved_csv)
            rec["output_row_count"] = nrows
            rec["reactions_with_output"] = len(grouped)
            completed += 1
        else:
            rec["status"] = "failed"
            rec["error_message"] = ("returncode=%s, 출력 파일 %s"
                                    % (rec["returncode"],
                                       "있음" if rec["output_exists"]
                                       else "없음"))
            failed += 1
        new_chunks.append(rec)

        done_inputs = sum(c.get("input_count", 0) for c in new_chunks
                          if c.get("status") == "done")
        print("  묶음 %03d: %s | 입력 %d | %.1f초 | 누적 완료 %d/%d | 누적 %.1f초"
              % (ci, rec["status"], rec["input_count"],
                 rec["elapsed_seconds"], done_inputs, len(inputs),
                 total_elapsed))

    man["chunks"] = new_chunks
    man["finished_at"] = R.utc_now()
    man["chunks_completed"] = completed
    man["chunks_reused_from_previous_run"] = reused_chunk
    man["chunks_failed"] = failed
    man["actual_elapsed_seconds_this_run"] = round(total_elapsed, 2)
    man["model_inputs_with_output"] = len(results)
    # 재개했을 때도 비용 기록이 끊기지 않도록, 건너뛴 묶음이 가지고 있는
    # 원래 측정값까지 합쳐 누적 실행 시간을 유지한다.
    done_all = [c for c in new_chunks if c.get("status") == "done"]
    cum = sum(c.get("elapsed_seconds") or 0 for c in done_all)
    cum_inputs = sum(c.get("input_count") or 0 for c in done_all)
    man["cumulative_elapsed_seconds"] = round(cum, 2)
    man["cumulative_model_inputs"] = cum_inputs
    man["elapsed_seconds_note"] = (
        "actual_elapsed_seconds_this_run 은 이번 실행에서 실제로 추론한 "
        "시간이다. 재개로 건너뛴 묶음이 있으면 0 에 가까울 수 있다. "
        "cumulative_elapsed_seconds 는 묶음별 측정값의 합이다.")
    man["seconds_per_model_input"] = (
        round(cum / cum_inputs, 3) if cum_inputs else None)
    man["environment"] = R.environment_record()
    R.write_json(manifest_path, man)

    # --- 반응별 결과로 펼친다 ------------------------------------
    canon_results = {}
    for key, rows in results.items():
        canon_results[R.canonical_reaction_smiles(key) or key] = rows

    preds = []
    for mi, rxns in by_input.items():
        rows = results.get(mi)
        if rows is None:
            rows = canon_results.get(R.canonical_reaction_smiles(mi) or mi)
        for r in rxns:
            rec = OrderedDict()
            rec["reaction_id"] = r["reaction_id"]
            rec["model_input_smiles"] = mi
            rec["inferred_once_shared_with"] = [
                x["reaction_id"] for x in rxns
                if x["reaction_id"] != r["reaction_id"]]
            if rows:
                rec["inference_status"] = "predicted"
                rec["condition_count"] = len(rows)
                rec["predicted_conditions"] = candidates_from_rows(rows)
                rec["error_message"] = None
            else:
                rec["inference_status"] = "inference_failed"
                rec["condition_count"] = 0
                rec["predicted_conditions"] = []
                rec["error_message"] = ("이 반응에 해당하는 출력 행을 찾지 "
                                        "못했다")
            preds.append(rec)

    out = OrderedDict()
    out["generated_at"] = R.utc_now()
    out["tag"] = args.tag
    out["manifest"] = os.path.relpath(manifest_path, base).replace("\\", "/")
    out["reaction_count"] = len(preds)
    out["predicted_count"] = sum(1 for p in preds
                                 if p["inference_status"] == "predicted")
    out["failed_count"] = sum(1 for p in preds
                              if p["inference_status"] != "predicted")
    out["predictions"] = preds
    R.write_json(os.path.join(base, "predictions",
                              "parrot_predictions_%s.json" % args.tag), out)

    print("\n묶음 완료 %d / 건너뜀 %d / 실패 %d" % (completed, reused_chunk,
                                            failed))
    print("이번 실행 %.1f초 / 누적 %.1f초 (모델 입력당 %s초)"
          % (total_elapsed, cum, man["seconds_per_model_input"]))
    print("반응 %d종 중 예측 %d종, 실패 %d종"
          % (len(preds), out["predicted_count"], out["failed_count"]))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
