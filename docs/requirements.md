# Requirements: Multi-Agent System for State-of-the-Art Review (v2)

18 December 2026 · Pablo Andrés Maya

Reader: an AI (or developer) that will build and run the system. This version replaces the requirements of 14 December 2026. “Must” marks a mandatory requirement. Items marked **\[D\]** are defaults: the human researcher confirms or changes them in the pre-run form (section 3), so the run never stops to ask. Requirement IDs (IN-1, AQ-1, ...) are stable and are used in logs and tests.

## 1. Purpose and scope

Build a system of AI agents, supervised by a human researcher, that produces a state-of-the-art review: it finds and collects sources, extracts verified verbatim evidence, answers the research questions and drafts a state-of-the-art review article. The system is general: it must work for any research topic, not for one field. The topic, questions, source scope and search settings are run-time inputs: they must not be hard-coded.

In scope:

- Searching ScienceDirect, Scopus and Springer Nature Link through the UdeA remote-access proxy, plus open Google Scholar and SciSpace, and downloading the selected documents.
- With scope (b), searching open websites for grey literature and technical documents and downloading the public files. The system builds the document folder itself; the human researcher supplies no documents.
- Extracting and verifying evidence, answering the research questions and writing the paper.

Out of scope: submitting the paper, deciding the next research steps (the human researcher does this), and any access to sources that needs credentials other than the human researcher’s own sign-in at the start of a run.

## 2. Actors

The system has one human and six agents; the coordinator is the only channel between agents.

| Actor | Responsibility | Must not |
| --- | --- | --- |
| Human researcher | Provides the inputs, signs in to the proxy at the start of a run, makes the final judgement on the evidence, answers and paper, and decides next steps. | - |
| Coordinator agent | Collects inputs, passes them and intermediate results between agents, controls the workflow, saves progress, delivers the results. | Search, extract, edit or verify evidence; write answers or the paper; perform a content review. |
| Search agent | Runs the searches, screens titles and abstracts, downloads selected documents, records the search log. | Extract evidence; select documents outside the inputs’ scope. |
| Documentary agent | Reads the documents, extracts verbatim evidence, creates the evidence file and reading log, fixes or deletes rejected entries. | Verify its own entries; add evidence after verification starts. |
| Reviewer agent | Independently checks every entry against the source document. | Edit quotes or add evidence. |
| Researcher agent | Answers each research question from the accepted evidence, with a descriptive part and a discussion part. | Use evidence that is not accepted; present background knowledge as evidence; add or change evidence. |
| Writer agent | Writes the scientific paper from the answers, the evidence, the search log and the reading log; selects and formats the references. | Add findings not in the answers; cite a document outside the corpus as evidence; exceed 100 references. |

The human researcher is a person; the researcher agent is an AI agent. Where this document says “researcher” alone, it means the human.

## 3. Inputs: the pre-run form

Everything the run needs from the human researcher is collected in one form before the run starts; after the readiness check (step 0.6) the run is autonomous and must never wait for an answer.

### 3.1 Required inputs

| ID | Input | Allowed values |
| --- | --- | --- |
| IN-1 | General topic | Free text. |
| IN-2 | Research questions | One or more. The coordinator numbers them Q1, Q2, ... |
| IN-3 | Source scope | (a) Scientific literature only: journal articles, conference papers, book chapters. (b) Scientific plus grey literature and technical documents: white papers, technical and institutional reports, standards, policy documents. |
| IN-4 | Sources to search | All of these unless the researcher excludes one: ScienceDirect, Scopus and Springer Nature Link through the UdeA proxy; Google Scholar (open access only); SciSpace (through its connector); with scope (b), also the open websites in IN-10. |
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

### 3.3 Step 0: everything that needs the researcher

Step 0 is the only step that needs the researcher. Every operation that requires the researcher’s presence, sign-in, permission or approval must happen in step 0, and no later step may require any of them. The researcher leaves only when the readiness check (0.6) passes in full; the next morning the results are in the run folder.

