# DocForge — Local Python Documentation Generator

A Streamlit app that turns Python codebases into developer documentation
using a local LLM via **Ollama** (default, fully offline) or the
**Azure GenAI Lab** MAAS endpoint.

## Features

- **Inputs**: paste code, upload `.zip`, or fetch a public GitHub repo URL.
- **AST-based parsing** of Python (stdlib `ast`) extracts imports,
  classes, methods, and functions with parameters / return types / docstrings.
- **AI-generated documentation** in Markdown: overview, architecture,
  per-module / per-class / per-function reference, and Getting Started.
- **Markdown editor + live preview** with one-click `.md` download.
- **Chat with your codebase**: streaming Q&A grounded in the source and
  generated docs.

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com) running locally (default backend), with at
  least one model pulled, e.g.:
  ```bash
  ollama pull qwen2.5-coder
  ollama pull llama3.2
  ```

## Install

```bash
cd streamlit_app
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
streamlit run app.py
```

Open <http://localhost:8501> in your browser.

## Configuration

Settings live in the left sidebar:

- **AI Backend**: `Ollama (local)` or `Azure GenAI Lab`.
- **Ollama host**: defaults to `http://localhost:11434`. Override with the
  `OLLAMA_HOST` env var if needed.
- **Ollama API key**: optional; some Ollama proxies require a bearer token.
- **Azure base URL / API key**: required when using the Azure backend
  (OpenAI-compatible `chat/completions` endpoint).

Recommended local models:

| Use case          | Model                              |
| ----------------- | ---------------------------------- |
| Code & docs       | `qwen2.5-coder` (or `:7b`)         |
| General chat      | `llama3.2`, `gemma3:4b`            |
| Reasoning         | `deepseek-r1`                      |

Recommended Azure models: `azure/genailab-maas-gpt-4o`,
`azure_ai/genailab-maas-Llama-3.3-70B-Instruct`,
`azure_ai/genailab-maas-DeepSeek-V3-0324`.

## Project layout

```
streamlit_app/
├── app.py            # Streamlit UI
├── parser.py         # AST-based Python parser
├── repo.py           # GitHub fetch + ZIP ingestion
├── docs.py           # Prompt construction + doc generation
├── llm.py            # Ollama + Azure clients (generate + stream chat)
├── requirements.txt
└── README.md
```

## Limits (safety)

- Max archive size: 25 MB
- Max files ingested per project: 200
- Max total source bytes concatenated: 600 KB
- Max source sent to the model: 200 KB
