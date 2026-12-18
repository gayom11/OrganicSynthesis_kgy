"""Phase 5: 문헌 및 특허 근거를 구조화한다.

이 스크립트의 입력은 아래 SOURCES / EXAMPLES 상수다. 이 상수는 실제로 웹에서
읽은 원문에서 수작업으로 추출한 것이며, 각 항목은 verbatim(원문 그대로 확인)
인지 summary(페이지 요약본 경유, 미확인)인지를 evidence_grade 로 구분한다.

§22.1  존재하지 않는 DOI/특허번호를 만들지 않는다 -> 모든 식별자는 Crossref
       또는 Google Patents 에서 실제 확인한 것만 넣는다.
§22.2  확인하지 않은 원문을 읽었다고 주장하지 않는다 -> evidence_grade 로 구분.
§22.3  실험 수율을 추정해 채우지 않는다 -> reported_yield 는 원문 인용만.
§22.4  구조가 다른 반응의 수율을 대상 반응에 연결하지 않는다 -> 일치 수준을
       이름이 아니라 RDKit canonical SMILES 비교로 계산한다 (§8).
"""
import argparse
import io, csv, json, os, time
from rdkit import Chem, RDLogger
RDLogger.DisableLog('rdApp.*')

RETRIEVAL_DATE = "2026-12-15"

# --------------------------------------------------------------------------
# 화합물 사전. 키는 이 파일 안에서만 쓰는 약칭이고, 값이 실제 구조다.
# 이름이 아니라 이 SMILES 로 일치 여부를 판정한다 (§8).
# --------------------------------------------------------------------------
CPD = {
    "dmtp":        ("2,4-dimethylbenzenethiol",                  "Cc1ccc(S)c(C)c1"),
    "2-iodoaniline": ("2-iodoaniline",                           "Nc1ccccc1I"),
    "2-bromoaniline": ("2-bromoaniline",                          "Nc1ccccc1Br"),
    "1-iodo-24-dmb": ("1-iodo-2,4-dimethylbenzene",              "Cc1ccc(I)c(C)c1"),
    "2-aminothiophenol": ("2-aminobenzenethiol",                 "Nc1ccccc1S"),
    "2-cl-nitrobenzene": ("1-chloro-2-nitrobenzene",              "O=[N+]([O-])c1ccccc1Cl"),
    "2-f-nitrobenzene": ("1-fluoro-2-nitrobenzene",               "O=[N+]([O-])c1ccccc1F"),
    "nitro-thioether": ("2-nitrophenyl 2,4-dimethylphenyl sulfide", "Cc1ccc(Sc2ccccc2[N+](=O)[O-])c(C)c1"),
    "amino-thioether": ("2-[(2,4-dimethylphenyl)sulfanyl]aniline", "Cc1ccc(Sc2ccccc2N)c(C)c1"),
    "bcea":        ("bis(2-chloroethyl)amine",                   "ClCCNCCCl"),
    "vortioxetine": ("vortioxetine (free base)",                 "Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1"),
    "2-br-iodobenzene": ("1-bromo-2-iodobenzene",                "Brc1ccccc1I"),
    "12-dibromobenzene": ("1,2-dibromobenzene",                  "Brc1ccccc1Br"),
    "12-diiodobenzene": ("1,2-diiodobenzene",                    "Ic1ccccc1I"),
    "12-dichlorobenzene": ("1,2-dichlorobenzene",                "Clc1ccccc1Cl"),
    "1-br-2-cl-benzene": ("1-bromo-2-chlorobenzene",             "Clc1ccccc1Br"),
    "1-cl-2-iodobenzene": ("1-chloro-2-iodobenzene",             "Clc1ccccc1I"),
    "piperazine":  ("piperazine",                                "C1CNCCN1"),
    "boc-piperazine": ("tert-butyl piperazine-1-carboxylate",    "CC(C)(C)OC(=O)N1CCNCC1"),
    "bromo-thioether": ("(2-bromophenyl)(2,4-dimethylphenyl)sulfane", "Cc1ccc(Sc2ccccc2Br)c(C)c1"),
    "iodo-thioether": ("(2,4-dimethylphenyl)(2-iodophenyl)sulfane", "Cc1ccc(Sc2ccccc2I)c(C)c1"),
    "2-iodothiophenol": ("2-iodobenzenethiol",                   "Sc1ccccc1I"),
    "24-dimethylaniline": ("2,4-dimethylaniline",                "Cc1ccc(N)c(C)c1"),
    "2-br-phenylpiperazine": ("1-(2-bromophenyl)piperazine",     "Brc1ccccc1N1CCNCC1"),
    "boc-2-br-phenylpiperazine": ("tert-butyl 4-(2-bromophenyl)piperazine-1-carboxylate",
                                  "CC(C)(C)OC(=O)N1CCN(c2ccccc2Br)CC1"),
    "2-piperazinylaniline": ("2-(piperazin-1-yl)aniline",        "Nc1ccccc1N1CCNCC1"),
    "2-piperazinylthiophenol": ("2-(piperazin-1-yl)benzenethiol", "Sc1ccccc1N1CCNCC1"),
    "boc-amino-thioether": ("tert-butyl 4-[2-(2,4-dimethylphenylsulfanyl)phenyl]piperazine-1-carboxylate",
                            "CC(C)(C)OC(=O)N1CCN(c2ccccc2Sc2ccc(C)cc2C)CC1"),
}

