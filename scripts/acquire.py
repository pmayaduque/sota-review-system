"""Step 1 acquisition: open-access downloads, intake of the files the researcher downloads
by hand, the manual download list, and closing the acquisition (section 5, AQ-18 to AQ-22).

Usage:
  python acquire.py open-access RUN_DIR --email EMAIL [--pause 3]
  python acquire.py intake RUN_DIR --inbox INBOX_DIR [--email EMAIL]
  python acquire.py manual-list RUN_DIR
  python acquire.py status RUN_DIR [--inbox INBOX_DIR]
  python acquire.py close RUN_DIR

open-access  For every `to_download` record: a legal open-access PDF found through Unpaywall
             or OpenAlex, or, for grey literature, the public file at the record's `url`.
             Requests identify the system honestly; a block or bot check is logged, never
             worked around (AQ-20). Needs internet access (runs in the Colab notebook).
intake       Recognises each PDF in the shared inbox folder (DOI in the file's metadata or
             first pages, publisher file name such as 1-s2.0-<PII>-main.pdf or
             s43615-025-00690-5.pdf, or the title on the first pages), renames it per AQ-11
             and moves it to documents/. Files of other studies stay in the inbox; a second
             copy of a document already in the study goes to INBOX/already_in_study/.
manual-list  Writes logs/manual_download_list.md and .csv: the records still to download,
             by rank, with a UdeA proxy link and a DOI link.
status       Counts by download status, and the inbox files waiting.
close        Marks every record still `to_download` as `not_retrieved` and rebuilds
             logs/bibliography.csv from the downloaded records (AQ-7). Run it at hand-over.

Every command prints JSON. Each command can be repeated safely.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import quote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CSV_COLUMNS, now, read_csv, run_paths, write_csv  # noqa: E402

PROXY_LOGIN = "https://login.udea.lookproxy.com/login?url="
PROXY_HOSTS = {"www.sciencedirect.com", "sciencedirect.com", "link.springer.com", "www.scopus.com"}
USER_AGENT = "sota-review-system/3 (research use; mailto:{email})"
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"'<>]+)", re.I)
PII_RE = re.compile(r"(S\d{7}[\dX]\d{7}[\dX])", re.I)  # S + ISSN + year + item + check

# ---------------------------------------------------------------- names (AQ-11)


def slug(text: str, n: int = 6) -> str:
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return "-".join(re.findall(r"[a-z0-9]+", t.lower())[:n]) or "untitled"


def first_surname(authors: str) -> str:
    first = re.split(r";| and |\|", authors or "")[0].strip()
    if not first:
        return "Anon"
    name = first.split(",")[0] if "," in first else first.split()[-1]
    return "".join(w.capitalize() for w in slug(name, 4).split("-")) or "Anon"


def target_name(row: dict, taken: set[str]) -> str:
    year = (re.search(r"(19|20)\d\d", row.get("year") or "") or [None])[0] or "nd"
    base = f"{first_surname(row.get('authors', ''))}_{year}_{slug(row.get('title', ''))}"
    name, i = f"{base}.pdf", 2
    while name in taken:
        name, i = f"{base}-{i}.pdf", i + 1
    return name


# ---------------------------------------------------------------- identification


def clean_doi(doi: str) -> str:
    d = (doi or "").strip().lower()
    d = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", d)
    return d.rstrip(".,;:)]}")


def norm_words(text: str) -> str:
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"-\s*\n\s*", "", t)  # end-of-line hyphenation
    return " ".join(re.findall(r"[a-z0-9]+", t))


def pdf_facts(path: Path, pages: int = 3) -> dict:
    """DOIs and text of the first pages, plus the PDF's own metadata."""
    import pymupdf

    with pymupdf.open(path) as doc:
        meta = " ".join(str(v) for v in (doc.metadata or {}).values() if v)
        text = "\n".join(doc[i].get_text() for i in range(min(pages, doc.page_count)))
        return {"page_count": doc.page_count, "meta": meta, "text": text, "meta_dict": dict(doc.metadata or {}),
                "meta_dois": [clean_doi(d) for d in DOI_RE.findall(meta)],
                "text_dois": [clean_doi(d) for d in DOI_RE.findall(text)]}


