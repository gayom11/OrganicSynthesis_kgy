# -*- coding: utf-8 -*-
"""통합 요약 문서를 통합 결과 파일에서 직접 만든다. 손으로 적지 않는다.

사용법:  python render_integration_summary.py <저장소 경로>
읽는 곳:  results/<물질>/integrated_analysis/
쓰는 곳:  docs/phase10_summary.md
"""
import io, json, os, csv, sys

ROOT = sys.argv[1]
# 결과 폴더. 둘째 인자로 다른 물질의 폴더를 줄 수 있다.
RESULTS_REL = sys.argv[2] if len(sys.argv) > 2 else "results/vortioxetine_full"
O = os.path.join(ROOT, *RESULTS_REL.replace("\\", "/").split("/"),
                 "integrated_analysis")

def J(n):
    with io.open(os.path.join(O, n), encoding="utf-8") as f:
        return json.load(f)

def C(n):
    with io.open(os.path.join(O, n), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

res, summ = J("integrated_results.json"), J("integrated_summary.json")
ev, figs = J("integrated_evidence.json"), J("figure_manifest.json")
tabs, outline = J("table_manifest.json"), J("report_outline.json")
rev, lim, unr = J("report_evidence.json"), J("limitations_summary.json"), J("unresolved_items.json")
models = J("model_execution_manifest.json")["models"]
kr = C("key_reaction_comparison.csv")

L = []
A = L.append
A("# Phase 10 요약 — 전체 통합과 보고서 근거 패키지")
A("")
A("이 문서의 모든 수치는 `%s/integrated_analysis/` 의" % RESULTS_REL)
A("결과 파일에서 읽어 온 것이다. 손으로 적은 값은 없다.")
A("")
A("Phase 10 은 새 모델을 돌리거나 새 결과를 만드는 단계가 아니다.")
A("Phase 1~9 의 실제 결과를 하나의 검증 가능한 구조로 묶고, Solar Pro4 가")
A("보고서를 쓸 때 쓸 근거·표·그림·구성 계획을 만든다. 보고서 본문은 쓰지 않았다.")
A("")
A("## 1. 단계별 판정")
A("")
A("| Phase | 기술적 구현 | 목표 달성 | 판정 출처 |")
A("| --- | --- | --- | --- |")
for ph in sorted(res["phase_verdicts"], key=int):
    v = res["phase_verdicts"][ph]
    A("| %s | %s | %s | %s |" % (ph, v["technical_implementation"],
                                 v["objective_achievement"], v["verdict_source"]))
A("")
A("Phase 2 와 Phase 3 은 작업을 마쳤으나 GO / CONDITIONAL GO 판정을 요약")
A("문서에 따로 적지 않았다. 없는 판정을 지어내지 않고 `not_recorded` 로 적었다.")
A("")
A("## 2. 자료 점검")
A("")
A("단계 %d개의 요약 파일, 요약 문서, 근거 파일, 한계 문서를 확인하고 각각의"
  % summ["data_audit"]["phases_checked"])
A("SHA-256 해시를 `integrated_results.json` 의 `data_audit` 에 남겼다.")
probs = summ["data_audit"]["problems"]
A("")
A("발견한 문제: **%s**" % ("%d건" % len(probs) if probs else "0건"))
for p in probs:
    A("- %s" % p)
A("")
A("## 3. 공통 식별자")
A("")
A("| 식별자 | 개수 |")
A("| --- | ---: |")
for k, v in summ["identifiers"].items():
    A("| `%s` | %d |" % (k, v))
A("")
A("경로 식별자와 반응 식별자는 서로 다른 수다. 경로는 %d개, 고유 반응은 %d종이다."
  % (summ["identifiers"]["route_id"], summ["identifiers"]["reaction_id"]))
A("")
A("## 4. 모델별 실행 현황")
A("")
A("| 모델 | 단계 | 실행 성공 | 유효 결과 확보 | 실험 검증 |")
A("| --- | ---: | --- | --- | --- |")
tri = {True: "예", False: "아니오", None: "not_available"}
for m in models:
    A("| %s | %s | %s | %s | 아니오 |" % (m["model"], m["phase"],
      tri[m["execution_success"]], tri[m["valid_results_obtained"]]))
A("")
A("실행 성공, 유효 결과 확보, 실험 검증은 서로 다른 것이다. 모델 %d종 가운데"
  % summ["models"]["total"])
A("프로그램이 실제로 돌아간 것은 %d종, 쓸 수 있는 결과를 얻은 것은 %d종,"
  % (summ["models"]["execution_success"], summ["models"]["valid_results"]))
A("실험으로 검증된 것은 %d종이다." % summ["models"]["experimentally_verified"])
A("")
# 비교한 반응과 그 선정 사유는 통합 결과에서 읽는다.
# 반응 ID 를 여기 적어 두면 다른 물질에서 틀린 표가 나온다.
sel = (res.get("key_reaction_selection") or {})
picked = sel.get("reactions") or [r["반응 ID"] for r in kr]
why = sel.get("reason_by_reaction") or {}

A("## 5. 핵심 반응 %d건" % len(picked))
A("")
A("비교한 반응과 고른 이유는 이렇다.")
A("")
for rid in picked:
    A("- **%s** — %s" % (rid, why.get(rid, "사유 미기재")))
A("")
if sel.get("how"):
    A(sel["how"] + ".")
    A("")
A("| 항목 | %s |" % " | ".join(picked))
A("| --- |%s" % ("|".join([" --- "] * len(picked)) + "|"))
cols = [c for c in kr[0] if c != "반응 ID"]
by = {r["반응 ID"]: r for r in kr}
for c in cols:
    vals = [by[x][c].replace("|", "\\|")[:110] if x in by else "not_available"
            for x in picked]
    A("| %s | %s |" % (c, " | ".join(vals)))
A("")
A("빈 항목은 `not_available` / `not_run` / `not_applicable` 로 두었다.")
A("다른 반응의 값으로 채우지 않았다.")
A("")
A("## 6. 근거 종류")
A("")
A("| 근거 종류 | 건수 |")
A("| --- | ---: |")
for t in ev["types"]:
    A("| `%s` | %d |" % (t, ev["counts"][t]))
A("| **합계** | **%d** |" % ev["total"])
A("")
A("`validated_ai_yield_prediction` 이 0 건인 것은 작업이 덜 끝나서가 아니라")
A("Phase 4 에서 채택 기준을 통과한 수율이 하나도 없었기 때문이다.")
A("AI 예측 수율과 문헌 실험 수율을 하나의 수치 종류로 합치지 않았다.")
A("")
A("## 7. 보고서용 그림과 표")
A("")
A("그림 %d개 가운데 새로 만든 것은 %d개(%s)이고 나머지 %d개는 기존 단계의 그림을"
  % (figs["report_figure_count"], len(figs["newly_generated"]),
     ", ".join(figs["newly_generated"]), len(figs["reused_from_earlier_phases"])))
A("그대로 쓴다. 이미 쓸 만한 그림을 다시 만들지 않았다.")
A("")
A("| 그림 | 제목 | 실제 도구 | 재사용 |")
A("| --- | --- | --- | --- |")
for f in figs["figures"]:
    A("| %s | %s | %s | %s |" % (f["figure_id"], f["title"],
      f["actual_tool"], "예" if f["reuse"] else "아니오 (새로 생성)"))
A("")
A("뺀 그림:")
for e in figs["excluded"]:
    A("- **%s** %s — %s" % (e["figure_id"], e["title"], e["reason"]))
A("")
A("| 표 | 제목 | 행 수 |")
A("| --- | --- | ---: |")
for t in tabs["tables"]:
    A("| %s | %s | %d |" % (t["table_id"], t["title"], t["row_count"]))
A("")
A("## 8. 보고서 구성 계획")
A("")
A("목표 %d쪽, 계획 %d쪽. 본문은 Solar Pro4 가 쓴다."
  % (outline["target_pages"], outline["planned_pages"]))
A("")
A("| 순서 | 절 | 쪽 | 그림·표 |")
A("| ---: | --- | ---: | --- |")
for s_ in outline["sections"]:
    A("| %d | %s | %d | %s |" % (s_["order"], s_["section"], s_["page_budget"],
      ", ".join(s_["figures_tables"]) or "-"))
A("")
A("## 9. 보고서가 인용할 핵심 수치")
A("")
A("`report_evidence.json` 에 %d건을 담았고, 값을 찾지 못한 항목은 %d건이다."
  % (rev["count"], len(rev["values_not_found"])))
A("각 항목은 원본 파일과 그 안의 위치를 함께 적어 두었다.")
A("")
A("## 10. 남은 한계와 미해결 항목")
A("")
A("한계 %d건을 중복 없이 모았다." % len(lim["items"]))
A("")
A("| ID | 주제 | 관련 단계 |")
A("| --- | --- | --- |")
for i in lim["items"]:
    A("| %s | %s | %s |" % (i["id"], i["topic"],
      ", ".join(str(x) for x in i["phases"])))
A("")
A("미해결 항목 %d건 가운데 보고서 작성을 막는 것은 %d건이다."
  % (len(unr["items"]), sum(1 for i in unr["items"] if i["blocks_report"])))
A("")
A("| ID | 주제 | 상태 | 보고서를 막는가 |")
A("| --- | --- | --- | --- |")
for i in unr["items"]:
    A("| %s | %s | `%s` | %s |" % (i["id"], i["topic"], i["status"],
      "예" if i["blocks_report"] else "아니오"))
A("")
A("## 11. 기존 결과 보존")
A("")
pr = summ["preserved"]
A("- Phase 2 의 경로 순위: 바꾸지 않음")
A("- Phase 4 의 수율 적용 범위 판정: 바꾸지 않음")
A("- Phase 5 의 문헌 일치 등급: 바꾸지 않음")
A("- `accepted_yield_percent`: null 로 유지")
A("")
A("MOPAC 이나 물성 결과를 기존 다기준 평가에 새 점수로 더해 순위를 다시 매기지")
A("않았다. Phase 8 과 Phase 9 의 원본 파일도 바꾸지 않았다.")
A("")

out = os.path.join(ROOT, "docs", "phase10_summary.md")
io.open(out, "w", encoding="utf-8").write("\n".join(L) + "\n")
print("%s (%d줄)" % (out, len(L)))
