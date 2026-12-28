---
title: CLL LLM vLLM
emoji: 🧪
colorFrom: indigo
colorTo: green
sdk: docker
app_port: 7860
startup_duration_timeout: 1h
pinned: false
---

# vLLM server for the CLL voice bot

An OpenAI-compatible chat API served by [vLLM](https://docs.vllm.ai): the LLM that drives the bot's
LiveKit agents (`src/cll_bot/adapters/livekit_agents/`), with tool calling. The model is not baked into
the image: Space variables choose it. It now serves `Qwen/Qwen3.5-4B`.

## Settings

| Space setting | Kind | Meaning |
| --- | --- | --- |
| `MODEL_ID` | variable, required | Hugging Face model id to serve, e.g. `Qwen/Qwen3.5-4B` |
| `MAX_MODEL_LEN` | variable | Context length to reserve memory for (default 8192) |
| `VLLM_ARGS` | variable | More `vllm serve` flags for this model, split on spaces |
| `VLLM_VERSION` | variable | `vllm/vllm-openai` image tag (default in the Dockerfile); changing it rebuilds |
| `HF_TOKEN` | secret | Only for gated or private models |

### Qwen3.5-4B on `l4x1` (24 GB) with tool calling, now

```
MODEL_ID=Qwen/Qwen3.5-4B
VLLM_ARGS=--dtype bfloat16 --language-model-only --enable-auto-tool-choice --tool-call-parser qwen3_coder --default-chat-template-kwargs {"enable_thinking":false} --override-generation-config {"temperature":0}
```

- `--enable-auto-tool-choice --tool-call-parser qwen3_coder`: the agents call tools (the Qwen3.5 model
  card's parser). Without them vLLM refuses requests that offer tools.
- bfloat16 needs an L4 or newer: a T4 has none (seen 2026-11-19: "Bfloat16 is only supported on GPUs with
  compute capability of at least 8.0"). For a T4, see below.
- Weights 8.7 GiB (with the vision encoder), so the L4 needs no memory limits.
- `--language-model-only` leaves out the vision encoder (text only).
- Thinking is on by default in Qwen3.5; `enable_thinking` false turns it off for every request.
- `--override-generation-config` makes temperature 0 the default for a request that sends none (the
  bot sends `LLM_TEMPERATURE`, 0 by default).

### Qwen3.5-4B on `t4-small` (16 GB), tried 2026-11-23

```
MODEL_ID=Qwen/Qwen3.5-4B
VLLM_ARGS=--dtype float16 --max-num-seqs 16 --language-model-only --enable-auto-tool-choice --tool-call-parser qwen3_coder --default-chat-template-kwargs {"enable_thinking":false} --override-generation-config {"temperature":0}
```

- `--dtype float16` (half precision): a T4 has no bfloat16; the weights are cast at load.
- `--max-num-seqs 16`: with the default 256, start-up fails ("max_num_seqs (256) exceeds available Mamba
  cache blocks (180)"); the T4 leaves 2.9 GiB for the KV cache.
- No FlashAttention on a T4 (compute capability 7.5): vLLM uses `TRITON_ATTN`. Start-up takes about
  9 minutes (most of it CUDA graph memory profiling).
- The same `cll_forms` call: a turn took 3.2 to 18.6 s (median about 8 s) against 2.4 to 14 s (median about
  4 s) on the L4.

### Qwen3.5-9B on `l4x1` (24 GB), before

```
MODEL_ID=Qwen/Qwen3.5-9B
VLLM_ARGS=--dtype bfloat16 --language-model-only --max-num-seqs 8 --max-num-batched-tokens 2048 --default-chat-template-kwargs {"enable_thinking":false}
```

- `--language-model-only` leaves out the vision encoder (text only).
- `--max-num-seqs 8 --max-num-batched-tokens 2048`: without them vLLM ran out of GPU memory on the L4
  while measuring the model (weights 16.7 GiB). With them the KV cache is 1.49 GiB (about 34k tokens,
  4 requests of 8k at once). It writes about 9 to 13 tokens/s on the L4.
- Thinking is on by default in Qwen3.5; `enable_thinking` false turns it off for every request.

The hardware must be a GPU with room for the model's weights plus its cache. With persistent storage
attached, weights are kept in `/data` across restarts; without it they download on every start.

## Look after it

From the bot's repository, with `HF_LLM_SPACE` and a token that can write to the Space (`HF_TOKEN`) in
`.env`:

```
python scripts/hf_space.py status           # stage, hardware, variables, files compared with this folder
python scripts/hf_space.py set VLLM_ARGS "..."   # the Space restarts with it
python scripts/hf_space.py restart
python scripts/hf_space.py logs             # the last run log lines; --build for the build
python scripts/hf_space.py models           # GET /v1/models as the bot calls it
hf upload your-org/cll-llm-vllm deploy/hf_vllm . --repo-type space   # changed files: rebuild
```

## Calling it

The Space is private: send a Hugging Face token that can read it.

```
POST https://<owner>-<space name>.hf.space/v1/chat/completions
Authorization: Bearer hf_...
{"model": "<MODEL_ID>", "messages": [{"role": "user", "content": "..."}]}
```

`GET /v1/models` lists the served model. The bot calls it with
`LLM_BASE_URL=https://your-org-cll-llm-vllm.hf.space/v1`, `LLM_MODEL=Qwen/Qwen3.5-4B` and the token in
`LLM_API_KEY`.

A request to the Space's URL wakes it when it sleeps, and its GPU bills while it runs.
