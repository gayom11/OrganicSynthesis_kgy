# -*- coding: utf-8 -*-
"""ReactionT5v2-yield 체크포인트로 반응 수율을 추론한다 (Phase 4 §8, §14).

모델
  저장소   https://github.com/sagawatatsuya/ReactionT5v2
  체크포인트 sagawa/ReactionT5v2-yield (HuggingFace, MIT)
  논문     https://doi.org/10.1186/s13321-025-01075-4

구현은 공식 저장소의 task_yield 경로를 따른다.
  - 입력 문자열: "REACTANT:{...}REAGENT:{...}PRODUCT:{...}"
  - CATALYST 는 REAGENT 앞에 '.' 로 붙인다 (공식 preprocess_df 와 같다)
  - 각 성분을 RDKit 으로 정규화하고 '.' 조각을 알파벳 순으로 정렬한다
  - 빈 성분은 공백 한 칸 ' ' 로 둔다
  - 토큰화는 max_length 로 패딩한다 (공식 기본값 400)
  - 모델이 출력에 100 을 곱하고, 공식 스크립트가 [0, 100] 으로 clip 한다
    원시 출력과 clip 한 값을 모두 저장한다

주의: 이 모델의 디코더 교차주의는 패딩을 마스킹하지 않으므로 출력이
max_length 에 따라 조금 달라진다. 설정값을 결과에 함께 기록한다.

numpy 를 쓰지 않는다. 이 환경에서 torch 와 함께 쓰면 프로세스가 조용히
죽는 일이 있었다(설치 기록 참고).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time

MODEL_ID = "sagawa/ReactionT5v2-yield"
REPO_URL = "https://github.com/sagawatatsuya/ReactionT5v2"
PAPER_DOI = "10.1186/s13321-025-01075-4"
DEFAULT_MAX_LEN = 400


def space_clean(row):
    """공식 train.py 의 space_clean 과 같다."""
    return row.replace(". ", "").replace(" .", "").replace("  ", " ")


def canonicalize(smiles):
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    mol = Chem.MolFromSmiles(smiles)
    return Chem.MolToSmiles(mol, canonical=True) if mol is not None else None


def prepare_field(value):
    """성분 문자열을 공식 전처리와 같은 방식으로 다듬는다.

    돌려주는 값은 (문자열, 상태) 다. 상태는 ok / blank / unparsable.
    """
    if value is None:
        return " ", "blank"
    text = space_clean(str(value).strip())
    if not text or text == " ":
        return " ", "blank"
    parts = []
    for piece in text.split("."):
        piece = piece.strip()
        if not piece:
            continue
        c = canonicalize(piece)
        if c is None:
            return text, "unparsable"
        parts.append(c)
    if not parts:
        return " ", "blank"
    return ".".join(sorted(parts)), "ok"


def build_input(reactant, product, reagent=None, catalyst=None):
    """공식 형식의 입력 문자열과 각 성분의 상태를 만든다."""
    r, rs = prepare_field(reactant)
    p, ps = prepare_field(product)
    # 공식 preprocess_df: REAGENT = CATALYST + '.' + REAGENT 뒤 space_clean
    cat, cs = prepare_field(catalyst)
    rea, es = prepare_field(reagent)
    merged = space_clean("%s.%s" % (cat, rea))
    if merged.strip() in ("", "."):
        merged = " "
    else:
        merged, _ = prepare_field(merged)
    text = "REACTANT:%sREAGENT:%sPRODUCT:%s" % (r, merged, p)
    status = {
        "reactant": rs, "product": ps,
        "catalyst": cs, "reagent": es,
        "reagent_slot_filled": merged.strip() != "",
    }
    return text, status


class _Lazy:
    """모델과 토크나이저를 한 번만 불러 둔다."""

    def __init__(self, model_id, cache_dir=None):
        import logging
        import torch
        import torch.nn as nn
        from transformers import (AutoTokenizer, AutoConfig,
                                  T5ForConditionalGeneration, PreTrainedModel)
        logging.getLogger("transformers").setLevel(logging.ERROR)

        class ReactionT5Yield(PreTrainedModel):
            config_class = AutoConfig

            def __init__(self, config):
                super().__init__(config)
                self.config = config
                self.model = T5ForConditionalGeneration.from_pretrained(
                    self.config._name_or_path)
                self.model.resize_token_embeddings(self.config.vocab_size)
                h = self.config.hidden_size
                self.fc1 = nn.Linear(h, h // 2)
                self.fc2 = nn.Linear(h, h // 2)
                self.fc3 = nn.Linear(h // 2 * 2, h)
                self.fc4 = nn.Linear(h, h)
                self.fc5 = nn.Linear(h, 1)

            def forward(self, inputs):
                enc = self.model.encoder(**inputs)
                ehs = enc[0]
                dec = self.model.decoder(
                    input_ids=torch.full(
                        (inputs["input_ids"].size(0), 1),
                        self.config.decoder_start_token_id,
                        dtype=torch.long,
                        device=inputs["input_ids"].device),
                    encoder_hidden_states=ehs)
                o1 = self.fc1(dec[0].view(-1, self.config.hidden_size))
                o2 = self.fc2(ehs[:, 0, :].view(-1, self.config.hidden_size))
                out = self.fc3(torch.hstack((o1, o2)))
                out = self.fc4(out)
                out = self.fc5(out)
                return out * 100

        t0 = time.time()
        kw = {"cache_dir": cache_dir} if cache_dir else {}
        self.model, info = ReactionT5Yield.from_pretrained(
            model_id, output_loading_info=True, **kw)
        self.model.eval()
        self.tok = AutoTokenizer.from_pretrained(model_id, **kw)
        self.torch = torch
        self.load_seconds = round(time.time() - t0, 2)
        self.loading_info = {
            "missing_keys": info.get("missing_keys", []),
            "unexpected_keys": info.get("unexpected_keys", []),
        }
        self.param_count = sum(p.numel() for p in self.model.parameters())

    def predict(self, texts, max_len, batch=16):
        out = []
        for i in range(0, len(texts), batch):
            chunk = texts[i:i + batch]
            enc = self.tok(chunk, add_special_tokens=True, max_length=max_len,
                           padding="max_length", truncation=True,
                           return_attention_mask=True, return_tensors="pt")
            with self.torch.no_grad():
                y = self.model(enc).squeeze(-1)
            for v in y:
                out.append(float(v))
        return out


def token_length(lazy, text):
    return len(lazy.tok(text, add_special_tokens=True)["input_ids"])


def stats(pred, true):
    """numpy 없이 평가 지표를 낸다. 단위는 퍼센트포인트다."""
    n = len(true)
    if n == 0:
        return {}
    mt = sum(true) / n
    mp = sum(pred) / n
    sst = sum((b - mt) ** 2 for b in true)
    sse = sum((a - b) ** 2 for a, b in zip(pred, true))
    mae = sum(abs(a - b) for a, b in zip(pred, true)) / n
    rmse = math.sqrt(sse / n)
    r2 = 1 - sse / sst if sst > 0 else None
    if n > 1:
        sdp = math.sqrt(sum((a - mp) ** 2 for a in pred) / (n - 1))
        sdt = math.sqrt(sum((b - mt) ** 2 for b in true) / (n - 1))
        cov = sum((a - mp) * (b - mt) for a, b in zip(pred, true)) / (n - 1)
        r = cov / (sdp * sdt) if sdp > 0 and sdt > 0 else None
    else:
        sdp = sdt = r = None
    return {
        "n": n, "mae_percentage_points": round(mae, 4),
        "rmse_percentage_points": round(rmse, 4),
        "r2": round(r2, 6) if r2 is not None else None,
        "pearson_r": round(r, 6) if r is not None else None,
        "pred_mean": round(mp, 4), "true_mean": round(mt, 4),
        "pred_sd": round(sdp, 4) if sdp else None,
        "true_sd": round(sdt, 4) if sdt else None,
        "unit_note": "오차는 0~100 퍼센트 기준의 퍼센트포인트다.",
    }


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="ReactionT5v2-yield 추론")
    ap.add_argument("--input", required=True,
                    help="JSON 목록. 각 항목에 id, reactant, product 와 "
                         "선택적으로 reagent, catalyst, true_yield")
    ap.add_argument("--output", required=True)
    ap.add_argument("--max-length", type=int, default=DEFAULT_MAX_LEN)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--model-id", default=MODEL_ID)
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--label", default="run")
    args = ap.parse_args(argv)

    with open(args.input, encoding="utf-8") as fh:
        items = json.load(fh)
    if isinstance(items, dict):
        items = items.get("items") or items.get("reactions") or []
    print("입력 %d건" % len(items), flush=True)

    texts, prepared = [], []
    for it in items:
        text, st = build_input(it.get("reactant"), it.get("product"),
                               it.get("reagent"), it.get("catalyst"))
        texts.append(text)
        prepared.append((it, text, st))

    print("모델 로딩: %s" % args.model_id, flush=True)
    lazy = _Lazy(args.model_id, args.cache_dir)
    print("로딩 %.1f초, 파라미터 %.1fM" % (lazy.load_seconds,
                                     lazy.param_count / 1e6), flush=True)

    t0 = time.time()
    preds = lazy.predict(texts, args.max_length, args.batch_size)
    elapsed = time.time() - t0
    print("추론 %.1f초 (건당 %.3f초)" % (elapsed, elapsed / max(1, len(texts))),
          flush=True)

    records, with_truth_p, with_truth_t = [], [], []
    for (it, text, st), raw in zip(prepared, preds):
        clipped = min(100.0, max(0.0, raw))
        tl = token_length(lazy, text)
        rec = {
            "id": it.get("id"),
            "model_input": text,
            "input_token_length": tl,
            "input_truncated": tl > args.max_length,
            "component_status": st,
            "raw_model_output": round(raw, 6),
            "clipped_prediction_percent": round(clipped, 6),
            "was_clipped": raw < 0 or raw > 100,
            "output_unit": "percent (0-100)",
        }
        if it.get("true_yield") is not None:
            rec["true_yield_percent"] = float(it["true_yield"])
            with_truth_p.append(clipped)
            with_truth_t.append(float(it["true_yield"]))
        for k in ("reaction_id", "route_ids", "note"):
            if k in it:
                rec[k] = it[k]
        records.append(rec)

    doc = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00",
                                      time.gmtime()),
        "label": args.label,
        "model": {
            "model_id": args.model_id,
            "repository": REPO_URL,
            "paper_doi": PAPER_DOI,
            "license": "MIT",
            "parameter_count": lazy.param_count,
            "loading_info": lazy.loading_info,
            "load_seconds": lazy.load_seconds,
        },
        "inference_config": {
            "max_length": args.max_length,
            "padding": "max_length",
            "truncation": True,
            "batch_size": args.batch_size,
            "device": "cpu",
            "padding_note": ("이 구현의 디코더 교차주의는 패딩을 마스킹하지 "
                             "않는다. 출력이 max_length 에 따라 조금 달라지므로 "
                             "설정값을 함께 기록한다."),
        },
        "output_semantics": {
            "raw_model_output": "모델이 100 을 곱한 값. 0~100 을 벗어날 수 있다.",
            "clipped_prediction_percent": "공식 스크립트와 같이 [0,100] 으로 자른 값",
            "yield_definition": "불명확. 학습 데이터(ORD)의 수율 정의가 "
                                "isolated/assay 중 무엇인지 확인하지 못했다.",
        },
        "count": len(records),
        "elapsed_seconds": round(elapsed, 2),
        "seconds_per_reaction": round(elapsed / max(1, len(records)), 4),
        "clipped_count": sum(1 for r in records if r["was_clipped"]),
        "truncated_count": sum(1 for r in records if r["input_truncated"]),
        "predictions": records,
    }
    if with_truth_t:
        doc["evaluation"] = stats(with_truth_p, with_truth_t)
        print("평가 n=%d  MAE %.2f %%p  RMSE %.2f %%p  R2 %s  r %s"
              % (doc["evaluation"]["n"],
                 doc["evaluation"]["mae_percentage_points"],
                 doc["evaluation"]["rmse_percentage_points"],
                 doc["evaluation"]["r2"], doc["evaluation"]["pearson_r"]),
              flush=True)

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    print("저장: %s" % args.output)
    print("  잘린 예측 %d건 / 입력 절단 %d건"
          % (doc["clipped_count"], doc["truncated_count"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
