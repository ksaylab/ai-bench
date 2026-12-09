#!/usr/bin/env bash
# Episode 12 (agents on 8 GB): the short speed measurement of the two MiniCPM5-15B-A2.5B files, run on the server
# machine with nothing else on the GPU (the router stopped). It reuses episode 11's qwen4_ladder.py without the n-gram
# table: one standalone llama-server per call, a warm-up, 3 × 512 tokens (ignore_eos, fixed seeds), twice the prompt
# processing of a ~4,000-token prompt, peak VRAM, peak RAM in use and swap-in.
#
#   BIN=<llama.cpp>/bin MODELS=<dir with the GGUFs> OUT=<results dir> [CTX=131072] [CACHE=<MiB>] ./speed.sh <phase>
#   ./speed.sh --to-csv <OUT> <ladder.csv>     # every <phase>.jsonl of OUT, with the phase column, into one CSV
#
# Phases, in the order they are run (column "phase" of ladder.csv):
#   cache  the official Q4_K_M (9.12 GB) with every expert in RAM and a MoE cache of 2688, 3072, 3584 and 4096 MiB on
#          the GPU, interleaved, 3 rounds each; the largest cache with peak VRAM <= 7950 MiB and no swap goes to the
#          router preset
#   final  the community IQ2_M (5.81 GB) all on the GPU and the Q4_K_M with the chosen cache (CACHE), the same
#          measurement for both
#   router (not run by this script) router_tg.py through the router presets, the two files interleaved in 2 rounds:
#          the final phase gave 62.1 against 76.7 tok/s, with the IQ2_M falling from 72 to 57 over its three answers;
#          the speed of each 512-token answer depends on the text (seed 2 gives ~64 tok/s on the IQ2_M every time)
# DRY_RUN=1 prints the server commands and runs nothing.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
L=(python3 "$HERE/../../11-qwen4-low-bit/scripts/qwen4_ladder.py")

if [ "${1:-}" = "--to-csv" ]; then
  OUT=$2 DST=$3
  python3 - "$OUT" <<'EOF' > "$OUT/all.jsonl"
import json, pathlib, sys
for phase in ("cache", "final", "router"):
    p = pathlib.Path(sys.argv[1]) / f"{phase}.jsonl"
    if p.exists():
        for line in p.read_text().splitlines():
            print(json.dumps(json.loads(line) | {"phase": phase}, ensure_ascii=False))
EOF
  "${L[@]}" --to-csv "$OUT/all.jsonl" "$DST" || exit 1
  # qwen4_ladder.py calls a row without a MoE cache "--fit (automatic)"; here every such row ran with -ngl 99
  python3 - "$DST" <<'FIX'
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
for r in rows:
    if r["placement"] == "--fit (automatic)":
        r["placement"] = "all on the GPU (-ngl 99)"
with open(sys.argv[1], "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
FIX
  exit 0
fi

PHASE=${1:-}
case "$PHASE" in cache|final) ;; *) echo "usage: $0 cache|final  or  $0 --to-csv <OUT> <ladder.csv>"; exit 2 ;; esac
: "${BIN:?set BIN to the llama.cpp bin directory}" "${MODELS:?set MODELS}" "${OUT:?set OUT}"
mkdir -p "$OUT"
DRY=(--mtp off); [ -n "${DRY_RUN:-}" ] && DRY+=(--dry-run)

# Sampling of the MiniCPM5 card's thinking mode (top_k not stated: off); the context and KV cache of the router's
# global section; 8 threads, 1 slot. Each file keeps the ubatch of its router preset: the default (512) for the IQ2_M,
# all on the GPU (with 1024 its compute buffers do not fit), and 1024 for the Q4_K_M, the size episode 11 chose with
# the experts in RAM.
COMMON=(-fa on -c "${CTX:-131072}" -ctk q8_0 -ctv q8_0 --cache-ram 2048 --parallel 1 --threads 8
        --temp 1.0 --top-p 0.95 --top-k 0 --min-p 0.0)
gb() { case $1 in IQ2_M) echo 5.81 ;; Q4_K_M) echo 9.12 ;; esac; }
RAMCACHE="-ub 1024 -ngl 99 -cmoe --moe-cache-cpu-share 0.95 --moe-cache-mib"

run() { local q=$1 label=$2; shift 2
  echo "=== $q $label start $(date '+%F %T')"
  "${L[@]}" --bin "$BIN" --quant "$q" --gguf-gb "$(gb "$q")" --out "$OUT/$PHASE.jsonl" \
     --log "$OUT/$PHASE-$q-$label.log" "${DRY[@]}" -- -m "$MODELS/MiniCPM5-15B-A2.5B-$q.gguf" "${COMMON[@]}" "$@"
  echo "=== $q $label exit $? $(date '+%F %T')"; }

case "$PHASE" in
  cache)
    for rep in 1 2 3; do
      for c in 2688 3072 3584 4096; do
        run Q4_K_M "c$c-r$rep" $RAMCACHE $c
      done
    done ;;
  final)
    : "${CACHE:?set CACHE to the MoE cache chosen in the cache phase}"
    run IQ2_M gpu -ngl 99
    run Q4_K_M "c$CACHE" $RAMCACHE "$CACHE" ;;
esac
echo "=== ALL DONE $(date '+%F %T')"
