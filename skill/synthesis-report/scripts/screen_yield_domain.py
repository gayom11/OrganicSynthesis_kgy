# -*- coding: utf-8 -*-
"""수율 예측 모델의 적용 가능성을 사전 검토한다 (Phase 4 준비).

이 단계는 적용 가능성을 확정하는 단계가 아니라 후속 검증 후보를 선별하는
단계이다. 반응 유형이 학습 데이터와 같다는 사실만으로 applicable 을 주지 않는다.

수율 예측값을 만들지 않는다. 반응 성분을 임의로 추가하지 않는다.

판정 상태:
  candidate_for_evaluation  추가 검토 가치가 있다
  likely_out_of_domain      학습 범위 밖일 가능성이 높다
  missing_required_inputs   모델 입력에 필요한 정보가 없다
  not_applicable            적용할 수 없다
  unknown                   판정할 정보가 부족하다

입력: reaction_registry.json , <input-dir>/raw/yieldbert_route_results.json ,
      drfp_route_results.json , model_versions.json
선택: --bh-dataset 로 Buchwald-Hartwig 학습 데이터를 주면 기질 유사도를 계산한다
출력: yield_domain_screening.csv , yield_model_candidate_reactions.json
"""
from __future__ import annotations

import argparse
import os
from collections import OrderedDict, Counter

import routelib as R


def load_training_substrates(path, sheet="FullCV_01"):
    """학습 데이터의 기질·조건 성분을 읽는다. 없으면 None."""
    if not path or not os.path.exists(path):
        return None
    try:
        import pandas as pd
        df = pd.read_excel(path, sheet_name=sheet)
    except Exception:
        return None
    cols = {c.lower(): c for c in df.columns}
    out = OrderedDict()
    out["row_count"] = int(len(df))
    for key in ("aryl halide", "ligand", "base", "additive"):
        c = cols.get(key)
        if c is not None:
            vals = sorted({str(v) for v in df[c].dropna().unique()})
            out[key.replace(" ", "_")] = vals
    out["source_file"] = os.path.basename(path)
    out["source_sha256"] = R.sha256_file(path)
    out["sheet"] = sheet
    return out


def _fp(smiles, cache):
    if smiles in cache:
        return cache[smiles]
    from rdkit import Chem
    from rdkit.Chem import rdFingerprintGenerator
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    m = Chem.MolFromSmiles(smiles) if smiles else None
    fp = None
    if m is not None:
        gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
        fp = gen.GetFingerprint(m)
    cache[smiles] = fp
    return fp


def max_similarity(smiles, reference_smiles, cache):
    """기준 집합에 대한 최대 Tanimoto 유사도. 계산 불가면 None."""
    from rdkit import DataStructs
    q = _fp(smiles, cache)
    if q is None or not reference_smiles:
        return None, None
    best, best_ref = None, None
    for ref in reference_smiles:
        r = _fp(ref, cache)
        if r is None:
            continue
        s = DataStructs.TanimotoSimilarity(q, r)
        if best is None or s > best:
            best, best_ref = s, ref
    return (round(best, 4) if best is not None else None), best_ref


def _has(smiles, smarts):
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    m = Chem.MolFromSmiles(smiles) if smiles else None
    q = Chem.MolFromSmarts(smarts) if smarts else None
    if m is None or q is None:
        return None
    return m.HasSubstructMatch(q)


