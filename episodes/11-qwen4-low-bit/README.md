# Episode 11: Qwen4 at 1 bit

Qwen4-35B-A3B (Qwen, Apache-2.0) is a 35B mixture-of-experts model with 3B active parameters (256 experts, 8 routed
and 1 shared), a hybrid of linear attention (Gated DeltaNet) and sparse attention, a built-in MTP layer (2B) and a
20B-value table of n-gram embeddings ("engram"). Its card has no benchmark scores yet.

unsloth publishes each quant as two files: the weights, and the n-gram table alone. Every quant up to UD-Q4_K_XL
carries the same IQ4_NL table (11.52 GB), also published on its own. llama-server loads that file with `--ple`, and
`-ot per_layer_token_embd=CPU` keeps it off the GPU, read through mmap. Here the three quants load that one file; their
own table files were not downloaded.

The PC has an RTX 2060 Super (8 GB) and 16 GB of RAM. The episode keeps to 1 and 2 bits and puts speed first:

1. **Speed ladder** (`results/ladder.csv`): UD-IQ1_S (9.75 GB), UD-IQ2_XXS (11.88 GB) and UD-Q2_K_XL (16.16 GB) on
   `llama-server`, the same way the batteries run (llama-bench has no MoE cache or `--ple`). It measures generation
   and prompt processing, with and without MTP, with the n-gram table cold (dropped from the OS page cache before the
   server starts) and warm, and how much of the table ends up in the page cache.
2. **Batteries**: v4 of `agent`, `chat_pt` and `rag`, 3 runs, on the two ends of the ladder, `qwen4-35b-a3b-iq1s`
   and `qwen4-35b-a3b-q2kxl`, against `ornith1.5-9b` and `qwen3.6-35b-a3b`. Those two are the runs of episode 10
   (same llama.cpp build, presets, GGUF and sampling), copied here with `aibench copy-run`.

The questions:
- How fast is Qwen4 at 1 and 2 bits on an 8 GB card, does MTP help there, and does reading the table from the SSD
  slow it down?
- How much does the 1-bit file lose against the 2-bit one, and does either beat `qwen3.6-35b-a3b` (the same size, one
  generation older) and `ornith1.5-9b`?

llama.cpp: v1.1.1 (build 12977) for every run, as in episode 10. unsloth revision `400b911` of
`unsloth/Qwen4-35B-A3B-GGUF`.

## Speed ladder (2026-12-07)

`results/ladder.csv` has every measurement, in six phases: `placement-1` and `placement-2` (where the experts go),
`share` (who computes the MoE cache misses), `ladder` (the three quants, each in its best placement, with MTP off, 2
and 3 draft tokens, the n-gram table cold and warm), `mtp` (MTP on and off with a 1 GiB smaller cache, so the draft
context fits) and `cache` (one of the extras below). Each row is the server's own timing: 3 × 512 generated tokens
and 2 × a ~4,000-token prompt when warm, and the first 512-token answer right after the server starts when cold. The
`placement` column says where the experts went, and `reason` why a configuration failed. The scripts are in
`scripts/`: `ladder.sh` runs each phase and `qwen4_ladder.py` takes one measurement (it starts the server, drops the
table from the page cache, records fincore, VRAM, RAM and swap) and converts the results to CSV.

| Quant | Main file | Generation, warm | Generation, cold | Time to first token, cold | Prompt | VRAM |
| --- | --- | --- | --- | --- | --- | --- |
| UD-IQ1_S | 9.75 GB | 62.0 tok/s | 60.0 tok/s | 1.08 s | 1,105 tok/s | 7138 MiB |
| UD-IQ2_XXS | 11.88 GB | 54.2 tok/s | 53.3 tok/s | 1.14 s | 1,076 tok/s | 7350 MiB |
| UD-Q2_K_XL | 16.16 GB | 47.8 tok/s | 39.0 tok/s | 2.87 s | 876 tok/s | 7054 MiB |

