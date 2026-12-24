"""Build the deliverables (section 14) and check the article length (WR-7, IN-15).

Usage:
  python build_outputs.py workbook RUN_DIR      # deliverables/evidence_workbook.xlsx
  python build_outputs.py answers RUN_DIR       # deliverables/answers.docx
  python build_outputs.py paper RUN_DIR         # deliverables/paper.docx (+ page check)
  python build_outputs.py pagecheck RUN_DIR     # page count without references, vs max_pages
  python build_outputs.py all RUN_DIR

paper.md uses [@doc_id] citations; they are rendered in APA 7 author-date form from
paper/references.json, and the reference list is generated from the same file. Pages are
measured in Word format, single spacing, 12-point font, without the reference list (IN-15).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CSV_COLUMNS, read_csv, read_json, read_jsonl, run_paths  # noqa: E402

# ---------------------------------------------------------------- workbook

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _cells(values: list) -> list:
    """PDF text can hold control characters that a workbook refuses."""
    return [_CONTROL.sub(" ", v) if isinstance(v, str) else v for v in values]



def build_workbook(run) -> Path:
    p = run_paths(run)
    cfg = read_json(p["config"], default={})
    bib = {r["file_name"]: r for r in read_csv(p["bibliography"])}
    entries = [e for e in read_jsonl(p["entries"]) if e["status"] == "accepted"]
    wb = Workbook()
    wb.remove(wb.active)
    head = ["Entry ID", "Evidence", "Verbatim quote", "Document", "Document type",
            "Journal quartile", "File page(s)", "Printed page(s)", "OCR"]
    for q in cfg.get("questions", []):
        ws = wb.create_sheet(q["id"])
        ws.append([q["text"]])
        ws["A1"].font = Font(bold=True)
        ws.append(head)
        for c in ws[2]:
            c.font = Font(bold=True)
        rows = [e for e in entries if e["question_id"] == q["id"]]
        if not rows:
            ws.append(["No accepted evidence: question unanswered (EV-6)"])
        for e in sorted(rows, key=lambda e: (e["entry_id"].split("-")[0], int(e["entry_id"].split("-")[1]))):
            b = bib.get(e["file_name"], {})
            doc = f"{e['file_name']} | {b.get('authors', '')} | {b.get('title', '')} | {b.get('year', '')}"
            ws.append(_cells([e["entry_id"], e["evidence"], e["quote"], doc, e.get("document_type", b.get("document_type", "")),
                       e.get("quartile", b.get("quartile", "")), ", ".join(map(str, e["file_pages"])),
                       ", ".join(map(str, e.get("printed_pages") or [])), "yes" if e.get("ocr") else ""]))
        for col, w in zip("ABCDEFGHI", [10, 45, 70, 45, 16, 10, 10, 10, 6]):
            ws.column_dimensions[col].width = w
        for row in ws.iter_rows(min_row=3):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
    for name, key in [("Reading log", "reading_log"), ("Search log", "search_log"), ("Screening", "screening")]:
        ws = wb.create_sheet(name)
        cols = CSV_COLUMNS[key]
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True)
        for r in read_csv(p[key]):
            ws.append(_cells([r.get(c, "") for c in cols]))
    out = p["deliverables"] / "evidence_workbook.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out

# ---------------------------------------------------------------- markdown -> docx


def _doc() -> Document:
    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(12)
    st.paragraph_format.line_spacing = 1.0
    st.paragraph_format.space_after = Pt(6)
    return d


def _add_inline(par, text: str):
    for part in re.split(r"(\*\*[^*]+\*\*|(?<![\w*])\*(?=[^\s*])[^*]+(?<!\s)\*(?![\w*]))", text):
        if part.startswith("**") and part.endswith("**"):
            par.add_run(part[2:-2]).bold = True
        elif part.startswith("*") and part.endswith("*") and len(part) > 1:
            par.add_run(part[1:-1]).italic = True
        elif part:
            par.add_run(part)


def _table(d: Document, rows: list[list[str]]):
    """Columns as wide as their text needs, a header row that repeats on each page, no row cut in two."""
    n = len(rows[0])
    rows = [(r + [""] * n)[:n] for r in rows]
    t = d.add_table(rows=len(rows), cols=n)
    t.style = "Table Grid"
    t.autofit = False
    sec = d.sections[0]
    total = sec.page_width - sec.left_margin - sec.right_margin
    need = [max(max((len(w) for r in rows for w in r[j].split()), default=1) + 5,
                min(60, sum(len(r[j]) for r in rows) / len(rows))) for j in range(n)]
    for j in range(n):
        t.columns[j].width = int(total * need[j] / sum(need))
    for i, r in enumerate(rows):
        pr = t.rows[i]._tr.get_or_add_trPr()
        pr.append(OxmlElement("w:cantSplit"))
        if i == 0:
            pr.append(OxmlElement("w:tblHeader"))
        for j, c in enumerate(r):
            cell = t.cell(i, j)
            cell.width = int(total * need[j] / sum(need))
            par = cell.paragraphs[0]
            par.paragraph_format.space_after = Pt(2)
            _add_inline(par, c)
            for run in par.runs:
                run.font.size = Pt(10)
                run.bold = True if i == 0 else run.bold
    d.add_paragraph().paragraph_format.space_after = Pt(4)


def md_to_docx(md: str, d: Document) -> Document:
    for block in re.split(r"\n\s*\n", md.strip()):
        lines = block.strip().splitlines()
        if not lines:
            continue
        first = lines[0]
        m = re.match(r"^(#{1,6})\s+(.*)$", first)
        if m and len(lines) == 1:
            d.add_heading(m.group(2).strip(), level=min(len(m.group(1)) - 1, 4) if len(m.group(1)) > 1 else 0)
            continue
        if all(re.match(r"^\s*[-*]\s+", ln) for ln in lines):
            for ln in lines:
                _add_inline(d.add_paragraph(style="List Bullet"), re.sub(r"^\s*[-*]\s+", "", ln))
            continue
        if all(re.match(r"^\s*\d+\.\s+", ln) for ln in lines):
            for ln in lines:
                _add_inline(d.add_paragraph(style="List Number"), re.sub(r"^\s*\d+\.\s+", "", ln))
            continue
        if first.startswith("|"):
            rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines
                    if not re.match(r"^\s*\|?\s*:?-{3,}", ln)]
            _table(d, rows)
            continue
        if m:  # heading followed by text in the same block
            d.add_heading(m.group(2).strip(), level=min(len(m.group(1)) - 1, 4) if len(m.group(1)) > 1 else 0)
            lines = lines[1:]
        _add_inline(d.add_paragraph(), " ".join(ln.strip() for ln in lines))
    return d


def build_answers(run) -> Path:
    p = run_paths(run)
    d = md_to_docx(p["answers"].read_text(encoding="utf-8"), _doc())
    out = p["deliverables"] / "answers.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    d.save(out)
    return out

# ---------------------------------------------------------------- APA 7


def surnames(authors: str) -> list[str]:
    names = [a.strip() for a in re.split(r";|\band\b|&", authors or "") if a.strip()]
    return [n.split(",")[0].strip() if "," in n else n.split()[-1] for n in names] or ["Anonymous"]


def apa_intext(ref: dict) -> str:
    s = surnames(ref.get("authors", "")) if ref.get("authors") else [ref.get("organisation") or ref.get("venue") or "Anonymous"]
    who = s[0] if len(s) == 1 else (f"{s[0]} & {s[1]}" if len(s) == 2 else f"{s[0]} et al.")
    return f"{who}, {ref.get('year') or 'n.d.'}"


def _initials(given: str) -> str:
    out = []
    for part in re.split(r"[\s.]+", given.strip()):
        if not part:
            continue
        sub = [x for x in part.split("-") if x]
        out.append("-".join(x[0].upper() + "." for x in sub if x[0].isalpha()) or part)
    return " ".join(o for o in out if o)


def apa_authors(authors: str) -> str:
    """'Surname, Given; Surname2, Given2' -> 'Surname, G., & Surname2, G.' (APA 7, up to 20 authors)."""
    names = [a.strip() for a in authors.split(";") if a.strip()]
    if not names:
        return ""
    if len(names) == 1 and "," not in names[0]:
        return names[0]  # organisation as author
    fmt = []
    for n in names:
        if "," in n:
            sur, given = n.split(",", 1)
            ini = _initials(given)
            fmt.append(f"{sur.strip()}, {ini}" if ini else sur.strip())
        else:
            fmt.append(n)
    if len(fmt) > 20:
        fmt = fmt[:19] + ["... " + fmt[-1]]
        return ", ".join(fmt)
    if len(fmt) == 1:
        return fmt[0]
    return ", ".join(fmt[:-1]) + ", & " + fmt[-1]


def apa_title(title: str) -> str:
    """Titles stored in capitals are put in sentence case; others are left as published."""
    t = title.strip().rstrip(".")
    letters = [c for c in t if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.8:
        t = t.lower()
        t = re.sub(r"(^|[:?!]\s+|\u2013\s+|\u2014\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), t)
        for ac in ("eu", "dpp", "dpps", "dlt", "ict", "esg", "rfid", "nfc", "iot", "ai", "bim", "lca"):
            t = re.sub(rf"\b{ac}\b", ac.upper().replace("DPPS", "DPPs"), t)
    return t


def apa_reference(ref: dict) -> str:
    authors = apa_authors(ref.get("authors") or "") or ref.get("organisation") or ""
    year = ref.get("year") or "n.d."
    lead = f"{authors.rstrip('.')}." if authors else ""
    parts = [f"{lead} ({year})." if lead else f"({year}).", re.sub(r"([?!])\.$", r"\1", f"{apa_title(ref.get('title', ''))}.")]
    if ref.get("venue"):
        src = f"*{ref['venue']}*"
        if ref.get("volume"):
            src += f", *{ref['volume']}*"
            if ref.get("issue"):
                src += f"({ref['issue']})"
        if ref.get("pages"):
            src += f", {str(ref['pages']).replace('-', '\u2013')}"
        parts.append(src + ".")
    if ref.get("doi"):
        doi = ref["doi"].removeprefix("https://doi.org/")
        parts.append(f"https://doi.org/{doi}")
    elif ref.get("url"):
        parts.append(ref["url"].replace(" ", "%20"))
    return " ".join(x for x in parts if x.strip(" .()"))


def render_paper(run) -> tuple[str, str]:
    """Returns (body_markdown, references_markdown) with citations rendered."""
    p = run_paths(run)
    md = p["paper"].read_text(encoding="utf-8")
    refs = {r["doc_id"]: r for r in read_json(p["references"], default=[])}
    body = re.split(r"^#{1,2}\s+References\s*$", md, flags=re.M)[0]

    def repl(m):
        keys = re.findall(r"@([A-Za-z0-9_.:-]+)", m.group(0))
        return "(" + "; ".join(apa_intext(refs[k]) if k in refs else f"MISSING:{k}" for k in keys) + ")"

    body = re.sub(r"\[[^\]]*@[^\]]*\]", repl, body)
    ordered = sorted(refs.values(), key=lambda r: (surnames(r.get("authors", ""))[0].lower(), str(r.get("year"))))
    ref_md = "# References\n\n" + "\n\n".join(apa_reference(r) for r in ordered)
    return body, ref_md


def build_paper(run) -> Path:
    p = run_paths(run)
    body, ref_md = render_paper(run)
    d = md_to_docx(body + "\n\n" + ref_md, _doc())
    out = p["deliverables"] / "paper.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    d.save(out)
    return out


def page_count_without_references(run) -> int:
    body, _ = render_paper(run)
    with tempfile.TemporaryDirectory() as tmp:
        docx = Path(tmp) / "body.docx"
        md_to_docx(body, _doc()).save(docx)
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if not soffice:
            raise SystemExit("LibreOffice is needed for the page check (WR-7)")
        subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(docx)],
                       check=True, capture_output=True, timeout=180)
        from pypdf import PdfReader
        return len(PdfReader(str(Path(tmp) / "body.pdf")).pages)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["workbook", "answers", "paper", "pagecheck", "all"])
    ap.add_argument("run")
    a = ap.parse_args(argv)
    p = run_paths(a.run)
    out = {}
    if a.what in ("workbook", "all"):
        out["workbook"] = str(build_workbook(a.run))
    if a.what in ("answers", "all"):
        out["answers"] = str(build_answers(a.run))
    if a.what in ("paper", "all"):
        out["paper"] = str(build_paper(a.run))
    if a.what in ("paper", "pagecheck", "all"):
        pages = page_count_without_references(a.run)
        limit = int(read_json(p["config"], default={}).get("max_pages", 30))
        out["pages_without_references"] = pages
        out["max_pages"] = limit
        out["length_ok"] = pages <= limit
    if a.what == "all" and p["report"].exists():
        shutil.copy(p["report"], p["deliverables"] / "run_report.md")
    print(json.dumps(out, indent=2))
    sys.exit(0 if out.get("length_ok", True) else 1)


if __name__ == "__main__":
    main()
