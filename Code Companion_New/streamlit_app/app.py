"""DocForge — AI-powered documentation tool. Run: streamlit run app.py"""
from __future__ import annotations
import os
from typing import Optional
import streamlit as st
from parser import parse_python
from repo import LoadedRepo, fetch_github, load_zip_bytes
from docs import generate_docs
from llm import stream_chat

st.set_page_config(page_title="DocForge", page_icon="⚡", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

*, *::before, *::after { box-sizing: border-box; }

html, body, [class*="css"] {
  font-family: 'Inter', sans-serif;
  background: #fafaf8;
  color: #111;
}

#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 1.5rem 2rem 3rem !important; max-width: 1140px; }

/* ─── Sidebar ─── */
[data-testid="stSidebar"] {
  background: #0d0d0d !important;
  border-right: 1px solid #1e1e1e;
}
[data-testid="stSidebar"] * { color: #aaa !important; }
[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3 { color: #fff !important; }
[data-testid="stSidebar"] input {
  background: #1a1a1a !important; border: 1px solid #2a2a2a !important;
  color: #eee !important; border-radius: 8px !important; font-size: 13px !important;
}
[data-testid="stSidebar"] .stSelectbox > div > div {
  background: #1a1a1a !important; border: 1px solid #2a2a2a !important; border-radius: 8px !important;
}
[data-testid="stSidebar"] .stRadio label { color: #bbb !important; font-size: 13px !important; }

/* ─── Tabs ─── */
.stTabs [data-baseweb="tab-list"] { background: transparent; border-bottom: 2px solid #ebebeb; gap: 0; }
.stTabs [data-baseweb="tab"] {
  background: transparent !important; color: #999 !important;
  font-size: 14px; font-weight: 600; padding: 12px 26px;
  border-radius: 0; border-bottom: 2px solid transparent; transition: color .15s;
}
.stTabs [data-baseweb="tab"]:hover { color: #333 !important; }
.stTabs [aria-selected="true"] {
  color: #e85d04 !important; border-bottom: 2px solid #e85d04 !important; background: transparent !important;
}

/* ─── Buttons ─── */
.stButton > button {
  background: #e85d04 !important; color: #fff !important; border: none !important;
  border-radius: 8px !important; font-size: 14px !important; font-weight: 700 !important;
  padding: 9px 24px !important; letter-spacing: .01em !important;
  box-shadow: 0 2px 8px rgba(232,93,4,.25) !important; transition: all .15s !important;
}
.stButton > button:hover { background: #cf4f00 !important; box-shadow: 0 4px 16px rgba(232,93,4,.4) !important; transform: translateY(-1px) !important; }
.stButton > button:disabled { background: #ddd !important; color: #aaa !important; box-shadow: none !important; transform: none !important; }

.stDownloadButton > button {
  background: transparent !important; color: #e85d04 !important;
  border: 1.5px solid #e85d04 !important; border-radius: 8px !important;
  font-size: 13px !important; font-weight: 600 !important; transition: all .15s !important;
}
.stDownloadButton > button:hover { background: #fff3ee !important; }

/* ─── Inputs ─── */
.stTextInput > div > div > input, .stSelectbox > div > div {
  background: #fff !important; border: 1.5px solid #e0e0e0 !important;
  border-radius: 8px !important; color: #111 !important; font-size: 14px !important;
}
.stTextInput > div > div > input:focus { border-color: #e85d04 !important; box-shadow: 0 0 0 3px rgba(232,93,4,.1) !important; }
.stTextArea > div > div > textarea {
  background: #fff !important; border: 1.5px solid #e0e0e0 !important; border-radius: 8px !important;
  color: #111 !important; font-family: 'JetBrains Mono', monospace !important; font-size: 13px !important; line-height: 1.65 !important;
}
.stTextArea > div > div > textarea:focus { border-color: #e85d04 !important; box-shadow: 0 0 0 3px rgba(232,93,4,.1) !important; }

/* ─── Metrics ─── */
[data-testid="stMetric"] {
  background: #fff; border: 1.5px solid #ebebeb; border-radius: 12px;
  padding: 16px 18px; box-shadow: 0 1px 4px rgba(0,0,0,.06); transition: all .15s;
}
[data-testid="stMetric"]:hover { border-color: #e85d04; box-shadow: 0 4px 14px rgba(232,93,4,.12); transform: translateY(-2px); }
[data-testid="stMetricLabel"] { color: #888 !important; font-size: 11px !important; text-transform: uppercase; letter-spacing: .07em; font-weight: 600 !important; }
[data-testid="stMetricValue"] { color: #111 !important; font-size: 26px !important; font-weight: 800 !important; }

/* ─── Chat ─── */
[data-testid="stChatMessage"] {
  background: #fff !important; border: 1.5px solid #ebebeb !important;
  border-radius: 12px !important; padding: 14px 18px !important; margin-bottom: 8px !important;
  box-shadow: 0 1px 4px rgba(0,0,0,.05) !important;
}
[data-testid="stChatInputContainer"] {
  background: #fff !important; border: 1.5px solid #d0d0d0 !important;
  border-radius: 12px !important; box-shadow: 0 2px 12px rgba(0,0,0,.07) !important;
}
[data-testid="stChatInputContainer"] textarea { background: transparent !important; color: #111 !important; font-size: 14px !important; }

/* ─── Expander ─── */
.streamlit-expanderHeader {
  background: #fff !important; border: 1.5px solid #ebebeb !important;
  border-radius: 8px !important; font-size: 13px !important; color: #333 !important;
}

/* ─── Misc ─── */
.stAlert { border-radius: 8px !important; font-size: 13px !important; }
hr { border-color: #ebebeb !important; }
.stRadio > div { gap: 10px; }
.stSpinner > div { border-top-color: #e85d04 !important; }
pre, code { background: #f5f0ea !important; border-radius: 6px !important; font-family: 'JetBrains Mono', monospace !important; font-size: 12.5px !important; }
[data-testid="stFileUploader"] {
  background: #fff !important; border: 2px dashed #ddd !important; border-radius: 12px !important; transition: all .15s !important;
}
[data-testid="stFileUploader"]:hover { border-color: #e85d04 !important; background: #fff8f5 !important; }

/* ─── Custom ─── */
.hero {
  background: linear-gradient(135deg, #111 0%, #1a1a2e 50%, #0f3460 100%);
  border-radius: 18px; padding: 36px 44px; margin-bottom: 24px;
  position: relative; overflow: hidden;
}
.hero::before {
  content:''; position:absolute; top:-50px; right:-50px; width:220px; height:220px;
  background: radial-gradient(circle, rgba(232,93,4,.35) 0%, transparent 70%); border-radius:50%;
}
.hero-row { display:flex; align-items:center; gap:14px; margin-bottom:10px; }
.hero-icon { font-size:40px; filter:drop-shadow(0 0 14px rgba(232,93,4,.7)); }
.hero-title { font-size:38px; font-weight:800; letter-spacing:-1.5px; color:#fff; line-height:1; }
.hero-title span { background:linear-gradient(90deg,#e85d04,#f48c06,#fbbf24); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
.hero-sub { color:#94a3b8; font-size:15px; max-width:560px; line-height:1.6; margin-bottom:14px; }
.hero-tags { display:flex; gap:8px; flex-wrap:wrap; }
.tag {
  display:inline-flex; align-items:center; gap:5px;
  background:rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.1);
  color:#cbd5e1; padding:3px 11px; border-radius:20px; font-size:12px; font-weight:500;
}
.tag.green { background:rgba(34,197,94,.12); border-color:rgba(34,197,94,.25); color:#86efac; }

.stat-row { display:flex; gap:8px; margin:16px 0 6px; }
.lbl { font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:.07em; color:#888; margin-bottom:14px; }
.file-row {
  display:flex; justify-content:space-between; align-items:center;
  font-family:'JetBrains Mono',monospace; font-size:12px; color:#666;
  padding:5px 0; border-bottom:1px solid #f0f0f0;
}
.file-row:last-child { border-bottom:none; }
.empty { text-align:center; padding:56px 0; color:#aaa; }
.empty-icon { font-size:36px; margin-bottom:12px; }
.empty-title { font-size:15px; font-weight:600; color:#888; margin-bottom:4px; }
.empty-sub { font-size:13px; }
.note {
  background:#fff8f5; border:1px solid #fcd9bb; border-left:3px solid #e85d04;
  border-radius:8px; padding:10px 14px; font-size:13px; color:#7c3a00; margin-bottom:14px;
}
.chat-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; padding-bottom:10px; border-bottom:1.5px solid #ebebeb; }
.chat-title { font-size:14px; color:#555; }
.chat-title strong { color:#e85d04; }
</style>
""", unsafe_allow_html=True)

# ── Constants ─────────────────────────────────────────────────────────────────
OLLAMA_MODELS = ["qwen2.5-coder", "llama3.2", "gemma3:4b", "deepseek-r1"]
AZURE_MODELS = [
    "azure_ai/genailab-maas-DeepSeek-V3-0324",
    "azure_ai/genailab-maas-DeepSeek-R1",
    "azure/genailab-maas-gpt-4o",
    "azure/genailab-maas-gpt-4o-mini",
    "azure/genailab-maas-gpt-35-turbo",
    "azure_ai/genailab-maas-Llama-3.3-70B-Instruct",
    "azure_ai/genailab-maas-Llama-4-Maverick-17B-128E-Instruct-FP8",
    "azure_ai/genailab-maas-Phi-4-reasoning",
    "azure_ai/genailab-maas-Llama-3.2-90B-Vision-Instruct",
    "azure_ai/genailab-maas-Phi-3.5-vision-instruct",
]
SAMPLE_CODE = '''"""Simple task manager."""
from dataclasses import dataclass
from typing import List, Optional
import uuid

@dataclass
class Task:
    """Represents a single task."""
    id: str
    title: str
    done: bool = False

class TaskRepository:
    """In-memory repository for tasks."""
    def __init__(self) -> None:
        self._tasks: List[Task] = []

    def add(self, title: str) -> Task:
        """Create and store a new task."""
        task = Task(id=str(uuid.uuid4()), title=title)
        self._tasks.append(task)
        return task

    def complete(self, task_id: str) -> Optional[Task]:
        """Mark a task as done."""
        for t in self._tasks:
            if t.id == task_id:
                t.done = True
                return t
        return None

    def all(self) -> List[Task]:
        return list(self._tasks)

def summarize(repo: TaskRepository) -> str:
    """Produce a one-line summary."""
    tasks = repo.all()
    done = sum(1 for t in tasks if t.done)
    return f"{done}/{len(tasks)} tasks complete"
'''

# ── Session state ─────────────────────────────────────────────────────────────
def _init():
    ss = st.session_state
    ss.setdefault("code", "")
    ss.setdefault("docs", "")
    ss.setdefault("repo", None)
    ss.setdefault("project_name", "")
    ss.setdefault("chat_messages", [])
_init()

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style='padding:18px 0 16px; text-align:center;'>
      <div style='font-size:30px;filter:drop-shadow(0 0 8px rgba(232,93,4,.6))'>⚡</div>
      <div style='font-size:17px;font-weight:800;color:#fff;letter-spacing:-.5px;margin-top:4px'>DocForge</div>
      <div style='font-size:11px;color:#444;margin-top:3px'>AI Documentation Engine</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<p class='lbl'>Backend</p>", unsafe_allow_html=True)
    backend = st.radio("backend", ["Azure GenAI Lab", "Ollama (local)"], index=0, label_visibility="collapsed")
    backend_key = "azure" if backend.startswith("Azure") else "ollama"

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

    if backend_key == "ollama":
        st.markdown("<p class='lbl'>Ollama</p>", unsafe_allow_html=True)
        ollama_host = st.text_input("Host", value=os.environ.get("OLLAMA_HOST", "http://localhost:11434"))
        os.environ["OLLAMA_HOST"] = ollama_host
        model = st.selectbox("Model", OLLAMA_MODELS, index=0)
        custom = st.text_input("Custom tag", value="", placeholder="e.g. qwen2.5-coder:7b")
        if custom.strip(): model = custom.strip()
        api_key_ollama = st.text_input("API key (optional)", type="password")
        backend_config = {"api_key": api_key_ollama or None}
    else:
        st.markdown("<p class='lbl'>Azure</p>", unsafe_allow_html=True)
        base_url = st.text_input("Base URL", value=os.environ.get("AZURE_BASE_URL", "https://genailab.tcs.in"))
        api_key  = st.text_input("API Key", type="password", value=os.environ.get("AZURE_API_KEY", "sk-3SqAi4Nki5F8U3yXf5WQcg"))
        if base_url: os.environ["AZURE_BASE_URL"] = base_url
        if api_key:  os.environ["AZURE_API_KEY"]  = api_key
        model = st.selectbox("Model", AZURE_MODELS, index=0)
        backend_config = {"base_url": base_url, "api_key": api_key}

    st.divider()
    st.markdown("<p class='lbl'>Project</p>", unsafe_allow_html=True)
    st.session_state.project_name = st.text_input("Name", value=st.session_state.project_name, placeholder="my-project")

    st.divider()
    if st.button("⚡ Load sample code", use_container_width=True):
        st.session_state.code = SAMPLE_CODE
        st.session_state.repo = None
        st.rerun()

    model_label = model.split("/")[-1] if "/" in model else model
    st.markdown(f"""
    <div style='margin-top:16px;padding:12px;background:#1a1a1a;border:1px solid #2a2a2a;border-radius:10px'>
      <div style='font-size:10px;color:#e85d04;text-transform:uppercase;letter-spacing:.08em;font-weight:700;margin-bottom:6px'>Active Model</div>
      <div style='font-size:11px;color:#666;margin-bottom:3px'>{backend}</div>
      <div style='font-size:11px;color:#fff;font-family:JetBrains Mono,monospace;word-break:break-all'>{model_label}</div>
    </div>
    """, unsafe_allow_html=True)

# ── Hero ──────────────────────────────────────────────────────────────────────
loaded = bool(st.session_state.code.strip()) or bool(st.session_state.repo)
loaded_tag = '<span class="tag green">✓ Loaded</span>' if loaded else ''

st.markdown(f"""
<div class='hero'>
  <div class='hero-row'>
    <div class='hero-icon'>⚡</div>
    <div class='hero-title'>Doc<span>Forge</span></div>
  </div>
  <div class='hero-sub'>Transform any codebase into clean developer documentation — powered by LLMs.</div>
  <div class='hero-tags'>
    <span class='tag'>🐍 Python AST</span>
    <span class='tag'>🤖 LLM-Powered</span>
    <span class='tag'>📦 ZIP & GitHub</span>
    <span class='tag'>💬 Chat with Repo</span>
    {loaded_tag}
  </div>
</div>
""", unsafe_allow_html=True)

# ── Main tabs ─────────────────────────────────────────────────────────────────
source_tab, docs_tab, chat_tab = st.tabs(["⚙ Source", "📄 Docs", "💬 Chat"])

# ── SOURCE TAB ────────────────────────────────────────────────────────────────
with source_tab:
    t_paste, t_zip, t_gh = st.tabs(["Paste Code", "Upload ZIP", "GitHub URL"])

    with t_paste:
        new_code = st.text_area(
            "code", value=st.session_state.code if not st.session_state.repo else "",
            height=380, placeholder="# Paste Python code here…", label_visibility="collapsed",
        )
        if new_code != st.session_state.code:
            st.session_state.code = new_code
            st.session_state.repo = None

    with t_zip:
        up = st.file_uploader("Upload a .zip archive", type=["zip"])
        if up is not None:
            try:
                r = load_zip_bytes(up.read(), label=up.name.rsplit(".", 1)[0], strip_root=True)
                st.session_state.repo = r
                st.session_state.code = r.combined_code
                if not st.session_state.project_name:
                    st.session_state.project_name = r.label
                st.success(f"✅ Loaded **{up.name}** — {len(r.py_files)} Python files, {len(r.files)} total files.")
            except Exception as e:
                st.error(str(e))

    with t_gh:
        st.markdown("<div class='note'>GitHub fetch requires internet access. On restricted networks, download as ZIP instead.</div>", unsafe_allow_html=True)
        url     = st.text_input("Repository URL", placeholder="https://github.com/owner/repo")
        gh_tok  = st.text_input("GitHub token (optional)", type="password")
        if st.button("🔗 Fetch Repository") and url.strip():
            try:
                with st.spinner("Fetching…"):
                    r = fetch_github(url, token=gh_tok or None)
                st.session_state.repo = r
                st.session_state.code = r.combined_code
                if not st.session_state.project_name:
                    st.session_state.project_name = r.label
                st.success(f"✅ Fetched **{r.label}** — {len(r.py_files)} Python files, {len(r.files)} total files.")
            except Exception as e:
                st.error(str(e))

    # ── Stats ──
    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    if st.session_state.code.strip():
        parsed = parse_python(st.session_state.code)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Lines", parsed.loc)
        c2.metric("Classes", len(parsed.classes))
        c3.metric("Functions", len(parsed.functions))
        c4.metric("Imports", len(parsed.imports))
        if parsed.error:
            st.warning(f"Parse note: {parsed.error}")

    if st.session_state.repo:
        ro = st.session_state.repo
        if not st.session_state.code.strip():
            st.info(f"📦 **{ro.label}** — no Python files found. {len(ro.files)} other files loaded. You can still chat about this repo.")
        with st.expander(f"📁 {len(ro.files)} files ingested", expanded=False):
            for f in ro.files:
                is_py = f.path.endswith(".py")
                st.markdown(
                    f"<div class='file-row'>"
                    f"<span>{'🐍' if is_py else '📄'} {f.path}</span>"
                    f"<span style='color:#bbb'>{f.size:,} B</span>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
            if ro.truncated:
                st.info("Some files were skipped — size limit reached.")

    st.divider()
    gen_disabled = not st.session_state.code.strip()
    if st.button("✨ Generate Documentation", type="primary", disabled=gen_disabled):
        try:
            with st.spinner(f"Generating with {model.split('/')[-1]}…"):
                parsed   = parse_python(st.session_state.code)
                file_list = [f.path for f in st.session_state.repo.py_files] if st.session_state.repo else None
                md = generate_docs(
                    st.session_state.code, parsed,
                    st.session_state.project_name or None, file_list,
                    backend=backend_key, model=model, config=backend_config,
                )
                st.session_state.docs = md
            st.toast("🎉 Docs generated!")
            st.success("Done — open the **Docs** tab.")
        except Exception as e:
            st.error(f"Generation failed: {e}")

# ── Export helpers ───────────────────────────────────────────────────────────
def _to_docx(md: str, title: str) -> bytes:
    from docx import Document
    from docx.shared import Pt, RGBColor
    import io as _io
    doc = Document()
    doc.core_properties.title = title
    for line in md.splitlines():
        if line.startswith("### "):
            p = doc.add_heading(line[4:], level=3)
        elif line.startswith("## "):
            p = doc.add_heading(line[3:], level=2)
        elif line.startswith("# "):
            p = doc.add_heading(line[2:], level=1)
        elif line.startswith("```"):
            continue
        elif line.startswith("- ") or line.startswith("* "):
            doc.add_paragraph(line[2:], style="List Bullet")
        elif line.strip() == "":
            doc.add_paragraph("")
        else:
            doc.add_paragraph(line)
    buf = _io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _to_pdf(md: str, title: str) -> bytes:
    from fpdf import FPDF
    import re as _re
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_margins(20, 20, 20)
    for line in md.splitlines():
        line_clean = _re.sub(r"[*_`#>\[\]]", "", line).strip()
        if not line_clean:
            pdf.ln(3)
            continue
        if line.startswith("# "):
            pdf.set_font("Helvetica", "B", 18)
            pdf.set_text_color(232, 93, 4)
            pdf.multi_cell(0, 9, line_clean)
            pdf.set_text_color(0, 0, 0)
        elif line.startswith("## "):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 14)
            pdf.set_text_color(30, 30, 30)
            pdf.multi_cell(0, 8, line_clean)
        elif line.startswith("### "):
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_text_color(60, 60, 60)
            pdf.multi_cell(0, 7, line_clean)
            pdf.set_text_color(0, 0, 0)
        else:
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(40, 40, 40)
            pdf.multi_cell(0, 6, line_clean)
    return bytes(pdf.output())


# ── DOCS TAB ──────────────────────────────────────────────────────────────────
with docs_tab:
    if not st.session_state.docs:
        st.markdown("""
        <div class='empty'>
          <div class='empty-icon'>📄</div>
          <div class='empty-title'>No documentation yet</div>
          <div class='empty-sub'>Load code in the <b>Source</b> tab and click <b style='color:#e85d04'>✨ Generate Documentation</b>.</div>
        </div>""", unsafe_allow_html=True)
    else:
        base_name = (st.session_state.project_name or "docs").strip().replace(" ", "-").lower()
        proj_title = st.session_state.project_name or "Documentation"

        # ── toolbar: mode toggle + 3 download buttons ──
        ca, cb, cc, cd = st.columns([4, 1, 1, 1])
        with ca:
            mode = st.radio("v", ["Preview", "Edit"], horizontal=True, label_visibility="collapsed")
        with cb:
            st.download_button(
                "⬇ Markdown",
                data=st.session_state.docs,
                file_name=f"{base_name}.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with cc:
            try:
                docx_bytes = _to_docx(st.session_state.docs, proj_title)
                st.download_button(
                    "⬇ Word",
                    data=docx_bytes,
                    file_name=f"{base_name}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    use_container_width=True,
                )
            except Exception:
                st.caption("Word N/A")
        with cd:
            try:
                pdf_bytes = _to_pdf(st.session_state.docs, proj_title)
                st.download_button(
                    "⬇ PDF",
                    data=pdf_bytes,
                    file_name=f"{base_name}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
            except Exception:
                st.caption("PDF N/A")

        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
        if mode == "Preview":
            st.markdown(st.session_state.docs)
        else:
            edited = st.text_area("md", value=st.session_state.docs, height=600, label_visibility="collapsed")
            if edited != st.session_state.docs:
                st.session_state.docs = edited

# ── CHAT TAB ──────────────────────────────────────────────────────────────────
with chat_tab:
    # has_context = code pasted OR any repo loaded (even non-Python)
    has_context = bool(st.session_state.code.strip()) or (st.session_state.repo is not None)

    if not has_context:
        st.markdown("""
        <div class='empty'>
          <div class='empty-icon'>💬</div>
          <div class='empty-title'>Nothing loaded yet</div>
          <div class='empty-sub'>Go to <b>Source</b> tab and load code or a repository.</div>
        </div>""", unsafe_allow_html=True)
    else:
        # header
        repo_name = st.session_state.project_name or (st.session_state.repo.label if st.session_state.repo else "your code")
        hc1, hc2 = st.columns([6, 1])
        with hc1:
            st.markdown(f"<div class='chat-header'><div class='chat-title'>Chatting about <strong>{repo_name}</strong></div></div>", unsafe_allow_html=True)
        with hc2:
            if st.session_state.chat_messages:
                if st.button("🗑 Clear", key="clr"):
                    st.session_state.chat_messages = []
                    st.rerun()

        # render history
        for m in st.session_state.chat_messages:
            with st.chat_message(m["role"]):
                st.markdown(m["content"])

        # build context — use combined_text (ALL files) if repo, else pasted code
        if st.session_state.repo:
            ctx = st.session_state.repo.combined_text[:60_000]
        else:
            ctx = st.session_state.code[:60_000]

        system = (
            "You are an expert code and project assistant. "
            "The user has loaded a repository/codebase shown below. "
            "Answer all questions grounded in this content. "
            "Use Markdown and code fences where helpful.\n\n"
            f"```\n{ctx}\n```"
        )
        if st.session_state.docs:
            system += f"\n\n### Generated Documentation\n{st.session_state.docs[:20_000]}"

        prompt = st.chat_input("Ask anything about the code, repo, architecture, or docs…")
        if prompt:
            st.session_state.chat_messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            messages = [{"role": "system", "content": system}] + st.session_state.chat_messages

            with st.chat_message("assistant"):
                ph = st.empty()
                acc = ""
                try:
                    for chunk in stream_chat(messages, backend=backend_key, model=model, config=backend_config):
                        acc += chunk
                        ph.markdown(acc + "▌")
                    ph.markdown(acc)
                    st.session_state.chat_messages.append({"role": "assistant", "content": acc})
                except Exception as e:
                    ph.error(f"Chat failed: {e}")
