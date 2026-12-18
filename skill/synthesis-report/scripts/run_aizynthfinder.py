#!/usr/bin/env python
"""AiZynthFinder로 역합성 경로를 탐색하고 원본 출력을 results/<이름>/raw/ 에 저장한다.

두 번 탐색한다.
  1. 기본 설정 실행(plain): 공식 USPTO 확장 정책 + ZINC 재고, 설정을 바꾸지 않는다.
     결과는 aizynth_plain_summary.json 에 그대로 남긴다. 이 결과는 어떤 경우에도 덮어쓰지 않는다.
  2. 본 실행(main): 기본 설정과 같되 탐색 한도만 --iterations/--time-limit 으로 늘릴 수 있다.
     재고를 보충했으면 --catalog 로 받은 파일의 분자만 추가하고 출처를 기록한다.

원하는 경로를 얻으려고 임의의 분자를 재고에 넣거나 반응 템플릿을 끼워 넣지 않는다.
재고를 보충하면 plain 결과와 분리해 기록하고 summary 에 보충 사실을 남긴다.

사용:
  python run_aizynthfinder.py --smiles "<SMILES>" --name vortioxetine \
      --out results/vortioxetine --data-dir <aizynthfinder 모델 폴더>
"""
import argparse
import copy
import hashlib
import json
import os
import platform
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from aizynthfinder.aizynthfinder import AiZynthFinder
from aizynthfinder.chem import Molecule

# download_public_data 가 내려받는 공식 파일 이름
POLICY_MODEL = "uspto_model.onnx"
POLICY_TEMPLATES = "uspto_templates.csv.gz"
FILTER_MODEL = "uspto_filter_model.onnx"
STOCK_FILE = "zinc_stock.hdf5"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)


def build_config(data_dir, iterations, time_limit, max_transforms, max_routes,
                 extra_stock_files=None):
    """공식 파일만 가리키는 설정 dict를 만든다. 절대 경로를 코드에 박지 않는다."""
    data_dir = Path(data_dir)
    missing = [n for n in (POLICY_MODEL, POLICY_TEMPLATES, STOCK_FILE)
               if not (data_dir / n).exists()]
    if missing:
        raise SystemExit("모델 파일이 없다: %s (download_public_data 로 내려받는다)"
                         % ", ".join(missing))
    stock = {"zinc": str(data_dir / STOCK_FILE)}
    if extra_stock_files:
        for i, p in enumerate(extra_stock_files, 1):
            stock["documented_catalog_%d" % i] = str(p)
    cfg = {
        "expansion": {"uspto": [str(data_dir / POLICY_MODEL),
                                str(data_dir / POLICY_TEMPLATES)]},
        "stock": stock,
        "search": {"max_transforms": max_transforms,
                   "iteration_limit": iterations,
                   "time_limit": time_limit,
                   "return_first": False},
        "post_processing": {"min_routes": 5, "max_routes": max_routes,
                            "all_routes": True},
    }
    if (data_dir / FILTER_MODEL).exists():
        cfg["filter"] = {"uspto": str(data_dir / FILTER_MODEL)}
    return cfg


def count_steps(route_dict):
    """경로 트리의 반응 노드 수."""
    n = 1 if route_dict.get("type") == "reaction" else 0
    for c in route_dict.get("children", []) or []:
        n += count_steps(c)
    return n


def leaf_molecules(route_dict):
    """자식이 없는 분자 노드(말단 출발물질)."""
    kids = route_dict.get("children", []) or []
    if route_dict.get("type") == "mol" and not kids:
        return [route_dict]
    out = []
    for c in kids:
        out += leaf_molecules(c)
    return out


def route_is_solved(route_dict):
    """모든 말단 분자가 재고에 있다고 표시되어 있는가."""
    leaves = leaf_molecules(route_dict)
    if not leaves:
        return False
    return all((lf.get("in_stock") is True) for lf in leaves)


