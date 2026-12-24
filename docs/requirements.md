# Requirements: Multi-Agent System for State-of-the-Art Review (v4.2)

23 December 2026 · Pablo Andrés Maya

Reader: an AI (or developer) that will build and run the system. Version 4.2 (23 December 2026) replaces the download notebook with a downloader installed once in the researcher’s Google account, so a review can be started and followed from a phone (AQ-18, AQ-19, AQ-21, AQ-25 to AQ-28), and searches the open indexes with it (AQ-29). Version 4.1 adds to v4 (20 December 2026) a second attempt after a block and a full open-access check (AQ-20, AQ-28) and the SJR table kept in the repository (RS-11). Version 4 replaced v3 of 19 December 2026, after the first full run (topic "Digital product passport", 19–20 December 2026). The changes: one run of the download notebook, every inbox file accounted for, files made readable and transferable (AQ-18 to AQ-22, AQ-25 to AQ-27); reading from clean body text and parallel reading with saved progress (RD-2, RD-7, RD-8, RD-9, EV-3); a usage budget, at most 4 agents at a time and a pause that waits for the researcher (IN-16, IN-17, OP-13 to OP-16); quartiles from the SJR table and complete APA data (RS-11, RS-12). “Must” marks a mandatory requirement. Items marked **\[D\]** are defaults: the human researcher confirms or changes them in the pre-run form (section 3), so the run never stops to ask. Requirement IDs (IN-1, AQ-1, ...) are stable and are used in logs and tests.

## 1. Purpose and scope

Build a system of AI agents, supervised by a human researcher, that produces a state-of-the-art review: it finds and collects sources, extracts verified verbatim evidence, answers the research questions and drafts a state-of-the-art review article. The system is general: it must work for any research topic, not for one field. The topic, questions, source scope and search settings are run-time inputs: they must not be hard-coded.

In scope:

- Searching ScienceDirect, Scopus and Springer Nature Link through the UdeA remote-access proxy, plus open Google Scholar and SciSpace, and selecting the documents to download.
- Downloading the selected documents: open-access copies and public files automatically; subscription full texts by the human researcher in their own browser, from a ranked list the system prepares, after which the system recognises, renames and files them (AQ-18 to AQ-21).
- With scope (b), searching open websites for grey literature and technical documents and downloading the public files. The system decides which documents enter the corpus; the human researcher only downloads documents on the system’s list.
- Extracting and verifying evidence, answering the research questions and writing the paper.

Out of scope: submitting the paper, deciding the next research steps (the human researcher does this), and any access to sources that needs credentials other than the human researcher’s own sign-in at the start of a run.

## 2. Actors

The system has one human and seven agents; the coordinator is the only channel between agents.

| Actor | Responsibility | Must not |
| --- | --- | --- |
| Human researcher | Provides the inputs, signs in to the proxy at the start of a run, downloads by hand the subscription full texts on the system’s list (AQ-19), makes the final judgement on the evidence, answers and paper, and decides next steps. | - |
| Coordinator agent | Collects inputs, passes them and intermediate results between agents, controls the workflow, saves progress, delivers the results. | Search, extract, edit or verify evidence; write answers or the paper; perform a content review. |
| Search agent | Runs the searches, screens titles and abstracts, ranks the documents to download, gets the open-access and public files, prepares the manual download list, records the search log. | Extract evidence; select documents outside the inputs’ scope. |
| Documentary agent | Reads the documents, extracts verbatim evidence, creates the evidence file and reading log, fixes or deletes rejected entries. | Verify its own entries; add evidence after verification starts. |
| Reviewer agent | Independently checks every entry against the source document. | Edit quotes or add evidence. |
| Researcher agent | Answers each research question from the accepted evidence, with a descriptive part and a discussion part. | Use evidence that is not accepted; present background knowledge as evidence; add or change evidence. |
| Writer agent | Writes the scientific paper from the answers, the evidence, the search log and the reading log; selects and formats the references. | Add findings not in the answers; cite a document outside the corpus as evidence; exceed 100 references. |
| Claim checker agent | Independently compares every cited statement of the answers with its quotes, and the article with the answers, before the documents are built; reports the corrections (WR-8). | Edit the answers or the article; add evidence; use background knowledge as support. |

The human researcher is a person; the researcher agent is an AI agent. Where this document says “researcher” alone, it means the human.

## 3. Inputs: the pre-run form

Everything the run needs from the human researcher is collected in one form before the run starts; after the hand-over at the end of step 1 (1.6) the run is autonomous and must never wait for an answer.

### 3.1 Required inputs

| ID | Input | Allowed values |
| --- | --- | --- |
| IN-1 | General topic | Free text. |
| IN-2 | Research questions | One or more. The coordinator numbers them Q1, Q2, ... |
| IN-3 | Source scope | (a) Scientific literature only: journal articles, conference papers, book chapters. (b) Scientific plus grey literature and technical documents: white papers, technical and institutional reports, standards, policy documents. |
| IN-4 | Sources to search | All of these unless the researcher excludes one: ScienceDirect, Scopus and Springer Nature Link through the UdeA proxy; Google Scholar (open access only); SciSpace (through its connector); arXiv, OpenAlex and Crossref (open indexes, through the downloader, AQ-29); with scope (b), also the open websites in IN-10. |
| IN-5 | Search terms | Keywords or search strings. If none are given, the search agent drafts them from IN-1 and IN-2 and they are approved in step 0.2. |
| IN-6 | Download permission | An explicit statement that the system may download documents from ScienceDirect, Scopus and Springer Nature Link through the UdeA proxy, open-access files found through Google Scholar and SciSpace, and public files from open websites with scope (b), for this run. |
| IN-7 | Time window | First and last publication year covered by the review, e.g. 2015 to 2025. The coordinator must ask for it explicitly at step 0.1; there is no default. It is applied as a filter in every search (AQ-5) and reported in the methodology. |

### 3.2 Defaults to confirm or change

| ID | Setting | Default \[D\] |
| --- | --- | --- |
| IN-8 | Document languages | English and Spanish |
| IN-9 | Maximum full-text downloads | 100 (some of them may finally not be cited, RS-10) |
| IN-10 | Grey literature sources, scope (b) only | At least 10 institutions and organisations identified by web search for the topic (AQ-16) and confirmed in step 0.2 |
| IN-11 | Citation style | APA 7th edition |
| IN-12 | Run folder location | A new subfolder per run in the researcher’s Google Drive |
| IN-13 | End-of-run notification | Email to the researcher |
| IN-14 | Review answers before the paper | No: the writer agent starts without waiting |
| IN-15 | Maximum article length | 30 pages without references (Word, single spacing, 12-point font), tables and figures included |
| IN-16 | Agents working at the same time | 4 (OP-15) |
| IN-17 | Usage window of the account, in sub-agent tokens per 5 hours | 1,500,000, a rough calibration from the first run; the platform's real limit is not visible to the system (OP-15) |

### 3.3 Steps 0 and 1: everything that needs the researcher

Steps 0 and 1 are the only steps that need the researcher. Every operation that requires the researcher’s presence, sign-in, permission, approval or own browser must happen in them, and no later step may require any of them. In step 1 the researcher is needed only for the downloads by hand (1.4); the searching and screening run on their own. The researcher leaves after the hand-over (1.6); the next morning the results are in the run folder.

