# Data formats

Every file the agents exchange lives in the run folder (requirement 13.2). Agents never pass work to each other in conversation: the coordinator hands an agent the paths it needs, and the agent writes its outputs to the paths given here. JSON files are UTF-8. JSONL files hold one JSON object per line. CSV files are UTF-8 with a header row.

`scripts/common.py` holds the same definitions in code; `scripts/validate_run.py` checks a run folder against them.

## Run folder

```
<run-id>/                       e.g. 2026-12-18_topic-short-name
  run_config.json
  state.json
  documents/                    every included document, named per AQ-11
    _parts/                     page-range parts of files over 10 MB, for transfer only (AQ-26)
  logs/
    search_log.csv
    screening.csv
    bibliography.csv
    institutions.csv            scope (b) only
    download_log.csv            downloads, intake moves, close (AQ-18 to AQ-22)
    manual_download_list.md     still to download by hand, with links (AQ-19)
    manual_download_list.csv
    acquisition_summary.json    the counts at hand-over (AQ-25)
    ocr_applied.csv             documents whose text layer was replaced by OCR (RD-7)
    sjr.csv                     optional: an SJR table to use instead of data/scimago/ (RS-11)
    sjr_quartiles.csv           quartile per journal and how it was matched
    budget.json                 usage estimate from plan_budget.py (OP-15)
    reading_log.csv
  evidence/
    batches/                    one set per reading batch NN (OP-14):
      docs_NN.json              the batch's documents
      entries_NN.jsonl          quotes saved with reader.py add-quote (checked on save)
      reading_NN.jsonl          reading-log rows saved with reader.py doc-done
    review/                     one set per review batch (OP-14):
      to_review_rR_NN.json      entries to check in round R, with the script's check 1
      verdicts_rR_NN.jsonl      the reviewer's verdicts
    entries.jsonl
    verdicts.jsonl
    corrections.jsonl
  answers/
    answers.md
    answer_citations.json
  paper/
    paper.md
    references.json
    reference_selection.json
  deliverables/
    evidence_workbook.xlsx
    answers.docx
    paper.docx
    run_report.md
  run_report.md
```

Shared by all runs, outside any run folder: `SOTA reviews/_inbox/`, where the researcher sends the PDFs downloaded by hand (AQ-21). Files not on the current run's list stay there; second copies go to `_inbox/already_in_study/`.

## run_config.json (written at step 0.2, never changed afterwards)

| Field | Type | Requirement |
| --- | --- | --- |
| `run_id` | string | 13.2 |
| `created_at` | ISO 8601 datetime | |
| `topic` | string | IN-1 |
| `questions` | list of `{id, text}`, ids `Q1`, `Q2`, ... | IN-2 |
| `scope` | `"a"` or `"b"` | IN-3 |
| `sources` | list from `sciencedirect`, `scopus`, `springer`, `google_scholar`, `scispace`, `institutions` | IN-4 |
| `search_strings` | list of `{source, string}` | IN-5 |
| `download_permission` | `true` (required) | IN-6 |
| `time_window` | `{from_year, to_year}` (required, no default) | IN-7 |
| `languages` | list of ISO 639-1 codes | IN-8 |
| `max_downloads` | integer, default 100 | IN-9 |
| `institutions` | list of institution ids confirmed in step 0.2 (scope b) | IN-10, AQ-16 |
| `citation_style` | string, default `"APA 7"` | IN-11 |
| `run_folder` | storage location | IN-12 |
| `notify_email` | string | IN-13 |
| `review_answers_first` | boolean, default `false` | IN-14 |
| `max_pages` | integer, default 30 | IN-15 |
| `max_parallel_agents` | integer, default 4 | IN-16, OP-15 |
| `usage_window_tokens` | integer, default 1500000 (estimate) | IN-17, OP-15 |
| `models` | object, agent name to model id | OP-12 |
| `system_version` | git commit of this repository | 0.6 |
| `readiness` | list of `{check, passed, detail}` | 0.6 |

## state.json (rewritten after every unit of work)

