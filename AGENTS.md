# Entry point for any AI agent platform

This repository is a provider-agnostic multi-agent system that writes a state-of-the-art review article. To run it, read the files in this order:

1. `docs/requirements.md`: the requirements. They decide whenever another file disagrees.
2. `docs/data_formats.md`: every file the agents exchange.
3. `agents/coordinator.md`: you start as the coordinator. The coordinator starts the other agents as sub-agents, each with its own context and its own file:
   - `agents/search.md`
   - `agents/documentary.md`
   - `agents/reviewer.md`
   - `agents/researcher.md`
   - `agents/writer.md`
   - `agents/checker.md`
4. `templates/pre_run_form.md`: the questions for step 0.

## Platform requirements (OP-1)
The platform must run a cloud session that keeps going with the researcher's computer off, and must offer:
- sub-agents with separate contexts
- web search
- a browser in which the researcher signs in personally
- code execution (Python 3.11+)
- persistent file storage for the run folder
- a scheduler for the check task
- integrations for storage, email and SciSpace

Choose the provider's current mid-tier general model for every agent (OP-12). It must support tool use, a long context and reading PDF pages as images.

## Scripts
Python, in `scripts/`. Install the dependencies with `pip install -r requirements.txt`; the page check also needs LibreOffice, and OCR needs Tesseract with the `eng` and `spa` languages. Every script prints JSON and documents its usage in its header. Run `pytest tests/` to check them.

## Platform adapters
`platforms/<provider>/` holds the packaging for a specific platform. To support a new provider, add a folder there; never change the agent files or scripts for one provider.
