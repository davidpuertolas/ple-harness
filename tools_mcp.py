"""Stdio MCP server: the only tools the engine has.

Every tool acts on the task container through taskbridge.Relay. Drawings are
rendered here, in the serve container, so page crops work even when the task
image has no PDF or image tooling. The task's own app servers can offer hundreds
of tools, so they are reached through two tools (search, call) rather than by
loading every schema into the context.
"""

from __future__ import annotations

import base64
from concurrent import futures
import io
import itertools
import json
import os
import posixpath
import shlex
import sys
import threading
import urllib.error
import urllib.request

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import taskbridge

RELAY = os.environ["TASK_RELAY_URL"]
WORKDIR = os.environ.get("TASK_WORKDIR", "/")
APPS = json.loads(os.environ.get("TASK_APPS", "{}"))  # name -> relay URL
READ_ONLY = os.environ.get("TASK_READ_ONLY") == "1"
MAX_TEXT = 40_000
MAX_PX = 2000
PART = 8 << 20
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_files = threading.Lock()
_out = threading.Lock()


def schema(props, required=()):
    return {"type": "object", "properties": props, "required": list(required)}


STR, INT = {"type": "string"}, {"type": "integer"}


def post(url, payload, headers=None):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", **(headers or {})})
    with OPENER.open(req, timeout=900) as resp:
        return dict(resp.headers), resp.read()


def relay(route, **fields):
    return json.loads(post(f"{RELAY}/{route}", fields)[1])


def resolve(path):
    return posixpath.normpath(path if path.startswith("/") else posixpath.join(WORKDIR, path))


def clip(s, limit=MAX_TEXT):
    if len(s) <= limit:
        return s
    return f"{s[:limit // 2]}\n[... {len(s) - limit} characters cut ...]\n{s[-limit // 2:]}"


def text(s):
    return [{"type": "text", "text": s}]


def run(command, timeout_sec=600):
    r = relay("exec", command=command, timeout_sec=timeout_sec)
    if not r.get("ok", True):
        raise ValueError(r.get("error"))
    return r


def read_bytes(path):
    r = relay("read_file", path=path)
    if not r.get("ok"):
        raise ValueError(r.get("error") or f"could not read {path}")
    if not r.get("truncated"):
        return base64.b64decode(r["content_b64"])
    # over the protocol's 10 MB per read: fetch it in parts
    out, tmp = bytearray(), f"/tmp/.part-{os.getpid()}-{threading.get_ident()}"
    try:
        for i in range((r["size"] + PART - 1) // PART):
            c = run(f"dd if={shlex.quote(path)} of={tmp} bs={PART} skip={i} count=1 status=none")
            if c.get("exit_code"):
                raise ValueError(f"could not read {path}: {c.get('output')}")
            out += base64.b64decode(relay("read_file", path=tmp)["content_b64"])
    finally:
        run(f"rm -f {tmp}")
    return bytes(out)


def write_bytes(path, data):
    r = relay("write_file", path=path, content_b64=base64.b64encode(data).decode(), append=False)
    if not r.get("ok"):
        raise ValueError(r.get("error") or f"could not write {path}")


def bash(command, timeout_sec=600):
    r = run(command, taskbridge.positive_int(timeout_sec, 600, 600))
    notes = " (timed out)" if r.get("timed_out") else ""
    return text(f"exit_code={r.get('exit_code')}{notes}\n{clip(r.get('output') or '')}")


def read(path, offset=1, limit=2000):
    path = resolve(path)
    data = read_bytes(path)
    if b"\x00" in data[:8192] or data[:5] == b"%PDF-":
        return text(f"{path} is a binary file of {len(data)} bytes: use view for PDFs and images, bash for the rest")
    rows = data.decode("utf-8", "replace").splitlines()
    first = taskbridge.positive_int(offset, 1)
    shown = rows[first - 1:first - 1 + taskbridge.positive_int(limit, 2000)]
    body = "\n".join(f"{n:6d}\t{row}" for n, row in enumerate(shown, first))
    return text(clip(body) + f"\n[{len(shown)} of {len(rows)} lines]")


def view(path, page=1, region=None):
    """Renders a PDF page or an image; region is a crop in fractions of the page."""
    import pymupdf
    from PIL import Image
    path = resolve(path)
    data = read_bytes(path)
    box = [min(max(float(v), 0.0), 1.0) for v in (region or (0, 0, 1, 1))]
    if len(box) != 4 or box[2] <= box[0] or box[3] <= box[1]:
        raise ValueError("region is [x0, y0, x1, y1] with 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1")
    if data[:5] == b"%PDF-":
        doc = pymupdf.open(stream=data, filetype="pdf")
        n = taskbridge.positive_int(page, 1)
        if n > len(doc):
            raise ValueError(f"{path} has {len(doc)} pages")
        pg = doc[n - 1]
        r = pg.rect
        area = pymupdf.Rect(r.x0 + box[0] * r.width, r.y0 + box[1] * r.height,
                            r.x0 + box[2] * r.width, r.y0 + box[3] * r.height)
        zoom = min(MAX_PX / max(area.width, area.height), 10)
        pix = pg.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=area, alpha=False)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        note = f"{path} page {n} of {len(doc)}, {r.width:.0f} x {r.height:.0f} pt, region {box}"
    else:
        Image.MAX_IMAGE_PIXELS = 400_000_000
        img = Image.open(io.BytesIO(data))
        w, h = img.size
        note = f"{path}, {w} x {h} px, region {box}"
        img = img.crop((int(box[0] * w), int(box[1] * h), max(int(box[2] * w), int(box[0] * w) + 1),
                        max(int(box[3] * h), int(box[1] * h) + 1))).convert("RGB")
        if max(img.size) > MAX_PX:
            img.thumbnail((MAX_PX, MAX_PX))
    buf, kind = io.BytesIO(), "image/png"
    img.save(buf, "PNG")
    if buf.tell() > 3_500_000:
        buf, kind = io.BytesIO(), "image/jpeg"
        img.save(buf, "JPEG", quality=88)
    return [{"type": "image", "data": base64.b64encode(buf.getvalue()).decode(), "mimeType": kind},
            {"type": "text", "text": note}]


