#!/usr/bin/env python3
"""Computes from public datasets what they can say on the aspects of agents.

    python3 aspects_data_v0_1_0.py DATA_FOLDER OUT.json      compute and write the results
    python3 aspects_data_v0_1_0.py DATA_FOLDER OUT.json --check   compute again and compare with OUT.json

DATA_FOLDER holds the files named in SOURCES (they are not kept in this package; the addresses and checksums are).
Needs numpy, pandas, duckdb and statsmodels. Every random draw has a fixed seed, so a second run gives the same file.
Intervals are 95 per cent bootstrap intervals over tasks (or issues, or sessions), never over single runs: runs of
one task are not independent of each other.
"""
import collections, hashlib, json, os, sys
import numpy as np, pandas as pd

SOURCES = {
 "metr": ("eval-analysis-public/reports/time-horizon-1-1/data/raw/runs.jsonl", "https://github.com/METR/eval-analysis-public"),
 "tau2": ("tau2-bench/data/tau2/results/final", "https://github.com/sierra-research/tau2-bench"),
 "mast": ("hf/mast_full.json", "https://huggingface.co/datasets/mcemri/MAST-Data"),
 "rounds": ("hf/tl_rounds.parquet", "https://huggingface.co/datasets/UW-SyFI/TraceLab"),
 "tools": ("hf/tl_tool_calls.parquet", "https://huggingface.co/datasets/UW-SyFI/TraceLab"),
 "nebius": ("nb/runs.csv", "https://huggingface.co/datasets/nebius/SWE-agent-trajectories"),
}
B = 2000

def r3(x, n=3):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), n)

def boot(values, stat=np.mean, seed=7, b=B):
    """Interval of a statistic over independent units (one row per unit)."""
    v = np.asarray(values, float); g = np.random.default_rng(seed)
    d = [stat(v[g.integers(0, len(v), len(v))]) for _ in range(b)]
    return [r3(np.percentile(d, 2.5)), r3(np.percentile(d, 97.5))]

def logloss(y, p):
    p = np.clip(p, 1e-9, 1 - 1e-9); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def fit(X, y, w=None, ridge=1e-3, it=60):
    """Logistic regression by Newton steps with a very small ridge (keeps separated cells finite)."""
    X = np.asarray(X, float); y = np.asarray(y, float); w = np.ones(len(y)) if w is None else w; b = np.zeros(X.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30))); g = X.T @ (w * (y - p)) - ridge * b
        H = (X * (w * p * (1 - p))[:, None]).T @ X + ridge * np.eye(len(b)); s = np.linalg.solve(H, g); b += s
        if np.abs(s).max() < 1e-8: break
    return b

