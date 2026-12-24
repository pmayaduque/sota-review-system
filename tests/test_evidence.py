"""Normalisation, quote matching with planted errors (AC-5, AC-6) and entry states (AC-8, CR, EV-8)."""
import json

import pytest

import quote_match
import state
from common import normalise, read_jsonl, run_paths
from conftest import entry

GOOD = "The model reduced total cost by 12 per cent compared with the linear baseline."


def test_normalise_only_allowed_changes():
    assert normalise("econo-\nmy") == "economy"
    assert normalise("ef\ufb01cient  \n design") == "efficient design"
    assert normalise("Cost") != normalise("cost")          # case is kept
    assert normalise("diseño") != normalise("diseno")      # accents are kept
    assert normalise("cost, time") != normalise("cost time")  # punctuation is kept


def run_round1(run):
    state.start_round(run, 1)
    quote_match.main([str(run), "--round", "1"])
    p = run_paths(run)
    return {r["entry_id"]: r for r in read_jsonl(p["run"] / "evidence" / "quote_checks_round1.jsonl")}


def test_planted_errors_are_rejected(run):
    state.add_entry(run, entry("Q1-001", "Q1", "Smith_2021_short.pdf", [2], GOOD))
    state.add_entry(run, entry("Q1-002", "Q1", "Smith_2021_short.pdf", [2], GOOD.replace("12", "21")))  # altered
    state.add_entry(run, entry("Q1-003", "Q1", "Smith_2021_short.pdf", [3], GOOD))                     # wrong page
    state.add_entry(run, entry("Q1-004", "Q1", "Lee_2020_other.pdf", [1], GOOD))                       # wrong document
    state.add_entry(run, entry("Q1-005", "Q1", "Missing_2019.pdf", [1], GOOD))                         # not in corpus
    state.add_entry(run, entry("Q1-006", "Q1", "Smith_2021_short.pdf", [2], "The model reduced ... baseline."))
    res = run_round1(run)
    assert res["Q1-001"]["quote_check"] == "pass"
    for eid in ["Q1-002", "Q1-003", "Q1-004", "Q1-005", "Q1-006"]:
        assert res[eid]["quote_check"] == "fail", eid
    assert "[2]" in res["Q1-003"]["reason"]  # tells the documentary agent where the quote really is
    # the irrelevant-quote error (AC-5) is check 2, judged by the reviewer agent, not by this script


def test_ocr_quote_needs_visual(run):
    state.add_entry(run, entry("Q2-001", "Q2", "Smith_2021_short.pdf", [3],
                               "Predictive maintenance extends the useful life of remanufactured parts.", ocr=True))
    assert run_round1(run)["Q2-001"]["quote_check"] == "needs_visual"


def test_no_entries_after_verification_starts(run):
    state.add_entry(run, entry("Q1-001", "Q1", "Smith_2021_short.pdf", [2], GOOD))
    state.start_round(run, 1)
    with pytest.raises(SystemExit):
        state.add_entry(run, entry("Q1-002", "Q1", "Smith_2021_short.pdf", [2], GOOD))


def test_one_correction_round_and_transitions(run):
    state.add_entry(run, entry("Q1-001", "Q1", "Smith_2021_short.pdf", [3], GOOD))
    state.start_round(run, 1)
    state.set_status(run, "Q1-001", "rejected")
    with pytest.raises(SystemExit):  # a fix may not touch the entry id or invent new fields
        state.set_status(run, "Q1-001", "fixed", {"entry_id": "Q1-009"})
    state.set_status(run, "Q1-001", "fixed", {"file_pages": [2]})
    state.start_round(run, 2)
    with pytest.raises(SystemExit):
        state.start_round(run, 3)
    with pytest.raises(ValueError):
        state.set_status(run, "Q1-001", "rejected")  # fixed -> rejected is not allowed
    state.set_status(run, "Q1-001", "accepted")
    with pytest.raises(ValueError):
        state.set_status(run, "Q1-001", "deleted")   # accepted is final
    assert state.finalise(run) == {"accepted": 1}


def test_round2_checks_only_fixed(run):
    state.add_entry(run, entry("Q1-001", "Q1", "Smith_2021_short.pdf", [2], GOOD))
    state.add_entry(run, entry("Q1-002", "Q1", "Smith_2021_short.pdf", [3], GOOD))
    state.start_round(run, 1)
    state.set_status(run, "Q1-001", "accepted")
    state.set_status(run, "Q1-002", "rejected")
    state.set_status(run, "Q1-002", "fixed", {"file_pages": [2]})
    state.start_round(run, 2)
    quote_match.main([str(run), "--round", "2"])
    p = run_paths(run)
    rows = read_jsonl(p["run"] / "evidence" / "quote_checks_round2.jsonl")
    assert [r["entry_id"] for r in rows] == ["Q1-002"] and rows[0]["quote_check"] == "pass"


def test_init_requires_time_window(tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"topic": "t", "questions": [], "scope": "a", "download_permission": True}))
    with pytest.raises(SystemExit):
        state.init_run(tmp_path / "r", cfg)


def test_a_fix_keeps_the_same_passage():
    old = "It generates heuristics as code and evaluates them on small instances."
    assert state.same_passage(old, "EoH is evolutionary. " + old)          # extended to name the subject
    assert state.same_passage(old, "It generates heuristics as code")      # trimmed
    assert not state.same_passage(old, "The method was tested on eleven problems with three models.")
