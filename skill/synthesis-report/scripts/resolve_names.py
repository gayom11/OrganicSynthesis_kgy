#!/usr/bin/env python
"""경로에 나오는 화합물의 이름을 PubChem에서 조회해 names.json 작성을 돕는다.

이름을 지어내지 않기 위한 도구다. SMILES로 PubChem을 조회해 CID, IUPAC 이름, 대표 동의어를
모아 raw/name_lookup.json 에 저장한다. 한국어 이름은 사람이 확인해 names.json 에 넣는다.
조회되지 않는 화합물(중간체 등)은 found=false 로 남기고 이름을 만들지 않는다.

사용: python resolve_names.py --dir results/vortioxetine
"""
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")
PUBCHEM = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "synthesis-report-skill/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def lookup(smiles, timeout):
    """SMILES로 PubChem을 조회한다. 실패하면 이유를 담아 돌려준다."""
    quoted = urllib.parse.quote(smiles, safe="")
    out = {"smiles": smiles, "found": False}
    try:
        props = fetch("%s/compound/smiles/%s/property/MolecularFormula,InChIKey,IUPACName/JSON"
                      % (PUBCHEM, quoted), timeout)
        rec = props["PropertyTable"]["Properties"][0]
        out.update({"found": True, "cid": rec.get("CID"),
                    "molecular_formula": rec.get("MolecularFormula"),
                    "inchikey": rec.get("InChIKey"),
                    "iupac_name": rec.get("IUPACName")})
    except Exception as exc:
        out["error"] = "%s: %s" % (type(exc).__name__, exc)
        return out
    try:
        syn = fetch("%s/compound/cid/%s/synonyms/JSON" % (PUBCHEM, out["cid"]), timeout)
        names = syn["InformationList"]["Information"][0].get("Synonym", [])
        # 등록번호·코드가 아닌 짧은 이름을 앞에 둔다
        readable = [n for n in names if not n.replace("-", "").isdigit() and len(n) < 60]
        out["synonyms_top"] = readable[:12]
    except Exception as exc:
        out["synonyms_error"] = "%s: %s" % (type(exc).__name__, exc)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--timeout", type=float, default=25.0)
    ap.add_argument("--sleep", type=float, default=0.3, help="PubChem 요청 간격(초)")
    args = ap.parse_args()

    raw = args.dir / "raw"
    steps = json.loads((raw / "route_reactions.json").read_text(encoding="utf-8"))
    smis = []
    for s in steps:
        left, right = s["forward_reaction_smiles"].split(">>")
        for x in left.split(".") + right.split("."):
            if x not in smis:
                smis.append(x)
    # 설정을 건드리지 않은 실행(plain)의 최상위 경로 전구체도 함께 조회한다.
    # 보고서가 그 전구체를 보여 주므로 이름이 필요하다.
    plain = raw / "aizynth_plain_summary.json"
    if plain.exists():
        pstats = json.loads(plain.read_text(encoding="utf-8")).get("statistics", {})
        for x in (pstats.get("precursors_in_stock") or "").split(", "):
            x = x.strip()
            if x and x not in smis:
                smis.append(x)

    # 조건 모델 결과가 있으면 그 성분도 함께 조회한다
    ask = raw / "askcos_raw.json"
    if ask.exists():
        for entry in json.loads(ask.read_text(encoding="utf-8")):
            for cand in entry.get("response", []) or []:
                for a in cand.get("agents", []) or []:
                    x = a.get("smi_or_name")
                    if x and x not in smis:
                        smis.append(x)
    par = raw / "parrot_raw.csv"
    if par.exists():
        import csv
        with par.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                for k in ("catalyst1", "solvent1", "solvent2", "reagent1", "reagent2"):
                    x = (row.get(k) or "").strip()
                    if x and x not in smis:
                        smis.append(x)

    results = []
    for smi in smis:
        mol = Chem.MolFromSmiles(smi)
        canonical = Chem.MolToSmiles(mol) if mol else None
        entry = {"input_smiles": smi, "canonical_smiles": canonical,
                 "rdkit_parsed": mol is not None}
        entry.update(lookup(smi, args.timeout) if mol is not None
                     else {"found": False, "error": "RDKit이 읽지 못했다"})
        results.append(entry)
        print("%-45s CID %-10s %s" % (smi, entry.get("cid"),
                                      (entry.get("iupac_name") or entry.get("error") or "")[:60]))
        time.sleep(args.sleep)

    payload = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "source": "PubChem PUG REST", "endpoint": PUBCHEM,
               "note": "한국어 이름은 이 조회 결과를 사람이 확인한 뒤 names.json 에 넣는다. "
                       "조회되지 않은 화합물의 이름을 만들지 않는다.",
               "compounds": results}
    (raw / "name_lookup.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("\n저장:", raw / "name_lookup.json")
    print("조회 성공 %d / %d" % (sum(1 for r in results if r.get("found")), len(results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
