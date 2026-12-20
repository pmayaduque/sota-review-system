# Changelog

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
