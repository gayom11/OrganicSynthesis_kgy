"""EPI Suite 배치 출력(.OUT)을 읽어 구조화한다.

원칙
----
* EPI Suite 가 실제로 출력하지 않은 값은 만들지 않는다.
* 실험값 데이터베이스에서 온 값과 모델 예측값을 **다른 필드**에 담는다.
* 단위와 조건(온도, 압력, 물질 형태)을 값과 함께 기록한다.
* 값을 찾지 못하면 None 으로 두고, 그 사실을 상태에 남긴다.
"""

import argparse
import json
import os
import re
import sys

NUM = r"[-+]?\d*\.?\d+(?:[Ee][-+]?\d+)?"

# 끓는점 압력 조건의 근거. 프로그램 출력 자체에는 압력이 인쇄되지 않는다.
BP_CONDITION = {
    "value": "정상 끓는점 (1 atm = 760 mm Hg)",
    "basis": ("MPBPWIN 의 끓는점 추정법은 Stein and Brown 의 "
              "'Estimation of Normal Boiling Points' 를 각색한 방법이다. "
              "normal boiling point 는 정의상 1 atm 에서의 끓는점이다."),
    "printed_in_output": False,
    "caution": ("프로그램 출력에는 압력이 명시되지 않는다. 고온에서 분해될 수 있는 물질의 "
                "예측 끓는점을 실제 증류 가능 온도로 해석하지 않는다."),
}

MP_CONDITION = {
    "value": "1 atm, 순수 고체의 정상 녹는점",
    "basis": "MPBPWIN 은 Joback 법과 Gold and Ogle 법의 평균으로 녹는점을 추정한다.",
    "printed_in_output": False,
}


EXP_HEADER = re.compile(r"\s*Experimental .*Match:")


def split_records(text):
    """배치 출력을 분자별로 (실험값 머리말, 결과 본문) 쌍으로 나눈다.

    EPI Suite 출력에서 실험값 데이터베이스 매칭 블록은 그 분자의
    'SMILES :' 행보다 **앞**에 온다. 그래서 단순히 SMILES 행으로만 자르면
    실험값이 직전 분자에 붙는다. 각 SMILES 행을 기준으로
    - 본문: 자기 SMILES 행부터 다음 분자의 실험값 머리말 직전까지
    - 머리말: 자기 SMILES 행 바로 앞의 실험값 블록
    로 나눈다.
    """
    lines = text.splitlines()
    starts = [i for i, ln in enumerate(lines) if ln.startswith("SMILES :")]
    records = []
    for k, s in enumerate(starts):
        hard_end = starts[k + 1] if k + 1 < len(starts) else len(lines)
        # 다음 분자의 실험값 머리말이 시작되면 본문은 거기서 끝난다
        body_end = hard_end
        for i in range(s + 1, hard_end):
            if EXP_HEADER.match(lines[i]):
                body_end = i
                break
        # 자기 실험값 머리말은 이전 분자 경계 이후에서 거슬러 찾는다
        prev_bound = -1 if k == 0 else starts[k - 1]
        head_start = None
        for i in range(s - 1, prev_bound, -1):
            if EXP_HEADER.match(lines[i]):
                head_start = i
                break
        head = "\n".join(lines[head_start:s]) if head_start is not None else ""
        records.append((head, "\n".join(lines[s:body_end])))
    return records


def grab(pattern, text, cast=float, group=1, flags=0):
    m = re.search(pattern, text, flags)
    if not m:
        return None
    raw = m.group(group).strip()
    if cast is None:
        return raw
    try:
        return cast(raw)
    except ValueError:
        return None


def identity(block):
    return {
        "smiles": grab(r"^SMILES\s*:\s*(\S+)", block, None, flags=re.M),
        "chem_label": grab(r"^CHEM\s*:\s*(.+?)\s*$", block, None, flags=re.M),
        "molecular_formula": grab(r"^MOL FOR:\s*(.+?)\s*$", block, None, flags=re.M),
        "molecular_weight": grab(r"^MOL WT\s*:\s*(%s)" % NUM, block, flags=re.M),
    }


