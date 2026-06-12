import { createFileRoute } from "@tanstack/react-router";
import { useServerFn } from "@tanstack/react-start";
import { useState } from "react";
import { toast } from "sonner";
import {
  Download,
  FileText,
  Loader2,
  MessageSquare,
  Sparkles,
  Wand2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Toaster } from "@/components/ui/sonner";
import { MarkdownView } from "@/components/MarkdownView";
import { ChatPanel } from "@/components/ChatPanel";
import { RepoSource, type LoadedRepo } from "@/components/RepoSource";
import { generateDocs } from "@/lib/docs.functions";
import { parsePython } from "@/lib/python-parser";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "DocForge — AI Python Documentation Generator" },
      {
        name: "description",
        content:
          "Paste Python code, get instant AI-generated documentation, edit in Markdown, and chat with your codebase.",
      },
      { property: "og:title", content: "DocForge — AI Python Documentation Generator" },
      {
        property: "og:description",
        content:
          "Turn Python code into beautiful docs with AI. Parse, generate, edit, and chat.",
      },
    ],
  }),
  component: Home,
});

const SAMPLE_CODE = `"""Simple task manager."""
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
    """Produce a one-line summary of the repository."""
    tasks = repo.all()
    done = sum(1 for t in tasks if t.done)
    return f"{done}/{len(tasks)} tasks complete"
`;

