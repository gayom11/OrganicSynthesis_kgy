# -*- coding: utf-8 -*-
"""OpenCode 에서 Solar Pro4 로 보고서를 쓸 때 쓸 자료를 모아 둔다.

사용자가 직접 OpenCode 에서 Solar Pro4 를 골라 실행한다. 이 스크립트는
**모델을 호출하지 않는다.** 전달할 입력과 확인할 방법만 만든다.

만드는 것:
  RUN_IN_OPENCODE.md        사용자가 따라 할 순서
  solar_pro4_full_prompt.md SKILL.md 전체 + 지시문을 합친 단일 입력
  input_manifest.json       입력 파일과 해시

사용: python build_opencode_package.py --root <저장소> [--results-dir ...]
"""
import argparse
import hashlib
import io
import json
import os
import re
import sys

DEFAULT_RESULTS_REL = "results/vortioxetine_full"


def target_record(root, rel):
    """대상 물질 기록을 읽는다.

    build_report_prompt.py 가 이미 같은 일을 한다. 같은 로직을 두 번
    적으면 한쪽만 고쳐져 어긋난다. 그래서 그것을 가져다 쓴다.
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        from build_report_prompt import _target_record
    except Exception:
        return {}
    try:
        return _target_record(root, rel) or {}
    except Exception:
        return {}


def substance_slug(rec, rel):
    """보고서 파일 이름에 쓸 물질 이름. 물질마다 달라야 한다."""
    v = rec.get("name") or rec.get("name_en") or ""
    if isinstance(v, str) and v.strip():
        return re.sub(r"[^0-9A-Za-z_\-]+", "_", v.strip()).strip("_").lower()
    base = os.path.basename(rel.rstrip("/"))
    return re.sub(r"_full$", "", base) or "report"


def sha(path):
    return hashlib.sha256(io.open(path, "rb").read()).hexdigest()


def read(path):
    return io.open(path, encoding="utf-8").read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS_REL)
    a = ap.parse_args()
    root = a.root
    rel = a.results_dir.replace("\\", "/").rstrip("/")

    skill_rel = "skill/synthesis-report/SKILL.md"
    prompt_rel = rel + "/integrated_analysis/solar_pro4_report_prompt.md"
    out_dir = os.path.join(root, *rel.split("/"), "report_generation")
    os.makedirs(out_dir, exist_ok=True)

    skill_path = os.path.join(root, *skill_rel.split("/"))
    prompt_path = os.path.join(root, *prompt_rel.split("/"))
    target = target_record(root, rel)
    skill_text = read(skill_path)
    prompt_text = read(prompt_path)

    # --- 단일 입력 파일 ---
    # 하네스의 Skill 로딩 기능에 기대지 않고도 SKILL.md 전체가
    # 모델에 들어가도록 한 파일로 합친다. 요약하지 않는다.
    L = []
    w = L.append
    w("# %s 합성 분석 보고서 작성"
      % (target.get("name_ko") or target.get("name") or "대상 물질"))
    w("")
    w("당신은 이 보고서의 **본문을 쓰는 사람**입니다.")
    w("")
    w("아래는 두 부분입니다.")
    w("")
    w("1. **실행 지침 (SKILL.md 전체)** — 결과를 어떻게 읽고 무엇을 "
      "쓰면 안 되는지")
    w("2. **보고서 작성 지시** — 이번 보고서의 구성, 쓸 수 있는 수치, "
      "그림, 표, 한계")
    w("")
    w("둘 다 읽은 뒤 보고서 본문을 Markdown 으로 작성하세요.")
    w("새로 분석하거나 값을 만들어 내지 마세요. 아래 자료에 있는 것만 "
      "쓰세요.")
    w("")
    w("---")
    w("")
    w("# 1부. 실행 지침 (SKILL.md 전체)")
    w("")
    w("아래는 `%s` 파일의 전문입니다. 줄이거나 건너뛴 부분이 없습니다."
      % skill_rel)
    w("")
    w("````markdown")
    w(skill_text.rstrip())
    w("````")
    w("")
    w("---")
    w("")
    w("# 2부. 보고서 작성 지시")
    w("")
    w("아래는 `%s` 파일의 전문입니다." % prompt_rel)
    w("")
    w(prompt_text.rstrip())
    w("")
    w("---")
    w("")
    w("# 작성 요령")
    w("")
    w("- 출력은 **보고서 본문 Markdown 하나**입니다. 설명이나 "
      "머리말을 앞에 붙이지 마세요.")
    w("- 표지부터 참고문헌까지 **끝까지** 쓰세요. 중간에서 끊지 마세요.")
    w("- 분량 때문에 한 번에 끝내기 어려우면 절 단위로 이어서 쓰되, "
      "앞서 쓴 부분을 다시 쓰지 마세요.")
    w("- 2부 4절에 없는 수치를 쓰지 마세요.")
    w("- 그림은 2부에 적힌 경로로 삽입하세요. 보고서를 `report/` 에 "
      "저장하면 경로 앞에 `../` 를 붙입니다.")
    w("- 한국어로 쓰고, 화학·AI 용어는 필요하면 영어를 병기하세요.")

    full = "\n".join(L) + "\n"
    full_path = os.path.join(out_dir, "solar_pro4_full_prompt.md")
    io.open(full_path, "w", encoding="utf-8").write(full)

    # --- 입력 매니페스트 ---
    inputs = {
        "skill": {"path": skill_rel, "sha256": sha(skill_path),
                  "bytes": os.path.getsize(skill_path),
                  "lines": len(skill_text.splitlines())},
        "prompt": {"path": prompt_rel, "sha256": sha(prompt_path),
                   "bytes": os.path.getsize(prompt_path),
                   "lines": len(prompt_text.splitlines())},
        "combined": {"path": os.path.relpath(full_path, root)
                             .replace("\\", "/"),
                     "sha256": sha(full_path),
                     "bytes": os.path.getsize(full_path),
                     "lines": len(full.splitlines()),
                     "estimated_tokens": round(os.path.getsize(full_path) / 2.5)},
    }

    I = os.path.join(root, *rel.split("/"), "integrated_analysis")
    evidence = {}
    for name in sorted(os.listdir(I)):
        if name.endswith((".json", ".csv", ".md")):
            evidence[rel + "/integrated_analysis/" + name] = \
                sha(os.path.join(I, name))

    manifest = {
        "purpose": "OpenCode 에서 Solar Pro4 에 전달할 입력과 그 해시. "
                   "보고서가 어느 입력에서 나왔는지 추적하기 위한 것이다.",
        "model_to_use": {
            "opencode_id": "upstage/solar-pro4",
            "upstage_alias": "solar-pro-4",
            "upstage_snapshot": "solar-pro-4-260806",
            "base_url": "https://api.upstage.ai/v1",
            "api_key_env": "UPSTAGE_API_KEY",
            "context_tokens": 524288,
            "max_output_tokens": 131072,
            "cost_usd_per_1m": {"input": 0.3, "output": 1.2,
                                "cache_read": 0.06},
            "source": "models.dev 레지스트리와 console.upstage.ai 공식 문서. "
                      "OpenCode 1.18.21 에 이미 등록된 공급자다.",
            "note": "OpenCode 레지스트리는 solar-pro4, Upstage 문서의 현재 "
                    "별칭은 solar-pro-4 다. Upstage 문서가 solar-pro4 를 "
                    "이전 이름이라고 적고 있어 둘 다 같은 모델을 가리킨다.",
        },
        "written_by_coding_agent": False,
        "inputs": inputs,
        "evidence_package_hashes": evidence,
        "figure_files": {},
        "note": "SKILL.md 를 요약하지 않고 전문을 합쳤다. 하네스의 Skill "
                "로딩 기능을 쓰는 경우에도 같은 파일이 들어가는지 확인한다.",
    }
    fm_path = os.path.join(I, "figure_manifest.json")
    if os.path.isfile(fm_path):
        fm = json.load(io.open(fm_path, encoding="utf-8"))
        for f in fm.get("figures", []):
            p = os.path.join(root, *f["image_path"].split("/"))
            if os.path.isfile(p):
                manifest["figure_files"][f["figure_id"]] = {
                    "path": f["image_path"], "sha256": sha(p),
                    "bytes": os.path.getsize(p)}

    man_path = os.path.join(out_dir, "input_manifest.json")
    json.dump(manifest, io.open(man_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # --- 따라 할 순서 ---
    slug = substance_slug(target, rel)
    stem = slug + "_synthesis_report"
    run_name = target.get("name") or slug
    run_smiles = (target.get("smiles") or target.get("canonical_smiles") or "")
    G = []
    g = G.append
    g("# OpenCode 에서 Solar Pro4 로 보고서 쓰기")
    g("")
    g("보고서 본문은 Solar Pro4 가 씁니다. 이 문서는 그 실행 순서입니다.")
    g("")
    g("## 0. 미리 확인한 것")
    g("")
    g("| 항목 | 값 |")
    g("|---|---|")
    g("| OpenCode 모델 이름 | `upstage/solar-pro4` |")
    g("| Upstage 공식 별칭 | `solar-pro-4` (스냅샷 `solar-pro-4-260806`) |")
    g("| 문맥 길이 | 524,288 토큰 |")
    g("| 한 번에 낼 수 있는 출력 | 131,072 토큰 |")
    g("| API 키 환경 변수 | `UPSTAGE_API_KEY` |")
    g("| 비용 | 입력 $0.30 / 출력 $1.20 per 1M 토큰 |")
    g("")
    g("Upstage 는 OpenCode %s 에 **이미 등록된 공급자**입니다. "
      "공급자 설정을 직접 적을 필요가 없습니다." % "1.18.21")
    g("")
    g("이번에 넣을 입력은 약 %s 토큰이라 문맥 512K 에 여유가 큽니다. "
      "19쪽 보고서도 한 번에 끝낼 수 있습니다 (출력 상한 128K)."
      % "{:,}".format(inputs["combined"]["estimated_tokens"]))
    g("")
    g("## 1. 작업 디렉터리")
    g("")
    g("```")
    g(root)
    g("```")
    g("")
    g("OpenCode 를 **이 폴더에서** 여세요. 그림과 결과 파일 경로가 이 "
      "폴더 기준입니다.")
    g("")
    g("```bash")
    g('cd "%s"' % root)
    g("opencode")
    g("```")
    g("")
    g("## 2. Upstage 키 등록")
    g("")
    g("키는 <https://console.upstage.ai/api-keys> 에서 발급합니다.")
    g("")
    g("```bash")
    g("opencode auth login")
    g("#   목록에서 Upstage 를 고르고 키를 붙여 넣습니다.")
    g("```")
    g("")
    g("키가 등록됐는지 확인:")
    g("")
    g("```bash")
    g("opencode models upstage")
    g("#   upstage/solar-pro4 가 보이면 됩니다.")
    g("```")
    g("")
    g("> 키를 이 저장소 안 파일에 적지 마세요. OpenCode 가 자기 "
      "설정에 보관합니다.")
    g("")
    g("## 3. 모델을 Solar Pro4 로 바꾸기")
    g("")
    g("OpenCode 안에서:")
    g("")
    g("```")
    g("/models")
    g("```")
    g("")
    g("목록에서 `upstage/solar-pro4` 를 고릅니다.")
    g("")
    g("> 지금 설정된 기본 모델은 `mindlogic/kimi-k3` 입니다. 보고서를 "
      "쓰는 동안에는 반드시 Solar Pro4 로 바꿔야 합니다. 다른 모델이 "
      "쓴 글을 Solar Pro4 가 썼다고 할 수 없습니다.")
    g("")
    g("쓰는 중에도 확인할 수 있습니다:")
    g("")
    g("```")
    g("/status")
    g("```")
    g("")
    g("## 4. SKILL.md 를 읽히는 방법")
    g("")
    g("두 가지가 있습니다. **(가)를 권합니다.**")
    g("")
    g("### (가) 합쳐 둔 입력 파일 하나를 주기 — 권장")
    g("")
    g("`%s` 에 SKILL.md **전문**과 보고서 작성 지시를 하나로 합쳐 "
      "두었습니다." % inputs["combined"]["path"])
    g("")
    g("OpenCode 대화창에 이렇게 적습니다.")
    g("")
    g("```")
    g("@%s" % inputs["combined"]["path"])
    g("")
    g("이 파일의 지침에 따라 보고서 본문을 작성해 주세요.")
    g("```")
    g("")
    g("`@` 로 파일을 붙이면 전체 내용이 그대로 들어갑니다. 요약이 "
      "아니라 전문이 들어가므로, SKILL.md 를 읽었다는 증빙이 "
      "확실합니다.")
    g("")
    g("### (나) OpenCode 의 Skill 기능 쓰기")
    g("")
    g("OpenCode 는 `~/.config/opencode/skills/<이름>/SKILL.md` 를 "
      "Skill 로 읽습니다. 이 Skill 을 그 자리에 복사하면 됩니다.")
    g("")
    g("```bash")
    g('cp -r "%s/skill/synthesis-report" \\' % root)
    g('   ~/.config/opencode/skills/synthesis-report')
    g("```")
    g("")
    g("이 방식은 모델이 Skill 을 **스스로 불러올 때만** 적용됩니다. "
      "전문이 들어갔는지 확인하기 어렵고, 복사본이 원본과 어긋날 수 "
      "있습니다. 그래서 (가)를 권합니다.")
    g("")
    g("## 5. 전달할 실행 프롬프트")
    g("")
    g("4절 (가)의 세 줄이 곧 실행 프롬프트입니다. 더 적을 것이 "
      "없습니다. 분량·구성·쓸 수 있는 수치·그림 경로·금지 사항이 전부 "
      "그 파일 안에 있습니다.")
    g("")
    g("모델이 중간에 멈추면 이렇게만 적으세요.")
    g("")
    g("```")
    g("이어서 계속 써 주세요. 앞서 쓴 부분은 다시 쓰지 마세요.")
    g("```")
    g("")
    g("## 6. 기존 분석 결과를 다시 쓰는 실행 (report-only)")
    g("")
    g("모델을 다시 돌리지 않고 이미 있는 결과만으로 보고서 자료를 "
      "다시 만드는 방법입니다. 보통은 할 필요가 없습니다. 이미 다 "
      "만들어져 있습니다.")
    g("")
    g("```bash")
    g('cd "%s"' % root)
    g("python skill/synthesis-report/scripts/run_pipeline.py \\")
    g("    --mode report-only \\")
    g("    --name %s \\" % run_name)
    g('    --smiles "%s" \\' % run_smiles)
    g("    --output-dir %s" % rel)
    g("```")
    g("")
    g("이 명령은 역합성·조건·수율·양자화학 계산을 **다시 하지 "
      "않습니다.** 통합 자료와 지시문만 다시 만듭니다.")
    g("")
    g("## 7. 보고서를 저장할 곳")
    g("")
    g("Solar Pro4 가 준 본문을 이 경로에 저장하세요.")
    g("")
    g("```")
    g("report/%s.md" % stem)
    g("```")
    g("")
    g("OpenCode 에게 직접 저장시켜도 됩니다.")
    g("")
    g("```")
    g("작성한 보고서를 report/%s.md 에 저장해 주세요." % stem)
    g("```")
    g("")
    g("변환 결과는 같은 폴더에 생깁니다.")
    g("")
    g("| 파일 | 만드는 것 |")
    g("|---|---|")
    g("| `report/%s.md` | Solar Pro4 |" % stem)
    g("| `report/%s.docx` | 변환 스크립트 |" % stem)
    g("| `report/%s.pdf` | Word |" % stem)
    g("")
    g("검증 기록은 `%s/report_generation/` 아래에 쌓입니다." % rel)
    g("")
    g("## 8. 보고서가 나온 뒤 검증")
    g("")
    g("명령 하나로 다 합니다.")
    g("")
    g("```bash")
    g('cd "%s"' % root)
    g("python skill/synthesis-report/scripts/verify_report.py \\")
    g("    --root . \\")
    g("    --report report/%s.md" % stem)
    g("```")
    g("")
    g("하는 일:")
    g("")
    g("| 순서 | 검사 | 판정 기준 |")
    g("|---|---|---|")
    g("| 1 | 그림 | 본문이 가리킨 파일이 실제로 있는지, "
      "이번 분석의 그림이 맞는지 |")
    g("| 2 | 참고문헌 | DOI·특허 번호가 실존 확인된 11건 안에 "
      "있는지 |")
    g("| 3 | 수치 | 본문의 숫자가 결과 파일에 있는지, 뜻을 바꿔 "
      "쓰지 않았는지 |")
    g("| 4 | DOCX | 교수님 예제와 같은 변환기로 변환 |")
    g("| 5 | PDF | Word 로 변환하고 Word 가 센 쪽수를 받음 |")
    g("| 6 | 쪽수 | 상한 20쪽, 목표 17~19쪽 |")
    g("")
    g("문제가 나오면 **본문을 직접 고치지 않습니다.** 수정 요청서를 "
      "만들어 Solar Pro4 에게 돌려줍니다.")
    g("")
    g("```bash")
    g("python skill/synthesis-report/scripts/build_revision_request.py \\")
    g("    --root . --round 1")
    g("```")
    g("")
    g("만들어진 `%s/report_generation/revisions/revision_request_01.md` "
      "를 OpenCode 의 Solar Pro4 대화에 붙여 넣으면 됩니다." % rel)
    g("")
    g("## 9. 제가 할 일")
    g("")
    g("보고서를 주시면 위 검증을 돌리고 결과를 정리해 드리겠습니다. "
      "본문은 고치지 않습니다.")

    guide_path = os.path.join(out_dir, "RUN_IN_OPENCODE.md")
    io.open(guide_path, "w", encoding="utf-8").write("\n".join(G) + "\n")

    print("OpenCode 입력 묶음")
    print("  따라 할 순서: %s" % os.path.relpath(guide_path, root))
    print("  합친 입력: %s" % os.path.relpath(full_path, root))
    print("    %d줄, %d바이트, 토큰 어림 %d"
          % (inputs["combined"]["lines"], inputs["combined"]["bytes"],
             inputs["combined"]["estimated_tokens"]))
    print("    SKILL.md %d줄 전문 포함 (요약 아님)" % inputs["skill"]["lines"])
    print("  입력 매니페스트: %s" % os.path.relpath(man_path, root))
    print("    근거 파일 해시 %d개, 그림 %d개"
          % (len(evidence), len(manifest["figure_files"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
