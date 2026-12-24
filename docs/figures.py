"""Draws the writeup's figures and numbers.json from the saved runs. figures.py <kit>/runs <dir with loop.py>"""
import json, pathlib, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
sys.path.insert(0, sys.argv[2]); import loop
HERE = pathlib.Path(__file__).parent; INK, SOFT, GRID = "#191919", "#666666", "#e6e6e6"
COLOR = {"opus": "#257de0", "neon": "#f47230"}; NAME = {"opus": "Claude Opus 5.5", "neon": "Gemini 4 Neon"}
PRICE = {"opus": (4, 20, .20), "neon": (3, 15, .15)}   # Kaggle's fixed $ per million: input, output, cached input
HELD = {"heat-rejection-life-cycle-cost": .69, "les-mesh-resolution": .54, "mv-conveyance-study": .35, "pre-application-capacity-response": .23,
        "lv-cable-sizing": .91, "footing-settlement-verification": .53, "roof-deck-design": .29}
plt.rcParams.update({"font.size": 11, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": INK, "axes.edgecolor": GRID,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "savefig.dpi": 160})
runs = []
for h in loop.history():
    if h["reward"] is None: continue
    t = json.loads((h["run"] / "results.json").read_text())["tasks"][0]["tokens"]; p = PRICE[h["engine"]]
    h["cost"] = ((t["input"] - t["cache"]) * p[0] + t["output"] * p[1] + t["cache"] * p[2]) / 1e6; runs.append(h)
(HERE / "numbers.json").write_text(json.dumps([dict(run=h["run"].name, model=NAME[h["engine"]], task=h["task"], reward=h["reward"], usd=round(h["cost"], 2),
    input_tokens=h["tokens"], interrupted_by_quota=h["cut"]) for h in sorted(runs, key=lambda h: h["run"].name)], indent=1) + "\n")

def dot(ax, h, x, y, size=80):
    ax.scatter(x, y, s=size, zorder=3, facecolor="white" if h["cut"] else COLOR[h["engine"]], edgecolor=COLOR[h["engine"]], linewidth=2)

def legend(ax, base=False, **kw):
    k = [ax.scatter([], [], s=70, facecolor=COLOR[e], edgecolor=COLOR[e], label=NAME[e]) for e in COLOR]
    k.append(ax.scatter([], [], s=70, facecolor="white", edgecolor=SOFT, linewidth=2, label="Hollow: cut short by our plan's quota"))
    if base: k.append(ax.scatter([], [], s=90, marker="|", color=SOFT, linewidth=2, label="Official template (Opus 5.5)"))
    ax.legend(handles=k, frameon=False, fontsize=9.5, **kw)

fig, ax = plt.subplots(figsize=(8.6, 5)); ax.grid(color=GRID, zorder=0); ax.tick_params(length=0)
for h in runs: dot(ax, h, h["cost"], h["reward"])
SHORT = lambda t: "-".join(t.split("-")[:2])
for h in runs:
    if not h["cut"]: ax.annotate(SHORT(h["task"]), (h["cost"], h["reward"]), xytext=(9, 0) if h["engine"] == "opus" else (-9, -9 if "witness" in h["task"] else 6), ha="left" if h["engine"] == "opus" else "right", textcoords="offset points", va="center", fontsize=8.5, color=SOFT)
ax.set(xlim=(0, 32), ylim=(-.04, 1.1), xlabel="Cost of the run at the competition's list prices (US$)", ylabel="Score"); legend(ax, loc="lower right")
ax.set_title("Score against cost, one dot per dev run", loc="left", fontsize=13); fig.tight_layout(); fig.savefig(HERE / "score_cost.png"); plt.close(fig)

base = {**loop.TEMPLATE, **HELD}; order = sorted(base, key=lambda t: base[t], reverse=True)
fig, ax = plt.subplots(figsize=(8.6, 8.8)); ax.grid(axis="x", color=GRID, zorder=0); ax.tick_params(length=0)
for y, t in enumerate(order):
    ax.scatter(base[t], y, marker="|", s=170, color=SOFT, linewidth=2, zorder=2)
    mine = [h for h in runs if h["task"] == t]
    for h in mine: dot(ax, h, h["reward"], y + (.16 if h["engine"] == "opus" else -.16), 62)
    if not mine: ax.text(1.04, y, "held out" if t in HELD else "not run yet", va="center", fontsize=8.5, color=SOFT)
ax.set_yticks(range(len(order)), order, fontsize=9.5); ax.set(ylim=(-.7, len(order) - .3), xlim=(-.03, 1.18), xlabel="Score"); ax.set_xticks([0, .25, .5, .75, 1])
legend(ax, True, loc="upper center", bbox_to_anchor=(.35, -.07), ncol=2)
ax.set_title("All 29 dev tasks", loc="left", fontsize=13); fig.tight_layout(); fig.savefig(HERE / "dev_tasks.png"); plt.close(fig)

fig, ax = plt.subplots(figsize=(10, 4.6)); ax.set(xlim=(0, 100), ylim=(0, 46)); ax.axis("off")
def box(x, y, w, h, head, body="", fill="#f4f7fb", edge="#257de0"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1", facecolor=fill, edgecolor=edge, linewidth=1.5))
    ax.text(x + w / 2, y + (h - 3.1 if body else h / 2), head, ha="center", va="center", fontsize=10.5, weight="bold")
    if body: ax.text(x + w / 2, y + (h - 5) / 2 + .4, body, ha="center", va="center", fontsize=8.8, color=SOFT, linespacing=1.35)
def arrow(a, b, **kw): ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=SOFT, linewidth=1.5, **kw))
for x, head, body in ((1, "1 Solve", "one long session\nresumed if cut"), (26, "2 Check files", "every deliverable\nexists and opens"),
                      (51, "3 Review", "new session, read-only,\nno solver reasoning"), (76, "4 Fix", "only findings that\nhold up; then recheck")):
    box(x, 27, 22, 14, head, body)
for x in (23, 48, 73): arrow((x, 34), (x + 3, 34))
arrow((87, 41), (62, 41), connectionstyle="arc3,rad=.28"); ax.text(74.5, 45, "until PASS, rounds or time run out", ha="center", fontsize=8.5, color=SOFT)
box(20, 13.5, 60, 8, "tools_mcp.py: exec, read, write, images, app tools", fill="#fff6f0", edge="#f47230"); box(20, 1, 60, 8, "Task container (no web)", fill="#f6f6f6", edge="#999999")
ax.text(50, 24.4, "Every step works only through these tools", ha="center", va="center", fontsize=8.8, color=SOFT)
arrow((50, 13.5), (50, 9.2)); arrow((30, 27), (30, 21.7)); arrow((70, 27), (70, 21.7)); fig.tight_layout(); fig.savefig(HERE / "architecture.png"); plt.close(fig)

fig = plt.figure(figsize=(11.2, 5.6), facecolor="#0e2a52"); ax = fig.add_axes([0, 0, 1, 1]); ax.set(xlim=(0, 112), ylim=(0, 56)); ax.axis("off")
for i in range(0, 113, 4): ax.plot([i, i], [0, 56], color="#1b3d70", linewidth=.6); ax.plot([0, 112], [i, i], color="#1b3d70", linewidth=.6)
ax.text(8, 32, "Solve. Check. Review. Fix.", color="white", fontsize=36, weight="bold", va="center")
ax.text(8, 22, "ple-harness: an engineering agent checked by a second pair of eyes", color="#b6d5f8", fontsize=16, va="center"); fig.savefig(HERE / "cover.png", dpi=100)