def experimental_block(head):
    """실험값 데이터베이스 매칭 머리말. 없으면 매칭 안 됐다는 사실을 남긴다."""
    if not head.strip() or "no data" in head:
        return {"matched": False,
                "note": "EPI Suite 실험값 데이터베이스에 구조 일치 항목이 없다."}
    return {
        "matched": True,
        "name": grab(r"Name\s*:\s*(.+?)\s*$", head, None, flags=re.M),
        "cas_number": grab(r"CAS Num\s*:\s*(\S+)", head, None),
        "melting_point_c": grab(r"Exp MP \(deg C\):\s*(%s)" % NUM, head),
        "boiling_point_c": grab(r"Exp BP \(deg C\):\s*(%s)" % NUM, head),
        "vapor_pressure_mmhg": grab(r"Exp VP \(mm Hg\):\s*(%s)" % NUM, head),
        "vapor_pressure_pa": grab(r"\(Pa\s*\):\s*(%s)" % NUM, head),
        "vapor_pressure_temp_c": grab(r"Exp VP \(deg C\):\s*(%s)" % NUM, head),
        "vapor_pressure_ref": grab(r"Exp VP ref\s*:\s*(.+?)\s*$", head, None, flags=re.M),
        "log_kow": grab(r"Exp Log P:\s*(%s)" % NUM, head),
        # 'Exp Ref' 는 머리말마다 가리키는 물성이 다르다. 해당 물성이 있을 때만 붙인다.
        "log_kow_ref": (grab(r"Exp Ref\s*:\s*(.+?)\s*$", head, None, flags=re.M)
                        if "Exp Log P" in head else None),
        "water_solubility_mg_l": grab(r"Exp WSol\s*:\s*(%s)" % NUM, head),
        "water_solubility_temp_c": grab(r"Exp WSol\s*:\s*%s mg/L \((%s) deg C\)" % (NUM, NUM), head),
        "water_solubility_ref": (grab(r"Exp Ref\s*:\s*(.+?)\s*$", head, None, flags=re.M)
                                 if "Exp WSol" in head else None),
        "source": "EPI Suite 내장 실험값 데이터베이스 (예측값이 아니다)",
    }


def parse_mpbpwin(block):
    """끓는점, 녹는점, 증기압 예측값."""
    return _fill_mp_spread(_parse_mpbpwin_raw(block))