```json
{
  "step": 2,
  "step_status": "in_progress",
  "documents": {"Smith_2021_circular-supply.pdf": "done"},
  "verification_round": 1,
  "stops": [{"at": "2026-12-19T02:14:00-05:00", "reason": "quota", "resumed_at": "..."}],
  "updated_at": "2026-12-19T02:14:00-05:00"
}
```

`step` is 0 to 10 (section 4). `step_status` is `pending`, `in_progress` or `done`. Document status is `pending`, `in_progress` or `done`.

## logs/search_log.csv (AQ-5)

`search_id, run_type, source, search_string, filters, run_at, hits`

- `run_type`: `hit_check` (step 0.4, the researcher approves the strings) or `search` (step 1)

## logs/screening.csv (AQ-6, AQ-17)

`record_id, source, title, authors, year, venue, doi, url, document_type, quartile, citations, open_access, decision, exclusion_reason, relevance, question_tags, rank, download_status, download_route, download_note, file_name, issn, volume, issue, pages, oa_listed, oa_links, oa_checked`

- `authors`: `Surname, Given; Surname, Given` (the first surname names the file, AQ-11)
- `url`: the publisher's article page (ScienceDirect `.../pii/<PII>`, Springer `.../article/<DOI>`), or for grey literature the public file; used for the UdeA link in the manual list and to recognise ScienceDirect files by PII

