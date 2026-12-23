"""Download priority (AQ-17), duplicates (AQ-8) and reference selection (AC-12, RS-1 to RS-10)."""
import dedupe
import rank_downloads
import select_references


def rec(i, **kw):
    base = {"record_id": f"r{i:03d}", "relevance": "high", "quartile": "Q2", "year": "2020",
            "citations": "10", "document_type": "journal_article", "question_tags": "Q1", "decision": "included"}
    base.update(kw)
    return base


def test_rank_limit_and_reserves():
    recs = [rec(i) for i in range(150)]
    recs += [rec(200 + i, document_type="technical_report", relevance="medium", quartile="",
                 source="institutions") for i in range(40)]
    recs += [rec(300 + i, document_type="review_article", relevance="medium") for i in range(20)]
    chosen = rank_downloads.select(recs, 100, "b", ["Q1"], 2026)
    assert len(chosen) == 100
    assert sum(r["document_type"] == "technical_report" for r in chosen) >= 20   # 20% grey reserve
    assert sum(r["document_type"] == "review_article" for r in chosen) >= 10     # 10% review reserve
    chosen_a = rank_downloads.select(recs, 100, "a", ["Q1"], 2026)
    assert sum(r["document_type"] == "technical_report" for r in chosen_a) < 20


def test_rank_balances_journals_conferences_and_preprints():
    """The quartile alone left out every conference paper and preprint, among them the most cited."""
    recs = [rec(i, quartile="Q1") for i in range(150)]
    recs += [rec(200 + i, document_type="conference_paper", quartile="", citations=str(i)) for i in range(60)]
    recs += [rec(300 + i, document_type="preprint", quartile="") for i in range(12)]
    recs += [rec(400 + i, document_type="other", quartile="", source="openalex") for i in range(9)]
    chosen = rank_downloads.select(recs, 100, "b", ["Q1"], 2026)
    n = lambda t: sum(r["document_type"] == t for r in chosen)
    assert len(chosen) == 100 and n("preprint") == 12 and n("conference_paper") == 44
    assert "r259" in {r["record_id"] for r in chosen}  # the most cited conference paper
    assert n("other") == 0                              # grey records of no confirmed institution (AC-17)
    recs += [rec(500 + i, document_type="preprint", quartile="") for i in range(60)]
    chosen = rank_downloads.select(recs, 100, "b", ["Q1"], 2026)
    assert sorted(n(t) for t in rank_downloads.BALANCED_TYPES) == [33, 33, 34]


def test_rank_safety_net_per_question():
    recs = [rec(i) for i in range(120)]
    recs += [rec(500 + i, relevance="medium", quartile="Q4", question_tags="Q2") for i in range(5)]
    chosen = rank_downloads.select(recs, 100, "a", ["Q1", "Q2"], 2026)
    assert len(chosen) == 100
    assert sum("Q2" in r["question_tags"] for r in chosen) >= 3


def test_rank_quartile_order():
    recs = [rec(1, quartile="Q3"), rec(2, quartile="Q1"), rec(3, quartile="unranked"), rec(4, quartile="Q2")]
    chosen = rank_downloads.select(recs, 2, "a", ["Q1"], 2026)
    assert {r["record_id"] for r in chosen} == {"r002", "r004"}


def test_dedupe_merges_a_record_without_doi_across_years():
    t = "Evolving heuristics with large language models"
    rows = [{"record_id": "A", "source": "scispace", "title": t, "year": "2024", "document_type": "journal_article"},
            {"record_id": "B", "source": "scopus", "title": t, "year": "2025", "doi": "10.1/b", "document_type": "journal_article"},
            {"record_id": "C", "source": "openalex", "title": t, "year": "2025", "doi": "10.1/c", "document_type": "journal_article"}]
    assert dedupe.dedupe(rows) == 1 and rows[0]["exclusion_reason"] == "duplicate of B"  # C has its own DOI: kept


def test_dedupe_doi_and_title():
    rows = [rec(1, doi="10.1/X", source="scopus", title="A"), rec(2, doi="10.1/x", source="google_scholar", title="A"),
            rec(3, title="Same Title!", year="2020"), rec(4, title="same title", year="2020"),
            rec(5, title="same title", year="2021")]
    assert dedupe.dedupe(rows) == 2
    assert rows[1]["exclusion_reason"] == "duplicate of r001"
    assert rows[4]["decision"] == "included"


def cand(i, cat="journal_article", q="Q2", entries=1):
    return {"doc_id": f"d{i:03d}", "file_name": f"d{i:03d}.pdf", "category": cat, "quartile": q,
            "year": 2020, "entries": entries}


