# -*- coding: utf-8 -*-
"""Phase 2 경로 분석 공용 라이브러리.

여기에는 여러 분석 단계가 함께 쓰는 기능만 둔다.
 - 파일 입출력과 run_id/출처 기록
 - AiZynthFinder 반응 트리 순회
 - RDKit 분자 정규화와 캐시
 - 경로 canonical signature
 - 원자 매핑 기반 결합 변화 계산

원칙: 모델이 주지 않은 값을 만들어 내지 않는다. 모르면 None 또는 "unknown".
"""
from __future__ import annotations

import csv
import datetime as _dt
import hashlib
import json
import os
import platform
import sys
from collections import OrderedDict

# ----------------------------------------------------------------------------
# 기본 입출력
# ----------------------------------------------------------------------------

UNKNOWN = "unknown"


def setup_console():
    """Windows 콘솔(cp949)에서 유니코드 출력이 깨지지 않게 한다.

    em dash 같은 문자가 cp949 로 인코딩되지 않아 스크립트가 죽는 것을 막는다.
    파일 출력은 항상 UTF-8 이므로 영향받지 않는다.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass


def utc_now():
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def read_json_or_none(path):
    try:
        return read_json(path)
    except (OSError, ValueError):
        return None


def write_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2, sort_keys=False)
        fh.write("\n")


def write_csv(path, rows, fieldnames=None):
    """CSV 를 쓴다. rows 가 비면 머리글만 남긴다(열 이름을 잃지 않도록)."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fieldnames})


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def environment_record():
    """재현성 기록용. 개인 경로나 사용자 이름은 담지 않는다."""
    rec = OrderedDict()
    rec["python"] = platform.python_version()
    rec["platform"] = platform.system()
    try:
        import rdkit
        rec["rdkit"] = rdkit.__version__
    except Exception:
        rec["rdkit"] = None
    for mod in ("numpy", "scipy", "networkx", "matplotlib", "pandas"):
        try:
            rec[mod] = __import__(mod).__version__
        except Exception:
            rec[mod] = None
    return rec


# ----------------------------------------------------------------------------
# AiZynthFinder 반응 트리 순회
# ----------------------------------------------------------------------------

def is_reaction(node):
    return node.get("type") == "reaction" or node.get("is_reaction") is True


def is_mol(node):
    return node.get("type") == "mol" or node.get("is_chemical") is True


def children(node):
    return node.get("children") or []


def iter_nodes(node, depth=0, parent=None):
    """(node, depth, parent) 를 깊이 우선으로 돌려준다."""
    yield node, depth, parent
    for ch in children(node):
        for item in iter_nodes(ch, depth + 1, node):
            yield item


def reaction_nodes(root):
    return [n for n, _, _ in iter_nodes(root) if is_reaction(n)]


def mol_nodes(root):
    return [n for n, _, _ in iter_nodes(root) if is_mol(n)]


def leaf_mol_nodes(root):
    """반응으로 더 분해되지 않는 말단 분자."""
    return [n for n, _, _ in iter_nodes(root) if is_mol(n) and not children(n)]


def longest_linear_sequence(node):
    """뿌리에서 말단까지 경로 중 반응 노드가 가장 많은 수.

    전체 반응 수와 다르다. 분기 합성에서는 전체 반응 수보다 작다.
    """
    best = 0
    for ch in children(node):
        best = max(best, longest_linear_sequence(ch))
    return best + (1 if is_reaction(node) else 0)


def tree_depth(node):
    if not children(node):
        return 0
    return 1 + max(tree_depth(c) for c in children(node))


def branching_count(root):
    """반응물이 둘 이상이면서 그중 둘 이상이 다시 반응으로 분해되는 지점의 수.

    수렴형(convergent) 합성 지점을 센다. 반응물이 2개여도 한쪽만 더 분해되면
    선형 합성이므로 세지 않는다.
    """
    n = 0
    for node, _, _ in iter_nodes(root):
        if is_reaction(node):
            expanded = sum(1 for c in children(node) if is_mol(c) and children(c))
            if expanded >= 2:
                n += 1
    return n


# ----------------------------------------------------------------------------
# RDKit 분자 정규화 (캐시 포함)
# ----------------------------------------------------------------------------

