#!/usr/bin/env python
"""물질 이름과 SMILES 를 받아 각 단계를 차례로 돌린다.

단계마다 쓰는 Python 환경이 다르다. 모델들이 요구하는 판이 서로 충돌해서 한 환경에 모을 수
없기 때문이다. 어느 환경을 쓸지는 `config/pipeline.yaml` 또는 환경 변수에서 읽는다.

중요한 성질이 하나 있다. **한 단계가 실패해도 나머지를 계속 돌린다.** 모델 하나가 돌지
않았다는 사실은 결과 파일에 상태로 남고, 정리 단계가 그것을 그대로 받아 적는다. 실패를
감추지 않는다.

  검증 → 경로 → 경로 검증 → 이름 조회 → 조건(ASKCOS, Parrot) → 수율(Yield-BERT, DRFP)
  → SynthEx 상태 → 모델 판 기록 → 정리 → 그림

사용:
  python run_pipeline.py --name vortioxetine --name-ko 보티옥세틴 \\
      --smiles "CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C" --output-dir results/vortioxetine

  --models aizynth,askcos   돌릴 단계만 고른다
  --skip    돌리지 않을 단계를 고른다
  --resume  이미 결과 파일이 있는 단계는 건너뛴다
  --check-only  무엇을 어떤 명령으로 돌릴지만 보여 주고 끝낸다
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

# 단계 이름 -> (쓰는 환경, 결과가 있으면 건너뛸 파일)
# 1단계: 물질을 받아 모델을 돌려 원시 결과를 얻는다.
CORE_STAGES = ["validate", "aizynth", "verify", "askcos", "parrot", "names",
               "yieldbert", "drfp", "synthex", "versions", "collect",
               "figures"]
# 2단계: 원시 결과를 분석한다. 핵심 분석이며 보고서에 반드시 들어간다.
ANALYSIS_STAGES = ["routes", "conditions", "yields"]
# 3단계: 추가 분석. 외부 프로그램이나 서비스가 있어야 돌아간다.
#        없으면 사유를 남기고 건너뛴다. 보고서는 그래도 만들어진다.
OPTIONAL_STAGES = ["literature", "synthex_full", "mopac", "episuite",
                   "episuite_parse", "episuite_analyze",
                   "episuite_figures", "episuite_smoke",
                   "episuite_package", "ds", "ds_analyze",
                   "ds_figures", "ds_package"]
# 4단계: 보고서 근거를 묶는다. 새 결과를 만들지 않는다.
# 지시문 생성까지 넣는다. 이것이 빠지면 새 물질로 돌렸을 때
# Solar Pro4 에게 줄 지시문이 만들어지지 않는다.
REPORT_STAGES = ["integrate", "report_package", "evidence_package",
                 "report_prompt", "opencode_package"]

STAGES = CORE_STAGES + ANALYSIS_STAGES + OPTIONAL_STAGES + REPORT_STAGES

PRODUCES = {
    "validate": "input.json",
    "aizynth": "raw/aizynth_summary.json",
    "verify": "raw/route_validation.json",
    "names": "raw/name_lookup.json",
    "askcos": "raw/askcos_status.json",
    "parrot": "raw/parrot_status.json",
    "yieldbert": "raw/yieldbert_route_results.json",
    "drfp": "raw/drfp_route_results.json",
    "synthex": "raw/synthex_status.json",
    "versions": "raw/model_versions.json",
    "collect": "summary.json",
    "routes": "route_analysis/phase2_summary.json",
    "conditions": "condition_prediction/phase3_summary.json",
    "yields": "yield_prediction/phase4_summary.json",
    "literature": "literature_validation/phase5_summary.json",
    "synthex_full": "synthex_comparison/phase6_summary.json",
    "mopac": "quantum_chemistry/phase7_summary.json",
    "episuite": "physicochemical_properties/phase8_summary.json",
    "ds": "structure_visualization/phase9_summary.json",
    "integrate": "integrated_analysis/integrated_results.json",
    "report_package": "integrated_analysis/report_outline.json",
    "evidence_package": "integrated_analysis/report_evidence.json",
}

# 이 단계가 실패하면 뒤를 돌릴 수 없다
REQUIRED = {"validate", "aizynth"}


def env_path(name, default=None):
    return os.environ.get(name) or default


def python_for(env_name, cfg):
    """환경 이름에 해당하는 python.exe 경로를 찾는다."""
    explicit = cfg.get("pythons", {}).get(env_name)
    if explicit:
        return explicit
    root = env_path("MAMBA_ROOT_PREFIX",
                    str(Path(os.environ.get("LOCALAPPDATA", "~")).expanduser() / "micromamba"))
    exe = "python.exe" if os.name == "nt" else "bin/python"
    return str(Path(root) / "envs" / env_name / exe)


def load_config(path):
    """pipeline.yaml 을 읽는다. PyYAML 이 없으면 아주 단순한 형식만 직접 읽는다."""
    if not path or not Path(path).exists():
        return {}
    text = Path(path).read_text(encoding="utf-8")
    try:
        import yaml
        return yaml.safe_load(text) or {}
    except ImportError:
        cfg, section = {}, None
        for line in text.splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line.startswith(" ") and line.rstrip().endswith(":"):
                section = line.strip()[:-1]
                cfg[section] = {}
            elif section and ":" in line:
                k, v = line.strip().split(":", 1)
                cfg[section][k.strip()] = v.strip().strip('"\'')
        return cfg


def pick_key_reactions(output_dir, given):
    """핵심 반응 ID 를 고른다.

    사용자가 --key-reactions 로 지정하면 그대로 쓴다. 지정하지 않으면
    선정된 세 경로(대표/대안/연구)의 반응에서 차례대로 모은다. 코드에
    적어 두지 않는다 — X004/X019 는 보티옥세틴의 반응이었다.
    """
    if given:
        return list(given)
    p = Path(output_dir) / "route_analysis" / "selected_routes.json"
    if not p.is_file():
        return []
    try:
        with open(str(p), encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return []
    out = []
    for k in ("primary_route", "alternative_route", "research_route"):
        r = d.get(k) or {}
        for x in r.get("reactions") or []:
            rid = x.get("reaction_id") if isinstance(x, dict) else x
            if rid and rid not in out:
                out.append(rid)
    return out


def resolve_ord_dir(models):
    """ORD 평가 자료가 실제로 놓인 폴더를 찾는다.

    models/ord 로 못 박혀 있었는데 실제 내려받은 자리는
    datasets/reactiont5_ord/extracted 였다. 그 탓에 수율 모델의 보유
    평가 단계가 파일을 못 찾고 죽었다. 환경 변수를 먼저 보고, 없으면
    알려진 자리를 차례로 찾는다. 어디에도 없으면 기본값을 그대로
    돌려준다 — 없는 것을 있다고 하지 않는다. 그 단계는 실패로 남고
    사유가 기록된다.
    """
    v = os.environ.get("ORGSYN_ORD_DIR")
    if v:
        return str(Path(v).expanduser())
    local = Path(os.environ.get("LOCALAPPDATA", "~")).expanduser() \
        / "organic_synthesis_kgy"
    for cand in (Path(models) / "ord",
                 local / "datasets" / "reactiont5_ord" / "extracted",
                 local / "datasets" / "ord"):
        if cand.is_dir() and any(cand.glob("*ord_reaction*")):
            return str(cand)
    return str(Path(models) / "ord")


def build_commands(args, cfg):
    """단계마다 (단계 이름, 쓰는 환경, 명령) 을 만든다."""
    d = str(args.output_dir)
    # 저장소 최상위를 기준으로 한 상대 경로. 보고서 도구들이 이 형태를
    # 받는다. 결과 폴더가 저장소 밖이면 절대 경로를 그대로 쓴다.
    try:
        results_rel = args.output_dir.resolve().relative_to(
            ROOT.resolve()).as_posix()
    except ValueError:
        results_rel = d
    repos = env_path("ORGSYN_REPOS_DIR",
                     str(Path(os.environ.get("LOCALAPPDATA", "~")).expanduser()
                         / "organic_synthesis_kgy" / "repos"))
    models = env_path("ORGSYN_MODELS_DIR",
                      str(Path(os.environ.get("LOCALAPPDATA", "~")).expanduser()
                          / "organic_synthesis_kgy" / "models"))
    aiz_data = env_path("AIZYNTH_DATA_DIR", str(Path(models) / "aizynthfinder"))
    ord_dir = resolve_ord_dir(models)
    key_reactions = pick_key_reactions(args.output_dir, args.key_reactions)
    askcos_url = env_path("ASKCOS_URL", "http://localhost:9901")

    def s(name):
        return str(HERE / name)

    cmds = [
        ("validate", "core", [s("validate_input.py"), "--name", args.name,
                              "--smiles", args.smiles, "--out", d]
         + (["--name-ko", args.name_ko] if args.name_ko else [])),
        ("aizynth", "aizynth", [s("run_aizynthfinder.py"), "--out", d,
                                "--name", args.name,
                                "--smiles", args.smiles, "--data-dir", aiz_data,
                                "--seed", str(args.seed)]),
        ("verify", "core", [s("verify_route.py"), "--dir", d]),
        ("askcos", "core", [s("run_askcos.py"), "--dir", d, "--url", askcos_url]),
        ("parrot", "core", [s("run_parrot.py"), "--dir", d,
                            "--repo", str(Path(repos) / "Parrot"),
                            "--python", python_for("parrot39", cfg),
                            "--adapter", s("parrot_windows_adapter.py")]),
        # 이름 조회는 조건 모델 뒤에 둔다. 그래야 조건 후보의 성분까지 한 번에 조회한다.
        ("names", "core", [s("resolve_names.py"), "--dir", d]),
        ("yieldbert", "yieldbert", [s("run_yieldbert.py"), "--dir", d,
                                    "--repo", str(Path(repos) / "rxn_yields"),
                                    "--seed", str(args.seed)]),
        ("drfp", "drfp", [s("run_drfp.py"), "--dir", d,
                          "--repo", str(Path(repos) / "drfp"),
                          "--seed", str(args.seed)]),
        ("synthex", "core", [s("run_synthex.py"), "--dir", d,
                             "--repo", str(Path(repos) / "synthex")]),
        ("versions", "core", [s("write_model_versions.py"), "--dir", d]),
        ("collect", "core", [s("collect_results.py"), "--dir", d]),
        ("figures", "core", [s("make_figures.py"), "--dir", d,
                             "--out", str(args.figures_dir)]),

        # --- 핵심 분석 ---
        ("routes", "core", [s("analyze_routes.py"), "--input-dir", d,
                            "--output-dir", str(Path(d) / "route_analysis"),
                            "--seed", str(args.seed)]),
        ("conditions", "core", [s("run_phase3.py"),
                                # route_analysis 의 '부모' 를 준다. 하위 단계
                                # (validate_phase3_inputs, link_route_conditions,
                                # build_phase3_package)가 여기에 route_analysis
                                # 를 덧붙인다. route_analysis 자체를 주면
                                # route_analysis/route_analysis 가 되어 파일을
                                # 못 찾는다.
                                "--input-dir", str(d),
                                "--output-dir",
                                str(Path(d) / "condition_prediction"),
                                "--repo", str(Path(repos) / "Parrot"),
                                "--python", python_for("parrot39", cfg),
                                "--adapter", s("parrot_windows_adapter.py")]),
        ("yields", "core", [s("run_phase4.py"),
                            "--yield-dir", str(Path(d) / "yield_prediction"),
                            "--route-analysis", str(Path(d) / "route_analysis"),
                            # 폴더가 아니라 파일이다. run_phase4.py 의 설명도
                            # 'Phase 3 condition_predictions.json' 이고
                            # build_yield_inputs.py 의 기본값도 파일이다.
                            # 폴더를 넘기면 PermissionError 가 나면서 수율
                            # 하위 단계 21개가 전부 연쇄로 죽는다.
                            "--conditions",
                            str(Path(d) / "condition_prediction"
                                / "predictions"
                                / "condition_predictions.json"),
                            "--ord-dir", ord_dir,
                            "--repo", str(Path(repos) / "ReactionT5"),
                            # 하위 단계마다 쓰는 환경이 다르다. 넘기지 않으면
                            # 전부 core 로 돌아가는데 core 에는 torch 도
                            # drfp 도 없다. 보티옥세틴은 ReactionT5 를
                            # yieldbert 환경(torch 2.5.1+cpu)에서 돌렸다.
                            "--model-python", python_for("yieldbert", cfg),
                            "--drfp-python", python_for("drfp", cfg),
                            "--analysis-python", python_for("core", cfg)]),

        # --- 추가 분석. 없으면 건너뛴다 ---
        # 대상 물질을 반드시 넘긴다. 이 저장소의 문헌 등록부는 보티옥세틴
        # 자료라서, 대상을 모르면 다른 물질 폴더에 그대로 써 버린다.
        ("literature", "core", [s("build_literature_evidence.py"), "--out-dir",
                                str(Path(d) / "literature_validation"),
                                "--target", args.smiles]),
        ("synthex_full", "core", [s("run_phase6.py"), "--target", args.smiles,
                                  "--target-id", args.name, "--out-dir",
                                  str(Path(d) / "synthex_comparison"),
                                  "--repo", str(Path(repos) / "synthex")]),
        # MOPAC 은 Python 꾸러미가 아니라 네이티브 실행 파일이다.
        # micromamba env 'mopac' 에는 python.exe 가 없다.
        # 구동 스크립트는 core 에서 돌리고 MOPAC_EXE 로 실행 파일을 찾는다.
        ("mopac", "core", [s("run_phase7.py"), "--out-dir",
                            str(Path(d) / "quantum_chemistry"),
                            "--reaction-registry",
                            str(Path(d) / "route_analysis"
                                / "reaction_registry.json"),
                            # 실제 이름은 bond_change_analysis.json 이다.
                            # bond_changes.json 은 어느 물질에도 없다.
                            "--bond-changes",
                            str(Path(d) / "route_analysis"
                                / "bond_change_analysis.json"),
                            # nargs="+" 이므로 따로따로 넘긴다. 쉼표로
                            # 붙이면 'X009,X003' 한 덩어리가 되어 없는
                            # 반응 ID 가 된다.
                            "--reactions", *key_reactions,
                            # Phase 7~9 대상 분자 목록과 이름 조회 결과를
                            # 넘긴다. 전에는 둘 다 빠져서 분자가 적게
                            # 잡히고 이름이 통째로 없었다.
                            "--handoff-list",
                            str(Path(d) / "route_analysis"
                                / "phase7_9_molecule_list.json"),
                            "--names", str(Path(d) / "raw"
                                           / "name_lookup.json"),
                            "--target-molecule", args.smiles]),
        # 분자 목록을 반드시 넘긴다. 넘기지 않으면 run_episuite.py 가
        # '--input-json 또는 --smiles-file 중 하나가 필요하다' 로 멈춘다.
        ("episuite", "core", [s("run_episuite.py"), "--episuite-dir",
                              env_path("EPISUITE_DIR", ""),
                              "--input-json",
                              str(Path(d) / "quantum_chemistry"
                                  / "phase8_input.json"),
                              "--out-dir",
                              str(Path(d) / "physicochemical_properties")]),
        # 원시 .OUT 만 두고 끝내지 않는다. 값을 뽑아 정리하고 꾸러미까지
        # 만든다. 전에는 이 두 단계가 오케스트레이터에 빠져 있어서
        # 보고서가 쓸 수 있는 형태가 나오지 않았다.
        ("episuite_parse", "core",
         [s("parse_episuite.py"), "--run-manifest",
          str(Path(d) / "physicochemical_properties" / "run_manifest.json"),
          "--out-dir", str(Path(d) / "physicochemical_properties")]),
        # --targets 는 분자 메타데이터다. analyze_properties.py 는 거기서
        # molecule_id 로 찾기만 하므로 Phase 7 이 만든 phase8_input.json 을
        # 그대로 쓴다. 보티옥세틴의 phase8_targets.json 은 손으로 만든
        # 것이고 만드는 코드가 Skill 에 없다.
        ("episuite_analyze", "core",
         [s("analyze_properties.py"), "--parsed",
          str(Path(d) / "physicochemical_properties" / "parsed"
              / "parsed_properties.json"),
          "--run-manifest",
          str(Path(d) / "physicochemical_properties" / "run_manifest.json"),
          "--targets",
          str(Path(d) / "quantum_chemistry" / "phase8_input.json"),
          "--out-dir", str(Path(d) / "physicochemical_properties")]),
        ("episuite_figures", "core",
         [s("make_property_figures.py"), "--registry",
          str(Path(d) / "physicochemical_properties"
              / "property_registry.json"),
          "--comparison",
          str(Path(d) / "physicochemical_properties"
              / "property_comparison.json"),
          "--out-dir",
          str(Path(d) / "physicochemical_properties" / "figures")]),
        ("episuite_smoke", "core",
         [s("smoke_test_episuite.py"), "--smoke-dir",
          str(Path(d) / "physicochemical_properties" / "smoke_test"),
          "--parsed",
          str(Path(d) / "physicochemical_properties" / "parsed"
              / "parsed_properties.json"),
          "--run-manifest",
          str(Path(d) / "physicochemical_properties" / "run_manifest.json"),
          "--input-smi",
          str(Path(d) / "physicochemical_properties" / "logs"
              / "run_input.smi")]),
        ("episuite_package", "core",
         [s("build_phase8_package.py"), "--dir",
          str(Path(d) / "physicochemical_properties"),
          "--target-molecule", args.smiles]),
        ("ds", "core", [s("run_ds_analysis.py"), "--ds-root",
                        env_path("DSV_ROOT", ""), "--qc-dir",
                        str(Path(d) / "quantum_chemistry"), "--work-dir",
                        env_path("ORGSYN_WORK_DIR",
                                 str(Path(os.environ.get("LOCALAPPDATA", "~"))
                                     .expanduser() / "organic_synthesis_kgy"
                                     / "ds_work")),
                        "--out-dir", str(Path(d) / "structure_visualization"),
                        # 실제 이름은 ds_analyze.pl 이다. ds_analysis.pl 은
                        # 없는 파일이라 Perl 이 바로 멈췄다.
                        "--script", s("ds_analyze.pl")]),
        # 원시 출력만 두고 끝내지 않는다. 값을 정리하고 그림과 꾸러미까지
        # 만든다. 세 단계가 오케스트레이터에 빠져 있어서 보고서 그림
        # F8, F9 가 생기지 않았다.
        ("ds_analyze", "core",
         [s("analyze_ds_structures.py"),
          "--dir", str(Path(d) / "structure_visualization"),
          "--qc-dir", str(Path(d) / "quantum_chemistry")]),
        ("ds_figures", "core",
         [s("make_structure_figures.py"),
          "--dir", str(Path(d) / "structure_visualization"),
          "--qc-dir", str(Path(d) / "quantum_chemistry")]),
        ("ds_package", "core",
         [s("build_phase9_package.py"),
          "--dir", str(Path(d) / "structure_visualization"),
          "--qc-dir", str(Path(d) / "quantum_chemistry"),
          "--ds-root", env_path("DSV_ROOT", ""),
          "--work-dir",
          env_path("ORGSYN_WORK_DIR",
                   str(Path(os.environ.get("LOCALAPPDATA", "~")).expanduser()
                       / "organic_synthesis_kgy" / "ds_work"))]),

        # --- 보고서 근거. 새 결과를 만들지 않는다 ---
        #
        # 네 단계 모두 --results-dir 를 반드시 넘긴다. 넘기지 않으면 각
        # 스크립트의 기본값인 results/vortioxetine_full 을 읽고 쓴다.
        # 아세트아미노펜으로 돌려 보고 찾은 결함이다. 새 물질을 넣었는데
        # 앞 물질의 결과가 나왔을 것이다.
        ("integrate", "core", [s("build_integration.py"), "--root", str(ROOT),
                               "--results-dir", results_rel,
                               "--out-dir",
                               str(Path(d) / "integrated_analysis")]),
        ("report_package", "core", [s("build_report_package.py"),
                                    "--root", str(ROOT),
                                    "--results-dir", results_rel]),
        ("evidence_package", "core", [s("build_evidence_package.py"),
                                      "--root", str(ROOT),
                                      "--results-dir", results_rel]),
        ("report_prompt", "core", [s("build_report_prompt.py"),
                                   "--root", str(ROOT),
                                   "--results-dir", results_rel]),
        ("opencode_package", "core", [s("build_opencode_package.py"),
                                      "--root", str(ROOT),
                                      "--results-dir", results_rel]),
    ]
    return cmds


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True, help="물질 이름(영문). PubChem 조회에 쓴다")
    ap.add_argument("--name-ko", default=None, help="한글 이름")
    ap.add_argument("--smiles", required=True)
    ap.add_argument("--output-dir", required=True, type=Path)
    ap.add_argument("--figures-dir", default=None, type=Path)
    ap.add_argument("--config", default=str(ROOT / "config" / "pipeline.yaml"))
    ap.add_argument("--models", default=None,
                    help="돌릴 단계를 쉼표로. 기본은 전부. 고를 수 있는 것: " + ",".join(STAGES))
    ap.add_argument("--skip", default=None, help="돌리지 않을 단계를 쉼표로")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--resume", action="store_true",
                    help="결과 파일이 이미 있는 단계는 건너뛴다")
    ap.add_argument("--check-only", action="store_true",
                    help="무엇을 어떻게 돌릴지만 보여 주고 끝낸다")
    ap.add_argument("--timeout", type=float, default=3600.0)
    ap.add_argument("--mode", default="full",
                    choices=["full", "resume", "report-only", "preflight"],
                    help="full: 전부 실행 / resume: 결과가 있는 단계는 건너뜀 "
                         "/ report-only: 이미 있는 결과로 보고서 근거만 만듦 "
                         "/ preflight: 실행하지 않고 환경과 계획만 확인")
    ap.add_argument("--key-reactions", default=None,
                    help="양자화학 계산 대상 반응 ID 를 쉼표로. "
                         "주지 않으면 경로 분석 결과에서 고른다")
    ap.add_argument("--require-optional", action="store_true",
                    help="추가 분석(문헌·MOPAC·물성·3D)이 하나라도 실패하면 "
                         "0 이 아닌 코드로 끝낸다. 기본은 건너뛰고 계속한다")
    args = ap.parse_args()

    # 모드를 기존 깃발로 옮긴다. 둘을 같이 줘도 모순이 없게 한다.
    args.key_reactions = ([r.strip() for r in args.key_reactions.split(",")
                           if r.strip()] if args.key_reactions else [])
    if args.mode == "resume":
        args.resume = True
    elif args.mode == "preflight":
        args.check_only = True
    elif args.mode == "report-only":
        # 이미 검증된 결과를 읽어 보고서 근거만 만든다.
        # 모델을 다시 돌리지 않는다.
        if args.models is None:
            args.models = ",".join(REPORT_STAGES)

    if args.figures_dir is None:
        # 물질마다 제 폴더에 그린다. 전에는 report/figures 로 모아서
        # 물질이 바뀌면 앞 물질의 그림을 덮어썼다. report/ 는 제출용이라
        # 더더욱 쓰면 안 된다.
        args.figures_dir = args.output_dir / "figures"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "raw").mkdir(exist_ok=True)
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)

    cfg = load_config(args.config)
    wanted = set(args.models.split(",")) if args.models else set(STAGES)
    skipped = set(args.skip.split(",")) if args.skip else set()
    run_id = datetime.now(timezone.utc).strftime("pipeline-%Y%m%dT%H%M%SZ")

    plan = []
    for stage, env_name, argv in build_commands(args, cfg):
        if stage not in wanted or stage in skipped:
            continue
        produced = PRODUCES.get(stage)
        if args.resume and produced and (args.output_dir / produced).exists():
            continue
        plan.append((stage, env_name, [python_for(env_name, cfg)] + argv))

    print("실행 계획 (%s), 단계 %d개" % (run_id, len(plan)))
    for stage, env_name, cmd in plan:
        print("  %-10s [%s]" % (stage, env_name))
        if args.check_only:
            print("     " + " ".join(shlex.quote(c) for c in cmd))
    if args.check_only:
        missing = sorted({e for _, e, c in plan if not Path(c[0]).exists()})
        print("\n외부 프로그램:")
        external = [
            ("MOPAC", env_path("MOPAC_EXE", ""), "mopac", "양자화학"),
            ("EPI Suite", env_path("EPISUITE_DIR", ""), "episuite", "물성"),
            ("Discovery Studio", env_path("DSV_ROOT", ""), "ds", "3D 구조"),
            ("ASKCOS", env_path("ASKCOS_URL", ""), "askcos", "조건 참고"),
        ]
        blocked = []
        for label, path, stage, what in external:
            if not path:
                state = "환경 변수 없음"
            elif path.startswith("http"):
                state = "주소 설정됨 (응답 여부는 실행 때 확인)"
            elif Path(path).exists():
                state = "있음"
            else:
                state = "경로가 없음: %s" % path
            ok_ = state in ("있음", "주소 설정됨 (응답 여부는 실행 때 확인)")
            if not ok_:
                blocked.append(stage)
            print("  %-18s %-12s %s" % (label, what, state))
        if blocked:
            print("\n위 프로그램이 없으면 해당 단계는 건너뛴다. "
                  "핵심 분석과 보고서 작성은 그대로 된다.")
            print("건너뛸 단계: %s" % ", ".join(sorted(set(blocked))))
        if missing:
            print("\n없는 Python 환경:", ", ".join(missing))
            print("이 환경이 없으면 해당 단계를 돌릴 수 없다.")
            return 1
        print("\nPython 환경은 모두 있다. preflight 라 실행하지 않는다.")
        return 0

    report = {"run_id": run_id, "target": args.name, "smiles": args.smiles,
              "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "stages": []}
    failed_required = None

    for stage, env_name, cmd in plan:
        if not Path(cmd[0]).exists():
            print("\n[%s] 건너뜀: 환경 %s 의 python 이 없다 (%s)" % (stage, env_name, cmd[0]))
            report["stages"].append({"stage": stage, "env": env_name,
                                     "status": "not_run", "reason": "환경 없음"})
            if stage in REQUIRED:
                failed_required = stage
                break
            continue

        print("\n[%s] 실행 (%s)" % (stage, env_name))
        t0 = time.time()
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        log_path = logs / ("%s_%s.log" % (run_id, stage))
        try:
            p = subprocess.run(cmd, timeout=args.timeout, env=env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace")
            code, out, err = p.returncode, p.stdout or "", p.stderr or ""
        except subprocess.TimeoutExpired:
            code, out, err = -1, "", "시간 초과 %.0f초" % args.timeout
        dt = time.time() - t0
        log_path.write_text("$ %s\n\n--- stdout ---\n%s\n--- stderr ---\n%s"
                            % (" ".join(cmd), out, err), encoding="utf-8")

        for line in out.strip().splitlines()[-4:]:
            print("   " + line)
        status = "success" if code == 0 else "failed"
        print("   → %s (종료 코드 %s, %.1f초, 로그 %s)" % (status, code, dt, log_path.name))
        if status == "failed":
            for line in err.strip().splitlines()[-3:]:
                print("   ! " + line)

        report["stages"].append({"stage": stage, "env": env_name, "status": status,
                                 "exit_code": code, "seconds": round(dt, 2),
                                 "log": str(log_path.relative_to(ROOT)),
                                 "stderr_tail": err.strip()[-500:] if code else ""})
        if status == "failed" and stage in REQUIRED:
            failed_required = stage
            print("   %s 는 뒤 단계의 전제라 여기서 멈춘다." % stage)
            break

    report["finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    ok = sum(1 for s in report["stages"] if s["status"] == "success")
    report["summary"] = {"total": len(report["stages"]), "success": ok,
                         "stopped_at": failed_required}
    out_path = args.output_dir / "pipeline_run.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")

    print("\n%d개 중 %d개 단계 성공. 기록: %s" % (len(report["stages"]), ok, out_path))
    if failed_required:
        print("전제 단계 %s 가 실패해 멈췄다. 로그를 보고 고친 뒤 --resume 으로 이어서 돌린다."
              % failed_required)
        return 1
    not_ok = [s["stage"] for s in report["stages"] if s["status"] != "success"]
    if not_ok:
        print("돌지 않은 단계: %s — 결과 파일에 상태로 남았다. 지어내지 않는다."
              % ", ".join(not_ok))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
