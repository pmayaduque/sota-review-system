# Changelog

## v4.2 downloader in place of the notebook (23 December 2026)

The Colab notebook stopped with 34 of 100 files when the researcher's phone lost the session. The system is meant to be started and followed from a phone.
- **Downloader (AQ-18, AQ-27).** `downloader/Code.gs`, a Google Apps Script installed once. A timer finds the coordinator's requests in the storage and gets the open copies, with the same routes, second attempt and honest identification as before (AQ-20, AQ-28). It tries the search agent's links first.
- **Checking moves to the coordinator.** `scripts/downloads.py`: `request`, `collect` (checks each copy, names and files it, lists what to ask again) and `join`. A copy that is another document is not fetched twice.
- **Files over 10 MB (AQ-26)** arrive as numbered parts of the identical file, also for files the researcher sends.
- **Manual list (AQ-19).** Every document still missing, in rank order. The researcher writes "ready"; no notebook to watch or stop.
- **More open copies (AQ-28),** from what failed in the first run with v4.1: Semantic Scholar and Europe PMC by DOI, the preprint Crossref relates to a paper, OpenAlex, HAL and Crossref preprints by title, preprints under another title found by their authors, arXiv's address for programs, PDF links in more kinds of page, a second attempt after a connection error and not only after a block, and public web pages that have no PDF.
- **Retitled copies** are checked by the coordinator. Tested on the 69 documents of that run: a rule on authors and title words alone would have exchanged papers of the same group 41 times.
- **Searches in arXiv, OpenAlex and Crossref (AQ-29, IN-4),** with abstracts and every page of results. New document type `preprint`; a preprint and its published version are merged (AQ-8).
- **Balanced selection (AQ-17).** Quartile first filled the 100 places with journals and left out every conference paper and preprint, among them the most cited of the field. After the places for reviews and institutions, the rest go in equal parts to journals, conferences and preprints. Grey records of no confirmed institution no longer enter (AC-17).
- **Routes 5 and 6 after the first request (AQ-28).** Checked by the search agent only for what the downloader did not obtain (23 of 100 in the first real run). A PDF linked by a public page waits for the coordinator's look: one was a 1996 paper that the page cited.
- **Publisher by publisher (AQ-30, AQ-1).** MDPI articles are asked first at the publisher's own file server, which answers the downloader although the main site does not. The manual list links IEEE articles through the UdeA library. ACM goes to the manual list: its bot check could not be passed even with the researcher's permission.
- **Quote check (VR-3).** A page range passes only if every cited page holds part of the quote. A reviewer found entries that cited one page too many; the script then found 18 of 1,370.
- **Entries over 999.** Ids with four digits were ignored in citations and reference selection: with 1,280 entries, 26 of 99 cited documents were left out.
- **Documents.** Deep headings, table widths and headers, control characters in the workbook, and truncation asterisks of search strings (they were lost as italics).
- **Claim check (WR-8).** New agent `agents/checker.md` between the article and the documents. In the first complete run it judged 174 cited statements: 159 supported, 15 wider than their quotes, none without support.
- **Appendices without a heading (RD-9)** were taken for references: 51 pages in 15 of 99 documents. The readers noticed most of them and read them another way; now the script keeps them.
- **Fewer than 10 institutions** pass the validation when the reason is in the settings (AQ-16).
- The notebook stays in `colab/` as a fallback. New AC-26 to AC-31; AC-20 reworded.

## v4.1 retries, open-access check and SJR table (22 December 2026)

Two changes prepared on v3 (branches `retry-and-open-access-rules` and `add-scimago-sjr-2025`), integrated into v4. In the first run with the v3 acquisition, the download helper stopped using ScienceDirect after one bot-check response and declared records "no open-access copy" after checking only Unpaywall and OpenAlex, although the researcher then obtained most of them.
- **Second attempt after a block (AQ-20).** `acquire.py open-access` repeats each blocked request once, at least 60 seconds later; a site is dropped only after a second block. Every attempt is in `logs/download_log.csv`. Never a way round a check.
- **Full open-access check (AQ-28; it was AQ-24 in the branch, a number v4 already used).** Six routes before the manual list. The notebook does 1 to 4 (new: publisher page, Crossref licences, title search in open archives); the search agent does 5 and 6 before the notebook starts and leaves its links in the new columns `oa_links` and `oa_checked`. Each copy is checked against its record. `download_note` names the routes tried and not tried.
- **SJR table in the repository (RS-11).** `data/scimago/scimagojr_2025.csv` is the default for `sjr_lookup.py`; the notebook no longer tries to download it, because the site shows a bot check to scripts. The Claude skill package includes it.
- New AC-24 (it was AC-20 in the branch) and AC-25; requirements PDF and notebook regenerated.

## v4.0 lessons from the first full run (20 December 2026)