class MoleculeRegistry(object):
    """경로 전체에 등장하는 분자를 한 번만 계산해 재사용한다.

    같은 화합물을 반복 계산하지 않도록 입력 SMILES 문자열을 키로 캐시한다.
    정규화는 입체화학을 보존한다. 염 제거나 전하 중화는 하지 않고,
    필요하면 parent_smiles 를 따로 제공한다.
    """

    def __init__(self):
        self._by_input = {}
        self._by_canonical = OrderedDict()
        self.failures = []

    # -- 내부 -------------------------------------------------------------
    @staticmethod
    def _descriptors(mol):
        from rdkit import Chem
        from rdkit.Chem import Descriptors, GraphDescriptors, rdMolDescriptors
        d = OrderedDict()
        d["molecular_formula"] = rdMolDescriptors.CalcMolFormula(mol)
        d["molecular_weight"] = round(Descriptors.MolWt(mol), 4)
        d["heavy_atom_count"] = mol.GetNumHeavyAtoms()
        d["formal_charge"] = Chem.GetFormalCharge(mol)
        d["ring_count"] = rdMolDescriptors.CalcNumRings(mol)
        d["aromatic_ring_count"] = rdMolDescriptors.CalcNumAromaticRings(mol)
        d["rotatable_bond_count"] = rdMolDescriptors.CalcNumRotatableBonds(mol)
        d["fraction_csp3"] = round(rdMolDescriptors.CalcFractionCSP3(mol), 4)
        d["tpsa"] = round(rdMolDescriptors.CalcTPSA(mol), 4)
        d["clogp"] = round(Descriptors.MolLogP(mol), 4)
        d["bertz_complexity"] = round(GraphDescriptors.BertzCT(mol), 4)
        d["hbd"] = rdMolDescriptors.CalcNumHBD(mol)
        d["hba"] = rdMolDescriptors.CalcNumHBA(mol)
        d["stereocenter_count"] = len(Chem.FindMolChiralCenters(
            mol, includeUnassigned=True, useLegacyImplementation=False))
        return d

    @staticmethod
    def _sa_score(mol):
        """RDKit Contrib 의 Synthetic Accessibility Score.

        구조 복잡성의 경험적 지표이며 수율이나 합성 성공률이 아니다.
        """
        try:
            from rdkit.Chem import RDConfig
            p = os.path.join(RDConfig.RDContribDir, "SA_Score")
            if p not in sys.path:
                sys.path.append(p)
            import sascorer
            return round(sascorer.calculateScore(mol), 4)
        except Exception:
            return None

    # -- 공개 -------------------------------------------------------------
    def get(self, smiles):
        """정규화 결과를 돌려준다. 실패해도 예외를 올리지 않는다."""
        if smiles in self._by_input:
            return self._by_input[smiles]

        from rdkit import Chem
        from rdkit import RDLogger
        RDLogger.DisableLog("rdApp.*")

        rec = OrderedDict()
        rec["input_smiles"] = smiles
        mol = Chem.MolFromSmiles(smiles) if smiles else None
        if mol is None:
            rec["parse_ok"] = False
            rec["canonical_smiles"] = None
            rec["inchikey"] = None
            rec["error"] = "RDKit 가 SMILES 를 해석하지 못했다"
            self.failures.append({"input_smiles": smiles, "error": rec["error"]})
            self._by_input[smiles] = rec
            return rec

        rec["parse_ok"] = True
        # 기본 MolToSmiles 는 입체화학을 보존한다.
        rec["canonical_smiles"] = Chem.MolToSmiles(mol)
        rec["isomeric_smiles"] = Chem.MolToSmiles(mol, isomericSmiles=True)
        rec["flat_smiles"] = Chem.MolToSmiles(mol, isomericSmiles=False)
        try:
            rec["inchikey"] = Chem.MolToInchiKey(mol)
            rec["inchikey_available"] = bool(rec["inchikey"])
        except Exception:
            rec["inchikey"] = None
            rec["inchikey_available"] = False
        frags = Chem.GetMolFrags(mol, asMols=False)
        rec["fragment_count"] = len(frags)
        rec["is_multi_fragment"] = len(frags) > 1
        # 염/free base 구분용. 동일 구조 판정에는 쓰지 않는다.
        if len(frags) > 1:
            pieces = Chem.GetMolFrags(mol, asMols=True, sanitizeFrags=False)
            biggest = max(pieces, key=lambda m: m.GetNumHeavyAtoms())
            try:
                rec["parent_smiles"] = Chem.MolToSmiles(biggest)
            except Exception:
                rec["parent_smiles"] = None
        else:
            rec["parent_smiles"] = rec["canonical_smiles"]
        rec.update(self._descriptors(mol))
        rec["sa_score"] = self._sa_score(mol)
        rec["error"] = None

        self._by_input[smiles] = rec
        self._by_canonical.setdefault(rec["canonical_smiles"], rec)
        return rec

    def canonical(self, smiles):
        """정규화된 SMILES. 실패하면 입력 문자열을 그대로 돌려준다."""
        r = self.get(smiles)
        return r["canonical_smiles"] or smiles

    def all_records(self):
        return list(self._by_canonical.values())

    def cache_stats(self):
        return {
            "lookup_count": len(self._by_input),
            "unique_canonical_count": len(self._by_canonical),
            "parse_failure_count": len(self.failures),
        }