def canon(smiles):
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        raise ValueError("SMILES 파싱 실패: %s" % smiles)
    return Chem.MolToSmiles(m)

def inchikey(smiles):
    m = Chem.MolFromSmiles(smiles)
    return Chem.MolToInchiKey(m) if m else None

# --------------------------------------------------------------------------
# 출처. 모두 실제로 페이지를 열어 서지사항을 확인한 것이다.
# access 는 원문 중 실제로 읽은 범위.
# --------------------------------------------------------------------------
SOURCES = [
 dict(evidence_id="L01", source_type="patent",
      doi_or_patent_number="WO2007144005A1",
      title="1-[2-(2,4-dimethylphenylsulfanyl)-phenyl]piperazine as a compound with combined "
            "serotonin reuptake, 5-HT3 and 5-HT1A activity for the treatment of cognitive impairment",
      authors_or_applicant="H. Lundbeck A/S",
      publication_year=2007, priority_date="2006-06-16", publication_date="2007-12-21",
      source_url="https://patents.google.com/patent/WO2007144005A1/en",
      patent_family_identifier="FAM-LUNDBECK-2006 (PCT/DK2007/050075; 31개국 패밀리)",
      full_text_access_status="전문 확인 (305,214자 중 0~279,700자 verbatim; 명세서 전체, "
                              "Example 3a~25, 청구항 1~43 포함)",
      role="오리지네이터 특허. 보티옥세틴 물질/염/용도 + Pd 촉매 합성 공정.",
      notes="세 EP 특허가 공통으로 선행기술로 인용하는 문서. 대표 경로 X004 의 선례 여부를 "
            "확인하기 위한 1순위 출처였다."),
 dict(evidence_id="L02", source_type="patent",
      doi_or_patent_number="WO2013102573A1",
      title="Process for the manufacture of 1-[2-(2,4-dimethyl-phenylsulfanyl)-phenyl]-piperazine",
      authors_or_applicant="H. Lundbeck A/S (inventor: Kim Lasse Christensen)",
      publication_year=2013, priority_date="2012-01-03", publication_date="2013-07-11",
      source_url="https://patents.google.com/patent/WO2013102573A1/en",
      patent_family_identifier="FAM-LUNDBECK-2012 (PCT/EP2012/076377; EP2800746, US9133144 등)",
      full_text_access_status="부분 확인 (89,919자 중 0~39,940자 verbatim; 배경/요약/상세설명 "
                              "일부. 실시예 1~4 와 청구항은 요약본 경유, 미확인)",
      role="Pd 촉매 3성분 커플링 공정 특허.",
      notes="Definitions 절에 1-(2-브로모페닐)피페라진이 '불순물 C' 로 명시되어 있다. "
            "즉 이 공정에서 해당 화합물은 시약이 아니라 부산물이다."),
 dict(evidence_id="L03", source_type="patent",
      doi_or_patent_number="EP3023417B1",
      title="Process for the preparation of an antidepressant and the intermediates thereof",
      authors_or_applicant="Dipharma Francis S.r.l. (Giannotti, Graziosi, Attolino, Allegrini)",
      publication_year=2017, priority_date="2014-11-21", publication_date="2017-06-28",
      source_url="https://patents.google.com/patent/EP3023417B1/en",
      patent_family_identifier="FAM-DIPHARMA-2014 (EP3023417A1/B1; US9550743B2 등)",
      full_text_access_status="부분 확인 (약 40,000자 verbatim; Example 1 Step B, 4, 5 및 "
                              "6~7 서두 포함. Example 1 Step A, 2, 3, 6, 8 의 수율은 요약본 경유, 미확인)",
      role="니트로 경유 + 비스메실레이트/암모니아 고리화 공정.",
      notes="피페라진 고리를 비스(2-클로로에틸)아민이 아니라 비스메실레이트 + NH3 로 닫는다. "
            "즉 X019 와 전략은 같고 시약이 다르다."),
 dict(evidence_id="L04", source_type="patent",
      doi_or_patent_number="EP2894154A1",
      title="Synthesis of vortioxetine via (2-(piperazine-1-yl)phenyl)aniline intermediates",
      authors_or_applicant="Lek Pharmaceuticals d.d.",
      publication_year=2015, priority_date="2014-01-14", publication_date="2015-07-15",
      source_url="https://patents.google.com/patent/EP2894154A1/en",
      patent_family_identifier="FAM-LEK-2014A (EP14151147.7; WO2015107057A1; CN106103419A)",
      full_text_access_status="부분 확인 (약 40,000자 verbatim; 배경/요약/상세설명. "
                              "Example 1~15 와 청구항은 요약본 경유, 미확인)",
      role="Sandmeyer 형 다이아조늄 경유 C-S 결합 형성 공정.",
      notes="EP 출원은 거절되어 소멸(Ceased). 특허성 여부와 실험 기재의 사실 여부는 별개다."),
 dict(evidence_id="L05", source_type="patent",
      doi_or_patent_number="EP2930171A1",
      title="Synthesis of vortioxetine via (2,4-dimethylphenyl)(2-iodophenyl)sulfane intermediate",
      authors_or_applicant="Lek Pharmaceuticals d.d.",
      publication_year=2015, priority_date="2014-04-07", publication_date="2015-10-14",
      source_url="https://patents.google.com/patent/EP2930171A1/en",
      patent_family_identifier="FAM-LEK-2014B (EP14163774.4; WO2015155153A1; CN106458943B)",
      full_text_access_status="부분 확인 (약 40,000자 verbatim; 배경/요약/상세설명. "
                              "Example 1~9 및 참고예와 청구항은 요약본 경유, 미확인)",
      role="Cu 촉매 아릴 요오다이드 + 피페라진 커플링 공정.",
      notes="FAM-LEK-2014A 와 우선일이 다른 별개 출원이므로 독립 출처로 센다. EP 출원은 소멸."),
 dict(evidence_id="L06", source_type="patent",
      doi_or_patent_number="US9493409B2",
      title="Process for the synthesis of 1-(2-((2,4-dimethylphenyl)thio)phenyl)piperazine",
      authors_or_applicant="Lek Pharmaceuticals d.d. (inventor: Borut Zupancic)",
      publication_year=2016, priority_date="2013-04-04", publication_date="2016-11-15",
      source_url="https://patents.google.com/patent/US9493409B2/en",
      patent_family_identifier="FAM-LEK-2013 (EP13162296.1; WO2014161976A1; EP2981520; CN105283442)",
      full_text_access_status="부분 확인 (72,341자 중 0~39,943자 verbatim; 배경/정의/요약 및 "
                              "Embodiment 1~59 일부. Example 1~6 과 청구항은 요약본 경유, 미확인)",
      role="팔라듐 비사용 니트로 경유 공정. 최종 단계는 비스(2-클로로에틸)아민 염산염.",
      notes="배경 절에 Boc 보호된 1-(2-브로모페닐)피페라진 + 2,4-다이메틸싸이오페놀 Pd 커플링이 "
            "선행기술로 verbatim 기재되어 있고, 출처를 J. Med. Chem. 2011, 54, 3206-3221 로 지목한다. "
            "이것이 대표 경로 X004 추적의 결정적 단서였다."),
 dict(evidence_id="L07", source_type="patent",
      doi_or_patent_number="US9920021B2",
      title="Method of preparing vortioxetine",
      authors_or_applicant="Zentiva k.s. (Klvana, Radl, Richter)",
      publication_year=2018, priority_date="2014-07-08", publication_date="2018-03-20",
      source_url="https://patents.google.com/patent/US9920021B2/en",
      patent_family_identifier="FAM-ZENTIVA-2014 (PCT/CZ2015/000071; WO2016004908A1; US20170204074A1)",
      full_text_access_status="부분 확인 (70,559자 중 0~39,943자 verbatim; 명세서, 절차 서술, "
                              "Example 1~3 전체와 Example 4 서두, 그리고 보티옥세틴 4-클로로벤조에이트 "
                              "제조 절차. Example 7~14 와 청구항은 요약본 경유, 미확인)",
      role="니트로 경유 + 비스(2-클로로에틸)아민 고리화 공정.",
      notes="X019 와 동일한 변환의 실험 수율을 원문 그대로 확보한 유일한 출처다."),
 dict(evidence_id="L08", source_type="patent",
      doi_or_patent_number="US10428033B2",
      title="Process for the preparation of vortioxetine and salts thereof",
      authors_or_applicant="Piramal Enterprises Ltd. (Gharpure, Sharma, Kansagara)",
      publication_year=2019, priority_date="2017-02-15", publication_date="2019-10-01",
      source_url="https://patents.google.com/patent/US10428033B2/en",
      patent_family_identifier="FAM-PIRAMAL-2017 (US15/896,193; US20180230116A1)",
      full_text_access_status="부분 확인 (63,932자 중 0~39,942자 verbatim; 배경/요약/상세설명 "
                              "일부. Example 1~2 와 청구항은 요약본 경유, 미확인)",
      role="고리형 아마이드(NMP) 용매에서의 비스(2-클로로에틸)아민 고리화 공정.",
      notes="명세서 본문에 'about 70% yield' 가 verbatim 으로 있으나 이는 실시예 수율이 아니라 "
            "발명의 일반적 서술이다. 둘을 구분해 기록한다 (§9)."),
 dict(evidence_id="L09", source_type="patent",
      doi_or_patent_number="US12281088B2",
      title="Process for the synthesis of vortioxetine",
      authors_or_applicant="Suzhou Fude Zhaofeng Biochemical Technology Co. Ltd. (Lihua Zhou)",
      publication_year=2025, priority_date="2020-09-10", publication_date="2025-04-22",
      source_url="https://patents.google.com/patent/US12281088B2/en",
      patent_family_identifier="FAM-FUDE-2020 (PCT/CN2021/070481; WO2022052391A1; US20220251055A1)",
      full_text_access_status="전문 확인 (48,065자 중 0~39,942자 verbatim; 명세서 전체, "
                              "Example 1~6 전체, 청구항 1~5 포함)",
      role="Cu 촉매 원팟 C-S/C-N 동시 커플링 공정.",
      notes="가장 최근(2025년 등록) 공정. 6개 실시예의 수율이 모두 verbatim 으로 확인된다."),
 dict(evidence_id="L10", source_type="journal_article",
      doi_or_patent_number="10.1021/jm101459g",
      title="Discovery of 1-[2-(2,4-Dimethylphenylsulfanyl)phenyl]piperazine (Lu AA21004): "
            "A Novel Multimodal Compound for the Treatment of Major Depressive Disorder",
      authors_or_applicant="Benny Bang-Andersen, Thomas Ruhland, Morten Jorgensen, Garrick Smith 외",
      publication_year=2011, priority_date=None, publication_date="2011-05-12",
      source_url="https://doi.org/10.1021/jm101459g",
      patent_family_identifier=None,
      full_text_access_status="전문 미확보. DOI 는 Crossref 에서 실존 확인 "
                              "(J. Med. Chem. 54(9), 3206-3221). 본문은 ACS 403 Forbidden, "
                              "PubMed 쿠키 스텁, PMC 미수록, Europe PMC 403 으로 접근 실패. "
                              "우회 시도하지 않음 (§6).",
      role="보티옥세틴 최초 보고 논문. L06 이 Boc 경로의 출처로 지목한 1차 문헌.",
      notes="실험 절 미확인. 따라서 이 문헌을 근거로 X004 의 수율이나 조건을 주장하지 않는다 (§22.2)."),
 dict(evidence_id="L11", source_type="review_article",
      doi_or_patent_number="10.1039/D3RA06391G",
      title="Synthesis of anti-depressant molecules via metal-catalyzed reactions: a review",
      authors_or_applicant="Aqsa Kanwal, Uzma Afzal, Muhammad Zubair, Muhammad Imran, Nasir Rasool",
      publication_year=2024, priority_date=None, publication_date="2024",
      source_url="https://doi.org/10.1039/D3RA06391G",
      patent_family_identifier=None,
      full_text_access_status="전문 미확보. DOI 는 Crossref 에서 실존 확인 "
                              "(RSC Adv. 14(10), 6948-6971, 2024, CC-BY 3.0, 참고문헌 217건). "
                              "pubs.rsc.org 가 403 Forbidden 을 반환. 라이선스는 오픈액세스이므로 "
                              "유료 장벽이 아니라 자동 접근 차단으로 판단된다. 우회 시도하지 않음.",
      role="금속 촉매 항우울제 합성 리뷰. 1차 문헌 추적용 후보였다.",
      notes="본문 미확인이므로 이 리뷰에서 어떤 수율도 인용하지 않는다. 리뷰의 수율 재기술은 "
            "어차피 1차 실험 근거가 아니다 (§7)."),
]

