"""End-to-end plumbing test: the real engine CLI and the real server, with a scripted stand-in
for the model API and for the evaluator. It says nothing about answer quality.

Run: .venv/bin/python tests/test_loop.py
"""
import asyncio, base64, json, os, pathlib, re, shutil, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import websockets

ROOT = pathlib.Path(__file__).resolve().parent.parent


def flat(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content if b.get("type") == "text")


class Model(BaseHTTPRequestHandler):
    plan, seen, lock = None, [], threading.Lock()

    def log_message(self, *a): pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        if "count_tokens" in self.path:
            return self.reply(200, {"input_tokens": 10})
        with self.lock:
            Model.seen.append(body)
            act = Model.plan(body)
        if act[0] == "http":
            return self.reply(act[1], {"type": "error", "error": {"type": act[2], "message": act[2]}})
        block = ({"type": "text", "text": ""} if act[0] == "text" else
                 {"type": "tool_use", "id": f"toolu_{len(Model.seen)}", "name": "mcp__task__" + act[1], "input": {}})
        delta = ({"type": "text_delta", "text": act[1]} if act[0] == "text" else
                 {"type": "input_json_delta", "partial_json": json.dumps(act[2])})
        stop = "end_turn" if act[0] == "text" else "tool_use"
        events = [
            {"type": "message_start", "message": {"id": f"msg_{len(Model.seen)}", "type": "message", "role": "assistant",
             "model": body["model"], "content": [], "stop_reason": None, "stop_sequence": None,
             "usage": {"input_tokens": 100, "cache_read_input_tokens": 50, "cache_creation_input_tokens": 0, "output_tokens": 1}}},
            {"type": "content_block_start", "index": 0, "content_block": block},
            {"type": "content_block_delta", "index": 0, "delta": delta},
            {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 20}},
            {"type": "message_stop"}]
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for e in events:
            self.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode())

    def reply(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)


def scripted(fail=False, forget=False, find=False):
    """The model's moves, chosen from the newest message the way a cooperative agent would."""
    state = {"cut": 0, "forgot": False, "found": False}

    def plan(body):
        msgs = body["messages"]
        last = msgs[-1]["content"]
        result = isinstance(last, list) and any(b.get("type") == "tool_result" for b in last)
        said = [flat(m["content"]) for m in msgs if m["role"] == "user" and flat(m["content"]).strip()][-1]
        if "checking engineer. You did not" in json.dumps(body.get("system")):
            names = {t["name"] for t in body["tools"]}
            assert "mcp__task__write" not in names, names
            if find and not state["found"]:
                state["found"] = True
                return ("text", "answer.txt gives 41, the drawing gives 42.\nVERDICT: FIX")
            return ("text", "Checked everything.\nVERDICT: PASS")
        if "checking engineer reviewed" in said:
            return ("text", "SUMMARY corrected to 42") if result else ("tool", "bash", {"command": "echo 42 > answer.txt"})
        if "automatic check" in said or "/tmp/ple/deliverables.txt with" in said:
            if not result:
                if forget and not state["forgot"]:
                    state["forgot"] = True
                    return ("tool", "bash", {"command": "echo $PWD/missing.txt > /tmp/ple/deliverables.txt"})
                return ("tool", "bash", {"command": "echo $PWD/answer.txt > /tmp/ple/deliverables.txt"})
            return ("text", "SUMMARY answer.txt written")
        if "previous run was interrupted" in said and not result:
            return ("text", "SUMMARY resumed and done")
        if not result:
            return ("tool", "view", {"path": "plan.pdf", "page": 1, "region": [0, 0, 0.5, 0.5]})
        kinds = [c.get("type") for b in last if b.get("type") == "tool_result"
                 for c in (b["content"] if isinstance(b["content"], list) else [])]
        if "image" in kinds:
            return ("tool", "write", {"path": "answer.txt", "content": "41\n" if find else "42\n"})
        if fail and not any("previous run was interrupted" in flat(m["content"]) for m in msgs):
            state["cut"] += 1
            return ("http", 400, "invalid_request_error")
        return ("text", "SUMMARY done")
    return plan


