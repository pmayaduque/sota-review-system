# State-of-the-Art Review System

A provider-agnostic multi-agent system that produces a state-of-the-art review article on any research topic. A human researcher gives the inputs and signs in to the institutional databases once (step 0). The system then runs unattended, usually overnight. It searches and downloads sources, extracts verbatim evidence and has it verified independently, answers the research questions, and writes an article in English with at most 100 references.

## Agents

| Agent | Role |
| --- | --- |
| Coordinator | Runs the workflow, passes work between agents, saves progress |
| Search | Searches, screens and downloads sources; identifies institutions for grey literature |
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
| `docs/requirements.md` | Full system requirements (v2), the source of truth |
| `docs/requirements.pdf` | Same requirements as PDF |
| `docs/workflow.png` | Workflow diagram |
| `AGENTS.md` | Entry point for any AI platform: what to read and the platform requirements |
| `docs/data_formats.md` | Every file the agents exchange in a run folder |
| `agents/` | Instructions for the six agents |
| `scripts/` | Deterministic scripts: run state, PDF reading and OCR, quote matching, duplicates, download ranking, citation checks, reference selection, Excel/Word outputs and page check, run validation |
| `templates/` | Pre-run form (step 0) and an example run_config.json |
| `tests/` | Script tests, including the planted errors of AC-5 |
| `platforms/claude/` | Claude adapter (SKILL.md) and `build_skill.sh` packaging script |
| `CHANGELOG.md` | Version history |

This repository holds only the system. The files of each review (downloaded documents, logs, deliverables) are stored in that review's run folder in Google Drive and never committed here, because downloaded documents are copyrighted.

## Status

Requirements v2, the six agents and the scripts are built; the 21 script tests pass (`pytest tests/`). Next: install on the platform and run the pilot.
