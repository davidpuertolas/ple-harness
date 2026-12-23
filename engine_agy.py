"""Antigravity CLI (`agy`) as the engine, for the Gemini models. Same contract as harness.Engine.

In evaluation it reads GEMINI_API_KEY and GOOGLE_GEMINI_BASE_URL. AGY_LOGIN_HOME, set for local runs only, points at the
home of a signed-in `agy` instead. How agy is configured follows the kit's agy-gemini sample (Apache-2.0).
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import os
import pathlib
import re
import signal
import time

import taskbridge

AGY = os.environ.get("AGY_BIN") or "/opt/harness/bin/agy"
LOGIN_HOME = os.environ.get("AGY_LOGIN_HOME")
STALL_SEC = 2400  # agy prints every step: this long without one is a hung call
META = {"step_index", "step_type", "state", "tool_name", "conversation_id", "timestamp"}
TOOLS = ("bash", "read", "view", "app_search", "app_call")
WRITE_TOOLS = ("write", "edit")
SETTINGS = {"toolPermission": "always-proceed", "artifactReviewPolicy": "always-proceed", "allowNonWorkspaceAccess": True,
            "enableTelemetry": False, "useG1Credits": False, "showFeedbackSurvey": False, "showTips": False,
            "notifications": False}
RESET = re.compile(r"reset\w*\s+(?:after|in)\s+((?:\d+(?:\.\d+)?\s*[hms]\w*\s*)+)", re.I)


def model_id(model, effort):
    if os.environ.get("AGY_MODEL"):
        return os.environ["AGY_MODEL"]
    top = "xhigh" if re.search("neon|hydrogen", model) else "high"  # the most each model takes
    return f"{model.removesuffix('-preview')}-{top if effort in ('max', 'xhigh') else effort}"


def reset_time(text):
    m = RESET.search(text)
    if not m:
        return 0
    unit = {"h": 3600, "m": 60, "s": 1}
    return time.time() + sum(float(n) * unit[u.lower()] for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*([hms])", m[1], re.I))


def prepare(eng, system, read_only):
    """One home per role, so the reviewer starts without the solver's history."""
    home = eng.dir / ("agy-ro" if read_only else "agy-rw")
    config, state = home / ".gemini/config", home / ".gemini/antigravity-cli"
    for d in (config / "agents", state, home / "workspace"):
        d.mkdir(parents=True, exist_ok=True)
    server = json.loads(pathlib.Path(eng.config(read_only)).read_text())["mcpServers"]["task"]
    names = TOOLS if read_only else TOOLS + WRITE_TOOLS
    (config / "mcp_config.json").write_text(json.dumps(
        {"mcpServers": {"task": {**server, "tools": {n: {"eager": True} for n in names}}}}))
    (config / "agents/task-agent.md").write_text(
        "---\nname: task-agent\ndescription: Works an engineering task in a remote Linux container.\ntools: []\n---\n\n"
        "The task's files are in a remote container; your local workspace is empty. Act only through the `task` server's "
        "tools: `mcp_task_bash`, `mcp_task_read` and so on (named `bash`, `read`, ... below).\n\n" + system)
    settings = dict(SETTINGS)
    if LOGIN_HOME:
        token = state / "antigravity-oauth-token"
        if not token.exists():
            token.symlink_to(pathlib.Path(LOGIN_HOME) / ".gemini/antigravity-cli/antigravity-oauth-token")
    else:
        settings["modelProvider"] = "gemini"
    (state / "settings.json").write_text(json.dumps(settings))
    return home


