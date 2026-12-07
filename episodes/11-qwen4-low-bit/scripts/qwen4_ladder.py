#!/usr/bin/env python3
"""Episode 11 (Qwen4-35B-A3B at 1 and 2 bits): the speed ladder, on a standalone llama-server.

Like episode 07's moe_bench.py (llama-bench has no MoE cache and no --ple). Each call starts one server and appends
one JSON line with two measurements:
- cold: with --cold, the n-gram table (--table) is dropped from the OS page cache before the server starts
  (posix_fadvise DONTNEED, no root needed); the first request (512 tokens, no warm-up) gives the time to the first
  token (prompt_ms) and the generation speed with the table read from disk. fincore of the table is recorded before
  and after the drop, after the load and after that first request.
- warm: a warm-up, 3 × 512 tokens (ignore_eos, fixed seeds) and twice the prompt processing of a ~4,000-token prompt.
Also: peak VRAM (nvidia-smi), peak RAM in use (MemTotal - MemAvailable), swap-in (pswpin) over the whole call, and the
MTP acceptance rate (draft_n_accepted / draft_n) when the server reports it.

The prompts are the Portuguese ones of episode 07's moe_bench.py, kept as measured.

Usage, on the server machine:
  python3 qwen4_ladder.py --bin <llama.cpp>/bin --quant UD-IQ1_S --gguf-gb 9.75 --mtp off \
      --table <models>/Qwen4-35B-A3B-engram-IQ4_NL.gguf_file --cold --out ladder.jsonl --log x.log -- <server args>
  python3 qwen4_ladder.py --to-csv ladder.jsonl ladder.csv
  --dry-run prints the server command and exits.
"""
import argparse
import csv
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request

PROMPT = ("O faroleiro mantinha um diário havia trinta e um anos e nunca tinha escrito uma mentira. Quando o navio "
          "apareceu no horizonte, sem bandeira, sem luzes e sem ninguém no convés, ele ficou um bom tempo sentado à "
          "mesa antes de pegar a caneta. Escreveu a data, a hora e a direção do vento, e então parou. Continue a história:")
LONG = " ".join(["Registro do farol: o vento soprou de sudeste a doze nós, o mar estava calmo e a visibilidade era "
                 "boa até o fim da tarde, quando a neblina cobriu a ponta norte da ilha."] * 130) + " Resuma o registro."

COLUMNS = ["phase", "quant", "gguf_gb", "placement", "ubatch", "moe_cache_mib", "moe_cache_cpu_share", "mtp", "draft_n_max", "table", "ttft_s", "tg_tok_s", "tg_runs", "pp_tok_s",
           "accept_rate", "table_res_pct_before", "table_res_pct_after", "peak_vram_mib", "peak_ram_mib",
           "swap_in_mb", "status", "reason", "llama_cpp"]


def draft_n_max(mtp):
    """`off` -> empty; `n2` -> "2"."""
    return "" if mtp == "off" else mtp.lstrip("n")


def arg_value(args, flag):
    """The value of an option in the server command line ("" when it is not there)."""
    return args[args.index(flag) + 1] if flag in args else ""


def placement(args):
    """Where the experts go, from the server command line."""
    if "-ncmoe" in args:
        return f"experts of {arg_value(args, '-ncmoe')} layers in RAM"
    if "--moe-cache-mib" in args:
        return "all experts in RAM + MoE cache"
    return "--fit (automatic)"


def server_command(bin_dir, args, port):
    return [os.path.join(os.path.expanduser(bin_dir), "llama-server")] + list(args) + [
        "--host", "127.0.0.1", "--port", str(port)]


def http(port, path, body=None, timeout=1800):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def vram_mib():
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True).stdout
    return int(out.split()[0])


def ram_used_mib():
    info = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":")
            info[k] = int(v.split()[0])
    return (info["MemTotal"] - info["MemAvailable"]) // 1024


def pswpin():
    with open("/proc/vmstat") as f:
        for line in f:
            if line.startswith("pswpin "):
                return int(line.split()[1])
    return 0


def resident_pct(path):
    """How much of the file is in the OS page cache, by fincore (util-linux)."""
    out = subprocess.run(["fincore", "--bytes", "--noheadings", "--output", "RES,SIZE", path],
                         capture_output=True, text=True).stdout.split()
    return round(100 * int(out[0]) / int(out[1]), 2) if len(out) == 2 and int(out[1]) else None


