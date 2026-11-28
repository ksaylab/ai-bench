# Episode 9: Can a 1 GB model run an agent?

Two small models built for agents and tool calling, on the PC with the RTX 2060 Super:

- `mini-agent-v2` (F-A-I-L): a QLoRA fine-tune of Qwen2.5-Coder-1.5B-Instruct for native tool calls, Bash and
  small Python functions; Q4_K_M, 986 MB; English only; no reasoning mode. Its card reports BFCL non-live 86.2%
  against 52.7% for its base (bf16, greedy decoding).
- `minicpm5-2b` (OpenBMB): a 2.5B dense model with a thinking mode, made for local assistants, coding agents and tool
  use; Q8_0, 2.68 GB; English and Chinese on its card.

They run next to three small models of episode 08: `lfm3-1.7b`, `gemma4-e4b` and `neohorse-4b`, with the same GGUF,
sampling, seed and thinking budget (2048 tokens) as there.

The questions:
- Does a 1 GB model made for tool calls pass the `agent` battery as well as the small models already tested?
- What does it lose in `chat_pt` and `rag`, which it was not trained for?
- Does MiniCPM5-2B, twice its size and with thinking, do better?

Batteries: v4 of `agent`, `chat_pt` and `rag` (`cases/versions.csv`), 3 runs per model. The battery version is in
`battery_version` in `results/scores.csv` and under `results/verdicts.md`.

llama.cpp: v1.1.0 (build 12774) for all five models. Episode 08 ran on v1.0.0, so the three comparison models were
run again here; their episode 08 scores are not mixed into these results.

## Files

- `models.toml`: the five models, with pinned sampling and where it comes from.

Commands: [HOW-TO-RUN.md](../../HOW-TO-RUN.md).
