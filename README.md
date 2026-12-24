# ple-harness

Claude Code (headless) as the engine, driven over the PLE serve protocol by a small orchestrator:

1. **Solve** with the engine's own tools switched off; `tools_mcp.py` is its only access to the task container.
2. **Resume** any run that stops before a closing message.
3. **Check files**: every deliverable listed must exist and open.
4. **Review** by a fresh session that has not seen the solver's reasoning, then **fix** what it can prove.

Test the plumbing (scripted model, no quality claim): `.venv/bin/python tests/test_loop.py`

Figures and their numbers: `docs/`, drawn by `docs/figures.py` from the saved runs.