def screen_reaction(rec, domain, train, cache):
    """반응 하나에 대해 Yield-BERT / DRFP 적용 가능성을 검토한다."""
    cls = rec.get("reaction_class")
    named = rec.get("named_reaction_top") or ""
    reactants = rec.get("canonical_reactants") or []
    lg = {x for x in (rec.get("leaving_group_signature") or "").split(",")
          if x and x != "-"}

    reasons = []
    answers = OrderedDict()

    # 1. 반응 유형이 학습 범위에 포함되는가
    type_in_domain = ("Buchwald" in named) or (
        cls == "C-N 결합 형성" and bool(lg & {"Br", "Cl", "I"}))
    answers["reaction_type_in_training_scope"] = bool(type_in_domain)
    if not type_in_domain:
        reasons.append("학습 데이터의 반응 유형(Buchwald-Hartwig C-N 교차결합)과 "
                       "다르다 (이 반응: %s)" % cls)

    # 2. 기질이 학습 데이터와 유사할 가능성
    electrophile = None
    for s in reactants:
        if _has(s, "[c][F,Cl,Br,I]"):
            electrophile = s
            break
    sim, nearest = (None, None)
    if train and train.get("aryl_halide") and electrophile:
        sim, nearest = max_similarity(electrophile, train["aryl_halide"], cache)
    answers["electrophile_smiles"] = electrophile
    answers["max_tanimoto_to_training_aryl_halides"] = sim
    answers["nearest_training_aryl_halide"] = nearest
    if sim is not None and sim < 0.4:
        reasons.append("친전자체와 학습 아릴 할로젠화물의 최대 Tanimoto 유사도가 "
                       "%.3f 로 낮다" % sim)

    # ortho 치환 여부 — 학습 데이터에는 ortho 치환 기질이 없다
    ortho = None
    if electrophile:
        ortho = _has(electrophile, "[F,Cl,Br,I][c]1[c]([!#1])[c,n][c,n][c,n][c,n]1")
    answers["electrophile_has_ortho_substituent"] = ortho
    answers["training_set_has_ortho_substituted_substrate"] = False
    if ortho:
        reasons.append("친전자체가 ortho 치환되어 있다. 학습 데이터의 아릴 "
                       "할로젠화물에는 ortho 치환 기질이 없다")

    # 황 함유 여부
    sulfur = any(_has(s, "[#16]") for s in reactants)
    answers["substrate_contains_sulfur"] = sulfur
    if sulfur:
        reasons.append("기질에 황이 들어 있다. 학습 데이터의 아릴 할로젠화물에는 "
                       "황을 포함한 것이 없다")

    # 3. 학습 데이터의 반응물·조건 성분 구성과 일치하는가
    fixed_amine = domain.get("training_amine_is_fixed")
    has_fixed_amine = None
    if fixed_amine:
        from rdkit import Chem
        fa = Chem.MolFromSmiles(fixed_amine)
        fa_canon = Chem.MolToSmiles(fa) if fa is not None else fixed_amine
        has_fixed_amine = fa_canon in reactants
    answers["contains_training_fixed_amine"] = has_fixed_amine
    if has_fixed_amine is False:
        reasons.append("학습 데이터의 아민은 4-메틸아닐린(%s)으로 고정되어 있으나 "
                       "이 반응의 아민은 다르다" % fixed_amine)

    answers["input_component_count"] = len(reactants)
    answers["training_input_component_count"] = 6
    answers["input_schema_match"] = (len(reactants) == 6)
    if len(reactants) != 6:
        reasons.append("학습 입력은 '아릴 할로젠화물 . 아민 . Pd 촉매 . 리간드 . "
                       "염기 . 첨가제' 6개 성분이지만 이 반응에는 %d개뿐이다"
                       % len(reactants))

    # 4. 모델 입력에 필요한 정보가 확보되어 있는가
    missing = []
    if not rec.get("canonical_product"):
        missing.append("생성물")
    # 조건 성분은 Phase 2 에서 예측하지 않았다
    missing.extend(["Pd 촉매", "리간드", "염기", "첨가제"])
    answers["missing_required_inputs"] = missing
    answers["required_inputs_available"] = not missing

    # 5. 조건 예측 이후 검토 가능한가
    can_revisit = bool(type_in_domain)
    answers["reviewable_after_condition_prediction"] = can_revisit

    # --- 판정 ------------------------------------------------------------
    if cls is None or rec.get("atom_mapping_status") != "available":
        status = "unknown"
    elif not type_in_domain:
        status = "likely_out_of_domain"
    elif has_fixed_amine is False and (ortho or sulfur or
                                       (sim is not None and sim < 0.4)):
        # 반응 유형은 맞지만 기질·입력 구성이 모두 어긋난다
        status = "likely_out_of_domain"
    elif missing:
        status = "missing_required_inputs"
    else:
        status = "candidate_for_evaluation"

    return OrderedDict([
        ("reaction_id", rec["reaction_id"]),
        ("reaction_smiles", rec["reaction_smiles"]),
        ("reaction_class", cls),
        ("named_reaction_top", named or None),
        ("yield_bert_status", status),
        ("drfp_status", status),
        ("status_basis", "두 모델 모두 Dreher-Doyle Buchwald-Hartwig 데이터로 "
                         "학습되어 적용 범위가 같다"),
        ("screening_answers", answers),
        ("limitation_reasons", reasons),
        ("predicted_yield", None),
        ("predicted_yield_note", "이 단계에서는 수율을 예측하지 않는다"),
    ])


