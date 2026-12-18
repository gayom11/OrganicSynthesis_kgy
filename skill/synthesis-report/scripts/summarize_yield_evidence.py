"""Phase 5: 문헌 실험 수율과 AI 수율 모델 출력을 나란히 두되 섞지 않는다 (§12, §13).

세 값은 끝까지 다른 열에 둔다.
  model_output_percent          ReactionT5v2-yield 원시 출력. 검증 전 값.
  accepted_yield_percent        적용 가능성 검증을 통과한 AI 수율. Phase 4 결과 전부 null.
  experimental_literature_yield 출처가 확인된 문헌 실험 수율. Level A 에서만 채운다.

§13  기존 적용 불가 판정을 자동 변경하지 않는다.
     단일/소수 사례로 R² 를 계산하거나 일반화 성능을 주장하지 않는다.
§22.5 문헌 실험값을 AI 예측값으로 표시하지 않는다.
§22.6 모델 원시 출력값을 검증된 수율로 바꾸지 않는다.
"""
import argparse, csv, json, os, time

def main(a):
    an = os.path.join(a.lit_dir, "analysis")
    match = json.load(open(os.path.join(an, "reaction_literature_match.json"),
                           encoding="utf-8"))
    per = {p["reaction_id"]: p for p in match["per_reaction"]}

    # Phase 4 결과는 읽기만 한다. 쓰지 않는다 (§22.9).
    yrows = list(csv.DictReader(open(os.path.join(
        a.yield_dir, "predictions", "yield_predictions.csv"), encoding="utf-8-sig")))
    p4 = json.load(open(os.path.join(a.yield_dir, "phase4_summary.json"),
                        encoding="utf-8"))

    def f(x):
        return None if x in (None, "", "None") else float(x)

    rows = []
    for rid, p in per.items():
        mine = [r for r in yrows if r["reaction_id"] == rid]
        out = {}
        for r in mine:
            out[r["condition_variant"]] = dict(
                model_output_percent=f(r.get("model_output_percent")),
                accepted_yield_percent=f(r.get("accepted_yield_percent")),
                applicability_verdict=r.get("applicability_verdict"),
                rejection_reason=r.get("rejection_reason") or r.get("not_applicable_reason"))
        lit = p["experimental_literature_yield"]
        rows.append(dict(
            reaction_id=rid, route_id=p["route_id"], route_role=p["route_role"],
            reaction_class=p["reaction_class"],
            structural_match_level=p["best_structural_match_level"],
            level_a_count=p["level_a_count"],
            independent_families_level_a=p["independent_families_level_a"],
            # --- AI 모델 쪽 ---
            model_output_no_reagent=out.get("no_reagent", {}).get("model_output_percent"),
            model_output_phase3_top1=out.get("phase3_top1", {}).get("model_output_percent"),
            accepted_yield_percent=out.get("no_reagent", {}).get("accepted_yield_percent"),
            applicability_verdict=out.get("no_reagent", {}).get("applicability_verdict"),
            # --- 문헌 쪽 ---
            experimental_literature_yield=(
                "; ".join("%s%% (%s, %s, %s)" % (x["value_percent"], x["patent"],
                                                 x["locator"], x["isolated_form"])
                          for x in lit) if lit else None),
            experimental_evidence_status=p["experimental_evidence_status"],
            # --- 비교 가능성 ---
            comparable=bool(lit) and out.get("no_reagent", {}).get(
                "model_output_percent") is not None,
            comparability_limits=(
                "비교 가능하나 정량 평가는 불가. 문헌값은 염 형태 기준이고 모델 출력은 "
                "유리 염기 기준이며, 반응 조건이 다르고 사례가 1건이다."
                if lit else
                "비교 불가. Level A 정확 일치 + 원문 확인 수율이 없어 대응되는 실험값이 없다."),
        ))

    rows.sort(key=lambda r: ({"대표": 0, "대안": 1}.get(r["route_role"], 2), r["reaction_id"]))
    with open(os.path.join(an, "yield_evidence_summary.csv"), "w", newline="",
              encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    comparable = [r for r in rows if r["comparable"]]
    doc = dict(
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        column_meanings={
            "model_output_percent": "ReactionT5v2-yield 의 원시 출력. 적용 가능성 검증을 "
                "통과하지 못했으므로 수율이 아니다.",
            "accepted_yield_percent": "적용 가능성 검증을 통과한 AI 수율. Phase 4 에서 "
                "714행 전부 null 이며 Phase 5 에서 바꾸지 않았다.",
            "experimental_literature_yield": "원문에서 확인한 문헌 실험 수율. Level A "
                "정확 구조 일치에서만 채웠다.",
        },
        phase4_verdict_preserved=dict(
            accepted_yield_count=p4["accepted_yield_count"],
            verdict=p4["verdict"],
            changed_in_phase5=False,
            statement="Phase 5 에서 문헌 근거를 확보했으나 Phase 4 의 적용 불가 판정을 "
                      "변경하지 않았다. 문헌값과 모델 출력이 우연히 가깝더라도 적용 "
                      "가능성 기준(R² >= 0.50, 표본 >= 100, 분산비 >= 0.70)은 "
                      "사후 조정하지 않는다 (§3.4, §13).",
        ),
        comparable_reaction_count=len(comparable),
        why_no_statistics="비교 가능한 사례가 %d건뿐이다. 이 수로는 R², MAE 등 어떤 성능 "
            "지표도 계산하지 않는다. 계산하면 단일 사례를 일반화 성능으로 포장하게 된다 "
            "(§13)." % len(comparable),
        qualitative_comparison=[
            dict(reaction_id=r["reaction_id"],
                 model_output_percent=r["model_output_no_reagent"],
                 experimental_literature_yield=r["experimental_literature_yield"],
                 reading="두 값은 측정 대상이 다르다. 모델 출력은 유리 염기 기준의 회귀 "
                         "출력이고 문헌값은 4-클로로벤조산염으로 단리한 수율이다. "
                         "수치가 가깝다는 사실은 모델이 맞혔다는 근거가 아니다.")
            for r in comparable],
        rows=rows)
    json.dump(doc, open(os.path.join(an, "yield_evidence.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("%-5s %-6s %-5s %12s %12s %10s  %s"
          % ("반응", "역할", "일치", "모델(무시약)", "모델(조건)", "채택수율", "문헌 실험 수율"))
    for r in rows:
        print("%-5s %-6s %-5s %12s %12s %10s  %s"
              % (r["reaction_id"], r["route_role"], r["structural_match_level"],
                 r["model_output_no_reagent"], r["model_output_phase3_top1"],
                 r["accepted_yield_percent"] if r["accepted_yield_percent"] is not None else "null",
                 r["experimental_literature_yield"] or "없음"))
    print("\n비교 가능 사례: %d건. 통계 지표는 계산하지 않는다." % len(comparable))
    return doc

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lit-dir", default="results/vortioxetine_full/literature_validation")
    ap.add_argument("--yield-dir", default="results/vortioxetine_full/yield_prediction")
    main(ap.parse_args())