def collect_reactions(route_dict):
    """반응 노드를 (역합성 깊이, 생성물 SMILES, 반응물 SMILES 목록, metadata)로 모은다.

    깊이는 목표 분자 바로 아래 반응을 1로 센다(교수님 예제의 retrosynthetic_depth 와 같다).
    """
    found = []

    def walk(node, depth):
        for child in node.get("children", []) or []:
            if child.get("type") == "reaction":
                reactants = [g.get("smiles") for g in (child.get("children", []) or [])
                             if g.get("type") == "mol"]
                found.append({"depth": depth,
                              "product": node.get("smiles"),
                              "reactants": reactants,
                              "metadata": child.get("metadata", {}) or {}})
                for grand in child.get("children", []) or []:
                    walk(grand, depth + 1)
            else:
                walk(child, depth)

    walk(route_dict, 1)
    return found


def forward_steps(route_dict):
    """채택 경로를 정방향 반응 목록으로 바꾸고 연결성을 검증한다."""
    reactions = collect_reactions(route_dict)
    # 깊은 반응이 먼저 일어난다. 같은 깊이는 생성물 SMILES로 정렬해 순서를 고정한다.
    reactions.sort(key=lambda r: (-r["depth"], r["product"]))
    by_depth = {}
    for r in reactions:
        by_depth.setdefault(r["depth"], []).append(r)

    steps, problems = [], []
    produced = set()
    for i, r in enumerate(reactions, 1):
        same = by_depth[r["depth"]]
        rid = "U%d" % r["depth"] if len(same) == 1 else "U%d_%d" % (r["depth"], same.index(r) + 1)
        rxn = "%s>>%s" % (".".join(r["reactants"]), r["product"])
        steps.append({
            "forward_step": i,
            "unique_reaction_id": rid,
            "forward_reaction_smiles": rxn,
            "supported_reaction_class": None,   # 검증된 반응 유형 이름은 사람이 names.json 에 넣는다
            "aizynth_template_label": r["metadata"].get("classification"),
            "policy_name": r["metadata"].get("policy_name"),
            "policy_probability": r["metadata"].get("policy_probability"),
            "template_hash": r["metadata"].get("template_hash"),
            "retrosynthetic_depth": r["depth"],
            "reactants": r["reactants"],
            "product": r["product"],
        })
        produced.add(r["product"])

    # 연결성: 첫 단계가 아닌 반응의 반응물 중 적어도 하나는 앞 단계의 생성물이어야 한다
    for s in steps[1:]:
        earlier = {t["product"] for t in steps if t["forward_step"] < s["forward_step"]}
        if not (set(s["reactants"]) & earlier):
            problems.append("%d단계(%s)의 반응물이 앞 단계 생성물과 이어지지 않는다"
                            % (s["forward_step"], s["unique_reaction_id"]))
    if steps and steps[-1]["product"] != route_dict.get("smiles"):
        problems.append("마지막 단계의 생성물이 목표 분자와 다르다: %s != %s"
                        % (steps[-1]["product"], route_dict.get("smiles")))
    return steps, problems


def make_finder(cfg):
    # Configuration 이 전달받은 dict 에서 키를 꺼내 가므로 사본을 넘긴다.
    stock_keys = list(cfg["stock"].keys())
    finder = AiZynthFinder(configdict=copy.deepcopy(cfg))
    finder.expansion_policy.select("uspto")
    # 거르개 정책은 설정에 넣되 선택하지 않는다. 기본 설정을 USPTO 확장 정책 + ZINC 재고로 유지한다.
    finder.stock.select(stock_keys)
    return finder


def target_in_stock(finder, smiles):
    """탐색 전에 목표 분자가 선택된 재고에 있는지 확인한다."""
    try:
        mol = Molecule(smiles=smiles)
        return bool(mol in finder.stock)
    except Exception as exc:                       # 재고 조회 실패는 숨기지 않는다
        return {"error": "%s: %s" % (type(exc).__name__, exc)}


