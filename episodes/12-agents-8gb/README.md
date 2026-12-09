# Episode 12: agents on 8 GB

Episode 09 asked whether a 1 GB model made for agents can do the job: mini-agent-v2 scored below the floor, and
`lfm3-1.7b` scored 90% in `agent`. This episode asks the same of models made for agents that use most of an 8 GB
card:

- **MiniCPM5-15B-A2.5B** (OpenBMB, Apache-2.0): a mixture-of-experts model with 15B parameters and 2.5B active (160
  experts, 16 routed and 1 shared), hybrid reasoning on by default and native tool calling. Two files:
  - the community IQ2_M (`Gaym/MiniCPM5-15B-A2.5B-GGUF`, revision `55f74d8`, 5.81 GB, imatrix), all on the GPU;
  - the official Q4_K_M (`openbmb/MiniCPM5-15B-A2.5B-GGUF`, revision `9f0e57b`, 9.12 GB), with every expert in RAM
    and a MoE cache on the GPU, the way `qwen3.6-35b-a3b` and Qwen4 run here.
- **NVIDIA Nemotron 3.5 Bolt E2B** (OpenMDW-1.1): a post-train of Gemma 4 E2B with 5B parameters and 2B effective,
  reasoning on by default. The official Q4_K_M (`nvidia/NVIDIA-Nemotron-3.5-Bolt-E2B-2GB`, revision `2d9e14b`,
  4.09 GB, despite the name), all on the GPU.

They run against `lfm3-1.7b` and `ornith1.5-9b` on the v4 batteries of `agent`, `chat_pt` and `rag`, 3 runs each, with
a 2048-token reasoning budget (`thinking = 2048`).

The questions:
- Does a model made for agents that fills the card beat the 1.7B `lfm3-1.7b`?
- How much does MiniCPM5 lose at 2 bits on the GPU against the official 4-bit file with its experts in RAM, in score
  and in speed?

llama.cpp: v1.1.1 (build 12977) for every run. `ornith1.5-9b` is the episode 10 run (same build, preset, GGUF and
sampling), copied with `aibench copy-run`. `lfm3-1.7b` runs again: its episode 09 run was on build 12774.

SenseNova-Loop-9B was planned for this episode and left out: its 8 GB GGUF only loads in a patched fork of llama.cpp,
and every run here is on the official build.
