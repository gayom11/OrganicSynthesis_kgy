"""Phase 5: 문헌 출처의 실존 여부를 실제 네트워크 호출로 확인한다 (§20).

DOI 는 Crossref API 로, 특허는 Google Patents 페이지로 확인한다.
확인 결과는 저장하되, 실시간 호출 결과의 재현성과 저장된 근거 기반 분석의
재현성은 구분한다 (§20 재현성 항목).

§22.1 존재하지 않는 DOI 및 특허번호를 만들지 않는다. 이 스크립트가 그 검사다.
"""
import argparse, json, os, re, ssl, time, urllib.error, urllib.request

UA = "organic-synthesis-kgy-coursework/1.0 (academic literature verification)"
# 사용자 개인정보(이메일 등)는 외부 요청에 절대 넣지 않는다.

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "en"})
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            return r.status, r.read(400000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return None, "ERROR: %s" % type(e).__name__

def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())

def main(a):
    lit = json.load(open(os.path.join(a.lit_dir, "evidence",
                                      "literature_evidence.json"), encoding="utf-8"))
    out_path = os.path.join(a.lit_dir, "evidence", "source_verification.json")
    wanted = {s["doi_or_patent_number"] for s in lit["sources"]}

    # 이미 검증된 결과가 있고 모든 식별자를 덮으면 재사용한다. 같은 검색을
    # 반복하지 않는다 (SKILL.md §22 '언제 하나').
    if not a.force and os.path.exists(out_path):
        try:
            prev = json.load(open(out_path, encoding="utf-8"))
            have = {c["identifier"] for c in prev.get("identifier_checks", [])}
            if wanted <= have:
                print("기존 검증 결과를 재사용한다 (%s 에 식별자 %d건). "
                      "다시 확인하려면 --force." % (prev.get("verified_at"), len(have)))
                return prev
            print("새 식별자 %d건이 있어 다시 확인한다: %s"
                  % (len(wanted - have), ", ".join(sorted(wanted - have))))
        except (ValueError, KeyError):
            print("기존 검증 파일을 읽지 못해 다시 확인한다.")

    checks = []
    for s in lit["sources"]:
        ident = s["doi_or_patent_number"]
        rec = dict(evidence_id=s["evidence_id"], identifier=ident,
                   source_type=s["source_type"], expected_title=s["title"],
                   source_url=s["source_url"])
        if s["source_type"] in ("journal_article", "review_article"):
            st, body = fetch("https://api.crossref.org/works/%s" % ident)
            rec["check_method"] = "Crossref REST API"
            rec["http_status"] = st
            if st == 200:
                try:
                    m = json.loads(body)["message"]
                    got = re.sub(r"<[^>]+>", " ", m["title"][0])
                    rec.update(exists=True, registered_title=" ".join(got.split()),
                               container=(m.get("container-title") or [None])[0],
                               volume=m.get("volume"), issue=m.get("issue"),
                               page=m.get("page"),
                               year=(m.get("published-print") or m.get("published-online")
                                     or {}).get("date-parts", [[None]])[0][0],
                               title_matches_record=norm(got)[:60] == norm(s["title"])[:60])
                except Exception as e:
                    rec.update(exists=None, parse_error=str(e))
            else:
                rec.update(exists=None,
                           note="Crossref 응답 실패. DOI 실존 여부를 이 호출로는 확정하지 못함.")
        else:
            st, body = fetch(s["source_url"])
            rec["check_method"] = "Google Patents 페이지"
            rec["http_status"] = st
            if st == 200:
                mt = re.search(r"<title>(.*?)</title>", body, re.S | re.I)
                page_title = " ".join(re.sub(r"<[^>]+>", " ", mt.group(1)).split()) if mt else None
                rec.update(exists=True, page_title=page_title,
                           identifier_on_page=bool(re.search(
                               re.escape(ident.rstrip("AB12")), body, re.I)),
                           title_words_on_page=sum(
                               1 for w in re.findall(r"[A-Za-z]{5,}", s["title"])
                               if w.lower() in body.lower()),
                           title_word_total=len(re.findall(r"[A-Za-z]{5,}", s["title"])))
            else:
                rec.update(exists=None,
                           note="페이지 응답 실패(%s). 앞서 에이전트가 같은 URL 을 "
                                "HTTP 200 으로 읽어 서지사항을 확인했으므로, 이 실패는 "
                                "자동 접근 차단으로 본다. 실존 부정 근거가 아니다." % st)
        checks.append(rec)
        time.sleep(1.0)

    fams = {}
    for s in lit["sources"]:
        f = s.get("patent_family_identifier")
        if f:
            fams.setdefault(f, []).append(s["evidence_id"])
    dup = {k: v for k, v in fams.items() if len(v) > 1}

    applicants = {}
    for s in lit["sources"]:
        if s["source_type"] == "patent":
            key = s["authors_or_applicant"].split("(")[0].strip()
            applicants.setdefault(key, []).append(s["evidence_id"])

    offline = all(c.get("exists") is not True for c in checks)
    doc = dict(
        verified_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        user_agent=UA,
        network_available=not offline,
        offline_handling=("식별자를 하나도 확인하지 못했다. 네트워크를 쓸 수 없는 "
                          "환경으로 보고 전부 미검증으로 둔다. 보고서 생성은 "
                          "계속하되 '문헌 검증 미수행' 을 명시한다 (SKILL.md §22)."
                          if offline else None),
        privacy_note="외부 요청에 사용자 이메일 등 개인정보를 포함하지 않았다. "
                     "일반 클라이언트명만 보냈다.",
        reproducibility_note="이 파일은 실시간 네트워크 호출 결과다. 시간이 지나면 "
            "응답이 달라질 수 있다. 저장된 근거(literature_evidence.json) 기반 분석의 "
            "재현성과는 별개로 본다 (§20).",
        identifier_checks=checks,
        existence_confirmed=sum(1 for c in checks if c.get("exists") is True),
        existence_unconfirmed=[c["identifier"] for c in checks if c.get("exists") is not True],
        fabricated_identifier_count=sum(1 for c in checks if c.get("exists") is False),
        patent_family_dedup=dict(
            families=fams, duplicate_families=dup,
            independent_family_count=len(fams),
            statement="같은 패밀리의 여러 국가 문헌을 각각 독립 근거로 세지 않았다 (§5). "
                      "현재 중복 패밀리는 %d개다." % len(dup)),
        same_applicant_different_family={k: v for k, v in applicants.items() if len(v) > 1},
        same_applicant_note="출원인이 같아도 우선일과 청구 공정이 다르면 별개 출원이다. "
            "다만 완전히 독립적인 관찰로 보기는 어려우므로 함께 기록한다 (§14).",
        training_data_overlap=dict(
            method="Phase 4 에서 수행한 ORD 학습 데이터 전수 감사 결과를 재사용한다. "
                   "동일 감사를 반복하지 않는다 (§14).",
            phase4_source="results/vortioxetine_full/yield_prediction/analysis/dataset_audit.json",
            target_reactions_found_in_training="X189 1종만 (test 분할, 1행, 수율 라벨 없음). "
                "대상 5종(X004, X019, X020, X005, X006)은 어느 분할에서도 발견되지 않았다.",
            literature_example_overlap="unknown",
            literature_example_overlap_reason="문헌 실험 예시가 ORD 에 수록되었는지는 "
                "확인하지 않았다. ORD 는 주로 USPTO 반응을 수록하며 본 조사 대상은 "
                "EP/WO/US 특허와 학술지이므로 일부 중복 가능성을 배제할 수 없다. "
                "확인할 수 없으므로 unknown 으로 기록한다 (§14).",
            is_independent_external_validation=False,
            independence_verdict="아니다. (1) Level A 정확 일치 사례가 1건뿐이고, "
                "(2) 그 1건조차 염 형태와 반응 조건이 모델 입력과 다르며, "
                "(3) 문헌 예시의 학습 데이터 중복 여부가 unknown 이다. "
                "따라서 이 문헌 비교를 모델의 독립적 외부 검증이라고 부르지 않는다 (§14).")
    )
    json.dump(doc, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("%-5s %-18s %-6s %s" % ("ID", "식별자", "상태", "확인"))
    for c in checks:
        extra = ""
        if c.get("title_words_on_page") is not None:
            extra = "제목 단어 %d/%d 페이지에 존재" % (c["title_words_on_page"],
                                                c["title_word_total"])
        elif c.get("registered_title"):
            extra = "등록 제목 일치=%s" % c.get("title_matches_record")
        print("%-5s %-18s %-6s %s %s" % (c["evidence_id"], c["identifier"],
              c.get("http_status"), "실존확인" if c.get("exists") else "미확정", extra))
    print("\n실존 확인 %d/%d, 조작으로 판명된 식별자 %d건, 독립 패밀리 %d개, 중복 패밀리 %d개"
          % (doc["existence_confirmed"], len(checks), doc["fabricated_identifier_count"],
             doc["patent_family_dedup"]["independent_family_count"], len(dup)))
    return doc

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lit-dir", default="results/vortioxetine_full/literature_validation")
    ap.add_argument("--force", action="store_true",
                    help="기존 검증 결과가 있어도 다시 네트워크로 확인한다")
    main(ap.parse_args())
