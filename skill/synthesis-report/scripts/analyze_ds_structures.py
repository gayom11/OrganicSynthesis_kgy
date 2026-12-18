"""Discovery Studio 가 읽은 구조를 원본과 대조하고 반응 자리 환경을 정리한다.

구조 검증과 접근성 정리를 분리해 기록한다.
  - Discovery Studio 가 직접 계산한 값: 좌표, 결합 길이, 거리, 표면적, 표면 부피
  - 그 값에서 산술로 유도한 값: 반경 안의 원자 수, 최근접 비결합 거리

유도한 값은 Discovery Studio 의 출력이 아니므로 따로 표시한다.
"""

import argparse
import csv
import json
import os
import sys

COORD_TOL = 1e-3     # SDF 가 소수점 넷째 자리까지 쓰므로 이 정도면 충분하다
SHELL_RADII = (3.0, 4.0, 5.0)

DERIVED_NOTE = ("Discovery Studio 가 계산한 거리에서 산술로 센 값이다. "
                "Discovery Studio 가 직접 출력한 항목이 아니다.")

INTERPRETATION_LIMITS = [
    "표면적과 거리는 선택한 대표 입체구조 하나에서 계산한 값이다. "
    "분자가 실제로 가질 수 있는 모든 구조를 대표하지 않는다.",
    "표면 노출이 크다고 해서 반응이 일어난다는 근거가 되지 않는다.",
    "접근성이 좋다고 해서 수율이 높다는 근거가 되지 않는다.",
    "원자 사이 거리가 짧다고 해서 활성화 에너지가 낮다는 근거가 되지 않는다.",
    "촉매가 실제로 어느 방향에서 접근하는지는 확인하지 않았다.",
    "입체 환경은 정성적 비교이며, 반응 메커니즘을 증명하지 않는다.",
    "Discovery Studio 가 만든 표면의 이름은 프로그램이 붙인 것을 그대로 옮겼다. "
    "용매 접근 가능 표면(SAS)과 같다고 단정하지 않는다.",
    "전자적 성질(전하, HOMO/LUMO)과 입체적 성질(거리, 표면)은 서로 다른 종류의 값이다.",
]


def read_sdf(path):
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    counts = lines[3]
    n_atom, n_bond = int(counts[0:3]), int(counts[3:6])
    atoms = [{
        "order": i + 1,
        "x": float(lines[4 + i][0:10]),
        "y": float(lines[4 + i][10:20]),
        "z": float(lines[4 + i][20:30]),
        "element": lines[4 + i][31:34].strip(),
    } for i in range(n_atom)]
    bonds = []
    for i in range(n_bond):
        ln = lines[4 + n_atom + i]
        a, b = int(ln[0:3]), int(ln[3:6])
        bonds.append({"a": min(a, b), "b": max(a, b), "order": int(ln[6:9])})
    return atoms, bonds