- **0.1 Form.** The coordinator asks for every input in 3.1 and shows the settings in 3.2. Nothing else may start.
- **0.2 Proposals and confirmation.** The search agent drafts the search strings and, with scope (b), the list of institutions (AQ-16). The coordinator repeats back all inputs, settings, search strings, institutions and the models chosen (OP-12), and waits for the researcher’s explicit confirmation. The search strings are confirmed as drafts here and finally after the hit check (0.4).
- **0.3 Connections.** The coordinator checks every connection the run will use, and the researcher connects or re-authorises any that fails: Google Drive (run folder, IN-12), SciSpace (AQ-15), the email account for the notification (IN-13) and, if the platform loads the system from it, GitHub (OP-10).
- **0.4 Database sign-in and hit check.** The coordinator opens the UdeA proxy pages for ScienceDirect, Scopus and Springer Nature Link (AQ-1) in its browser, and the researcher signs in personally (OP-4). The search agent then runs each draft search string once in its source, with the time window, and shows the number of hits per source, with the first titles as a sample. The researcher approves the strings or changes them; a changed string is counted again. Only approved strings are used in step 1, and the counts are logged (AQ-5). The coordinator then reports the usage estimate (OP-15): how many usage windows steps 2 to 9 are expected to need at IN-16 agents at a time, so the researcher knows in advance whether the run will pause.
- **0.5 Permissions.** The researcher gives the download permission (IN-6) and authorises in advance, in the platform, every action the run will take unattended: tool use without approval prompts, writing to the run folder, creating the check task (OP-13) and sending the end-of-run email.
- **0.6 Readiness check.** The coordinator runs the checks below and reports each result. A failed check is fixed with the researcher present, or the researcher decides to drop that source, and the decision is recorded. When every check passes, step 1 starts.

| Check | Test that must pass |
| --- | --- |
| Run folder | Create the run folder in Google Drive, write a test file and read it back. |
| Proxy databases | Open each database through the proxy and run a test search; confirm one known article shows its full text (AQ-3). |
| Downloader | `SOTA reviews/_downloader/status.json` shows a run in the last 20 minutes, and the inbox folder exists (AQ-18, AQ-27) |
| SciSpace | A test query returns results. |
| Google Scholar | A test query returns results without a block or CAPTCHA. |
| Email | The notification account is connected and authorised to send. |
| Check task | The check task exists in the platform’s scheduler (OP-13). |
| Permissions | No action planned for steps 1 to 10 needs an approval that has not been given. |
| System version | The version of the system in use is recorded in run\_config.json. |

Step 1, acquisition (section 5). The researcher stays reachable, but is needed only in 1.3 to 1.6:

- **1.1 Search and screening.** The researcher exports the database results to the shared inbox, starting from the library entry point (AQ-24); the search agent merges them, removes duplicates and screens titles and abstracts (AQ-5, AQ-6, AQ-8). Unattended; the researcher may step away.
- **1.2 Ranking.** A script ranks the included records and marks at most IN-9 of them to download (AQ-17). After the first automatic request, the search agent checks open-access routes 5 and 6 for the records it did not obtain (AQ-28).
- **1.3 Automatic downloads.** The coordinator leaves a request in the storage; the downloader finds it and gets the open-access copies and the public files of the institutions (AQ-18, AQ-27). The researcher starts nothing. The coordinator checks and files what arrives, asks again for any copy that was the wrong document, and gives the researcher the manual list (AQ-19).
- **1.4 Downloads by hand.** The researcher downloads, in their own browser and signed in to UdeA, the documents of the list they choose, top of the list first, and sends the files to the shared inbox folder (AQ-21).
- **1.5 Intake.** The researcher says in the chat that the files are sent. The coordinator recognises, renames, files and prepares each one (AQ-21, AQ-26) and reports every file, recognised or not (AQ-25). It can be repeated as often as the researcher sends files, until the close.
- **1.6 Close and hand-over.** The coordinator closes the acquisition: every record still to download becomes not retrieved, and the bibliography is rebuilt (AQ-22). It rebuilds any file transferred in parts (AQ-26), assigns the quartiles (RS-11), checks that every document in `documents/` has its bibliography row, reports the counts and the updated usage estimate (OP-15), and tells the researcher they can leave. From here the run is autonomous, except for the pause of OP-16.

## 4. Workflow

After step 1 the run is autonomous: it moves from acquisition to evidence, then to answers and the paper, and the evidence can only shrink after it is first verified.

![Review workflow: evidence is closed once verified; only accepted entries move on](workflow.png)

| Step | From / to | Action |
| --- | --- | --- |
| 0 | Researcher and coordinator | Form, confirmation, connections, database sign-in, permissions and readiness check (section 3.3). |
| 1 | Coordinator to search agent; researcher | Passes topic, questions, scope, search strings and settings (IN-1 to IN-10). The search agent searches, screens and ranks; open-access and public files are downloaded automatically; the researcher downloads the subscription full texts on the list; the files are recognised and renamed; the acquisition is closed at hand-over (sections 3.3 and 5). Returns the documents, the search log, the screening and the bibliographic data with quartiles. Last step with the researcher present. |
| 2 | Coordinator to documentary agent | Passes topic, questions, scope and the corpus (the documents downloaded in step 1). The documentary agent reads (section 6) and extracts evidence (section 7), and returns the evidence tables and reading log. The evidence set is now closed (EV-8). |
| 3 | Coordinator to reviewer agent | Passes the questions, the entries (quote, document, page, question) and access to the corpus, but not the documentary agent’s reasoning. The reviewer returns a verdict and reason for every entry (section 8). |
| 4 | Coordinator | If nothing was rejected, goes to step 7. |
| 5 | Coordinator to documentary agent | Passes the rejected entries with their reasons. The documentary agent fixes or deletes each one (section 9) and returns the fixed entries and the list of deletions. |
| 6 | Coordinator to reviewer agent | Passes the fixed entries only, for a second and last verification. |
| 7 | Coordinator | Removes every entry that still fails, freezes the accepted evidence and marks questions with no entries as unanswered. This applies the verdicts mechanically; it is not a content review. |
| 8 | Coordinator to researcher agent | Passes the accepted evidence, reading log and bibliographic data. The researcher agent returns the answers (section 10); a script checks every cited entry ID (RA-8). |
| 9 | Coordinator to writer agent | Passes the answers, accepted evidence, search log, reading log and bibliographic data. The writer agent selects references (section 12) and returns the paper (section 11); a script checks the citations (WR-3). Then an independent claim checker agent compares every cited statement with its quotes, and the coordinator applies its corrections (WR-8). |
| 10 | Coordinator to researcher | Builds the deliverables (section 14), saves them to the run folder and sends the notification (IN-13). |

There is exactly one correction round (steps 5 and 6). The coordinator starts a step only when the previous step’s outputs are saved in the run folder (section 13.2), and saves progress at the end of every step (OP-8). If IN-14 is “yes”, the run stops after step 8 and step 9 starts when the researcher says so.

## 5. Acquisition requirements (search agent)

The search agent builds the document corpus from the databases and records every decision so the selection can be reported in the paper’s methodology.

