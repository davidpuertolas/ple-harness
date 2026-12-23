"""Solve, check, review, fix: Claude Code (headless) driven over the serve protocol.

The engine's built-in tools are off. It sees only tools_mcp.py, which acts on
the task container. This module owns what an engine run cannot guarantee by
itself: that an interrupted run is resumed, that deliverables exist and open,
that somebody with a clean context checks them, and that the task always ends
with a final message before the deadline.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import pathlib
import re
import sys
import tempfile
import time
import uuid

import engine_agy
import prompts
import taskbridge

HERE = pathlib.Path(__file__).resolve().parent
CLAUDE = os.environ.get("CLAUDE_BIN") or str(HERE / "node_modules" / ".bin" / "claude")
MODEL = os.environ.get("MODEL_NAME", "claude-opus-5-5")
EFFORT = os.environ.get("EFFORT", "max")
REVIEW_ROUNDS = int(os.environ.get("REVIEW_ROUNDS", "2"))
MAX_RUNS = int(os.environ.get("MAX_RUNS", "6"))  # attempts per step, resumes included
TOKEN_CAP = int(os.environ.get("TOKEN_CAP", "80000000"))  # the evaluator stops a task at 100M
STOP_BEFORE_SEC = 90
REVIEW_MIN_SEC = 1500  # no new review with less time than this
BACKOFF_SEC = float(os.environ.get("BACKOFF_SEC", "20"))
# A request the API refuses as invalid fails the same way again
PERMANENT = re.compile(r"\b(400|401|403)\b|invalid_request|authentication|credit balance", re.I)

# Runs in the task container: opens each listed deliverable as far as its tools allow.
CHECKER = r'''
import json, os, sys, zipfile
bad, seen = [], 0
try:
    rows = [r.strip() for r in open("/tmp/ple/deliverables.txt") if r.strip()]
except OSError:
    print(json.dumps({"listed": 0, "bad": ["/tmp/ple/deliverables.txt does not exist"]})); sys.exit()
for p in rows:
    seen += 1
    try:
        if not os.path.exists(p): bad.append(p + ": does not exist"); continue
        if os.path.isdir(p):
            if not os.listdir(p): bad.append(p + ": empty folder")
            continue
        if os.path.getsize(p) == 0: bad.append(p + ": empty file"); continue
        ext = p.lower().rsplit(".", 1)[-1]
        if ext in ("zip", "docx", "xlsx", "pptx"):
            with zipfile.ZipFile(p) as z:
                if z.testzip(): bad.append(p + ": corrupt archive")
                if not z.namelist(): bad.append(p + ": empty archive")
                for i in z.infolist():
                    if ext == "zip" and not i.is_dir() and i.file_size == 0:
                        bad.append(p + ": holds an empty file, " + i.filename)
        elif ext == "json": json.load(open(p))
        elif ext == "py": compile(open(p).read(), p, "exec")
        elif ext == "pdf" and open(p, "rb").read(5) != b"%PDF-": bad.append(p + ": not a PDF")
        elif ext == "ifc":
            try: import ifcopenshell
            except ImportError: ifcopenshell = None
            if ifcopenshell and not ifcopenshell.open(p).by_type("IfcProject"): bad.append(p + ": no IfcProject")
    except Exception as e:
        bad.append(p + ": " + type(e).__name__ + ": " + str(e)[:200])
print(json.dumps({"listed": seen, "bad": bad}))
'''

SURVEY = (
    "mkdir -p /tmp/ple; echo '# files'; find . -type f -not -path '*/.git/*' -printf '%s\\t%p\\n' 2>/dev/null"
    " | sort -k2 | head -250; echo '# tools'; for t in python3 pdftotext pdftoppm soffice node; do command -v $t; done;"
    " python3 -c \"import importlib.util as u; print('python:', [m for m in ('numpy','scipy','pandas','openpyxl','docx',"
    "'ezdxf','ifcopenshell','shapely','pymupdf','pypdf','ortools','matplotlib','PIL') if u.find_spec(m)])\"")


@dataclasses.dataclass
class Run:
    """What one engine process reported."""
    session: str
    text: str = ""          # the closing message; empty when the run did not reach one
    last_text: str = ""
    error: str = ""
    finished: bool = False
    pending_tool: bool = False
    seconds: float = 0
    resets_at: float = 0    # set when the provider refused on a usage window: when it opens again


class Engine:
    def __init__(self, session, relay, scratch, apps):
        self.s, self.relay, self.dir, self.apps = session, relay, scratch, apps
        self.tokens = 0
        self.model_calls = 0

    def config(self, read_only):
        path = self.dir / f"mcp-{'ro' if read_only else 'rw'}.json"
        path.write_text(json.dumps({"mcpServers": {"task": {
            "command": sys.executable, "args": [str(HERE / "tools_mcp.py")],
            "env": {"TASK_RELAY_URL": self.relay.url, "TASK_WORKDIR": self.s.workdir,
                    "TASK_APPS": json.dumps({a: self.relay.mcp_url(a) for a in self.apps}),
                    "TASK_READ_ONLY": "1" if read_only else "0"}}}}))
        return str(path)

    async def run(self, prompt, system, *, resume=None, read_only=False, stop_before=STOP_BEFORE_SEC):
        out = Run(session=resume or str(uuid.uuid4()))
        env = self.relay.env({
            **os.environ, "API_FORCE_IDLE_TIMEOUT": "0", "DISABLE_AUTOUPDATER": "1",
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "MCP_TOOL_TIMEOUT": "900000",
            "MCP_TIMEOUT": "60000", "ENABLE_TOOL_SEARCH": "false", "MAX_MCP_OUTPUT_TOKENS": "60000",
            # in evaluation the key works for the declared model alone
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": MODEL, "ANTHROPIC_SMALL_FAST_MODEL": MODEL})
        argv = [CLAUDE, "-p", "--model", MODEL, "--effort", EFFORT, "--output-format", "stream-json", "--verbose",
                "--tools", "", "--mcp-config", self.config(read_only), "--strict-mcp-config",
                "--allowedTools", "mcp__task", "--setting-sources", "", "--disable-slash-commands",
                "--system-prompt", system, *(["--resume", resume] if resume else ["--session-id", out.session])]
        usage, final, open_tools = {}, {}, set()

        async def on_line(line):
            e = json.loads(line)
            kind, msg = e.get("type"), e.get("message") or {}
            blocks = msg.get("content") if isinstance(msg.get("content"), list) else []
            if kind == "assistant":
                if msg.get("usage"):
                    usage[msg.get("id")] = msg["usage"]  # repeated once per content block
                for b in blocks:
                    if b.get("type") == "text" and b["text"].strip():
                        out.last_text = b["text"].strip()
                        await self.s.log(out.last_text[:3000])
                    elif b.get("type") == "tool_use":
                        open_tools.add(b["id"])
                        await self.s.log(f"[{b['name'].removeprefix('mcp__task__')}] {json.dumps(b['input'])[:1500]}")
            elif kind == "user":
                for b in blocks:
                    if b.get("type") == "tool_result":
                        open_tools.discard(b.get("tool_use_id"))
            elif kind == "rate_limit_event":
                info = e.get("rate_limit_info") or {}
                out.resets_at = float(info.get("resetsAt") or 0) if info.get("status") == "rejected" else 0
            elif kind == "result":
                final.update(e.get("usage") or {})
                out.finished = e.get("subtype") == "success" and not e.get("is_error")
                if out.finished:
                    out.text = str(e.get("result") or "").strip()
                else:
                    out.error = str(e.get("result") or e.get("errors") or e.get("subtype"))[:1000]

        start = time.monotonic()
        done = await taskbridge.run_process(argv, self.s, env=env, cwd=str(self.dir), stdin=prompt.encode(),
                                            on_line=on_line, stop_before_sec=stop_before, log_prefix="engine: ")
        out.seconds, out.pending_tool = time.monotonic() - start, bool(open_tools)
        if not out.finished and not out.error:
            out.error = "stopped by the time budget" if done.stopped else f"exit {done.code}: {done.stderr[-500:]}"
        # message events carry the count from the start of each reply, which misses most output
        # tokens: use the run's own total, and the partial counts only when a run was cut off
        for u in [final] if final.get("output_tokens") else usage.values():
            read, made = u.get("cache_read_input_tokens") or 0, u.get("output_tokens") or 0
            total = (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0) + read
            self.tokens += total + made
            await self.s.usage(MODEL, total, made, read)
        self.model_calls += len(usage)
        await self.s.log(json.dumps({"harness": "run", "seconds": round(out.seconds), "calls": len(usage),
                                     "tokens_total": self.tokens, "finished": out.finished, "error": out.error[:300]}))
        return out

    def spent(self, reserve):
        left = self.s.time_left()
        return self.tokens >= TOKEN_CAP or (left is not None and left < reserve)

    async def step(self, prompt, system, *, resume=None, **kw):
        """Runs until the engine closes its turn with a message, resuming runs cut short."""
        run = None
        for n in range(MAX_RUNS):
            run = await self.run(prompt, system, resume=resume, **kw)
            if run.finished and run.text and not run.pending_tool:
                return run
            if self.spent(STOP_BEFORE_SEC + 60) or (PERMANENT.search(run.error) and self.model_calls == 0):
                return run
            if run.last_text or run.finished:  # the conversation exists: continue it
                resume, prompt = run.session, prompts.RESUME
            wait = min(BACKOFF_SEC * 2 ** n, 300) if run.error else 0
            if run.resets_at:  # retrying earlier only burns the attempts
                wait = max(wait, run.resets_at - time.time() + 30)
                left = self.s.time_left()
                if left is not None and left < wait + REVIEW_MIN_SEC:
                    return run
                await self.s.log(json.dumps({"harness": "usage window closed", "wait": round(wait)}))
            await asyncio.sleep(wait)
        return run


class AgyEngine(Engine):
    """The same loop on Antigravity CLI, for the Gemini models."""

    def __init__(self, *a):
        super().__init__(*a)
        self.reported = {}  # conversation -> the usage agy last reported for it

    async def run(self, prompt, system, *, resume=None, read_only=False, stop_before=STOP_BEFORE_SEC):
        out = Run(session=resume or "")
        total, made, read, calls = await engine_agy.run(self, out, prompt, system, MODEL, EFFORT, resume, read_only,
                                                        stop_before)
        self.tokens += total + made
        self.model_calls += calls
        await self.s.usage(MODEL, total, made, read)
        await self.s.log(json.dumps({"harness": "run", "seconds": round(out.seconds), "calls": calls,
                                     "tokens_total": self.tokens, "finished": out.finished, "error": out.error[:300]}))
        return out


async def check_files(session):
    """Returns the problems found in the deliverables the engine listed."""
    await session.write_file("/tmp/ple/check.py", CHECKER)
    r = await session.exec("python3 /tmp/ple/check.py", 300)
    try:
        report = json.loads(r["output"].strip().splitlines()[-1])
    except (ValueError, IndexError):
        await session.log(f"file check did not run: {r.get('output', '')[:500]}")
        return []  # no Python in the image: nothing to report
    return report["bad"] or ([] if report["listed"] else ["/tmp/ple/deliverables.txt is empty"])


async def solve(session):
    started = time.monotonic()
    apps = [str(a["name"]) for a in session.mcp_servers]
    app_note = (f" The task also has applications ({', '.join(apps)}): find their tools with app_search and use them"
                " with app_call." if apps else "")
    left = session.time_left()
    fill = {"workdir": session.workdir, "apps": app_note, "minutes": int((left or 21600) // 60)}
    system, reviewer = prompts.SYSTEM.format(**fill), prompts.REVIEW_SYSTEM.format(**fill)
    survey = (await session.exec(SURVEY, 120)).get("output", "")

    with tempfile.TemporaryDirectory(prefix="ple-", dir=os.environ.get("HOME") or "/tmp",
                                     ignore_cleanup_errors=True) as scratch:
        async with taskbridge.Relay(session) as relay:
            eng = (AgyEngine if MODEL.startswith("gemini") else Engine)(session, relay, pathlib.Path(scratch), apps)

            def keep(run):
                if run.text or (run.last_text and not session.final_message):
                    session.final_message = run.text or run.last_text
                return run

            work = keep(await eng.step(f"{session.instruction}\n\n<container>\n{survey[:20000]}\n</container>", system))
            if not eng.model_calls:
                raise RuntimeError(f"the engine never reached its model: {work.error}")

            async def settle(ask=None):
                """Checks the listed deliverables; has the engine fix the ones missing or that do not open."""
                nonlocal work
                for _ in range(3):
                    if ask:
                        if eng.spent(300):
                            return
                        work = keep(await eng.step(ask, system, resume=work.session))
                    bad = await check_files(session)
                    await session.log(json.dumps({"harness": "files", "bad": bad}))
                    if not bad:
                        return
                    ask = prompts.CHECK.format(problems="\n".join(f"- {b}" for b in bad[:40]))

            await settle(prompts.LIST)
            for n in range(REVIEW_ROUNDS):
                if eng.spent(REVIEW_MIN_SEC):
                    break
                review = await eng.step(prompts.REVIEW.format(instruction=session.instruction,
                                                              summary=session.final_message),
                                        reviewer, read_only=True, stop_before=900)
                passed = re.search(r"VERDICT:\s*PASS\s*$", review.text)
                await session.log(json.dumps({"harness": "review", "round": n + 1, "passed": bool(passed),
                                              "chars": len(review.text)}))
                if passed or not review.text:
                    break
                work = keep(await eng.step(prompts.FIX.format(findings=review.text), system, resume=work.session))
                await settle()
            await session.log(json.dumps({"harness": "done", "seconds": round(time.monotonic() - started),
                                          "tokens": eng.tokens, "model_calls": eng.model_calls}))
    return session.final_message
