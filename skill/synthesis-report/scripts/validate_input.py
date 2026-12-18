#!/usr/bin/env python
"""입력 물질의 이름과 SMILES를 RDKit과 PubChem으로 교차 검증하고 input.json을 만든다.

약물에 상관없이 동작한다. 특정 물질을 위한 분기나 상수는 두지 않는다.

확인하는 것
  - RDKit이 SMILES를 읽는가 (읽지 못하면 실패로 끝낸다)
  - canonical SMILES, 분자식, 분자량, InChIKey
  - 조각 수. 2개 이상이면 염 또는 혼합물로 보고 free base 조각을 함께 적는다
  - PubChem(이름 조회, CID 조회)의 분자식·InChIKey와 일치하는가
  - 이름과 구조가 맞지 않으면 name_structure_match를 false로 둔다

사용:
  python validate_input.py --name vortioxetine --name-ko 보티옥세틴 \
      --smiles "CC1=CC(=C(C=C1)SC2=CC=CC=C2N3CCNCC3)C" --out results/vortioxetine
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors, rdMolDescriptors
from rdkit.Chem.MolStandardize import rdMolStandardize

RDLogger.DisableLog("rdApp.*")

PUBCHEM = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
# PubChem은 CanonicalSMILES를 SMILES/ConnectivitySMILES로 바꾸는 중이라 둘 다 시도한다.
PROP_SETS = [
    "MolecularFormula,MolecularWeight,InChIKey,SMILES,ConnectivitySMILES",
    "MolecularFormula,MolecularWeight,InChIKey,CanonicalSMILES,IsomericSMILES",
    "MolecularFormula,MolecularWeight,InChIKey",
]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fetch_json(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "synthesis-report-skill/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def pubchem_properties(kind, key, timeout):
    """kind: 'name' 또는 'cid'. 실패하면 error를 담은 dict를 돌려준다."""
    for props in PROP_SETS:
        url = "%s/compound/%s/%s/property/%s/JSON" % (
            PUBCHEM, kind, urllib.parse.quote(str(key), safe=""), props)
        try:
            data = fetch_json(url, timeout)
        except Exception as exc:                      # 속성 이름이 바뀌었으면 다음 조합을 시도한다
            last = "%s: %s" % (type(exc).__name__, exc)
            continue
        table = data.get("PropertyTable", {}).get("Properties", [])
        if table:
            out = dict(table[0])
            out["_queried_properties"] = props
            return out
        last = "PropertyTable이 비어 있다"
    return {"error": last, "query": "%s/%s" % (kind, key)}


def describe(mol):
    """RDKit 분자 하나의 식별 정보."""
    return {
        "canonical_smiles": Chem.MolToSmiles(mol),
        "molecular_formula": rdMolDescriptors.CalcMolFormula(mol),
        "molecular_weight": round(Descriptors.MolWt(mol), 4),
        "exact_mass": round(Descriptors.ExactMolWt(mol), 4),
        "inchikey": Chem.MolToInchiKey(mol),
        "heavy_atom_count": mol.GetNumHeavyAtoms(),
        "ring_count": rdMolDescriptors.CalcNumRings(mol),
        "aromatic_ring_count": rdMolDescriptors.CalcNumAromaticRings(mol),
        "hbd": rdMolDescriptors.CalcNumHBD(mol),
        "hba": rdMolDescriptors.CalcNumHBA(mol),
        "tpsa": round(Descriptors.TPSA(mol), 2),
        "clogp": round(Descriptors.MolLogP(mol), 4),
        "net_formal_charge": Chem.GetFormalCharge(mol),
        "defined_stereocenter_count": len(Chem.FindMolChiralCenters(mol, includeUnassigned=False)),
        "undefined_stereocenter_count": len(
            [c for c in Chem.FindMolChiralCenters(mol, includeUnassigned=True, useLegacyImplementation=False)
             if c[1] == "?"]),
    }


def salt_analysis(mol):
    """조각이 여러 개이면 염·혼합물로 보고 가장 무거운 유기 조각을 free base 후보로 둔다."""
    frags = Chem.GetMolFrags(mol, asMols=True, sanitizeFrags=True)
    info = {
        "fragment_count": len(frags),
        "is_single_component": len(frags) == 1,
        "fragments": [{"smiles": Chem.MolToSmiles(f),
                       "formula": rdMolDescriptors.CalcMolFormula(f),
                       "molecular_weight": round(Descriptors.MolWt(f), 4)} for f in frags],
    }
    if len(frags) == 1:
        info["form"] = "single_component"
        info["parent_candidate_smiles"] = Chem.MolToSmiles(mol)
    else:
        info["form"] = "salt_or_multicomponent"
        parent = rdMolStandardize.FragmentParent(Chem.Mol(mol))
        info["parent_candidate_smiles"] = Chem.MolToSmiles(parent)
        info["parent_candidate_formula"] = rdMolDescriptors.CalcMolFormula(parent)
    return info


def compare(local, remote, label):
    """RDKit 값과 PubChem 값을 비교한다. 비교할 수 없으면 None."""
    if not remote or "error" in remote:
        return {"source": label, "status": "unavailable",
                "detail": (remote or {}).get("error", "조회하지 않음")}
    out = {"source": label, "status": "compared", "cid": remote.get("CID"),
           "pubchem_formula": remote.get("MolecularFormula"),
           "pubchem_inchikey": remote.get("InChIKey"),
           "pubchem_molecular_weight": remote.get("MolecularWeight"),
           "queried_properties": remote.get("_queried_properties")}
    out["formula_match"] = (remote.get("MolecularFormula") == local["molecular_formula"])
    rk, lk = remote.get("InChIKey"), local["inchikey"]
    out["inchikey_match"] = (rk == lk) if rk else None
    # 앞 14자(골격 블록)만 같으면 입체·염 표기 차이로 본다
    out["inchikey_skeleton_match"] = (rk[:14] == lk[:14]) if rk else None
    try:
        out["molecular_weight_delta"] = round(
            abs(float(remote["MolecularWeight"]) - local["molecular_weight"]), 3)
    except (KeyError, TypeError, ValueError):
        out["molecular_weight_delta"] = None
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True, help="영문 물질 이름")
    ap.add_argument("--name-ko", default=None, help="한국어 이름")
    ap.add_argument("--smiles", required=True)
    ap.add_argument("--out", required=True, type=Path, help="results/<이름> 폴더")
    ap.add_argument("--pubchem-cid", default=None, help="있으면 CID로도 교차 확인한다")
    ap.add_argument("--cas", default=None)
    ap.add_argument("--expected-form", default=None,
                    choices=["free_base", "salt"], help="의도한 형태. 조각 수와 맞는지 확인한다")
    ap.add_argument("--reason", default=None, help="선정 이유 메모")
    ap.add_argument("--no-network", action="store_true", help="PubChem 조회를 건너뛴다")
    ap.add_argument("--timeout", type=float, default=25.0)
    args = ap.parse_args()

    report = {"checked_at": now(), "input": {"name": args.name, "name_ko": args.name_ko,
                                             "smiles": args.smiles, "pubchem_cid": args.pubchem_cid,
                                             "cas": args.cas, "expected_form": args.expected_form},
              "errors": [], "warnings": []}

    mol = Chem.MolFromSmiles(args.smiles)
    report["rdkit_parsed"] = mol is not None
    report["rdkit_version"] = Chem.rdBase.rdkitVersion
    if mol is None:
        report["errors"].append("RDKit이 SMILES를 읽지 못했다: %s" % args.smiles)
        report["valid"] = False
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "validation.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("실패: RDKit이 SMILES를 읽지 못했다.", file=sys.stderr)
        return 2

    local = describe(mol)
    report["structure"] = local
    report["input_smiles_equals_canonical"] = (args.smiles == local["canonical_smiles"])
    report["salt_form"] = salt_analysis(mol)

    if args.expected_form:
        actual = "free_base" if report["salt_form"]["is_single_component"] else "salt"
        report["expected_form_match"] = (actual == args.expected_form)
        if not report["expected_form_match"]:
            report["errors"].append(
                "의도한 형태는 %s인데 구조는 조각 %d개(%s)다."
                % (args.expected_form, report["salt_form"]["fragment_count"], actual))

    checks = []
    if args.no_network:
        report["pubchem"] = {"status": "skipped", "reason": "--no-network"}
    else:
        by_name = pubchem_properties("name", args.name, args.timeout)
        checks.append(compare(local, by_name, "pubchem_name_lookup"))
        if args.pubchem_cid:
            by_cid = pubchem_properties("cid", args.pubchem_cid, args.timeout)
            checks.append(compare(local, by_cid, "pubchem_cid_lookup"))
        report["pubchem"] = {"status": "queried", "endpoint": PUBCHEM, "checks": checks}

    compared = [c for c in checks if c["status"] == "compared"]
    if not compared:
        report["name_structure_match"] = None
        report["warnings"].append("PubChem 확인을 하지 못해 이름과 구조의 일치를 검증하지 못했다.")
    else:
        # 골격 InChIKey가 하나라도 맞으면 이름과 구조가 같은 물질을 가리킨다고 본다
        skeleton_ok = any(c["inchikey_skeleton_match"] for c in compared)
        report["name_structure_match"] = bool(skeleton_ok)
        if not skeleton_ok:
            report["errors"].append(
                "이름 '%s'로 조회한 PubChem 구조와 입력 SMILES의 InChIKey 골격이 다르다." % args.name)
        for c in compared:
            if c["inchikey_skeleton_match"] and not c["inchikey_match"]:
                report["warnings"].append(
                    "%s: InChIKey 골격은 같고 뒷자리가 다르다(입체 표기 또는 염 형태 차이). 입력=%s PubChem=%s"
                    % (c["source"], local["inchikey"], c["pubchem_inchikey"]))
            if c["formula_match"] is False:
                report["warnings"].append(
                    "%s: 분자식이 다르다. 입력=%s PubChem=%s (free base와 염을 혼동했는지 확인한다)"
                    % (c["source"], local["molecular_formula"], c["pubchem_formula"]))

    report["valid"] = not report["errors"]

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "validation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if report["valid"]:
        # 확인한 식별 정보를 함께 남긴다. 뒤 단계와 보고서가 이 파일을
        # 읽어 대상 물질을 알아낸다. 여기 없으면 다시 계산해야 하고,
        # 계산 방법이 달라지면 값이 어긋난다.
        payload = {
            "name": args.name,
            "name_ko": args.name_ko,
            "smiles": args.smiles,
            "canonical_smiles": local["canonical_smiles"],
            "formula": local["molecular_formula"],
            "molecular_weight": round(local["molecular_weight"], 2),
            "inchikey": local["inchikey"],
            "salt_form": report["salt_form"]["form"],
            "fragment_count": report["salt_form"]["fragment_count"],
            "identity_verified_against": [
                {"source": c.get("source"),
                 "pubchem_cid": c.get("cid"),
                 "formula_match": c.get("formula_match"),
                 "inchikey_match": c.get("inchikey_match"),
                 "inchikey_skeleton_match": c.get("inchikey_skeleton_match")}
                for c in (report.get("pubchem") or {}).get("checks", [])
                if c.get("status") == "compared"
            ],
            "validation_record": "validation.json",
        }
        if report.get("warnings"):
            payload["warnings"] = report["warnings"]
        if args.reason:
            payload["reason"] = args.reason
        (args.out / "input.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("이름: %s (%s)" % (args.name, args.name_ko))
    print("입력 SMILES    : %s" % args.smiles)
    print("canonical SMILES: %s" % local["canonical_smiles"])
    print("분자식 %s, 분자량 %.2f, InChIKey %s"
          % (local["molecular_formula"], local["molecular_weight"], local["inchikey"]))
    print("조각 %d개 (%s)" % (report["salt_form"]["fragment_count"], report["salt_form"]["form"]))
    for c in checks:
        if c["status"] == "compared":
            print("PubChem %s: CID %s, 분자식 일치 %s, InChIKey 일치 %s (골격 %s)"
                  % (c["source"], c["cid"], c["formula_match"], c["inchikey_match"],
                     c["inchikey_skeleton_match"]))
        else:
            print("PubChem %s: %s (%s)" % (c["source"], c["status"], c["detail"]))
    for w in report["warnings"]:
        print("주의: %s" % w)
    for e in report["errors"]:
        print("오류: %s" % e, file=sys.stderr)
    print("판정: %s" % ("유효" if report["valid"] else "무효"))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