def _parse_mpbpwin_raw(block):
    vp_temp = grab(r"Vapor Pressure Estimations \((%s) deg C\)" % NUM, block)
    bp_used = grab(r"\(Using BP:\s*(%s) deg C" % NUM, block)
    bp_used_src = grab(r"\(Using BP:\s*%s deg C \((.+?)\)\)" % NUM, block, None)
    return {
        "boiling_point": {
            "value_c": grab(r"Boiling Point:\s*(%s) deg C \(Adapted Stein and Brown" % NUM, block),
            "unit": "deg C",
            "method": "Adapted Stein and Brown Method",
            "kelvin_corrected": grab(r"RESULT- corr \|\s*BOILING POINT in deg Kelvin\s*\|\s*(%s)" % NUM, block),
            "kelvin_uncorrected": grab(r"RESULT-uncorr\|\s*BOILING POINT in deg Kelvin\s*\|\s*(%s)" % NUM, block),
            "condition": BP_CONDITION,
        },
        "melting_point": {
            "value_c": grab(r"Selected MP:\s*(%s) deg C" % NUM, block),
            "unit": "deg C",
            "method": grab(r"Selected MP:\s*%s deg C \((.+?)\)" % NUM, block, None),
            "joback_c": grab(r"Melting Point:\s*(%s) deg C \(Adapted Joback" % NUM, block),
            "gold_ogle_c": grab(r"Melting Point:\s*(%s) deg C \(Gold and Ogle" % NUM, block),
            "mean_c": grab(r"Mean Melt Pt\s*:\s*(%s) deg C" % NUM, block),
            "method_spread_c": None,   # 아래에서 계산해 채운다
            "condition": MP_CONDITION,
        },
        "vapor_pressure": {
            "selected_mmhg": grab(r"Selected VP:\s*(%s) mm Hg" % NUM, block),
            "selected_pa": grab(r"Selected VP:[^\n]*\n\s*:\s*(%s) Pa" % NUM, block),
            "method": grab(r"Selected VP:\s*%s mm Hg \((.+?)\)" % NUM, block, None),
            "antoine_mmhg": grab(r"VP:\s*(%s) mm Hg \(Antoine" % NUM, block),
            "modified_grain_mmhg": grab(r"VP:\s*(%s) mm Hg \(Modified Grain" % NUM, block),
            "mackay_mmhg": grab(r"VP:\s*(%s) mm Hg \(Mackay" % NUM, block),
            "temperature_c": vp_temp,
            "boiling_point_used_c": bp_used,
            "boiling_point_used_source": bp_used_src,
            "melting_point_used_c": grab(r"\(Using MP:\s*(%s) deg C" % NUM, block),
            "melting_point_used_source": grab(r"\(Using MP:\s*%s deg C \((.+?)\)\)" % NUM, block, None),
            "subcooled_liquid_mmhg": grab(r"Subcooled liquid VP:\s*(%s) mm Hg" % NUM, block),
            "subcooled_liquid_note": ("과냉각 액체 증기압은 고체의 증기압과 다른 양이다. "
                                      "혼동하지 않는다."),
            "condition_note": ("증기압은 %s °C 기준이며, 계산에 사용한 끓는점·녹는점의 출처를 "
                               "함께 기록했다. 예측 BP/MP 를 입력으로 쓴 경우 불확실성이 누적된다."
                               % (vp_temp if vp_temp is not None else "?")),
        },
    }


def _fill_mp_spread(result):
    """Joback 과 Gold-Ogle 의 불일치 폭을 기록한다.

    두 방법이 크게 어긋나면 선택된 녹는점의 신뢰도가 낮다는 신호다.
    """
    mp = result["melting_point"]
    a, b = mp.get("joback_c"), mp.get("gold_ogle_c")
    if a is not None and b is not None:
        mp["method_spread_c"] = round(abs(a - b), 2)
    return result


def parse_kowwin(block):
    return {
        "log_kow": {
            "value": grab(r"Log Kow\s*=\s*(%s)" % NUM, block),
            "unit": "무차원 (log10)",
            "method": "KOWWIN 단편 기여법 (atom/fragment contribution)",
            "definition_note": ("log Kow 는 중성 분자의 옥탄올-물 분배계수다. "
                               "특정 pH 에서 이온화를 반영하는 log D 와 다르다."),
        }
    }


def parse_wskowwin(block):
    return {
        "water_solubility": {
            "value_mg_l": grab(r"Water Solubility at %s deg C \(mg/L\):\s*(%s)" % (NUM, NUM), block),
            "unit": "mg/L",
            "temperature_c": grab(r"Water Solubility at (%s) deg C" % NUM, block),
            "log_mol_l": grab(r"Log Water Solubility\s*\(in moles/L\)\s*:\s*(%s)" % NUM, block),
            "method": "WSKOWWIN (log Kow 기반 회귀식)",
            "equation": grab(r"(Log S \(mol/L\) = [^\n]+)", block, None),
            "log_kow_used": grab(r"Log Kow used by Water solubility estimates:\s*(%s)" % NUM, block),
            "log_kow_used_is_experimental": bool(
                re.search(r"Log Kow \(experimental\):\s*%s" % NUM, block)),
            "log_kow_estimated": grab(r"Log Kow\s*\(estimated\)\s*:\s*(%s)" % NUM, block),
            "log_kow_experimental": grab(r"Log Kow \(experimental\):\s*(%s)" % NUM, block),
            "correction_note": ("녹는점을 쓰지 않는 식인지 여부가 equation 문자열에 들어 있다. "
                               "고체와 액체에 적용되는 식이 다르다."),
        }
    }