def identify(path: Path, rows: list[dict], facts: dict | None = None) -> tuple[dict | None, str]:
    """Return (screening row, how it was recognised) or (None, reason)."""
    by_doi = {clean_doi(r["doi"]): r for r in rows if r.get("doi")}
    stem = path.stem.lower()
    # 1. publisher file names
    m = PII_RE.search(path.name)
    if m:
        pii = m.group(1).upper()
        for r in rows:
            if pii in (r.get("url") or "").upper() or pii in (r.get("record_id") or "").upper():
                return r, f"file name (PII {pii})"
    for d, r in by_doi.items():
        suffix = d.split("/", 1)[-1]
        if len(suffix) >= 8 and stem in {suffix, suffix.replace("/", "_"), suffix.replace("/", "-")}:
            return r, "file name (DOI)"
    try:
        facts = facts or pdf_facts(path)
    except Exception as e:  # not a readable PDF
        return None, f"not a readable PDF ({e.__class__.__name__})"
    # 2. DOI in the PDF's metadata
    for d in facts["meta_dois"]:
        if d in by_doi:
            return by_doi[d], "DOI in PDF metadata"
    # 3. title on the first pages, confirmed by a DOI if any
    text = norm_words(facts["text"])
    titled = [r for r in rows if r.get("title") and _title_on_page(r["title"], text)]
    doi_hits = [by_doi[d] for d in dict.fromkeys(facts["text_dois"]) if d in by_doi]
    for r in titled:
        if r in doi_hits:
            return r, "title and DOI on first pages"
    if len(titled) > 1:  # a short title (e.g. "Digital product passport") is inside longer ones: keep the longest
        titled.sort(key=lambda r: -len(norm_words(r["title"])))
        if len(norm_words(titled[0]["title"])) > len(norm_words(titled[1]["title"])) + 10:
            titled = titled[:1]
    if len(titled) == 1:
        return titled[0], "title on first pages"
    # 4. DOI on the first pages: the first one printed is the paper's own (cited DOIs come later)
    if doi_hits:
        return doi_hits[0], "DOI on first pages"
    return None, "not in this study's download list"


def _title_on_page(title: str, page_words: str) -> bool:
    t = norm_words(title)
    words = t.split()
    if len(words) < 4:
        return False
    if t in page_words:
        return True
    probe = " ".join(words[:10])
    if probe in page_words:
        return True
    # tolerate small differences (punctuation, a changed word) near the top of the first pages
    present = set(page_words.split())
    if sum(w in present for w in words[:10]) < 0.7 * min(10, len(words)):
        return False
    head, n = page_words[:4000], len(probe)
    best = max((SequenceMatcher(None, probe, head[i:i + n]).ratio()
                for i in range(0, max(1, len(head) - n + 1), 5)), default=0)
    return best >= 0.9


# ---------------------------------------------------------------- shared state


def _load(run: Path) -> tuple[dict, list[dict]]:
    p = run_paths(run)
    rows = read_csv(p["screening"])
    for r in rows:
        for c in CSV_COLUMNS["screening"]:
            r.setdefault(c, "")
    return p, rows


def _save(p: dict, rows: list[dict]) -> None:
    write_csv(p["screening"], rows, CSV_COLUMNS["screening"])


def _log(p: dict, **row) -> None:
    rows = read_csv(p["download_log"])
    if rows and list(rows[0].keys()) != CSV_COLUMNS["download_log"]:  # older log format: keep aside
        p["download_log"].replace(p["download_log"].with_name("download_log_old.csv"))
        rows = []
    rows.append({"time": now(), **row})
    write_csv(p["download_log"], rows, CSV_COLUMNS["download_log"])


def _taken(p: dict) -> set[str]:
    d = p["documents"]
    return {f.name for f in d.iterdir()} if d.exists() else set()


def _mark_downloaded(row: dict, name: str, route: str, note: str) -> None:
    row.update(download_status="downloaded", file_name=name, download_route=route, download_note=note)