def write(path, content):
    path = resolve(path)
    with _files:
        write_bytes(path, content.encode())
    return text(f"wrote {len(content.encode())} bytes to {path}")


def edit(path, old_text, new_text, replace_all=False):
    path = resolve(path)
    with _files:
        current = read_bytes(path).decode("utf-8")
        n = current.count(old_text) if old_text else 0
        if n == 0:
            raise ValueError(f"old_text was not found in {path}")
        if n > 1 and not replace_all:
            raise ValueError(f"old_text appears {n} times in {path}: give more context or set replace_all")
        write_bytes(path, current.replace(old_text, new_text).encode())
    return text(f"replaced {n} occurrence(s) in {path}")


class App:
    """One of the task's own MCP servers, reached through the relay."""

    def __init__(self, url):
        self.url, self.ids, self.lock = url, itertools.count(1), threading.Lock()
        self.headers = {"Accept": "application/json, text/event-stream"}
        self.tools = None

    def rpc(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            msg["id"] = next(self.ids)
        try:
            headers, body = post(self.url, msg, self.headers)
        except urllib.error.HTTPError as exc:
            raise ValueError(f"{method}: HTTP {exc.code}: {exc.read()[:500]!r}") from None
        for k, v in headers.items():
            if k.lower() == "mcp-session-id":
                self.headers["Mcp-Session-Id"] = v
        if notify:
            return None
        for m in taskbridge.MCPClient.messages(body.decode("utf-8", "replace")):
            if m.get("id") == msg["id"]:
                if "error" in m:
                    raise ValueError(f"{method}: {json.dumps(m['error'])[:2000]}")
                return m.get("result") or {}
        raise ValueError(f"{method}: no answer")

    def catalog(self):
        with self.lock:
            if self.tools is None:
                r = self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                            "clientInfo": {"name": "ple-harness", "version": "1"}})
                self.headers["MCP-Protocol-Version"] = r.get("protocolVersion") or "2025-06-18"
                self.rpc("notifications/initialized", notify=True)
                tools, cursor = {}, None
                for _ in range(100):
                    page = self.rpc("tools/list", {"cursor": cursor} if cursor else {})
                    tools.update({t["name"]: t for t in page.get("tools", [])})
                    cursor = page.get("nextCursor")
                    if not cursor:
                        break
                self.tools = tools
        return self.tools


CLIENTS = {name: App(url) for name, url in APPS.items()}