# ----------------------------------------------------------------------------
# 경로 canonical signature
# ----------------------------------------------------------------------------

def route_signature(root, registry, include_template=False):
    """경로 그래프의 정규 서명.

    - 분자는 canonical SMILES 로 바꾼다 (표기 차이 제거)
    - 한 반응의 반응물들은 정렬한다 (배열 순서 차이 제거)
    - 독립 분기들도 정렬되므로 분기 순서 차이가 사라진다
    - include_template 을 켜면 템플릿 해시까지 서명에 넣는다
      (구조는 같은데 템플릿이 다른 경우를 구분하기 위함)
    """
    def sig_mol(node):
        s = registry.canonical(node.get("smiles", ""))
        kids = [c for c in children(node) if is_reaction(c)]
        if not kids:
            return s
        return s + "<" + ";".join(sorted(sig_rxn(c) for c in kids)) + ">"

    def sig_rxn(node):
        kids = [c for c in children(node) if is_mol(c)]
        body = "|".join(sorted(sig_mol(c) for c in kids))
        if include_template:
            th = (node.get("metadata") or {}).get("template_hash") or UNKNOWN
            return "[" + th[:16] + ":" + body + "]"
        return "[" + body + "]"

    return sig_mol(root)


def route_hash(signature):
    return sha256_text(signature)[:32]


# ----------------------------------------------------------------------------
# 원자 매핑 기반 결합 변화
# ----------------------------------------------------------------------------

def _bond_map(smiles_side):
    """매핑된 SMILES 한쪽에서 (map_a, map_b) -> bond order 사전을 만든다.

    매핑 번호가 없는 원자가 낀 결합은 셀 수 없으므로 따로 센다.
    """
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")

    mol = Chem.MolFromSmiles(smiles_side, sanitize=False)
    if mol is None:
        return None, None, None
    try:
        Chem.SanitizeMol(mol, Chem.SanitizeFlags.SANITIZE_ALL ^
                         Chem.SanitizeFlags.SANITIZE_KEKULIZE)
    except Exception:
        pass
    bonds = {}
    unmapped_bonds = 0
    maps = set()
    for atom in mol.GetAtoms():
        if atom.GetAtomMapNum():
            maps.add(atom.GetAtomMapNum())
    for b in mol.GetBonds():
        a1 = b.GetBeginAtom().GetAtomMapNum()
        a2 = b.GetEndAtom().GetAtomMapNum()
        if a1 and a2:
            bonds[(min(a1, a2), max(a1, a2))] = str(b.GetBondType())
        else:
            unmapped_bonds += 1
    return bonds, maps, unmapped_bonds


def _atom_elements(smiles_side):
    from rdkit import Chem
    mol = Chem.MolFromSmiles(smiles_side, sanitize=False)
    out = {}
    if mol is None:
        return out
    for atom in mol.GetAtoms():
        if atom.GetAtomMapNum():
            out[atom.GetAtomMapNum()] = atom.GetSymbol()
    return out


def canonical_reaction_smiles(rxn_smiles):
    """반응 SMILES 를 정규화해 재사용 키로 쓴다.

    반응물 배열 순서와 표기 차이만 다른 반응을 같은 키로 모은다. 원자 매핑은
    키에 넣지 않는다. 구조를 해석하지 못하면 None 을 돌려주고 추측하지 않는다.
    """
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    if not rxn_smiles or ">>" not in rxn_smiles:
        return None
    left, right = rxn_smiles.split(">>", 1)
    left = left.split(">")[0]

    def side(text):
        parts = []
        for piece in text.split("."):
            piece = piece.strip()
            if not piece:
                continue
            mol = Chem.MolFromSmiles(piece)
            if mol is None:
                return None
            for a in mol.GetAtoms():
                a.SetAtomMapNum(0)
            parts.append(Chem.MolToSmiles(mol))
        return ".".join(sorted(parts)) if parts else None

    a, b = side(left), side(right)
    if a is None or b is None:
        return None
    return "%s>>%s" % (a, b)