# ---------------------------------------------------------------- intake


def _fill_metadata(row: dict, path: Path, email: str | None) -> None:
    """A record known only by its link gets title, authors and year from Crossref (DOI found in
    the file) or, failing that, from the PDF's own metadata, so the file name is meaningful."""
    if row.get("title") and row.get("authors") and row.get("year"):
        return
    try:
        facts = pdf_facts(path)
    except Exception:
        return
    doi = clean_doi(row.get("doi", "")) or next(iter(facts["meta_dois"] + facts["text_dois"]), "")
    found = _crossref(doi, email) if (doi and email) else {}
    if doi and not row.get("doi"):
        row["doi"] = doi
    md = facts["meta_dict"]
    author = md.get("author") or ""
    if author and ";" not in author and author.count(",") >= 1 and " " in author.split(",")[0].strip():
        author = "; ".join(a.strip() for a in author.split(","))  # "Ana García, John Smith"
    year = (re.search(r"(19|20)\d\d", md.get("creationDate") or "") or [""])[0]
    for k, v in {"title": md.get("title", ""), "authors": author, "year": year}.items():
        found.setdefault(k, v)
        if not found[k]:
            found[k] = v
    for k, v in found.items():
        if v and not row.get(k):
            row[k] = v


def intake(run: Path, inbox: Path, email: str | None = None) -> dict:
    p, rows = _load(run)
    p["documents"].mkdir(parents=True, exist_ok=True)
    wanted = [r for r in rows if r.get("decision") == "included"
              and r.get("download_status") in {"to_download", "downloaded"}]
    out = {"moved": [], "already_in_study": [], "left_in_inbox": []}
    for f in sorted(inbox.glob("*")) if inbox.exists() else []:
        if not f.is_file() or f.suffix.lower() != ".pdf":
            continue
        row, how = identify(f, wanted)
        if row is None:
            out["left_in_inbox"].append({"file": f.name, "reason": how})
            continue
        if row["download_status"] == "downloaded":
            dup = inbox / "already_in_study"
            dup.mkdir(exist_ok=True)
            shutil.move(str(f), str(dup / f.name))
            out["already_in_study"].append({"file": f.name, "record_id": row["record_id"]})
            continue
        _fill_metadata(row, f, email)
        name = target_name(row, _taken(p))
        shutil.move(str(f), str(p["documents"] / name))
        note = f"downloaded by the researcher; recognised by {how}; original name {f.name}"
        _mark_downloaded(row, name, "researcher_manual", note)
        _log(p, record_id=row["record_id"], action="intake", route="researcher_manual",
             file_name=name, doi=row.get("doi", ""), detail=note)
        out["moved"].append({"file": f.name, "renamed_to": name, "record_id": row["record_id"], "how": how})
        _save(p, rows)  # save after every file (13.3)
    _save(p, rows)
    return out


# ---------------------------------------------------------------- open access (needs internet)


def _get(url: str, email: str, **kw):
    import requests

    return requests.get(url, headers={"User-Agent": USER_AGENT.format(email=email)}, timeout=60, **kw)


def _crossref(doi: str, email: str) -> dict:
    try:
        m = _get("https://api.crossref.org/works/" + quote(doi), email).json()["message"]
        authors = "; ".join(f"{a.get('family', '')}, {a.get('given', '')}".strip(", ")
                            for a in m.get("author") or [])
        year = ((m.get("issued") or {}).get("date-parts") or [[None]])[0][0]
        return {"title": (m.get("title") or [""])[0], "authors": authors, "year": str(year or ""),
                "venue": (m.get("container-title") or [""])[0]}
    except Exception:
        return {}