# ---------------------------------------------------------------- METR: length of a task and language model
def metr(path):
    d = pd.DataFrame([json.loads(l) for l in open(path)]); d = d[d.alias != "human"].copy()
    d["model"] = d.alias.str.replace(r" \(Inspect\)$", "", regex=True); d["y"] = d.score_binarized.astype(float)
    d["lm"] = np.log2(d.human_minutes); out = {"runs": len(d), "tasks": int(d.task_id.nunique()), "models": int(d.model.nunique())}
    edges = [(0, 4, "under 4 minutes"), (4, 15, "4 to 15 minutes"), (15, 60, "15 to 60 minutes"), (60, 240, "1 to 4 hours"), (240, 960, "4 to 16 hours"), (960, 1e9, "over 16 hours")]
    c = d.groupby(["model", "task_id"]).agg(y=("y", "mean"), m=("human_minutes", "first"), n=("y", "size")).reset_index()
    out["buckets"] = [{"label": l, "tasks": int(c[(c.m >= a) & (c.m < z)].task_id.nunique())} for a, z, l in edges]
    out["by_model"] = {}
    for m, q in c.groupby("model"):
        out["by_model"][m] = [r3(q[(q.m >= a) & (q.m < z)].y.mean()) if len(q[(q.m >= a) & (q.m < z)]) else None for a, z, _ in edges]
    # horizon: the length at which the fitted curve crosses one half; each task weighs the same
    d["w"] = 1 / d.groupby(["model", "task_id"]).y.transform("size"); hor = {}
    for m, q in d.groupby("model"):
        def h(rows):
            b = fit(np.c_[np.ones(len(rows)), rows.lm], rows.y.values, rows.w.values); return -b[0] / b[1] if b[1] < 0 else np.nan
        ids = q.task_id.unique(); grp = {k: v for k, v in q.groupby("task_id")}; g = np.random.default_rng(7)
        bs = [h(pd.concat([grp[k] for k in g.choice(ids, len(ids))])) for _ in range(200)]
        fb = fit(np.c_[np.ones(len(q)), q.lm], q.y.values, q.w.values)
        hor[m] = {"minutes": r3(2 ** h(q), 1), "interval": [r3(2 ** np.nanpercentile(bs, 2.5), 1), r3(2 ** np.nanpercentile(bs, 97.5), 1)], "minutes_at_80": r3(2 ** ((np.log(4) - fb[0]) / fb[1]), 1)}
    out["horizon"] = dict(sorted(hor.items(), key=lambda x: x[1]["minutes"]))
    # what tells success better: the length of the task, or the model? held-out tasks, ten folds of tasks, tasks of 4 minutes and more
    def explained(q):
        q = q.copy(); q["w"] = 1 / q.groupby(["model", "task_id"]).y.transform("size"); M = pd.get_dummies(q.model).values.astype(float); L = q.lm.values[:, None]; y = q.y.values; w = q.w.values; res = {}
        tasks = np.array(sorted(q.task_id.unique())); np.random.default_rng(7).shuffle(tasks); fold = {t: i % 10 for i, t in enumerate(tasks)}; f = q.task_id.map(fold).values
        for name, X in {"neither": np.ones((len(q), 1)), "model": M, "length": np.c_[np.ones(len(q)), L], "both": np.c_[M, L]}.items():
            p = np.zeros(len(q))
            for k in range(10): b = fit(X[f != k], y[f != k], w[f != k]); p[f == k] = 1 / (1 + np.exp(-np.clip(X[f == k] @ b, -30, 30)))
            p = np.clip(p, 1e-6, 1 - 1e-6); res[name] = float(np.average(-(y * np.log(p) + (1 - y) * np.log(1 - p)), weights=w))
        return dict({k: r3(1 - v / res["neither"]) for k, v in res.items() if k != "neither"}, runs=len(q), tasks=len(tasks), models=int(q.model.nunique()))
    NEW = ["GPT-5", "GPT-5.1-Codex-Max", "GPT-5.2", "GPT-5.3-Codex", "Claude Opus 4.5", "Claude Opus 4.6", "Gemini 3 Pro"]
    out["explained"] = {"all tasks, all models": explained(d), "from 4 minutes, all models": explained(d[d.human_minutes >= 4]), "from 15 minutes, all models": explained(d[d.human_minutes >= 15]), "from 4 minutes, seven newest models": explained(d[(d.human_minutes >= 4) & d.model.isin(NEW)]), "from 1 hour, seven newest models": explained(d[(d.human_minutes >= 60) & d.model.isin(NEW)])}
    v = c.pivot(index="task_id", columns="model", values="y")[["GPT-5", "Claude Opus 4.6"]].dropna(); mi = c.groupby("task_id").m.first().reindex(v.index); g2 = (v["Claude Opus 4.6"] - v["GPT-5"])
    out["best_minus_gpt5"] = {l: {"tasks": int(k.sum()), "gain": r3(g2[k].mean()), "interval": boot(g2[k].values)} for l, k in (("4 to 16 hours", (mi >= 240) & (mi < 960)), ("from 4 minutes", mi >= 4))}
    # tokens of failed against solved runs of the same model on the same task
    def tokens(t):
        t = t[(t.tokens_count > 0)].copy(); t["ltok"] = np.log2(t.tokens_count.astype(float)); rat = []
        for (m, k), z in t.groupby(["model", "task_id"]):
            if 0 < z.y.mean() < 1: rat.append((k, z[z.y == 0].ltok.median() - z[z.y == 1].ltok.median()))
        u = pd.DataFrame(rat, columns=["t", "r"]).groupby("t").r.mean()
        return {"pairs": len(rat), "tasks": len(u), "ratio": r3(2 ** u.mean(), 2), "interval": [r3(2 ** x, 2) for x in boot(u.values)]}
    out["failed_over_solved_tokens"] = tokens(d); cut = d.fatal_error_from.astype(str) == "usageLimits"      # runs that a limit on tokens, steps or time ended
    out["share_ended_by_limit"] = r3(cut.mean()); out["solved_when_ended_by_limit"] = {str(k): r3(x) for k, x in d.groupby(cut).y.mean().items()}; out["failed_over_solved_tokens_uncut"] = tokens(d[~cut])
    # agreement of repeated runs: share of model-task cells (four runs and more) that neither always succeed nor always fail
    z = c[(c.n >= 4)]; out["mixed_cells"] = [{"label": l, "cells": int(((z.m >= a) & (z.m < e)).sum()), "share": r3(((z.y > 0) & (z.y < 1))[(z.m >= a) & (z.m < e)].mean())} for a, e, l in edges]
    return out

