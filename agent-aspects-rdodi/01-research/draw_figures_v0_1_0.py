#!/usr/bin/env python3
"""Draws the figures of the draft from the results: python3 draw_figures_v0_1_0.py   (needs matplotlib)"""
import os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); OUT = os.path.join(os.path.dirname(HERE), "04-interactive-page")
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import aspects_content_v0_1_0 as C
INK, MUTE, GRID, BG = "#191919", "#666666", "#e6e2da", "#ffffff"; S = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
plt.rcParams.update({"font.size": 13, "font.family": "DejaVu Sans", "text.color": INK, "axes.labelcolor": MUTE, "xtick.color": MUTE, "ytick.color": MUTE, "axes.edgecolor": GRID, "figure.facecolor": BG, "axes.facecolor": BG})
def new(w=9, h=6):
    f, a = plt.subplots(figsize=(w, h), dpi=130)
    for s in ("top", "right", "left"): a.spines[s].set_visible(False)
    a.tick_params(length=0); a.set_axisbelow(True); return f, a
def save(f, name, title):
    f.suptitle(title, x=0.02, y=0.985, ha="left", fontsize=14.5, fontweight="bold"); f.tight_layout(rect=(0, 0, 1, 0.955)); f.savefig(os.path.join(OUT, name), metadata={"Software": ""}); plt.close(f)
def spread(ys, gap):
    """Places for labels at the end of lines, moved apart where they would touch."""
    o = sorted(range(len(ys)), key=lambda i: ys[i]); p = list(ys)
    for a, b in zip(o, o[1:]): p[b] = max(p[b], p[a] + gap)
    return p
def lines(name, title, xs, series, xlabel, right):
    f, a = new(); a.grid(axis="y", color=GRID, lw=1); x = range(len(xs)); lab = spread([v[-1] for _, v in series], 5.2)
    for (n, v), c, y in zip(series, S, lab):
        a.plot(x, v, color=c, lw=2.4, marker="o", ms=7, mec=BG, mew=1.5); a.scatter([len(xs) - 0.86], [y], s=34, color=c, clip_on=False); a.text(len(xs) - 0.78, y, f"{n}  {v[-1]:.0f}", va="center", fontsize=12)
    a.set_xticks(list(x), xs); a.set_ylim(0, 102); a.set_xlim(-0.2, len(xs) - 1 + right); a.set_xlabel(xlabel); a.set_ylabel("solved, per cent"); save(f, name, title)
M, T, N, F = C.M, C.T, C.N, C.F
who = ["GPT-4o", "Claude 3.7 Sonnet", "GPT-5", "Claude Opus 4.5", "Claude Opus 4.6"]
lines("fig_task_length.png", "Longer tasks are solved less often, later so for newer models", ["under\n4 min", "4 to 15\nmin", "15 to 60\nmin", "1 to 4\nhours", "4 to 16\nhours"], [(m, [v * 100 for v in M["by_model"][m][:5]]) for m in who], "time a person needs for the task", 1.75)
lines("fig_needed_steps.png", "Every needed action more lowers success", [x["needed"] for x in T["steps"]["GPT-4.1"]], [(m, [x["success"] * 100 for x in v]) for m, v in T["steps"].items()], "actions that must all be right (telephone support, 114 tasks)", 1.35)
f, a = new(); a.grid(axis="y", color=GRID, lw=1); b = N["by_steps_same_issue"]; x = range(len(b))
for k, c, l, dy in (("expected_from_issue", "#9a948a", "average of the same issues", 3.2), ("solved", S[0], "solved", -4)):
    v = [r[k] * 100 for r in b]; a.plot(x, v, color=c, lw=2.4, marker="o", ms=7, mec=BG, mew=1.5); a.text(3.15, v[3] + dy, l, fontsize=12.5)
