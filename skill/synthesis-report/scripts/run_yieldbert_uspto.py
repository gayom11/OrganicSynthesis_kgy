# -*- coding: utf-8 -*-
"""Yield-BERT(rxn_yields) USPTO 체크포인트를 재확인한다 (Phase 4 §4).

Phase 1 에서는 Buchwald-Hartwig 전용 체크포인트를 썼고 적용 범위 밖이라고
판정했다. Phase 4 §4 는 그 판정을 실제 추론으로 다시 확인하라고 한다. 여기서는
저장소에 함께 들어 있는 USPTO 체크포인트 8종을 쓴다.

중요한 제약
  USPTO 학습 데이터(data/uspto/*.tsv)가 로컬에 없다. 저장소에는 IBM Box 주소를
  가리키는 README 만 있다. 학습 스크립트는 라벨을 (y - train_mean)/train_std 로
  정규화하므로, train_mean 과 train_std 를 모르면 모델 출력을 수율 퍼센트로
  되돌릴 수 없다. 따라서 이 스크립트는 수율을 내놓지 않는다. 정규화된 z 값과
  그 분포만 기록한다. 없는 값을 추정해 채우지 않는다.

  저자들이 기록한 이 체크포인트들의 성능 자체도 낮다 (eval_results.txt 의
  r2 0.095~0.388, 무작위 대조군 r2 ~0.000). 이 사실을 함께 저장한다.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

SLOT_ORDER = ("catalyst1", "reagent1", "reagent2", "solvent1", "solvent2")


def read_author_metrics(ckpt_dir):
    """체크포인트 디렉터리의 eval_results.txt 를 읽는다 (저자 기록)."""
    out = {}
    p = os.path.join(ckpt_dir, "eval_results.txt")
    if not os.path.exists(p):
        return out
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            if "=" in line:
                k, v = line.split("=", 1)
                try:
                    out[k.strip()] = float(v.strip())
                except ValueError:
                    out[k.strip()] = v.strip()
    return out


def build_text(rec, use_conditions):
    """USPTO 반응 문자열을 만든다.

    Lowe/USPTO 관례대로 reactants>reagents>products 형식을 쓴다.
    조건을 넣지 않으면 reagents 자리를 비운다.
    """
    reactant = rec["reactant"]
    product = rec["product"]
    if not use_conditions:
        return "%s>>%s" % (reactant, product)
    mid = [rec.get(k) for k in ("catalyst", "reagent")]
    mid = [x for x in mid if x]
    return "%s>%s>%s" % (reactant, ".".join(mid), product)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--checkpoint", default="uspto_gram_smooth_random_test_epochs_2_pretrained",
                    help="trained_models/uspto 아래 디렉터리 이름")
    ap.add_argument("--use-conditions", action="store_true")
    ap.add_argument("--batch-size", type=int, default=16)
    args = ap.parse_args(argv)

    import torch
    from transformers import BertForSequenceClassification
    from rxnfp.tokenization import SmilesTokenizer

    base = os.path.join(args.repo, "trained_models", "uspto", args.checkpoint)
    inner = [d for d in sorted(os.listdir(base))
             if d.startswith("checkpoint-")]
    ckpt = os.path.join(base, inner[0]) if inner else base
    print("체크포인트: %s" % ckpt, flush=True)

    author = read_author_metrics(ckpt) or read_author_metrics(base)
    cfg = json.load(open(os.path.join(ckpt, "config.json"), encoding="utf-8"))
    margs_p = os.path.join(ckpt, "model_args.json")
    margs = json.load(open(margs_p, encoding="utf-8")) if os.path.exists(margs_p) else {}
    max_len = int(margs.get("max_seq_length", 300))

    tok = SmilesTokenizer(os.path.join(ckpt, "vocab.txt"), max_len=max_len)
    model = BertForSequenceClassification.from_pretrained(ckpt, num_labels=1)
    model.eval()

    with open(args.input, encoding="utf-8") as fh:
        items = json.load(fh)
    print("입력 %d건 / max_seq_length %d" % (len(items), max_len), flush=True)

    texts = [build_text(r, args.use_conditions) for r in items]
    t0 = time.time()
    zs, unk = [], []
    for i in range(0, len(texts), args.batch_size):
        chunk = texts[i:i + args.batch_size]
        enc = tok(chunk, padding=True, truncation=True,
                  max_length=max_len, return_tensors="pt")
        with torch.no_grad():
            out = model(**enc).logits.squeeze(-1)
        for v in out.reshape(-1):
            zs.append(float(v))
        for ids in enc["input_ids"]:
            unk.append(int((ids == tok.unk_token_id).sum()))
    elapsed = time.time() - t0

    n = len(zs)
    m = sum(zs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in zs) / (n - 1)) if n > 1 else 0.0
    recs = []
    for rec, text, z, u in zip(items, texts, zs, unk):
        recs.append({
            "id": rec.get("id"),
            "reaction_id": rec.get("reaction_id"),
            "model_input": text,
            "unknown_token_count": u,
            "normalized_output_z": round(z, 6),
            "yield_percent": None,
            "yield_unavailable_reason": (
                "USPTO 학습 데이터가 없어 train_mean / train_std 를 알 수 없다. "
                "정규화를 되돌릴 수 없으므로 수율 퍼센트를 내놓지 않는다."),
        })

    doc = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
        "model": {
            "model_name": "Yield-BERT (rxn_yields)",
            "repository": "https://github.com/rxn4chemistry/rxn_yields",
            "checkpoint": args.checkpoint,
            "checkpoint_path_relative": os.path.relpath(ckpt, args.repo),
            "architecture": cfg.get("architectures"),
            "num_labels": cfg.get("num_labels"),
            "hidden_size": cfg.get("hidden_size"),
            "num_hidden_layers": cfg.get("num_hidden_layers"),
            "vocab_size": cfg.get("vocab_size"),
            "max_seq_length": max_len,
        },
        # 이 실행의 추론 설정을 스스로 적는다. 전에는 적지 않아서
        # 실행 기록(yield_inference_manifest.json)을 손으로 채워야 했다.
        "inference_config": {
            "max_seq_length": max_len,
            "device": "cpu",
        },
        "author_recorded_metrics": author,
        "author_metrics_note": (
            "체크포인트에 함께 저장된 eval_results.txt 의 값이다. 저자들이 "
            "USPTO 테스트 분할에서 기록한 성능이며, 이 작업에서 측정한 값이 아니다."),
        "label_normalization": {
            "training_formula": "(y - train_mean) / train_std",
            "train_mean": None,
            "train_std": None,
            "constants_available": False,
            "reason": ("rxn_yields/data/uspto 에 README 만 있고 "
                       "{experiment}_train_{split}.tsv 가 없다. README 는 "
                       "IBM Box 주소를 가리킨다."),
        },
        "output_semantics": {
            "normalized_output_z": "정규화된 공간의 값이다. 수율 퍼센트가 아니다.",
            "conversion_possible": False,
        },
        "input_format": ("reactants>reagents>products" if args.use_conditions
                         else "reactants>>products"),
        "used_conditions": bool(args.use_conditions),
        "count": n,
        "elapsed_seconds": round(elapsed, 2),
        "z_distribution": {
            "min": round(min(zs), 6), "max": round(max(zs), 6),
            "mean": round(m, 6), "sd": round(sd, 6),
            "range_in_training_sd_units": round(max(zs) - min(zs), 6),
            "spread_note": ("z 는 학습 라벨의 표준편차 단위다. 전체 범위가 1 보다 "
                            "작으면 모델이 입력을 거의 구분하지 못한다는 뜻이다."),
        },
        "unknown_token_total": sum(unk),
        "predictions": recs,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    print("z 범위 %.4f ~ %.4f (평균 %.4f, 표준편차 %.4f, 폭 %.4f sd)"
          % (min(zs), max(zs), m, sd, max(zs) - min(zs)))
    print("미등록 토큰 합계 %d" % sum(unk))
    print("저자 기록 r2 = %s" % author.get("r2"))
    print("저장: %s" % args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
