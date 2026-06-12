# DocForge — Architecture & Technical Presentation
### Hackathon Jury Document

---

## 1. What is DocForge?

DocForge is an **AI-powered developer documentation engine** that turns any Python codebase into clean, structured, human-readable documentation — in seconds. It works fully offline using local LLMs (Ollama) or with hosted frontier models (Azure GenAI Lab MAAS), with zero dependency on cloud storage or external APIs beyond the model endpoint.

**The problem it solves:**
> Developers write code. Nobody writes docs. Onboarding new team members, auditing legacy systems, or handing off projects is painful because documentation is always outdated or missing entirely.

DocForge eliminates that gap. Give it any Python project — paste code, upload a ZIP, or drop a GitHub URL — and it generates a full developer reference document you can immediately export and share.

---

## 2. Core Capabilities

| Feature | Description |
|---|---|
| **AST-based parsing** | Uses Python's stdlib `ast` module — no LLM needed to understand code structure |
| **Multi-file project support** | Ingests entire codebases from ZIP or GitHub, not just single files |
| **Dual LLM backend** | Runs on local Ollama SLMs (fully offline) or Azure GenAI Lab MAAS models |
| **Streaming chat** | Ask anything about the loaded repo in real time — grounded in actual code |
| **Export** | Download docs as Markdown or Word (.docx) |
| **Universal repo support** | Works with Python, JS, HTML, CSS, YAML, Markdown — any text-based repo |

---

## 3. System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Streamlit UI (app.py)                     │
│                                                                   │
│  ┌─────────────┐   ┌─────────────┐   ┌──────────────────────┐   │
│  │  Source Tab  │   │  Docs Tab   │   │      Chat Tab        │   │
│  │             │   │             │   │                      │   │
│  │ Paste Code  │   │ Preview     │   │ Streaming Q&A        │   │
│  │ Upload ZIP  │   │ Edit        │   │ Grounded in repo     │   │
│  │ GitHub URL  │   │ ⬇ Markdown  │   │ + generated docs     │   │
│  │             │   │ ⬇ Word      │   │                      │   │
│  └──────┬──────┘   └─────────────┘   └──────────┬───────────┘   │
│         │                                        │               │
└─────────┼────────────────────────────────────────┼───────────────┘
          │                                        │
          ▼                                        ▼
┌─────────────────┐                   ┌────────────────────────┐
│   repo.py        │                   │       llm.py            │
│                 │                   │                        │
│ load_zip_bytes  │                   │ generate()             │
│ fetch_github    │                   │ stream_chat()          │
│                 │                   │                        │
│ LoadedRepo:     │                   │  ┌─────────────────┐  │
│ - files         │                   │  │  Azure backend  │  │
│ - py_files      │                   │  │  /chat/         │  │
│ - combined_code │                   │  │  completions    │  │
│ - combined_text │                   │  │  (OpenAI compat)│  │
└────────┬────────┘                   │  └─────────────────┘  │
         │                            │  ┌─────────────────┐  │
         ▼                            │  │  Ollama backend │  │
┌─────────────────┐                   │  │  /api/generate  │  │
│   parser.py      │                   │  │  /api/chat      │  │
│                 │                   │  └─────────────────┘  │
│ parse_python()  │                   └────────────┬───────────┘
│                 │                                │
│ ParsedModule:   │                                │
│ - imports       │         ┌──────────────────────┘
│ - classes       │         │
│ - functions     │         ▼
│ - loc           │  ┌─────────────────┐
│ - error         │  │    docs.py       │
└────────┬────────┘  │                 │
         └──────────►│ build_prompt()  │
                     │ generate_docs() │
                     └─────────────────┘
