"""Repository ingestion: GitHub URL fetch and ZIP upload."""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from typing import List, Optional, Tuple

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

MAX_FILES = 200
MAX_TOTAL_BYTES = 600_000
MAX_ARCHIVE_BYTES = 25 * 1024 * 1024

IGNORED_PARTS = {
    ".venv", "venv", "env", "__pycache__", "node_modules",
    ".git", ".idea", ".mypy_cache", ".pytest_cache", "build", "dist",
}

TEXT_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".md",
    ".txt", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".sh", ".java", ".go", ".rs", ".cpp", ".c", ".h", ".rb",
}


@dataclass
class LoadedFile:
    path: str
    size: int


@dataclass
class LoadedRepo:
    label: str
    files: List[LoadedFile]       # all ingested files
    py_files: List[LoadedFile]    # Python-only subset
    combined_code: str            # Python files combined (for AST)
    combined_text: str            # all files combined (for chat)
    truncated: bool = False


def _is_ignored(path: str) -> bool:
    parts = path.replace("\\", "/").split("/")
    return any(p in IGNORED_PARTS for p in parts)


def _strip_top_dir(name: str) -> str:
    parts = name.split("/", 1)
    return parts[1] if len(parts) == 2 else name


def load_zip_bytes(data: bytes, label: str, strip_root: bool = False) -> LoadedRepo:
    if len(data) > MAX_ARCHIVE_BYTES:
        raise ValueError(f"Archive too large ({len(data)} bytes, max {MAX_ARCHIVE_BYTES}).")

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        files: List[LoadedFile] = []
        py_files: List[LoadedFile] = []
        code_chunks: List[str] = []
        text_chunks: List[str] = []
        total = 0
        truncated = False

        for name in sorted(names):
            rel = _strip_top_dir(name) if strip_root else name
            if _is_ignored(rel):
                continue
            ext = "." + rel.rsplit(".", 1)[-1].lower() if "." in rel else ""
            if ext not in TEXT_EXTENSIONS:
                continue
            try:
                content = zf.read(name).decode("utf-8", errors="replace")
            except Exception:
                continue
            size = len(content)
            if total + size > MAX_TOTAL_BYTES or len(files) >= MAX_FILES:
                truncated = True
                break
            files.append(LoadedFile(path=rel, size=size))
            text_chunks.append(f"# === FILE: {rel} ===\n{content}")
            total += size
            if rel.endswith(".py"):
                py_files.append(LoadedFile(path=rel, size=size))
                code_chunks.append(f"# === FILE: {rel} ===\n{content}")

        if not files:
            raise ValueError("No readable text files were found in the archive.")

        return LoadedRepo(
            label=label,
            files=files,
            py_files=py_files,
            combined_code="\n\n".join(code_chunks),
            combined_text="\n\n".join(text_chunks),
            truncated=truncated,
        )


_GITHUB_RE = re.compile(
    r"^(?:https?://)?github\.com/([^/]+)/([^/#?\s]+?)(?:\.git)?(?:/(?:tree/([^/?#]+))?)?\s*$",
    re.IGNORECASE,
)


def parse_github_url(url: str) -> Optional[Tuple[str, str, Optional[str]]]:
    m = _GITHUB_RE.match(url.strip().rstrip("/"))
    if not m:
        return None
    return m.group(1), m.group(2), m.group(3)


def fetch_github(url: str, token: Optional[str] = None) -> LoadedRepo:
    parsed = parse_github_url(url)
    if not parsed:
        raise ValueError("Not a valid GitHub URL.")
    owner, repo, ref = parsed
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    if not ref:
        r = requests.get(
            f"https://api.github.com/repos/{owner}/{repo}",
            headers=headers, timeout=30, verify=False,
        )
        if r.status_code == 200:
            refs_to_try = [r.json().get("default_branch", "main")]
        elif r.status_code == 403:
            raise ValueError("GitHub API rate limit exceeded. Please provide a GitHub token.")
        else:
            refs_to_try = ["main", "master"]
    else:
        refs_to_try = [ref]

    for r_try in refs_to_try:
        zip_url = f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/{r_try}"
        r = requests.get(zip_url, headers=headers, timeout=60, verify=False)
        if r.status_code != 200:
            zip_url = f"https://codeload.github.com/{owner}/{repo}/zip/refs/tags/{r_try}"
            r = requests.get(zip_url, headers=headers, timeout=60, verify=False)
        if r.status_code == 200:
            return load_zip_bytes(r.content, label=f"{owner}/{repo}", strip_root=True)

    raise ValueError(f"Repository '{owner}/{repo}' not found or inaccessible.")