def test_references_cap_mix_and_protected():
    cands = [cand(i, q="Q1" if i < 60 else "Q3") for i in range(130)]
    cands += [cand(200 + i, cat="grey_literature", q="") for i in range(8)]
    cands += [cand(300 + i, cat="book_chapter", q="") for i in range(3)]
    protected = {"d129.pdf"}  # a Q3 paper that is the sole support of a statement
    chosen, err = select_references.select(cands, protected, 100)
    ids = {c["doc_id"] for c in chosen}
    assert err is None and len(chosen) <= 100
    assert "d129" in ids                                                     # RS-4
    assert sum(c["category"] == "grey_literature" for c in chosen) >= 5      # RS-5
    assert sum(c["category"] == "book_chapter" for c in chosen) == 3         # all, fewer than 5
    assert all(f"d{i:03d}" in ids for i in range(60))                         # Q1 before Q3 (RS-6)


def test_references_below_cap_are_all_kept_not_forced():
    cands = [cand(i) for i in range(40)]
    chosen, err = select_references.select(cands, set(), 100)
    assert len(chosen) == 40 and err is None   # 100 is a maximum, not a target (RS-10)


def test_references_protected_over_limit_stops():
    cands = [cand(i) for i in range(120)]
    chosen, err = select_references.select(cands, {c["file_name"] for c in cands}, 100)
    assert err and "RS-4" in err


def test_sjr_lookup_by_issn_then_title(tmp_path):
    import sjr_lookup
    from common import CSV_COLUMNS, read_csv, run_paths, write_csv
    run = tmp_path / "run"
    p = run_paths(run)
    (p["run"] / "logs").mkdir(parents=True)
    p["sjr"].write_text('Rank;Sourceid;Title;Type;Issn;SJR;SJR Best Quartile\n'
                        '1;19167;Journal of Cleaner Production;journal;"09596526, 18791786";2,0;Q1\n'
                        '2;5;Sustainability (Switzerland);journal;"20711050";0,6;Q2\n', encoding="utf-8")
    rows = [{"record_id": "A", "venue": "J Clean Prod", "issn": "0959-6526", "document_type": "journal_article"},
            {"record_id": "B", "venue": "Sustainability (Switzerland)", "document_type": "review_article"},
            {"record_id": "C", "venue": "Unknown Journal", "document_type": "journal_article"},
            {"record_id": "D", "venue": "Some Conference", "document_type": "conference_paper"}]
    write_csv(p["screening"], rows, CSV_COLUMNS["screening"])
    out = sjr_lookup.assign(run, year="2025")
    q = {r["record_id"]: r["quartile"] for r in read_csv(p["screening"])}
    assert q == {"A": "Q1", "B": "Q2", "C": "unranked", "D": ""}
    assert out["not_matched"] == ["Unknown Journal"]


def test_sjr_lookup_uses_the_repository_table(tmp_path):
    import sjr_lookup
    from common import CSV_COLUMNS, read_csv, run_paths, write_csv
    run = tmp_path / "run"
    p = run_paths(run)
    write_csv(p["screening"], [
        {"record_id": "A", "venue": "x", "issn": "0959-6526", "document_type": "journal_article"},
        {"record_id": "B", "venue": "CA-A Cancer Journal for Clinicians", "document_type": "journal_article"}],
        CSV_COLUMNS["screening"])
    out = sjr_lookup.assign(run)
    assert out["table"].startswith("scimagojr_") and out["sjr_year"] >= "2025"
    assert [r["quartile"] for r in read_csv(p["screening"])] == ["Q1", "Q1"]


def test_plan_budget_windows():
    import plan_budget
    e = plan_budget.estimate(80, 1250, 1_500_000, 4)
    assert e["expected_entries"] == 1000 and e["windows_needed"] >= 3 and not e["fits_in_one_window"]
    small = plan_budget.estimate(10, 150, 1_500_000, 4)
    assert small["fits_in_one_window"]


def test_entry_ids_over_999_count():
    from common import ENTRY_ID_RE
    assert ENTRY_ID_RE.findall("[Q1-004, Q1-1129]") == ["Q1-004", "Q1-1129"]
    entries = {"Q1-1129": {"file_name": "a.pdf"}, "Q1-1130": {"file_name": "b.pdf"}}
    assert select_references.statements("One [Q1-1129]. Two [Q1-1130, Q1-1129].", entries) == [{"a.pdf"}, {"a.pdf", "b.pdf"}]
