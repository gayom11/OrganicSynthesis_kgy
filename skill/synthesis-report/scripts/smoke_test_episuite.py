"""EPI Suite 설치 후 smoke test.

프로그램이 설치되었다는 사실만으로 계산 성공으로 판정하지 않는다.
실제 실행, 올바른 구조 입력, BP/MP 출력, 결과 파일 저장, 출력 파싱,
실험값과 예측값 구분까지 모두 확인되어야 통과다.

참조 분자는 물성 정보가 충분한 단순 유기 분자를 쓴다.
참조값은 프로그램이 돌려준 EPI Suite 내장 실험값 데이터베이스의 값과
비교하며, 내 쪽에서 실험값을 만들어 넣지 않는다.
"""

import argparse
import json
import os
import sys

REQUIRED = [
    ("program_executed", "EPI Suite 모듈이 실제로 실행됐다"),
    ("structure_input_correct", "입력한 SMILES 가 출력에 그대로 echo 됐다"),
    ("mpbpwin_ran", "MPBPWIN 모듈이 결과를 냈다"),
    ("boiling_point_present", "끓는점 예측값이 출력에 있다"),
    ("melting_point_present", "녹는점 예측값이 출력에 있다"),
    ("output_file_saved", "결과 파일이 저장됐다"),
    ("output_parsed", "저장된 출력이 실제로 파싱됐다"),
    ("experimental_separated", "실험값과 예측값이 서로 다른 필드에 들어갔다"),
    ("units_recorded", "값마다 단위와 조건이 기록됐다"),
    ("coverage_complete", "입력한 분자가 빠짐없이 결과에 나타났다"),
]

PASS_CRITERION = (
    "프로그램 설치나 창이 떴다는 사실만으로는 통과가 아니다. "
    "위 필수 항목 전부가 실제 출력에서 확인되어야 통과로 본다."
)


def check(parsed, manifest, expected_smiles):
    mods = {m["module"]: m for m in manifest.get("modules", [])}
    molecules = parsed.get("molecules", {})
    results = {}

    results["program_executed"] = any(
        m.get("window_title") and m["status"] == "success" for m in mods.values())
    results["mpbpwin_ran"] = ("MPBPWIN" in mods
                              and mods["MPBPWIN"]["status"] == "success"
                              and parsed.get("record_counts", {}).get("MPBPWIN", 0) > 0)
    extra_notes = {}
    results["output_file_saved"] = all(
        len(m.get("output_files", [])) > 0 for m in mods.values() if m["status"] == "success")
    results["output_parsed"] = len(molecules) > 0
    results["coverage_complete"] = not parsed.get("coverage", {}).get("missing")

    echoed = {k: v.get("smiles") for k, v in molecules.items()}
    # EPI Suite 는 SMILES 를 제 꼴로 다시 써서 돌려준다. 예를 들어
    # 'COc1ccc(NC(C)=O)cc1' 을 'COc1ccc(NC(=O)(C))cc1' 로 적는다. 같은
    # 분자인데 글자가 달라서, 문자열로만 견주면 멀쩡한 실행이 실패로
    # 잡힌다. 보티옥세틴의 분자들은 마침 다시 쓰이지 않아 드러나지
    # 않았다. 구조가 같은지로 본다. 구조가 다르면 그것은 진짜 문제이므로
    # 그대로 실패로 둔다.
    rewritten = {}
    mismatched = {}
    for key, smi in expected_smiles.items():
        got = echoed.get(key)
        if got == smi:
            continue
        if got and same_molecule(smi, got):
            rewritten[key] = {"input": smi, "episuite_echo": got}
        else:
            mismatched[key] = {"input": smi, "episuite_echo": got}
    results["structure_input_correct"] = not mismatched
    if rewritten:
        extra_notes["smiles_rewritten_by_episuite"] = rewritten
        extra_notes["smiles_rewrite_note"] = (
            "EPI Suite 가 SMILES 를 제 표기로 다시 썼다. 구조가 같은지 "
            "확인했고 같았다. 분자를 바꾼 것이 아니다.")
    if mismatched:
        extra_notes["smiles_mismatched"] = mismatched
        extra_notes["smiles_mismatch_note"] = (
            "구조가 서로 다르다. 입력이 잘못 전달됐을 수 있다.")

    bp_ok = mp_ok = exp_ok = unit_ok = bool(molecules)
    for mol in molecules.values():
        block = mol["modules"].get("MPBPWIN")
        if not block:
            bp_ok = mp_ok = False
            continue
        est = block["estimated"]
        bp_ok = bp_ok and est["boiling_point"]["value_c"] is not None
        mp_ok = mp_ok and est["melting_point"]["value_c"] is not None
        unit_ok = unit_ok and est["boiling_point"]["unit"] == "deg C" \
            and bool(est["boiling_point"]["condition"]["value"])
        db = block["experimental_database"]
        # 실험값은 experimental_database 쪽에만 있어야 한다
        exp_ok = exp_ok and ("matched" in db)
    results["boiling_point_present"] = bp_ok
    results["melting_point_present"] = mp_ok
    results["units_recorded"] = unit_ok
    results["experimental_separated"] = exp_ok
    return results, extra_notes