- **0.1 Form.** The coordinator asks for every input in 3.1 and shows the settings in 3.2. Nothing else may start.
- **0.2 Proposals and confirmation.** The search agent drafts the search strings and, with scope (b), the list of institutions (AQ-16). The coordinator repeats back all inputs, settings, search strings, institutions and the models chosen (OP-12), and waits for the researcher’s explicit confirmation.
- **0.3 Connections.** The coordinator checks every connection the run will use, and the researcher connects or re-authorises any that fails: Google Drive (run folder, IN-12), SciSpace (AQ-15), the email account for the notification (IN-13) and, if the platform loads the system from it, GitHub (OP-10).
- **0.4 Database sign-in.** The coordinator opens the UdeA proxy pages for ScienceDirect, Scopus and Springer Nature Link (AQ-1) in its browser, and the researcher signs in personally (OP-4).
- **0.5 Permissions.** The researcher gives the download permission (IN-6) and authorises in advance, in the platform, every action the run will take unattended: tool use without approval prompts, writing to the run folder, creating the resume task (OP-13) and sending the end-of-run email.
- **0.6 Readiness check and hand-over.** The coordinator runs the checks below and reports each result. A failed check is fixed with the researcher present, or the researcher decides to drop that source, and the decision is recorded. When every check passes, the coordinator tells the researcher they can leave. From here the run is autonomous.

| Check | Test that must pass |
| --- | --- |
| Run folder | Create the run folder in Google Drive, write a test file and read it back. |
| Proxy databases | Open one known full-text article in each database and confirm the full text is visible (AQ-3). |
| SciSpace | A test query returns results. |
| Google Scholar | A test query returns results without a block or CAPTCHA. |
| Email | The notification account is connected and authorised to send. |
| Resume task | The resume task exists in the platform’s scheduler (OP-13). |
| Permissions | No action planned for steps 1 to 10 needs an approval that has not been given. |
| System version | The version of the system in use is recorded in run\_config.json. |

## 4. Workflow

After step 0 the run is autonomous: it moves from acquisition to evidence, then to answers and the paper, and the evidence can only shrink after it is first verified.

![Review workflow: evidence is closed once verified; only accepted entries move on](workflow.png)

| Step | From / to | Action |
| --- | --- | --- |
| 0 | Researcher and coordinator | Every operation that needs the researcher: form, confirmation, connections, database sign-in, permissions and readiness check (section 3.3). Last step with the researcher present. |
| 1 | Coordinator to search agent | Passes topic, questions, scope, search strings and settings (IN-1 to IN-10). The search agent searches, screens and downloads (section 5) and returns the downloaded documents, the search log and the bibliographic data with quartiles. |
| 2 | Coordinator to documentary agent | Passes topic, questions, scope and the corpus (the documents downloaded in step 1). The documentary agent reads (section 6) and extracts evidence (section 7), and returns the evidence tables and reading log. The evidence set is now closed (EV-8). |
| 3 | Coordinator to reviewer agent | Passes the questions, the entries (quote, document, page, question) and access to the corpus, but not the documentary agent’s reasoning. The reviewer returns a verdict and reason for every entry (section 8). |
| 4 | Coordinator | If nothing was rejected, goes to step 7. |
| 5 | Coordinator to documentary agent | Passes the rejected entries with their reasons. The documentary agent fixes or deletes each one (section 9) and returns the fixed entries and the list of deletions. |
| 6 | Coordinator to reviewer agent | Passes the fixed entries only, for a second and last verification. |
| 7 | Coordinator | Removes every entry that still fails, freezes the accepted evidence and marks questions with no entries as unanswered. This applies the verdicts mechanically; it is not a content review. |
| 8 | Coordinator to researcher agent | Passes the accepted evidence, reading log and bibliographic data. The researcher agent returns the answers (section 10); a script checks every cited entry ID (RA-8). |
| 9 | Coordinator to writer agent | Passes the answers, accepted evidence, search log, reading log and bibliographic data. The writer agent selects references (section 12) and returns the paper (section 11); a script checks the citations (WR-3). |
| 10 | Coordinator to researcher | Builds the deliverables (section 14), saves them to the run folder and sends the notification (IN-13). |