# --------------------------------------------------------------------------
# 문헌 실험 예시. reactants/product 는 SMILES 로 적어 일치 판정을 계산한다.
# evidence_grade: "verbatim" = 원문 그대로 확인, "summary_only" = 페이지 요약본
#   경유로 미확인. summary_only 는 검증된 근거로 채택하지 않는다 (§9).
# yield_basis: 수율이 어떤 형태 기준인지. 모르면 unknown.
# --------------------------------------------------------------------------
EXAMPLES = [
 # --- WO2007144005A1 (Lundbeck) : Pd 원팟/순차 ---
 dict(example_id="L01-EX23", source="L01", locator="Example 23",
      reactants=["2-br-iodobenzene","dmtp","piperazine"], product="vortioxetine",
      conditions="Pd(dba)2 6.6 g / rac-BINAP 13.6 g / NaOtBu 815 g / 톨루엔 4 L / 환류 5 h (원팟)",
      reported_yield=84.0, yield_quote="producing 895 g (84 % yield).",
      yield_definition="isolated", isolated_form="hydrobromide salt",
      yield_basis="HBr 염 기준", evidence_grade="verbatim", scale="2.83 mol (싸이올 기준)"),
 dict(example_id="L01-EX25", source="L01", locator="Example 25",
      reactants=["2-br-iodobenzene","dmtp","piperazine"], product="vortioxetine",
      conditions="Pd(dba)2 / rac-BINAP / NaOtBu / 톨루엔 / 환류 밤새 후 피페라진 추가, 환류 4 h (순차, 단일 반응기)",
      reported_yield=87.0, yield_quote="producing 46,8 g (87 % yield).",
      yield_definition="isolated", isolated_form="hydrobromide salt",
      yield_basis="HBr 염 기준", evidence_grade="verbatim", scale="141.4 mmol (싸이올 기준)"),
 dict(example_id="L01-EX24", source="L01", locator="Example 24",
      reactants=["2-br-iodobenzene","dmtp","piperazine"], product="vortioxetine",
      conditions="Example 25 와 동일 시약, 여과 후 여액을 새 NaOtBu/피페라진/Pd 에 옮김, 환류 2 h",
      reported_yield=75.0, yield_quote="producing 40,18 g of off-white powder (75 % yield)",
      yield_definition="isolated", isolated_form="hydrobromide salt",
      yield_basis="HBr 염 기준", evidence_grade="verbatim", scale="141.4 mmol (싸이올 기준)"),
 dict(example_id="L01-EX20", source="L01", locator="Example 20",
      reactants=["12-dibromobenzene","dmtp","boc-piperazine"], product="vortioxetine",
      conditions="Pd(dba)2 4.6 g / rac-BINAP 13.1 g / NaOtBu 61 g / 톨루엔 800 mL / 80 C 10 h 후 110 C 6 h, 이어서 HBr 탈보호",
      reported_yield=61.0,
      yield_quote="produced 98 g of 4-[2-(2,4- Dimethyl-phenylsulfanyl)-phenyl]-piperazine hydrobromide (61 %).",
      yield_definition="isolated", isolated_form="hydrobromide salt",
      yield_basis="HBr 염 기준", evidence_grade="verbatim", scale="424 mmol (아릴 다이할라이드 기준)"),
 dict(example_id="L01-EX21", source="L01", locator="Example 21",
      reactants=["2-br-iodobenzene","dmtp","boc-piperazine"], product="vortioxetine",
      conditions="Pd(dba)2 2.08 g / rac-BINAP 4.51 g / NaOtBu 87 g / 톨루엔 1 L / 100 C 밤새 후 환류 24 h, 이어서 HBr 탈보호 18 h",
      reported_yield=36.0,
      yield_quote="produced 49 g of 4-[2-(2,4-Dimethyl-phenylsulfanyl)- phenylj-piperazine hydrobromide (36 %)",
      yield_definition="isolated", isolated_form="hydrobromide salt",
      yield_basis="HBr 염 기준", evidence_grade="verbatim", scale="362 mmol"),
 dict(example_id="L01-EX19", source="L01", locator="Example 19",
      reactants=["bromo-thioether","boc-piperazine"], product="vortioxetine",
      conditions="Pd2(dba)3 312 mg / rac-BINAP 637 mg / NaOtBu 3.9 g / 톨루엔 50 mL / 80 C 15 h, 이어서 HCl 탈보호",
      reported_yield=66.0,
      yield_quote="...(22 mmol) as a white powder in 66 % overall yield having a purity of 99.5 % by LC-MS.",
      yield_definition="overall (2단계)", isolated_form="fumarate salt",
      yield_basis="푸마르산염 기준, 2단계 합산", evidence_grade="verbatim", scale="34 mmol"),
 dict(example_id="L01-EX17", source="L01", locator="Example 17",
      reactants=["2-br-iodobenzene","dmtp"], product="bromo-thioether",
      conditions="Pd2(dba)3 324 mg / DPEPhos 381 mg / KOtBu 8.7 g / 톨루엔 100 mL / 100 C 1 h",
      reported_yield=99.0, yield_quote="evaporated to 21 g of a orange-reddish oil (99 % yield)",
      yield_definition="조생성물 (정제 전)", isolated_form="free base (oil)",
      yield_basis="유리 염기 기준", evidence_grade="verbatim", scale="71 mmol"),
 # --- US9920021B2 (Zentiva) : X019 와 동일 변환 ---
 dict(example_id="L07-CB", source="L07", locator="보티옥세틴 4-클로로벤조에이트 제조 절차 (명세서 본문)",
      reactants=["amino-thioether","bcea"], product="vortioxetine",
      conditions="비스(2-클로로에틸)아민 염산염 10.95 g (61.35 mmol) / KI 7.03 g / Na2CO3 12 g / "
                 "톨루엔 37 mL + 물 60 mL / N2 환류 30 h, 이후 4-클로로벤조산 8.44 g 으로 염 형성",
      reported_yield=50.0,
      yield_quote="12.8 g of white crystals are obtained (50%); HPLC purity 99.8%.",
      yield_definition="isolated", isolated_form="4-chlorobenzoate salt",
      yield_basis="4-클로로벤조산염 기준", evidence_grade="verbatim",
      scale="56.43 mmol (아닐린 염산염 기준)",
      extra_note="HPLC 99.8% 는 순도이지 수율이 아니다. 별도 항목으로 분리해 기록한다 (§12)."),
 dict(example_id="L07-EX1", source="L07", locator="Example 1",
      reactants=["2-cl-nitrobenzene","dmtp"], product="nitro-thioether",
      conditions="NaOH 30 g / 에탄올 550 mL / 50 C",
      reported_yield=100.0, yield_quote="The yield of the bright yellow product is 191 g (100%).",
      yield_definition="isolated", isolated_form="neutral",
      yield_basis="유리 화합물 기준", evidence_grade="verbatim", scale="739 mmol"),
 dict(example_id="L07-EX4", source="L07", locator="Example 4",
      reactants=["nitro-thioether"], product="amino-thioether",
      conditions="Pd/C / 아세트산에틸 / H2 300-400 kPa / 20 C 24 h, 이어서 HCl/에탄올",
      reported_yield=94.0, yield_quote="7.73 g of white crystals are obtained (yield 94%), HPLC purity 99.3%.",
      yield_definition="isolated", isolated_form="hydrochloride salt",
      yield_basis="염산염 기준", evidence_grade="verbatim", scale="30.85 mmol"),
 # --- US10428033B2 (Piramal) ---
 dict(example_id="L08-DESC", source="L08", locator="명세서 본문 (실시예 아님)",
      reactants=["amino-thioether","bcea"], product="vortioxetine",
      conditions="NMP 등 고리형 아마이드 용매 / 80-180 C (바람직하게는 100-150 C)",
      reported_yield=70.0,
      yield_quote="to provide vortioxetine hydrochloride with about 70% yield and a purity of at least 99% HPLC purity.",
      yield_definition="발명의 일반적 서술 (specification statement)", isolated_form="hydrochloride salt",
      yield_basis="염산염 기준", evidence_grade="verbatim_but_not_an_example",
      scale=None,
      extra_note="이 값은 개별 실험 예시의 수율이 아니라 명세서가 주장하는 공정 수율이다. "
                 "§9 에 따라 실시예 수율과 구분한다."),
 # --- US12281088B2 (Suzhou Fude) : Cu 원팟 ---
 dict(example_id="L09-EX1", source="L09", locator="Example 1",
      reactants=["12-diiodobenzene","dmtp","piperazine"], product="vortioxetine",
      conditions="CuI 1.9 g / 리간드 L1 3 g / K3PO4 23.3 g / DMF 100 mL / 100 C 10 h",
      reported_yield=74.0, yield_quote="Yield: 28 g, 74%.",
      yield_definition="isolated", isolated_form="hydrobromide salt",
      yield_basis="HBr 염 기준", evidence_grade="verbatim", scale="100 mmol"),
 dict(example_id="L09-EX3", source="L09", locator="Example 3",
      reactants=["12-dichlorobenzene","dmtp","piperazine"], product="vortioxetine",
      conditions="Cu(OTf)2 3.6 g / 리간드 L6 2.9 g / K2CO3 15.2 g / DMSO 100 mL / 120 C 12 h",
      reported_yield=77.0, yield_quote="Yield: 29 g, 77%.",
      yield_definition="isolated", isolated_form="hydrobromide salt",
      yield_basis="HBr 염 기준", evidence_grade="verbatim", scale="100 mmol"),
 dict(example_id="L09-EX6", source="L09", locator="Example 6",
      reactants=["2-br-iodobenzene","dmtp","piperazine"], product="vortioxetine",
      conditions="CuCl 1.0 g / 리간드 L5 3.1 g / K2CO3 15.2 g / DMF 100 mL / 100 C 9 h",
      reported_yield=77.0, yield_quote="Yield: 29 g, 77%.",
      yield_definition="isolated", isolated_form="hydrobromide salt",
      yield_basis="HBr 염 기준", evidence_grade="verbatim", scale="100 mmol"),
 # --- EP2930171A1 (Lek B) : 요약본 경유, 미확인 ---
 dict(example_id="L05-EX2", source="L05", locator="Example 2",
      reactants=["2-aminothiophenol","1-iodo-24-dmb"], product="amino-thioether",
      conditions="CuI 0.19 g / K2CO3 6.90 g / DMSO 50 mL / 120 C / N2 / 16 h",
      reported_yield=94.0, yield_quote="(2.15 g, 94% yield)",
      yield_definition="isolated", isolated_form="free base (oil)",
      yield_basis="유리 염기 기준", evidence_grade="summary_only", scale="10.0 mmol"),
 dict(example_id="L05-EX6", source="L05", locator="Example 6",
      reactants=["24-dimethylaniline","2-iodothiophenol"], product="iodo-thioether",
      conditions="NaNO2 로 다이아조화 후 KOH 5.6 g / MeCN / 70 C 16 h",
      reported_yield=61.0, yield_quote="(2.60 g, 61% yield)",
      yield_definition="isolated", isolated_form="free base",
      yield_basis="유리 염기 기준", evidence_grade="summary_only", scale="12.5 mmol",
      extra_note="2,4-다이메틸아닐린이 다이아조늄을 거쳐 C-S 결합의 아릴 공여체로 쓰인 유일한 사례. "
                 "X005 의 절단 방식과 관련된다."),
 dict(example_id="L05-EX7", source="L05", locator="Example 7",
      reactants=["iodo-thioether","piperazine"], product="vortioxetine",
      conditions="CuI 19 mg / 2-페닐페놀 68 mg / K3PO4 0.42 g / DMSO 2 mL / 120 C / N2 / 20 h",
      reported_yield=None, yield_quote="수율 기재 없음 (MS 299 로 생성 확인만)",
      yield_definition="not_reported", isolated_form="free base",
      yield_basis=None, evidence_grade="summary_only", scale="1.0 mmol"),
 # --- EP3023417B1 (Dipharma) ---
 dict(example_id="L03-EX5", source="L03", locator="Example 5",
      reactants=["amino-thioether"], product="vortioxetine",
      conditions="비스메실레이트 2 g (4.23 mmol) 를 18.3% NH3/MeOH 10 mL, 40 C 4 h (다단계 중 최종 고리화)",
      reported_yield=None,
      yield_quote="concentrated to give 1.38 g of vortioxetine free base. (백분율 수율 기재 없음)",
      yield_definition="not_reported", isolated_form="free base",
      yield_basis=None, evidence_grade="verbatim", scale="4.23 mmol",
      extra_note="1.38 g 은 이론량(약 1.26 g) 의 약 109% 로, 정제 전 조생성물로 보인다. "
                 "백분율 수율이 기재되지 않았으므로 수율 근거로 채택하지 않는다. "
                 "반응물 란의 amino-thioether 는 이 경로의 출발 중간체이며 실제 직전 기질은 "
                 "비스메실레이트다. 따라서 X019 와 1:1 대응이 아니다."),
]