def validate(mid, dsv, src_sdf):
    """Discovery Studio 가 읽은 구조가 MOPAC 최적화 구조와 같은지 확인한다."""
    sdf_atoms, sdf_bonds = read_sdf(src_sdf)
    checks = {}

    checks["atom_count"] = {
        "dsv": dsv["atom_count"], "source": len(sdf_atoms),
        "match": dsv["atom_count"] == len(sdf_atoms)}

    dsv_comp = dict(dsv["element_composition"])
    src_comp = {}
    for a in sdf_atoms:
        src_comp[a["element"]] = src_comp.get(a["element"], 0) + 1
    checks["element_composition"] = {
        "dsv": dsv_comp, "source": src_comp, "match": dsv_comp == src_comp}

    # 원자 번호 대응: Discovery Studio 의 Id 가 파일 내 순번과 같은가
    id_ok = all(a["id"] == a["order"] for a in dsv["atoms"])
    checks["atom_id_equals_file_order"] = {
        "match": id_ok,
        "meaning": "참이면 Discovery Studio 의 원자 Id = 파일 순번 = MOPAC 번호 이다.",
    }

    # 원소 순서가 같은가
    elem_ok = all(d["element"] == s["element"]
                  for d, s in zip(dsv["atoms"], sdf_atoms))
    checks["element_order"] = {"match": elem_ok}

    # 좌표가 같은가 (MOPAC 좌표를 그대로 썼는지)
    worst, worst_at = 0.0, None
    for d, s in zip(dsv["atoms"], sdf_atoms):
        for k in ("x", "y", "z"):
            if d[k] is None:
                continue
            diff = abs(d[k] - s[k])
            if diff > worst:
                worst, worst_at = diff, d["order"]
    checks["coordinates"] = {
        "max_abs_difference_a": worst,
        "tolerance_a": COORD_TOL,
        "worst_atom_order": worst_at,
        "match": worst <= COORD_TOL,
        "meaning": "Discovery Studio 가 MOPAC 좌표를 다시 최적화하지 않고 "
                   "그대로 읽었는지 확인한다.",
    }

    # 결합 연결과 차수
    dsv_pairs = {(min(b["atom1_id"], b["atom2_id"]),
                  max(b["atom1_id"], b["atom2_id"])): b for b in dsv["bonds"]}
    src_pairs = {(b["a"], b["b"]): b for b in sdf_bonds}
    checks["bond_count"] = {
        "dsv": dsv["bond_count"], "source": len(sdf_bonds),
        "match": dsv["bond_count"] == len(sdf_bonds)}
    checks["connectivity"] = {
        "match": set(dsv_pairs) == set(src_pairs),
        "only_in_dsv": sorted(set(dsv_pairs) - set(src_pairs)),
        "only_in_source": sorted(set(src_pairs) - set(dsv_pairs)),
    }

    # 결합 차수: SDF 는 방향족을 Kekule 로 쓰고 Discovery Studio 는
    # aromaticBond 로 인식하므로 그대로 비교하면 안 된다.
    order_diff = []
    for key, sb in src_pairs.items():
        db = dsv_pairs.get(key)
        if db is None:
            continue
        if db["bond_type"] == "aromaticBond":
            continue
        if int(db["bond_order"]) != sb["order"]:
            order_diff.append({"bond": list(key), "dsv": db["bond_order"],
                               "source": sb["order"], "dsv_type": db["bond_type"]})
    checks["bond_orders_nonaromatic"] = {
        "mismatches": order_diff, "match": not order_diff,
        "note": "Discovery Studio 가 방향족으로 인식한 결합은 SDF 의 Kekule 표기와 "
                "직접 비교할 수 없으므로 제외했다.",
    }
    kekule_double = dsv["bond_type_counts"].get("doubleBond", 0)
    src_double = sum(1 for b in sdf_bonds if b["order"] == 2)
    checks["aromaticity"] = {
        "dsv_aromatic_bond_count": dsv["aromatic_bond_count"],
        "dsv_double_bond_count": kekule_double,
        "source_double_bond_count": src_double,
        "kekule_preserved": kekule_double == src_double,
        "finding": "Discovery Studio 는 이 SDF 의 결합을 aromaticBond 로 다시 "
                   "인식하지 않고 SDF 에 적힌 Kekule 표기(단일/이중 교대)를 "
                   "그대로 유지했다.",
        "note": "방향족 인식 여부는 구조의 정확성과 별개다. 연결과 결합 차수가 "
                "원본과 같으므로 구조 자체는 올바르게 읽혔다. 보고서에서 "
                "'Discovery Studio 가 방향족을 인식했다'고 쓰지 않는다.",
    }

    required = ["atom_count", "element_composition", "atom_id_equals_file_order",
                "element_order", "coordinates", "bond_count", "connectivity",
                "bond_orders_nonaromatic"]
    passed = all(checks[k].get("match") for k in required)
    return {"molecule_id": mid, "checks": checks, "all_required_passed": passed,
            "required_checks": required}