There is exactly one correction round (steps 5 and 6). The coordinator starts a step only when the previous step’s outputs are saved in the run folder (section 13.2), and saves progress at the end of every step (OP-8). If IN-14 is “yes”, the run stops after step 8 and step 9 starts when the researcher says so.

## 5. Acquisition requirements (search agent)

The search agent builds the document corpus from the databases and records every decision so the selection can be reported in the paper’s methodology.

| ID | Requirement |
| --- | --- |
| AQ-1 | Scientific literature behind paywalls is accessed only through these UdeA proxy addresses, exactly as written:<br>• ScienceDirect: `https://login.udea.lookproxy.com/login?url=https://www.sciencedirect.com`<br>• Scopus: `https://login.udea.lookproxy.com/login?url=https://www.scopus.com/home.url`<br>• Springer Nature Link: `https://login.udea.lookproxy.com/login?url=https://link.springer.com` |
| AQ-2 | The human researcher signs in personally at the start of the run. The system must never ask for, store or type the researcher’s credentials. |
| AQ-3 | Before searching, the agent must confirm that each database shows institutional full-text access, and report any that does not. |
| AQ-4 | Scopus is the primary search index. ScienceDirect and Springer Nature Link are used to retrieve full texts and to run complementary searches. Google Scholar and SciSpace are complementary searches and sources of open-access full texts. |
| AQ-5 | The agent must log every search: database, exact search string, filters, date run and number of hits. |
| AQ-6 | Screening has two stages: title and abstract against the topic, questions and scope (IN-3); then retrieval of the full text of included records. Every excluded record gets a reason. |
| AQ-7 | For each included document the agent records the bibliographic data (authors, title, year, venue, DOI, document type) and, for journal articles, the journal’s quartile (section 12). |
| AQ-8 | Duplicates across databases are merged on DOI, or on title and year when there is no DOI. |
| AQ-9 | Usage must stay at the scale of a careful researcher working by hand: targeted searches and downloads limited to the included documents, never bulk downloading. At most the number of full-text downloads set in IN-9, with pauses between downloads. |
| AQ-10 | If the proxy session expires, the agent stops using the databases, records which documents it could not retrieve and passes the rest on. It must not try to sign in again. |
| AQ-11 | Downloaded documents are saved with a stable file name (first author, year, short title) in the run folder (section 13.2). |
| AQ-12 | With scope (b), the agent also searches the open websites in IN-10 for grey literature and technical documents, downloads only publicly available files, and logs and screens them like database records (AQ-5, AQ-6). With scope (a), it does not. |
| AQ-13 | The agent builds the corpus folder itself: the run’s documents/ folder holds every included document and nothing else. The human researcher supplies no documents. |
| AQ-14 | Google Scholar is used without signing in, only to find records and open-access full texts, with few and spaced queries. A paywalled record found there is retrieved through the proxy databases if they hold it, otherwise recorded as not retrieved. A CAPTCHA or block stops its use (13.3). |
| AQ-15 | SciSpace is used through an authorised integration (for example an MCP connector), connected once by the researcher in the platform’s settings before the first run (OP-11). The agents never ask for or use SciSpace credentials. It serves for searching and for open-access full texts. |
| AQ-16 | With scope (b), before step 0.2 the search agent uses web search to identify at least 10 institutions or organisations that publish reports or technical documents relevant to the topic and questions: international organisations, government agencies, standards bodies, research institutes, industry associations and NGOs. Each must have publicly available documents on the topic. For each it records name, type, country, website, publications page and the reason it is relevant. The researcher may add or remove institutions in step 0.2; if fewer than 10 qualify, the agent says why. |
| AQ-17 | Download priority, when more records are included than the limit in IN-9. (1) At screening, each included record gets a relevance level (high or medium) and tentative question tags (Q1, Q2, ...) from its title, abstract and keywords; the tags are estimates, not evidence. (2) Records are ranked by relevance level, then journal quartile (Q1 to Q4, unranked last), then citations per year since publication. (3) Places are reserved by type: up to 10% for review articles and, with scope (b), 20% for grey literature; unused reserved places return to the ranking. (4) Safety net: if a question has fewer than 3 tagged documents among those selected, the lowest-ranked selections are swapped for the best-ranked records tagged with that question. (5) Records left out are logged as “included, not downloaded” and reported in the paper’s limitations. |