def parse_waternt(block):
    return {
        "water_solubility_fragment": {
            "value_mg_l": grab(r"Wat Sol\s*\(v1\.01 est\)\s*:\s*(%s)" % NUM, block)
                          or grab(r"Water Solubility at %s deg C \(mg/L\):\s*(%s)" % (NUM, NUM), block),
            "unit": "mg/L",
            "method": "WATERNT 단편 기여법",
        }
    }


PARSERS = {
    "MPBPWIN": parse_mpbpwin,
    "KOWWIN": parse_kowwin,
    "WSKOWWIN": parse_wskowwin,
    "WATERNT": parse_waternt,
}


def parse_file(path, module):
    text = open(path, encoding="utf-8", errors="replace").read()
    out = []
    for head, body in split_records(text):
        rec = identity(body)
        if not rec["smiles"]:
            continue
        rec["module"] = module
        rec["experimental_database"] = experimental_block(head)
        rec["estimated"] = PARSERS[module](body)
        out.append(rec)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-manifest", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--prefix", default="parsed")
    args = ap.parse_args()

    manifest = json.load(open(args.run_manifest, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(args.run_manifest))
    parsed_dir = os.path.join(args.out_dir, "parsed")
    os.makedirs(parsed_dir, exist_ok=True)

    by_molecule = {}
    per_module = {}
    problems = []

    for mod in manifest.get("modules", []):
        name = mod["module"]
        if mod["status"] != "success":
            problems.append({"module": name, "status": mod["status"], "error": mod.get("error")})
            continue
        records = []
        for f in mod["output_files"]:
            path = os.path.join(base, "raw", f["name"])
            if not os.path.isfile(path):
                problems.append({"module": name, "status": "missing_raw_file", "error": f["name"]})
                continue
            records.extend(parse_file(path, name))
        per_module[name] = records
        for rec in records:
            key = rec["chem_label"]
            by_molecule.setdefault(key, {"molecule_key": key,
                                         "smiles": rec["smiles"],
                                         "molecular_formula": rec["molecular_formula"],
                                         "molecular_weight": rec["molecular_weight"],
                                         "modules": {}})
            by_molecule[key]["modules"][name] = {
                "experimental_database": rec["experimental_database"],
                "estimated": rec["estimated"],
            }

    # 입력 분자 수와 출력 레코드 수를 대조한다
    expected = {m["molecule_id"] for m in manifest.get("molecules", [])}
    got = set(by_molecule)
    coverage = {
        "expected_molecules": sorted(expected),
        "parsed_molecules": sorted(got),
        "missing": sorted(expected - got),
        "unexpected": sorted(got - expected),
    }
    if coverage["missing"]:
        problems.append({"module": "(전체)", "status": "incomplete_coverage",
                         "error": "출력에 없는 분자: %s" % coverage["missing"]})

    result = {
        "generated_at": manifest.get("generated_at"),
        "source_manifest": os.path.basename(args.run_manifest),
        "modules_parsed": sorted(per_module),
        "record_counts": {k: len(v) for k, v in per_module.items()},
        "coverage": coverage,
        "problems": problems,
        "value_separation_note": ("experimental_database 는 EPI Suite 내장 실험값이고 "
                                  "estimated 는 모델 예측값이다. 두 값을 섞지 않는다."),
        "molecules": by_molecule,
    }
    out_path = os.path.join(parsed_dir, "%s_properties.json" % args.prefix)
    json.dump(result, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("분자 %d종 / 모듈 %d개 파싱" % (len(by_molecule), len(per_module)))
    for k, v in result["record_counts"].items():
        print("  %-10s 레코드 %d개" % (k, v))
    if problems:
        print("문제 %d건:" % len(problems))
        for p in problems:
            print("  [%s] %s %s" % (p["module"], p["status"], p.get("error") or ""))
    print("저장:", out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