| ID | Requirement |
| --- | --- |
| AQ-1 | Scientific literature behind paywalls is accessed only through the UdeA proxy. The researcher signs in personally at `https://login.udea.lookproxy.com/public/menu.htm`, which lists every database; these addresses open each one:<br>• ScienceDirect: `https://login.udea.lookproxy.com/login?url=https://www.sciencedirect.com`<br>• Scopus: `https://login.udea.lookproxy.com/login?url=https://www.scopus.com/home.url`<br>• Springer Nature Link: `https://login.udea.lookproxy.com/login?url=https://link.springer.com`<br>• IEEE Xplore: from the menu, after signing in |
| AQ-2 | The human researcher signs in personally, in the agent’s browser at step 0.4 and in their own browser at step 1.4. The system must never ask for, store or type the researcher’s credentials, including in the downloader and the fallback notebook. |
| AQ-3 | Before searching, the agent must confirm that each database shows institutional full-text access, and report any that does not. |
| AQ-4 | Scopus is the primary search index. ScienceDirect and Springer Nature Link are used to retrieve full texts and to run complementary searches. Google Scholar, SciSpace, arXiv, OpenAlex and Crossref are complementary searches and sources of open-access full texts. |
| AQ-5 | The agent must log every search: database, exact search string, filters, date run and number of hits, including the hit check of step 0.4. |
| AQ-6 | Screening has two stages: title and abstract against the topic, questions and scope (IN-3); then retrieval of the full text of the records selected to download (AQ-17 to AQ-22). Every excluded record gets a reason. |
| AQ-7 | For each included document the agent records the bibliographic data (authors, title, year, venue, DOI, document type) and, for journal articles, the journal’s quartile (section 12). |
| AQ-8 | Duplicates across databases are merged on DOI, or on title and year when there is no DOI. A preprint and its published version (same title, at most two years apart) are one record: the published one is kept, with the links to the free copy of the preprint. |
| AQ-9 | Usage must stay at the scale of a careful researcher working by hand: targeted searches and downloads limited to the selected documents, never bulk downloading. At most the number of full-text downloads set in IN-9, with pauses between automatic downloads. |
| AQ-10 | If the proxy session expires during searching, the agent stops using the databases, records which searches it could not run and continues with the records it has. It must not try to sign in again. |
| AQ-11 | Downloaded documents are saved with a stable file name (first author, year, short title) in the run folder (section 13.2). |
| AQ-12 | With scope (b), the agent also searches the open websites in IN-10 for grey literature and technical documents, downloads only publicly available files, and logs and screens them like database records (AQ-5, AQ-6). With scope (a), it does not. |
| AQ-13 | The system decides the corpus: the run’s documents/ folder holds only documents selected by the search agent (AQ-17), whoever downloaded them. A file the researcher sends that is not on the list is left out of the corpus (AQ-21). |
| AQ-14 | Google Scholar is used without signing in, only to find records and open-access full texts, with few and spaced queries. A paywalled record found there is retrieved through the proxy databases if they hold it, otherwise recorded as not retrieved. A CAPTCHA or block stops its use (13.3). |
| AQ-15 | SciSpace is used through an authorised integration (for example an MCP connector), connected once by the researcher in the platform’s settings before the first run (OP-11). The agents never ask for or use SciSpace credentials. It serves for searching and for open-access full texts. |
| AQ-16 | With scope (b), before step 0.2 the search agent uses web search to identify at least 10 institutions or organisations that publish reports or technical documents relevant to the topic and questions: international organisations, government agencies, standards bodies, research institutes, industry associations and NGOs. Each must have publicly available documents on the topic. For each it records name, type, country, website, publications page and the reason it is relevant. The researcher may add or remove institutions in step 0.2; if fewer than 10 qualify, the agent says why. |
| AQ-17 | Download priority, when more records are included than the limit in IN-9. (1) At screening, each included record gets a relevance level (high or medium) and tentative question tags (Q1, Q2, ...) from its title, abstract and keywords; the tags are estimates, not evidence. (2) Records are ranked by relevance level, then journal quartile (Q1 to Q4, unranked last), then citations per year since publication; conference papers and preprints have no quartile and are ranked among themselves by relevance and citations per year. (3) Places are shared by type: up to 10% for review articles; with scope (b), up to 20% for documents of the confirmed institutions, the only grey literature that enters (AC-17); the others in equal parts for journal articles, conference papers and preprints. Places a type cannot fill go to the other two, then to the ranking. (4) Safety net: if a question has fewer than 3 tagged documents among those selected, the lowest-ranked selections are swapped for the best-ranked records tagged with that question. (5) Records left out are logged as “included, not downloaded” and reported in the paper’s limitations. (6) The same rank orders the manual download list (AQ-19). |
| AQ-18 | Download routes, in this order. (1) Automatic: a legal open-access copy found by the routes of AQ-28, starting with Unpaywall and OpenAlex (their PDF links first, then their landing pages: repository, publisher open-access page or author version, searched for the PDF link they declare, such as `citation_pdf_url`), and, with scope (b), the public files of the confirmed institutions. These run in the **downloader** (`downloader/Code.gs`), a Google Apps Script that the researcher installs once in their own account, because the agent’s own workspace cannot reach those sites. It runs on Google’s servers with a timer, needs no credentials of any site, and does not depend on the researcher’s phone or browser being on. The Colab notebook (`colab/`) stays only as a fallback when the downloader is not installed. (2) By hand: subscription full texts are downloaded by the researcher personally, in their own browser, signed in to UdeA (step 1.4). The system does not download subscription full texts automatically: in the pilot of 19 December 2026, Springer Nature Link showed a bot check to automated browsers and ScienceDirect refused downloads to an automated agent, while the same downloads worked in the researcher’s own browser. |
| AQ-19 | Manual download list. After the automatic downloads, the coordinator writes `logs/manual_download_list.md` and `.csv` and gives the list to the researcher as a page that opens on a phone, with tappable links, in two groups, each in rank order (AQ-17): A, subscription documents, with a UdeA proxy link and a DOI link; B, documents whose free copy is listed but could not be obtained, with the direct links and what was tried (the researcher needs no sign-in for these). The list holds every document still missing, with no limit other than IN-9. It is rewritten after each intake. |
| AQ-30 | What is known of each publisher (tried on 23 December 2026; correct it when a run shows otherwise). **MDPI** (all open access): `www.mdpi.com` refuses the downloader, but it sends its own PDF links to `mdpi-res.com`, which answers it; the request puts that address first, built from the DOI (it worked in the two articles tried). If it refuses too, the document goes to the manual list. **IEEE:** the publisher’s page does not give the file to the downloader; when there is no open copy, the researcher downloads it signed in to the UdeA menu (AQ-1). **ACM:** `dl.acm.org` shows a bot check to the downloader and to the cloud browser, also with the researcher’s permission to try it; when there is no open copy elsewhere, it goes straight to the manual list. **Elsevier (ScienceDirect):** refuses the downloader; the researcher downloads through the UdeA link. |
| AQ-20 | Blocks are never worked around, but a first block is not final. A bot check, CAPTCHA, refusal or usage limit is logged, and **at least a second attempt** is made before the record goes to the manual list: after a pause of at least 60 seconds, with a fresh request, and by a different legitimate route when one exists (AQ-28). A publisher or site is dropped for the rest of the run only when the second attempt, on that record or on another record of the same publisher, is also blocked; one block never drops it. A second attempt repeats the same legitimate request; it is never a way round the check. The system never solves a CAPTCHA, never disguises itself as a person’s browser (its requests name the system and a contact email), and never uses unlicensed copies (such as shadow libraries). Each attempt is logged with its time and result in `logs/download_log.csv`. |
| AQ-21 | Intake of the files downloaded by hand. The researcher sends the PDFs, with any name, to one shared inbox folder in the storage (`SOTA reviews/_inbox`). As each file arrives, a script recognises it against the run’s list, in this order: publisher file name (ScienceDirect PII, Springer DOI suffix), DOI in the PDF metadata, DOI printed on the first page, title on the first pages (a short title contained in longer titles never captures them), any DOI on the first pages. A recognised file is renamed per AQ-11 and moved to `documents/`; title, authors and year missing from the record are filled from Crossref or the PDF metadata. A second copy of a document already in the run goes to `_inbox/already_in_study/`; a file not on the run’s list stays in the inbox (it may belong to another study). Every move is logged in `logs/download_log.csv`. |
| AQ-22 | Closing the acquisition. At hand-over (1.6) the coordinator, never the downloader or the notebook, closes the acquisition: every record still marked to download becomes “not retrieved”, with the reason, and `logs/bibliography.csv` is rebuilt from the downloaded records. Records not retrieved are counted in the PRISMA flow and reported in the paper’s limitations (WR-5). No document is added to the corpus after the close. |
| AQ-23 | Publisher terms, as decided by the researcher on 19 December 2026 for personal, non-commercial research: Elsevier subscription articles the researcher downloads legitimately may be analysed by the system; Springer Nature text-and-data-mining rights are assumed to be covered by the UdeA subscription. Downloaded full texts stay private in the researcher’s run folder and are never put in the repository (OP-10) or shared. |
| AQ-24 | Getting the records. Database records (with abstracts) come from export files the researcher makes in each database, starting from the library's normal entry point and using the database's current interface, and saves to the shared inbox. Through the UdeA proxy, Scopus's old results page (`/results/results.uri`) did not export or email (pilot, 19 December 2026); the current interface (`/pages/search/publications`) did. The agent does not build direct result addresses for the researcher, does not read hundreds of results page by page in the browser, and uses a database's email option only to the mailbox connected to the platform. Exports reach the system through the inbox, not by email. |
| AQ-25 | Every file the researcher sends is accounted for: recognised and filed, already in the study, or not recognised, with the reason, reported in the chat at each intake. The target is that every file the researcher downloaded from the list is recognised; one that is not is reported at once, not discovered later. |
| AQ-26 | Readable and transferable files. As each document is filed, the coordinator checks its text layer; a missing or garbled layer is replaced by OCR (English and Spanish) and logged in `logs/ocr_applied.csv` (RD-7). For a file over the limit of the storage connector (10 MB), the downloader adds numbered parts of the file next to it, both for its own downloads and for the files the researcher puts in the inbox; the coordinator joins them into the identical file. Google’s limit for one file is 50 MB; a larger one is reported. |
| AQ-27 | Nothing to start for each study. The downloader is installed once. Every 10 minutes it looks for requests; it works in short runs, saves its progress after every document and continues by itself, so a stop loses nothing. The coordinator can send further requests at any time before the close. If `status.json` shows no run in the last hour while a request waits, the coordinator tells the researcher and offers the fallback notebook. |
| AQ-28 | Open-access check before giving up. Before a record is put on the manual list or marked not retrieved, every legitimate open-access route is checked and recorded in `download_note`: (1) by DOI, in Unpaywall, OpenAlex, Semantic Scholar (which gives the arXiv version) and Europe PMC; (2) the publisher’s article page, when it declares open access (a Creative Commons licence or free-to-read mark); (3) in Crossref, the full-text links under a Creative Commons licence and the preprint or other version it relates to the DOI; (4) a title search in arXiv, OpenAlex, Semantic Scholar, Europe PMC (which includes PubMed Central), Crossref preprints, Zenodo, HAL, DOAJ and OSF, which also finds a preprint under another title when the authors agree; (5) the record’s page in SciSpace and Google Scholar (“All versions”); (6) institutional repositories, CORE and the authors’ own pages, found by title search. The downloader does routes 1 to 4. For grey literature it tries the file at the address, the PDF that page links to and any link the search agent left; a public page with no PDF is kept and converted. The search agent does routes 5 and 6 only for the records that the first request did not obtain, leaves the links in `oa_links` and the routes checked in `oa_checked`, and the coordinator sends a second request for them: the downloader tries those links first, and asks again the indexes that did not answer. A PDF that a public page links is filed only after the coordinator’s look, because pages also link other people’s papers. The coordinator checks each free copy against its record before it is filed: its title or DOI on the first pages, or, for a copy an index lists for that DOI, its authors and most of the title’s words. A copy with another title and the same authors that no index ties to the DOI is never accepted by script, because one group’s papers look alike: the coordinator compares its first page with the record’s abstract and decides. A copy that is another document is recorded and a new request asks for a different one. A route that could not be checked (an index not answering, a CAPTCHA) is written as such; it is never reported as “no open-access copy”. |
| AQ-29 | Searches in open indexes. The downloader also runs the approved strings in arXiv, OpenAlex and Crossref, each in its own syntax, with the years of IN-7, and returns every record with its abstract, not only those of the first page. Crossref has no Boolean search: only its 200 closest results are taken. A search that could not be completed is reported as partial, never as complete. Preprints count as scientific literature and are marked as not peer reviewed. The researcher does nothing for these searches; Scopus and ScienceDirect still come from export files (AQ-24). |

