"""Look after the LLM Space (deploy/hf_vllm): see it, set a variable, restart it, read its logs, check it.

Usage: python scripts/hf_space.py <command>
  status             stage, hardware, variables, and whether its files match deploy/hf_vllm
  set NAME VALUE     set a Space variable (the Space restarts with it)
  hardware NAME      run on other hardware, e.g. l4x1 (billed per hour; the Space restarts)
  restart            restart the Space
  logs [--build] [--lines N]   the last log lines (run logs, or build logs)
  models             GET /v1/models the way the bot calls it (LLM_BASE_URL, LLM_API_KEY)

Reads HF_LLM_SPACE (e.g. your-org/cll-llm-vllm) and HF_TOKEN (a token that can write to it) from .env.
Never prints a token.
"""

from __future__ import annotations

import argparse
import itertools
import sys
from collections import deque
from pathlib import Path

import httpx
from dotenv import load_dotenv
from huggingface_hub import HfApi, hf_hub_download

from cll_bot.core.env import env_str

LOCAL = Path(__file__).resolve().parent.parent / "deploy" / "hf_vllm"


def status(api: HfApi, space: str) -> None:
    runtime = api.get_space_runtime(space)
    print(f"space:     {space}")
    print(f"stage:     {runtime.stage}")
    print(f"hardware:  {runtime.hardware} (requested {runtime.requested_hardware})")
    print(f"sleeps after: {runtime.sleep_time} s" if runtime.sleep_time else "sleeps after: never")
    for key, variable in sorted(api.get_space_variables(space).items()):
        print(f"variable   {key}={variable.value}")
    for name in sorted(api.list_repo_files(space, repo_type="space")):
        local = LOCAL / name
        if not local.is_file():
            print(f"file       {name}: only on the Space")
            continue
        remote = Path(hf_hub_download(space, name, repo_type="space"))
        same = _lines(remote) == _lines(local)
        print(f"file       {name}: {'same as' if same else 'DIFFERENT from'} deploy/hf_vllm")


def logs(api: HfApi, space: str, build: bool, lines: int) -> None:
    sys.stdout.reconfigure(errors="replace")  # progress bars use characters a Windows console lacks
    for line in deque(itertools.islice(api.fetch_space_logs(space, build=build), 100_000), maxlen=lines):
        print(line.rstrip())


def models(base_url: str, api_key: str) -> None:
    response = httpx.get(f"{base_url}/models", headers={"Authorization": f"Bearer {api_key}"}, timeout=60)
    print(f"HTTP {response.status_code}")
    if response.is_success:
        for model in response.json().get("data", []):
            print(f"serves     {model['id']} (max length {model.get('max_model_len')})")


def _lines(path: Path) -> list[str]:
    """The file's lines without line ends, so a Windows checkout compares equal."""
    return path.read_text(encoding="utf-8").splitlines()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status")
    setter = commands.add_parser("set")
    setter.add_argument("name")
    setter.add_argument("value")
    commands.add_parser("hardware").add_argument("name")
    commands.add_parser("restart")
    reader = commands.add_parser("logs")
    reader.add_argument("--build", action="store_true")
    reader.add_argument("--lines", type=int, default=40)
    commands.add_parser("models")
    args = parser.parse_args()

    load_dotenv()
    if args.command == "models":
        models(env_str("LLM_BASE_URL"), env_str("LLM_API_KEY", ""))
        return
    api, space = HfApi(token=env_str("HF_TOKEN")), env_str("HF_LLM_SPACE")
    if args.command == "status":
        status(api, space)
    elif args.command == "set":
        api.add_space_variable(space, args.name, args.value)
        print(f"set {args.name}; the Space restarts")
    elif args.command == "hardware":
        runtime = api.request_space_hardware(space, args.name)
        print(f"requested {runtime.requested_hardware}; stage: {runtime.stage}")
    elif args.command == "restart":
        print(f"stage: {api.restart_space(space).stage}")
    else:
        logs(api, space, args.build, args.lines)


if __name__ == "__main__":
    main()