# ---------------------------------------------------------------- tau2-bench: repetition, steps, a second party
def tau2(folder):
    rows = []
    for f in sorted(os.listdir(folder)):
        if not f.endswith("trials.json"): continue
        model, dom, mode = f.split("_")[:3]; d = json.load(open(os.path.join(folder, f))); T = {t["id"]: t for t in d["tasks"]}
        for s in d["simulations"]:
            a = ((T[s["task_id"]].get("evaluation_criteria") or {}).get("actions") or [])
            rows.append((model, dom, mode, s["task_id"], 1.0 if ((s["reward_info"] or {}).get("reward") or 0) > .999 else 0.0, s["agent_cost"] or 0.0, len(s["messages"]), len(a)))
    d = pd.DataFrame(rows, columns="model dom mode task y cost msgs acts".split()); out = {"runs": len(d)}
    short = {"claude-3-7-sonnet-20250219": "Claude 3.7 Sonnet", "gpt-4.1-2025-04-14": "GPT-4.1", "gpt-4.1-mini-2025-04-14": "GPT-4.1 mini", "o4-mini-2025-04-16": "o4-mini"}
    d["model"] = d.model.map(short); std = d[d["mode"].isin(["default", "base"]) & d.dom.isin(["airline", "retail", "telecom"])]
    g = np.random.default_rng(7); rep = []
    for (m, o), q in std.groupby(["model", "dom"]):
        t = q.groupby("task").y.agg(["sum", "size"]); t = t[t["size"] == 4]
        rep.append({"model": m, "domain": o, "tasks": len(t), "once": r3((t["sum"] / 4).mean()), "four_times": r3((t["sum"] == 4).mean()), "at_least_once": r3((t["sum"] > 0).mean()),
                    "if_independent": r3((t["sum"] / 4).mean() ** 4), "cost": r3(q.cost.mean(), 4), "messages": r3(q.msgs.mean(), 1), "cost_per_success": r3(q.cost.sum() / q.y.sum(), 3)})
    out["repeat"] = rep
    te = std[std.dom == "telecom"]; bins = [(1, 2, "1 or 2"), (3, 4, "3 or 4"), (5, 6, "5 or 6"), (7, 12, "7 to 12")]; out["steps"] = {}
    for m, q in te.groupby("model"):
        out["steps"][m] = [{"needed": l, "tasks": int(q[(q.acts >= a) & (q.acts <= z)].task.nunique()), "success": r3(q[(q.acts >= a) & (q.acts <= z)].groupby("task").y.mean().mean()), "interval": boot(q[(q.acts >= a) & (q.acts <= z)].groupby("task").y.mean().values)} for a, z, l in bins]
    out["party"] = []
    for m in ("GPT-4.1", "o4-mini"):
        for pol in ("telecom", "telecom-workflow"):
            for plan, (two, one) in {"works the plan out": ("default", "no-user"), "is given the plan": ("op", "no-user-op")}.items():
                z = d[(d.model == m) & (d.dom == pol)]; a = z[z["mode"] == two].groupby("task"); b = z[z["mode"] == one].groupby("task")
                dy = (b.y.mean() - a.y.mean()).dropna()
                out["party"].append({"model": m, "policy": pol, "plan": plan, "tasks": len(dy), "with_user": r3(a.y.mean().mean()), "alone": r3(b.y.mean().mean()), "gain": r3(dy.mean()), "interval": boot(dy.values), "messages_with": r3(a.msgs.mean().mean(), 1), "messages_alone": r3(b.msgs.mean().mean(), 1)})
    return out

