# Pre-run form (step 0.1)

The coordinator asks these questions before anything else and writes the answers to `run_config.json` (see `templates/run_config.example.json`). Required inputs have no default.

## Required (3.1)

| ID | Question to the researcher | Field |
| --- | --- | --- |
| IN-1 | What is the general topic of the review? | `topic` |
| IN-2 | What are the research questions? (one or more) | `questions` |
| IN-3 | Source scope: (a) scientific literature only, or (b) scientific plus grey literature and technical documents? | `scope` |
| IN-4 | Which sources should be searched? All by default: ScienceDirect, Scopus, Springer Nature Link (UdeA proxy), Google Scholar (open access), SciSpace; with (b) also institution websites. Exclude any? | `sources` |
| IN-5 | Do you have keywords or search strings? If not, the search agent drafts them for your approval. | `search_strings` |
| IN-6 | Do you authorise downloading documents from the UdeA proxy databases, open-access files found through Google Scholar and SciSpace, and (scope b) public files from institution websites, for this run? | `download_permission` |
| IN-7 | Time window: first and last publication year to cover (e.g. 2015 to 2025)? | `time_window` |

## Settings to confirm or change (3.2)

| ID | Setting | Default | Field |
| --- | --- | --- | --- |
| IN-8 | Document languages | English and Spanish | `languages` |
| IN-9 | Maximum full-text downloads | 100 | `max_downloads` |
| IN-10 | Grey-literature institutions (scope b) | At least 10, identified by web search and confirmed in step 0.2 | `institutions` |
| IN-11 | Citation style | APA 7th edition | `citation_style` |
| IN-12 | Run folder location | New subfolder per run in your Google Drive | `run_folder` |
| IN-13 | End-of-run notification | Email to you | `notify_email` |
| IN-14 | Review the answers before the article is written | No | `review_answers_first` |
| IN-15 | Maximum article length | 30 pages without references (Word, single spacing, 12 pt) | `max_pages` |
| IN-16 | Agents working at the same time | 4 | `max_parallel_agents` |
| IN-17 | Usage window of the account (sub-agent tokens per 5 hours, estimated) | 1,500,000 | `usage_window_tokens` |
| IN-18 | Documents asked of you by hand (subscription, or free but blocked) | 20; the rest are listed as optional | `max_manual_downloads` |

## Then

0.2 confirm the proposals, 0.3 connections, 0.4 database sign-in, hit check and the usage estimate, 0.5 permissions, 0.6 readiness check; then step 1: search and ranking (automatic), the automatic downloads (you start nothing), a short list for you to download and send to `SOTA reviews/_inbox`, and the hand-over (see `agents/coordinator.md`). If the account's usage limit is reached later, the run pauses, you are told, and it waits until you ask to restart.