The screening counts (records found, duplicates removed, screened, excluded with reasons, included) must be kept so the writer agent can report them as a PRISMA-style flow.

## 6. Reading requirements (documentary agent)

Every document in the corpus must be read by the rules below and logged as actually read.

| ID | Requirement |
| --- | --- |
| RD-1 | The corpus is the documents downloaded in step 1 (AQ-13). Every document must be processed and appear in the reading log; none may be skipped silently. |
| RD-2 | A document of fewer than 35 pages must be read in full. The page count is the total number of pages of the file, including references and appendices. |
| RD-3 | For a document of 35 pages or more, the agent must first review the table of contents (or headings), abstract, introduction and conclusions. |
| RD-4 | It must then select the sections most relevant to each research question and read those sections in full. Keyword hits or isolated snippets do not count as reading. |
| RD-5 | If a long document has no identifiable structure, the agent must scan every page to delimit the relevant parts, then read those parts in full. The reading log records “no structure: full scan” and the page ranges read in full. |
| RD-6 | The reading log must record what was actually read, not what was planned. |
| RD-7 | Unreadable, empty, scanned-without-text or unsupported files must be logged with the problem and reported. Apply OCR to scanned pages and flag every quote obtained that way; the reviewer verifies flagged quotes against the page image, not only the OCR text. |
| RD-8 | The system must handle collections and documents larger than one model context, processing one document or section at a time and saving progress, so that an interrupted run resumes without losing or duplicating work. |

## 7. Evidence requirements

Evidence is only an exact quote from a corpus document, located by page.

| ID | Requirement |
| --- | --- |
| EV-1 | Evidence must be an actual textual quote from the document. A paraphrase, summary or translation must never stand in for the quote. |
| EV-2 | The quote must be copied character for character, in the original language. Only line breaks, end-of-line hyphenation, extra spaces and ligatures may be normalised; no ellipses or inserted words. |
| EV-3 | Every entry must identify the source document and page. Two page numbers are recorded: the file page (position in the PDF file, starting at 1), used for verification, and the printed page shown on the document, when it has one, used for citation in the article. A quote crossing a page break records both pages of each kind. |
| EV-4 | Entries must be grouped in one table per research question. One quote may support several questions, as a separate entry in each. |
| EV-5 | The agent must not use model background knowledge as evidence. |
| EV-6 | A question with no supporting quote must be reported as such. Entries must never be invented to fill a table. |
| EV-7 | Each entry records the document type (journal article, conference paper, book chapter, white paper, technical report, other) so the researcher and writer agents can weigh and cite it. |
| EV-8 | The evidence set is closed when it is first sent to the reviewer. After that, no entry may be added by any agent. |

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
| CR-2 | A fix may only correct the same passage: its wording to match the source exactly, its page, its document, or the question it is filed under. A different passage is new evidence and is not allowed (EV-8). |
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

The researcher agent also uses the quartile and the document type when weighing evidence (RA-5); a quote is never rejected for coming from a lower quartile or from grey literature.

## 13. Operation

A run needs the human researcher only for step 0, then completes in the cloud with their computer off, keeping all its state in one run folder.

### 13.1 Run rules