for i, r in enumerate(b): a.text(i, r["solved"] * 100 - 3.1 if i > 1 else r["solved"] * 100 + 1.8, f"{r['solved']*100:.0f}", ha="center", fontsize=12)
a.set_xticks(list(x), [f"{r['steps']}\n\n{r['ended_by_full_context']*100:.0f} %" for r in b]); a.set_ylim(0, 52); a.set_xlabel("steps of the run; below, the share that ended because the context was full"); a.set_ylabel("solved, per cent"); save(f, "fig_steps.png", "Long runs solve less, and most of them were cut off by a full context")
f, a = new(); rows = [("Financial analysis", 80.8), ("Web search", 0.2), ("Office tasks", -1.2), ("Software repair", -3.1), ("Command line", -19.2), ("Planning in fixed order", -50.3)][::-1]
a.barh([r[0] for r in rows], [r[1] for r in rows], height=0.55, color=[S[0] if r[1] > 0 else S[1] for r in rows]); a.axvline(0, color=MUTE, lw=1)
for i, (n, v) in enumerate(rows): a.text(v + (2 if v >= 0 else -2), i, f"{v:+.1f}", va="center", ha="left" if v >= 0 else "right", fontsize=12.5)
a.set_xlim(-68, 100); a.tick_params(axis="y", labelcolor=INK); a.set_xlabel("change of success against one agent, per cent (Kim et al., 2025)"); a.xaxis.grid(True, color=GRID); save(f, "fig_divisibility.png", "A team with a leader gains only where the work divides")
f, a = new(9, 6.2); hs = ["GPT-4 Turbo", "GPT-4o", "Claude 3.5 Sonnet (New)", "o1", "Claude 3.7 Sonnet", "o3", "GPT-5", "GPT-5.2", "Claude Opus 4.6"]; H = M["horizon"]
for i, m in enumerate(hs):
    p, r = H[m]["minutes"], H[m]["minutes_at_80"]; a.plot([r, p], [i, i], color="#cfc9be", lw=3, zorder=1); a.scatter([r], [i], s=80, color=S[1], zorder=2, label="four times in five" if i == 0 else None); a.scatter([p], [i], s=80, color=S[0], zorder=2, label="half of the time" if i == 0 else None)
    t = lambda v: f"{v:.0f} min" if v < 90 else f"{v/60:.1f} h"; a.text(p * 1.25, i, t(p), va="center", fontsize=12); a.text(r / 1.25, i, t(r), va="center", ha="right", fontsize=12)
a.set_xscale("log"); a.set_xlim(0.25, 4200); a.set_xticks([1, 10, 60, 600], ["1 minute", "10 minutes", "1 hour", "10 hours"]); a.minorticks_off(); a.set_yticks(range(len(hs)), hs); a.tick_params(axis="y", labelcolor=INK); a.xaxis.grid(True, color=GRID); a.legend(loc="lower right", frameon=False); a.set_xlabel("time a person needs for the task (logarithmic scale)"); save(f, "fig_horizon.png", "Reliable work is much shorter than work done half of the time")
f, a = new(9, 7); md = list(F["modes"].items()); grp = [("design", md[:5], S[0]), ("between agents", md[5:11], S[1]), ("checks", md[11:], S[2])]; y = 0; ticks = []
for g, items, c in grp:
    for n, v in sorted(items, key=lambda z: -z[1]): a.barh(y, v * 100, height=0.66, color=c, label=g if n == max(items, key=lambda z: z[1])[0] else None); a.text(v * 100 + 0.7, y, f"{v*100:.0f}", va="center", fontsize=12); ticks.append((y, n)); y += 1
    y += 0.6
a.set_yticks([t[0] for t in ticks], [t[1] for t in ticks]); a.tick_params(axis="y", labelcolor=INK); a.invert_yaxis(); a.set_xlim(0, 47); a.xaxis.grid(True, color=GRID); a.legend(loc="center right", frameon=False, title="where it lies", bbox_to_anchor=(1.0, 0.72)); a.set_xlabel(f"share of {F['traces']:,} runs of teams, per cent"); save(f, "fig_failures.png", "How teams fail: design, talk and checks in similar parts")
f, a = new(9, 6); P = T["party"]; pol = {"telecom": "plain guide", "telecom-workflow": "guide with steps"}; o = sorted(P, key=lambda r: (r["plan"] != "works the plan out", r["model"], r["policy"])); y = 0; ticks = []
for i, r in enumerate(o):
    if i == 4: y += 0.7
    a.plot([r["with_user"] * 100, r["alone"] * 100], [y, y], color="#cfc9be", lw=3, zorder=1); a.scatter([r["with_user"] * 100], [y], s=85, color=S[1], zorder=2, label="a customer holds some tools" if i == 0 else None); a.scatter([r["alone"] * 100], [y], s=85, color=S[0], zorder=2, label="all tools in one hand" if i == 0 else None)
    lo, hi = sorted((r["with_user"], r["alone"])); a.text(lo * 100 - 1.7, y, f"{lo*100:.0f}", ha="right", va="center", fontsize=12); a.text(hi * 100 + 1.7, y, f"{hi*100:.0f}", va="center", fontsize=12); ticks.append((y, f"{r['model']}, {pol[r['policy']]}")); y += 1
a.set_yticks([t[0] for t in ticks], [t[1] for t in ticks]); a.tick_params(axis="y", labelcolor=INK); a.invert_yaxis(); a.set_xlim(15, 108); a.set_ylim(8.4, -1.5); a.text(15.5, -0.75, "The agent works the plan out", fontsize=12, color=MUTE, style="italic"); a.text(15.5, 3.95, "The agent is given the plan", fontsize=12, color=MUTE, style="italic"); a.xaxis.grid(True, color=GRID); a.legend(loc="lower left", frameon=False, fontsize=11.5, bbox_to_anchor=(0, 0)); a.set_xlabel("solved, per cent (telephone support, the same 114 tasks)"); save(f, "fig_second_party.png", "A second party costs most when the plan is still open")
print("figures drawn in", OUT)