def search(finder, smiles, seed):
    set_seed(seed)
    finder.target_smiles = smiles
    t0 = time.time()
    finder.tree_search()
    elapsed = time.time() - t0
    finder.build_routes()
    stats = finder.extract_statistics()
    return elapsed, stats


def normalize_score(score):
    """routes.scores 는 버전에 따라 실수이거나 {점수이름: 값} dict 다. 둘 다 받는다.

    dict 이면 기본 보상인 'state score' 를 쓰고, 없으면 첫 항목을 쓴다.
    """
    if isinstance(score, dict):
        if not score:
            return None
        key = "state score" if "state score" in score else sorted(score)[0]
        try:
            return float(score[key])
        except (TypeError, ValueError):
            return None
    try:
        return float(score)
    except (TypeError, ValueError):
        return None


def run_once(label, cfg, smiles, seed, max_export):
    """한 번의 탐색을 수행하고 통계·경로를 돌려준다.

    max_export 가 None 이거나 0 이면 모델이 모아 준 경로를 자르지 않고 전부
    내보낸다. 예전에는 이 값이 항상 50 이어서, 모델이 그보다 많은 경로를
    모아 주어도 저장되는 것은 앞의 50개뿐이었다.

    경로 수는 뜻이 다른 세 가지를 따로 기록한다.
      solved_leaf_node_count       탐색 트리에서 solved 로 끝난 말단 노드 수
      model_route_collection_count 모델이 자체 중복 제거 후 모아 준 경로 수
      route_count_exported         실제로 파일에 저장한 경로 수
    """
    finder = make_finder(cfg)
    before = target_in_stock(finder, smiles)
    elapsed, stats = search(finder, smiles, seed)

    all_dicts = list(finder.routes.dicts or [])
    all_scores = [normalize_score(s) for s in (finder.routes.scores or [])]
    collected = len(all_dicts)
    if max_export:
        dicts, scores = all_dicts[:max_export], all_scores[:max_export]
    else:
        dicts, scores = all_dicts, all_scores
    truncated = len(dicts) < collected
    routes = []
    for i, d in enumerate(dicts):
        routes.append({"index": i,
                       "score": scores[i] if i < len(scores) else None,
                       "number_of_steps": count_steps(d),
                       "solved_in_stock": route_is_solved(d),
                       "leaf_smiles": [lf.get("smiles") for lf in leaf_molecules(d)],
                       "leaves_not_in_stock": [lf.get("smiles") for lf in leaf_molecules(d)
                                               if lf.get("in_stock") is not True]})
    return {"label": label,
            "target_smiles": smiles,
            "target_in_selected_stock_before_search": before,
            "exclude_target_from_stock": cfg["search"].get("exclude_target_from_stock", True),
            "selected_expansion_policy": list(cfg["expansion"].keys()),
            "selected_stock": list(cfg["stock"].keys()),
            "limits": cfg["search"],
            "seed": seed,
            "elapsed_seconds": round(elapsed, 4),
            "statistics": stats,
            "solved_leaf_node_count": stats.get("number_of_solved_routes"),
            "leaf_node_count": stats.get("number_of_routes"),
            "model_route_collection_count": collected,
            "route_count_exported": len(dicts),
            "export_limit": max_export or None,
            "export_truncated": truncated,
            "route_count_notice": (
                "solved_leaf_node_count 는 MCTS 말단 노드 수이고 경로 수가 아니다. "
                "model_route_collection_count 는 모델이 자체 중복 제거 후 모아 준 "
                "경로 수다. route_count_exported 는 실제로 저장한 경로 수다. "
                "세 값은 서로 다른 뜻이므로 바꿔 쓰지 않는다."),
            "routes": routes}, dicts