def oa_candidates(doi: str, email: str) -> list[str]:
    urls = []
    try:
        j = _get(f"https://api.unpaywall.org/v2/{quote(doi)}", email, params={"email": email}).json()
        for loc in [j.get("best_oa_location")] + (j.get("oa_locations") or []):
            if loc and loc.get("url_for_pdf"):
                urls.append(loc["url_for_pdf"])
    except Exception:
        pass
    try:
        j = _get("https://api.openalex.org/works/doi:" + doi, email, params={"mailto": email}).json()
        for loc in [j.get("best_oa_location")] + (j.get("locations") or []):
            if loc and loc.get("is_oa") and loc.get("pdf_url"):
                urls.append(loc["pdf_url"])
    except Exception:
        pass
    return list(dict.fromkeys(urls))


def open_access(run: Path, email: str, pause: float = 3.0) -> dict:
    p, rows = _load(run)
    p["documents"].mkdir(parents=True, exist_ok=True)
    out = {"downloaded": [], "not_found": [], "blocked": []}
    grey = {"white_paper", "technical_report", "other"}
    for row in [r for r in rows if r.get("download_status") == "to_download"]:
        doi = clean_doi(row.get("doi", ""))
        if doi and not (row.get("title") and row.get("authors")):
            for k, v in _crossref(doi, email).items():
                if v and not row.get(k):
                    row[k] = v
        urls, route = [], "open_access"
        if doi:
            urls = oa_candidates(doi, email)
        elif row.get("document_type") in grey and row.get("url"):
            urls, route = [row["url"]], "public_site"  # AQ-12: public files only
        got, problems = None, []
        for u in urls:
            try:
                r = _get(u, email)
                if r.content[:4] == b"%PDF":
                    got = (r.content, u)
                    break
                problems.append(f"{urlparse(u).netloc}: HTTP {r.status_code}, not a PDF")
            except Exception as e:
                problems.append(f"{urlparse(u).netloc}: {e.__class__.__name__}")
            time.sleep(pause)
        if got:
            name = target_name(row, _taken(p))
            (p["documents"] / name).write_bytes(got[0])
            _mark_downloaded(row, name, route, f"from {got[1]}")
            _log(p, record_id=row["record_id"], action="download", route=route, file_name=name,
                 doi=doi, detail=got[1])
            out["downloaded"].append(name)
            _save(p, rows)
            time.sleep(pause)
        elif problems:
            row["download_note"] = "open-access copy listed but not obtained: " + "; ".join(problems)[:300]
            out["blocked"].append(row["record_id"])
        else:
            row["download_note"] = "no open-access copy found"
            out["not_found"].append(row["record_id"])
    _save(p, rows)
    return out


# ---------------------------------------------------------------- manual list and closing


def links(row: dict) -> tuple[str, str]:
    doi = clean_doi(row.get("doi", ""))
    doi_link = f"https://doi.org/{doi}" if doi else ""
    url = row.get("url") or ""
    host = urlparse(url).netloc.lower()
    if host in PROXY_HOSTS and host != "www.scopus.com":
        return PROXY_LOGIN + url, doi_link or url
    if doi.startswith("10.1016/"):
        return PROXY_LOGIN + "https://www.sciencedirect.com/search?qs=" + quote(doi), doi_link
    if doi.startswith("10.1007/"):
        kind = "chapter" if row.get("document_type") in {"book_chapter", "conference_paper"} else "article"
        return PROXY_LOGIN + f"https://link.springer.com/{kind}/" + doi, doi_link
    if host == "www.scopus.com":  # the Scopus record page links to the full text
        return PROXY_LOGIN + url, doi_link or url
    return "", doi_link or url


def _rank(r: dict) -> float:
    try:
        return float(r.get("rank") or 1e9)
    except ValueError:
        return 1e9


