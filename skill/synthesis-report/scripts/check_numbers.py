#!/usr/bin/env python
"""보고서의 수치를 results/<이름>/ 의 값과 대조한다. 표준 라이브러리만 쓴다.

교수님 예제의 check_numbers.py 를 바탕으로 하되, 과제가 요구하는 '값과 항목의 연결' 검사를
더했다. 원래 검사는 수치가 results 어딘가에 있기만 하면 통과했다. 그래서 온도를 수율 자리에
적거나 점수를 확률 자리에 적어도 잡히지 않았다. 세 가지를 본다.

  1) 존재 검사   보고서의 수치가 results 의 어느 값과 맞는가 (예제와 같은 검사)
  2) 연결 검사   그 수치가 문장이 말하는 항목의 자리에 실제로 있는가
                 예: '수율 70.24%' 라면 70.24 가 수율 계열 항목에 있어야 한다.
                 온도·점수·확률 자리에만 있다면 잘못 쓴 것으로 본다.
  3) 금지 검사   summary.json 이 수율 보고 불가로 판정했는데 본문이 단계 수율을 숫자로
                 제시하면 막는다(적용 불가 진단값을 수율로 제시하는 것을 금지한다).
  4) 의미 검사   Phase 2 의 경로 분석 수치를 잘못된 뜻으로 쓰는 것을 막는다.
                 경로 수를 반응 수로 바꿔 쓰기, 전체 경로 수와 고유 경로 수 혼동,
                 평가 점수를 수율로 제시, Top-1 선정 빈도를 합성 성공 확률로 제시,
                 반응명 후보를 확정된 반응으로 단정하기를 검사한다.

종료 코드 0 통과, 1 문제 있음.

사용: python check_numbers.py --report report/report.md --dir results/vortioxetine
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

DECIMAL = re.compile(r"(?<![\w.])[-−–]?(\d+\.\d+)(?![\w.])")
INTEGER = re.compile(r"(?<![\w.-])(\d{2,})(?![\w.])")
VERSION = re.compile(r"\d+\.\d+\.\d+")
URL = re.compile(r"https?://\S+")

# 문장에 이 말이 있으면, 그 수치는 아래 항목 계열에 있어야 한다
CONTEXT_RULES = [
    ("수율", ("yield", "percent", "yld")),
    ("산출율", ("yield", "percent", "yld")),
    ("온도", ("temperature", "_k", "_c")),
    ("정책 확률", ("policy_probability", "probability")),
    ("확률", ("policy_probability", "probability", "score")),
    ("점수", ("score",)),
    ("유사도", ("similarity", "tanimoto")),
    ("MAE", ("mae",)),
    ("RMSE", ("rmse",)),
    ("R²", ("r2",)),
    ("결정계수", ("r2",)),
    ("분자량", ("molecular_weight", "mw", "exact_mass")),
]
# 수율을 '제시'하는 문장인지 보는 표현
YIELD_CLAIM = re.compile(r"(수율|산출율)\s*(은|는|이|가)?\s*[^。\n]{0,12}?(\d+\.\d+|\d{2,})\s*%"
                         r"|(\d+\.\d+|\d{2,})\s*%\s*(의\s*)?(수율|산출율)")
# 경로 단계의 수율을 말하는 문장인지 가르는 표현.
# 금지 대상은 '이 경로 단계의 수율은 몇 %' 라는 제시다. 학습 범위 안 대조군의 실측·예측 수율이나
# 적용 불가라고 밝힌 진단값 설명은 금지 대상이 아니다.
ROUTE_STEP = re.compile(r"\d\s*단계|해당 단계|각 단계")
NOT_A_CLAIM = re.compile(r"대조|held[- ]?out|학습 범위|실측|진단값|적용 불가|적용할 수 없|"
                         r"채택하지|수율로 쓰지|보고하지 않|제시하지 않")


def clean(line):
    line = URL.sub(" ", line)
    line = VERSION.sub(" ", line)
    line = re.sub(r"\([^)\s]*\.(?:png|jpe?g|svg|gif)\)(\{width=[\d.]+\})?",
                  " ", line)
    # 9,462 처럼 천 단위 쉼표를 쓴 수는 쉼표를 떼고 하나의 수로 읽는다.
    # 떼지 않으면 462 같은 조각을 근거 없는 수치로 잘못 집는다.
    prev = None
    while prev != line:
        prev = line
        line = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", line)
    return line


def walk_json(node, key, out):
    """JSON 을 훑어 '수치 문자열 -> 그 값이 놓인 키 이름들' 을 모은다."""
    if isinstance(node, dict):
        for k, v in node.items():
            walk_json(v, k, out)
    elif isinstance(node, list):
        for v in node:
            walk_json(v, key, out)
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        out.setdefault(repr(float(node)), set()).add((key or "").lower())
        out.setdefault(str(node), set()).add((key or "").lower())
    elif isinstance(node, str):
        for tok in re.findall(r"\d+\.\d+|\d+", node):
            out.setdefault(tok, set()).add((key or "").lower())


# 보고서에서 나온 것이 다시 근거로 들어가면 안 되는 폴더.
#
# report_generation 에는 검사 결과와 보고서 사본이 들어간다. 검사기가
# 자기 출력을 근거로 인정하면, 처음에 틀렸던 수치가 두 번째 실행에서
# 통과한다. 실제로 그런 일이 있었다. 22건이던 미확인 수치가 재실행에서
# 0건이 되었다. 근거는 모델이 낸 결과에서만 온다.
EXCLUDED_DIRS = {"report_generation"}


def build_index(root):
    """results 폴더에서 숫자와 그 숫자가 붙어 있는 항목 이름을 모은다."""
    decimals, integers, keyed = [], set(), {}
    root = Path(root)
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        try:
            parts = set(path.relative_to(root).parts[:-1])
        except ValueError:
            parts = set()
        if parts & EXCLUDED_DIRS:
            continue
        suf = path.suffix.lower()
        if suf not in {".json", ".csv", ".md", ".txt"}:
            continue
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        found = [float(x) for x in re.findall(r"\d+\.\d+", text)]
        decimals += found
        integers |= set(re.findall(r"(?<![\w.])\d+(?![\w.])", text))
        # 2249.0 처럼 소수점 아래가 0 인 값은 문서에서 2249 로 적힌다.
        # 그 표기도 근거가 있는 것으로 본다.
        integers |= {str(int(v)) for v in found if v == int(v)}
        if suf == ".json":
            try:
                walk_json(json.loads(text), None, keyed)
            except ValueError:
                pass
        elif suf == ".csv":
            try:
                for row in csv.DictReader(text.splitlines()):
                    for col, val in row.items():
                        for tok in re.findall(r"\d+\.\d+|\d+", str(val or "")):
                            keyed.setdefault(tok, set()).add((col or "").lower())
            except csv.Error:
                pass
    return decimals, integers, keyed


def keys_for(token, keyed):
    """보고서의 수치 표기에 맞는 항목 이름들을 찾는다(반올림 표기도 본다)."""
    found = set(keyed.get(token, ()))
    if "." in token:
        places = len(token.split(".")[1])
        want = round(float(token), places)
        for k, names in keyed.items():
            try:
                if round(float(k), places) == want:
                    found |= names
            except ValueError:
                continue
    return found


# ---------------------------------------------------------------------------
# Phase 2 의미 검사
# ---------------------------------------------------------------------------
ROUTE_WORD = re.compile(r"경로|루트|route")
RXN_WORD = re.compile(r"반응|단계|step|reaction")
UNIQUE_WORD = re.compile(r"고유|중복 제거|유일|서로 다른|distinct|unique")
TOTAL_WORD = re.compile(r"전체|총|모두|생성된|전부")
SCORE_AS_YIELD = re.compile(r"(종합\s*)?(평가\s*)?점수[^\n]{0,20}?(수율|%\s*의?\s*수율)"
                            r"|수율[^\n]{0,12}?(종합\s*)?평가\s*점수")
PROB_WORD = re.compile(r"성공\s*(확)?률|합성\s*가능성|성공\s*가능성|성공할\s*확률")
TOP1_WORD = re.compile(r"Top-?1|1위|최상위|상위\s*1")
NAMED_RXN = re.compile(r"Ullmann|Buchwald|Hartwig|Sandmeyer|SNAr|Chan[- ]Lam|Suzuki|"
                       r"울만|부흐발트|샌드마이어")
DEFINITE = re.compile(r"이다\.|입니다\.|로 확인|확정|임이 밝혀|검증되었|실험적으로")
HEDGE = re.compile(r"후보|추정|가능성|로 보인다|일 수 있|제안|구조적 근거|확정된 반응이 아니")
# 문장 스스로 '그 뜻이 아니다' 라고 밝히면 잘못 쓴 것으로 보지 않는다.
DISCLAIM = re.compile(r"아니다|아니며|아니라|아닌|않는다|않으며|않다|혼동|오해|"
                      r"로 보지 않|뜻하지|의미하지")
# 한국어는 수 뒤에 단위 명사가 바로 붙는다(50개, 47종). 뒤쪽 경계는 숫자와
# 소수점·백분율만 막고, 앞쪽은 R002 같은 식별자를 거르려고 \w 를 막는다.
NUM_TOKEN = re.compile(r"(?<![\w.])(\d{1,4})(?![\d.%])")


# 한 수치가 걸린 구를 끊는 표현. 뒤 문장의 단어를 끌어오지 않도록 여기서 자른다.
CLAUSE_BREAK = re.compile(r"이며|이고|이다|였|있|,|·|\(|\)|와 |과 |및 |그리고")


def _has(pattern, text):
    return bool(pattern.search(text))


def _unit_phrase(line, end):
    """숫자 바로 뒤의 단위 구만 잘라 낸다 (다음 구의 단어를 끌어오지 않는다)."""
    tail = line[end:end + 14]
    cut = CLAUSE_BREAK.search(tail)
    return tail[:cut.start()] if cut else tail


# --- Phase 4 (수율 예측) 오독 패턴 ---
P4_YIELD_NUM = re.compile(r"(\d+\.\d+|\d{1,3})\s*%")
P4_YIELD_WORD = re.compile(r"수율|산출율|yield")
P4_PREDICT = re.compile(r"예측|예상|추정|전망")
P4_MODEL_OUTPUT = re.compile(r"모델\s*출력|model_output|출력값|출력 수치")
P4_OVERALL = re.compile(r"전체\s*(경로\s*)?수율|총\s*수율|누적\s*수율|overall\s*yield")
P4_CARD_R2 = re.compile(r"0\.9[0-9]{2}")
P4_R2_WORD = re.compile(r"R\^?2|R²|결정계수")
P4_BH = re.compile(r"Buchwald[- ]?Hartwig|BH\s*(평가|데이터|검증)|Dreher")
P4_INDEPENDENT = re.compile(r"독립\s*(검증|평가)|held[- ]?out|학습에 쓰이지 않")
P4_CONTAM_HEDGE = re.compile(r"중복|누출|오염|contamina|쓰지 않|제외|근거에서 뺐")
P4_EXPERIMENT = re.compile(r"실험(적)?으로\s*(확인|검증|확정)|실측|실제로 얻은|실험 결과")
P4_ZSCORE = re.compile(r"z\s*값|정규화된?\s*출력|normalized_output")
P4_SCOPE_HEDGE = re.compile(
    r"적용\s*(범위|가능성)|not_applicable|채택하지 않|유효하지 않|"
    r"판정|uncertain|신뢰할 수 없|기준(을| 을)? (충족|미달)|못 미")
P4_HEDGE_ANY = re.compile(r"않|못|없|아니|미달|제외|주의|한계")


def phase4_semantic_checks(report_lines, p4):
    """Phase 4 수율 결과를 잘못된 뜻으로 쓴 문장을 찾는다.

    p4 는 phase4_summary.json 의 내용이다. 없으면 검사를 건너뛴다.
    """
    issues = []
    if not p4:
        return issues
    accepted = p4.get("accepted_yield_count")
    perf = p4.get("independent_performance") or {}

    for no, raw in report_lines:
        line = clean(raw)

        # (a) 채택된 수율이 0건인데 수율 수치를 단정
        if (accepted == 0 and P4_YIELD_WORD.search(line)
                and P4_YIELD_NUM.search(line)
                and not P4_SCOPE_HEDGE.search(line)
                and not P4_MODEL_OUTPUT.search(line)
                and not P4_LIT_ATTRIB.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "유효한 수율이 0건인데 수율 수치를 제시했다",
                           raw.strip()))

        # (b) 전체 경로 수율 제시
        if (P4_OVERALL.search(line) and P4_YIELD_NUM.search(line)
                and not P4_HEDGE_ANY.search(line)):
            issues.append((no, "유효한 단계 수율 없이 전체 경로 수율을 제시했다",
                           raw.strip()))

        # (c) 모델 카드의 R2 0.9xx 를 이 작업의 성능처럼 인용
        if (P4_R2_WORD.search(line) and P4_CARD_R2.search(line)
                and not P4_HEDGE_ANY.search(line)):
            issues.append((no, "모델 카드(미세조정 모델)의 R2 를 이 작업의 "
                               "성능처럼 인용했다", raw.strip()))

        # (d) Buchwald-Hartwig 평가를 독립 검증으로 인용
        if (P4_BH.search(line) and P4_INDEPENDENT.search(line)
                and not P4_CONTAM_HEDGE.search(line)):
            issues.append((no, "학습 중복이 확인된 BH 평가를 독립 검증으로 "
                               "인용했다", raw.strip()))

        # (e) 예측값을 실험으로 확인된 결과처럼 서술
        if (P4_EXPERIMENT.search(line) and P4_YIELD_WORD.search(line)
                and P4_PREDICT.search(line)):
            issues.append((no, "예측 수율을 실험으로 확인된 결과처럼 썼다",
                           raw.strip()))

        # (f) 정규화된 z 값을 수율로 서술
        if (P4_ZSCORE.search(line) and P4_YIELD_WORD.search(line)
                and not P4_HEDGE_ANY.search(line)):
            issues.append((no, "정규화된 출력(z 값)을 수율로 서술했다",
                           raw.strip()))

        # (g) 측정하지 않은 반응 유형에 성능 수치를 붙임
        if ("피페라진 고리" in line and P4_R2_WORD.search(line)
                and not re.search(r"19|표본|부족|판단할 수 없", line)):
            issues.append((no, "표본이 19건뿐인 반응 유형의 성능을 표본 수 "
                               "없이 제시했다", raw.strip()))

    return issues


# --- Phase 5 (문헌 검증) 의미 검사용 패턴 ---
# Phase 5 가 들어오면서 '문헌이 보고한 수율' 이 보고서에 정당하게 등장한다.
# 출처가 명시되고 본 연구의 값이 아님을 밝힌 문장은 Phase 4 검사 (a) 에서 뺀다.
P4_LIT_ATTRIB = re.compile(
    # 문헌 수율임을 라벨이나 출처 번호만으로 밝힌 줄도 귀속으로 본다.
    r"문헌\s*(?:실험\s*)?수율|US\d{6,}|EP\d{6,}|WO\d{6,}|10\.\d{4}/|"
    r"(특허|논문|문헌|실시예|Example"
    r"|Phase\s*5|문헌\s*검증|Level\s*[AB]\b)"
    r".{0,80}?(보고|기재|제시|따르면|인용|확인|사례|확보)"
    r"|(보고|기재)(한|된)\s*(실험\s*)?수율"
    r"|출원인이\s*(보고|기재)")

P5_LIT_WORD   = re.compile(r"문헌|특허|논문|선행\s*기술|실시예|Example")
P5_OURS       = re.compile(r"본\s*(연구|프로젝트|보고서)에서\s*(확인|측정|재현|수행|실험)"
                           r"|직접\s*(재현|실험|합성)|실험(실)?에서\s*확인"
                           r"|우리가\s*(확인|재현)")
P5_PREDICTED  = re.compile(r"예측\s*(한|된|값|수율)|AI\s*(가\s*)?예측|모델\s*예측")
P5_YIELD_WORD = re.compile(r"수율|yield|산출율|산출률")
P5_YIELD_NUM  = re.compile(r"(\d+\.\d+|\d{1,3})\s*%")
P5_X004       = re.compile(r"X004|대표\s*경로|R004")
P5_ABSENT     = re.compile(r"문헌에\s*(없|존재하지\s*않|나타나지\s*않)"
                           r"|선례가?\s*없|보고된\s*(바|적)\s*없|알려지지\s*않")
P5_SCOPE_HEDGE= re.compile(r"조사(한|\s*범위)|찾지\s*못|확인하지\s*못|9건|미확보"
                           r"|접근\s*(실패|제한)|한정")
P5_INDEPENDENT= re.compile(r"독립적?\s*(인\s*)?(외부\s*)?검증|외부\s*검증"
                           r"|independent\s*validation")
P5_LEVELA     = re.compile(r"Level\s*A|정확(한|히)?\s*구조\s*일치")
P5_SIMILAR    = re.compile(r"유사(한|\s*반응|\s*사례|\s*구조)|Level\s*[BC]|부분\s*일치"
                           r"|참고\s*자료")
P5_COND_OK    = re.compile(r"조건\s*(예측|을)?\s*(성공|정확|맞[혔춘]|일치했)"
                           r"|조건을\s*예측했다|조건\s*재현")
P5_COND_HEDGE = re.compile(r"범주|일부|당량|온도|시간|투입\s*순서|출력하지\s*않"
                           r"|한정|성분\s*수준")
P5_ROUTE_SURE = re.compile(r"(실험적\s*)?성공(이\s*)?(보장|확실|가능하다)"
                           r"|최적\s*경로(이다|임|로\s*확인)|실현\s*가능함이\s*확인"
                           r"|검증된\s*경로")
P5_MODEL_RAW  = re.compile(r"원시\s*출력|raw[_\s]?output|model_output|검증을?\s*통과하지")
P5_PATENT_CLAIM = re.compile(r"청구항|claim")
P5_STAT       = re.compile(r"R\s*[²2]|MAE|RMSE|상관\s*계수|결정\s*계수")
# 부정 표현. 올바른 서술을 오탐으로 잡지 않기 위해 쓴다.
P5_NEGATION   = re.compile(r"것은\s*아니|지는\s*않|되지\s*않|할\s*수\s*없|아니다"
                           r"|없다|못한다|않는다|않았다|오해|혼동(하지|해서는)")


def phase5_semantic_checks(report_lines, p5):
    """Phase 5 문헌 근거를 잘못된 뜻으로 쓴 문장을 찾는다.

    p5 는 phase5_summary.json 의 내용이다. 없으면 검사를 건너뛴다.
    §18 이 열거한 여섯 가지 오류에 대응한다.
    """
    issues = []
    if not p5:
        return issues
    n_lit_yield = p5.get("experimental_yield_count", 0)
    n_comparable = (p5.get("yield_model") or {}).get("comparable_cases", 0)
    no_ab = set(p5.get("no_ab_match_reactions") or [])

    for no, raw in report_lines:
        line = clean(raw)

        # (a) 특허·논문의 실험값을 본 연구가 확인한 것처럼 서술
        if (P5_LIT_WORD.search(line) and P5_OURS.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "문헌·특허의 실험 결과를 본 연구가 직접 확인하거나 "
                               "재현한 것처럼 썼다", raw.strip()))

        # (b) 문헌 실험 수율을 AI 예측 수율로 표현
        if (P5_LIT_WORD.search(line) and P5_PREDICTED.search(line)
                and P5_YIELD_WORD.search(line) and P5_YIELD_NUM.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "문헌 실험 수율과 AI 예측 수율을 같은 값처럼 썼다",
                           raw.strip()))

        # (c) 유사 사례(Level B/C)의 수율을 대상 반응 수율로 연결
        if (P5_SIMILAR.search(line) and P5_YIELD_WORD.search(line)
                and P5_YIELD_NUM.search(line)
                and not re.search(r"연결하지\s*않|참고|채택하지\s*않|아니", line)):
            issues.append((no, "유사 사례의 수율을 대상 반응의 수율처럼 제시했다 "
                               "(Level A 가 아니면 연결하지 않는다)", raw.strip()))

        # (d) 대표 경로에 대해 '문헌에 없다' 고 단정
        if (P5_X004.search(line) and P5_ABSENT.search(line)
                and not P5_SCOPE_HEDGE.search(line)):
            issues.append((no, "대표 경로에 대해 '문헌에 없다' 로 단정했다. "
                               "조사 범위를 밝혀야 한다", raw.strip()))

        # (e) 문헌 비교를 독립적 외부 검증이라고 서술
        if (P5_INDEPENDENT.search(line) and P5_LIT_WORD.search(line)
                and not re.search(r"아니|못|없|할\s*수\s*없", line)):
            issues.append((no, "문헌 비교를 독립적 외부 검증이라고 썼다. "
                               "Level A 사례 부족과 중복 미확인으로 성립하지 않는다",
                           raw.strip()))

        # (f) 성분 일부 일치를 조건 예측 성공으로 서술
        if (P5_COND_OK.search(line) and not P5_COND_HEDGE.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "일부 성분 일치를 전체 조건 예측 성공으로 썼다",
                           raw.strip()))

        # (g) 문헌 근거를 이유로 경로의 실험적 성공을 보장.
        #     "보장되는 것은 아니다" 같은 부정문은 올바른 서술이므로 제외한다.
        if (P5_LIT_WORD.search(line) and P5_ROUTE_SURE.search(line)
                and not P5_NEGATION.search(line)):
            issues.append((no, "문헌 근거가 있다는 이유로 경로의 실험적 성공을 "
                               "보장하는 것처럼 썼다", raw.strip()))

        # (h) 소수 사례로 성능 지표를 계산해 제시
        if (n_comparable <= 3 and P5_STAT.search(line) and P5_LIT_WORD.search(line)
                and not re.search(r"계산하지\s*않|않았|할\s*수\s*없|못", line)):
            issues.append((no, "비교 가능 사례가 %d건뿐인데 문헌 대비 성능 지표를 "
                               "제시했다" % n_comparable, raw.strip()))

        # (i) 특허 청구항을 실험 결과처럼 서술
        if (P5_PATENT_CLAIM.search(line) and P5_YIELD_NUM.search(line)
                and P5_YIELD_WORD.search(line)
                and not re.search(r"실시예가?\s*아니|서술|주장|구분", line)):
            issues.append((no, "특허 청구항 또는 명세서 주장을 실험 결과처럼 썼다",
                           raw.strip()))

        # (j) 확보한 문헌 수율 건수를 부풀림
        m = re.search(r"문헌\s*(실험\s*)?수율\s*(근거\s*)?(\d+)\s*건", line)
        if m and int(m.group(3)) > n_lit_yield:
            issues.append((no, "확보한 문헌 실험 수율은 %d건인데 %s건으로 썼다"
                           % (n_lit_yield, m.group(3)), raw.strip()))

    return issues


# ---------------------------------------------------------------------------
# Phase 6: SynthEx 교차 비교
# ---------------------------------------------------------------------------

P6_SYNTHEX   = re.compile(r"SynthEx|신덱스")
P6_SUCCESS   = re.compile(r"성공(적으로)?\s*(수행|실행|완료|추론)|추론을?\s*수행했|"
                          r"실행했|결과를?\s*얻었|경로를?\s*생성했")
P6_NOTRUN_HEDGE = re.compile(r"실행하지\s*못|미실행|not_run|blocked|차단|키가?\s*없|"
                             r"수행하지\s*않|하지\s*못했|불가")
P6_ROUTE_CNT = re.compile(r"(\d+)\s*개(의)?\s*(합성\s*)?경로")
P6_EXP_WORD  = re.compile(r"실험(적으로|으로)?\s*(성공|검증|확인|입증)|실제로\s*합성|"
                          r"합성에\s*성공|실험\s*결과")
P6_EXP_HEDGE = re.compile(r"계산|모델|예측|제안|탐색|생성|실험적\s*(타당성|검증)이?\s*"
                          r"(아니|없|되지)|실험한\s*것은\s*아니")
P6_SCORE     = re.compile(r"점수|score|순위|랭킹|확률|신뢰도")
P6_TWO_MODEL = re.compile(r"(AiZynthFinder|아이진스).{0,40}(SynthEx|신덱스)|"
                          r"(SynthEx|신덱스).{0,40}(AiZynthFinder|아이진스)")
P6_CMP_WORD  = re.compile(r"보다\s*(높|낮|우수|열등|좋|나[쁘은])|우위|우열|"
                          r"더\s*(좋|나[은음]|우수|뛰어|낫)|성능이?\s*(좋|우수|앞)|"
                          r"(전자|후자)가\s*더")
P6_SCORE_HEDGE = re.compile(r"정의가?\s*다르|직접\s*비교(하지|할\s*수)?\s*(않|없)|"
                            r"같은\s*척도가?\s*아니|비교하지\s*않")
P6_NOVEL     = re.compile(r"세계\s*최초|최초로\s*(발견|제안|보고)|신규\s*(합성법|반응|경로)|"
                          r"새로운\s*합성법|전례\s*없|알려지지\s*않은\s*경로")
P6_NOVEL_HEDGE = re.compile(r"상대적|문헌에\s*없다는\s*뜻|계산\s*결과\s*(대비|기준)|"
                            r"범위\s*(안|내)에서|뜻이?\s*아니")
P6_LLM_TEXT  = re.compile(r"feasibility|타당성\s*범주|acceptable|Critic|Editor|"
                          r"분석\s*에이전트|자연어\s*(설명|서술|평가)|언어모델\s*(평가|판단)")
P6_LLM_HEDGE = re.compile(r"언어모델|자체\s*평가|실험적?\s*(검증|타당성)이?\s*아니|"
                          r"근거가?\s*아니|LLM")
P6_YIELD_NUM = re.compile(r"(\d+\.\d+|\d{1,3})\s*%")
P6_YIELD_WORD= re.compile(r"수율|yield|산출율|산출률")
P6_VALID_PRED= re.compile(r"유효한?\s*예측|예측값을?\s*확보|예측에\s*성공|신뢰할\s*수\s*있는\s*예측")
P6_NEGATION  = re.compile(r"것은\s*아니|지는\s*않|되지\s*않|할\s*수\s*없|아니다|"
                          r"없다|못했다|않았다|아님")


# ---------------------------------------------------------------- Phase 7
# 문장 안에 소수점이 있어도 끊기지 않도록 '마침표 + 공백' 만 경계로 본다.
_SEG = r"(?:(?!\.\s)[^\n])"
P7_GAP       = re.compile(r"HOMO[\s-]*LUMO\s*(gap|갭|간격)|\bgap\b|밴드\s*갭")
P7_ACTIVATION= re.compile(r"활성화\s*에너지|activation\s*energy|반응\s*장벽|에너지\s*장벽")
P7_GAP_SMALL = re.compile(r"(작|낮|좁)[은을며고]?%s{0,24}"
                          r"(빠르|쉽|잘\s*일어나|유리|높은?\s*수율|수율이?\s*높)" % _SEG)
P7_QUANT     = re.compile(r"HOMO|LUMO|생성열|heat\s*of\s*formation|쌍극자|dipole|"
                          r"부분\s*전하|partial\s*charge|양자화학|PM7|MOPAC")
P7_YIELD_NUM = re.compile(r"(수율|성공\s*확률|성공률)[^.\n]{0,20}(\d+(\.\d+)?)\s*%|"
                          r"(\d+(\.\d+)?)\s*%[^.\n]{0,12}(수율|성공\s*확률)")
P7_STABLE    = re.compile(r"(생성열|ΔHf|heat\s*of\s*formation)%s{0,70}"
                          r"(더\s*안정|안정하다|안정적이다)" % _SEG)
P7_STABLE_HEDGE = re.compile(r"무조건|조건이?\s*같|같은\s*조건|단정|기체상|뜻이?\s*아니")
P7_ENTHALPY  = re.compile(r"반응\s*엔탈피|ΔH\b|발열|흡열|exotherm|endotherm")
P7_GIBBS_CONF= re.compile(r"(자유\s*에너지|Gibbs|깁스|자발적|평형\s*상수)")
P7_ENTH_HEDGE= re.compile(r"아니|않|형식|단순화")
P7_MECHANISM = re.compile(r"메커니즘|기작|촉매\s*(순환|사이클)|전이\s*상태")
P7_PROVE     = re.compile(r"증명|입증|확인했다|규명|밝혔다|보여준다")
P7_MECH_HEDGE= re.compile(r"증명하지\s*않|아니|못한다|없다|정성적")
P7_GLOBALMIN = re.compile(r"전역\s*최저|global\s*minimum|가장\s*안정한\s*구조|최저\s*에너지\s*구조")
P7_GMIN_HEDGE= re.compile(r"단정하지\s*않|아니|제한된|보장하지\s*않|못한다")
P7_ISOSURF   = re.compile(r"isosurface|등가면|궤도\s*(공간\s*)?분포|전자\s*구름|"
                          r"orbital\s*surface")
P7_ISO_HEDGE = re.compile(r"아니|않|기여도|계수|만들지\s*않")
P7_DFT       = re.compile(r"\bDFT\b|밀도\s*범함수|ab\s*initio|제1원리|from\s*first\s*principles")
P7_DFT_HEDGE = re.compile(r"아니|않|반경험|semiempirical|구분")
P7_FORMAL_CHG= re.compile(r"형식\s*전하|formal\s*charge")
P7_UNCONV    = re.compile(r"수렴하지\s*(못|않)|미수렴|not[\s_]*converged")
P7_OK_WORD   = re.compile(r"정상|성공|유효|신뢰할\s*수\s*있")


# 금지 사항이나 잘못된 해석을 "열거"하는 구역은 위반 문장이 아니다.
# 이런 구역의 문장을 지적하면 검사기가 늘 거짓 경보를 낸다.
# 문서 제목(`#`)이 아니라 절 제목(`##` 이상)만 금지 열거 구역으로 본다.
# 제목에 '잘못 쓴' 같은 말이 들어간 시험용 문서 전체가 통째로 빠지는 일을
# 막기 위해서다.
ANTIPATTERN_HEADING = re.compile(
    r"^#{2,6}\s[^\n]*?("
    r"금지|하지\s*않[은는]\s*(주장|것)|해서는\s*안|쓰지\s*않는다|"
    r"주장하지\s*않|쓰면\s*안\s*되는|써서는\s*안|피해야|"
    r"틀린|잘못(된|\s*쓴)|오해|혼동|안티\s*패턴|주의[할한]?\s*점"
    r")")
ANTIPATTERN_TABLE_HEADER = re.compile(r"\|[^|\n]*(틀린\s*해석|잘못된\s*해석|"
                                      r"금지|쓰면\s*안)[^|\n]*\|")


def antipattern_lines(report_lines):
    """금지 사항 열거 구역에 속하는 줄 번호를 모은다.

    - 제목이 금지·오해 열거를 뜻하면 다음 같은 수준 이상의 제목까지
    - '틀린 해석' 열을 가진 표는 그 표가 끝날 때까지
    """
    hide, in_sec, sec_level, in_tbl = set(), False, 99, False
    for no, raw in report_lines:
        line = raw.rstrip()
        head = re.match(r"^(#{1,6})\s", line)
        if head:
            lvl = len(head.group(1))
            if ANTIPATTERN_HEADING.match(line):
                in_sec, sec_level = True, lvl
            elif in_sec and lvl <= sec_level:
                in_sec = False
            in_tbl = False
        if ANTIPATTERN_TABLE_HEADER.search(line):
            in_tbl = True
        elif in_tbl and not line.lstrip().startswith("|"):
            in_tbl = False
        if in_sec or in_tbl:
            hide.add(no)
    return hide


def phase7_semantic_checks(report_lines, p7):
    """Phase 7 양자화학 수치를 잘못된 뜻으로 쓴 문장을 찾는다.

    p7 은 phase7_summary.json 의 내용이다. 없으면 검사를 건너뛴다.
    §25 의 금지 사항에 대응한다.
    """
    issues = []
    if not p7:
        return issues
    ran = p7.get("verdict") not in (None, "NOT_RUN")

    for no, raw in report_lines:
        line = clean(raw)

        # (a) 실행하지 않은 계산을 결과로 서술
        if (not ran and P7_QUANT.search(line)
                and re.search(r"\d", line)
                and not re.search(r"미계산|실행하지\s*않|not_run|계산하지\s*않", line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "양자화학 계산을 실행하지 않았는데 수치를 적었다",
                           raw.strip()))

        # (b) gap 을 활성화 에너지로 서술
        if (P7_GAP.search(line) and P7_ACTIVATION.search(line)
                and not re.search(r"아니|않|혼동", line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "HOMO-LUMO gap 을 활성화 에너지로 썼다", raw.strip()))

        # (c) gap 이 작으니 빠르다/수율이 높다
        if (P7_GAP.search(line) and P7_GAP_SMALL.search(line)
                and not re.search(r"아니|않|뜻은", line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "gap 의 크기를 반응 속도나 수율의 근거로 썼다",
                           raw.strip()))

        # (d) 양자화학 값에서 수율·성공 확률을 산출
        if (P7_QUANT.search(line) and P7_YIELD_NUM.search(line)
                and not re.search(r"문헌|실험|보고된|아니|않", line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "양자화학 값을 수율이나 성공 확률로 바꿨다",
                           raw.strip()))

        # (e) 생성열이 낮으니 무조건 더 안정
        if (P7_STABLE.search(line) and not P7_STABLE_HEDGE.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "생성열만으로 더 안정하다고 단정했다", raw.strip()))

        # (f) 반응 엔탈피를 자유 에너지나 자발성과 혼동
        if (P7_ENTHALPY.search(line) and P7_GIBBS_CONF.search(line)
                and not P7_ENTH_HEDGE.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "반응 엔탈피를 Gibbs 자유 에너지나 자발성과 섞어 썼다",
                           raw.strip()))

        # (g) 단일 분자 계산으로 메커니즘을 증명했다
        if (P7_QUANT.search(line) and P7_MECHANISM.search(line)
                and P7_PROVE.search(line) and not P7_MECH_HEDGE.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "단일 분자 계산으로 메커니즘을 증명했다고 썼다",
                           raw.strip()))

        # (h) 전역 최저 에너지 구조라고 단정
        if (P7_GLOBALMIN.search(line) and not P7_GMIN_HEDGE.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "최적화 구조를 전역 최저 에너지 구조라고 단정했다",
                           raw.strip()))

        # (i) 실제 궤도 데이터 없이 공간 분포·isosurface 를 주장
        if (P7_ISOSURF.search(line) and not P7_ISO_HEDGE.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "HOMO/LUMO 공간 분포나 isosurface 를 제시했다고 썼다. "
                               "실제 궤도 계수로 만든 것인지 확인한다", raw.strip()))

        # (j) PM7 을 DFT 나 ab initio 로 서술
        if (re.search(r"PM7|MOPAC|반경험", line) and P7_DFT.search(line)
                and not P7_DFT_HEDGE.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "PM7 반경험적 계산을 DFT 나 ab initio 로 썼다",
                           raw.strip()))

        # (k) 부분 전하를 형식 전하와 혼동
        if (re.search(r"부분\s*전하|partial\s*charge|net\s*atomic\s*charge", line)
                and P7_FORMAL_CHG.search(line)
                and not re.search(r"아니|다르|구분|혼동", line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "부분 전하와 형식 전하를 구분하지 않았다", raw.strip()))

        # (l) 수렴하지 않은 결과를 정상으로 서술
        #     '수렴하지 않은' 자체에 '않' 이 들어 있어, 부정 표현은 '정상/성공'
        #     뒤쪽 문맥에서만 찾는다. 앞쪽에서 찾으면 검사가 늘 꺼진다.
        mu = P7_UNCONV.search(line)
        mo = P7_OK_WORD.search(line) if mu else None
        if (mu and mo and mo.start() > mu.start()
                and not re.search(r"아니|않았|않는다|제외|버렸|쓰지|지\s*않",
                                  line[mo.end():])
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "수렴하지 않은 계산을 정상 결과로 썼다", raw.strip()))

    return issues


def phase6_semantic_checks(report_lines, p6):
    """Phase 6 교차 비교 결과를 잘못된 뜻으로 쓴 문장을 찾는다.

    p6 는 phase6_summary.json 의 내용이다. 없으면 검사를 건너뛴다.
    §18 이 열거한 여섯 가지 오류에 대응한다.
    """
    issues = []
    if not p6:
        return issues
    status = (p6.get("inference") or {}).get("status")
    ran = status == "success"
    sx_routes = (p6.get("inference") or {}).get("route_count")
    az_routes = (p6.get("aizynthfinder") or {}).get("route_count")
    yields_valid = bool((p6.get("yield") or {}).get("accepted_any"))

    for no, raw in report_lines:
        line = clean(raw)

        # (a) 실행하지 않은 SynthEx 를 성공으로 보고
        if (not ran and P6_SYNTHEX.search(line) and P6_SUCCESS.search(line)
                and not P6_NOTRUN_HEDGE.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "SynthEx 추론 상태는 '%s' 인데 성공적으로 실행한 것처럼 "
                               "썼다" % status, raw.strip()))

        # (b) 모델이 낸 경로 수를 실험적으로 성공한 경로 수처럼 서술
        if (P6_ROUTE_CNT.search(line) and P6_EXP_WORD.search(line)
                and not P6_EXP_HEDGE.search(line)
                and not P6_NEGATION.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "모델이 계산으로 낸 경로 수를 실험적으로 성공한 경로처럼 "
                               "썼다", raw.strip()))

        # (c) 서로 다른 모델의 점수를 직접 비교
        if (P6_TWO_MODEL.search(line) and P6_SCORE.search(line)
                and P6_CMP_WORD.search(line)
                and not P6_SCORE_HEDGE.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "AiZynthFinder 와 SynthEx 의 점수는 정의가 달라 직접 "
                               "비교할 수 없는데 우열로 썼다", raw.strip()))

        # (d) 기존 결과에 없는 경로를 세계 최초라고 서술
        if (P6_NOVEL.search(line) and not P6_NOVEL_HEDGE.search(line)
                and not P6_NEGATION.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "본 프로젝트 계산 결과에 없다는 것은 상대적 신규성일 뿐인데 "
                               "세계 최초나 신규 합성법으로 썼다", raw.strip()))

        # (e) 검증되지 않은 수율을 유효한 예측으로 보고
        if (not yields_valid and P6_YIELD_WORD.search(line)
                and (P6_VALID_PRED.search(line)
                     or (P6_YIELD_NUM.search(line) and P6_SUCCESS.search(line)))
                and not P6_NEGATION.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "유효한 수율 예측값을 확보하지 못했는데 유효한 예측처럼 "
                               "썼다", raw.strip()))

        # (f) LLM 자연어 서술을 실험적 검증 근거로 사용
        if (P6_LLM_TEXT.search(line) and P6_EXP_WORD.search(line)
                and not P6_LLM_HEDGE.search(line)
                and not P6_NEGATION.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "언어모델의 자연어 평가를 실험적 검증 근거로 썼다",
                           raw.strip()))

        # (g) 경로 수를 성능 우열로 서술
        if (sx_routes is not None and az_routes is not None
                and P6_TWO_MODEL.search(line) and P6_ROUTE_CNT.search(line)
                and P6_CMP_WORD.search(line)
                and not re.search(r"탐색\s*방식|출력\s*수\s*제한|설계가?\s*다르|"
                                  r"우열로\s*읽지|다르다", line)):
            issues.append((no, "두 모델의 경로 수는 탐색 방식과 출력 제한이 달라 성능 "
                               "우열의 근거가 되지 않는다", raw.strip()))

        # (h) SynthEx 가 실제로 낸 경로 수보다 많게 씀
        if ran and sx_routes is not None and P6_SYNTHEX.search(line):
            m = P6_ROUTE_CNT.search(line)
            if m and int(m.group(1)) > sx_routes and int(m.group(1)) != az_routes:
                issues.append((no, "SynthEx 가 낸 경로는 %d개인데 %s개로 썼다"
                               % (sx_routes, m.group(1)), raw.strip()))

    return issues


def phase2_semantic_checks(report_lines, p2):
    """Phase 2 수치를 잘못된 뜻으로 쓴 문장을 찾는다.

    p2 는 phase2_summary.json 의 내용이다. 없으면 검사를 건너뛴다.
    """
    issues = []
    if not p2:
        return issues
    rc = p2.get("route_counts") or {}
    n_total = rc.get("input_route_count")
    n_uniq = rc.get("unique_route_count")
    n_multistep = rc.get("stock_solved_multistep_route_count")
    n_explored = rc.get("mcts_routes_explored")
    n_rxn = p2.get("unique_reaction_count")
    n_steps = p2.get("total_step_count")
    numeric = {}
    for name, val in (("input_route_count", n_total), ("unique_route_count", n_uniq),
                      ("stock_solved_multistep_route_count", n_multistep),
                      ("mcts_routes_explored", n_explored),
                      ("unique_reaction_count", n_rxn), ("total_step_count", n_steps)):
        if isinstance(val, int):
            numeric.setdefault(str(val), []).append(name)

    for no, raw in report_lines:
        line = clean(raw)

        # (a) 경로 수를 반응 수로 쓰거나 그 반대
        for m in NUM_TOKEN.finditer(line):
            tok = m.group(1)
            names = numeric.get(tok)
            if not names:
                continue
            is_route_num = any("route" in n for n in names)
            is_rxn_num = any(n in ("unique_reaction_count", "total_step_count")
                             for n in names)
            # 숫자가 걸린 단위 구와, 숫자 바로 앞의 수식어를 함께 본다.
            after = _unit_phrase(line, m.end())
            before = line[max(0, m.start() - 12):m.start()]
            if is_route_num and not is_rxn_num and RXN_WORD.search(after) \
                    and not ROUTE_WORD.search(after) \
                    and not ROUTE_WORD.search(before):
                issues.append((no, "경로 수를 반응·단계 수로 썼다 (%s=%s)"
                               % (", ".join(names), tok), raw.strip()))
            if is_rxn_num and not is_route_num and ROUTE_WORD.search(after) \
                    and not RXN_WORD.search(after) \
                    and not RXN_WORD.search(before):
                issues.append((no, "반응·단계 수를 경로 수로 썼다 (%s=%s)"
                               % (", ".join(names), tok), raw.strip()))

        # (b) 전체 경로 수와 고유 경로 수 혼동
        if isinstance(n_total, int) and isinstance(n_uniq, int) and n_total != n_uniq:
            if re.search(r"(?<![\w.])%d(?![\d.])" % n_total, line) \
                    and UNIQUE_WORD.search(line):
                issues.append((no, "전체 경로 수(%d)를 고유 경로 수(%d)처럼 썼다"
                               % (n_total, n_uniq), raw.strip()))
            if re.search(r"(?<![\w.])%d(?![\d.])" % n_uniq, line) \
                    and TOTAL_WORD.search(line) and not UNIQUE_WORD.search(line):
                issues.append((no, "고유 경로 수(%d)를 전체 경로 수(%d)처럼 썼다"
                               % (n_uniq, n_total), raw.strip()))

        # (c) 생성 경로 수의 뜻 혼동: 내보낸 경로 수를 '생성된 전체' 로 쓰기
        if isinstance(n_multistep, int) and isinstance(n_explored, int):
            if re.search(r"(?<![\w.])%d(?![\d.])" % n_multistep, line) \
                    and re.search(r"생성된?\s*(전체|총|모든)|탐색한?\s*(전체|총)", line):
                issues.append((no, "%d 은 내보낸 경로 중 재고 해결·다단계 경로 수이며 "
                                   "생성된 전체 경로 수(%d)가 아니다"
                               % (n_multistep, n_explored), raw.strip()))

        # (d) 평가 점수를 수율로 제시
        if SCORE_AS_YIELD.search(line) and not _has(DISCLAIM, line):
            issues.append((no, "평가 점수를 수율로 표현했다", raw.strip()))

        # (e) Top-1 선정 빈도를 합성 성공 확률로 제시
        if PROB_WORD.search(line) and not _has(DISCLAIM, line) \
                and (TOP1_WORD.search(line)
                     or re.search(r"선정\s*빈도|민감도", line)):
            issues.append((no, "Top-1 선정 빈도를 합성 성공 확률로 표현했다",
                           raw.strip()))

        # (f) 반응명 후보를 확정된 반응으로 단정
        if NAMED_RXN.search(line) and DEFINITE.search(line) and not HEDGE.search(line):
            issues.append((no, "반응명 후보를 확정된 반응처럼 단정했다", raw.strip()))

    return issues


# --- Phase 8~10 (물성 추정, 3D 구조, 통합) 검사용 ---
P8_BP = re.compile(r"끓는점|비점|boiling\s*point|\bBP\b")
P8_MP = re.compile(r"녹는점|융점|melting\s*point|\bMP\b")
P8_EST = re.compile(r"EPI\s*Suite|MPBPWIN|KOWWIN|WSKOWWIN|WATERNT|추정값|예측값")
P8_MEASURED = re.compile(r"실측|측정값|실험값|실험적으로\s*(?:측정|확인)|"
                         r"문헌\s*측정")
P8_HEDGE = re.compile(r"추정|예측|아니|않|구분|~?가\s*아니다|differs")
P8_RDKIT = re.compile(r"RDKit|rdkit")
P8_DISTILL = re.compile(r"증류\s*(?:온도|조건)|감압\s*증류|정제\s*방법|"
                        r"공정\s*조건을?\s*(?:정|결정|선택)")
P8_SALT = re.compile(r"브로민화수소산염|브롬화수소산염|hydrobromide|\bHBr\s*염|"
                     r"염\s*형태|salt\s*form")
P8_FREEBASE = re.compile(r"유리\s*염기|free\s*base")
P9_DSV = re.compile(r"Discovery\s*Studio|DSV|BIOVIA")
P9_IMAGE = re.compile(r"화면\s*(?:이미지|캡처|갈무리)|스크린샷|screenshot|"
                      r"3D\s*(?:이미지|렌더|화면)|렌더링\s*이미지")
P9_IMG_HEDGE = re.compile(r"만들지\s*못|생성되지\s*않|사용자\s*조작|보류|"
                          r"대체|아니|않|requires_user_action|미생성")
P9_QUANT = re.compile(r"접근성\s*(?:지수|점수|값)|accessibility\s*(?:score|index)|"
                      r"정량(?:적인?)?\s*접근성|노출\s*면적\s*비율")
P9_QUANT_HEDGE = re.compile(r"정성|아니|않|제공하지|계산하지|산술|직접\s*계산한\s*값이")
P9_SURFACE = re.compile(r"분자\s*표면|molecular\s*surface|solid\s*surface")
P9_SAS = re.compile(r"용매\s*접근\s*가능|solvent[- ]?accessible|\bSASA\b")
P9_ESP = re.compile(r"정전기?\s*퍼텐셜|전자\s*밀도\s*표면|electrostatic\s*potential|"
                    r"\bESP\b\s*(?:표면|surface)")
P9_ESP_HEDGE = re.compile(r"아니|않|전하\s*자료\s*없|실제\s*전하|색만|이름")
P9_CAUSAL = re.compile(r"접근성이?\s*(?:높|좋|크).{0,12}(?:수율|성공|잘\s*된|유리)|"
                       r"표면\s*노출.{0,12}(?:수율|성공|보장)|"
                       r"거리가?\s*(?:짧|가까).{0,16}활성화\s*에너지")
P10_ACCEPTED = re.compile(r"채택(?:된)?\s*수율|accepted[_\s]yield")
P10_ROUTE_N = re.compile(r"경로\s*(\d{2,4})\s*개")
P10_RXN_N = re.compile(r"반응\s*(\d{2,4})\s*(?:개|종)")
P10_EXPERIMENT = re.compile(r"실험(?:으로|적으로)?\s*(?:검증|확인|입증|재현)(?:했|하였|됨|되었)")
P10_EXP_HEDGE = re.compile(r"않|아니|없|못했|미실시|범위\s*밖|문헌에서")


def phase8_9_10_semantic_checks(report_lines, p8, p9, route_n, rxn_n):
    """물성 추정·3D 구조·통합 단계의 수치를 잘못 쓴 문장을 찾는다.

    §39 의 혼동 목록에 대응한다. p8/p9 가 없으면 해당 검사만 건너뛴다.
    """
    issues = []
    for no, raw in report_lines:
        line = clean(raw)

        if p8:
            # (a) 추정 물성을 실측값으로 서술
            # 내장 실험 DB 를 설명하는 줄은 추정값을 실측값이라 한 것이 아니다.
            # NOT_A_CLAIM 에 '실측' 이 들어 있어 여기서는 쓰지 않는다.
            # 쓰면 '실측' 을 방아쇠로 삼는 이 검사가 늘 꺼진다.
            if (P8_EST.search(line) and P8_MEASURED.search(line)
                    and not P8_HEDGE.search(line)
                    and not re.search(r"내장|데이터\s*베이스|데이터베이스|"
                                      r"\bDB\b|experimental_database|"
                                      r"와\s*비교|과\s*비교", line)):
                issues.append((no, "EPI Suite 추정값을 실측값으로 썼다",
                               raw.strip()))

            # (b) RDKit 결과를 EPI Suite 결과로
            if (P8_RDKIT.search(line) and re.search(r"EPI\s*Suite", line)
                    and not re.search(r"아니|다르|다른|구분|별도|각각|않|"
                                      r"안\s*썼|사용하지", line)
                    and not NOT_A_CLAIM.search(line)):
                issues.append((no, "RDKit 결과와 EPI Suite 결과를 구분하지 "
                                   "않았다", raw.strip()))

            # (c) 끓는점과 녹는점을 바꿔 쓴 정황
            if (P8_BP.search(line) and P8_MP.search(line)
                    and re.search(r"같은\s*값|동일|즉|곧", line)
                    and not NOT_A_CLAIM.search(line)):
                issues.append((no, "끓는점과 녹는점을 같은 것처럼 썼다",
                               raw.strip()))

            # (d) 추정 끓는점을 실제 증류·정제 조건으로
            if (P8_BP.search(line) and P8_DISTILL.search(line)
                    and not re.search(r"아니|않|단정하지|말하지", line)
                    and not NOT_A_CLAIM.search(line)):
                issues.append((no, "추정 끓는점으로 실제 증류·정제 조건을 "
                                   "말했다", raw.strip()))

            # (e) 유리 염기 값을 염 형태의 값으로
            if (P8_SALT.search(line) and P8_EST.search(line)
                    and not P8_FREEBASE.search(line)
                    and not re.search(r"아니|않|구분|다르", line)
                    and not NOT_A_CLAIM.search(line)):
                issues.append((no, "유리 염기 기준 추정값을 염 형태의 값처럼 "
                                   "썼다", raw.strip()))

        if p9:
            # (f) 만들지 못한 3D 화면 이미지를 제시했다고
            # 이미지를 실제로 확보했는지는 원본(phase9_summary.json)에서 읽는다.
            # 검사기가 "없다"를 전제로 굳어 있으면, 뒤에 이미지를 얻었을 때
            # 맞는 문장을 틀렸다고 잡는다.
            goal = p9.get("report_image_goal")
            if isinstance(goal, dict):
                img_ok = bool(goal.get("achieved"))
            elif isinstance(goal, str):
                img_ok = goal.strip().upper() == "GO"
            else:
                img_ok = False
            img_ok = img_ok or bool((p9.get("report_images") or {}).get("count"))

            # 이미지를 확보했더라도, 그것이 SaveImage 의 출력이 아니라면
            # "SaveImage 로 저장했다"는 여전히 틀린 주장이다.
            save_failed = ((p9.get("save_image_outcome") or {}).get("result")
                           in ("실패", "failed"))
            if (save_failed and P9_DSV.search(line)
                    and re.search(r"SaveImage", line)
                    and re.search(r"저장|만들|생성|출력|얻", line)
                    and not re.search(r"못|실패|아니|않|0\s*바이트", line)):
                issues.append((no, "SaveImage 가 만들지 못한 이미지를 "
                                   "SaveImage 로 저장했다고 썼다", raw.strip()))
            if (not img_ok and P9_DSV.search(line) and P9_IMAGE.search(line)
                    and not P9_IMG_HEDGE.search(line)
                    and not NOT_A_CLAIM.search(line)):
                issues.append((no, "확보하지 못한 Discovery Studio 화면 "
                                   "이미지를 제시했다고 썼다", raw.strip()))

            # (g) 정성 비교를 정량 지표로
            if (P9_QUANT.search(line) and not P9_QUANT_HEDGE.search(line)
                    and not NOT_A_CLAIM.search(line)):
                issues.append((no, "제공되지 않은 정량 접근성 지표를 썼다",
                               raw.strip()))

            # (h) 분자 표면과 용매 접근 가능 표면을 같은 것으로
            if (P9_SURFACE.search(line) and P9_SAS.search(line)
                    and not re.search(r"아니|다르|다른|구분|같지|별개", line)
                    and not NOT_A_CLAIM.search(line)):
                issues.append((no, "분자 표면과 용매 접근 가능 표면을 같은 "
                                   "것으로 썼다", raw.strip()))

            # (i) 전하 자료 없이 정전기 퍼텐셜 표면이라고
            if (P9_ESP.search(line) and P9_DSV.search(line)
                    and not P9_ESP_HEDGE.search(line)
                    and not NOT_A_CLAIM.search(line)):
                issues.append((no, "실제 전하 자료 연결 없이 정전기 퍼텐셜 "
                                   "표면이라고 썼다", raw.strip()))

            # (j) 접근성에서 수율·성공을 끌어냄
            if (P9_CAUSAL.search(line) and not re.search(r"아니|않|뜻은", line)
                    and not NOT_A_CLAIM.search(line)):
                issues.append((no, "입체 접근성에서 수율이나 반응 성공을 "
                                   "끌어냈다", raw.strip()))

        # (k) 채택된 수율이 있는 것처럼
        if (P10_ACCEPTED.search(line) and re.search(r"\d", line)
                and not re.search(r"0\s*건|없|null|아니|않|못했|하나도|전부",
                                  line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "채택된 수율이 있는 것처럼 수치를 적었다",
                           raw.strip()))

        # (l) 경로 수와 반응 수를 뒤바꿔 씀
        if route_n is not None:
            m = P10_ROUTE_N.search(line)
            if m and rxn_n is not None and int(m.group(1)) == rxn_n:
                issues.append((no, "반응 수(%d)를 경로 수로 썼다" % rxn_n,
                               raw.strip()))
        if rxn_n is not None:
            m = P10_RXN_N.search(line)
            if m and route_n is not None and int(m.group(1)) == route_n:
                issues.append((no, "경로 수(%d)를 반응 수로 썼다" % route_n,
                               raw.strip()))

        # (m) 실험으로 검증했다는 서술
        if (P10_EXPERIMENT.search(line) and not P10_EXP_HEDGE.search(line)
                and not NOT_A_CLAIM.search(line)):
            issues.append((no, "이 과제에 없는 실험 검증을 했다고 썼다",
                           raw.strip()))

    return issues


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", required=True, type=Path)
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--no-integers", action="store_true", help="정수는 확인하지 않는다")
    ap.add_argument("--no-linkage", action="store_true", help="연결 검사를 건너뛴다")
    ap.add_argument("--no-semantic", action="store_true",
                    help="Phase 2 의미 검사를 건너뛴다")
    args = ap.parse_args()

    decimals, integers, keyed = build_index(args.dir)
    rounded = {}
    missing, mislinked, forbidden = [], [], []
    checked = 0

    summary_path = args.dir / "summary.json"
    yields_reportable = True
    if summary_path.exists():
        try:
            y = json.loads(summary_path.read_text(encoding="utf-8")).get("yields", {})
            # 어느 쪽이든 '보고 가능'을 뜻하는 키가 있으면 그것을 따른다
            for key in ("reported_yield_available", "route_yield_reportable",
                        "ranking_permitted"):
                if key in y:
                    yields_reportable = bool(y[key])
                    break
        except ValueError:
            pass

    p2 = None
    for cand in (args.dir / "route_analysis" / "phase2_summary.json",
                 args.dir / "phase2_summary.json"):
        if cand.exists():
            try:
                p2 = json.loads(cand.read_text(encoding="utf-8"))
            except ValueError:
                p2 = None
            break

    report_lines = list(enumerate(
        args.report.read_text(encoding="utf-8").splitlines(), 1))
    p4 = None
    for cand in (args.dir / "yield_prediction" / "phase4_summary.json",
                 args.dir / "phase4_summary.json",
                 args.dir.parent / "yield_prediction" / "phase4_summary.json"):
        if cand.exists():
            try:
                p4 = json.loads(cand.read_text(encoding="utf-8"))
            except ValueError:
                p4 = None
            break

    p5 = None
    for cand in (args.dir / "literature_validation" / "phase5_summary.json",
                 args.dir / "phase5_summary.json",
                 args.dir.parent / "literature_validation" / "phase5_summary.json"):
        if cand.exists():
            try:
                p5 = json.loads(cand.read_text(encoding="utf-8"))
            except ValueError:
                p5 = None
            break

    p6 = None
    for cand in (args.dir / "synthex_comparison" / "phase6_summary.json",
                 args.dir / "phase6_summary.json",
                 args.dir.parent / "synthex_comparison" / "phase6_summary.json"):
        if cand.exists():
            try:
                p6 = json.loads(cand.read_text(encoding="utf-8"))
            except ValueError:
                p6 = None
            break

    p7 = None
    for cand in (args.dir / "quantum_chemistry" / "phase7_summary.json",
                 args.dir / "phase7_summary.json",
                 args.dir.parent / "quantum_chemistry" / "phase7_summary.json"):
        if cand.exists():
            try:
                p7 = json.loads(cand.read_text(encoding="utf-8"))
            except ValueError:
                p7 = None
            break

    p8 = p9 = None
    for attr, cands in (
            ("p8", (args.dir / "physicochemical_properties" /
                    "phase8_summary.json",
                    args.dir / "phase8_summary.json",
                    args.dir.parent / "physicochemical_properties" /
                    "phase8_summary.json")),
            ("p9", (args.dir / "structure_visualization" /
                    "phase9_summary.json",
                    args.dir / "phase9_summary.json",
                    args.dir.parent / "structure_visualization" /
                    "phase9_summary.json"))):
        for cand in cands:
            if cand.exists():
                try:
                    val = json.loads(cand.read_text(encoding="utf-8"))
                except ValueError:
                    val = None
                if attr == "p8":
                    p8 = val
                else:
                    p9 = val
                break

    route_n = rxn_n = None
    if p2:
        route_n = (p2.get("route_counts") or {}).get("unique_route_count")
        rxn_n = p2.get("unique_reaction_count")

    hidden = antipattern_lines(report_lines)

    # 문장 단위로 이어 붙여 검사해 봤으나, 표의 이웃 행과 이웃 문장이 섞여
    # 오탐이 더 늘었다. 줄 단위를 유지한다. 그 대신 한 문장이 여러 줄에 걸쳐
    # 부정 표현이 다음 줄에 있는 경우는 사람이 확인해야 한다.
    semantic = ([] if args.no_semantic
                else phase2_semantic_checks(report_lines, p2)
                + phase4_semantic_checks(report_lines, p4)
                + phase5_semantic_checks(report_lines, p5)
                + phase6_semantic_checks(report_lines, p6)
                + phase7_semantic_checks(report_lines, p7)
                + phase8_9_10_semantic_checks(report_lines, p8, p9,
                                              route_n, rxn_n))
    # 금지 사항을 열거하는 구역의 문장은 위반이 아니다
    suppressed = [i for i in semantic if i[0] in hidden]
    semantic = [i for i in semantic if i[0] not in hidden]

    for no, raw in report_lines:
        line = clean(raw)

        if (not yields_reportable and YIELD_CLAIM.search(line)
                and ROUTE_STEP.search(line) and not NOT_A_CLAIM.search(line)):
            forbidden.append((no, raw.strip()))

        wanted = [pats for word, pats in CONTEXT_RULES if word in line]

        for m in DECIMAL.finditer(line):
            token = m.group(1)
            places = len(token.split(".")[1])
            table = rounded.setdefault(places, {round(v, places) for v in decimals})
            checked += 1
            if round(float(token), places) not in table:
                missing.append((no, token, raw.strip()))
                continue
            if wanted and not args.no_linkage:
                names = keys_for(token, keyed)
                if names and not any(p in n for pats in wanted for p in pats for n in names):
                    mislinked.append((no, token, sorted(names)[:4], raw.strip()))

        if not args.no_integers:
            for m in INTEGER.finditer(DECIMAL.sub(" ", line)):
                token = m.group(1)
                if re.fullmatch(r"(19|20)\d\d", token):
                    continue
                checked += 1
                if token not in integers:
                    missing.append((no, token, raw.strip()))

    print("확인한 수치 %d개" % checked)
    print("  근거를 찾지 못한 수치 %d개" % len(missing))
    for no, token, text in missing:
        print("    %d줄  %s  ← %s" % (no, token, text[:88]))
    print("  항목 연결이 어긋난 수치 %d개" % len(mislinked))
    for no, token, names, text in mislinked:
        print("    %d줄  %s  (results 에서는 %s 자리의 값)  ← %s"
              % (no, token, ", ".join(names), text[:70]))
    print("  수율 보고 금지인데 수율을 제시한 문장 %d개" % len(forbidden))
    for no, text in forbidden:
        print("    %d줄  ← %s" % (no, text[:88]))
    # 어느 단계의 요약이 없어 건너뛰었는지 알린다.
    skipped = [n for n, v in (("Phase 2", p2), ("Phase 4", p4),
                              ("Phase 5", p5), ("Phase 6", p6),
                              ("Phase 7", p7), ("Phase 8", p8),
                              ("Phase 9", p9)) if v is None]
    if skipped:
        print("  의미 검사 건너뜀: %s (해당 요약 파일 없음)" % ", ".join(skipped))
    # 지적은 어느 단계가 없든 항상 출력한다. 집계만 하고 숨기지 않는다.
    if suppressed:
        print("  금지 사항 열거 구역이라 제외한 문장 %d개 (줄 %s)"
              % (len(suppressed),
                 ", ".join(str(i[0]) for i in sorted(suppressed)[:8])))
    print("  수치의 뜻을 잘못 쓴 문장 %d개" % len(semantic))
    for no, why, text in semantic:
        print("    %d줄  %s  ← %s" % (no, why, text[:72]))

    bad = len(missing) + len(mislinked) + len(forbidden) + len(semantic)
    if bad:
        print("문제 %d건. 보고서가 아니라 results 에서 값을 다시 가져온다." % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