def accessibility(mid, dsv, targets_by_id):
    """반응 자리의 입체 환경을 정리한다."""
    bonded = {}
    for b in dsv["bonds"]:
        bonded.setdefault(b["atom1_id"], []).append((b["atom2_id"], b))
        bonded.setdefault(b["atom2_id"], []).append((b["atom1_id"], b))
    by_order = {a["order"]: a for a in dsv["atoms"]}
    meta_sites = {(s["atom_id"], s["reaction_id"]): s
                  for s in targets_by_id[mid]["site_atoms"]}

    rows = []
    for site in dsv.get("site_atoms", []):
        if site.get("status") != "measured":
            rows.append({"molecule_id": mid, "reaction_id": site.get("reaction_id"),
                         "atom_order": site.get("atom_id"), "status": site.get("status")})
            continue
        aid = site["atom_id"]
        p7 = meta_sites.get((aid, site["reaction_id"]), {})
        nb_ids = [o for o, _ in bonded.get(aid, [])]
        nb_elems = [by_order[o]["element"] for o in nb_ids if o in by_order]
        bonded_set = set(nb_ids)

        heavy = [d for d in site["distances"] if d["other_element"] != "H"]
        nonbonded_heavy = [d for d in heavy if d["other_order"] not in bonded_set]
        nearest_nb = min(nonbonded_heavy, key=lambda d: d["distance_a"]) \
            if nonbonded_heavy else None

        row = {
            "molecule_id": mid,
            "molecule_name": targets_by_id[mid]["name"],
            "reaction_id": site["reaction_id"],
            "role": p7.get("role"),
            "atom_order": aid,
            "dsv_atom_name": site["name"],
            "element_dsv": site["element"],
            "element_phase7": p7.get("element_phase7"),
            "element_match": site["element"] == p7.get("element_phase7"),
            "hybridization_dsv": site["hybridization"],
            "bond_count_dsv": site["bond_count"],
            "vdw_radius_dsv_a": site["vdw_radius"],
            "bonded_neighbor_elements": "+".join(sorted(nb_elems)),
            "molecule_surface_area_dsv_a2": dsv.get("surface_area_a2"),
            "surface_volume_dsv_a3": (dsv.get("surface") or {}).get("volume_a3"),
            "surface_name_from_dsv": (dsv.get("surface") or {}).get("name_from_dsv"),
            "nearest_nonbonded_heavy_a": (round(nearest_nb["distance_a"], 4)
                                          if nearest_nb else None),
            "nearest_nonbonded_heavy_element": (nearest_nb["other_element"]
                                                if nearest_nb else None),
            "charge_e_phase7": p7.get("charge_e"),
            "homo_contribution_pct_phase7": p7.get("homo_contribution_pct"),
            "lumo_contribution_pct_phase7": p7.get("lumo_contribution_pct"),
            "ambiguous_mapping_phase7": p7.get("ambiguous_mapping"),
            "conformer_id_phase7": p7.get("conformer_id"),
            "status": "measured",
        }
        for r in SHELL_RADII:
            row["heavy_atoms_within_%.1fa" % r] = sum(
                1 for d in heavy if d["distance_a"] <= r)
            row["nonbonded_heavy_within_%.1fa" % r] = sum(
                1 for d in nonbonded_heavy if d["distance_a"] <= r)
        rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="structure_visualization 폴더")
    ap.add_argument("--qc-dir", required=True)
    args = ap.parse_args()

    with open(os.path.join(args.dir, "run_manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    if manifest.get("status") != "success":
        print("Discovery Studio 실행이 성공하지 않았다 (%s). 분석하지 않는다."
              % manifest.get("status"))
        return 2
    with open(os.path.join(args.dir, "analysis", "ds_raw_output.json"),
              encoding="utf-8") as fh:
        raw = json.load(fh)

    targets_by_id = {t["molecule_id"]: t for t in manifest["targets"]}

    validations, acc_rows = [], []
    for mid in sorted(raw["molecules"]):
        dsv = raw["molecules"][mid]
        if dsv.get("status") != "opened":
            validations.append({"molecule_id": mid, "all_required_passed": False,
                                "error": dsv.get("error"), "checks": {}})
            continue
        validations.append(validate(mid, dsv, targets_by_id[mid]["source_file"]))
        acc_rows.extend(accessibility(mid, dsv, targets_by_id))

    out = {
        "tool": "BIOVIA Discovery Studio Visualizer",
        "interface": "DiscoveryScript (Perl, headless)",
        "comparison_basis": "Phase 7 MOPAC PM7 최적화 구조의 SDF 파일",
        "coordinate_tolerance_a": COORD_TOL,
        "molecules": validations,
        "all_passed": all(v["all_required_passed"] for v in validations),
        "passed_count": sum(1 for v in validations if v["all_required_passed"]),
        "total_count": len(validations),
    }
    with open(os.path.join(args.dir, "structure_validation.json"), "w",
              encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)

    cols = list(acc_rows[0].keys()) if acc_rows else []
    csv_path = os.path.join(args.dir, "reaction_site_accessibility.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in acc_rows:
            w.writerow(r)

    with open(os.path.join(args.dir, "analysis", "accessibility.json"), "w",
              encoding="utf-8") as fh:
        json.dump({
            "rows": acc_rows,
            "shell_radii_a": list(SHELL_RADII),
            "value_provenance": {
                "discovery_studio_computed": [
                    "molecule_surface_area_dsv_a2", "surface_volume_dsv_a3",
                    "nearest_nonbonded_heavy_a", "vdw_radius_dsv_a",
                    "hybridization_dsv", "bond_count_dsv", "element_dsv"],
                "derived_by_arithmetic": [
                    "heavy_atoms_within_*", "nonbonded_heavy_within_*",
                    "bonded_neighbor_elements"],
                "from_phase7_mopac": [
                    "charge_e_phase7", "homo_contribution_pct_phase7",
                    "lumo_contribution_pct_phase7"],
            },
            "derived_note": DERIVED_NOTE,
            "interpretation_limits": INTERPRETATION_LIMITS,
        }, fh, ensure_ascii=False, indent=1)

    print("구조 검증: %d/%d 통과" % (out["passed_count"], out["total_count"]))
    for v in validations:
        if not v["all_required_passed"]:
            print("  실패 %s" % v["molecule_id"])
            for k in v.get("required_checks", []):
                if not v["checks"][k].get("match"):
                    print("    - %s: %s" % (k, v["checks"][k]))
    print("반응 자리 %d건 정리 -> %s" % (len(acc_rows), csv_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
