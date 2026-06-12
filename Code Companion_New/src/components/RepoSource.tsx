import { useServerFn } from "@tanstack/react-start";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { ChevronRight, FileCode, Github, Loader2, Upload, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ingestGithub, ingestZip, type RepoFile } from "@/lib/repo.functions";

export interface LoadedRepo {
  files: RepoFile[];
  label: string;
  combinedCode: string;
  truncated: boolean;
}

interface RepoSourceProps {
  onLoad: (repo: LoadedRepo) => void;
  onClear: () => void;
  loaded: LoadedRepo | null;
  disabled?: boolean;
}

function combine(files: RepoFile[]): string {
  return files
    .map((f) => `# === FILE: ${f.path} ===\n${f.content}`)
    .join("\n\n");
}

export function RepoSource({ onLoad, onClear, loaded, disabled }: RepoSourceProps) {
  const ghFn = useServerFn(ingestGithub);
  const zipFn = useServerFn(ingestZip);
  const [tab, setTab] = useState<"github" | "upload">("github");
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [expanded, setExpanded] = useState(true);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleGithub = async () => {
    if (!url.trim()) {
      toast.error("Enter a GitHub URL");
      return;
    }
    setBusy(true);
    try {
      const result = await ghFn({ data: { url: url.trim() } });
      onLoad({
        files: result.files,
        label: result.repo,
        combinedCode: combine(result.files),
        truncated: result.truncated,
      });
      toast.success(`Loaded ${result.files.length} Python files from ${result.repo}`);
      if (result.truncated) {
        toast.warning("Repository was large — some files were truncated");
      }
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to fetch repo");
    } finally {
      setBusy(false);
    }
  };

  const handleZip = async (file: File) => {
    if (file.size > 15_000_000) {
      toast.error("ZIP too large (>15MB)");
      return;
    }
    setBusy(true);
    try {
      const buf = await file.arrayBuffer();
      // base64 encode in chunks to avoid call stack issues
      const bytes = new Uint8Array(buf);
      let binary = "";
      const chunk = 0x8000;
      for (let i = 0; i < bytes.length; i += chunk) {
        binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
      }
      const zipBase64 = btoa(binary);
      const result = await zipFn({ data: { zipBase64, name: file.name } });
      onLoad({
        files: result.files,
        label: result.repo,
        combinedCode: combine(result.files),
        truncated: result.truncated,
      });
      toast.success(`Loaded ${result.files.length} Python files from ${file.name}`);
      if (result.truncated) toast.warning("ZIP was large — some files were truncated");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Failed to read ZIP");
    } finally {
      setBusy(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  if (loaded) {
    return (
      <div className="border-b border-border bg-card/30">
        <div className="px-4 py-2 flex items-center gap-2 text-sm">
          <button
            onClick={() => setExpanded((e) => !e)}
            className="flex items-center gap-1.5 hover:text-foreground text-muted-foreground"
          >
            <ChevronRight
              className={`size-3.5 transition-transform ${expanded ? "rotate-90" : ""}`}
            />
            <FileCode className="size-3.5 text-primary" />
            <span className="font-medium text-foreground">{loaded.label}</span>
            <span className="text-xs text-muted-foreground">
              {loaded.files.length} files
            </span>
            {loaded.truncated && (
              <span className="text-[10px] uppercase tracking-wide bg-destructive/15 text-destructive px-1.5 py-0.5 rounded">
                truncated
              </span>
            )}
          </button>
          <Button
            variant="ghost"
            size="sm"
            className="ml-auto h-7 px-2 text-xs"
            onClick={onClear}
            disabled={disabled}
          >
            <X className="size-3.5" /> Clear
          </Button>
        </div>
        {expanded && (
          <ul className="max-h-44 overflow-y-auto px-4 pb-3 space-y-0.5">
            {loaded.files.map((f) => (
              <li
                key={f.path}
                className="text-xs font-mono text-muted-foreground truncate hover:text-foreground"
                title={f.path}
              >
                {f.path}
              </li>
            ))}
          </ul>
        )}
      </div>
    );
  }

  return (
    <div className="border-b border-border bg-card/20 p-3">
      <Tabs value={tab} onValueChange={(v) => setTab(v as "github" | "upload")}>
        <TabsList className="bg-muted/40 h-8">
          <TabsTrigger value="github" className="text-xs h-6 gap-1.5">
            <Github className="size-3.5" /> GitHub URL
          </TabsTrigger>
          <TabsTrigger value="upload" className="text-xs h-6 gap-1.5">
            <Upload className="size-3.5" /> Upload ZIP
          </TabsTrigger>
        </TabsList>

        <TabsContent value="github" className="mt-3">
          <div className="flex gap-2">
            <Input
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") handleGithub();
              }}
              placeholder="https://github.com/owner/repo  or  owner/repo"
              className="h-9 bg-input/40 text-sm"
              disabled={busy || disabled}
            />
            <Button onClick={handleGithub} disabled={busy || disabled} size="sm" className="h-9">
              {busy ? <Loader2 className="size-4 animate-spin" /> : "Fetch"}
            </Button>
          </div>
          <p className="text-[11px] text-muted-foreground mt-2">
            Public repos only. We extract <code className="text-foreground">.py</code> files (up to
            200 files / 600KB total).
          </p>
        </TabsContent>

        <TabsContent value="upload" className="mt-3">
          <input
            ref={fileInputRef}
            type="file"
            accept=".zip,application/zip,application/x-zip-compressed"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) handleZip(f);
            }}
          />
          <Button
            variant="outline"
            onClick={() => fileInputRef.current?.click()}
            disabled={busy || disabled}
            className="w-full h-9"
          >
            {busy ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Upload className="size-4" />
            )}
            {busy ? "Reading ZIP..." : "Choose ZIP file"}
          </Button>
          <p className="text-[11px] text-muted-foreground mt-2">
            Max 15MB. Only <code className="text-foreground">.py</code> files are kept.
          </p>
        </TabsContent>
      </Tabs>
    </div>
  );
}