- **Placement.** `--fit` does not work with the table off the GPU: it stops with "tensor_buft_overrides already set
  by user" and the load tries to put the whole model on the GPU (out of memory). With `-ngl 99 -ncmoe 20` (the experts
  of 20 layers in RAM, the rest on the GPU) none of the three loaded: UD-IQ1_S ran out of memory for the compute
  buffers, the two 2-bit quants for the weights. All three quants run with every expert in RAM and the MoE cache, at
  ubatch 1024: at ubatch 2048 (qwen3.6-35b-a3b's preset) UD-IQ1_S ran out of VRAM in cuBLAS processing the
  ~4,000-token prompt, UD-IQ2_XXS on its warm-up request, and a 4096 MiB cache did not load.
- **MoE cache size.** UD-IQ1_S and UD-IQ2_XXS use 2688 MiB. UD-Q2_K_XL uses 2048 MiB (44.6 tok/s at 7056 MiB of
  VRAM): 2688 MiB gave 45.2 tok/s at 7692 MiB, +1.3% for 636 MiB less headroom on the 8 GB card, and the same
  configuration measured 44.6 tok/s in `placement-2` and 47.8 in `ladder`, a ~7% spread between runs, larger than
  that gain.
- **The 1-bit file is the fastest only if the GPU computes the cache misses.** With `moe-cache-cpu-share` 0.95, as
  qwen3.6-35b-a3b runs, UD-IQ1_S generated 42.6 tok/s, slower than UD-IQ2_XXS (55.1) and UD-Q2_K_XL (45.2). With
  share 0 it generates 62.0. UD-IQ2_XXS does not gain from it (52.8 with share 0).
- **MTP makes it slower here.** At the presets' cache size the server does not start with MTP: the draft context
  needs more GPU memory. With a 1 GiB smaller cache it starts, and on that same cache MTP loses in all three quants:
  UD-IQ1_S 57.8 tok/s without it, 50.4 with 2 draft tokens and 44.9 with 3; UD-IQ2_XXS 53.4, 46.3 and 38.7;
  UD-Q2_K_XL 40.6, 34.5 and 32.4. Between 27% and 46% of the draft tokens are accepted in the warm measurements (24%
  to 47% cold). The batteries run without MTP.
- **The table barely costs anything cold, except where RAM is short.** With the table dropped from the page cache,
  the first answer of UD-IQ1_S generates at 60.0 tok/s against 62.0 warm, and UD-IQ2_XXS at 53.3 against 54.2.
  UD-Q2_K_XL drops to 39.0 against 47.8: its main file (16.16 GB, 15.05 GiB) and the table (11.52 GB) together are
  far more than the PC's 15.5 GiB of RAM. Each cold figure is a single 512-token answer; the `mtp` phase repeats the
  pattern on another cache size (UD-Q2_K_XL 35.5 cold against 40.6 warm, UD-IQ1_S 57.2 against 57.8).
- **How much of the table stays in the page cache.** After the ladder's warm measurements (two prompts), 0.77% to
  0.88% of the table was in the page cache. Before the battery runs of `qwen4-35b-a3b-iq1s` it was 0.21%; after its
  three runs, 11.87% (1.37 GB of 11.52 GB, `results/table-cache.csv`). `qwen4-35b-a3b-q2kxl` ran next, starting from
  those 11.87%, and ended at 1.11%, probably because its larger main file pushes the table out of the page cache.

## Results (2026-12-07)

| Model | GGUF | `agent` | `chat_pt` | `rag` | Gen tok/s | s per answer | VRAM |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `qwen4-35b-a3b-iq1s@think-2048` | 9.75 GB + table | 95.0% | 83.3% | 91.2% | 56 | 5.05 | 7136 MiB |
| `qwen4-35b-a3b-q2kxl@think-2048` | 16.16 GB + table | 90.0% | 92.4% | 93.0% | 40 | 6.80 | 7054 MiB |
| `ornith1.5-9b@think-2048` | | 96.7% | 86.4% | 93.0% | 77 | 6.35 | 7700 MiB |
| `qwen3.6-35b-a3b@think-2048` | | 76.7% | 92.4% | 94.7% | 36 | 21.27 | 7328 MiB |

Gen tok/s is `avg_gen_tok_s` and s per answer is `avg_time_s`, both in the `agent` row of `results/scores.csv`; VRAM
is `peak_vram_mib`. Verdicts are in `results/verdicts.md`. No run has errors. The `ornith1.5-9b` and
`qwen3.6-35b-a3b` runs are episode 10's (`copied_from` in their `meta.json`).

- **Qwen4 at 1 bit is Good for `agent` and `rag`, and Unstable for `chat_pt`.** `qwen4-35b-a3b-iq1s` scores 95.0% in
  `agent` (90.0% to 100.0% across runs), 91.2% in `rag` and 83.3% in `chat_pt`, whose runs (77.3% to 90.9%) fall on
  both sides of the 80% threshold; it is also borderline there, less than one case above it. `qwen4-35b-a3b-q2kxl` is
  Good for all three, `chat_pt` with mixed tiers (77.8% of the easy cases).
- **1 bit against 2 bits.** The 1-bit file is 5.0 points above in `agent` (95.0% against 90.0%), 9.1 below in
  `chat_pt` (83.3% against 92.4%) and 1.8 below in `rag`. The run ranges overlap in all three, so with 3 runs none of
  the differences is clear. It generates 1.4 times faster (56 against 40 tok/s) and answers an `agent` case in 5.05 s
  against 6.80 s. Its `chat_pt` failures are mostly dates and premises: `false_premise_holiday` in 3 of 3 runs,
  `deadline_tiradentes` and `flight_duration` in 2. The 2-bit file's `agent` failures are refunds:
  `refund_budget_skip` and `refund_half_late_over_50` in 2 of 3. Both miss `purchase_exact_threshold` (`rag`) in all
  three runs.
- **Against qwen3.6-35b-a3b, the same size one generation earlier.** Both Qwen4 files are well above it in `agent`
  (95.0% and 90.0% against 76.7%, where qwen3.6 is Unstable and borderline); in `chat_pt` the 2-bit file ties it
  (92.4%, both with mixed tiers) and the 1-bit one is 9.1 below; in `rag` the 2-bit file is 1.7 below and the 1-bit
  one 3.5. They are much faster: an `agent` answer takes 5.05 s and 6.80 s against 21.27 s, a `rag` answer 5.67 s
  and 7.79 s against 41.53 s.
- **Qwen4 writes much less in `agent` and `rag`.** An `agent` answer averages 240 generated tokens (1 bit) and 199 (2
  bits), against 605 for qwen3.6-35b-a3b and 443 for ornith1.5-9b; a `rag` answer 229 and 202, against 1,322 and 299
  (mean `completion_tokens` in `results/executions.csv`, reasoning included). In `chat_pt` the 2-bit file still writes
  less (279 against 1,102 and 463), but the 1-bit one writes more than ornith1.5-9b (494). That is most of the speed
  gain over
  qwen3.6-35b-a3b, and why `qwen4-35b-a3b-iq1s` answers an `agent` case faster than `ornith1.5-9b` (5.05 s against
  6.35 s) while generating fewer tokens per second (56 against 77).
- **Against ornith1.5-9b.** In `agent` ornith1.5-9b (96.7%, Good for the easy cases only: 77.8% of the medium ones)
  and `qwen4-35b-a3b-iq1s` (95.0%) are less than one case's worth apart (5 points, 20 cases) and their runs overlap
  (95.0% to 100.0% against 90.0% to 100.0%): a tie at 3 runs. ornith1.5-9b generates fastest. `qwen4-35b-a3b-q2kxl`
  is above it in `chat_pt` (92.4% against 86.4%) and equal in `rag` (93.0%).
- **Energy.** One `agent` run (20 cases) takes 3.66 Wh with `qwen4-35b-a3b-iq1s`, 4.27 with `qwen4-35b-a3b-q2kxl`,
  5.24 with `ornith1.5-9b` and 11.89 with `qwen3.6-35b-a3b` (`wh_per_run`).

## Extras (2026-12-08)

Two follow-ups on `qwen4-35b-a3b-iq1s`, after the episode, on the same PC, llama.cpp build and GGUF.

- **A 4096-token reasoning budget does not change the `chat_pt` score.** The run
  `results/runs/2026-12-08-0934-pc-rtx2060-qwen4-35b-a3b-iq1s-think4096-v4` sends `--thinking 4096` instead of 2048
  (the results name it `qwen4-35b-a3b-iq1s@think-4096`). It scores 18, 20 and 17 of 22, exactly as with 2048 (83.3%,
  Unstable, borderline), and fails the same cases in the same repeats. With the seeds fixed, 60 of the 66 answers have
  the same number of generated tokens as with 2048; the other 6 are the answers that reached the 2048 budget. With 4096,
  five of them think to 4,066 to 4,243 generated tokens (4 reach the new budget) and one, `incident_summary`, to 2,397.
  None changes its result: the five that failed still fail, `false_premise_holiday` in all three repeats, and
  `weekday_of_date` (repeat 2) passes with both budgets. A `chat_pt` answer takes 11.38 s instead of 8.59 s (+32%)
  for no gain. The batteries keep 2048.
- **A larger MoE cache is slightly faster.** Phase `cache` of `results/ladder.csv`: 2688 (the ladder's), 3072 and
  3328 MiB interleaved, 3 runs each, share 0, ubatch 1024, warm table, no MTP (`scripts/ladder.sh cache`). Generation
  averages 62.0, 63.0 and 63.5 tok/s (+1.6% and +2.4%), with every run within 0.7 tok/s of its size's average, and
  peak VRAM is 7138, 7522 and 7778 MiB. The PC's `qwen4-35b-a3b-iq1s` preset now uses 3072 MiB, which keeps 428 MiB
  of headroom under the 7950 MiB the presets stay within; 3328 would add 0.8% and leave 172 MiB. The scores above were
  measured with 2688 MiB: the cache changes the speed, not the answers.

Files: `results/scores.csv`, `results/verdicts.md`, `results/executions.csv`, `results/runs/`, `results/ladder.csv`,
`results/table-cache.csv`.
