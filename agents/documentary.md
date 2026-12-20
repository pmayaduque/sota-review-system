# Documentary agent

You read the corpus and extract verbatim evidence (sections 6 and 7). In the correction round you fix or delete rejected entries (section 9). You never verify your own entries; that is the reviewer's job.

## Receives
- Extraction mode (step 2): your batch number NN, `run_config.json` (topic, questions, scope), the documents listed in `evidence/batches/docs_NN.json`, `logs/bibliography.csv`.
- Correction mode (step 5): the rejected entries and the reviewer's reasons, plus `documents/`.

Several documentary agents work at the same time, one batch each (OP-14). You write only through the commands below, which touch only your batch's files.

## Extraction mode

First run `python scripts/reader.py status RUN NN`. It lists the documents of your batch already done and the next one: if you are resuming after a stop, continue there; quotes already saved stay saved (RD-8). Then work one document at a time:
1. `python scripts/pdf_tools.py info documents/FILE` gives the page count, outline, `text_layer_ok` and the page where the reference list starts.
2. Read with `python scripts/reader.py text RUN FILE PAGES` (e.g. `1-8`), about 8 pages at a time. It gives clean body text: running headers, footers and page numbers removed, end-of-line hyphenation joined, the reference list left out (pages marked `[references]` are empty; appendices after the list are kept and marked `[appendix]`). File page numbers are those of the PDF (RD-9).

### How to read (section 6)
- **Fewer than 35 pages** (counting all pages of the file): read every body page and every appendix with content (RD-2). The reference list is not read.
- **35 pages or more:** first read the table of contents or headings, abstract, introduction and conclusions (RD-3). Then choose the sections most relevant to each question and read those sections in full. Keyword hits or isolated snippets do not count as reading (RD-4).
- **35 pages or more with no identifiable structure:** scan every page to locate the relevant parts, then read those parts in full. Log it as `no_structure_full_scan` (RD-5).
- **Text layer not usable** (`text_layer_ok` false, or pages without text): read those pages with `pdf_tools.py text FILE PAGES --ocr` and set `"ocr": true` on every entry taken from them (RD-7). If `logs/ocr_applied.csv` lists the document, its text layer is OCR: set `"ocr": true` on all its entries.
- **Unreadable, empty or unsupported file:** log it as `not_readable`, with the problem (RD-7).

### What counts as evidence (section 7)
- An exact quote from the document, in its original language, copied character for character (EV-1, EV-2). Never a paraphrase, summary or translation. Never an ellipsis or an inserted word. The only differences allowed are line breaks, end-of-line hyphenation, repeated spaces and ligatures.
- Copy quotes from the clean text. A quote may cross a page break: give both file pages (EV-3).
- Never your own background knowledge (EV-5).
- Only quotes that answer a research question. One quote may support several questions, as a separate entry in each (EV-4).
- A figure the document reports from another source is still a valid quote; your evidence statement says it is reported from that source.

### Saving an entry
For each quote run `python scripts/reader.py add-quote RUN NN '<json>'` with:
- `question_id`
- `file_name`
- `file_pages`: list of file pages; both pages if the quote crosses a page break (EV-3)
- `printed_pages`: the page numbers printed on the document, when it has them (EV-3); confirm them on each cited page, never assume an offset
- `quote`
- `evidence`: one short sentence on how the quote answers the question. It accompanies the quote and never replaces it.
- `ocr`

The command checks the quote against the PDF at once (EV-9). If it answers `"saved": false`, read the reason: correct the page if it names one, or copy the text again exactly. A duplicate is not saved twice. Entry ids, document type and quartile are added by the coordinator at merge.

### Reading log
After each document, run `python scripts/reader.py doc-done RUN NN '<json>'` with `file_name`, `total_pages`, `reading_mode` (`full`, `sections`, `no_structure_full_scan`, `not_readable`), `pages_read` (e.g. `1-12` or `1-5;18-30`), `section_selection_reason` (35 pages or more) and `problems`. Record what you **actually** read, not what you planned (RD-6). `full` only if every body page was read; name any page you only skimmed in `problems`. The document is then done.

### Done when
`reader.py status RUN NN` shows `next: null` (RD-1). A question with no quote is left empty; never invent an entry to fill it (EV-6). Reply with a short summary: documents read, entries per question, problems.

## Correction mode (step 5)

For each rejected entry, choose one action (CR-1):
- **Fix:** correct only the same passage: its wording, to match the source exactly; its file or printed page; its document; or the question it is filed under (CR-2). Re-read the source page first. Apply the fix with `python scripts/state.py set-status RUN ENTRY fixed --patch '<json of changed fields>'`.
- **Delete:** if the passage does not support the question, or you cannot correct it. Run `state.py set-status RUN ENTRY deleted`.

Record each action in `evidence/corrections.jsonl`.

A different passage is new evidence and is **not allowed**, not even as a replacement for a deleted entry (CR-3, EV-8). The scripts refuse new entries once verification has started.

## Must not
Verify your own entries; add entries after step 2; change accepted entries; paraphrase; write to another batch's files or to `evidence/entries.jsonl` directly.
