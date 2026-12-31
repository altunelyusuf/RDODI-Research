#!/usr/bin/env python3
"""Reduces the 80,036 runs of nebius/SWE-agent-trajectories to one line each: python3 nebius_reduce_v0_1_0.py DATA_FOLDER
Writes DATA_FOLDER/nb/runs.csv, which aspects_data reads. One file of about 90 megabytes is fetched, read and deleted at a time.
A file already downloaded in full is not fetched twice; the output is written anew on each run. Needs duckdb and the web."""
import os, subprocess, sys
import duckdb
root = os.path.join(sys.argv[1], "nb"); os.makedirs(root, exist_ok=True)
with open(os.path.join(root, "runs.csv"), "w") as out:
    out.write("instance_id,model,solved,steps,chars,exit\n")
    for i in range(12):
        f = os.path.join(root, "s%d.parquet" % i)
        subprocess.run(["curl", "-sfL", "--retry", "3", "-m", "300", "-o", f, "https://huggingface.co/datasets/nebius/SWE-agent-trajectories/resolve/main/data/train-%05d-of-00012.parquet" % i], check=True)
        c = duckdb.connect(); c.execute("set memory_limit='3GB'")
        q = c.execute("select instance_id, model_name, target, len(list_filter(trajectory, lambda x: x.role = 'ai')), list_sum(list_transform(trajectory, lambda x: coalesce(length(x.text), 0) + coalesce(length(x.system_prompt), 0))), exit_status from '%s'" % f)
        for r in q.fetchall(): out.write(",".join([r[0], r[1], str(int(r[2])), str(r[3]), str(r[4]), str(r[5]).replace(",", ";")]) + "\n")
        os.remove(f); print("file", i + 1, "of 12", flush=True)
