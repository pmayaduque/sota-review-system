# State-of-the-Art Review System

A provider-agnostic multi-agent system that produces a state-of-the-art review article on any research topic. A human researcher gives the inputs, signs in to the institutional databases (step 0) and, once the system has searched and ranked the sources, downloads the subscription full texts on its list in their own browser (step 1). Open-access copies are downloaded automatically, and the system recognises, renames and files every document. The system then runs unattended, usually overnight. It extracts verbatim evidence and has it verified independently, answers the research questions, and writes an article in English with at most 100 references.

## Agents

| Agent | Role |
| --- | --- |
| Coordinator | Runs the workflow, passes work between agents, saves progress |
| Search | Searches, screens and ranks sources; prepares the downloads; identifies institutions for grey literature |
| Documentary | Reads the documents and extracts verbatim evidence |
| Reviewer | Independently verifies every evidence entry against its source |
| Researcher | Answers each research question: a descriptive part and a discussion part |
| Writer | Writes the state-of-the-art review article |

## Sources

- ScienceDirect, Scopus and Springer Nature Link, through the UdeA institutional proxy (the researcher signs in at step 0)
- Google Scholar (open access only)
- SciSpace (through its connector)
- With scope (b): public reports and technical documents from at least 10 relevant institutions and organisations

## Repository layout

| Path | Content |
| --- | --- |
| `docs/requirements.md` | Full system requirements (v4.1), the source of truth |
| `docs/requirements.pdf` | Same requirements as PDF |
| `docs/workflow.png` | Workflow diagram |
| `AGENTS.md` | Entry point for any AI platform: what to read and the platform requirements |
| `docs/data_formats.md` | Every file the agents exchange in a run folder |
| `agents/` | Instructions for the six agents |
| `scripts/` | Deterministic scripts: run state, PDF reading, clean body text and OCR detection, parallel reading and review batches (`reader.py`, `review.py`), quote matching, duplicates, download ranking, acquisition (open access, intake, large files, closing), SJR quartiles, usage budget, citation checks, reference selection, Excel/Word outputs and page check, run validation |
| `colab/` | The download notebook for Google Colab (step 1), run once: open-access downloads, the manual download list in two groups, and intake of the files the researcher sends while it runs (built from the scripts by `build_notebook.py`) |
| `data/scimago/` | SJR journal table for the quartiles, replaced once a year by hand |
| `templates/` | Pre-run form (step 0) and an example run_config.json |
| `tests/` | Script tests, including the planted errors of AC-5 |
| `platforms/claude/` | Claude adapter (SKILL.md) and `build_skill.sh` packaging script |
| `CHANGELOG.md` | Version history |

This repository holds only the system. The files of each review (downloaded documents, logs, deliverables) are stored in that review's run folder in Google Drive and never committed here, because downloaded documents are copyrighted.

## Status

Version 4.1 (22 December 2026): version 4, built after the first full run on "Digital product passport" (kept in the branch `v3-piloto-dpp`), plus a second attempt after a block, a six-route open-access check and the SJR 2025 table. The script tests pass (`pytest tests/`). See `CHANGELOG.md`.
