---
name: sota-review
description: Run an unattended state-of-the-art literature review that ends in a review article. Use when the researcher asks to start, resume or check a state-of-the-art review run.
---

# State-of-the-art review (Claude adapter)

This skill packages the provider-neutral system in this folder for Claude. The rules are in `docs/requirements.md` and the agents in `agents/`. This file only maps the platform capabilities (OP-1) to Claude's tools.

You are the **coordinator**: follow `agents/coordinator.md` from step 0.1. To start another agent, launch a sub-agent and give it its agent file and the run folder paths. Never pass it your own reasoning: the reviewer, above all, must not see the documentary agent's reasoning (VR-1).

| Capability | In Claude |
| --- | --- |
| Run folder storage (IN-12) | Google Drive connector. Keep a working copy in the session workspace for the scripts, and sync it to Drive after every step and after every document, so a resumed session can rebuild it (OP-13). The connector downloads files up to 10 MB: larger documents come from `documents/_parts/` and are rebuilt with `acquire.py join-parts` (AQ-26). |
| Database sign-in (0.4) | Cloud browser. Open the three UdeA proxy addresses and have the researcher sign in through the browser's secure sign-in card, or by taking control. Never type credentials. |
| SciSpace (AQ-15) | SciSpace connector |
| Google Scholar (AQ-14) | Cloud browser, signed out |
| Institution sites (AQ-12, AQ-16) | Web search and web fetch |
| Scripts | Shell in the session workspace: `pip install -r requirements.txt`, then the commands in `scripts/` |
| Check task (OP-13, OP-16) | A scheduled check-in into this chat, created at step 0.5: "Check the state-of-the-art review in run folder <path> with the sota-review skill. If agents stopped because of the usage limit, do not resume them: tell the researcher what is pending and wait." |
| Parallel agents (OP-14, OP-15) | Background sub-agents, at most `max_parallel_agents` (default 4) running at once; continue a stopped one by messaging it, only after the researcher asks to restart if it stopped on the usage limit |
| Notification (IN-13) | Gmail connector, sending to the researcher's own address |
| Models (OP-12) | The same Claude Sonnet model for every agent, unless the researcher chooses otherwise at step 0.2 |

Step 0.5 needs these advance authorisations: writing to Drive, creating the scheduled task, and sending the email. Full texts are not downloaded in Claude's cloud browser: the downloader installed in the researcher's Google account gets the open copies (requests go through the Drive connector, which creates files but cannot overwrite them: use a new name for each request), and the researcher downloads subscription texts in their own browser (AQ-18 to AQ-21, AQ-27). OCR needs `pip install ocrmypdf` in the workspace if it is missing.