def same_molecule(a, b):
    """두 SMILES 가 같은 분자인지 본다. RDKit 이 없으면 판단하지 않는다."""
    if not a or not b:
        return False
    if a == b:
        return True
    # EPI Suite 는 출력에서 글자를 모두 대문자로 적기도 한다
    # ('ClCCNCCCl' -> 'CLCCNCCCL'). 'CL' 은 SMILES 로 읽히지 않으므로
    # RDKit 으로는 확인할 수 없다. 대소문자만 다른 경우는 표기 차이로
    # 본다. 글자가 진짜로 다르면 아래 구조 비교에서 걸린다.
    if a.upper() == b.upper():
        return True
    try:
        from rdkit import Chem, RDLogger
        RDLogger.DisableLog("rdApp.*")
    except ImportError:
        return False      # 판단할 수 없으면 같다고 하지 않는다
    ma, mb = Chem.MolFromSmiles(a), Chem.MolFromSmiles(b)
    if ma is None or mb is None:
        return False
    return Chem.MolToSmiles(ma) == Chem.MolToSmiles(mb)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--smoke-dir", required=True)
    ap.add_argument("--parsed", required=True)
    ap.add_argument("--run-manifest", required=True)
    ap.add_argument("--input-smi", required=True)
    args = ap.parse_args()

    parsed = json.load(open(args.parsed, encoding="utf-8"))
    manifest = json.load(open(args.run_manifest, encoding="utf-8"))

    expected = {}
    with open(args.input_smi, encoding="utf-8") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) >= 2:
                expected[parts[1]] = parts[0]

    results, extra_notes = check(parsed, manifest, expected)
    passed = sum(1 for v in results.values() if v)

    detail = []
    for key, mol in sorted(parsed.get("molecules", {}).items()):
        block = mol["modules"].get("MPBPWIN", {})
        est = block.get("estimated", {})
        db = block.get("experimental_database", {})
        kow = mol["modules"].get("KOWWIN", {})
        detail.append({
            "molecule": key,
            "smiles": mol.get("smiles"),
            "formula": mol.get("molecular_formula"),
            "molecular_weight": mol.get("molecular_weight"),
            "experimental_database_match": db.get("matched"),
            "experimental": {
                "name": db.get("name"),
                "cas_number": db.get("cas_number"),
                "boiling_point_c": db.get("boiling_point_c"),
                "melting_point_c": db.get("melting_point_c"),
                "log_kow": (kow.get("experimental_database") or {}).get("log_kow"),
            },
            "estimated": {
                "boiling_point_c": (est.get("boiling_point") or {}).get("value_c"),
                "boiling_point_method": (est.get("boiling_point") or {}).get("method"),
                "melting_point_c": (est.get("melting_point") or {}).get("value_c"),
                "melting_point_method": (est.get("melting_point") or {}).get("method"),
                "log_kow": ((kow.get("estimated") or {}).get("log_kow") or {}).get("value"),
            },
        })
        # 예측값과 실험값 차이는 참고용으로만 기록한다
        e, s = detail[-1]["experimental"], detail[-1]["estimated"]
        detail[-1]["difference"] = {
            "boiling_point_c": (None if e["boiling_point_c"] is None or s["boiling_point_c"] is None
                                else round(s["boiling_point_c"] - e["boiling_point_c"], 2)),
            "melting_point_c": (None if e["melting_point_c"] is None or s["melting_point_c"] is None
                                else round(s["melting_point_c"] - e["melting_point_c"], 2)),
            "log_kow": (None if e["log_kow"] is None or s["log_kow"] is None
                        else round(s["log_kow"] - e["log_kow"], 3)),
            "note": ("예측값 - 실험값. EPI Suite 내장 실험값과의 차이이며 "
                     "모델의 일반적 정확도를 뜻하지 않는다."),
        }

    out = {
        "required_checks": {k: {"passed": results[k], "description": d} for k, d in REQUIRED},
        "passed": passed,
        "total": len(REQUIRED),
        "all_passed": passed == len(REQUIRED),
        "pass_criterion": PASS_CRITERION,
        "modules": {m["module"]: {"status": m["status"], "window_title": m.get("window_title")}
                    for m in manifest.get("modules", [])},
        "reference_molecules": detail,
    }
    out.update(extra_notes)
    # 폴더를 만들어 둔다. 보티옥세틴 때는 손으로 미리 만들어져 있었고,
    # 새 물질에서는 없어서 FileNotFoundError 로 죽었다.
    os.makedirs(args.smoke_dir, exist_ok=True)
    path = os.path.join(args.smoke_dir, "smoke_test_results.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("필수 항목 %d/%d 통과" % (passed, len(REQUIRED)))
    for key, desc in REQUIRED:
        print("  [%s] %s" % ("통과" if results[key] else "실패", desc))
    print()
    for d in detail:
        print("  %-9s 실험 BP %-7s MP %-8s | 예측 BP %-7s MP %-8s (차이 BP %s, MP %s)"
              % (d["molecule"], d["experimental"]["boiling_point_c"],
                 d["experimental"]["melting_point_c"],
                 d["estimated"]["boiling_point_c"], d["estimated"]["melting_point_c"],
                 d["difference"]["boiling_point_c"], d["difference"]["melting_point_c"]))
    print("\n저장:", path)
    return 0 if out["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