def bond_changes_from_mapped_reaction(mapped_rxn, retro=True):
    """원자 매핑된 반응 SMILES 에서 결합 변화를 계산한다.

    AiZynthFinder 의 mapped_reaction_smiles 는 역합성 방향으로
    '목표물>>전구체' 로 적혀 있다. retro=True 면 정방향으로 뒤집어 해석한다.

    원자 매핑이 없거나 해석할 수 없으면 status 를 'unavailable' 로 두고
    추정값을 만들지 않는다.
    """
    out = OrderedDict()
    out["atom_mapping_status"] = "unavailable"
    out["formed_bonds"] = None
    out["broken_bonds"] = None
    out["bond_order_changes"] = None
    out["reaction_center_atoms"] = None
    out["bond_change_signature"] = None
    out["atoms_only_in_reactants"] = None
    out["atoms_only_in_product"] = None
    out["note"] = None

    if not mapped_rxn or ">>" not in mapped_rxn:
        out["note"] = "매핑된 반응 SMILES 가 없다"
        return out

    left, right = mapped_rxn.split(">>", 1)
    # 정방향 기준: 반응물 쪽 / 생성물 쪽
    react_side, prod_side = (right, left) if retro else (left, right)

    rb, rmaps, r_unmapped = _bond_map(react_side)
    pb, pmaps, p_unmapped = _bond_map(prod_side)
    if rb is None or pb is None:
        out["note"] = "매핑된 SMILES 를 RDKit 이 해석하지 못했다"
        return out

    shared = rmaps & pmaps
    if not shared:
        out["note"] = "양쪽에 공통된 원자 매핑 번호가 없다"
        return out

    elements = _atom_elements(prod_side)
    elements.update({k: v for k, v in _atom_elements(react_side).items()
                     if k not in elements})

    def label(pair):
        a, b = pair
        ea = elements.get(a, "?")
        eb = elements.get(b, "?")
        lo, hi = sorted([ea, eb])
        return "%s-%s" % (lo, hi)

    # 양쪽 모두 매핑된 원자쌍만 비교한다.
    rkeys = {k for k in rb if k[0] in shared and k[1] in shared}
    pkeys = {k for k in pb if k[0] in shared and k[1] in shared}

    formed = sorted(pkeys - rkeys)
    broken = sorted(rkeys - pkeys)
    changed = sorted(k for k in (rkeys & pkeys) if rb[k] != pb[k])

    out["formed_bonds"] = [{"atoms": list(k), "bond": label(k),
                            "order": pb[k]} for k in formed]
    out["broken_bonds"] = [{"atoms": list(k), "bond": label(k),
                            "order": rb[k]} for k in broken]
    out["bond_order_changes"] = [{"atoms": list(k), "bond": label(k),
                                  "from": rb[k], "to": pb[k]} for k in changed]
    center = sorted({a for k in formed + broken + changed for a in k})
    out["reaction_center_atoms"] = center
    formed_labels = sorted(label(k) for k in formed)
    broken_labels = sorted(label(k) for k in broken)
    out["formed_bond_types"] = formed_labels
    out["broken_bond_types"] = broken_labels
    out["bond_change_signature"] = "form:%s|break:%s" % (
        ",".join(formed_labels) or "-", ",".join(broken_labels) or "-")
    out["atoms_only_in_reactants"] = sorted(rmaps - pmaps)
    out["atoms_only_in_product"] = sorted(pmaps - rmaps)
    out["atom_mapping_status"] = "available"
    if r_unmapped or p_unmapped:
        out["note"] = ("매핑 번호가 없는 원자가 낀 결합이 있어 그 결합은 비교에서 "
                       "제외했다 (반응물 %d, 생성물 %d)" % (r_unmapped, p_unmapped))
    return out


# ----------------------------------------------------------------------------
# 정방향 반응 SMILES
# ----------------------------------------------------------------------------

