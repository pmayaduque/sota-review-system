# Changelog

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
