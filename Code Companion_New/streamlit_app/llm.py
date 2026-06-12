"""LLM client wrappers — Ollama + Azure GenAI Lab."""
from __future__ import annotations

import json
import os
from typing import Generator, Iterable, List, Dict

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# ── Ollama ────────────────────────────────────────────────────────────────────

def ollama_generate(prompt: str, model: str, api_key: str | None = None) -> str:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    r = requests.post(
        f"{host}/api/generate",
        headers=headers,
        json={"model": model, "prompt": prompt, "stream": False},
        timeout=600,
    )
    r.raise_for_status()
    return r.json().get("response", "")


def ollama_stream_chat(
    messages: List[Dict[str, str]], model: str, api_key: str | None = None
) -> Generator[str, None, None]:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    with requests.post(
        f"{host}/api/chat",
        headers=headers,
        json={"model": model, "messages": messages, "stream": True},
        stream=True,
        timeout=600,
    ) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line:
                continue
            try:
                obj = json.loads(line.decode("utf-8"))
            except Exception:
                continue
            chunk = obj.get("message", {}).get("content", "")
            if chunk:
                yield chunk
            if obj.get("done"):
                break


# ── Azure GenAI Lab (OpenAI-compatible) ──────────────────────────────────────

def _model_name(model: str) -> str:
    """Strip azure/ or azure_ai/ prefix — API wants the bare deployment name."""
    return model.split("/", 1)[1] if "/" in model else model


def _azure_headers(api_key: str) -> dict:
    return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}


def azure_generate(prompt: str, model: str, base_url: str, api_key: str) -> str:
    r = requests.post(
        f"{base_url.rstrip('/')}/chat/completions",
        headers=_azure_headers(api_key),
        json={"model": _model_name(model), "messages": [{"role": "user", "content": prompt}], "stream": False},
        timeout=600,
        verify=False,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def azure_stream_chat(
    messages: List[Dict[str, str]], model: str, base_url: str, api_key: str
) -> List[str]:
    """
    Returns a fully-collected list of chunks instead of a lazy generator so the
    HTTP connection is not prematurely closed when Streamlit iterates outside
    the requests context manager.
    """
    chunks: List[str] = []
    with requests.post(
        f"{base_url.rstrip('/')}/chat/completions",
        headers=_azure_headers(api_key),
        json={"model": _model_name(model), "messages": messages, "stream": True},
        stream=True,
        timeout=600,
        verify=False,
    ) as r:
        r.raise_for_status()
        for raw in r.iter_lines():
            if not raw:
                continue
            line = raw.decode("utf-8")
            if line.startswith("data: "):
                line = line[6:]
            if line.strip() == "[DONE]":
                break
            try:
                obj = json.loads(line)
            except Exception:
                continue
            try:
                delta = obj["choices"][0]["delta"].get("content", "")
            except (KeyError, IndexError):
                delta = ""
            if delta:
                chunks.append(delta)
    return chunks


# ── Unified dispatcher ────────────────────────────────────────────────────────

def generate(prompt: str, *, backend: str, model: str, config: dict) -> str:
    if backend == "azure":
        return azure_generate(prompt, model, config["base_url"], config["api_key"])
    return ollama_generate(prompt, model, config.get("api_key"))


def stream_chat(
    messages: List[Dict[str, str]], *, backend: str, model: str, config: dict
) -> Iterable[str]:
    if backend == "azure":
        return azure_stream_chat(messages, model, config["base_url"], config["api_key"])
    return ollama_stream_chat(messages, model, config.get("api_key"))