```

---

## 4. File-by-File Breakdown

### `app.py` — The Frontend (Streamlit)
- Single-file UI with three main tabs: Source, Docs, Chat
- All state stored in `st.session_state` — no database, no server-side persistence
- Sidebar controls backend selection (Azure / Ollama), model selection, and project naming
- Stats bar (Lines, Classes, Functions, Imports) computed instantly from AST — no LLM call needed
- Hero banner dynamically shows a "✓ Loaded" badge when code or repo is present
- Export converts Markdown → `.docx` in-memory using `python-docx` — no temp files on disk

### `parser.py` — The AST Engine
- Uses Python's built-in `ast` module — **zero external dependencies, zero network calls**
- Walks the AST tree and extracts:
  - All `import` and `from X import Y` statements
  - Every class: name, base classes, docstring, all methods with params + return types
  - Every top-level function: name, params (with annotations and defaults), return type, docstring, line number
- `summarize()` converts the parsed structure into a compact text block that gets injected into the LLM prompt — this is the key that makes doc generation accurate and grounded
- Handles `SyntaxError` gracefully — returns partial result with error message rather than crashing

### `repo.py` — Repository Ingestion
- Handles two ingestion paths: **ZIP upload** and **GitHub URL fetch**
- `LoadedRepo` dataclass carries two separate string blobs:
  - `combined_code` — Python files only, used for AST parsing and doc generation
  - `combined_text` — ALL text files (JS, HTML, CSS, YAML, MD etc.), used for chat context
- This split is intentional: AST parser only understands Python, but the chat assistant should know the whole project
- Safety limits: 25 MB max archive, 200 files max, 600 KB total text
- Ignores build artifacts: `.venv`, `__pycache__`, `node_modules`, `.git`, `dist`, `build`
- GitHub fetch auto-detects the default branch via the GitHub API, then falls back to trying `main` and `master` — handles corporate proxy environments where the API may be blocked
- All HTTP calls use `verify=False` — required because the TCS lab network uses self-signed/internal certificates that Python's SSL verifier rejects. This is a **known tradeoff** — see Section 8.

### `docs.py` — Prompt Engineering & Generation
- `build_prompt()` constructs a structured prompt that includes:
  1. Project name and file list (if multi-file)
  2. The AST-extracted structure summary (classes, functions, imports) — this anchors the LLM to actual code
  3. The full source code (up to 200K characters)
  4. Explicit section instructions: Overview, Architecture, Classes, Functions, Getting Started
- The prompt instructs the model to "reference real names from the code" and "not invent functionality that isn't there" — this significantly reduces hallucination
- `generate_docs()` is a thin orchestrator that calls `build_prompt()` then dispatches to `llm.generate()`

### `llm.py` — LLM Client Abstraction
- Clean backend abstraction: `generate()` and `stream_chat()` are the only two public functions — the rest of the app never cares which backend is active
- **Ollama backend**: reads `OLLAMA_HOST` from environment at call time (not at import time) — this ensures sidebar host changes take effect immediately without restarting
- **Azure backend**: strips `azure/` and `azure_ai/` prefixes from model names before sending to the API — the dropdown shows human-readable names but the API only accepts the bare deployment name (e.g. `genailab-maas-DeepSeek-V3-0324`)
- `azure_stream_chat()` returns a `List[str]` (not a generator) — this is a critical design decision: if it were a lazy generator, the `with requests.post(...) as r` context manager would close the HTTP connection before Streamlit iterates the chunks, silently killing the stream

---

## 5. Data Flow — End to End

### Documentation Generation
```
User loads code
      │
      ▼
parser.py: parse_python(code)
      │  → ParsedModule (classes, functions, imports, LOC)
      │
      ▼
docs.py: build_prompt(code, parsed, project_name, file_list)
      │  → Structured prompt string with AST summary + source
      │
      ▼
llm.py: generate(prompt, backend, model, config)
      │  → Single HTTP POST to Azure /chat/completions
      │    or Ollama /api/generate
      │
      ▼
Markdown string stored in st.session_state.docs
      │
      ▼