The screening counts (records found, duplicates removed, screened, excluded with reasons, included) must be kept so the writer agent can report them as a PRISMA-style flow.

## 6. Reading requirements (documentary agent)

Every document in the corpus must be read by the rules below and logged as actually read.

| ID | Requirement |
| --- | --- |
| RD-1 | The corpus is the documents in `documents/` when step 1 is closed (AQ-13, AQ-22). Every document must be processed and appear in the reading log; none may be skipped silently. |
| RD-2 | A document of fewer than 35 pages must be read in full. The page count is the total number of pages of the file, including references and appendices. “In full” means every page of the body and every appendix with content; the reference list is not read (RD-9). |
| RD-3 | For a document of 35 pages or more, the agent must first review the table of contents (or headings), abstract, introduction and conclusions. |
| RD-4 | It must then select the sections most relevant to each research question and read those sections in full. Keyword hits or isolated snippets do not count as reading. |
| RD-5 | If a long document has no identifiable structure, the agent must scan every page to delimit the relevant parts, then read those parts in full. The reading log records “no structure: full scan” and the page ranges read in full. |
| RD-6 | The reading log must record what was actually read, not what was planned. |
| RD-7 | Unreadable, empty, scanned-without-text or unsupported files must be logged with the problem and reported. A missing or garbled text layer is detected by a script, at filing (AQ-26) and again before reading; OCR is applied and every quote obtained that way is flagged; the reviewer verifies flagged quotes against the page image, not only the OCR text. |
| RD-8 | The system must handle collections and documents larger than one model context, processing one document or section at a time and saving progress, so that an interrupted run resumes without losing or duplicating work. Each quote is saved as soon as it is found and each document is marked done as soon as it is read (`reader.py`), so a reading agent that stops resumes at its next unfinished document. |
| RD-9 | The documentary agent reads clean body text produced by a script: running headers, footers and page numbers removed, end-of-line hyphenation joined, and the reference list left out (appendices after it are kept, with or without a heading). File page numbers are unchanged. The reading log records pages only skimmed in `problems`; a document is logged as `full` only if every body page was read. |