- `decision`: `included` or `excluded` (duplicates merged per AQ-8 are `excluded` with reason `duplicate of <record_id>`)
- `quartile`: SJR quartile of the journal (RS-3), `unranked`, or empty for non-journal types
- `citations`: citation count shown by the source, for citations per year (AQ-17)
- `relevance`: `high` or `medium` (included records only)
- `question_tags`: tentative tags separated by `;`, e.g. `Q1;Q3`
- `download_status`: `to_download` or `included_not_downloaded` (set by `rank_downloads.py`), then `downloaded` or, at the close, `not_retrieved` (`acquire.py close`)
- `download_route`: `open_access`, `public_site` or `researcher_manual`
- `download_note`: where the file came from, how an inbox file was recognised, or why a free copy was not obtained, with the open-access routes tried and not tried (AQ-28)
- `file_name`: name in `documents/` once downloaded
- `issn`, `volume`, `issue`, `pages`: from the database export or Crossref, for SJR matching (RS-11) and APA references (RS-12)
- `oa_listed`: `yes` when a free copy is listed (any route of AQ-28 except the publisher's page alone) but was not obtained: group B of the manual list (AQ-19)
- `oa_links`: links to free copies found by the search agent, separated by `;`
- `oa_checked`: routes the search agent checked, `5;6` (AQ-28)

## logs/download_log.csv (AQ-18 to AQ-22)

`time, record_id, action, route, file_name, doi, detail`

- `action`: `attempt` (one request for a file, first or second, with its result, AQ-20), `download` (automatic), `intake` (file from the inbox) or `close`

## logs/manual_download_list.csv (AQ-19)

`group, rank, record_id, title, authors, year, venue, doi, udea_link, doi_link, note`, by group and rank; rewritten after each intake. Group `A`: subscription (UdeA link). Group `B`: free copy listed but not obtained (direct link, and what was tried). The `.md` file has the same list for reading on a phone.

## logs/bibliography.csv (AQ-7)

Rebuilt by `acquire.py close` from the downloaded screening records, one row per file in `documents/`.

`doc_id, file_name, authors, title, year, venue, doi, document_type, quartile, citations, origin, open_access, issn, volume, issue, pages, url`

- `document_type`: `journal_article`, `conference_paper`, `book_chapter`, `review_article`, `preprint` (scientific, not peer reviewed), `white_paper`, `technical_report`, `other`
- `quartile`: `Q1`, `Q2`, `Q3`, `Q4` or `unranked` (SJR, RS-3); empty for non-journal types
- `origin`: `sciencedirect`, `scopus`, `springer`, `google_scholar`, `scispace` or `institution:<institution id>`

## logs/institutions.csv (AQ-16)

`institution_id, name, type, country, website, publications_page, relevance_reason, confirmed, documents_found`

## logs/reading_log.csv (section 14.2)

`file_name, origin, total_pages, reading_mode, pages_read, section_selection_reason, yielded_evidence, in_references, problems`

- `reading_mode`: `full`, `sections`, `no_structure_full_scan` or `not_readable`
- `pages_read`: file page ranges, e.g. `1-12;20-24`
- `full` means every body page and every appendix with content was read; the reference list is not read (RD-9). Pages only skimmed are named in `problems`
- `yielded_evidence`: per question, e.g. `Q1:yes;Q2:no`

## evidence/entries.jsonl (sections 7 and 14.1)

```json
{"entry_id": "Q1-001", "question_id": "Q1", "file_name": "Smith_2021_circular-supply.pdf",
 "file_pages": [7], "printed_pages": ["251"], "quote": "exact text", "evidence": "how the quote answers Q1",
 "document_type": "journal_article", "quartile": "Q1", "ocr": false, "status": "submitted",
 "history": [{"status": "submitted", "at": "..."}]}
```

The documentary agent writes entries with `status` `submitted`. Status changes only through `scripts/state.py set-status`, which enforces the allowed transitions:

```
submitted -> accepted | rejected
rejected  -> fixed | deleted
fixed     -> accepted | removed
```

`accepted`, `deleted` and `removed` are final. No entry may be added after the first verification starts (EV-8): `scripts/state.py add-entry` refuses once `verification_round` is 1 or more.

## evidence/verdicts.jsonl (VR-5)

`{"entry_id", "round": 1|2, "quote_check": "pass"|"fail", "quote_method": "script"|"visual", "relevance_check": "pass"|"fail", "reason": "..."}`

## evidence/corrections.jsonl (CR-1)

`{"entry_id", "action": "fix"|"delete", "changed": ["quote"|"file_pages"|"printed_pages"|"file_name"|"question_id"], "note": "..."}`

## answers/answers.md (section 10)

One `## Q1. <question>` heading per question, each with `### Descriptive` and `### Discussion`. Every claim cites entry ids in square brackets, e.g. `[Q1-004, Q1-011]`. A sentence that is the agent's own interpretation starts with `Interpretation:` or sits in a paragraph marked as such (RA-4).

## paper/paper.md (section 11)

Markdown with the eight parts as `#` / `##` headings: title, Abstract, Keywords, 1 Introduction, 2 Methodology, 3 Results, 4 Conclusions, References. In-text citations use `[@doc_id]` keys, which `scripts/build_outputs.py` turns into the confirmed citation style. `paper/references.json` lists the selected `doc_id`s with their bibliographic data.

## Downloader files (AQ-27)
Request, `SOTA reviews/_downloader/requests/<run>_r<NN>.json`, written by `downloads.py request`:
- `run_id`, `run_folder_id` (storage id of the study folder, inside `SOTA reviews`), `email`
- `items`: `record_id, title, authors[][]` (words of each name)`, doi, url, oa_links[], skip_urls[], public_file` (true: grey literature, only the file at `url`)
- `searches`: `id, source` (`arxiv`, `openalex`, `crossref`)`, query, from_year, to_year, max`; each gives `logs/downloader/<id>.json`, a list of records with `abstract` and `oa_links`
- `moves`: `file_id, to` (`documents` or `already_in_study`)`, name`

Result, `<study>/logs/downloader/<same name>`, written by the downloader:
- `state`: `running` or `done`; `updated_at`; `moves` with `ok` and `error`
- `items`: `record_id, status` (`pending`, `blocked` while the second attempt waits, `downloaded`, `not_obtained`), `url`, `route`, `routes` (tried), `listed`, `errors` (indexes not answering), `attempts` (`n, route, url, result, at`), `file` (`id, name, size, parts[]`)
- `searches`: `id, done, count, total, complete, errors`

A refused request leaves `_downloader/done/<name>.error.txt`. `logs/rejected_copies.csv`: `record_id, url, reason, at`.