def evict(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    finally:
        os.close(fd)


def accept(t):
    n, ok = t.get("draft_n"), t.get("draft_n_accepted")
    return round(ok / n, 3) if n else None


def ask(port, prompt, n, seed):
    return http(port, "/completion", {"prompt": prompt, "n_predict": n, "ignore_eos": True, "cache_prompt": False,
                                      "seed": seed})["timings"]


def measure(a, args):
    rec = {"quant": a.quant, "gguf_gb": a.gguf_gb, "mtp": a.mtp, "args": args, "ok": False, "cold": {}, "warm": {}}
    if a.cold:
        rec["cold"]["table_res_pct_initial"] = resident_pct(a.table)
        evict(a.table)
        rec["cold"]["table_res_pct_before"] = resident_pct(a.table)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    peak, stop, swap0 = {"vram": 0, "ram": 0}, threading.Event(), pswpin()

    def poll():
        while not stop.is_set():
            try:
                peak["vram"] = max(peak["vram"], vram_mib())
                peak["ram"] = max(peak["ram"], ram_used_mib())
            except Exception:
                pass
            time.sleep(0.5)

    t0 = time.time()
    with open(a.log, "w") as log:
        proc = subprocess.Popen(server_command(a.bin, args, port), stdout=log, stderr=subprocess.STDOUT)
    threading.Thread(target=poll, daemon=True).start()
    try:
        while True:
            if proc.poll() is not None:
                rec["error"] = f"llama-server exited ({proc.returncode}) before it was ready"
                return rec
            try:
                if http(port, "/health", timeout=5).get("status") == "ok":
                    break
            except OSError:
                pass
            if time.time() - t0 > 1200:
                rec["error"] = "not ready after 1200 s"
                return rec
            time.sleep(1)
        rec["load_s"] = round(time.time() - t0, 1)
        rec["llama_cpp"] = http(port, "/props").get("build_info")
        if a.cold:
            rec["cold"]["table_res_pct_after_load"] = resident_pct(a.table)
            t = ask(port, PROMPT, 512, 1)
            rec["cold"].update(ttft_s=round(t["prompt_ms"] / 1000, 2), tg_tok_s=round(t["predicted_per_second"], 2),
                               accept_rate=accept(t), table_res_pct_after=resident_pct(a.table))
        ask(port, PROMPT, 256, 100)
        tg = [ask(port, PROMPT, 512, seed) for seed in (1, 2, 3)]
        pp = [http(port, "/completion", {"prompt": LONG, "n_predict": 1, "cache_prompt": False, "seed": s})["timings"]
              for s in (1, 2)]
        n, ok = sum(t.get("draft_n") or 0 for t in tg), sum(t.get("draft_n_accepted") or 0 for t in tg)
        rec["warm"] = {"ttft_s": round(sum(t["prompt_ms"] for t in tg) / 3000, 2),
                       "tg_runs": [round(t["predicted_per_second"], 2) for t in tg],
                       "tg_tok_s": round(sum(t["predicted_per_second"] for t in tg) / 3, 2),
                       "pp_tok_s": round(sum(t["prompt_per_second"] for t in pp) / 2, 1),
                       "pp_n": pp[0]["prompt_n"], "accept_rate": round(ok / n, 3) if n else None,
                       "table_res_pct_after": resident_pct(a.table) if a.table else None}
        rec["ok"] = True
    except Exception as e:  # record it and go on to the next configuration
        rec["error"] = f"{type(e).__name__}: {e}"
    finally:
        stop.set()
        rec.update(peak_vram_mib=peak["vram"], peak_ram_mib=peak["ram"],
                   swap_in_mb=round((pswpin() - swap0) * 4 / 1024, 1))
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
            try:
                proc.wait(timeout=120)
            except subprocess.TimeoutExpired:
                proc.kill()
    return rec


def to_csv(src, dst):
    rows = []
    with open(src) as f:
        for line in f:
            r = json.loads(line)
            # a cold row only when the table was dropped (--cold records fincore before the server starts)
            for table in (("cold", "warm") if r.get("cold") else ("warm",)):
                m = r.get(table) or {}
                runs = m.get("tg_runs")
                args = r.get("args", [])
                rows.append({"phase": r.get("phase", ""), "quant": r["quant"], "gguf_gb": r["gguf_gb"],
                             "placement": placement(args), "ubatch": arg_value(args, "-ub"),
                             "moe_cache_mib": arg_value(args, "--moe-cache-mib"),
                             "moe_cache_cpu_share": arg_value(args, "--moe-cache-cpu-share"), "mtp": r["mtp"],
                             "draft_n_max": draft_n_max(r["mtp"]), "table": table, "ttft_s": m.get("ttft_s", ""),
                             "tg_tok_s": m.get("tg_tok_s", ""), "tg_runs": " ".join(map(str, runs)) if runs else "",
                             "pp_tok_s": m.get("pp_tok_s", ""), "accept_rate": m.get("accept_rate") or "",
                             "table_res_pct_before": m.get("table_res_pct_before", ""),
                             "table_res_pct_after": m.get("table_res_pct_after") or "",
                             "peak_vram_mib": r.get("peak_vram_mib", ""), "peak_ram_mib": r.get("peak_ram_mib", ""),
                             "swap_in_mb": r.get("swap_in_mb", ""), "status": "ok" if r.get("ok") else "error",
                             "reason": r.get("reason") or r.get("error", ""), "llama_cpp": r.get("llama_cpp", "")})
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def main():
    if sys.argv[1:2] == ["--to-csv"]:
        to_csv(sys.argv[2], sys.argv[3])
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True)
    ap.add_argument("--quant", required=True)
    ap.add_argument("--gguf-gb", type=float, required=True)
    ap.add_argument("--mtp", required=True, choices=["off", "n1", "n2", "n3"])
    ap.add_argument("--table")
    ap.add_argument("--cold", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    args = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if a.mtp != "off":
        args = args + ["--spec-type", "draft-mtp", "--spec-draft-n-max", draft_n_max(a.mtp)]
    if a.cold and not a.table:
        ap.error("--cold needs --table")
    if a.dry_run:
        print(" ".join(server_command(a.bin, args, 0)))
        return 0
    rec = measure(a, args)
    with open(a.out, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(json.dumps({k: rec.get(k) for k in ("quant", "mtp", "ok", "peak_vram_mib", "peak_ram_mib", "swap_in_mb",
                                              "error")} | {"cold_tg": rec["cold"].get("tg_tok_s"),
                                                           "cold_ttft": rec["cold"].get("ttft_s"),
                                                           "warm_tg": rec["warm"].get("tg_tok_s"),
                                                           "warm_pp": rec["warm"].get("pp_tok_s"),
                                                           "accept": rec["warm"].get("accept_rate")},
                     ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