## 7. Evidence requirements

Evidence is only an exact quote from a corpus document, located by page.

| ID | Requirement |
| --- | --- |
| EV-1 | Evidence must be an actual textual quote from the document. A paraphrase, summary or translation must never stand in for the quote. |
| EV-2 | The quote must be copied character for character, in the original language. Only line breaks, end-of-line hyphenation, extra spaces and ligatures may be normalised; no ellipses or inserted words. |
| EV-3 | Every entry must identify the source document and page. Two page numbers are recorded: the file page (position in the PDF file, starting at 1), used for verification, and the printed page shown on the document, when it has one, used for citation in the article. A quote crossing a page break records both pages of each kind; it is matched with the running headers and footers between the pages removed. |
| EV-4 | Entries must be grouped in one table per research question. One quote may support several questions, as a separate entry in each. |
| EV-5 | The agent must not use model background knowledge as evidence. |
| EV-6 | A question with no supporting quote must be reported as such. Entries must never be invented to fill a table. |
| EV-7 | Each entry records the document type (journal article, conference paper, book chapter, white paper, technical report, other) so the researcher and writer agents can weigh and cite it. |
| EV-8 | The evidence set is closed when it is first sent to the reviewer. After that, no entry may be added by any agent. |
| EV-9 | A quote is checked against the PDF when it is saved (`reader.py add-quote`): one that is not on the cited page is refused, with the page where it is if it is elsewhere in the file. This does not replace the reviewer's check (VR-3). |

## 8. Verification (reviewer agent)

The reviewer checks every entry independently against its source document, once, and a second time only for fixed entries.

| ID | Requirement |
| --- | --- |
| VR-1 | The reviewer must work independently: it receives the questions, the entries and access to the source documents, but not the documentary agent’s reasoning. |
| VR-2 | It must verify every entry by opening the source document itself, not a text copy supplied by the documentary agent. |
| VR-3 | Check 1, quote: the exact quote is in the named document on the cited page. A script does this check: an exact text match on the cited file page under the EV-2 normalisation. If text extraction fails on that page, the reviewer inspects the page image. |
| VR-4 | Check 2, relevance: the quote answers the research question it is filed under. The reviewer judges it with its surrounding text (at least the paragraph before and after), so that a quote taken out of context fails. |
| VR-5 | Each check is recorded as pass or fail, with a reason for every fail. An entry is accepted only if both pass. |

## 9. Correction round (documentary agent)

A rejected entry can only be fixed or deleted, and a fixed entry is checked once more.

| ID | Requirement |
| --- | --- |
| CR-1 | For each rejected entry the documentary agent must choose one action: fix or delete. |
| CR-2 | A fix may only correct the same passage: its wording to match the source exactly, its page, its document, or the question it is filed under. The quote may be trimmed, or extended without a gap to the sentence next to it when the reviewer says it cannot be understood alone; the script refuses a quote that is another passage. A different passage is new evidence and is not allowed (EV-8). |
| CR-3 | No new entries are created in the correction round, including as replacements for deleted ones. |
| CR-4 | Fixed entries must pass both checks again. Accepted entries are not modified. |
| CR-5 | Entries that still fail after the second verification are removed. There is exactly one correction round. |
| CR-6 | If a question loses all its entries, it is reported as unanswered (EV-6). |

## 10. Answers to the research questions (researcher agent)

The researcher agent answers each question in two parts, built only on accepted evidence.

| ID | Requirement |
| --- | --- |
| RA-1 | The researcher agent starts only after the correction round is complete, and receives only the accepted entries, the reading log and the bibliographic data. |
| RA-2 | Each answer has a **descriptive part**: what the evidence says about the question, synthesised across documents (agreements, differences, trends over time, methods used, gaps). Every statement cites the entry IDs that support it (e.g. \[Q1-004, Q1-011\]). |
| RA-3 | Each answer has a **discussion part**: a deeper analysis that goes beyond the description, such as explanations for patterns, tensions between findings, links across questions, research gaps, and implications for the field and for practice. |
| RA-4 | In the discussion part, every claim must be either supported by cited entries or clearly marked as the agent’s interpretation. Background knowledge must never be presented as evidence. |
| RA-5 | The answer must weigh evidence by its source: it states when a point rests only on grey literature or on a single document, and notes the quality of the journals involved (section 12). |
| RA-6 | A question reported as unanswered (EV-6) gets no descriptive part. Its discussion part may only explain the gap and what kind of evidence would answer it. |
| RA-7 | The researcher agent must not add, edit or remove evidence entries. |
| RA-8 | A programmatic check confirms that every entry ID cited in the answers exists among the accepted entries; any that does not is reported and removed before the answers go to the writer agent. |

## 11. Scientific paper (writer agent)

The writer agent turns the answers into a state-of-the-art review article with eight fixed parts.

| Part | Content |
| --- | --- |
| Title | Specific to the topic and the review type. |
| Abstract | At most 250 words: aim, method, main findings, conclusion. |
| Keywords | 4 to 6 keywords. |
| Introduction | Context of the topic, why a state-of-the-art review is needed now, the research questions and the paper’s structure. |
| Methodology | Source scope (IN-3), databases and proxy access, search strings, filters, dates, screening criteria and counts as a PRISMA-style flow (AQ-5, AQ-6), reading rules (section 6), evidence extraction and verification (sections 7 to 9), and the quality and reference criteria (section 12). |
| Results | One subsection per research question, with its descriptive part and discussion part from section 10. |
| Conclusions | The main answers, the state of the art in brief, limitations of the review and future research lines. |
| References | Only documents in the corpus that support the paper; at most 100 (section 12). |

| ID | Requirement |
| --- | --- |
| WR-1 | The writer agent works only from the answers, the accepted evidence, the search log, the reading log and the bibliographic data. |
| WR-2 | The Results must not add findings that are not in the answers, nor drop the distinction between description and interpretation. |
| WR-3 | Every in-text citation must match an entry in the reference list, and every reference must be cited in the text. Checked programmatically. |
| WR-4 | Verbatim quotes may be used in the paper only as they appear in the accepted entries. |
| WR-5 | Limitations must state the source scope, the databases used, any documents that could not be retrieved (AQ-10) and the share of grey literature. |
| WR-6 | The article is written in English, with the eight parts above and no target-journal template. Citation style as confirmed in IN-11. |
| WR-7 | Length within IN-15. Target per part: abstract up to 250 words; 4 to 6 keywords; introduction about 1,000 words; methodology about 1,200 words with the PRISMA-style flow and the reference-mix table; results 1,500 to 2,000 words per research question (descriptive and discussion parts); conclusions about 800 words. With many questions, the results per question shrink so the total stays within IN-15. A script checks the page count of the final file before delivery. |
| WR-8 | Claim check. Before the documents are built, an independent claim checker agent reads every cited statement of the answers with the full quotes it cites, and compares the article with the answers. A statement wider than its evidence, or different in a number, baseline or condition, is replaced by a sentence the same quotes support; one with no support is deleted. No evidence is added. The totals go in the run report. |

## 12. Reference selection and source quality

The paper cites at most 100 references; when there are more candidates, the writer agent keeps a balanced mix of document types and, among journal articles, prefers higher quartiles.