# ---------------------------------------------------------------- MAST: how systems of several agents fail
CODES = {"1.1": "Disobeys the task", "1.2": "Disobeys its role", "1.3": "Repeats a step", "1.4": "Loses the history", "1.5": "Does not know when to stop", "2.1": "Starts the talk again", "2.2": "Does not ask when unclear", "2.3": "Leaves the task", "2.4": "Withholds information", "2.5": "Ignores another agent", "2.6": "Says one thing and does another", "3.1": "Stops too early", "3.2": "Checks too weakly", "3.3": "Checks wrongly or not at all"}
def mast(path):
    d = json.load(open(path)); A = pd.DataFrame([dict({k: np.nan if r["mast_annotation"].get(k) is None else float(r["mast_annotation"][k]) for k in CODES}, mas=r["mas_name"], llm=r["llm_name"], bench=r["benchmark_name"], n=len(str(r["trace"]))) for r in d])
    empty = int(A[list(CODES)].isna().all(axis=1).sum()); A = A[~A[list(CODES)].isna().all(axis=1)].copy()      # four runs carry no marks; they are left out
    out = {"traces": len(A), "modes": {CODES[k]: r3(A[k].mean()) for k in CODES}}
    A["design"] = A[[k for k in CODES if k[0] == "1"]].max(axis=1); A["between"] = A[[k for k in CODES if k[0] == "2"]].max(axis=1); A["check"] = A[[k for k in CODES if k[0] == "3"]].max(axis=1)
    A["any"] = A[["design", "between", "check"]].max(axis=1); A["count"] = A[list(CODES)].sum(axis=1); T = np.nansum(A[list(CODES)].values); out["marks_left_empty"] = int(A[list(CODES)].isna().values.sum()); out["traces_without_marks"] = empty
    out["share_of_marks"] = {"design of the system": r3(np.nansum(A[[k for k in CODES if k[0] == "1"]].values) / T), "between the agents": r3(np.nansum(A[[k for k in CODES if k[0] == "2"]].values) / T), "checking of the result": r3(np.nansum(A[[k for k in CODES if k[0] == "3"]].values) / T)}
    out["any"] = r3(A["any"].mean()); out["cells"] = [{"framework": m, "model": l, "benchmark": b, "traces": len(q), "design": r3(q.design.mean()), "between": r3(q.between.mean()), "check": r3(q.check.mean()), "marks": r3(q["count"].mean(), 2)} for (m, l, b), q in A.groupby(["mas", "llm", "bench"])]
    # same framework, same benchmark, another language model; and the reverse
    v = A[A.bench == "ProgramDev-v2"]; out["same_task"] = [{"framework": m, "model": l, "traces": len(q), "marks": r3(q["count"].mean(), 2), "interval": boot(q["count"].values)} for (m, l), q in v.groupby(["mas", "llm"])]
    return out

