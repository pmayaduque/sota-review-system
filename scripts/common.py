"""Shared definitions for the state-of-the-art review system.

Mirrors docs/data_formats.md. Every script imports from here so the rules
(paths, statuses, transitions, quote normalisation) live in one place.
"""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------- paths
RUN_SUBDIRS = ["documents", "logs", "evidence", "answers", "paper", "deliverables"]


def run_paths(run: str | Path) -> dict[str, Path]:
    r = Path(run)
    return {
        "run": r,
        "config": r / "run_config.json",
        "state": r / "state.json",
        "documents": r / "documents",
        "search_log": r / "logs" / "search_log.csv",
        "screening": r / "logs" / "screening.csv",
        "bibliography": r / "logs" / "bibliography.csv",
        "institutions": r / "logs" / "institutions.csv",
        "download_log": r / "logs" / "download_log.csv",
        "manual_list": r / "logs" / "manual_download_list.md",
        "manual_csv": r / "logs" / "manual_download_list.csv",
        "reading_log": r / "logs" / "reading_log.csv",
        "acquisition_summary": r / "logs" / "acquisition_summary.json",
        "ocr_log": r / "logs" / "ocr_applied.csv",
        "sjr": r / "logs" / "sjr.csv",
        "entries": r / "evidence" / "entries.jsonl",
        "verdicts": r / "evidence" / "verdicts.jsonl",
        "corrections": r / "evidence" / "corrections.jsonl",
        "answers": r / "answers" / "answers.md",
        "paper": r / "paper" / "paper.md",
        "references": r / "paper" / "references.json",
        "reference_selection": r / "paper" / "reference_selection.json",
        "deliverables": r / "deliverables",
        "report": r / "run_report.md",
    }


CSV_COLUMNS = {
    "search_log": ["search_id", "run_type", "source", "search_string", "filters", "run_at", "hits"],
    "screening": ["record_id", "source", "title", "authors", "year", "venue", "doi", "url",
                  "document_type", "quartile", "citations", "open_access", "decision",
                  "exclusion_reason", "relevance", "question_tags", "rank", "download_status",
                  "download_route", "download_note", "file_name", "issn", "volume", "issue", "pages",
                  "oa_listed", "oa_links", "oa_checked"],
    "download_log": ["time", "record_id", "action", "route", "file_name", "doi", "detail"],
    "bibliography": ["doc_id", "file_name", "authors", "title", "year", "venue", "doi",
                     "document_type", "quartile", "citations", "origin", "open_access",
                     "issn", "volume", "issue", "pages", "url"],
    "institutions": ["institution_id", "name", "type", "country", "website", "publications_page",
                     "relevance_reason", "confirmed", "documents_found"],
    "reading_log": ["file_name", "origin", "total_pages", "reading_mode", "pages_read",
                    "section_selection_reason", "yielded_evidence", "in_references", "problems"],
}

DOCUMENT_TYPES = {"journal_article", "conference_paper", "book_chapter", "review_article", "preprint",
                  "white_paper", "technical_report", "other"}
GREY_TYPES = {"white_paper", "technical_report", "other"}
QUARTILES = ["Q1", "Q2", "Q3", "Q4", "unranked"]
READING_MODES = {"full", "sections", "no_structure_full_scan", "not_readable"}
FULL_READ_THRESHOLD = 35  # RD-2: fewer than 35 pages -> read in full

# ---------------------------------------------------------------- entry statuses (13.2)
TRANSITIONS = {
    "submitted": {"accepted", "rejected"},
    "rejected": {"fixed", "deleted"},
    "fixed": {"accepted", "removed"},
    "accepted": set(),
    "deleted": set(),
    "removed": set(),
}
FINAL_STATUSES = {"accepted", "deleted", "removed"}


def check_transition(old: str, new: str) -> None:
    if new not in TRANSITIONS.get(old, set()):
        raise ValueError(f"status change {old!r} -> {new!r} is not allowed")


# ---------------------------------------------------------------- time
def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


# ---------------------------------------------------------------- io
def read_json(path: Path, default=None):
    if not Path(path).exists():
        return default
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)  # atomic: an interrupted write never leaves half a file (RD-8)


def read_jsonl(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    tmp.replace(path)


def append_jsonl(path: Path, row: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_csv(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})
    tmp.replace(path)


# ---------------------------------------------------------------- quote normalisation (EV-2)
LIGATURES = {
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl",
    "\ufb05": "st", "\ufb06": "st", "\u0132": "IJ", "\u0133": "ij", "\u0152": "OE", "\u0153": "oe",
    "\u00c6": "AE", "\u00e6": "ae",
}
_HYPHENS = "-\u2010\u2011\u00ad"


def normalise(text: str) -> str:
    """Apply ONLY the EV-2 normalisations: ligatures, end-of-line hyphenation,
    line breaks and repeated spaces. Case, accents, punctuation and words are kept."""
    t = unicodedata.normalize("NFC", text)
    for lig, rep in LIGATURES.items():
        t = t.replace(lig, rep)
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub("\u00ad[ \t]*\n[ \t]*", "", t)  # soft hyphen at a line end joins the word: "inte\u00ad\ngration" -> "integration"
    t = t.replace("\u00ad", "")  # any other soft hyphen is invisible
    # end-of-line hyphenation: "econo-\nmy" -> "economy" (only a hyphen directly before a line break)
    t = re.sub(r"(\w)[" + _HYPHENS + r"]\n[ \t]*(\w)", r"\1\2", t)
    t = re.sub(r"\s+", " ", t)  # line breaks, tabs, repeated spaces -> one space
    return t.strip()


# ---------------------------------------------------------------- citations
ENTRY_ID_RE = re.compile(r"\bQ\d+-\d{3,}\b")
PAPER_CITE_RE = re.compile(r"\[@([A-Za-z0-9_.:-]+)(?:\s*;\s*@([A-Za-z0-9_.:-]+))*\]")
PAPER_KEY_RE = re.compile(r"@([A-Za-z0-9_.:-]+)")