| ID | Requirement |
| --- | --- |
| RS-1 | Candidates are the corpus documents that support at least one accepted entry cited in the answers. |
| RS-2 | The reference list has at most 100 entries, including any methodological references (at most 3, e.g. PRISMA). |
| RS-3 | Journal quality is the journal’s quartile (Q1 to Q4) in its subject category. Source: SCImago Journal Rank (SJR), year of publication (latest available year if newer); when a journal has several categories, use the one closest to the topic, or the best quartile if none is clearly closest. Journals without a quartile are “unranked”. |
| RS-4 | Protected references are kept first: a document that is the only support for a statement in the Results. If these alone exceed 100, the writer agent must stop and report to the human researcher instead of dropping any. |
| RS-5 | Mix: the remaining places are shared among the document types present among the candidates (journal articles, conference papers, book chapters and, with scope (b), white papers and technical documents) in proportion to their share of the candidates. Each type present keeps at least 5 places, or all its candidates if it has fewer. |
| RS-6 | Within journal articles, rank by quartile (Q1, then Q2, Q3, Q4, unranked), then by the number of accepted entries the document contributes, then by recency. |
| RS-7 | Within other types, rank by the number of accepted entries contributed, then by the issuing body’s standing (publisher, conference, organisation), then by recency. |
| RS-8 | When a reference is dropped, the statements it supported keep their other citations; any statement left with none is reported to the human researcher. |
| RS-9 | The methodology reports the final mix: number of references by document type and, for journal articles, by quartile. |
| RS-10 | Using downloaded documents as references is desirable but not required. A document is cited only if it supports a statement in the article; downloaded documents that yield no accepted evidence, or whose evidence is not used in the answers, are not cited and are not forced in. They remain in the reading log with “In references: no”. The 100-reference limit is a maximum, not a target. |
| RS-11 | The quartile is taken from the SJR table of the latest year kept in the repository (`data/scimago/scimagojr_<year>.csv`), matched first by ISSN, then by exact journal title (`sjr_lookup.py`). The researcher replaces the table once a year by hand, because the SJR site shows a bot check to scripted downloads. A table placed in the run folder (`logs/sjr.csv`) is used instead. How each journal was matched, and the table’s year, are logged in `logs/sjr_quartiles.csv`. |
| RS-12 | References are rendered in full APA 7: authors with initials, title in sentence case, journal with volume, issue and pages, and DOI or URL. Volume, issue, pages, ISSN and URL are recorded at screening or from Crossref (AQ-7). |

The researcher agent also uses the quartile and the document type when weighing evidence (RA-5); a quote is never rejected for coming from a lower quartile or from grey literature.

## 13. Operation

A run needs the human researcher only for steps 0 and 1, then completes in the cloud with their computer off, keeping all its state in one run folder.

### 13.1 Run rules

| ID | Requirement |
| --- | --- |
| OP-1 | The system is provider-agnostic: it runs on any AI agent platform that offers, in a cloud session that keeps running with the researcher’s computer off, (a) sub-agents with separate contexts, (b) web search, (c) a web browser in which a person can sign in themselves, (d) code execution for scripts, (e) file storage that persists across sessions, (f) a scheduler, and (g) integrations with external services. The builder packages the system in that platform’s format. The coordinator is the main session; the other agents are sub-agents with their own context, so the reviewer cannot see the documentary agent’s reasoning (VR-1). |
| OP-2 | Deterministic steps run as scripts, not model judgement: page counts, text extraction and OCR, quote matching (VR-3), citation-ID checks (RA-8, WR-3), duplicate merging (AQ-8), reference ranking (section 12) and building the output files. |
| OP-3 | The researcher starts each run from a chat, on any device. A run cannot be a scheduled task, because the proxy sign-in needs the researcher. |
| OP-4 | Sign-in happens in the agent’s cloud browser: the researcher types the credentials into a secure card or by taking control of the browser. The agents never ask for, see, store or type them. |
| OP-5 | After the hand-over (1.6) no step may wait for the researcher, except after a usage-limit stop (OP-16). Any open choice uses the confirmed settings (section 3) and is recorded in the run report. |
| OP-6 | All downloads happen in step 1, before the hand-over; none happen during the unattended part of the run. |
| OP-7 | Every file is written to the run folder (13.2), which persists after the session ends and is reachable from any device (IN-12). |
| OP-8 | Progress is saved in `state.json` after each document, each verification batch and each step. Saying “resume” in the run’s chat continues from the last saved point without repeating or duplicating work. |
| OP-9 | At the end, the coordinator writes the run report and sends the notification (IN-13) with a short summary and links to the deliverables. |
| OP-10 | The system’s instructions and scripts are kept in the platform the researcher uses, with a provider-neutral copy in a version-controlled repository (GitHub). The repository holds only the system; the files of each review live in its run folder in Google Drive (IN-12), never in the repository. |
| OP-11 | One-time setup before the first run: the researcher connects the SciSpace connector and the run-folder storage (IN-12) in the platform’s settings, and installs the system there. These connections persist across runs. |
| OP-12 | Models are not fixed in this document. When the system is built for a provider, the builder selects that provider’s model for each agent; by default every agent uses the same model: the provider’s current mid-tier general model, with tool use, a long context window and the ability to read PDF pages as images (VR-3). The choice is recorded in run\_config.json. The reviewer still runs as a separate sub-agent with its own context (VR-1). |
| OP-13 | A run has no fixed time limit. At step 0.5 the coordinator schedules a check task. If the run stops before step 10 because the session ended or was interrupted, the check task resumes it from the last saved point, reading run\_config.json and state.json from the run folder. A stop caused by the account's usage limit is handled by OP-16 instead: it is never resumed automatically. Steps 2 to 10 need no sign-in, so they can resume unattended. Step 1 is resumed with the researcher; if the run stopped after the hand-over, nothing in step 1 is repeated. The run report records each stop and resume with its time. |
| OP-14 | Reading and review run as parallel agents, each with its own batch of documents or entries and its own output files (`evidence/batches/`, `evidence/review/`); no two agents write the same file. The coordinator splits the work by body pages (`reader.py batches`, `review.py batches`) and merges it with scripts (`reader.py merge`, `review.py apply`), which number the entries and check that every document and entry is accounted for. |
| OP-15 | Usage budget. At most IN-16 agents work at the same time; the next batch starts when one finishes. Before step 1 ends, `plan_budget.py` estimates the sub-agent usage of steps 2 to 9 from the body pages and reports how many usage windows (IN-17) the run needs. The estimate and the actual stops go in the run report. |
| OP-16 | Usage limit reached. When an agent stops because the account's usage limit (5-hour or weekly) is reached, the coordinator starts no agent and resumes none. It records the stop in state.json, tells the researcher in the run's chat which work is pending and when the limit resets, and waits until the researcher asks to restart. Then it resumes the stopped agents from their saved progress (RD-8). This is the only point after the hand-over where the run waits for the researcher (OP-5). |

### 13.2 Run folder and files

One folder per run, named by date and topic (e.g. `2026-12-18_topic-short-name`). The agents exchange work only through these files.