# ---------------------------------------------------------------- TraceLab: real sessions
def tracelab(rounds, tools):
    import duckdb
    c = duckdb.connect(); c.execute(f"create view r as select * from '{rounds}'"); c.execute(f"create view t as select * from '{tools}'")
    s = c.execute("""select r.session_id sid, any_value(provider) p, any_value(r."user") u, count(*) steps, max(input_tokens_total) mx, sum(input_tokens_total) i, sum(output_tokens) o, sum(coalesce(prefix_tokens,0)) pre from r group by 1 order by 1""").df()
    sp = c.execute("select r.session_id sid, sum(case when tool_name in ('Agent','spawn_agent','Task') then 1 else 0 end) helpers, count(*) calls from t join r using(round_pk) group by 1").df()
    s = s.merge(sp, on="sid", how="left").fillna({"helpers": 0, "calls": 0}); out = {"sessions": len(s), "steps": int(s.steps.sum()), "users": int(s.u.nunique())}
    out["by_tool"] = {p: {"sessions": len(q), "steps_median": r3(q.steps.median(), 0), "steps_p90": r3(q.steps.quantile(.9), 0), "steps_p99": r3(q.steps.quantile(.99), 0), "context_median": r3(q.mx.median(), 0), "context_p90": r3(q.mx.quantile(.9), 0), "with_helpers": r3((q.helpers > 0).mean()), "helpers_median": r3(q[q.helpers > 0].helpers.median(), 0)} for p, q in s.groupby("p")}
    o = s.sort_values("steps", ascending=False); out["longest_tenth_share_of_steps"] = r3(o.steps.head(len(o) // 10).sum() / o.steps.sum()); out["input_over_output"] = r3(s.i.sum() / s.o.sum(), 0); out["read_from_cache"] = r3(s.pre.sum() / s.i.sum())
    # the size of a session and the use of helper agents
    out["helpers_by_length"] = [{"steps": l, "sessions": int(((s.steps >= a) & (s.steps < z) & (s.p == "claude")).sum()), "with_helpers": r3((s[(s.steps >= a) & (s.steps < z) & (s.p == "claude")].helpers > 0).mean())} for a, z, l in [(1, 10, "1 to 9"), (10, 30, "10 to 29"), (30, 100, "30 to 99"), (100, 300, "100 to 299"), (300, 10**9, "300 and more")]]
    # failed tool calls against how full the context is, within the same session
    e = c.execute("""select r.session_id sid, provider p, r."user" u, model, r.input_tokens_total ctx, tool_name tn, case when is_error then 1.0 else 0.0 end e from t join r using(round_pk) where is_error is not null and input_tokens_total>0""").df()
    out["errors_known"] = {p: len(q) for p, q in e.groupby("p")}; both = e; e = e[e.p == "claude"].copy(); bins = [(0, 50e3, "under 50,000"), (50e3, 100e3, "50,000 to 100,000"), (100e3, 200e3, "100,000 to 200,000"), (200e3, 1e12, "over 200,000")]
    out["errors_by_context"] = [{"context": l, "calls": int(((e.ctx >= a) & (e.ctx < z)).sum()), "failed": r3(e[(e.ctx >= a) & (e.ctx < z)].e.mean(), 4)} for a, z, l in bins]
    def within(e):
        e = e.copy(); e["lc"] = np.log2(e.ctx); e["cell"] = e.sid + "|" + e.tn; q = e[e.groupby("cell").e.transform("size") >= 2].copy(); q["dc"] = q.lc - q.groupby("cell").lc.transform("mean"); q["de"] = q.e - q.groupby("cell").e.transform("mean")
        k = q.groupby("u").apply(lambda z: pd.Series({"xy": (z.dc * z.de).sum(), "xx": (z.dc ** 2).sum()}), include_groups=False).values; g = np.random.default_rng(7)
        bs = [(lambda w: w[:, 0].sum() / w[:, 1].sum())(k[g.integers(0, len(k), len(k))]) for _ in range(B)]
        return {"calls": len(q), "sessions": int(q.sid.nunique()), "users": len(k), "change_per_doubling": r3(k[:, 0].sum() / k[:, 1].sum(), 4), "interval": [r3(np.percentile(bs, 2.5), 4), r3(np.percentile(bs, 97.5), 4)], "mean_failed": r3(q.e.mean(), 4)}
    out["errors_within"] = {p: within(both[both.p == p]) for p in ("claude", "codex")}
    return out

# ---------------------------------------------------------------- 80,000 repair runs: steps and size of the model
def nebius(path):
    d = pd.read_csv(path); d["model"] = d.model.str.replace("swe-agent-llama-", "", regex=False); out = {"runs": len(d), "issues": int(d.instance_id.nunique()), "runs_by_size": {k: int(v) for k, v in d.model.value_counts().items()}}
    q = d[d.model == "70b"]; bins = [(1, 15), (16, 25), (26, 40), (41, 60), (61, 100), (101, 10**6)]
    out["by_steps"] = [{"steps": f"{a} to {z}" if z < 10**6 else f"over {a-1}", "runs": int(q.steps.between(a, z).sum()), "solved": r3(q[q.steps.between(a, z)].solved.mean())} for a, z in bins]
    # the same bins, each run compared with what its own issue gives on average; once with all runs, once without those that a full context ended
    def same_issue(q):
        n = q.groupby("instance_id").solved.agg(["mean", "size"]); keep = n[(n["mean"] > 0) & (n["mean"] < 1) & (n["size"] >= 4)].index; w = q[q.instance_id.isin(keep)].copy(); w["ex"] = w.groupby("instance_id").solved.transform("mean")
        rows = [{"steps": f"{a} to {z}" if z < 10**6 else f"over {a-1}", "runs": int(w.steps.between(a, z).sum()), "solved": r3(w[w.steps.between(a, z)].solved.mean()), "expected_from_issue": r3(w[w.steps.between(a, z)].ex.mean()), "ended_by_full_context": r3(w[w.steps.between(a, z)].exit.str.contains("context").mean())} for a, z in bins]
        m = w.groupby(["instance_id", "solved"]).steps.median().unstack(); u = np.log2(m[0] / m[1]); return rows, {"issues": len(u), "ratio": r3(2 ** u.mean(), 2), "interval": [r3(2 ** x, 2) for x in boot(u.values)]}
    out["by_steps_same_issue"], out["failed_over_solved_steps"] = same_issue(q)
    out["by_steps_same_issue_uncut"], out["failed_over_solved_steps_uncut"] = same_issue(q[~q.exit.str.contains("context")])
    out["cut_by_context"] = {str(k): r3(v) for k, v in q.assign(c=q.exit.str.contains("context")).groupby("c").solved.mean().items()}; out["share_cut_by_context"] = r3(q.exit.str.contains("context").mean())
    out["size_pairs"] = []
    for a, b in (("8b", "70b"), ("70b", "405b"), ("8b", "405b")):
        x = d[d.model == a].groupby("instance_id").solved.mean(); y = d[d.model == b].groupby("instance_id").solved.mean(); j = pd.concat([x, y], axis=1, join="inner").values
        out["size_pairs"].append({"small": a, "large": b, "issues": len(j), "small_solved": r3(j[:, 0].mean()), "large_solved": r3(j[:, 1].mean()), "gain": r3((j[:, 1] - j[:, 0]).mean()), "interval": boot(j[:, 1] - j[:, 0])})
    return out

# ---------------------------------------------------------------- Kim et al. 2025, Table 16: one agent and several, 18 pairs
KIM = {"SWE-bench Verified": {"Gemini 2.0 Flash": (15, 25, 25, 30, 40), "Gemini 2.5 Flash": (50, 35, 35, 45, 40), "Gemini 2.5 Pro": (70, 55, 45, 60, 50), "Gemini 3 Flash": (80, 75, 80, 75, 60), "GPT-5 nano": (5, 35, 35, 30, 25), "GPT-5 mini": (40, 50, 30, 50, 45), "GPT-5": (65, 60, 70, 55, 55), "Claude Sonnet 4": (70, 50, 55, 45, 30), "Claude Sonnet 4.5": (75, 70, 70, 70, 55)},
       "Terminal-Bench": {"Gemini 2.0 Flash": (15, 15, 5, 5, 20), "Gemini 2.5 Flash": (20, 25, 25, 25, 20), "Gemini 2.5 Pro": (45, 10, 30, 25, 30), "Gemini 3 Flash": (60, 50, 55, 45, 50), "GPT-5 nano": (25, 20, 25, 20, 30), "GPT-5 mini": (30, 15, 30, 20, 45), "GPT-5": (30, 45, 45, 50, 45), "Claude Sonnet 4": (25, 25, 35, 25, 35), "Claude Sonnet 4.5": (60, 45, 40, 50, 40)}}
def kim():
    x = np.array([v for b in KIM.values() for v in b.values()], float) / 100; one = x[:, 0]; several = x[:, 1:].mean(axis=1); gain = several - one
    slope = np.polyfit(one, gain, 1)[0]; g = np.random.default_rng(7); sim = []; own = []; gap = lambda o, y: y[o < .45].mean() - y[o >= .45].mean(); gaps = []
    # what the slope is when the ways do not differ at all: every rate is drawn from the pair's common rate, 20 tasks each
    p = x.mean(axis=1)
    for _ in range(4000): a = g.binomial(20, p) / 20; b = g.binomial(20, p[:, None], (len(p), 4)).mean(axis=1) / 20; sim.append(np.polyfit(a, b - a, 1)[0]); gaps.append(gap(a, b - a))
    # the same, when the 20 tasks are the same ones for every way and differ in difficulty (half of the variance lies between tasks)
    for _ in range(4000): t = g.beta(np.maximum(p, .01)[:, None], np.maximum(1 - p, .01)[:, None], (len(p), 20)); a = (g.random(t.shape) < t).mean(axis=1); b = np.mean([(g.random(t.shape) < t).mean(axis=1) for _ in range(4)], axis=0); own.append(np.polyfit(a, b - a, 1)[0])
    return {"pairs": len(x), "one": r3(one.mean()), "several": r3(several.mean()), "gain": r3(gain.mean()), "interval": boot(gain), "slope": r3(slope, 2), "slope_if_no_difference": r3(np.mean(sim), 2), "slope_if_no_difference_interval": [r3(np.percentile(sim, 2.5), 2), r3(np.percentile(sim, 97.5), 2)],
            "slope_if_tasks_differ": r3(np.mean(own), 2), "slope_if_tasks_differ_interval": [r3(np.percentile(own, 2.5), 2), r3(np.percentile(own, 97.5), 2)],
            "share_of_chance_as_steep": r3(np.mean(np.array(sim) <= slope)), "gap_weak_strong": r3(gap(one, gain)), "gap_by_chance": r3(np.mean(gaps)), "gap_by_chance_interval": [r3(np.percentile(gaps, 2.5)), r3(np.percentile(gaps, 97.5))],
            "below_45": {"pairs": int((one < .45).sum()), "gain": r3(gain[one < .45].mean())}, "from_45": {"pairs": int((one >= .45).sum()), "gain": r3(gain[one >= .45].mean())}, "table": KIM}

def main():
    root, dest = sys.argv[1], sys.argv[2]; P = {k: os.path.join(root, v[0]) for k, v in SOURCES.items()}
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    res = {"sources": {k: {"file": v[0], "address": v[1], "sha256": sha(P[k]) if os.path.isfile(P[k]) else hashlib.sha256("".join(sha(os.path.join(P[k], f)) for f in sorted(os.listdir(P[k])) if f.endswith("trials.json")).encode()).hexdigest()} for k, v in SOURCES.items()},
           "metr": metr(P["metr"]), "tau2": tau2(P["tau2"]), "mast": mast(P["mast"]), "tracelab": tracelab(P["rounds"], P["tools"]), "nebius": nebius(P["nebius"]), "kim": kim()}
    text = json.dumps(res, indent=1, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        same = open(dest, encoding="utf8").read() == text; print("the results are the same" if same else "THE RESULTS DIFFER"); sys.exit(0 if same else 1)
    open(dest, "w", encoding="utf8").write(text); print("written", dest, len(text))

if __name__ == "__main__": main()
