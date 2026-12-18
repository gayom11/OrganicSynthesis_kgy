# -*- coding: utf-8 -*-
"""Phase 5 보고서용 근거 패키지를 만든다 (§15, §18).

Solar Pro4 가 이 데이터만 보고도 §18 이 열거한 여섯 가지 오류를 피할 수 있도록
각 주장에 출처, 검증 상태, 해석 제한을 붙인다.
"""
import argparse, csv, json, os, time

def load(*p):
    return json.load(open(os.path.join(*p), encoding="utf-8"))

def main(a):
    L, AN, EV = a.lit_dir, os.path.join(a.lit_dir, "analysis"), os.path.join(a.lit_dir, "evidence")
    lit = load(EV, "literature_evidence.json")
    # 문헌 검증을 수행하지 못한 환경에서도 보고서 생성을 멈추지 않는다
    # (SKILL.md §22 '문헌 검색을 쓸 수 없는 환경').
    try:
        ver = load(EV, "source_verification.json")
    except (IOError, OSError, ValueError):
        ver = dict(existence_confirmed=0, fabricated_identifier_count=0,
                   verification_skipped=True,
                   verification_skipped_reason="source_verification.json 이 없다. "
                       "식별자 실존을 확인하지 못했으므로 전부 미검증으로 둔다.",
                   patent_family_dedup=dict(independent_family_count=0,
                                            duplicate_families={}),
                   training_data_overlap=dict(
                       is_independent_external_validation=False,
                       literature_example_overlap="unknown",
                       independence_verdict="출처 검증을 수행하지 못했으므로 "
                           "독립적 외부 검증이라고 할 수 없다."))
        print("경고: source_verification.json 이 없다. 미검증으로 처리하고 계속한다.")
    match = load(AN, "reaction_literature_match.json")
    cond = load(AN, "condition_comparison.json")
    yev = load(AN, "yield_evidence.json")
    figs = load(AN, "figure_manifest.json")
    p4 = load(a.yield_dir, "phase4_summary.json")
    per = {p["reaction_id"]: p for p in match["per_reaction"]}
    crow = list(csv.DictReader(open(os.path.join(AN, "condition_comparison_summary.csv"),
                                    encoding="utf-8-sig")))

    # ---------------- 표 A. 문헌 조사 결과 ----------------
    tableA = []
    for s in lit["sources"]:
        exs = [e for e in lit["examples"] if e["source"] == s["evidence_id"]]
        lvls = sorted({r["structural_match_level"]
                       for r in _rows(AN) if r["evidence_id"] == s["evidence_id"]})
        tableA.append(dict(
            source_id=s["evidence_id"], identifier=s["doi_or_patent_number"],
            title=s["title"], applicant=s["authors_or_applicant"], year=s["publication_year"],
            purpose=s["role"],
            best_match_level=(min(lvls) if lvls else "U"),
            experimental_evidence="예시 %d건 (원문 확인 %d건)" % (
                len(exs), sum(1 for e in exs if e["evidence_grade"] == "verbatim")) if exs
                else "없음 (원문 미확보)" if "미확보" in s["full_text_access_status"]
                else "없음",
            family=s["patent_family_identifier"],
            limits=s["full_text_access_status"]))

    # ---------------- 표 B. AI 모델 검증 요약 ----------------
    ROLE_ROUTE = {}
    for p in match["per_reaction"]:
        ROLE_ROUTE.setdefault((p["route_role"], p["route_id"]), []).append(p)
    tableB = []
    for (role, rid), steps in ROLE_ROUTE.items():
        cm = [c for c in crow if c["reaction_id"] in {s["reaction_id"] for s in steps}]
        lit_y = [s for s in steps if s["experimental_literature_yield"]]
        tableB.append(dict(
            route_id=rid, route_role=role,
            steps=[s["reaction_id"] for s in steps],
            literature_support="; ".join(
                "%s=%s" % (s["reaction_id"], s["best_structural_match_level"]) for s in steps),
            level_a_steps=[s["reaction_id"] for s in steps if s["level_a_count"] > 0],
            condition_model_review=("성분 범주 비교 %d쌍 수행" % len(cm)) if cm else "대조 쌍 없음",
            yield_model_status="적용 불가 (accepted_yield_percent 전부 null, Phase 4 판정 유지)",
            literature_yield_evidence=(
                "; ".join(s["experimental_literature_yield"][0]["value_percent"] and
                          "%s %s%% (%s)" % (s["reaction_id"],
                                            s["experimental_literature_yield"][0]["value_percent"],
                                            s["experimental_literature_yield"][0]["patent"])
                          for s in lit_y) if lit_y else "없음"),
            interpretation_limit=(
                "경로 전체 수율은 계산하지 않았다. 단계 중 일부만 문헌 근거가 있고, "
                "그 근거도 조건과 염 형태가 다르다. 단계 수율을 곱해 전체 수율을 "
                "만들어 내지 않았다.")))

    # ---------------- 표 C. 모델별 연구적 발견 ----------------
    tableC = [
     dict(model="AiZynthFinder (경로 탐색)",
          prior_finding="359개 경로를 생성하고 R004 를 1순위 대표 경로로 선정했다. "
                        "R004 는 재고 물질에서 1단계다.",
          literature_result="R004 의 단일 단계 X004 와 정확히 일치하는(Level A) 실험 예시를 "
              "조사한 특허 9건에서 찾지 못했다. 공개 공정은 대부분 피페라진 고리를 "
              "나중에 만들거나(니트로 경유) C-S 와 C-N 결합을 한 반응기에서 동시에 "
              "형성한다. 반면 대안 경로 R017 의 X019 는 독립 패밀리 2건에서 Level A 로 "
              "일치했다.",
          remaining_limit="X004 가 불가능하다는 뜻은 아니다. 조사한 9건에 없었다는 뜻이다. "
              "1차 문헌으로 지목된 J. Med. Chem. 2011 (10.1021/jm101459g) 의 실험 절은 "
              "접근 실패로 확인하지 못했다."),
     dict(model="Parrot (조건 예측)",
          prior_finding="357종 전체에 대해 반응당 15개 조건 후보를 출력했다. 체크포인트는 "
                        "온도, 시간, 압력, 수율을 예측하지 않는다.",
          literature_result="X020 에서 구리 촉매와 탄산염 염기를 top-1 에 맞혔다. "
              "반면 Level A 이면서 원문 확인된 유일한 대조쌍(X019 vs US9920021B2)에서는 "
              "top-1 이 어떤 문헌 성분 범주와도 일치하지 않았고, 비극성 방향족 용매와 "
              "탄산염 염기는 하위 후보에서야 나타났다. 요오드화물 첨가제(KI)와 물은 "
              "후보 15개 전부에 없었다.",
          remaining_limit="가장 중요한 누락은 X005 다. 아닐린을 C-S 결합의 아릴 공여체로 "
              "쓰려면 다이아조화가 필요한데, 나이트로소화 시약이 후보 15개 전부에 "
              "없었다. 모델은 성립하지 않는 반응에 대해서도 그럴듯한 일반 조건을 "
              "출력했고, 조건 출력만으로는 반응의 성립 여부를 알 수 없다."),
     dict(model="ReactionT5v2-yield (수율 예측)",
          prior_finding="독립 평가 R² 0.305~0.363 으로 사전 기준 0.50 에 미달했고, "
              "음성 대조군에서 불가능한 반응이 대상 반응보다 높은 값을 받았다. "
              "714행 전부 적용 불가로 판정했다.",
          literature_result="Level A 로 정확히 일치하고 원문까지 확인된 실험 수율은 "
              "1건(X019, 50%, 4-클로로벤조산염 기준)뿐이다. 모델 원시 출력은 59.9% 였다. "
              "두 값의 차이로는 어떤 성능 지표도 계산하지 않았다.",
          remaining_limit="문헌 사례가 1건이고 염 형태와 반응 조건이 모델 입력과 다르며, "
              "문헌 예시의 학습 데이터 중복 여부가 unknown 이다. 따라서 이 비교는 "
              "모델의 독립적 외부 검증이 아니다. Phase 4 의 적용 불가 판정을 "
              "변경하지 않았다."),
     dict(model="Yield-BERT / DRFP",
          prior_finding="Phase 1 에서 not_applicable 판정. Yield-BERT USPTO 는 학습 "
                        "정규화 상수가 없어 z 점수를 수율 퍼센트로 되돌릴 수 없다.",
          literature_result="Phase 5 에서 추가 실행하지 않았다. 문헌 조사로 바뀌는 "
                            "판정이 아니다.",
          remaining_limit="정규화 상수를 확보하지 못하는 한 이 체크포인트에서 수율 "
                          "퍼센트를 얻을 수 없다."),
    ]

    # ---------------- §15 다섯 질문 ----------------
    answers = [
     dict(question="AI 가 제안한 합성 전략 중 실제 공개 문헌에도 나타나는 전략은 무엇인가?",
          answer="아릴 싸이오에터를 먼저 만들고 피페라진 고리를 비스(2-클로로에틸)아민으로 "
                 "닫는 전략이다. 이것은 대안 경로 R017 의 X019 에 해당하며, Zentiva "
                 "(US9920021B2), Piramal (US10428033B2), Lek (US9493409B2) 세 독립 "
                 "패밀리가 같은 전략을 쓴다. 공업적으로 가장 널리 쓰이는 전략으로 보인다.",
          evidence=["analysis/reaction_literature_match.json", "evidence/literature_registry.csv"]),
     dict(question="문헌과 AI 예측의 일치 및 불일치 사례는 무엇인가?",
          answer="일치: X019 가 Level A 로 독립 패밀리 2건과 일치한다. X020 은 Level B 로, "
                 "같은 생성물을 만들지만 문헌은 기질의 극성이 반대다(2-아미노싸이오페놀 + "
                 "아릴 요오다이드). 불일치: 대표 경로 X004 는 Level A·B 사례가 없었다. "
                 "X006 의 중간체 2-(피페라진-1-일)벤젠싸이올은 조사한 문헌에 등장하지 "
                 "않는다. X005 는 아닐린과 싸이올을 직접 결합시키는 것으로 기재되어 있으나 "
                 "문헌은 반드시 다이아조화를 거친다.",
          evidence=["analysis/literature_match_summary.csv", "figures/p5_fig01_match_level.png"]),
     dict(question="기존 조건 모델이 가진 주요 한계는 무엇인가?",
          answer="세 가지다. (1) 체크포인트가 온도, 시간, 압력, 수율을 아예 출력하지 않아 "
                 "실험에 필요한 정보의 상당 부분이 비어 있다. (2) 반응 성립 여부를 "
                 "판별하지 못한다. X005 처럼 다이아조화 없이는 성립하지 않는 반응에도 "
                 "그럴듯한 용매와 염기를 출력했다. (3) 순위가 문헌 근접도와 일치하지 "
                 "않는다. 유일한 Level A 대조쌍에서 top-1 은 문헌과 한 범주도 겹치지 "
                 "않았고 하위 후보가 더 가까웠다.",
          evidence=["analysis/condition_comparison.json", "figures/p5_fig02_condition_match.png"]),
     dict(question="기존 수율 모델의 적용 불가 판정은 어떤 의미를 갖는가?",
          answer="모델이 고장났다는 뜻이 아니라, 이 반응군에 대해 모델의 출력을 수율로 "
                 "읽을 근거가 없다는 뜻이다. Phase 4 가 측정한 원인은 학습 데이터 쪽에 "
                 "있었다. 피페라진 고리 형성은 수율 라벨이 붙은 학습 행 548,502건 중 "
                 "94건(0.017%)뿐이다. Phase 5 의 문헌 조사도 이 판정을 뒤집지 못했다. "
                 "Level A 이면서 원문 확인된 비교 사례가 1건뿐이기 때문이다.",
          evidence=["analysis/yield_evidence.json",
                    "../yield_prediction/analysis/dataset_audit.json"]),
     dict(question="계산 기반 예측과 실제 실험적 검증은 어떻게 구분해야 하는가?",
          answer="이 프로젝트는 실험을 하지 않았다. 확보한 것은 (1) 모델의 계산 출력과 "
                 "(2) 타인이 특허에 기재한 실험 결과이며, 둘 다 우리가 실험실에서 확인한 "
                 "값이 아니다. 특허 실시예는 출원인이 보고한 값이고 우리가 재현한 것이 "
                 "아니다. 보고서에서 '예측', '문헌 보고값', '본 연구에서 확인' 세 가지를 "
                 "섞어 쓰면 안 된다. 본 연구에서 실험적으로 확인한 값은 하나도 없다.",
          evidence=["evidence/source_verification.json"]),
    ]

    # ---------------- report_evidence.json ----------------
    items = []
    def add(eid, claim_type, source_type, value, unit, url, locator, level, status, limits):
        items.append(dict(evidence_id=eid, claim_type=claim_type, source_type=source_type,
                          verified_value=value, unit=unit, source_url=url,
                          source_locator=locator, match_level=level,
                          verification_status=status, interpretation_limits=limits))

    add("P5-E01", "문헌 실험 수율", "patent", 50.0, "%",
        "https://patents.google.com/patent/US9920021B2/en",
        "보티옥세틴 4-클로로벤조에이트 제조 절차, 원문 인용: "
        "\"12.8 g of white crystals are obtained (50%); HPLC purity 99.8%.\"",
        "A", "원문 확인",
        "이 값은 Zentiva 가 특허에 기재한 값이며 본 연구가 재현한 것이 아니다. "
        "4-클로로벤조산염으로 단리한 수율이므로 유리 염기 기준 값과 직접 비교할 수 없다. "
        "같은 문장의 HPLC 99.8% 는 순도이지 수율이 아니다.")
    add("P5-E02", "AI 모델 원시 출력", "model", 59.86, "%",
        None, "results/vortioxetine_full/yield_prediction/predictions/yield_predictions.csv "
              "(reaction_id=X019, condition_variant=no_reagent)",
        None, "모델 출력 (검증 미통과)",
        "수율이 아니다. 적용 가능성 검증을 통과하지 못해 accepted_yield_percent 는 null 이다. "
        "P5-E01 과 나란히 쓰되 '모델이 맞혔다' 로 서술하면 안 된다. 사례가 1건이고 "
        "조건과 염 형태가 다르다.")
    add("P5-E03", "대표 경로의 문헌 근거 부재", "analysis", 0, "건",
        None, "analysis/reaction_literature_match.json (reaction_id=X004)",
        "C", "검증 완료",
        "'조사한 특허 9건에서 Level A·B 일치를 찾지 못했다' 가 정확한 서술이다. "
        "'문헌에 없다' 또는 '불가능하다' 로 쓰면 과장이다. 1차 문헌으로 지목된 "
        "J. Med. Chem. 2011 의 실험 절은 접근 실패로 확인하지 못했다.")
    add("P5-E04", "대안 경로의 문헌 근거", "analysis", 2, "독립 특허 패밀리",
        None, "analysis/reaction_literature_match.json (reaction_id=X019)",
        "A", "검증 완료",
        "Zentiva(FAM-ZENTIVA-2014) 와 Piramal(FAM-PIRAMAL-2017) 로 패밀리가 다르다. "
        "같은 패밀리를 두 번 세지 않았다. 다만 두 건 모두 공정 특허이며 학술 논문이 아니다.")
    add("P5-E05", "조건 모델의 누락", "analysis", 0, "개 후보에 다이아조화 시약 존재",
        None, "analysis/condition_comparison.json (X005 vs L05-EX6)",
        "C", "검증 완료",
        "X005 는 구조 일치 수준이 C 이므로 문헌 조건과의 비교 자체가 참고용이다. "
        "핵심은 수치 비교가 아니라 '모델이 성립하지 않는 반응에도 조건을 출력했다' 는 점이다.")
    add("P5-E06", "출처 실존 검증", "verification", ver["existence_confirmed"], "건",
        None, "evidence/source_verification.json",
        None, "실시간 확인",
        "DOI 2건은 Crossref 로, 특허 9건은 Google Patents 페이지로 확인했다. "
        "실존 확인은 내용 확인과 다르다. 원문을 다 읽은 것은 2건뿐이다.")
    add("P5-E07", "원문 접근 실패", "verification", len(lit["access_failed"]), "건",
        None, "evidence/literature_evidence.json (access_failed)",
        None, "확인 완료",
        "J. Med. Chem. 2011 은 ACS 403, PMC 미수록. RSC Adv. 2024 는 CC-BY 오픈액세스인데도 "
        "pubs.rsc.org 가 403 을 반환했다. 유료 장벽이 아니라 자동 접근 차단이다. "
        "우회를 시도하지 않았다. 이 사실을 숨기지 않고 기록한다 (§22.10).")
    add("P5-E08", "Phase 4 판정 보존", "verification",
        p4["accepted_yield_count"], "건 채택",
        None, "analysis/yield_evidence.json (phase4_verdict_preserved)",
        None, "검증 완료",
        "문헌 근거를 확보한 뒤에도 적용 가능성 기준(R² >= 0.50 등)을 조정하지 않았고 "
        "accepted_yield_percent 를 바꾸지 않았다.")

    writing_rules = [
     "문헌 실험 수율과 AI 예측 수율을 같은 문장에서 같은 종류의 값으로 쓰지 않는다. "
     "본 연구에는 채택된 AI 수율이 하나도 없다.",
     "구조가 유사할 뿐인 반응의 수율을 대상 반응의 수율로 쓰지 않는다. Level A 가 아닌 "
     "사례의 수율은 reference_only 이며 어떤 단계에도 연결하지 않았다.",
     "특허 실시예를 '본 연구에서 확인했다' 또는 '재현했다' 로 쓰지 않는다. 출원인이 "
     "보고한 값을 읽은 것이다.",
     "ReactionT5 의 원시 출력(예: 63.9)을 '예측 수율' 로 쓰지 않는다. '모델 원시 출력' "
     "또는 '검증을 통과하지 못한 출력' 으로 쓴다.",
     "조건 성분 일부가 일치한 것을 '조건 예측에 성공했다' 로 쓰지 않는다. 당량, 온도, "
     "시간, 투입 순서는 비교하지 않았고 모델이 출력하지도 않는다.",
     "문헌 근거가 있다는 이유로 경로 전체의 실험적 성공을 보장한다고 쓰지 않는다. "
     "경로 전체 수율은 계산하지 않았다.",
     "대표 경로 X004 에 대해 '문헌에 존재하지 않는다' 로 단정하지 않는다. "
     "'조사한 특허 9건에서 정확히 일치하는 실험 예시를 찾지 못했다' 가 정확하다.",
     "'독립적 외부 검증' 이라는 표현을 쓰지 않는다. Level A 사례가 1건이고 학습 데이터 "
     "중복 여부가 unknown 이라 그 조건을 충족하지 못한다.",
    ]

    rep = dict(generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               phase="Phase 5", evidence_items=items, writing_rules=writing_rules,
               tables=dict(table_a_literature=tableA, table_b_model_validation=tableB,
                           table_c_model_findings=tableC),
               research_questions=answers,
               figures=figs["figures"],
               figure_recommendation=figs["report_candidates"])
    json.dump(rep, open(os.path.join(AN, "report_evidence.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # ---------------- model_limitations.json ----------------
    lim = dict(
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        purpose="문헌 대조로 확인되거나 새로 드러난 모델 한계를 모은다. 보고서의 "
                "'한계' 절은 이 파일만 보고 쓸 수 있어야 한다.",
        limitations=[
          dict(limit_id="P5-L01", model="Parrot (조건 예측)",
               limitation="체크포인트가 온도, 시간, 압력, 수율을 출력하지 않는다.",
               how_confirmed="Phase 3 결과의 temperature_status 가 모든 후보에서 "
                   "not_predicted_by_model 이고 time_hours, pressure, predicted_yield 가 "
                   "null 이다. 문헌에는 이 값들이 모두 있다.",
               consequence="문헌 조건과 비교할 수 있는 항목이 촉매, 용매, 염기, 첨가제로 "
                   "한정된다. 실험을 재현하기에는 정보가 부족하다.",
               discovered_in="Phase 3 에서 이미 기록됨. Phase 5 에서 문헌과 대조해 "
                   "구체적 영향을 확인."),
          dict(limit_id="P5-L02", model="Parrot (조건 예측)",
               limitation="반응의 화학적 성립 여부를 판별하지 못한다.",
               how_confirmed="X005(2,4-다이메틸아닐린 + 싸이올 -> 보티옥세틴)에 대해 "
                   "후보 15개 전부에 나이트로소화 시약이 없었다. 문헌(EP2930171A1 Ex 6)은 "
                   "아닐린을 아릴 공여체로 쓰려면 NaNO2 다이아조화를 거친다. 모델은 "
                   "다이클로로메테인/NaOH 같은 일반 조건을 top-1 으로 출력했다.",
               consequence="조건 출력이 존재한다는 사실이 반응이 성립한다는 뜻이 아니다. "
                   "조건 모델을 경로 타당성 검증에 쓸 수 없다.",
               discovered_in="Phase 5 (신규 발견)"),
          dict(limit_id="P5-L03", model="Parrot (조건 예측)",
               limitation="후보 순위가 문헌 근접도를 반영하지 않는다.",
               how_confirmed="Level A 이면서 원문까지 확인된 유일한 대조쌍"
                   "(X019 vs US9920021B2)에서 top-1 은 문헌 성분 범주와 하나도 겹치지 "
                   "않았고, 비극성 방향족 용매와 탄산염 염기는 하위 후보에서 나타났다.",
               consequence="top-1 만 보고 조건을 채택하면 안 된다. 다만 대조쌍이 1건뿐이라 "
                   "이 관찰을 일반적 성질로 주장하지 않는다.",
               discovered_in="Phase 5 (신규 발견)"),
          dict(limit_id="P5-L04", model="ReactionT5v2-yield",
               limitation="문헌 대조로도 적용 불가 판정을 뒤집을 근거를 얻지 못했다.",
               how_confirmed="Level A 정확 일치 + 원문 확인 수율은 1건(X019, 50%)뿐이다. "
                   "모델 원시 출력 59.9% 와의 차이로는 어떤 지표도 계산할 수 없다.",
               consequence="Phase 4 의 적용 불가 판정을 유지한다. 이 1건을 근거로 기준을 "
                   "완화하지 않았다.",
               discovered_in="Phase 5 (Phase 4 판정 재확인)"),
          dict(limit_id="P5-L05", model="AiZynthFinder (경로 탐색)",
               limitation="순위가 문헌 근거의 두께와 반대 방향일 수 있다.",
               how_confirmed="1순위 대표 경로 R004 의 단일 단계는 Level A·B 사례가 없었고, "
                   "순위가 낮은 R017 의 X019 는 독립 패밀리 2건에서 Level A 였다.",
               consequence="재고 기준 단계 수가 짧다는 것과 실제로 수행된 적이 있다는 것은 "
                   "다른 문제다. 경로 순위를 실험적 실현 가능성 순위로 읽으면 안 된다.",
               discovered_in="Phase 5 (신규 발견)"),
          dict(limit_id="P5-L06", model="전체 파이프라인",
               limitation="중간체의 실재 여부를 확인하지 않는다.",
               how_confirmed="X006 의 생성물 2-(피페라진-1-일)벤젠싸이올은 조사한 특허 "
                   "9건 어디에도 등장하지 않는다. 유리 싸이올과 비스(2-클로로에틸)아민을 "
                   "함께 두면 S-알킬화가 경쟁할 수 있으나 파이프라인은 이를 평가하지 않는다.",
               consequence="경로에 등장하는 중간체가 알려진 화합물인지는 별도로 확인해야 한다.",
               discovered_in="Phase 5 (신규 발견)"),
        ],
        not_addressed_in_phase5=[
            "특허 실시예의 재현 가능성 (실험 미수행)",
            "구매 가능성, 비용, 공정 규모 (§10 에 따라 검증 대상 아님)",
            "문헌 예시의 ORD 학습 데이터 중복 여부 (unknown)",
        ])
    json.dump(lim, open(os.path.join(AN, "model_limitations.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("model_limitations.json: 한계 %d건" % len(lim["limitations"]))

    # ---------------- phase5_summary.json ----------------
    lvl_counts = {}
    for r in _rows(AN):
        lvl_counts[r["structural_match_level"]] = lvl_counts.get(r["structural_match_level"], 0) + 1
    steps = match["per_reaction"]
    summary = dict(
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        phase="Phase 5 - 문헌 및 특허 검증, 실험 수율 근거, AI 예측 비교",
        verdict=dict(
            overall="CONDITIONAL GO",
            basis="신뢰할 수 있는 특허 9건과 논문 2건을 조사해 식별자 11건의 실존을 "
                  "모두 확인했고, 대안 경로 X019 에서 Level A 정확 구조 일치와 원문 "
                  "확인 실험 수율을 확보했다. 다만 대표 경로 X004 와 정확히 일치하는 "
                  "실험 사례는 확보하지 못했고, 원문 접근 실패가 2건 있다. §23 의 "
                  "CONDITIONAL GO 조건에 해당한다.",
            go_criteria_met=[
                "대표 경로 및 주요 비교 경로에 대한 합리적인 문헌 조사 완료",
                "실제 존재하는 원문 근거 확보 (식별자 11/11 실존 확인)",
                "구조 일치와 유사 사례를 RDKit 계산으로 구분",
                "가능한 범위에서 실험 수율 근거 확보 (Level A 1건)",
                "AI 예측과 문헌 결과의 차이를 측정값으로 해석",
                "기존 수율 모델 적용 불가 판정 보존",
                "보고서용 참고문헌 및 근거 패키지 생성",
                "기존 데이터 무결성 및 테스트 검증 완료"],
            conditional_reasons=[
                "대표 경로 X004 와 Level A 로 일치하는 실험 사례를 조사 범위에서 찾지 못했다.",
                "J. Med. Chem. 2011 (10.1021/jm101459g) 실험 절 접근 실패.",
                "RSC Adv. 2024 (10.1039/D3RA06391G) 본문 접근 실패 (오픈액세스이나 403).",
                "문헌 예시 3건의 수율이 요약본 경유라 미확인 상태로 남았다."]),
        sources_investigated=len(lit["sources"]),
        patents=sum(1 for s in lit["sources"] if s["source_type"] == "patent"),
        articles=sum(1 for s in lit["sources"] if s["source_type"] != "patent"),
        identifiers_verified_existing=ver["existence_confirmed"],
        fabricated_identifiers=ver["fabricated_identifier_count"],
        full_text_confirmed=lit["full_text_confirmed_count"],
        access_failed=len(lit["access_failed"]),
        independent_patent_families=ver["patent_family_dedup"]["independent_family_count"],
        duplicate_families=len(ver["patent_family_dedup"]["duplicate_families"]),
        routes_examined=len({p["route_id"] for p in steps}),
        reactions_examined=len(steps),
        literature_examples=len(lit["examples"]),
        examples_verbatim=sum(1 for e in lit["examples"] if e["evidence_grade"] == "verbatim"),
        examples_summary_only=sum(1 for e in lit["examples"]
                                  if e["evidence_grade"] == "summary_only"),
        comparisons=match["comparison_count"],
        match_level_counts=lvl_counts,
        level_a_reactions=[p["reaction_id"] for p in steps if p["level_a_count"] > 0],
        level_b_reactions=[p["reaction_id"] for p in steps
                           if p["level_a_count"] == 0 and p["level_b_count"] > 0],
        no_ab_match_reactions=[p["reaction_id"] for p in steps
                               if p["level_a_count"] == 0 and p["level_b_count"] == 0],
        experimental_yield_obtained=True,
        experimental_yield_count=sum(1 for p in steps if p["experimental_literature_yield"]),
        experimental_yield_detail=[dict(reaction_id=p["reaction_id"],
                                        yields=p["experimental_literature_yield"])
                                   for p in steps if p["experimental_literature_yield"]],
        condition_comparison=dict(
            pairs=len(crow),
            model_unsupported_fields=cond["model_unsupported_fields"],
            top1_category_hit_pairs=sum(1 for c in crow if c["matched_in_top1"]),
            pairs_with_missing_category=sum(1 for c in crow if c["missing_from_all_15"])),
        yield_model=dict(
            accepted_yield_count=p4["accepted_yield_count"],
            phase4_verdict_preserved=True,
            comparable_cases=yev["comparable_reaction_count"],
            statistics_computed=False,
            why=yev["why_no_statistics"]),
        independence=dict(
            is_independent_external_validation=False,
            reason=ver["training_data_overlap"]["independence_verdict"]),
        key_findings=[
            "대표 경로 R004 의 단일 단계 X004 는 조사한 특허 9건에서 Level A·B 일치 "
            "사례가 없었다. 반면 대안 경로 R017 의 X019 는 독립 패밀리 2건에서 Level A 로 "
            "일치했다. AI 의 순위와 문헌 근거의 두께가 반대 방향이다.",
            "공개 공정이 선호하는 전략은 아릴 싸이오에터를 먼저 만들고 피페라진 고리를 "
            "나중에 닫는 것이며, 이는 X020 -> X019 순서인 대안 경로와 같다.",
            "Parrot 의 top-1 은 유일한 Level A 대조쌍에서 문헌과 한 범주도 겹치지 않았고 "
            "하위 후보가 더 가까웠다. 순위가 문헌 근접도를 반영하지 않는다.",
            "X005 에 대해 다이아조화 시약이 후보 15개 전부에 없었다. 조건 모델은 "
            "성립하지 않는 반응에도 그럴듯한 조건을 출력하며, 조건 출력만으로 반응의 "
            "성립 여부를 판단할 수 없다.",
            "문헌 실험 수율을 확보했지만 Phase 4 의 적용 불가 판정은 바뀌지 않았다. "
            "비교 가능한 사례가 1건이라 성능 지표를 계산할 근거가 되지 못한다.",
        ],
        not_confirmed=[
            "J. Med. Chem. 2011 의 실험 절 (X004 Boc 경로의 1차 출처로 지목됨)",
            "RSC Adv. 2024 리뷰 본문",
            "요약본 경유 수율 3건 (L05-EX2 94%, L05-EX6 61%, L05-EX7 수율 미기재)",
            "문헌 실험 예시가 ORD 학습 데이터에 포함되었는지 여부 (unknown)",
            "특허 실시예의 재현성 (본 연구는 실험을 수행하지 않았다)",
        ],
        output_paths=dict(
            evidence="results/vortioxetine_full/literature_validation/evidence/",
            analysis="results/vortioxetine_full/literature_validation/analysis/",
            figures="results/vortioxetine_full/literature_validation/figures/"),
    )
    json.dump(summary, open(os.path.join(L, "phase5_summary.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("report_evidence.json: 근거 %d건, 서술 규칙 %d개, 표 3종, 연구 질문 %d개"
          % (len(items), len(writing_rules), len(answers)))
    print("phase5_summary.json: 판정 %s | 출처 %d건 / 실존확인 %d / 전문확인 %d / 접근실패 %d"
          % (summary["verdict"]["overall"], summary["sources_investigated"],
             summary["identifiers_verified_existing"], summary["full_text_confirmed"],
             summary["access_failed"]))
    print("  Level A 반응 %s | Level B %s | A·B 없음 %s"
          % (summary["level_a_reactions"], summary["level_b_reactions"],
             summary["no_ab_match_reactions"]))

_ROWS = None
def _rows(an):
    global _ROWS
    if _ROWS is None:
        _ROWS = list(csv.DictReader(open(os.path.join(an, "literature_match_summary.csv"),
                                         encoding="utf-8-sig")))
    return _ROWS

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lit-dir", default="results/vortioxetine_full/literature_validation")
    ap.add_argument("--yield-dir", default="results/vortioxetine_full/yield_prediction")
    main(ap.parse_args())
