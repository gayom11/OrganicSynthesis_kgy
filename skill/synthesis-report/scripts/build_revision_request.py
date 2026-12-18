# -*- coding: utf-8 -*-
"""검증에서 나온 문제를 Solar Pro4 에게 보낼 수정 요청서로 만든다.

보고서 본문은 Solar Pro4 가 쓴다. 코딩 에이전트는 본문을 고치지 않는다.
문제를 찾아 무엇을 어떻게 고쳐야 하는지 적어 돌려줄 뿐이다.

verify_report.py 를 먼저 돌려 report_validation.json 을 만든 뒤에 쓴다.

사용: python build_revision_request.py --root <저장소> [--results-dir ...]
"""
import argparse
import io
import json
import os

DEFAULT_RESULTS_REL = "results/vortioxetine_full"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_REL)
    ap.add_argument("--round", type=int, default=1, help="몇 번째 수정인지")
    a = ap.parse_args()

    root = os.path.abspath(a.root)
    rel = a.results_dir.replace("\\", "/").rstrip("/")
    V = os.path.join(root, *rel.split("/"))
    OUT = os.path.join(V, "report_generation")
    val = os.path.join(OUT, "validation", "report_validation.json")

    if not os.path.isfile(val):
        print("검증 기록이 없다. verify_report.py 를 먼저 돌린다.")
        return 2

    d = json.load(io.open(val, encoding="utf-8"))
    if not d.get("problems"):
        print("고칠 것이 없다. 수정 요청서를 만들지 않는다.")
        return 0

    L = []
    w = L.append
    w("# 보고서 수정 요청 (%d차)" % a.round)
    w("")
    w("앞서 작성한 보고서를 검증했습니다. 아래 항목을 고쳐 주세요.")
    w("")
    w("**전체를 다시 쓰지 마세요.** 지적된 부분만 고치고 나머지는 그대로 "
      "두세요.")
    w("")
    w("검증 대상: `%s` (SHA-256 `%s`)"
      % (d.get("report"), (d.get("report_sha256") or "")[:16]))
    w("")

    n = 0

    # --- 수치 ---
    nc = d.get("number_check") or {}
    if nc.get("problems"):
        n += 1
        w("## %d. 근거를 확인할 수 없는 수치" % n)
        w("")
        w("아래 수치는 분석 결과 파일에서 찾을 수 없었습니다. 검증 기록의 "
          "전체 목록은 `%s` 에 있습니다." % nc.get("output_file"))
        w("")
        w("각 항목을 다음 중 하나로 처리하세요.")
        w("")
        w("- 결과 파일에 있는 값으로 **고친다** (지시문 4절의 "
          "'쓸 수 있는 수치'를 다시 보세요)")
        w("- 근거가 없으면 그 문장을 **지운다**")
        w("- 계산해서 얻은 값이면 **무엇을 어떻게 계산했는지 함께 적는다**")
        w("")
        w("없는 값을 만들어 채우지 마세요.")
        w("")

    # --- 그림 ---
    img = d.get("images") or {}
    if img.get("missing_files"):
        n += 1
        w("## %d. 파일을 찾을 수 없는 그림" % n)
        w("")
        for p_ in img["missing_files"]:
            w("- `%s`" % p_)
        w("")
        w("지시문 5절에 적힌 경로를 그대로 쓰세요. 보고서를 `report/` 에 "
          "저장하므로 경로 앞에 `../` 가 붙습니다.")
        w("")
    if img.get("not_in_manifest"):
        n += 1
        w("## %d. 출처를 알 수 없는 그림" % n)
        w("")
        for p_ in img["not_in_manifest"]:
            w("- `%s`" % p_)
        w("")
        w("이 그림은 이번 분석에서 만든 9개 그림 목록에 없습니다. "
          "지시문 5절의 그림만 쓰세요.")
        w("")

    # --- 참고문헌 ---
    ref = d.get("references") or {}
    unknown = (ref.get("dois_not_in_registry") or []) + \
              (ref.get("patents_not_in_registry") or [])
    if unknown:
        n += 1
        w("## %d. 확인된 출처 목록에 없는 문헌" % n)
        w("")
        for u in unknown:
            w("- `%s`" % u)
        w("")
        w("이번 연구에서 실존을 확인한 출처는 11건뿐입니다. 그 목록에 "
          "없는 문헌은 **지우세요.** 표기만 다른 것이라면 확인된 "
          "표기로 고치세요.")
        w("")
        w("없는 문헌이나 DOI 를 만들어 적지 마세요.")
        w("")

    # --- 쪽수 ---
    pg = d.get("pages") or {}
    verdict = pg.get("verdict", "")
    if verdict.startswith("상한 초과"):
        n += 1
        w("## %d. 분량 초과" % n)
        w("")
        w("현재 %s쪽입니다. 상한은 20쪽, 목표는 17~19쪽입니다."
          % pg.get("pages"))
        w("")
        w("다음 순서로 줄이세요.")
        w("")
        w("1. 같은 내용을 두 번 설명한 곳")
        w("2. 수치를 본문과 표에 중복해 적은 곳 (표만 남깁니다)")
        w("3. 목록을 길게 나열한 곳 (대표 몇 개만 남기고 "
          "전체는 저장소를 가리킵니다)")
        w("")
        w("글자 크기나 여백을 줄이지 마세요. 그림과 표는 지우지 "
          "마세요. 한계 서술도 지우지 마세요.")
        w("")
    elif pg.get("in_target_range") is False and pg.get("pages"):
        n += 1
        w("## %d. 분량 부족" % n)
        w("")
        w("현재 %s쪽으로 목표 17~19쪽에 못 미칩니다."
          % pg.get("pages"))
        w("")
        w("지시문 3절의 절별 쪽 배분과 견주어 짧은 절을 찾아 "
          "보완하세요. 없는 내용을 지어내 늘리지 마세요. 지시문 4절에 "
          "있는데 쓰지 않은 근거가 있는지 먼저 보세요.")
        if img.get("figure_ids_unused"):
            w("")
            w("아직 쓰지 않은 그림: %s"
              % ", ".join(img["figure_ids_unused"]))
        w("")

    w("## 고친 뒤")
    w("")
    w("보고서 전문을 다시 주세요. 무엇을 고쳤는지 짧게 덧붙여 주세요.")

    os.makedirs(os.path.join(OUT, "revisions"), exist_ok=True)
    path = os.path.join(OUT, "revisions",
                        "revision_request_%02d.md" % a.round)
    io.open(path, "w", encoding="utf-8").write("\n".join(L) + "\n")

    print("수정 요청서 %d차: %s"
          % (a.round, os.path.relpath(path, root).replace("\\", "/")))
    print("  항목 %d개" % n)
    for p_ in d["problems"]:
        print("    - %s" % p_)
    print()
    print("이 파일을 OpenCode 의 Solar Pro4 대화에 그대로 붙여 넣으세요.")
    print("본문은 Solar Pro4 가 고칩니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