def build(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    ev_dir = os.path.join(out_dir, "evidence"); os.makedirs(ev_dir, exist_ok=True)

    # 화합물 사전 검증 + 식별자 계산
    compounds = {}
    for key, (name, smi) in CPD.items():
        c = canon(smi)
        compounds[key] = dict(key=key, name=name, input_smiles=smi,
                              canonical_smiles=c, inchikey=inchikey(c))

    by_src = {s["evidence_id"]: s for s in SOURCES}
    exs = []
    for e in EXAMPLES:
        if e["source"] not in by_src:
            raise ValueError("알 수 없는 출처: %s" % e["source"])
        r = dict(e)
        r["reactant_names"] = [compounds[k]["name"] for k in e["reactants"]]
        r["reactant_smiles"] = [compounds[k]["canonical_smiles"] for k in e["reactants"]]
        r["product_name"] = compounds[e["product"]]["name"]
        r["product_smiles"] = compounds[e["product"]]["canonical_smiles"]
        r["product_inchikey"] = compounds[e["product"]]["inchikey"]
        r["source_url"] = by_src[e["source"]]["source_url"]
        r["doi_or_patent_number"] = by_src[e["source"]]["doi_or_patent_number"]
        r["patent_family_identifier"] = by_src[e["source"]]["patent_family_identifier"]
        r["retrieval_date"] = RETRIEVAL_DATE
        exs.append(r)

    families = sorted({s["patent_family_identifier"] for s in SOURCES
                       if s.get("patent_family_identifier")})
    doc = dict(
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        retrieval_date=RETRIEVAL_DATE,
        phase="Phase 5 - 문헌 및 특허 검증",
        how_to_read=dict(
            evidence_grade={
                "verbatim": "원문 페이지 텍스트에서 그대로 확인한 값. 검증된 근거로 채택 가능.",
                "verbatim_but_not_an_example": "원문 그대로지만 개별 실험 예시가 아니라 명세서의 "
                    "일반적 서술. 실시예 수율과 구분한다 (§9).",
                "summary_only": "페이지 전체를 읽지 못해 요약본을 경유한 값. 미확인이므로 "
                    "검증된 실험 근거로 채택하지 않는다 (§6, §22.2).",
            },
            yield_warning="reported_yield 는 원문이 보고한 값이며, isolated_form 과 yield_basis 가 "
                "다르면 서로 직접 비교할 수 없다. HBr 염 기준 84% 와 유리 염기 기준 84% 는 다른 값이다.",
            purity_warning="HPLC 순도, 전환율, 선택성은 수율이 아니다. reported_yield 에 넣지 않았다 (§12).",
        ),
        source_count=len(SOURCES),
        patent_family_count=len(families),
        patent_families=families,
        full_text_confirmed_count=sum(1 for s in SOURCES
                                      if s["full_text_access_status"].startswith("전문 확인")),
        access_failed=[dict(evidence_id=s["evidence_id"],
                            identifier=s["doi_or_patent_number"],
                            status=s["full_text_access_status"])
                       for s in SOURCES if "미확보" in s["full_text_access_status"]],
        compounds=compounds,
        sources=SOURCES,
        examples=exs,
    )
    p = os.path.join(ev_dir, "literature_evidence.json")
    json.dump(doc, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    cols = ["evidence_id","source_type","doi_or_patent_number","title","authors_or_applicant",
            "publication_year","publication_date","priority_date","source_url",
            "patent_family_identifier","full_text_access_status","role","notes"]
    with open(os.path.join(ev_dir, "literature_registry.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for s in SOURCES:
            w.writerow({c: s.get(c) for c in cols})

    print("출처 %d건, 특허 패밀리 %d개, 전문 확인 %d건, 접근 실패 %d건"
          % (len(SOURCES), len(families), doc["full_text_confirmed_count"],
             len(doc["access_failed"])))
    print("실험 예시 %d건 (verbatim %d / 명세서서술 %d / 요약본경유 %d)"
          % (len(exs),
             sum(1 for e in exs if e["evidence_grade"] == "verbatim"),
             sum(1 for e in exs if e["evidence_grade"] == "verbatim_but_not_an_example"),
             sum(1 for e in exs if e["evidence_grade"] == "summary_only")))
    return doc

# 이 파일에 담긴 문헌·특허 등록부는 보티옥세틴을 조사해 사람이 정리한
# 자료다. 다른 물질에는 해당하지 않는다. 대상이 다른데도 그대로 쓰면
# 앞 물질의 문헌이 새 물질의 근거로 둔갑한다. 실제로 아세트아미노펜
# 폴더에 보티옥세틴 특허 등록부가 통째로 쓰인 일이 있었다.
REGISTRY_SUBJECT = {
    "name": "vortioxetine",
    "canonical_smiles": "Cc1ccc(Sc2ccccc2N2CCNCC2)c(C)c1",
    "inchikey": "YQNWZWMKLDQSAC-UHFFFAOYSA-N",
}


def subject_matches(target):
    """이 등록부가 주어진 물질의 것인지 본다."""
    if not target:
        return None            # 모르면 판단하지 않는다
    tgt = str(target).strip()
    if tgt.lower() == REGISTRY_SUBJECT["name"]:
        return True
    if tgt in (REGISTRY_SUBJECT["canonical_smiles"],
               REGISTRY_SUBJECT["inchikey"]):
        return True
    try:
        from rdkit import Chem, RDLogger
        RDLogger.DisableLog("rdApp.*")
        a = Chem.MolFromSmiles(tgt)
        b = Chem.MolFromSmiles(REGISTRY_SUBJECT["canonical_smiles"])
        if a is not None and b is not None:
            return Chem.MolToSmiles(a) == Chem.MolToSmiles(b)
    except ImportError:
        pass
    return False


def write_not_applicable(out_dir, target):
    """등록부가 이 물질의 것이 아님을 적는다. 자료는 쓰지 않는다."""
    d = os.path.join(out_dir, "evidence")
    os.makedirs(d, exist_ok=True)
    doc = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "phase": "Phase 5 - 문헌 및 특허 검증",
        "status": "not_applicable",
        "target": target,
        "registry_subject": REGISTRY_SUBJECT,
        "reason": ("이 저장소의 문헌·특허 등록부는 %s 를 조사해 정리한 "
                   "자료다. 지금 대상 물질은 다르므로 쓰지 않았다. 다른 "
                   "물질의 문헌을 이 물질의 근거로 삼지 않는다."
                   % REGISTRY_SUBJECT["name"]),
        "what_to_do": ("이 물질의 문헌 검증이 필요하면 사람이 직접 조사해 "
                       "등록부를 따로 만든다. 값을 지어내지 않는다."),
        "source_count": 0,
        "patent_family_count": 0,
        "compounds": [],
    }
    path = os.path.join(d, "literature_evidence.json")
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("문헌 등록부는 %s 의 자료다. 대상이 달라 쓰지 않았다."
          % REGISTRY_SUBJECT["name"])
    print("  기록: %s" % path)
    return doc


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir",
                    default="results/vortioxetine_full/literature_validation")
    ap.add_argument("--target", default=None,
                    help="대상 물질의 SMILES, InChIKey 또는 이름. 등록부의 "
                         "대상과 다르면 자료를 쓰지 않는다")
    a = ap.parse_args()
    ok = subject_matches(a.target)
    if ok is False:
        write_not_applicable(a.out_dir, a.target)
        raise SystemExit(0)
    if ok is None:
        print("경고: --target 이 없어 대상을 확인하지 못했다. 등록부는 %s "
              "의 자료다." % REGISTRY_SUBJECT["name"])
    build(a.out_dir)