def forward_reaction_smiles(rxn_node, registry):
    """반응 노드를 정방향(반응물>>생성물) SMILES 로 적는다.

    역합성 트리에서 반응 노드의 부모 분자가 생성물, 자식 분자들이 반응물이다.
    부모는 호출하는 쪽이 넘겨야 하므로 여기서는 자식만 쓰고 product 는 인자로 받는다.
    """
    reactants = [registry.canonical(c.get("smiles", ""))
                 for c in children(rxn_node) if is_mol(c)]
    return sorted(reactants)


def leaving_groups_from_mapped_reaction(mapped_rxn, retro=True):
    """반응 중심 원자에 붙어 있다가 생성물에서 사라지는 치환기를 찾는다.

    할로젠 등 이탈기는 AiZynthFinder 의 매핑에서 번호가 없는 경우가 많아
    결합 변화 비교만으로는 잡히지 않는다. 여기서는 정방향 반응물 쪽에서
    반응 중심 원자의 이웃 가운데 생성물에 대응되지 않는 원자를 모은다.

    결과는 '구조 비교에 근거한 관찰'이며 실험으로 확인된 메커니즘이 아니다.
    """
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")

    out = OrderedDict()
    out["status"] = "unavailable"
    out["leaving_groups"] = None
    out["leaving_group_signature"] = None

    if not mapped_rxn or ">>" not in mapped_rxn:
        return out
    left, right = mapped_rxn.split(">>", 1)
    react_side, prod_side = (right, left) if retro else (left, right)

    rmol = Chem.MolFromSmiles(react_side, sanitize=False)
    pmol = Chem.MolFromSmiles(prod_side, sanitize=False)
    if rmol is None or pmol is None:
        return out

    pmaps = {a.GetAtomMapNum() for a in pmol.GetAtoms() if a.GetAtomMapNum()}
    bc = bond_changes_from_mapped_reaction(mapped_rxn, retro=retro)
    center = set(bc.get("reaction_center_atoms") or [])
    if not center:
        return out

    groups = []
    for atom in rmol.GetAtoms():
        mn = atom.GetAtomMapNum()
        if mn not in center:
            continue
        for nb in atom.GetNeighbors():
            nmn = nb.GetAtomMapNum()
            # 생성물에 대응이 없는 이웃 = 이 단계에서 떨어져 나간 원자
            if nmn == 0 or nmn not in pmaps:
                groups.append({
                    "element": nb.GetSymbol(),
                    "attached_to_map": mn,
                    "attached_to_element": atom.GetSymbol(),
                })
    # 중복 제거
    uniq = []
    for g in groups:
        if g not in uniq:
            uniq.append(g)
    out["status"] = "available"
    out["leaving_groups"] = uniq
    out["leaving_group_signature"] = ",".join(
        sorted(g["element"] for g in uniq)) or "-"
    return out


# ----------------------------------------------------------------------------
# 보호기 탐지
# ----------------------------------------------------------------------------

# 흔한 보호기의 SMARTS. 구조에 그 motif 가 있다는 관찰일 뿐,
# 실제로 보호기로 쓰였는지는 반응 전후 비교로만 추정한다.
PROTECTING_GROUPS = [
    ("Boc (N-tert-butoxycarbonyl)", "[NX3]C(=O)OC(C)(C)C"),
    ("Cbz (N-benzyloxycarbonyl)", "[NX3]C(=O)OCc1ccccc1"),
    ("Fmoc", "[NX3]C(=O)OCC1c2ccccc2-c2ccccc21"),
    ("N-benzyl", "[NX3;!$(NC=O)]Cc1ccccc1"),
    ("N-acetyl (amide)", "[NX3]C(=O)[CH3]"),
    ("N-tosyl", "[NX3]S(=O)(=O)c1ccc(C)cc1"),
    ("silyl ether", "[OX2][Si]"),
    ("benzyl ether", "[OX2;!$(OC=O)]Cc1ccccc1"),
    ("cyclic acetal/ketal", "[CX4]1[OX2][CX4][CX4][OX2]1"),
    ("phthalimide", "O=C1N([*])C(=O)c2ccccc21"),
]


def protecting_groups_in(smiles):
    """구조에 들어 있는 보호기 motif 목록. 해석 실패면 None."""
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    m = Chem.MolFromSmiles(smiles) if smiles else None
    if m is None:
        return None
    found = []
    for name, sma in PROTECTING_GROUPS:
        q = Chem.MolFromSmarts(sma)
        if q is not None and m.HasSubstructMatch(q):
            found.append(name)
    return found