def app_search(query=""):
    words, rows = query.lower().split(), []
    for name, app in CLIENTS.items():
        for tool in app.catalog().values():
            blob = f"{tool['name']} {tool.get('description') or ''}".lower()
            score = sum((3 if w in tool["name"].lower() else 1) for w in words if w in blob)
            if score or not words:
                rows.append((score, name, tool))
    rows.sort(key=lambda r: -r[0])
    if not words:
        return text(clip("\n".join(f"{n}: {t['name']}" for _, n, t in rows) or "no app tools"))
    out = [json.dumps({"server": n, "tool": t["name"], "description": t.get("description"),
                       "input": t.get("inputSchema")}) for _, n, t in rows[:12]]
    return text(clip("\n".join(out) or "nothing matches: call app_search with no query for every name"))


def app_call(server, tool, arguments=None):
    if server not in CLIENTS:
        raise ValueError(f"no app server {server}: there are {sorted(CLIENTS)}")
    app = CLIENTS[server]
    if tool not in app.catalog():
        raise ValueError(f"{server} has no tool {tool}: use app_search")
    r = app.rpc("tools/call", {"name": tool, "arguments": arguments or {}})
    content = [{**c, "text": clip(c["text"])} if c.get("type") == "text" else c
               for c in r.get("content") or [] if c.get("type") in ("text", "image")]
    if not content and r.get("structuredContent") is not None:
        content = text(clip(json.dumps(r["structuredContent"])))
    if r.get("isError"):
        raise ValueError(" ".join(c.get("text", "") for c in content) or "the app reported an error")
    return content or text("(empty result)")


SPEC = [
    (bash, "Run a bash command in the task container (no internet). Each call starts in "
     f"{WORKDIR}; cd and variables do not carry over. At most 600 s per call.",
     schema({"command": STR, "timeout_sec": INT}, ["command"])),
    (read, "Read a text file from the task container, with line numbers.",
     schema({"path": STR, "offset": INT, "limit": INT}, ["path"])),
    (view, "Look at a drawing: renders one page of a PDF, or an image file. Pass region as "
     "[x0, y0, x1, y1] fractions of the page (origin top left) to zoom in: the crop is rendered at "
     "full resolution, so small callouts, schedules and dimensions become legible.",
     schema({"path": STR, "page": INT, "region": {"type": "array", "items": {"type": "number"}}}, ["path"])),
]
if not READ_ONLY:
    SPEC += [
        (write, "Write a text file in the task container, creating parent directories.",
         schema({"path": STR, "content": STR}, ["path", "content"])),
        (edit, "Replace text in a file. old_text must appear exactly once unless replace_all is true.",
         schema({"path": STR, "old_text": STR, "new_text": STR, "replace_all": {"type": "boolean"}},
                ["path", "old_text", "new_text"])),
    ]
if APPS:
    SPEC += [
        (app_search, "Find tools of the task's own applications (email, documents, spreadsheets, "
         "project tracking, CAD). Returns names, descriptions and input schemas; an empty query lists all names.",
         schema({"query": STR})),
        (app_call, "Call one application tool found with app_search.",
         schema({"server": STR, "tool": STR, "arguments": {"type": "object"}}, ["server", "tool"])),
    ]
TOOLS = {fn.__name__: fn for fn, _, _ in SPEC}


def send(message):
    with _out:
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        sys.stdout.flush()


def call(rid, params):
    try:
        content, bad = TOOLS[params.get("name")](**(params.get("arguments") or {})), False
    except Exception as exc:
        content, bad = text(f"error: {exc if isinstance(exc, ValueError) else repr(exc)}"), True
    send({"id": rid, "result": {"content": content, "isError": bad}})


def main():
    pool = futures.ThreadPoolExecutor(6)
    for line in sys.stdin:
        try:
            req = json.loads(line)
        except ValueError:
            continue
        rid, method, params = req.get("id"), req.get("method"), req.get("params") or {}
        if rid is None:
            continue
        if method == "initialize":
            send({"id": rid, "result": {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                                        "capabilities": {"tools": {}},
                                        "serverInfo": {"name": "task", "version": "1"}}})
        elif method == "tools/list":
            send({"id": rid, "result": {"tools": [
                {"name": fn.__name__, "description": d, "inputSchema": s} for fn, d, s in SPEC]}})
        elif method == "tools/call":
            pool.submit(call, rid, params)
        elif method == "ping":
            send({"id": rid, "result": {}})
        else:
            send({"id": rid, "error": {"code": -32601, "message": f"unknown method {method}"}})


if __name__ == "__main__":
    main()