After the first full run (topic "Digital product passport", 19–20 December 2026; the version used is kept in the branch `v3-piloto-dpp`):
- **One notebook run (AQ-27).** The notebook downloads, then waits and takes each file the researcher sends to the inbox as it arrives, until Stop. The coordinator closes the acquisition; the researcher never runs it twice or runs a separate cell.
- **Every inbox file accounted for (AQ-21, AQ-25).** Identification by the DOI printed on the first page before the title; a short title no longer captures longer ones. Every file is reported; `logs/acquisition_summary.json`.
- **More open-access routes, two-group list (AQ-18, AQ-19).** Landing pages of repositories and publishers are searched for their PDF link (`citation_pdf_url`). The manual list separates A, subscription, from B, free copy listed but not obtained.
- **Readable and transferable files (AQ-26, RD-7).** Garbled or missing text layers are detected and sent to OCR; files over 10 MB are compressed and, if needed, transferred in parts and rebuilt (`acquire.py prepare-file`, `join-parts`).
- **Clean body text (RD-9).** `pdf_tools.py clean` and `reader.py text` remove running headers, footers and the reference list; "full reading" means the body and appendices with content.
- **Quote checks (EV-2, EV-3, EV-9).** Soft hyphens at line ends are joined; a quote across a page break is matched with the headers between the pages removed; OCR quotes missing from a garbled text layer go to the visual check; quotes are checked when saved (`reader.py add-quote`).
- **Parallel work with saved progress (OP-14, RD-8).** `reader.py` (batches, add-quote, doc-done, status, merge) and `review.py` (batches, apply): each agent writes only its batch files; a stopped agent resumes at its next unfinished document.
- **Usage budget and pause (IN-16, IN-17, OP-13, OP-15, OP-16).** At most 4 agents at a time; `plan_budget.py` estimates the usage windows a run needs; at a usage-limit stop the run tells the researcher and waits for their request to restart, never resuming on its own.
- **Quartiles and APA (RS-11, RS-12).** The notebook downloads the SJR table; `sjr_lookup.py` matches by ISSN, then title. References carry volume, issue, pages and URL; authors with initials; capitalised titles in sentence case.
- Validation accepts the `institution:<id>` origin of grey literature.
- Requirements v4, all agent files, data formats, pre-run form and config template updated; tests 27 → 42.

## v3.2 record exports (19 December 2026)

- AQ-24: records come from export files the researcher makes, starting from the library entry point. In the pilot, Scopus's old results page (`/results/results.uri`, a direct address built by the agent) did not export or email through the UdeA proxy; the current interface reached from the Scopus home page did. Reading results page by page in the browser proved far too costly. Search agent and coordinator updated.

## v3.1 hit check (19 December 2026)

- Step 0.4 adds a hit check: after the proxy sign-in, each draft search string is run once and the researcher sees the hits per source and sample titles, then approves or changes the strings before step 1. `search_log.csv` gains `run_type`.

## v3 acquisition (19 December 2026)

After the pilot showed that publishers block automated subscription downloads (Springer bot check, ScienceDirect refusal to automated agents) and that files in the agent's cloud browser cannot reach the run folder:
- Step 1 is now shared with the researcher: the search agent searches, screens and ranks; a Colab notebook downloads open-access copies and public files; the researcher downloads subscription full texts in their own browser from a ranked list with UdeA links; the notebook recognises, renames and files them from `SOTA reviews/_inbox`; the acquisition is closed at hand-over (AQ-18 to AQ-22).
- Blocks are never worked around; requests name the system (AQ-20). Publisher terms as decided by the researcher (AQ-23).
- New `scripts/acquire.py` (open-access, intake, manual-list, status, close) with 6 tests; notebook v3 carries the same code. Screening gains `authors`, `venue`, `url`, `open_access`, `download_route`, `download_note`; new `download_log.csv` and manual list.
- Requirements v3, search and coordinator agents, data formats, README and workflow diagram updated.

## v2.0 system build (18 December 2026)

- Agent instructions for the coordinator, search, documentary, reviewer, researcher and writer agents.
- Scripts: state.py, pdf_tools.py, quote_match.py, dedupe.py, rank_downloads.py, check_citations.py, select_references.py, build_outputs.py, validate_run.py.
- Data formats, pre-run form, AGENTS.md entry point and Claude adapter.
- 21 tests, including the planted quote errors (altered quote, wrong page, wrong document).

## v2 requirements (18 December 2026)

- Extends the evidence-extraction system of 14 December 2026 into a full state-of-the-art review.
- Adds the search, researcher and writer agents.
- The correction round allows only fix or delete, with no new evidence after verification.
- Source scope chosen per run: scientific literature only, or also grey literature and technical documents.
- Sources: UdeA proxy databases (ScienceDirect, Scopus, Springer Nature Link), Google Scholar (open access), SciSpace, and public sites of at least 10 relevant institutions.
- The article has at most 100 references, with type mix and SJR quartile priority; at most 100 downloads per run.
- Every human action (inputs including the time window, connections, sign-in, permissions, readiness check) happens in step 0; the run is unattended after that, with automatic resume.
- Provider-agnostic: models are chosen per provider when the system is built.

## v1 requirements (14 December 2026)

- Three-agent evidence-extraction system (coordinator, documentary, reviewer) over a given folder.