def choose_route(routes, dicts, min_steps):
    """채택 경로를 고른다. 기준을 함께 돌려준다. 결과를 만들려고 기준을 바꾸지 않는다."""
    solved_multi = [r for r in routes if r["solved_in_stock"] and r["number_of_steps"] >= min_steps]
    if solved_multi:
        best = max(solved_multi, key=lambda r: (r["score"] if r["score"] is not None else -1))
        return best, dicts[best["index"]], (
            "재고에서 완성되고 단계 수가 %d 이상인 경로 중 점수가 가장 높은 것" % min_steps)
    solved = [r for r in routes if r["solved_in_stock"]]
    if solved:
        best = max(solved, key=lambda r: (r["score"] if r["score"] is not None else -1))
        return best, dicts[best["index"]], (
            "재고에서 완성된 경로가 있으나 단계 수가 %d 미만이다. 그중 점수가 가장 높은 것" % min_steps)
    if routes:
        best = max(routes, key=lambda r: (r["score"] if r["score"] is not None else -1))
        return best, dicts[best["index"]], "재고에서 완성된 경로가 없다. 점수가 가장 높은 것"
    return None, None, "경로가 생성되지 않았다"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--smiles", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", required=True, type=Path, help="results/<이름> 폴더")
    ap.add_argument("--data-dir", default=os.environ.get("AIZYNTH_DATA_DIR"),
                    help="공식 모델·재고 파일 폴더. 환경변수 AIZYNTH_DATA_DIR 도 쓴다")
    ap.add_argument("--iterations", type=int, default=300)
    ap.add_argument("--time-limit", type=int, default=120)
    ap.add_argument("--max-transforms", type=int, default=5)
    ap.add_argument("--max-routes", type=int, default=50,
                    help="AiZynthFinder post_processing.max_routes. "
                         "all_routes=True 이면 모델이 이 값을 무시하고 "
                         "solved 경로를 모두 모은다")
    ap.add_argument("--max-export", type=int, default=0,
                    help="저장할 경로 수 상한. 0 이면 모델이 모아 준 경로를 "
                         "자르지 않고 전부 저장한다(기본값). 예전 동작을 그대로 "
                         "재현하려면 50 을 준다")
    ap.add_argument("--plain-iterations", type=int, default=180)
    ap.add_argument("--plain-time-limit", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--min-steps", type=int, default=2,
                    help="채택 경로의 최소 단계 수(선호 기준이며 강제하지 않는다)")
    ap.add_argument("--catalog", type=Path, default=None,
                    help="추가 재고 기록 JSON. 쓰면 본 실행에만 반영하고 출처를 기록한다")
    ap.add_argument("--run-id", default=None)
    args = ap.parse_args()

    if not args.data_dir:
        raise SystemExit("--data-dir 또는 환경변수 AIZYNTH_DATA_DIR 가 필요하다")
    raw = args.out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    logs = args.out / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    run_id = args.run_id or ("aizynth-%s" % datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))

    from importlib.metadata import version
    env = {"run_id": run_id, "started_at": now(),
           "python": sys.version.split()[0], "platform": platform.platform(),
           "aizynthfinder": version("aizynthfinder"), "rdkit": version("rdkit"),
           "onnxruntime": version("onnxruntime"),
           "command": " ".join(sys.argv),
           "data_dir": str(args.data_dir),
           "data_file_sha256": {n: sha256_of(Path(args.data_dir) / n)
                                for n in (POLICY_MODEL, POLICY_TEMPLATES, STOCK_FILE)
                                if (Path(args.data_dir) / n).exists()}}

    # ---------------- 1. 기본 설정 실행 ----------------
    print("[1/2] 기본 설정(USPTO + ZINC) 탐색 ...", flush=True)
    plain_cfg = build_config(args.data_dir, args.plain_iterations, args.plain_time_limit,
                             args.max_transforms, args.max_routes)
    plain, plain_dicts = run_once("plain", plain_cfg, args.smiles, args.seed, args.max_export)
    plain["environment"] = env
    plain["multistep_solved_route_indices"] = [r["index"] for r in plain["routes"]
                                               if r["solved_in_stock"] and r["number_of_steps"] >= 2]
    plain["maximum_solved_depth"] = max([r["number_of_steps"] for r in plain["routes"]
                                         if r["solved_in_stock"]] or [0])
    plain["error"] = None
    (raw / "aizynth_plain_summary.json").write_text(
        json.dumps(plain, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("    경로 %d개, 재고 완성 다단계 경로 %d개, 최대 해결 깊이 %d"
          % (plain["route_count_exported"], len(plain["multistep_solved_route_indices"]),
             plain["maximum_solved_depth"]), flush=True)

    # ---------------- 2. 본 실행 ----------------
    extra, catalog_payload = [], {"name": None, "scope": None, "entries": []}
    if args.catalog:
        catalog_payload = json.loads(args.catalog.read_text(encoding="utf-8"))
        smi_file = logs / "catalog_stock_%s.smi" % run_id
        smi_file.write_text("\n".join(e["smiles"] for e in catalog_payload["entries"]) + "\n",
                            encoding="utf-8")
        extra = [smi_file]
    print("[2/2] 본 탐색 (반복 %d, 제한 %ds)%s ..."
          % (args.iterations, args.time_limit,
             ", 재고 보충 %d건" % len(catalog_payload["entries"]) if extra else ""), flush=True)
    main_cfg = build_config(args.data_dir, args.iterations, args.time_limit,
                            args.max_transforms, args.max_routes, extra_stock_files=extra)
    summary, dicts = run_once("main", main_cfg, args.smiles, args.seed, args.max_export)
    summary["environment"] = env
    summary["catalog_supplement_used"] = bool(extra)
    summary["catalog_entry_count"] = len(catalog_payload["entries"])
    summary["stock_notice"] = (
        "원본 ZINC 파일은 바꾸지 않았다. 재고 보충을 쓴 경우 출처를 aizynth_catalog_stock.json 에 적었다. "
        "재고 기록은 실제 구매 가능이나 실험 검증을 뜻하지 않는다.")

    best, best_dict, criterion = choose_route(summary["routes"], dicts, args.min_steps)
    summary["selected_route_index"] = best["index"] if best else None
    summary["route_selection_criterion"] = criterion
    summary["stock_solved_multistep_route_count"] = len(
        [r for r in summary["routes"] if r["solved_in_stock"] and r["number_of_steps"] >= 2])
    summary["route_score_notice"] = "경로 점수와 정책 확률은 수율이나 합성 성공 확률이 아니다."

    steps, problems = ([], ["경로가 없다"]) if best_dict is None else forward_steps(best_dict)
    summary["selected_route_steps"] = len(steps)
    summary["graph_validation_problems"] = problems
    summary["selected_graph_validation_pass"] = not problems

    (raw / "aizynth_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (raw / "aizynth_routes_all.json").write_text(
        json.dumps({"run_id": run_id, "target_smiles": args.smiles,
                    "route_count": len(dicts), "routes": dicts},
                   indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if best_dict is not None:
        (raw / "aizynth_route.json").write_text(
            json.dumps(best_dict, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (raw / "route_reactions.json").write_text(
            json.dumps(steps, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    catalog_payload.setdefault("scope", None)
    (raw / "aizynth_catalog_stock.json").write_text(
        json.dumps(catalog_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("    경로 %d개 생성, 재고 완성 다단계 %d개"
          % (summary["route_count_exported"], summary["stock_solved_multistep_route_count"]))
    print("    목표가 탐색 전 재고에 있었는가: %s"
          % summary["target_in_selected_stock_before_search"])
    print("    채택 기준: %s" % criterion)
    if best:
        print("    채택 경로 index %s, %d단계, 점수 %s, 재고 완성 %s"
              % (best["index"], best["number_of_steps"], best["score"], best["solved_in_stock"]))
    for p in problems:
        print("    검증 문제: %s" % p)
    print("저장 위치:", raw)
    return 0 if (best is not None and not problems) else 1


if __name__ == "__main__":
    sys.exit(main())