| File | Written by (step) | Content |
| --- | --- | --- |
| `run_config.json` | Coordinator (0) | Confirmed inputs and settings, search strings, start time. |
| `state.json` | Coordinator (all) | Current step; status of each document (pending, in progress, done); last saved point. |
| `documents/` | Coordinator, from the downloader and the inbox (1) | Every downloaded document of the run, named per AQ-11 (AQ-13, AQ-21). |
| `logs/download_log.csv` | Coordinator (1) | One row per attempt, download, intake move and close (AQ-18, AQ-21, AQ-22). |
| `logs/manual_download_list.md` and `.csv` | Coordinator (1) | The documents still to download by hand, with links (AQ-19). |
| `SOTA reviews/_inbox/` (outside the run folder, shared by all runs) | Researcher (1.4) | PDFs downloaded by hand, waiting for intake (AQ-21). |
| `logs/search_log.csv` | Search agent (1) | One row per search (AQ-5) and the screening counts (AQ-6). |
| `logs/bibliography.csv` | Coordinator at the close (1.6) | One row per document: authors, title, year, venue, DOI, document type, quartile, origin. |
| `logs/screening.csv` | Search agent and coordinator (1) | One row per screened record: bibliographic data, link, decision, exclusion reason, relevance level, tentative question tags, rank, download status and route (AQ-17 to AQ-22). |
| `logs/reading_log.csv` | Documentary agent (2) | The reading log (14.2). |
| `evidence/entries.jsonl` | Documentary agent (2, 5) | One record per entry: entry ID, question ID, document, file page(s), printed page(s), verbatim quote, evidence statement, document type, quartile, status. |
| `evidence/verdicts.jsonl` | Reviewer agent (3, 6) | One record per check: entry ID, round, quote pass or fail, relevance pass or fail, reason. |
| `evidence/corrections.jsonl` | Documentary agent (5) | One record per rejected entry: action (fix or delete) and what changed. |
| `answers/answers.md` | Researcher agent (8) | Descriptive and discussion part per question. |
| `paper/` | Writer agent, claim checker agent (9) | The paper, the reference-selection record (RS-9) and the claim check, `claim_check.md` (WR-8). |
| `deliverables/` | Coordinator (10) | The files of section 14. |
| `run_report.md` | Coordinator (10) | Timings, counts per step, documents not retrieved or not readable, choices made under OP-5, problems. |
| `logs/acquisition_summary.json`, `logs/ocr_applied.csv` | Coordinator (1.6) | The counts at hand-over (AQ-25) and the OCR applied (RD-7). |
| `documents/_incoming/`, `logs/downloader/` | Downloader (1) | Files obtained, not yet checked, with parts of files over 10 MB (AQ-26); one result per request (AQ-27). |
| `logs/rejected_copies.csv` | Coordinator (1) | Copies that were another document, not to be fetched again (AQ-28). |
| `SOTA reviews/_downloader/` (outside the run folder, shared by all runs) | Coordinator, downloader | Requests waiting and done, and `status.json`, the last time the downloader ran (AQ-27). |
| `logs/sjr_quartiles.csv`, `logs/budget.json` | Coordinator (1.6) | Quartile per journal and how it was matched (RS-11); the usage estimate (OP-15). |
| `evidence/batches/`, `evidence/review/` | Documentary and reviewer agents (2, 3, 5, 6) | Each parallel agent's own batch files, merged by the coordinator (OP-14). |
| logs/institutions.csv | Search agent (0.2) | Scope (b) only: the confirmed institutions (AQ-16) and, after step 1, the documents found on each site. |

Entry status moves only forward: submitted, then accepted or rejected; a rejected entry becomes fixed or deleted; a fixed entry becomes accepted or removed. No other transition is allowed.

### 13.3 Failure handling

The run never stops to ask: each failure below has a fixed response, recorded in the run report.

| Situation | Required response |
| --- | --- |
| Proxy session expires during searching | Stop using the databases; record the searches not run; continue with the records found (AQ-10). Never try to sign in again. |
| A site shows a block, a bot check, a CAPTCHA or a usage limit | Log it and make a second attempt after a pause, by another legitimate route if there is one (AQ-20). Stop using that site only if the second attempt is also blocked; continue with the other sites; for a download, the record then goes to the manual list. Never attempt the CAPTCHA or disguise the system. |
| Full text not available | Full open-access check by all routes of AQ-28; then the manual list; if not downloaded by the close, not retrieved (AQ-22). |
| A file in the inbox is not recognised | Leave it in the inbox and tell the researcher in the chat; it is not part of the corpus (AQ-21). |
| File unreadable or scanned | Apply RD-7. |
| Session interrupted or context full | Resume from `state.json` (OP-8). |
| A question has no accepted evidence | Report it as unanswered (EV-6, RA-6). |
| Protected references exceed 100 (RS-4) | Deliver everything up to step 8, skip the paper, and report why. |
| Any other ambiguity | Apply the confirmed settings or the stricter rule, and record the choice. |
| Session ends or is interrupted | Save state; the check task resumes the run (OP-13). |
| Usage limit (5-hour or weekly) reached | Save state, tell the researcher, wait for their request to restart (OP-16). |
| A file over 10 MB, or with a garbled text layer | Apply AQ-26 and RD-7. |

The pilot of 19 December 2026 found that files downloaded in the agent’s cloud browser cannot reach the run folder and that publishers block automated subscription downloads; AQ-18 to AQ-22 are the result. Still to check in the next pilot: how long a UdeA proxy session stays active during searching.

The first full run (19–20 December 2026) found: the researcher was asked to run the notebook twice and some free copies reached the manual list (AQ-19, AQ-27); 9 of 38 hand-downloaded files were not recognised at first, because a short title matched inside longer ones (AQ-21, AQ-25); two files over 10 MB could not be brought into the agents' workspace (AQ-26); one PDF had a garbled text layer (RD-7); quote checks failed on soft hyphens and on page breaks with running headers, so some passages were avoided (EV-3); 16 agents in parallel exhausted the 5-hour and then the weekly usage limit, stopping the run for about 11 hours (OP-15, OP-16); the SJR website was not reachable from the agents' workspace (RS-11).

## 14. Deliverables

Each run delivers five outputs to the deliverables subfolder of its run folder (13.2).

| Deliverable | Content | Format |
| --- | --- | --- |
| Evidence workbook | One sheet per research question with the accepted entries; one sheet for the reading log; one sheet for the search and screening log. | Excel (.xlsx) |
| Answers | For each question, the descriptive part and the discussion part, with entry-ID citations. | Word (.docx) |
| Scientific paper | The eight parts of section 11, with at most 100 references. | Word (.docx) |
| Documents | The downloaded full texts, named per AQ-11. | Original files (PDF) |
| Run report | Counts per step, documents not retrieved or not readable, unanswered questions, choices made under OP-5, problems. | Markdown |

### 14.1 Evidence table (one per question)

| Column | Content |
| --- | --- |
| Entry ID | Unique and stable, e.g. Q1-001. |
| Evidence | Short statement of how the quote answers the question. It accompanies the quote and never replaces it. |
| Verbatim quote | Exact text from the document. |
| Document | File name, authors, title and year. |
| Document type | Per EV-7. |
| Journal quartile | Q1 to Q4 or unranked, for journal articles (RS-3). |
| Page | File page(s) and, when the document shows them, printed page(s) of the quote (EV-3). |

Only accepted entries appear in the delivered tables.

### 14.2 Reading log (one row per document)

