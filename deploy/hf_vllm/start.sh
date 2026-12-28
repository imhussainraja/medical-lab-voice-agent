#!/usr/bin/env bash
# Starts vLLM's OpenAI-compatible server (/v1/chat/completions, /v1/models) for the model the Space
# variables name:
#   MODEL_ID       required: a Hugging Face model id, e.g. Qwen/Qwen3.5-9B
#   MAX_MODEL_LEN  context length to reserve memory for (default 8192; a model's own maximum often
#                  does not fit the GPU)
#   VLLM_ARGS      more `vllm serve` flags for this model, split on spaces (write JSON without spaces)
#   HF_TOKEN       Space secret, only for gated or private models
set -euo pipefail

: "${MODEL_ID:?set the Space variable MODEL_ID to the model to serve}"

# With the Space's persistent storage, downloaded weights survive restarts.
if [ -d /data ] && [ -w /data ]; then
  export HF_HOME=/data/huggingface
fi

read -r -a extra <<< "${VLLM_ARGS:-}"
echo "Serving ${MODEL_ID} (max length ${MAX_MODEL_LEN:-8192}, extra flags: ${VLLM_ARGS:-none})"
exec vllm serve "${MODEL_ID}" \
  --host 0.0.0.0 \
  --port "${PORT:-7860}" \
  --max-model-len "${MAX_MODEL_LEN:-8192}" \
  "${extra[@]}"