def manual_list(run: Path) -> dict:
    p, rows = _load(run)
    todo = sorted([r for r in rows if r.get("download_status") == "to_download"], key=_rank)
    items = []
    for r in todo:
        proxy, direct = links(r)
        items.append({"rank": r.get("rank", ""), "record_id": r["record_id"], "title": r.get("title", ""),
                      "authors": r.get("authors", ""), "year": r.get("year", ""), "venue": r.get("venue", ""),
                      "doi": r.get("doi", ""), "udea_link": proxy, "doi_link": direct,
                      "note": r.get("download_note", "")})
    write_csv(p["manual_csv"], items, list(items[0].keys()) if items else ["record_id"])
    lines = [f"# Download by hand ({len(items)} documents, updated {now()})", "",
             "Open each link in your own Chrome (signed in to UdeA), download the PDF into the phone "
             "folder SOTA reviews, then send all the files to Drive > SOTA reviews > _inbox and run the "
             "notebook again. You do not need to rename anything.", ""]
    for i, it in enumerate(items, 1):
        who = (it["authors"].split(";")[0] + " et al.") if ";" in it["authors"] else it["authors"]
        cite = ", ".join(x for x in [who, it["year"]] if x)
        head = " ".join(x for x in [it["title"] or it["doi"] or it["record_id"],
                                    f"({cite})" if cite else "", it["venue"]] if x)
        lines.append(f"{i}. {head}")
        if it["udea_link"]:
            lines.append(f"   - UdeA: {it['udea_link']}")
        if it["doi_link"]:
            lines.append(f"   - DOI: {it['doi_link']}")
    p["manual_list"].write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"to_download_by_hand": len(items), "list": str(p["manual_list"]), "items": items}


def status(run: Path, inbox: Path | None = None) -> dict:
    _, rows = _load(run)
    counts: dict[str, int] = {}
    routes: dict[str, int] = {}
    for r in rows:
        if r.get("decision") == "included":
            counts[r.get("download_status") or "unset"] = counts.get(r.get("download_status") or "unset", 0) + 1
            if r.get("download_route"):
                routes[r["download_route"]] = routes.get(r["download_route"], 0) + 1
    out = {"by_status": counts, "downloaded_by_route": routes}
    if inbox is not None:
        out["inbox_pdfs_waiting"] = len(list(inbox.glob("*.pdf"))) if inbox.exists() else 0
    return out


def rebuild_bibliography(p: dict, rows: list[dict]) -> int:
    bib = []
    for r in rows:
        if r.get("download_status") == "downloaded" and r.get("file_name"):
            bib.append({"doc_id": Path(r["file_name"]).stem, "file_name": r["file_name"],
                        "authors": r.get("authors", ""), "title": r.get("title", ""), "year": r.get("year", ""),
                        "venue": r.get("venue", ""), "doi": r.get("doi", ""),
                        "document_type": r.get("document_type", ""), "quartile": r.get("quartile", ""),
                        "citations": r.get("citations", ""), "origin": r.get("source", ""),
                        "open_access": "yes" if r.get("download_route") in {"open_access", "public_site"}
                        else (r.get("open_access") or "no")})
    write_csv(p["bibliography"], bib, CSV_COLUMNS["bibliography"])
    return len(bib)


def close(run: Path) -> dict:
    p, rows = _load(run)
    closed = []
    for r in rows:
        if r.get("download_status") == "to_download":
            r["download_status"] = "not_retrieved"
            r["download_note"] = (r.get("download_note") + "; " if r.get("download_note") else "") + \
                "not downloaded by hand before hand-over (AQ-21)"
            closed.append(r["record_id"])
    _save(p, rows)
    n = rebuild_bibliography(p, rows)
    _log(p, record_id="", action="close", route="", file_name="", doi="",
         detail=f"{len(closed)} records not retrieved; bibliography has {n} documents")
    return {"not_retrieved": closed, "bibliography_rows": n, **status(run)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["open-access", "intake", "manual-list", "status", "close"])
    ap.add_argument("run")
    ap.add_argument("--inbox")
    ap.add_argument("--email")
    ap.add_argument("--pause", type=float, default=3.0)
    a = ap.parse_args(argv)
    run = Path(a.run)
    if a.command == "open-access":
        if not a.email:
            ap.error("--email is required (Unpaywall asks for a contact address)")
        res = open_access(run, a.email, a.pause)
    elif a.command == "intake":
        if not a.inbox:
            ap.error("--inbox is required")
        res = intake(run, Path(a.inbox), a.email)
    elif a.command == "manual-list":
        res = manual_list(run)
    elif a.command == "status":
        res = status(run, Path(a.inbox) if a.inbox else None)
    else:
        res = close(run)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
