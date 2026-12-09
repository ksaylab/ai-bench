#!/usr/bin/env python3
"""Episode 12: generation speed of the two MiniCPM5-15B-A2.5B files through the router presets (phase "router" of
results/ladder.csv). For each model, interleaved, in 2 rounds: a 256-token warm-up (which also loads the model), then
3 × 512 tokens (ignore_eos, seeds 1, 2 and 3) of the same prompt as qwen4_ladder.py. Prints one line per model and
round in qwen4_ladder.py's record format, with the router preset's placement as `args`; save them as router.jsonl
next to cache.jsonl and final.jsonl for speed.sh --to-csv.

Usage, on the server machine with the router up:  python3 router_tg.py <dir of qwen4_ladder.py>
"""
import json
import subprocess
import sys
import urllib.request

sys.path.insert(0, sys.argv[1])
from qwen4_ladder import PROMPT  # noqa: E402


def post(path, body):
    r = urllib.request.Request("http://127.0.0.1:8080" + path, json.dumps(body).encode(),
                               {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=1800))


def gpu():
    return subprocess.run(["nvidia-smi", "--query-gpu=clocks.sm,temperature.gpu,power.draw", "--format=csv,noheader"],
                          capture_output=True, text=True).stdout.strip()


MODELS = {"minicpm5-15b-a2.5b-iq2m": ("IQ2_M", 5.81, ["-ngl", "99"]),
          "minicpm5-15b-a2.5b-q4km": ("Q4_K_M", 9.12, ["-ub", "1024", "-ngl", "99", "-cmoe", "--moe-cache-cpu-share",
                                                       "0.95", "--moe-cache-mib", "4096"])}

for rnd in (1, 2):
    for m, (quant, gb, args) in MODELS.items():
        post("/completion", {"model": m, "prompt": PROMPT, "n_predict": 256, "seed": 100})
        tg = [round(post("/completion", {"model": m, "prompt": PROMPT, "n_predict": 512, "seed": s,
                                         "ignore_eos": True})["timings"]["predicted_per_second"], 2) for s in (1, 2, 3)]
        print(json.dumps({"quant": quant, "gguf_gb": gb, "mtp": "off", "args": args, "ok": True, "cold": {},
                          "warm": {"tg_tok_s": round(sum(tg) / 3, 2), "tg_runs": tg},
                          "reason": f"through the router preset, round {rnd} of 2, interleaved; 512 tokens per seed 1, 2, 3",
                          "gpu": gpu()}), flush=True)