function Home() {
  const generate = useServerFn(generateDocs);
  const [code, setCode] = useState("");
  const [repo, setRepo] = useState<LoadedRepo | null>(null);
  const [sourceTab, setSourceTab] = useState<"paste" | "repo">("paste");
  const [projectName, setProjectName] = useState("");
  const [docs, setDocs] = useState("");
  const [busy, setBusy] = useState(false);
  const [rightTab, setRightTab] = useState<"docs" | "chat">("docs");
  const [editTab, setEditTab] = useState<"preview" | "edit">("preview");

  const parsed = code.trim() ? parsePython(code) : null;

  const handleRepoLoad = (loaded: LoadedRepo) => {
    setRepo(loaded);
    setCode(loaded.combinedCode);
    if (!projectName) setProjectName(loaded.label);
  };

  const handleRepoClear = () => {
    setRepo(null);
    setCode("");
  };

  const handleGenerate = async () => {
    if (!code.trim()) {
      toast.error(sourceTab === "paste" ? "Paste some Python code first" : "Load a repository first");
      return;
    }
    setBusy(true);
    try {
      const result = await generate({
        data: {
          code,
          projectName: projectName || undefined,
          fileList: repo ? repo.files.map((f) => f.path) : undefined,
        },
      });
      setDocs(result.markdown);
      setRightTab("docs");
      setEditTab("preview");
      toast.success("Documentation generated");
    } catch (e) {
      console.error(e);
      const msg = e instanceof Error ? e.message : "Failed to generate docs";
      if (msg.includes("429")) toast.error("Rate limit — try again in a moment");
      else if (msg.includes("402")) toast.error("AI credits exhausted — top up your workspace");
      else toast.error(msg);
    } finally {
      setBusy(false);
    }
  };

  const handleExport = () => {
    if (!docs.trim()) {
      toast.error("Nothing to export yet");
      return;
    }
    const blob = new Blob([docs], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(projectName || "documentation").replace(/\s+/g, "-").toLowerCase()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="flex h-screen flex-col bg-background">
      <Toaster richColors position="top-right" theme="dark" />

      {/* Header */}
      <header className="border-b border-border bg-card/40 backdrop-blur px-5 py-3 flex items-center gap-4 shrink-0">
        <div className="flex items-center gap-2">
          <div className="size-8 rounded-md bg-primary/15 text-primary flex items-center justify-center">
            <Wand2 className="size-4" />
          </div>
          <div>
            <h1 className="text-base font-semibold leading-none">DocForge</h1>
            <p className="text-[11px] text-muted-foreground mt-0.5">AI Python documentation</p>
          </div>
        </div>
        <Input
          value={projectName}
          onChange={(e) => setProjectName(e.target.value)}
          placeholder="Project name (optional)"
          className="max-w-xs h-9 bg-input/40"
        />
        <div className="ml-auto flex items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setRepo(null);
              setSourceTab("paste");
              setCode(SAMPLE_CODE);
            }}
          >
            Load sample
          </Button>
          <Button variant="outline" size="sm" onClick={handleExport} disabled={!docs}>
            <Download className="size-4" /> Export .md
          </Button>
          <Button size="sm" onClick={handleGenerate} disabled={busy}>
            {busy ? <Loader2 className="size-4 animate-spin" /> : <Sparkles className="size-4" />}
            {busy ? "Generating..." : "Generate docs"}
          </Button>
        </div>
      </header>

      {/* Body */}
      <div className="flex-1 flex min-h-0">
        {/* Left: source input */}
        <div className="w-[42%] min-w-[340px] flex flex-col border-r border-border">
          <Tabs
            value={sourceTab}
            onValueChange={(v) => setSourceTab(v as "paste" | "repo")}
            className="flex flex-col flex-1 min-h-0"
          >
            <div className="px-3 py-2 border-b border-border flex items-center gap-2">
              <TabsList className="bg-muted/40 h-8">
                <TabsTrigger value="paste" className="text-xs h-6">
                  Paste code
                </TabsTrigger>
                <TabsTrigger value="repo" className="text-xs h-6">
                  Repository
                </TabsTrigger>
              </TabsList>
              {parsed && (
                <span className="ml-auto text-[11px] text-muted-foreground flex gap-3">
                  <span>{parsed.loc} LOC</span>
                  <span>{parsed.classes.length} cls</span>
                  <span>{parsed.functions.length} fn</span>
                  <span>{parsed.imports.length} imp</span>
                </span>
              )}
            </div>

            <TabsContent value="paste" className="flex-1 m-0 flex flex-col min-h-0">
              <Textarea
                value={repo ? "" : code}
                onChange={(e) => {
                  setRepo(null);
                  setCode(e.target.value);
                }}
                placeholder={
                  repo
                    ? `Repository "${repo.label}" is loaded. Switch to the Repository tab to view files, or paste here to replace it.`
                    : "# Paste your Python code here..."
                }
                spellCheck={false}
                className="flex-1 rounded-none border-0 font-mono text-[13px] leading-relaxed bg-background resize-none focus-visible:ring-0"
              />
            </TabsContent>

            <TabsContent value="repo" className="flex-1 m-0 flex flex-col min-h-0 overflow-hidden">
              <RepoSource
                loaded={repo}
                onLoad={handleRepoLoad}
                onClear={handleRepoClear}
                disabled={busy}
              />
              {repo && (
                <Textarea
                  value={code}
                  readOnly
                  spellCheck={false}
                  className="flex-1 rounded-none border-0 font-mono text-[12px] leading-relaxed bg-background resize-none focus-visible:ring-0"
                />
              )}
            </TabsContent>
          </Tabs>
        </div>


        {/* Right: tabs (Docs / Chat) */}
        <div className="flex-1 min-w-0">
          <Tabs value={rightTab} onValueChange={(v) => setRightTab(v as "docs" | "chat")} className="h-full flex flex-col">
            <div className="border-b border-border px-3 py-2 flex items-center gap-2">
              <TabsList className="bg-muted/40">
                <TabsTrigger value="docs" className="gap-1.5">
                  <FileText className="size-3.5" /> Documentation
                </TabsTrigger>
                <TabsTrigger value="chat" className="gap-1.5">
                  <MessageSquare className="size-3.5" /> Chat
                </TabsTrigger>
              </TabsList>
              {rightTab === "docs" && docs && (
                <Tabs value={editTab} onValueChange={(v) => setEditTab(v as "preview" | "edit")} className="ml-auto">
                  <TabsList className="bg-muted/40 h-8">
                    <TabsTrigger value="preview" className="text-xs h-6">Preview</TabsTrigger>
                    <TabsTrigger value="edit" className="text-xs h-6">Edit</TabsTrigger>
                  </TabsList>
                </Tabs>
              )}
            </div>

            <TabsContent value="docs" className="flex-1 overflow-hidden m-0">
              {!docs ? (
                <div className="h-full flex items-center justify-center text-center px-6">
                  <div className="max-w-sm">
                    <div className="size-12 rounded-xl bg-primary/15 text-primary flex items-center justify-center mx-auto mb-4">
                      <Wand2 className="size-5" />
                    </div>
                    <h2 className="font-semibold text-lg mb-1">No documentation yet</h2>
                    <p className="text-sm text-muted-foreground">
                      Paste Python code on the left and click <span className="text-foreground font-medium">Generate docs</span>.
                    </p>
                  </div>
                </div>
              ) : editTab === "preview" ? (
                <div className="h-full overflow-y-auto p-6">
                  <MarkdownView content={docs} />
                </div>
              ) : (
                <Textarea
                  value={docs}
                  onChange={(e) => setDocs(e.target.value)}
                  spellCheck={false}
                  className="h-full rounded-none border-0 font-mono text-[13px] leading-relaxed bg-background resize-none focus-visible:ring-0"
                />
              )}
            </TabsContent>

            <TabsContent value="chat" className="flex-1 overflow-hidden m-0">
              <ChatPanel code={code} docs={docs} />
            </TabsContent>
          </Tabs>
        </div>
      </div>
    </div>
  );
}