async def run(eng, out, prompt, system, model, effort, resume, read_only, stop_before):
    """Runs agy once, filling `out` (harness.Run)."""
    home = prepare(eng, system, read_only)
    pidfile, seen = home / "agy.pid", {"at": time.monotonic(), "stalled": False, "calls": 0}
    texts, active, usage = {}, set(), {}
    message = json.dumps({"event": "user", "message": {"role": "user", "content": prompt}}) + "\n"
    argv = ["/bin/sh", "-c", 'echo $$ > "$AGY_PID"; exec "$0" "$@"', AGY, "--input-format", "stream-json", "-p=",
            "--agent", "task-agent", "--model", model_id(model, effort), "--output-format", "stream-json",
            "--dangerously-skip-permissions", *(["--conversation", resume] if resume else [])]
    env = eng.relay.env({**os.environ, "HOME": str(home), "AGY_PID": str(pidfile), "AGY_CLI_DISABLE_AUTO_UPDATE": "true"})

    async def on_line(line):
        seen["at"] = time.monotonic()
        try:
            e = json.loads(line)
        except ValueError:
            return
        step = e.get("step_update") if isinstance(e.get("step_update"), dict) else {}
        kind, state, i = step.get("step_type"), step.get("state"), step.get("step_index", 0)
        if e.get("event") == "init":
            out.session = e.get("conversation_id") or out.session
        elif kind == "agent_response":
            texts[i] = texts.get(i, "") + str(step.get("text_delta") or "")
            if state == "DONE":
                seen["calls"] += 1
                if texts[i].strip():
                    out.last_text = texts[i].strip()
                    await eng.s.log(out.last_text[:3000])
        elif kind == "tool":
            if state == "DONE":
                active.discard(i)
            elif i not in active:
                active.add(i)
                await eng.s.log(f"[{step.get('tool_name')}] {json.dumps({k: v for k, v in step.items() if k not in META})[:1500]}")
        elif kind == "error_message":
            await eng.s.log("agy error: " + json.dumps(step)[:600])
        elif e.get("event") == "result":
            r = e.get("result") if isinstance(e.get("result"), dict) else {}
            usage.update(r.get("usage") or {})
            out.finished = r.get("status") != "ERROR"
            if out.finished:
                out.text = str(r.get("response") or "").strip() or out.last_text
                first, _, rest = out.text.partition("\n")  # agy may echo its finish tool's arguments
                if first.startswith("{") and '"toolAction"' in first:
                    out.text = rest.strip()
            else:
                out.error = str(r.get("error") or "agy ended with an error")[:1000]
                out.resets_at = reset_time(out.error)

    async def watch():
        while True:
            await asyncio.sleep(30)
            if time.monotonic() - seen["at"] > STALL_SEC:
                seen["stalled"] = True
                with contextlib.suppress(OSError, ValueError):
                    pid = int(pidfile.read_text())
                    os.killpg(pid, signal.SIGTERM)
                    await asyncio.sleep(10)
                    os.killpg(pid, signal.SIGKILL)
                return

    start, watcher = time.monotonic(), asyncio.create_task(watch())
    try:
        done = await taskbridge.run_process(argv, eng.s, env=env, cwd=str(home / "workspace"), stdin=message.encode(),
                                            on_line=on_line, stop_before_sec=stop_before, log_prefix="agy: ")
    finally:
        watcher.cancel()
    out.seconds, out.pending_tool = time.monotonic() - start, bool(active) and not out.finished
    if not out.finished and not out.error:
        out.error = ("silent for 40 minutes" if seen["stalled"] else "stopped by the time budget" if done.stopped
                     else f"exit {done.code}: {done.stderr[-500:]}")
    # agy reports a resumed conversation's usage from its beginning: count only what this run added
    now = {k: int(usage.get(k) or 0) for k in ("input_tokens", "cache_read_tokens", "output_tokens")}
    before = eng.reported.get(out.session, {}) if resume else {}
    add = {k: v - before.get(k, 0) for k, v in now.items()}
    if any(v < 0 for v in add.values()):
        add = now
    if usage:
        eng.reported[out.session] = now
    return add["input_tokens"] + add["cache_read_tokens"], add["output_tokens"], add["cache_read_tokens"], seen["calls"]
