#!/usr/bin/env bash
# Episode 11 (Qwen4-35B-A3B at 1 and 2 bits): the speed ladder, run on the server machine with nothing else on the GPU.
# Each phase calls qwen4_ladder.py once per configuration; results/ladder.csv is the concatenation of every phase,
# converted with: python3 qwen4_ladder.py --to-csv <all phases>.jsonl ladder.csv
#
#   BIN=<llama.cpp>/bin MODELS=<dir with the GGUFs and the table> OUT=<results dir> ./ladder.sh <phase>
#
# Phases, in the order they were run (column "phase" of ladder.csv):
#   placement1  automatic placement (--fit) against all experts in RAM + MoE cache, ubatch 2048
#   placement2  ubatch 1024/512 and a smaller MoE cache, against the experts of 20 layers in RAM without a cache
#   share       the IQ1_S came out slower than the 2-bit quants: share 0 (the GPU computes every expert) and 0.5
#   ladder      the chosen placement of each quant × MTP (off, n2, n3), cold table then warm
#   mtp         MTP does not load with the ladder's cache (the draft context asks +571 MiB of compute buffers on the
#               GPU); here the cache is 1024 MiB smaller, with and without MTP, to compare on the same cache
#   cache       extra (2026-12-08): UD-IQ1_S with a 2688, 3072 and 3328 MiB MoE cache, interleaved, 3 runs each, warm
set -u
: "${BIN:?set BIN to the llama.cpp bin directory}" "${MODELS:?set MODELS}" "${OUT:?set OUT}"
HERE=$(cd "$(dirname "$0")" && pwd); L=(python3 "$HERE/qwen4_ladder.py")
TABLE=$MODELS/Qwen4-35B-A3B-engram-IQ4_NL.gguf_file
mkdir -p "$OUT"

# Sampling of the model card's thinking mode; 128k context, q8_0 KV cache, 8 threads. The ubatch goes per phase.
COMMON=(--ple "$TABLE" -ot per_layer_token_embd=CPU -fa on -c 131072 -ctk q8_0 -ctv q8_0 --cache-ram 2048
        --parallel 1 --threads 8 --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 --presence-penalty 0.0)
declare -A GGUF=([UD-IQ1_S]=$MODELS/Qwen4-35B-A3B-UD-IQ1_S-00001-of-00002.gguf
                 [UD-IQ2_XXS]=$MODELS/Qwen4-35B-A3B-UD-IQ2_XXS-00001-of-00002.gguf
                 [UD-Q2_K_XL]=$MODELS/Qwen4-35B-A3B-UD-Q2_K_XL-00001-of-00002.gguf)
declare -A GB=([UD-IQ1_S]=9.75 [UD-IQ2_XXS]=11.88 [UD-Q2_K_XL]=16.16)
# Placements chosen after placement2 and share:
# IQ1_S: share 0 (62.0 tok/s against 42.6 with 0.95: the CPU's 1-bit kernels are slow for the cache misses).
# IQ2_XXS: share 0.95 (55.1; 52.8 with 0). Q2_K_XL: cache 2048 (44.6 tok/s at 7056 MiB peak VRAM); cache 2688 gave
# 45.2 at 7692 MiB and ubatch 512 + cache 2688 gave 45.6 at 7338 MiB, within the ~7% spread between two runs of the
# same configuration (44.6 here, 47.8 in the ladder), so the one with the most VRAM headroom of the 8 GB card won.
declare -A POS=([UD-IQ1_S]="-ngl 99 -ub 1024 -cmoe --moe-cache-mib 2688 --moe-cache-cpu-share 0"
                [UD-IQ2_XXS]="-ngl 99 -ub 1024 -cmoe --moe-cache-mib 2688 --moe-cache-cpu-share 0.95"
                [UD-Q2_K_XL]="-ngl 99 -ub 1024 -cmoe --moe-cache-mib 2048 --moe-cache-cpu-share 0.95")
declare -A POSM=([UD-IQ1_S]="-ngl 99 -ub 1024 -cmoe --moe-cache-mib 1664 --moe-cache-cpu-share 0"
                 [UD-IQ2_XXS]="-ngl 99 -ub 1024 -cmoe --moe-cache-mib 1664 --moe-cache-cpu-share 0.95"
                 [UD-Q2_K_XL]="-ngl 99 -ub 1024 -cmoe --moe-cache-mib 1024 --moe-cache-cpu-share 0.95")

run() { local q=$1 mtp=$2 label=$3; shift 3
  echo "=== $q $mtp $label start $(date '+%F %T')"
  "${L[@]}" --bin "$BIN" --quant "$q" --gguf-gb "${GB[$q]}" --mtp "$mtp" --table "$TABLE" --out "$OUT/$PHASE.jsonl" \
     --log "$OUT/$PHASE-$q-$mtp-$label.log" "$@"
  echo "=== $q $mtp $label exit $? $(date '+%F %T')"; }

PHASE=${1:-}
case "$PHASE" in
  placement1)
    for q in UD-IQ1_S UD-IQ2_XXS; do
      run $q off fit -- -m "${GGUF[$q]}" "${COMMON[@]}" -ub 2048
      for c in 2688 4096; do
        run $q off cmoe-c$c-ub2048 -- -m "${GGUF[$q]}" "${COMMON[@]}" -ub 2048 -ngl 99 -cmoe --moe-cache-mib $c \
            --moe-cache-cpu-share 0.95
      done
    done ;;
  placement2)
    for q in UD-IQ1_S UD-IQ2_XXS UD-Q2_K_XL; do
      for cfg in "ub1024-c2048:-ub 1024 -cmoe --moe-cache-mib 2048 --moe-cache-cpu-share 0.95" \
                 "ub1024-c2688:-ub 1024 -cmoe --moe-cache-mib 2688 --moe-cache-cpu-share 0.95" \
                 "ub512-c2688:-ub 512 -cmoe --moe-cache-mib 2688 --moe-cache-cpu-share 0.95" \
                 "ub1024-ncmoe20:-ub 1024 -ncmoe 20"; do
        run $q off "${cfg%%:*}" -- -m "${GGUF[$q]}" "${COMMON[@]}" -ngl 99 ${cfg#*:}
      done
    done ;;
  share)
    for qs in "UD-IQ1_S:0" "UD-IQ1_S:0.5" "UD-IQ2_XXS:0" "UD-IQ2_XXS:0.5"; do q=${qs%%:*}; sh=${qs#*:}
      run $q off "s$sh" -- -m "${GGUF[$q]}" "${COMMON[@]}" -ngl 99 -ub 1024 -cmoe --moe-cache-mib 2688 \
          --moe-cache-cpu-share $sh
    done ;;
  ladder|mtp)
    for q in UD-IQ1_S UD-IQ2_XXS UD-Q2_K_XL; do
      if [ "$PHASE" = ladder ]; then P=${POS[$q]}; else P=${POSM[$q]}; fi
      for mtp in off n2 n3; do
        run $q $mtp "$PHASE" --cold -- -m "${GGUF[$q]}" "${COMMON[@]}" $P
      done
    done ;;
  cache)
    for rep in 1 2 3; do
      for c in 2688 3072 3328; do
        run UD-IQ1_S off "c$c-r$rep" -- -m "${GGUF[UD-IQ1_S]}" "${COMMON[@]}" -ngl 99 -ub 1024 -cmoe --moe-cache-mib $c \
            --moe-cache-cpu-share 0
      done
    done ;;
  *) echo "usage: $0 placement1|placement2|share|ladder|mtp|cache"; exit 2 ;;
esac
echo "=== ALL DONE $(date '+%F %T')"
