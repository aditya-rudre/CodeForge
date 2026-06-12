"""Documentation generation prompt + orchestration."""
from __future__ import annotations

from typing import List, Optional

from parser import ParsedModule, summarize
from llm import generate


def build_prompt(
    code: str,
    parsed: ParsedModule,
    project_name: Optional[str],
    file_list: Optional[List[str]],
) -> str:
    is_multi = bool(file_list)
    file_block = (
        f"\n## Files in this project ({len(file_list)})\n"
        + "\n".join(f"- {f}" for f in file_list)
        + "\n"
        if is_multi
        else ""
    )
    multi_note = (
        "The source below contains multiple files separated by "
        "`# === FILE: path ===` markers. Treat each section as a separate "
        "module and use file paths as module identifiers."
        if is_multi
        else ""
    )
    project_label = project_name or ("Untitled Project" if is_multi else "Untitled Snippet")

    return f"""You are a senior engineer writing developer documentation.
Generate comprehensive Markdown documentation for the following Python {"project" if is_multi else "code"}.

Project name: {project_label}
{file_block}
{multi_note}

## Parsed structure
```
{summarize(parsed)}
```

## Source code
```python
{code[:200_000]}
```

Produce well-structured Markdown with these sections:
1. # Project Overview — what the project does, in 2–4 paragraphs.
2. ## Architecture — modules{" (one entry per file)" if is_multi else ""}, key dependencies, how pieces fit together.
3. ## Modules / Classes — for each class: purpose, attributes, methods (with parameters & return values).
4. ## Functions — for each top-level function: purpose, parameters, return values, example usage.
5. ## Getting Started — install hints (inferred from imports) and a minimal usage example.

Use clean Markdown. Use code fences with language tags. Be concrete and
reference real names from the code. Do not invent functionality that isn't there.
"""


def generate_docs(
    code: str,
    parsed: ParsedModule,
    project_name: Optional[str],
    file_list: Optional[List[str]],
    *,
    backend: str,
    model: str,
    config: dict,
) -> str:
    prompt = build_prompt(code, parsed, project_name, file_list)
    return generate(prompt, backend=backend, model=model, config=config)