async def evaluate(port, work):
    logs, usage = [], []
    for _ in range(100):
        try:
            ws = await websockets.connect(f"ws://127.0.0.1:{port}", max_size=1 << 24, ping_interval=None); break
        except OSError:
            await asyncio.sleep(0.1)
    async with ws:
        await ws.send(json.dumps({"type": "task", "protocol": 1, "session": "t", "workdir": str(work), "mcp_servers": [],
                                  "instruction": "Read plan.pdf and write the number to answer.txt",
                                  "limits": {"agent_timeout_sec": 7200}}))
        async for frame in ws:
            m = json.loads(frame)
            if m["type"] == "exec":
                p = await asyncio.to_thread(subprocess.run, ["bash", "-c", m["command"]], cwd=work, capture_output=True, text=True)
                r = {"exit_code": p.returncode, "output": p.stdout + p.stderr, "truncated": False, "timed_out": False}
            elif m["type"] == "read_file":
                path = work / m["path"]
                d = path.read_bytes() if path.is_file() else None
                r = {"ok": d is not None, "content_b64": base64.b64encode(d or b"").decode(), "size": len(d or b""),
                     "truncated": False, "error": "missing"}
            elif m["type"] == "write_file":
                path = work / m["path"]; path.parent.mkdir(parents=True, exist_ok=True)
                d = base64.b64decode(m["content_b64"]); path.write_bytes(d); r = {"ok": True, "size": len(d)}
            elif m["type"] == "log":
                logs.append(m["text"]); continue
            elif m["type"] == "usage":
                usage.append(m); continue
            else:
                return m, logs, usage
            await ws.send(json.dumps({"type": "result", "id": m["id"], **r}))


async def case(name, port, want, **kw):
    import pymupdf
    shutil.rmtree("/tmp/ple", ignore_errors=True)
    Model.plan, Model.seen = scripted(**kw), []
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp) / "app"; work.mkdir()
        home = pathlib.Path(tmp) / "home"; home.mkdir()
        doc = pymupdf.open(); doc.new_page().insert_text((50, 50), "A = 42"); doc.save(work / "plan.pdf")
        env = {**os.environ, "PORT": str(port), "HOME": str(home), "MODEL_NAME": "claude-opus-5-5", "BACKOFF_SEC": "0.1",
               "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{API.server_port}", "ANTHROPIC_API_KEY": "test-key"}
        server = subprocess.Popen([sys.executable, "serve.py"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            end, logs, usage = await asyncio.wait_for(evaluate(port, work), 100)
        finally:
            server.terminate(); err = server.stderr.read().decode()
        answer = (work / "answer.txt").read_text().strip() if (work / "answer.txt").exists() else None
        ok = end["type"] == "done" and want in end["final_message"] and answer == "42"
        names = {t["name"] for b in Model.seen for t in b.get("tools", [])}
        ok &= not kw.get("fail") or any('"finished": false' in x for x in logs)
        ok &= names <= {"mcp__task__" + t for t in ("bash", "read", "view", "write", "edit")} and bool(usage)
        if not kw.get("fail"):  # a cut run can only report what it saw
            sent = len(Model.seen)
            ok &= (sum(u["output_tokens"] for u in usage), sum(u["input_tokens"] for u in usage)) == (20 * sent, 150 * sent)
        print(("PASS " if ok else "FAIL ") + name, "| calls", len(Model.seen), "| end", end)
        if not ok:
            print("tools", names, "\nanswer", answer, "\n" + "\n".join(logs)[-3500:], "\n" + err[-1500:])
        return ok

API = ThreadingHTTPServer(("127.0.0.1", 0), Model)
threading.Thread(target=API.serve_forever, daemon=True).start()

async def main():
    good = [await case("plain", 9101, "SUMMARY"),
            await case("engine cut mid-task is resumed", 9102, "SUMMARY", fail=True),
            await case("missing deliverable is caught", 9103, "SUMMARY", forget=True),
            await case("review finding is fixed", 9104, "corrected to 42", find=True)]
    sys.exit(0 if all(good) else 1)

asyncio.run(main())
