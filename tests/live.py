"""One small made-up task against a real model, in a container without network: MODEL_NAME=... python tests/live.py"""
import asyncio, base64, json, os, pathlib, subprocess, sys, tempfile, time
import pymupdf, websockets
ROOT = pathlib.Path(__file__).resolve().parents[1]
IMAGE = os.environ.get("LIVE_IMAGE", "python:3.13-slim-trixie")
TASK = ("plan.pdf in this folder is the drawing of a simply supported beam. Work out its maximum bending moment in kNm and "
        "write it to result.json as {\"moment_knm\": number}. Finish with one line naming the file you wrote.")
WANT = 12.5 * 8.0 ** 2 / 8

def sh(*a, data=None):
    p = subprocess.run(["docker", *a], input=data, capture_output=True)
    return p.returncode, p.stdout + p.stderr

async def main():
    box = "ple-live-" + str(os.getpid()); port = 9150
    rc, out = sh("run", "-d", "--rm", "--network", "none", "--memory", "2g", "--name", box, "-w", "/app", IMAGE, "sleep", "3600")
    assert rc == 0, out.decode()
    doc = pymupdf.open(); page = doc.new_page()
    page.draw_line((100, 300), (500, 300), width=4); page.insert_text((250, 330), "L = 8.00 m")
    page.insert_text((230, 280), "w = 12.5 kN/m (uniform)"); pdf = doc.tobytes()
    sh("exec", "-i", box, "sh", "-c", "mkdir -p /app && cat > /app/plan.pdf", data=pdf)
    env = {**os.environ, "PORT": str(port), "REVIEW_ROUNDS": os.environ.get("REVIEW_ROUNDS", "1")}
    server = subprocess.Popen([sys.executable, "serve.py"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    t, usage, end = time.time(), [], None
    try:
        for _ in range(100):
            try: ws = await websockets.connect(f"ws://127.0.0.1:{port}", max_size=1 << 26, ping_interval=None); break
            except OSError: await asyncio.sleep(0.1)
        async with ws:
            await ws.send(json.dumps({"type": "task", "protocol": 1, "session": "t", "workdir": "/app", "mcp_servers": [],
                                      "instruction": TASK, "limits": {"agent_timeout_sec": 3600}}))
            async for frame in ws:
                m = json.loads(frame); k = m["type"]
                if k == "exec":
                    rc, o = await asyncio.to_thread(sh, "exec", box, "bash", "-c", m["command"])
                    r = {"exit_code": rc, "output": o.decode("utf-8", "replace"), "truncated": False, "timed_out": False}
                elif k == "read_file":
                    p = subprocess.run(["docker", "exec", box, "cat", m["path"]], capture_output=True); ok = p.returncode == 0
                    r = {"ok": ok, "content_b64": base64.b64encode(p.stdout).decode(), "size": len(p.stdout), "truncated": False, "error": "missing"}
                elif k == "write_file":
                    d = base64.b64decode(m["content_b64"])
                    rc, _ = sh("exec", "-i", box, "sh", "-c", 'mkdir -p "$(dirname "$1")" && cat > "$1"', "sh", m["path"], data=d)
                    r = {"ok": rc == 0, "size": len(d)}
                elif k == "log": print(f"{time.time() - t:5.0f}s", m["text"][:220].replace("\n", " ")); continue
                elif k == "usage": usage.append(m); continue
                else: end = m; break
                await ws.send(json.dumps({"type": "result", "id": m["id"], **r}))
        got = sh("exec", box, "cat", "/app/result.json")[1].decode()
    finally:
        server.terminate(); err = server.stderr.read().decode(); sh("rm", "-f", box)
    try: ok = abs(json.loads(got)["moment_knm"] - WANT) < 0.01
    except Exception: ok = False
    print("PASS" if ok and end["type"] == "done" else "FAIL", got[:200], "|", str(end)[:300])
    print("usage", [{k: u.get(k) for k in u if k != "type"} for u in usage], f"{time.time() - t:.0f} s")
    if not ok: print(err[-1500:])
    sys.exit(0 if ok else 1)

asyncio.run(main())