| ID | Requirement |
| --- | --- |
| OP-1 | The system is provider-agnostic: it runs on any AI agent platform that offers, in a cloud session that keeps running with the researcher’s computer off, (a) sub-agents with separate contexts, (b) web search, (c) a web browser in which a person can sign in themselves, (d) code execution for scripts, (e) file storage that persists across sessions, (f) a scheduler, and (g) integrations with external services. The builder packages the system in that platform’s format. The coordinator is the main session; the other agents are sub-agents with their own context, so the reviewer cannot see the documentary agent’s reasoning (VR-1). |
| OP-2 | Deterministic steps run as scripts, not model judgement: page counts, text extraction and OCR, quote matching (VR-3), citation-ID checks (RA-8, WR-3), duplicate merging (AQ-8), reference ranking (section 12) and building the output files. |
| OP-3 | The researcher starts each run from a chat, on any device. A run cannot be a scheduled task, because the proxy sign-in needs the researcher. |
| OP-4 | Sign-in happens in the agent’s cloud browser: the researcher types the credentials into a secure card or by taking control of the browser. The agents never ask for, see, store or type them. |
| OP-5 | After step 0 no step may wait for the researcher. Any open choice uses the confirmed settings (section 3) and is recorded in the run report. |
| OP-6 | All downloads happen in step 1, while the proxy session is active. |
| OP-7 | Every file is written to the run folder (13.2), which persists after the session ends and is reachable from any device (IN-12). |
| OP-8 | Progress is saved in `state.json` after each document, each verification batch and each step. Saying “resume” in the run’s chat continues from the last saved point without repeating or duplicating work. |
| OP-9 | At the end, the coordinator writes the run report and sends the notification (IN-13) with a short summary and links to the deliverables. |
| OP-10 | The system’s instructions and scripts are kept in the platform the researcher uses, with a provider-neutral copy in a version-controlled repository (GitHub). The repository holds only the system; the files of each review live in its run folder in Google Drive (IN-12), never in the repository. |
| OP-11 | One-time setup before the first run: the researcher connects the SciSpace connector and the run-folder storage (IN-12) in the platform’s settings, and installs the system there. These connections persist across runs. |
| OP-12 | Models are not fixed in this document. When the system is built for a provider, the builder selects that provider’s model for each agent; by default every agent uses the same model: the provider’s current mid-tier general model, with tool use, a long context window and the ability to read PDF pages as images (VR-3). The choice is recorded in run\_config.json. The reviewer still runs as a separate sub-agent with its own context (VR-1). |
| OP-13 | A run has no fixed time limit. At step 0.5 the coordinator schedules a resume task. If the run stops before step 10 (usage quota exhausted, session ended, any interruption), the resume task starts a new session after the quota renews, reads run\_config.json and state.json from the run folder, and continues from the last saved point. Steps 2 to 10 need no sign-in, so they can resume unattended. If step 1 was interrupted, the resume continues with the documents already downloaded (AQ-10). The run report records each stop and resume with its time. |

### 13.2 Run folder and files

One folder per run, named by date and topic (e.g. `2026-12-18_topic-short-name`). The agents exchange work only through these files.

| File | Written by (step) | Content |
| --- | --- | --- |
| `run_config.json` | Coordinator (0) | Confirmed inputs and settings, search strings, start time. |
| `state.json` | Coordinator (all) | Current step; status of each document (pending, in progress, done); last saved point. |
| `documents/` | Search agent (1) | Every included document, named per AQ-11 (AQ-13). |
| `logs/search_log.csv` | Search agent (1) | One row per search (AQ-5) and the screening counts (AQ-6). |
| `logs/bibliography.csv` | Search agent (1) | One row per document: authors, title, year, venue, DOI, document type, quartile, origin. |
| `logs/screening.csv` | Search agent (1) | One row per screened record: decision, exclusion reason, relevance level, tentative question tags, rank and download status (AQ-17). |
| `logs/reading_log.csv` | Documentary agent (2) | The reading log (14.2). |
| `evidence/entries.jsonl` | Documentary agent (2, 5) | One record per entry: entry ID, question ID, document, file page(s), printed page(s), verbatim quote, evidence statement, document type, quartile, status. |
| `evidence/verdicts.jsonl` | Reviewer agent (3, 6) | One record per check: entry ID, round, quote pass or fail, relevance pass or fail, reason. |
| `evidence/corrections.jsonl` | Documentary agent (5) | One record per rejected entry: action (fix or delete) and what changed. |
| `answers/answers.md` | Researcher agent (8) | Descriptive and discussion part per question. |
| `paper/` | Writer agent (9) | The paper and the reference-selection record (RS-9). |
| `deliverables/` | Coordinator (10) | The files of section 14. |
| `run_report.md` | Coordinator (10) | Timings, counts per step, documents not retrieved or not readable, choices made under OP-5, problems. |
| logs/institutions.csv | Search agent (0.2) | Scope (b) only: the confirmed institutions (AQ-16) and, after step 1, the documents found on each site. |

