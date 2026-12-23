"""Step 1 acquisition: open-access downloads, intake of the files the researcher downloads
by hand, the manual download list, and closing the acquisition (section 5, AQ-18 to AQ-28).

Usage:
  python acquire.py open-access RUN_DIR --email EMAIL [--pause 3] [--retry-wait 60]
  python acquire.py intake RUN_DIR --inbox INBOX_DIR [--email EMAIL]
  python acquire.py manual-list RUN_DIR
  python acquire.py status RUN_DIR [--inbox INBOX_DIR]
  python acquire.py close RUN_DIR
  python acquire.py prepare-file RUN_DIR FILE      # OCR if the text layer is unusable; split if over 10 MB
  python acquire.py join-parts RUN_DIR             # rebuilds documents split for transfer
  python acquire.py summary RUN_DIR [--inbox INBOX_DIR]

open-access  For every `to_download` record: a legal open-access PDF found by the routes of
             AQ-28 (Unpaywall and OpenAlex, the publisher's page when it declares open access,
             Crossref open licences, a title search in open archives, and the links the search
             agent left in `oa_links`), or, for grey literature, the public file at `url`.
             Each copy is checked against its record before it is filed. Requests identify the
             system honestly; a block or bot check is logged and the same request is made once
             more after at least 60 seconds, never worked around (AQ-20). Needs internet access
             (the Colab fallback; normally downloader/Code.gs does it, see downloads.py).
intake       Recognises each PDF in the shared inbox folder (publisher file name such as
             1-s2.0-<PII>-main.pdf, DOI in the PDF metadata, DOI printed on the first page,
             then the title on the first pages), renames it per AQ-11 and moves it to
             documents/. Every file is reported: recognised, already in the study, or not
             recognised with the reason (AQ-25). Files of other studies stay in the inbox.
manual-list  Writes logs/manual_download_list.md and .csv in two groups (AQ-19): group A,
             subscription documents, with a UdeA proxy link; group B, documents with a free
             copy listed that could not be obtained automatically, with the direct links.
prepare-file Makes a document readable and transferable (RD-7, AQ-26): a missing or garbled
             text layer is replaced by OCR (logged in logs/ocr_applied.csv); a file over
             10 MB is compressed and, if still over, also saved as page-range parts in
             documents/_parts/ (the original stays whole; page numbers never change).
join-parts   Rebuilds, in the coordinator's workspace, any document that arrived as parts.
summary      Writes logs/acquisition_summary.json for the coordinator.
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
PROXY_MENU = "https://login.udea.lookproxy.com/public/menu.htm"  # every database, after one sign-in
PROXY_HOSTS = {"ieeexplore.ieee.org", "www.sciencedirect.com", "sciencedirect.com", "link.springer.com", "www.scopus.com"}
USER_AGENT = "sota-review-system/4 (research use; mailto:{email})"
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
        first = doc[0].get_text() if doc.page_count else ""
        return {"page_count": doc.page_count, "meta": meta, "text": text, "first_page": first,
                "meta_dict": dict(doc.metadata or {}),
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
    # 3. a DOI printed on the first page: the paper's own DOI is printed there; cited DOIs come later
    first_page_dois = [clean_doi(d) for d in DOI_RE.findall(facts.get("first_page", ""))]
    for d in first_page_dois:
        if d in by_doi:
            return by_doi[d], "DOI on first page"
    # 4. title on the first pages, confirmed by a DOI if any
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
    # 5. DOI on the first pages: the first one printed is the paper's own (cited DOIs come later)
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
                "venue": (m.get("container-title") or [""])[0], "issn": "; ".join(m.get("ISSN") or []),
                "volume": m.get("volume", ""), "issue": m.get("issue", ""), "pages": m.get("page", "")}
    except Exception:
        return {}


def oa_candidates(doi: str, email: str, errors: list | None = None) -> list[str]:
    """Route 1. Legal free copies: PDF links first, then landing pages (repositories, publisher OA
    pages, author versions), which are searched for their PDF link (AQ-18)."""
    errors = errors if errors is not None else []
    pdfs, pages = [], []
    j = _json(f"https://api.unpaywall.org/v2/{quote(doi)}", email, errors, params={"email": email})
    for loc in [j.get("best_oa_location")] + (j.get("oa_locations") or []):
        if loc and loc.get("url_for_pdf"):
            pdfs.append(loc["url_for_pdf"])
        if loc and loc.get("url_for_landing_page"):
            pages.append(loc["url_for_landing_page"])
    j = _json("https://api.openalex.org/works/doi:" + doi, email, errors, params={"mailto": email})
    for loc in [j.get("best_oa_location")] + (j.get("locations") or []):
        if loc and loc.get("is_oa") and loc.get("pdf_url"):
            pdfs.append(loc["pdf_url"])
        if loc and loc.get("is_oa") and loc.get("landing_page_url"):
            pages.append(loc["landing_page_url"])
    return list(dict.fromkeys(pdfs + pages))


_PDF_META = re.compile(r"""<meta[^>]+name=["']citation_pdf_url["'][^>]+content=["']([^"']+)["']""", re.I)
_PDF_META_REV = re.compile(r"""<meta[^>]+content=["']([^"']+)["'][^>]+name=["']citation_pdf_url["']""", re.I)
_PDF_LINK = re.compile(r"""href=["']([^"']+?(?:\.pdf|/bitstream/[^"']+|/download/[^"']+))["']""", re.I)


def pdf_link_in_page(html_text: str, base: str) -> list[str]:
    """PDF links a landing page declares: the citation_pdf_url tag (used by repositories,
    journals and DSpace), then links to .pdf or repository bitstreams."""
    from urllib.parse import urljoin

    found = _PDF_META.findall(html_text) + _PDF_META_REV.findall(html_text) + _PDF_LINK.findall(html_text)
    return list(dict.fromkeys(urljoin(base, u.replace("&amp;", "&")) for u in found))[:5]


# Open-access routes of AQ-28. 1 to 4 run here; 5 and 6 are checked by the search agent at step 1.2.
OA_ROUTES = {1: "Unpaywall/OpenAlex", 2: "publisher page", 3: "Crossref licence", 4: "title search",
             5: "SciSpace/Google Scholar", 6: "repositories/authors' pages"}
BLOCK_STATUS = {401, 403, 429, 503}
_BLOCK_TEXT = re.compile(r"just a moment|captcha-delivery|are you a robot|verify you are (a )?human|unusual traffic", re.I)
_OPEN_PAGE = re.compile(r"creativecommons\.org/(licenses|publicdomain)/|citation_fulltext_world_readable|"
                        r"[\"']isAccessibleForFree[\"']\s*:\s*[\"']?true", re.I)


def _json(url: str, email: str, errors: list, **kw) -> dict:
    """JSON of an open index. A failure is recorded in `errors`: it is not the same as "no copy"."""
    try:
        r = _get(url, email, **kw)
        if r.status_code == 404:  # the index does not have the document
            return {}
        if r.status_code != 200:
            raise ValueError(f"HTTP {r.status_code}")
        j = r.json()
        return j if isinstance(j, dict) else {}
    except Exception as e:
        errors.append(f"{urlparse(url).netloc}: {e if isinstance(e, ValueError) else e.__class__.__name__}")
        return {}


def _same_title(a: str, b: str) -> bool:
    a, b = norm_words(a), norm_words(b)
    return bool(a and b) and (a == b or SequenceMatcher(None, a, b).ratio() >= 0.95)


def crossref_candidates(doi: str, email: str, errors: list) -> list[str]:
    """Route 3: full-text links Crossref lists, only under a Creative Commons licence."""
    m = _json("https://api.crossref.org/works/" + quote(doi), email, errors).get("message") or {}
    if not any("creativecommons.org" in (x.get("URL") or "") for x in m.get("license") or []):
        return []
    return [x["URL"] for x in m.get("link") or [] if x.get("URL") and "xml" not in (x.get("content-type") or "")]


def title_candidates(title: str, email: str, errors: list) -> list[str]:
    """Route 4: the same title in Europe PMC (with PubMed Central), Semantic Scholar, Zenodo,
    DOAJ, OSF and arXiv. CORE needs a personal key, so the search agent covers it (route 6)."""
    if len(norm_words(title).split()) < 3:  # too short to tell documents apart
        return []
    phrase, out = '"' + title.replace('"', " ") + '"', []
    j = _json("https://www.ebi.ac.uk/europepmc/webservices/rest/search", email, errors,
              params={"query": "TITLE:" + phrase, "format": "json", "resultType": "core", "pageSize": 5})
    for h in (j.get("resultList") or {}).get("result") or []:
        if _same_title(h.get("title", ""), title):
            out += [x["url"] for x in (h.get("fullTextUrlList") or {}).get("fullTextUrl") or []
                    if x.get("url") and x.get("availabilityCode") in {"OA", "F"}
                    and x.get("documentStyle") in {"pdf", "html"}]
    j = _json("https://api.semanticscholar.org/graph/v1/paper/search/match", email, errors,
              params={"query": title, "fields": "title,openAccessPdf"})
    for h in j.get("data") or []:
        if _same_title(h.get("title", ""), title) and (h.get("openAccessPdf") or {}).get("url"):
            out.append(h["openAccessPdf"]["url"])
    j = _json("https://zenodo.org/api/records", email, errors, params={"q": "title:" + phrase, "size": 5})
    for h in (j.get("hits") or {}).get("hits") or []:
        if _same_title((h.get("metadata") or {}).get("title", ""), title):
            out += [x["links"]["self"] for x in h.get("files") or []
                    if str(x.get("key", "")).lower().endswith(".pdf") and (x.get("links") or {}).get("self")]
    j = _json("https://doaj.org/api/search/articles/" + quote("bibjson.title:" + phrase, safe=""), email, errors)
    for h in j.get("results") or []:
        b = h.get("bibjson") or {}
        if _same_title(b.get("title", ""), title):
            out += [x["url"] for x in b.get("link") or [] if x.get("type") == "fulltext" and x.get("url")]
    j = _json("https://api.osf.io/v2/preprints/", email, errors, params={"filter[title]": title})
    for h in j.get("data") or []:
        if _same_title((h.get("attributes") or {}).get("title", ""), title) and h.get("id"):
            out.append(f"https://osf.io/{h['id']}/download")
    try:
        import xml.etree.ElementTree as ET

        r = _get("https://export.arxiv.org/api/query", email,
                 params={"search_query": "ti:" + phrase, "max_results": 5})
        if r.status_code != 200:
            raise ValueError(f"HTTP {r.status_code}")
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for e in ET.fromstring(r.content).findall("a:entry", ns):
            if _same_title(e.findtext("a:title", "", ns), title):
                out += [x.get("href") for x in e.findall("a:link", ns) if x.get("title") == "pdf" and x.get("href")]
    except Exception as e:
        errors.append(f"export.arxiv.org: {e if isinstance(e, ValueError) else e.__class__.__name__}")
    return list(dict.fromkeys(out))


def author_words(authors: str, n: int = 8) -> list[list[str]]:
    """The words of each author's name without initials, for "Chen J., Li K.", "Chen, Jun; Li, Kai"
    and "Jun Chen, Kai Li" alike."""
    parts = re.split(r";" if ";" in (authors or "") else r",", authors or "")
    names = [[w for w in norm_words(re.sub(r"\b\w\.", " ", a)).split() if len(w) > 1] for a in parts]
    return [w for w in names if w][:n]


def likeness(row: dict, first_page: str) -> tuple[float, float | None]:
    """Share of the title's words and of the authors found on the first page (None: no authors known)."""
    page = set(norm_words(re.sub(r"(?<=[^\W\d_])\d+", " ", first_page)).split())  # "Wang1": affiliation mark
    title = {w for w in norm_words(row.get("title", "")).split() if len(w) > 3}
    people = author_words(row.get("authors", ""))
    return (len(title & page) / max(1, len(title)),
            sum(all(w in page for w in p) for p in people) / len(people) if people else None)


def maybe_version(row: dict, first_page: str) -> bool:
    """Most of the title's words and at least 60% (and two) of the authors: it may be a version of
    the work under another title. Not proof: one group's papers on one topic look like this too, so
    it is accepted only with a second sign, or after a look (AQ-28)."""
    title, people = likeness(row, first_page)
    n = len(author_words(row.get("authors", "")))
    return n >= 2 and title >= 0.6 and people >= max(0.6, 2 / n)


def copy_matches(content: bytes, row: dict, by_doi: bool) -> bool:
    """AQ-28: a free copy is filed only if its first pages show the record's title or DOI, or if an index
    lists it for the DOI and it looks like a version under another title (`maybe_version`). A scan
    or garbled text layer cannot be checked: accepted only when an index listed it for the DOI."""
    import pymupdf
    from pdf_tools import text_layer_ok

    try:
        with pymupdf.open(stream=content, filetype="pdf") as doc:
            text = "\n".join(doc[i].get_text() for i in range(min(3, doc.page_count)))
            first = doc[0].get_text()
            readable = text_layer_ok(doc)
    except Exception:
        return False
    doi, title = clean_doi(row.get("doi", "")), norm_words(row.get("title", ""))
    if doi and doi in [clean_doi(d) for d in DOI_RE.findall(text)]:
        return True
    if title and (title in norm_words(text) or _title_on_page(title, norm_words(text))):
        return True
    return by_doi and (not readable or not title or maybe_version(row, first))


class _Sites:
    """Which sites refused a request, and which are not used again in this run (AQ-20)."""

    def __init__(self, wait: float):
        self.wait, self.first, self.stopped = wait, {}, set()

    @staticmethod
    def key(url: str) -> str:
        u = urlparse(url)
        host = u.netloc.lower()
        # a DOI link leads to its publisher: the DOI prefix stands for the publisher
        return f"{host}/{u.path.strip('/').split('/')[0]}" if host.endswith("doi.org") else host

    def blocked(self, url: str) -> None:
        k, t = self.key(url), time.monotonic()
        if k in self.first and t - self.first[k] >= self.wait:
            self.stopped.add(k)  # a second attempt, after the pause, was blocked too
        self.first.setdefault(k, t)

    def worked(self, url: str) -> None:
        self.first.pop(self.key(url), None)


def _fetch(url: str, email: str, sites: _Sites) -> tuple[str, object, str]:
    """(kind, response, message); kind is pdf, page, other, error, block or stopped."""
    host = urlparse(url).netloc
    if sites.key(url) in sites.stopped:
        return "stopped", None, f"{host}: not tried, site stopped after a second block"
    try:
        r = _get(url, email)
    except Exception as e:
        return "error", None, f"{host}: {e.__class__.__name__}"
    if r.content[:4] == b"%PDF":
        sites.worked(url)
        return "pdf", r, "PDF"
    ctype = (getattr(r, "headers", None) or {}).get("content-type", "")
    if r.status_code in BLOCK_STATUS or _BLOCK_TEXT.search(r.content[:3000].decode("utf-8", "ignore")):
        sites.blocked(url)
        return "block", r, f"{host}: HTTP {r.status_code}, block or bot check"
    sites.worked(url)
    kind = "page" if "html" in ctype and r.status_code == 200 else "other"
    return kind, r, f"{host}: HTTP {r.status_code}, not a PDF"


def _attempt(p: dict, row: dict, urls: list[str], route: int, email: str, pause: float, sites: _Sites,
             n: int, tried: set, problems: list, limit: int = 8):
    """Try the links of one route, following the PDF links their pages declare. Every attempt is
    logged. Returns (PDF content and address, or None; the links that were blocked)."""
    queue, blocked, count = list(urls), [], 0
    grey_file = route == 0
    while queue and count < limit:
        u = queue.pop(0)
        if u in tried:
            continue
        tried.add(u)
        count += 1
        kind, r, msg = _fetch(u, email, sites)
        if kind == "pdf" and not grey_file and not copy_matches(r.content, row, by_doi=route in {1, 2, 3}):
            kind, msg = "mismatch", f"{urlparse(u).netloc}: the PDF does not show this record's title or DOI"
        _log(p, record_id=row["record_id"], action="attempt", route=OA_ROUTES.get(route, "public file"),
             file_name="", doi=clean_doi(row.get("doi", "")), detail=f"attempt {n}: {u}: {msg}")
        if kind == "pdf":
            return (r.content, u), blocked
        if kind == "page" and (route != 2 or _OPEN_PAGE.search(r.text)):  # route 2: only declared open access
            queue[:0] = [x for x in pdf_link_in_page(r.text, getattr(r, "url", u)) if x not in tried]
        if kind == "block":
            blocked.append(u)
        problems.append(msg)
        time.sleep(pause)
    return None, blocked


def _split_links(text: str) -> list[str]:
    return [u for u in re.split(r"[;\s]+", text or "") if u.startswith("http")]


def open_access(run: Path, email: str, pause: float = 3.0, retry_wait: float = 60.0) -> dict:
    p, rows = _load(run)
    p["documents"].mkdir(parents=True, exist_ok=True)
    out = {"downloaded": [], "not_found": [], "blocked": []}
    grey = {"white_paper", "technical_report", "other"}
    sites, pending = _Sites(retry_wait), []

    def file_copy(row: dict, got: tuple, route: str) -> None:
        name = target_name(row, _taken(p))
        (p["documents"] / name).write_bytes(got[0])
        _mark_downloaded(row, name, route, f"from {got[1]}")
        _log(p, record_id=row["record_id"], action="download", route=route, file_name=name,
             doi=clean_doi(row.get("doi", "")), detail=got[1])
        out["downloaded"].append(name)
        _save(p, rows)
        time.sleep(pause)

    def give_up(row: dict, problems: list, listed: bool, routes: list, errors: list) -> None:
        note = "open-access copy listed but not obtained" if listed else "no open-access copy found"
        if problems:
            note += ": " + "; ".join(dict.fromkeys(problems))[:300]
        if routes:
            note += "; routes tried: " + ", ".join(f"{r} {OA_ROUTES[r]}" for r in sorted(routes))
            missing = [f"{r} {OA_ROUTES[r]}" for r in OA_ROUTES if r not in routes]
            if missing:
                note += "; NOT tried: " + ", ".join(missing)
        if errors:
            note += "; index not answering: " + "; ".join(errors)[:200]
        row["download_note"] = note
        row["oa_listed"] = "yes" if listed else "no"
        out["blocked" if listed else "not_found"].append(row["record_id"])
        _save(p, rows)

    for row in [r for r in rows if r.get("download_status") == "to_download"]:
        doi = clean_doi(row.get("doi", ""))
        if doi and not (row.get("title") and row.get("authors") and row.get("volume")):
            for k, v in _crossref(doi, email).items():
                if v and not row.get(k):
                    row[k] = v
        got, problems, errors, routes, tried, retry, listed = None, [], [], [], set(), [], False
        if not doi and row.get("document_type") in grey and row.get("url"):  # AQ-12: public files only
            got, blocked = _attempt(p, row, [row["url"]], 0, email, pause, sites, 1, tried, problems)
            retry, listed, name = [(0, u) for u in blocked], True, "public_site"
        else:
            name = "open_access"
            url = row.get("url") or ""
            host = urlparse(url).netloc.lower()
            page = url if host and host != "www.scopus.com" else (f"https://doi.org/{doi}" if doi else "")
            finders = {1: lambda: oa_candidates(doi, email, errors) if doi else [],
                       5: lambda: _split_links(row.get("oa_links", "")),
                       2: lambda: [page] if page else [],
                       3: lambda: crossref_candidates(doi, email, errors) if doi else [],
                       4: lambda: title_candidates(row.get("title", ""), email, errors)}
            for route, find in finders.items():
                links = find()
                if route != 5:
                    routes.append(route)
                if not links:
                    continue
                listed = listed or route != 2  # the publisher's page alone does not mean a free copy exists
                got, blocked = _attempt(p, row, links, route, email, pause, sites, 1, tried, problems)
                retry += [(route, u) for u in blocked]
                if got:
                    break
            routes += [int(x) for x in re.findall(r"[56]", row.get("oa_checked", ""))]
        if got:
            file_copy(row, got, name)
        elif retry:
            pending.append((row, retry, problems, listed, routes, errors, name, time.monotonic()))
        else:
            give_up(row, problems, listed, routes, errors)
    # Second attempt of every blocked request, after the pause (AQ-20)
    for row, retry, problems, listed, routes, errors, name, at in pending:
        time.sleep(max(0.0, retry_wait - (time.monotonic() - at)))
        got, tried = None, set()
        for route, u in retry:
            got, _ = _attempt(p, row, [u], route, email, pause, sites, 2, tried, problems)
            if got:
                break
        if got:
            file_copy(row, got, name)
        else:
            give_up(row, problems + ["second attempt made or site stopped (AQ-20)"], listed, routes, errors)
    _save(p, rows)
    return out


# ---------------------------------------------------------------- manual list and closing


MDPI_SLUGS = {"a": "algorithms", "app": "applsci", "bs": "behavsci", "e": "entropy", "en": "energies",
              "fi": "futureinternet", "info": "information", "math": "mathematics", "rs": "remotesensing",
              "s": "sensors", "su": "sustainability", "sym": "symmetry", "w": "water", "pr": "processes"}


def mdpi_file(doi: str) -> str:
    """The publisher's own file address of an MDPI article (all are open access). www.mdpi.com refuses
    programs, but it sends its PDF links to this file server, which answers them (AQ-28)."""
    m = re.fullmatch(r"10\.3390/([a-z]+?)(\d{1,2})(\d{2})(\d{4})", clean_doi(doi))
    if not m:
        return ""
    slug = MDPI_SLUGS.get(m[1], m[1])
    name = f"{slug}-{int(m[2]):02d}-{int(m[4]):05d}"
    return f"https://mdpi-res.com/d_attachment/{slug}/{name}/article_deploy/{name}.pdf"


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
    if doi.startswith("10.1109/"):
        return PROXY_LOGIN + "https://ieeexplore.ieee.org/search/searchresult.jsp?queryText=" + quote(doi), doi_link
    if host == "www.scopus.com":  # the Scopus record page links to the full text
        return PROXY_LOGIN + url, doi_link or url
    return "", doi_link or url


def _rank(r: dict) -> float:
    try:
        return float(r.get("rank") or 1e9)
    except ValueError:
        return 1e9


def manual_list(run: Path) -> dict:
    """Two groups (AQ-19): A, subscription documents (UdeA link); B, a free copy is listed but it
    could not be obtained automatically (open the direct link, no proxy needed). Every
    document still missing is listed, in rank order."""
    p, rows = _load(run)
    todo = sorted([r for r in rows if r.get("download_status") == "to_download"], key=_rank)
    items = []
    for r in todo:
        proxy, direct = links(r)
        group = "B" if r.get("oa_listed") == "yes" else "A"
        items.append({"group": group, "rank": r.get("rank", ""), "record_id": r["record_id"],
                      "title": r.get("title", ""), "authors": r.get("authors", ""), "year": r.get("year", ""),
                      "venue": r.get("venue", ""), "doi": r.get("doi", ""), "udea_link": proxy,
                      "doi_link": direct, "note": r.get("download_note", "")})
    items.sort(key=lambda it: it["group"])
    write_csv(p["manual_csv"], items, list(items[0].keys()) if items else ["record_id"])
    lines = [f"# Download by hand ({len(items)} documents, updated {now()})", "",
             "Download each PDF on your phone or computer and send the files to Drive > SOTA reviews > "
             "_inbox, then write \"ready\" in the chat. You do not need to rename anything.", ""]
    heads = {"A": "## A. Subscription: open the UdeA link (signed in to the library)",
             "B": "## B. Free copy listed but not obtained automatically: open the DOI or repository link"}
    for g in ("A", "B"):
        group = [it for it in items if it["group"] == g]
        if not group:
            continue
        lines += [heads[g] + f" ({len(group)})", ""]
        for i, it in enumerate(group, 1):
            who = (it["authors"].split(";")[0] + " et al.") if ";" in it["authors"] else it["authors"]
            cite = ", ".join(x for x in [who, it["year"]] if x)
            head = " ".join(x for x in [it["title"] or it["doi"] or it["record_id"],
                                        f"({cite})" if cite else "", it["venue"]] if x)
            lines.append(f"{i}. {head}")
            if it["udea_link"] and g == "A":
                lines.append(f"   - UdeA: {it['udea_link']}")
            if it["doi_link"]:
                lines.append(f"   - DOI: {it['doi_link']}")
            if g == "B" and it["note"]:
                lines.append(f"   - Tried: {it['note'][:200]}")
        lines.append("")
    p["manual_list"].write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"to_download_by_hand": len(items), "group_A_subscription": sum(i["group"] == "A" for i in items),
            "group_B_free_not_obtained": sum(i["group"] == "B" for i in items),
            "list": str(p["manual_list"]), "items": items}


# ---------------------------------------------------------------- readable and transferable files (RD-7, AQ-26)
TRANSFER_LIMIT_MB = 9.5  # the storage connector downloads files up to 10 MB


def _mb(path: Path) -> float:
    return path.stat().st_size / 1_048_576


def prepare_file(run: Path, name: str) -> dict:
    """OCR a missing or garbled text layer; compress a large file and, if still too large,
    also save page-range parts in documents/_parts/. The original file keeps every page."""
    import pymupdf
    from pdf_tools import text_layer_ok

    p = run_paths(run)
    path = p["documents"] / name
    out = {"file": name, "ocr": "not needed", "size_mb": round(_mb(path), 1), "parts": []}
    with pymupdf.open(path) as doc:
        layer_ok = text_layer_ok(doc)
    if not layer_ok:
        out["ocr"] = _ocr(path)
        rows = read_csv(p["ocr_log"])
        rows = [r for r in rows if r.get("file_name") != name] + [{"file_name": name, "result": out["ocr"], "at": now()}]
        write_csv(p["ocr_log"], rows, ["file_name", "result", "at"])
    if _mb(path) > TRANSFER_LIMIT_MB:
        tmp = path.with_suffix(".tmp.pdf")
        with pymupdf.open(path) as doc:
            try:
                doc.rewrite_images(dpi_threshold=200, dpi_target=150, quality=80)
            except Exception:
                pass
            doc.save(tmp, garbage=4, deflate=True, deflate_images=True, deflate_fonts=True)
        if _mb(tmp) < _mb(path):
            tmp.replace(path)
        else:
            tmp.unlink()
        out["size_mb"] = round(_mb(path), 1)
    if _mb(path) > TRANSFER_LIMIT_MB:
        out["parts"] = _split(path, p["documents"] / "_parts")
    return out


def _ocr(path: Path) -> str:
    """Replace the text layer with OCR (English and Spanish). Needs ocrmypdf and Tesseract."""
    import subprocess

    tmp = path.with_suffix(".ocr.pdf")
    try:
        r = subprocess.run(["ocrmypdf", "--force-ocr", "-l", "eng+spa", "--output-type", "pdf",
                            str(path), str(tmp)], capture_output=True, text=True, timeout=1800)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        return f"needs OCR: {e.__class__.__name__}"
    if r.returncode == 0 and tmp.exists():
        tmp.replace(path)
        return "OCR applied (text layer replaced); quotes from it are checked on the page image"
    return f"needs OCR: ocrmypdf exit {r.returncode}"


def _split(path: Path, parts_dir: Path) -> list[str]:
    import pymupdf

    parts_dir.mkdir(parents=True, exist_ok=True)
    for old in parts_dir.glob(path.stem + ".part*.pdf"):
        old.unlink()
    names = []
    with pymupdf.open(path) as doc:
        per_page = _mb(path) / max(1, doc.page_count)
        step = max(1, int(TRANSFER_LIMIT_MB * 0.9 / max(per_page, 1e-6)))
        for i, start in enumerate(range(0, doc.page_count, step), 1):
            end = min(doc.page_count, start + step) - 1
            part = pymupdf.open()
            part.insert_pdf(doc, from_page=start, to_page=end)
            name = f"{path.stem}.part{i:02d}_p{start + 1}-{end + 1}.pdf"
            part.save(parts_dir / name, garbage=4, deflate=True)
            names.append(name)
    return names


def join_parts(run: Path) -> dict:
    """In the coordinator's workspace: rebuild each document whose whole file was not transferred."""
    import pymupdf

    p = run_paths(run)
    parts_dir = p["documents"] / "_parts"
    groups: dict[str, list[Path]] = {}
    for f in sorted(parts_dir.glob("*.part*_p*.pdf")) if parts_dir.exists() else []:
        groups.setdefault(f.name.split(".part")[0], []).append(f)
    rebuilt = []
    for stem, files in groups.items():
        target = p["documents"] / f"{stem}.pdf"
        if target.exists() and target.stat().st_size > 0:
            continue
        doc = pymupdf.open()
        for f in sorted(files, key=lambda x: int(re.search(r"\.part(\d+)_", x.name).group(1))):
            doc.insert_pdf(pymupdf.open(f))
        doc.save(target)
        rebuilt.append({"file": target.name, "pages": doc.page_count, "parts": len(files)})
    return {"rebuilt": rebuilt}


def summary(run: Path, inbox: Path | None = None, intake_reports: list | None = None) -> dict:
    """logs/acquisition_summary.json: what the coordinator needs at hand-over."""
    p, rows = _load(run)
    st = status(run, inbox)
    ml = manual_list(run)
    unrecognised = []
    for rep in intake_reports or []:
        unrecognised += rep.get("left_in_inbox", [])
    out = {"at": now(), **st, "left_to_download": ml["to_download_by_hand"],
           "group_A_subscription": ml["group_A_subscription"],
           "group_B_free_not_obtained": ml["group_B_free_not_obtained"],
           "inbox_files_not_recognised": unrecognised,
           "ocr_applied": read_csv(p["ocr_log"]),
           "split_for_transfer": sorted(f.name for f in (p["documents"] / "_parts").glob("*.pdf"))
           if (p["documents"] / "_parts").exists() else []}
    from common import write_json
    write_json(p["acquisition_summary"], out)
    return out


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
                        else (r.get("open_access") or "no"),
                        "issn": r.get("issn", ""), "volume": r.get("volume", ""), "issue": r.get("issue", ""),
                        "pages": r.get("pages", ""), "url": r.get("url", "")})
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
    ap.add_argument("command", choices=["open-access", "intake", "manual-list", "status", "close",
                                        "prepare-file", "join-parts", "summary"])
    ap.add_argument("run")
    ap.add_argument("file", nargs="?")
    ap.add_argument("--inbox")
    ap.add_argument("--email")
    ap.add_argument("--pause", type=float, default=3.0)
    ap.add_argument("--retry-wait", type=float, default=60.0)
    a = ap.parse_args(argv)
    run = Path(a.run)
    if a.command == "open-access":
        if not a.email:
            ap.error("--email is required (Unpaywall asks for a contact address)")
        res = open_access(run, a.email, a.pause, a.retry_wait)
    elif a.command == "intake":
        if not a.inbox:
            ap.error("--inbox is required")
        res = intake(run, Path(a.inbox), a.email)
    elif a.command == "manual-list":
        res = manual_list(run)
    elif a.command == "status":
        res = status(run, Path(a.inbox) if a.inbox else None)
    elif a.command == "prepare-file":
        res = prepare_file(run, a.file)
    elif a.command == "join-parts":
        res = join_parts(run)
    elif a.command == "summary":
        res = summary(run, Path(a.inbox) if a.inbox else None)
    else:
        res = close(run)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