Displayed in Docs tab — Preview or Edit mode
Export as .md or .docx
```

### Chat Flow
```
User types a message
      │
      ▼
Build system prompt:
  - combined_text[:60,000] from repo (all file types)
    OR pasted code[:60,000]
  - + generated docs[:20,000] if available
      │
      ▼
Prepend as {"role": "system", ...} to message history
      │
      ▼
llm.py: stream_chat(messages, backend, model, config)
      │
      ├── Azure: azure_stream_chat() → collects all SSE chunks
      │          inside requests context → returns List[str]
      │
      └── Ollama: ollama_stream_chat() → lazy generator,
                  yields chunks as they arrive
      │
      ▼
Streamlit renders each chunk incrementally with "▌" cursor
Final response appended to chat_messages in session state
```

---

## 6. LLM Backend Comparison

| | Azure GenAI Lab MAAS | Ollama (Local) |
|---|---|---|
| **Models available** | GPT-4o, DeepSeek-V3, DeepSeek-R1, Llama 3.3 70B, Phi-4, and more | qwen2.5-coder, llama3.2, gemma3:4b, deepseek-r1 |
| **Internet required** | Yes (HTTPS to genailab.tcs.in) | No — fully offline |
| **Response quality** | Higher (larger models) | Good for code tasks |
| **Latency** | Network dependent | Local hardware |
| **API format** | OpenAI-compatible `/chat/completions` | `/api/generate`, `/api/chat` |
| **Auth** | Bearer token | Optional bearer token |
| **SSL** | Self-signed cert, `verify=False` | N/A |

---

## 7. Why This Architecture Wins

### 1. AST-first, LLM-second
Most documentation tools send raw code to the LLM and hope for the best. DocForge first extracts the structure deterministically using Python's AST, then injects that structured summary into the prompt. The LLM spends its tokens writing, not reading — this improves both quality and speed.

### 2. Dual context split
The `combined_code` / `combined_text` split in `LoadedRepo` is a deliberate design. The AST parser only works on Python, but the chat assistant should understand the entire project — HTML templates, config files, YAML, Markdown README. Any repo type becomes chatttable.

### 3. No external state, no database
Everything lives in `st.session_state`. There is no database, no file system writes (except the in-memory docx export), no authentication system. This means zero setup beyond `pip install` and `streamlit run` — critical for a hackathon demo environment.

### 4. Backend portability
Switching between Azure and Ollama is a single radio button click. The rest of the app is completely unaware. This makes the tool usable both at the hackathon (Azure MAAS) and in air-gapped environments (local Ollama).

### 5. Graceful degradation
- ZIP with no Python files? → Chat still works using all other text files
- GitHub API blocked by corporate proxy? → Falls back to trying `main`/`master` directly
- `python-docx` not installed? → Word export shows a caption instead of crashing
- SyntaxError in user's code? → Partial parse result with error message, generation still proceeds

---

## 8. Known Flaws & Honest Answers for the Jury

### Flaw 1: `verify=False` on all HTTPS calls
**What it is:** SSL certificate verification is disabled for both GitHub and Azure calls.

**Why:** The TCS GenAI Lab network uses internal/self-signed certificates that Python's `ssl` module rejects. Without `verify=False`, every API call fails.

**Risk:** In a production system this would be a security vulnerability — a man-in-the-middle attacker could intercept API keys. In a controlled hackathon LAN environment this is acceptable.

**Production fix:** Install the corporate CA certificate bundle and pass `verify="/path/to/ca-bundle.crt"`.

---

### Flaw 2: API key hardcoded as default
**What it is:** The Azure API key appears as a default value in the sidebar text input.

**Why:** Convenience for the demo — judges can open the app and it works immediately without any setup.

**Risk:** The key is visible in the browser's page source. Anyone with network access to the Streamlit server could see it.

**Production fix:** Load from `st.secrets` or environment variables. Never store credentials in code.

---

### Flaw 3: Context window truncation (60K / 200K characters)
**What it is:** Source code is truncated to 200K chars for doc generation and 60K chars for chat.

**Why:** LLMs have finite context windows. DeepSeek-V3 supports ~128K tokens; 60K characters ≈ ~15K tokens leaving room for the system prompt and response.

**Impact:** Very large codebases (>10K lines) will have tail files cut off. The most recently sorted files in the archive may not be included.

**Production fix:** Chunk the codebase, embed it in a vector store, and use RAG to retrieve only relevant sections per query — exactly the pattern shown in the hackathon's sample RAG code.

---

### Flaw 4: No streaming for doc generation
**What it is:** "Generate Documentation" blocks the UI until the full response arrives, then renders everything at once.

**Why:** The `generate()` function in `llm.py` uses non-streaming mode. Doc generation is a one-shot prompt → response, not a back-and-forth conversation.

**Impact:** For large codebases with slow models, the spinner can run for 30–60 seconds with no visible progress.

**Production fix:** Use streaming for generation too and render the markdown incrementally as tokens arrive.

---

### Flaw 5: Session state is ephemeral
**What it is:** All loaded code, docs, and chat history live only in the browser session. A page refresh wipes everything.

**Why:** By design — no database, minimal infrastructure.

**Production fix:** Persist to SQLite or a simple file-based store keyed by session ID.

---

## 9. Tech Stack Summary

| Layer | Technology |
|---|---|
| **UI Framework** | Streamlit 1.36+ |
| **Language** | Python 3.10+ |
| **Code parsing** | Python stdlib `ast` — zero external dependency |
| **HTTP client** | `requests` (sync, with streaming) |
| **LLM — hosted** | Azure GenAI Lab MAAS (OpenAI-compatible REST) |
| **LLM — local** | Ollama REST API |
| **Word export** | `python-docx` |
| **ZIP handling** | Python stdlib `zipfile` |
| **Fonts** | Inter + JetBrains Mono (Google Fonts) |
| **Styling** | Custom CSS injected via `st.markdown` |

---

## 10. Elevator Pitch (30 seconds for the jury)

> *"DocForge solves a real developer pain point — nobody writes documentation. We built a tool that takes any Python codebase — paste it, zip it, or give us a GitHub link — and generates a full developer reference document in seconds using state-of-the-art LLMs.*
>
> *What makes us different: we use Python's AST parser first to extract the actual code structure deterministically — no hallucination about what classes and functions exist — and then use the LLM only for what it's good at: writing. The result is documentation that's accurate and grounded.*
>
> *It runs entirely offline on local models, or with Azure GenAI Lab's hosted models. You can also chat with any loaded repository in real time — ask it to explain the architecture, find a bug, or write a test. And you export to Markdown or Word with one click."*

---

## 11. What Would Make it Production-Ready

1. **RAG pipeline** — embed codebase into a vector store (Chroma + `gte-large` which is preinstalled), retrieve relevant chunks per query instead of truncating
2. **Incremental generation** — stream the documentation as it's written
3. **Persistent sessions** — SQLite backend for chat history and saved docs
4. **Authentication** — remove hardcoded credentials, use environment secrets
5. **Multi-language support** — extend AST parsing to JS/TS using tree-sitter
6. **Diff-aware docs** — re-generate only changed sections when code updates

---

## 12. Project Structure

```
streamlit_app/
├── app.py          ← Streamlit UI, session state, all three tabs
├── parser.py       ← AST-based Python code analysis
├── repo.py         ← GitHub fetch + ZIP ingestion, LoadedRepo dataclass
├── docs.py         ← Prompt construction + doc generation orchestration
├── llm.py          ← Ollama + Azure GenAI Lab client wrappers
├── requirements.txt
└── ARCHITECTURE.md ← This document
```

---

*Built for TCS GenAI Lab Hackathon — DocForge Team*