def main(argv=None):
    R.setup_console()
    ap = argparse.ArgumentParser(description="수율 모델 적용 가능성 사전 검토")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--bh-dataset", default=None,
                    help="Dreher_and_Doyle_input_data.xlsx 경로 (있으면 기질 유사도 계산)")
    args = ap.parse_args(argv)

    out = args.output_dir
    raw = os.path.join(args.input_dir, "raw")
    rxn_doc = R.read_json(os.path.join(out, "reaction_registry.json"))

    yb = R.read_json_or_none(os.path.join(raw, "yieldbert_route_results.json")) or {}
    drfp = R.read_json_or_none(os.path.join(raw, "drfp_route_results.json")) or {}
    versions = R.read_json_or_none(os.path.join(raw, "model_versions.json")) or {}

    domain = OrderedDict([
        ("yield_bert_model", yb.get("model")),
        ("yield_bert_checkpoint", yb.get("checkpoint")),
        ("training_data", yb.get("training_data")),
        ("training_data_sha256", yb.get("training_data_sha256")),
        ("training_reaction_class", yb.get("training_reaction_class")),
        ("training_input_schema", yb.get("training_input_schema")),
        ("training_amine_is_fixed", yb.get("training_amine_is_fixed")),
        ("held_out_evaluation", yb.get("held_out_evaluation")),
        ("drfp_dataset", (versions.get("drfp") or {}).get("dataset")),
        ("drfp_regressor", (versions.get("drfp") or {}).get("regressor")),
        ("drfp_training_input_schema",
         (versions.get("drfp") or {}).get("training_input_schema")),
    ])
    # held-out 성능이 이 프로젝트의 독립 재평가인지 명시한다
    he = yb.get("held_out_evaluation") or {}
    domain["held_out_performance_provenance"] = (
        "Phase 1 에서 공개 체크포인트를 받아 이 프로젝트가 직접 계산한 값이다. "
        "학습 %s행 / 평가 %s행으로 나누었고 겹침은 %s 이다. 논문에 적힌 수치를 "
        "옮겨 적은 것이 아니다."
        % (he.get("train_samples"), he.get("heldout_samples"),
           he.get("overlap_with_training"))) if he else "확인 불가"

    train = load_training_substrates(args.bh_dataset) if args.bh_dataset else None
    cache = {}
    rows = [screen_reaction(r, domain, train, cache) for r in rxn_doc["reactions"]]

    counts = Counter(r["yield_bert_status"] for r in rows)
    candidates = [r for r in rows
                  if r["yield_bert_status"] in ("candidate_for_evaluation",
                                                "missing_required_inputs")]

    csv_rows = []
    for r in rows:
        a = r["screening_answers"]
        csv_rows.append(OrderedDict([
            ("reaction_id", r["reaction_id"]),
            ("reaction_class", r["reaction_class"]),
            ("named_reaction_top", r["named_reaction_top"]),
            ("yield_bert_status", r["yield_bert_status"]),
            ("drfp_status", r["drfp_status"]),
            ("reaction_type_in_training_scope",
             a["reaction_type_in_training_scope"]),
            ("contains_training_fixed_amine", a["contains_training_fixed_amine"]),
            ("input_schema_match", a["input_schema_match"]),
            ("input_component_count", a["input_component_count"]),
            ("max_tanimoto_to_training_aryl_halides",
             a["max_tanimoto_to_training_aryl_halides"]),
            ("nearest_training_aryl_halide", a["nearest_training_aryl_halide"]),
            ("electrophile_has_ortho_substituent",
             a["electrophile_has_ortho_substituent"]),
            ("substrate_contains_sulfur", a["substrate_contains_sulfur"]),
            ("reviewable_after_condition_prediction",
             a["reviewable_after_condition_prediction"]),
            ("missing_required_inputs", ";".join(a["missing_required_inputs"])),
            ("limitation_reasons", " | ".join(r["limitation_reasons"])),
            ("predicted_yield", ""),
        ]))
    R.write_csv(os.path.join(out, "yield_domain_screening.csv"), csv_rows)

    R.write_json(os.path.join(out, "yield_model_candidate_reactions.json"),
                 OrderedDict([
                     ("generated_at", R.utc_now()),
                     ("model_domain", domain),
                     ("training_substrate_scope", train),
                     ("reaction_count", len(rows)),
                     ("status_counts", OrderedDict(counts.most_common())),
                     ("candidate_count", len(candidates)),
                     ("candidate_reaction_ids",
                      [r["reaction_id"] for r in candidates]),
                     ("notices", [
                         "이 단계는 후속 검증 후보를 선별하는 단계이며 적용 가능성을 "
                         "확정하지 않는다.",
                         "반응 유형이 학습 데이터와 같다는 사실만으로 applicable 을 "
                         "주지 않았다.",
                         "수율 예측값을 만들지 않았고 반응 성분을 임의로 추가하지 "
                         "않았다.",
                         "Phase 1 대표 경로의 적용 불가 판정을 바꾸지 않았다.",
                         "특정 수율 모델이 적용될 가능성이 높다는 이유로 그 경로의 "
                         "실제 수율이 높다고 판단하지 않는다.",
                     ]),
                     ("reactions", rows),
                 ]))

    print("고유 반응 %d종 수율 모델 적용 가능성 검토: %s" % (len(rows), dict(counts)))
    print("추가 검토 후보: %d종 %s"
          % (len(candidates), [r["reaction_id"] for r in candidates]))
    if train:
        print("학습 기질 범위 확보: 아릴 할로젠화물 %d종, %d행"
              % (len(train.get("aryl_halide") or []), train["row_count"]))
    else:
        print("학습 데이터 파일을 주지 않아 기질 유사도는 계산하지 않았다")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
