# SCImago Journal Rank (SJR) data

`scimagojr_2025.csv`: SJR 2025 journal rank table downloaded from https://www.scimagojr.com/journalrank.php ("Download data") on 22 December 2026.

- Format: semicolon-separated, decimal comma, UTF-8 with BOM.
- Useful columns: `Title`, `Type`, `Issn` (comma-separated, without hyphens), `SJR`, `SJR Best Quartile` (Q1 to Q4), `Categories` (each with its quartile).
- Use: journal quartile for RS-3 and RS-11; `scripts/sjr_lookup.py` uses the latest year in this folder. Match first by ISSN (without hyphens, any of the listed ISSNs), then by normalised journal title; journals not found are `unranked`.
- Source and licence: SCImago Lab, based on Scopus data. Cite SCImago when the data is reported. The site shows a bot check to scripted downloads, so the researcher downloads the file by hand once a year and replaces this file (name `scimagojr_<year>.csv`).
