# vLLM's OpenAI-compatible server as a Hugging Face Docker Space (needs GPU hardware to run).
# The model is not baked in: start.sh serves the one the Space variable MODEL_ID names (now
# Qwen/Qwen3.5-4B), so one Space can try one model after another. VLLM_VERSION, also a Space variable
# (passed as a build argument), picks a newer image when a model needs it.
ARG VLLM_VERSION=v0.32.0
FROM vllm/vllm-openai:${VLLM_VERSION}

# Spaces run the container as user 1000: give it a home it can write its caches to.
ENV HOME=/app \
    USER=user \
    HF_HOME=/app/.cache/huggingface \
    PORT=7860
WORKDIR /app
COPY start.sh /app/start.sh
# A checkout on Windows may give the script CRLF line ends, which bash cannot run.
RUN sed -i 's/\r$//' /app/start.sh && chown -R 1000:1000 /app
USER 1000

EXPOSE 7860
ENTRYPOINT ["bash", "/app/start.sh"]