Entry status moves only forward: submitted, then accepted or rejected; a rejected entry becomes fixed or deleted; a fixed entry becomes accepted or removed. No other transition is allowed.

### 13.3 Failure handling

The run never stops to ask: each failure below has a fixed response, recorded in the run report.

| Situation | Required response |
| --- | --- |
| Proxy session expires | Stop using the databases; record the documents not retrieved; continue with what was downloaded (AQ-10). Never try to sign in again. |
| A database shows a block, a CAPTCHA or a usage limit | Stop using that database, log it, continue with the others. Never attempt the CAPTCHA. |
| Full text not available | Use an open-access version if one exists; otherwise record it as not retrieved. |
| File unreadable or scanned | Apply RD-7. |
| Session interrupted or context full | Resume from `state.json` (OP-8). |
| A question has no accepted evidence | Report it as unanswered (EV-6, RA-6). |
| Protected references exceed 100 (RS-4) | Deliver everything up to step 8, skip the paper, and report why. |
| Any other ambiguity | Apply the confirmed settings or the stricter rule, and record the choice. |
| Usage quota exhausted or session ends | Save state; the scheduled resume task continues the run (OP-13). |

Two points must be checked in a pilot run before the full build: that documents downloaded in the cloud browser through the proxy reach the scripts and the run folder, and how long a UdeA proxy session stays active.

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
| AC-15 | After step 0.6, the run reaches step 10 with no message waiting for the researcher, including when the proxy session is made to expire during step 1. |
| AC-16 | Every file of section 13.2 exists in the run folder, and every entry’s status history follows the allowed transitions. |
| AC-17 | A scope (b) run shows at least 10 institutions in step 0.2, each with its website and the reason it is relevant, and every grey-literature document in the corpus comes from a confirmed institution’s public site. |

## 16. Confirmed rules

Settings that change between runs are confirmed in the pre-run form (3.2). The human researcher confirmed every rule below on 18 December 2026; they are fixed for all runs and only change with a new version of the system.

| Area | Confirmed value | Where |
| --- | --- | --- |
| Acquisition | A separate search agent (confirmed) | Section 2 |
| Reading | Read in full below 35 pages, counting all pages of the file (confirmed); scan every page of unstructured long documents, then read the relevant parts (confirmed); OCR with flagged quotes checked against the page image (confirmed) | RD-2, RD-5, RD-7 |
| Evidence | Normalise only line breaks, hyphenation, spaces and ligatures (confirmed); file page for verification plus printed page for citation (confirmed) | EV-2, EV-3 |
| Verification | Programmatic quote match; relevance judged with surrounding text (confirmed) | VR-3, VR-4 |
| Answers and paper | Programmatic citation checks; abstract up to 250 words; 4 to 6 keywords (confirmed) | RA-8, WR-3, section 11 |
| References | SJR quartile; up to 3 methodological references within the 100; at least 5 places per document type present (confirmed) | RS-2, RS-3, RS-5 |
| Outputs | Excel workbook; Word for answers and paper; working records kept in the run folder (confirmed) | Section 14 |
| Code | Provider-neutral copy of the system in GitHub; each review in its own Google Drive run folder (confirmed) | OP-10 |
