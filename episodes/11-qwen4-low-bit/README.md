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