| Column | Content |
| --- | --- |
| Document | File name. |
| Origin | Database or website the document came from. |
| Total pages | Page count. |
| Reading mode | Full, sections, or not readable. |
| Pages read | Page ranges actually read. |
| Section selection reason | Which sections were chosen and why (documents of 35 pages or more). |
| Yielded evidence | Yes or no, per question, based on the accepted entries. |
| In references | Yes or no, after reference selection (section 12). |
| Problems | Any reading or extraction issue. |

Working records of verdicts, reasons and correction actions are kept in the run folder for traceability but are not part of the delivered tables. Content is written in English; quotes stay in their original language.

## 15. Acceptance criteria

The build is accepted when a test run on a small corpus, with at least one document of fewer than 35 pages, one longer document, and a search of at least one database through the proxy, shows the following.

| ID | Requirement |
| --- | --- |
| AC-1 | The system asks for every input in section 3, including the source scope, before searching or reading anything. |
| AC-2 | The researcher’s credentials never appear in any log, file or message. |
| AC-3 | Every search is in the search log with its string, filters, date and hit count, and the screening counts add up. |
| AC-4 | Every file in the corpus has exactly one reading-log row. |
| AC-5 | Short documents show all pages read; long documents show the sections read and why. |
| AC-6 | Every delivered quote is found on its cited page by an automated check. |
| AC-7 | Deliberately planted errors (altered quote, wrong page, wrong document, irrelevant quote) are all rejected by the reviewer. |
| AC-8 | Only one correction round occurs; no entry is added after the first verification; no failing entry appears in the deliverable. |
| AC-9 | A question that the documents cannot answer is reported as unanswered, with no invented evidence. |
| AC-10 | Each answer has a descriptive part and a discussion part; every cited entry ID exists among the accepted entries. |
| AC-11 | The paper has all eight parts of section 11; every in-text citation is in the reference list and vice versa. |
| AC-12 | A test with more than 100 candidate references produces exactly 100 or fewer, keeps every protected reference, and follows the mix and quartile rules of section 12. |
| AC-13 | With scope (a), no grey literature or technical document appears in the evidence or the references. |
| AC-14 | An interrupted run, resumed, completes without repeating or duplicating work. |
| AC-15 | After the hand-over (1.6), the run reaches step 10 with no message waiting for the researcher. A proxy session made to expire during searching is handled without asking (AQ-10). |
| AC-16 | Every file of section 13.2 exists in the run folder, and every entry’s status history follows the allowed transitions. |
| AC-17 | A scope (b) run shows at least 10 institutions in step 0.2, each with its website and the reason it is relevant, and every grey-literature document in the corpus comes from a confirmed institution’s public site. |
| AC-18 | In a test inbox with a ScienceDirect file (`1-s2.0-<PII>-main.pdf`), a Springer file, a file renamed by the browser and a file from another study, the first three are recognised, renamed per AQ-11 and moved to `documents/`, and the fourth stays in the inbox. After the close, every record is downloaded or not retrieved, and the bibliography has one row per file in `documents/`. |
| AC-19 | No request made by the system disguises it as a person’s browser, and no step asks for or types a credential (AQ-2, AQ-20). |
| AC-20 | Every file sent to the inbox is reported as recognised, already in the study or not recognised, and a record titled with a short phrase does not capture papers whose longer titles contain it (AQ-21, AQ-25). |
| AC-21 | A file over the transfer limit arrives in parts and is rebuilt with the same page count; a file with a garbled text layer is detected and sent to OCR (AQ-26, RD-7). |
| AC-22 | A quote that crosses a page break with a running header between the halves, and a word split by a soft hyphen at a line end, both pass check 1 (EV-2, EV-3). |
| AC-23 | With a usage-limit stop simulated, no agent is resumed until the researcher asks; after the request, the stopped agents continue from their saved progress without duplicating entries (OP-16, RD-8). |
| AC-24 | Every record on the manual list or marked not retrieved because of a block shows a second attempt in `logs/download_log.csv`, on that record or on another record of the same publisher (AQ-20), and its `download_note` names each open-access route of AQ-28 that was tried. No publisher was dropped after a single block. |
| AC-25 | With no SJR table in the run folder, the quartiles come from the latest table in `data/scimago/`, and its year is logged (RS-11). |
| AC-26 | With a request in the storage and nobody acting, the downloader finishes it over as many timer runs as needed, repeats no request except the second attempt after a block, refuses a study folder outside `SOTA reviews`, and moves no file other than those of the inbox and of the study’s `_incoming` (AQ-20, AQ-27). |
| AC-27 | A copy that is another document is not filed, is not fetched again, and its record appears in the next request or on the manual list (AQ-28). |
| AC-28 | A preprint with another title is found by its authors; two different papers of one group on one topic are never exchanged without the coordinator’s look (AQ-28). |
| AC-29 | A search with more results than one page returns them all across several timer runs, without repeating a page; one that fails is marked partial (AQ-29). |
| AC-30 | The claim checker has judged every cited statement, its corrections are in the article, and the citation check passes again after them (WR-8). |
| AC-31 | An appendix after the reference list is given to the documentary agent, also when it has no “Appendix” heading or starts on the page where the references end (RD-9). |

## 16. Confirmed rules

Settings that change between runs are confirmed in the pre-run form (3.2). The human researcher confirmed every rule below on 18 December 2026 (acquisition on 19 December 2026); they are fixed for all runs and only change with a new version of the system.

| Area | Confirmed value | Where |
| --- | --- | --- |
| Acquisition | A separate search agent (confirmed); open access and public files automatic, subscription full texts downloaded by the researcher and taken in through the inbox, blocks never worked around (confirmed 19 December 2026) | Section 2, AQ-18 to AQ-23 |
| Reading | Read in full below 35 pages, counting all pages of the file (confirmed); scan every page of unstructured long documents, then read the relevant parts (confirmed); OCR with flagged quotes checked against the page image (confirmed) | RD-2, RD-5, RD-7 |
| Evidence | Normalise only line breaks, hyphenation, spaces and ligatures (confirmed); file page for verification plus printed page for citation (confirmed) | EV-2, EV-3 |
| Verification | Programmatic quote match; relevance judged with surrounding text (confirmed) | VR-3, VR-4 |
| Answers and paper | Programmatic citation checks; abstract up to 250 words; 4 to 6 keywords (confirmed) | RA-8, WR-3, section 11 |
| References | SJR quartile; up to 3 methodological references within the 100; at least 5 places per document type present (confirmed) | RS-2, RS-3, RS-5 |
| Outputs | Excel workbook; Word for answers and paper; working records kept in the run folder (confirmed) | Section 14 |
| Code | Provider-neutral copy of the system in GitHub; each review in its own Google Drive run folder (confirmed) | OP-10 |
| Operation (23 December 2026) | Downloader installed once in the researcher’s Google account in place of the notebook; the manual list holds every document still missing, without a limit (confirmed 23 December 2026) | AQ-18, AQ-19, AQ-27 |
| Operation (20 December 2026) | One run of the download notebook (replaced on 23 December 2026); at most 4 agents at a time; at a usage-limit stop the run tells the researcher and waits for their request to restart, never resuming on its own; no email at a pause; same model for all agents; no test run required before the next study (confirmed 20 December 2026) | AQ-27, IN-16, OP-15, OP-16, OP-12 |
| Reading (20 December 2026) | Clean body text without the reference list; quotes checked when saved (confirmed 20 December 2026) | RD-9, EV-9 |