def protecting_group_action(reactant_smiles, product_smiles,
                            target_smiles=None):
    """반응 전후의 보호기 motif 를 비교해 도입/제거를 추정한다.

    확실하지 않으면 'unknown' 또는 'none' 으로 두고 단정하지 않는다.
    같은 motif 가 양쪽에 있으면 변화 없음으로 본다.

    target_smiles 를 주면, 최종 목표 분자에도 들어 있는 motif 는 보호기로 보지
    않는다. 보호기는 정의상 합성 도중에 붙였다가 떼어 내는 것이므로, 목표
    분자에 그대로 남는 작용기(예: 아세트아미노펜의 N-아세틸)를 보호기로
    세면 안 된다.
    """
    out = OrderedDict()
    out["action"] = UNKNOWN
    out["introduced"] = None
    out["removed"] = None
    out["confidence"] = UNKNOWN
    out["note"] = None

    prod = protecting_groups_in(product_smiles)
    reacts = [protecting_groups_in(s) for s in (reactant_smiles or [])]
    if prod is None or any(r is None for r in reacts):
        out["note"] = "구조를 해석하지 못해 보호기 변화를 판정하지 않았다"
        return out

    react_union = set()
    for r in reacts:
        react_union.update(r)
    prod_set = set(prod)

    introduced = sorted(prod_set - react_union)
    removed = sorted(react_union - prod_set)

    # 목표 분자에 그대로 남는 작용기는 보호기가 아니다.
    in_target = []
    if target_smiles:
        tg = protecting_groups_in(target_smiles)
        if tg is not None:
            in_target = sorted(set(introduced) & set(tg))
            introduced = [g for g in introduced if g not in in_target]
    out["introduced"] = introduced
    out["removed"] = removed
    out["motifs_present_in_target"] = in_target
    if in_target:
        out["target_motif_note"] = (
            "%s 는 목표 분자에도 들어 있어 보호기가 아니라 목표 구조의 일부로 "
            "보았다" % ", ".join(in_target))

    if introduced and not removed:
        out["action"] = "protecting_group_introduced"
        out["confidence"] = "medium"
    elif removed and not introduced:
        out["action"] = "protecting_group_removed"
        out["confidence"] = "medium"
    elif introduced and removed:
        out["action"] = "protecting_group_exchanged"
        out["confidence"] = "low"
    else:
        out["action"] = "none"
        out["confidence"] = "medium"
    if introduced or removed:
        out["note"] = ("보호기 motif 의 등장·소멸로 추정한 결과이며, 해당 작용기가 "
                       "실제로 보호 목적으로 쓰였는지는 확인하지 않았다")
    return out


# ----------------------------------------------------------------------------
# 고리 계(ring system) 추출
# ----------------------------------------------------------------------------

def ring_systems(smiles):
    """분자의 고리 계를 SMILES 로 돌려준다. 융합 고리는 하나로 묶는다.

    목표 분자의 어떤 고리가 출발물질에 이미 있고 어떤 고리가 경로에서
    만들어지는지 비교하는 데 쓴다.
    """
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    m = Chem.MolFromSmiles(smiles) if smiles else None
    if m is None:
        return None
    ri = m.GetRingInfo()
    rings = [set(r) for r in ri.AtomRings()]
    if not rings:
        return []
    # 원자를 공유하는 고리끼리 합친다 (융합 고리계)
    merged = []
    for r in rings:
        hit = [g for g in merged if g & r]
        if not hit:
            merged.append(set(r))
        else:
            new = set(r)
            for g in hit:
                new |= g
                merged.remove(g)
            merged.append(new)
    out = []
    for atoms in merged:
        try:
            frag = Chem.MolFragmentToSmiles(m, atomsToUse=sorted(atoms),
                                            canonical=True)
            sub = Chem.MolFromSmiles(frag)
            out.append(Chem.MolToSmiles(sub) if sub is not None else frag)
        except Exception:
            continue
    return sorted(out)


def contains_ring_system(host_smiles, ring_smiles):
    """host 분자가 해당 고리 계를 부분 구조로 가지고 있는지 본다."""
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    h = Chem.MolFromSmiles(host_smiles) if host_smiles else None
    q = Chem.MolFromSmiles(ring_smiles) if ring_smiles else None
    if h is None or q is None:
        return None
    return h.HasSubstructMatch(q)
