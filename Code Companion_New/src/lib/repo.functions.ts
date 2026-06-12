import { createServerFn } from "@tanstack/react-start";
import { strFromU8, unzipSync } from "fflate";
import { z } from "zod";

export interface RepoFile {
  path: string;
  content: string;
}

export interface IngestResult {
  files: RepoFile[];
  repo: string;
  totalBytes: number;
  truncated: boolean;
}

const SKIP_DIR_SEGMENTS = new Set([
  "__pycache__",
  ".venv",
  "venv",
  "env",
  ".env",
  ".git",
  ".github",
  "node_modules",
  "dist",
  "build",
  ".tox",
  ".pytest_cache",
  ".mypy_cache",
  "site-packages",
  ".idea",
  ".vscode",
  "egg-info",
]);

const MAX_FILES = 200;
const MAX_TOTAL_BYTES = 600_000;
const MAX_FILE_BYTES = 200_000;

function shouldKeep(path: string): boolean {
  if (!path.endsWith(".py")) return false;
  const parts = path.split("/");
  for (const p of parts) {
    if (SKIP_DIR_SEGMENTS.has(p)) return false;
    if (p.endsWith(".egg-info")) return false;
  }
  return true;
}

function stripTopDir(name: string): string {
  // GitHub zips wrap everything in a single top-level dir like "owner-repo-sha/"
  return name.replace(/^[^/]+\//, "");
}

function extractZip(bytes: Uint8Array): { files: RepoFile[]; totalBytes: number; truncated: boolean } {
  let unzipped: Record<string, Uint8Array>;
  try {
    unzipped = unzipSync(bytes);
  } catch (e) {
    throw new Error("Failed to read ZIP — file may be corrupt or not a valid archive");
  }

  // Sort for deterministic order
  const entries = Object.entries(unzipped).sort(([a], [b]) => a.localeCompare(b));

  const files: RepoFile[] = [];
  let totalBytes = 0;
  let truncated = false;

  for (const [name, data] of entries) {
    const path = stripTopDir(name);
    if (!path || path.endsWith("/")) continue;
    if (!shouldKeep(path)) continue;
    if (files.length >= MAX_FILES) {
      truncated = true;
      break;
    }

    let content: string;
    try {
      content = strFromU8(data);
    } catch {
      continue; // skip binary that happens to be named .py
    }

    if (content.length > MAX_FILE_BYTES) {
      content = content.slice(0, MAX_FILE_BYTES) + "\n# ... [file truncated]";
      truncated = true;
    }

    if (totalBytes + content.length > MAX_TOTAL_BYTES) {
      const remaining = Math.max(0, MAX_TOTAL_BYTES - totalBytes);
      if (remaining > 500) {
        files.push({ path, content: content.slice(0, remaining) + "\n# ... [repo truncated]" });
        totalBytes += remaining;
      }
      truncated = true;
      break;
    }

    files.push({ path, content });
    totalBytes += content.length;
  }

  return { files, totalBytes, truncated };
}

function parseGithubUrl(input: string): { owner: string; repo: string; ref?: string } {
  const trimmed = input.trim().replace(/\.git$/, "").replace(/\/$/, "");

  // shorthand: owner/repo
  const shorthand = trimmed.match(/^([\w.-]+)\/([\w.-]+)$/);
  if (shorthand) return { owner: shorthand[1], repo: shorthand[2] };

  // full URL with optional tree/blob ref
  const m = trimmed.match(
    /(?:https?:\/\/)?(?:www\.)?github\.com\/([\w.-]+)\/([\w.-]+?)(?:\/(?:tree|blob)\/([^/]+))?(?:\/.*)?$/i,
  );
  if (m) return { owner: m[1], repo: m[2], ref: m[3] };

  throw new Error("Invalid GitHub URL. Use https://github.com/owner/repo or owner/repo");
}

export const ingestGithub = createServerFn({ method: "POST" })
  .inputValidator((input: unknown) =>
    z
      .object({
        url: z.string().trim().min(1).max(500),
      })
      .parse(input),
  )
  .handler(async ({ data }): Promise<IngestResult> => {
    const { owner, repo, ref } = parseGithubUrl(data.url);
    const apiUrl = ref
      ? `https://api.github.com/repos/${owner}/${repo}/zipball/${ref}`
      : `https://api.github.com/repos/${owner}/${repo}/zipball`;

    const headers: Record<string, string> = {
      "User-Agent": "DocForge",
      Accept: "application/vnd.github+json",
    };
    const token = process.env.GITHUB_TOKEN;
    if (token) headers.Authorization = `Bearer ${token}`;

    const res = await fetch(apiUrl, { headers });
    if (!res.ok) {
      if (res.status === 404) throw new Error("Repository not found, or it's private");
      if (res.status === 403) throw new Error("GitHub rate limit hit — try again later");
      throw new Error(`GitHub error ${res.status}`);
    }

    const buf = await res.arrayBuffer();
    if (buf.byteLength > 25_000_000) {
      throw new Error("Repository archive too large (>25MB)");
    }
    const bytes = new Uint8Array(buf);
    const { files, totalBytes, truncated } = extractZip(bytes);

    if (files.length === 0) {
      throw new Error("No Python files found in this repository");
    }

    return {
      files,
      repo: `${owner}/${repo}${ref ? `@${ref}` : ""}`,
      totalBytes,
      truncated,
    };
  });

export const ingestZip = createServerFn({ method: "POST" })
  .inputValidator((input: unknown) =>
    z
      .object({
        zipBase64: z.string().min(1).max(20_000_000),
        name: z.string().max(200).optional(),
      })
      .parse(input),
  )
  .handler(async ({ data }): Promise<IngestResult> => {
    let bytes: Uint8Array;
    try {
      const bin = atob(data.zipBase64);
      bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    } catch {
      throw new Error("Invalid ZIP upload");
    }
    if (bytes.byteLength > 15_000_000) {
      throw new Error("ZIP too large (>15MB)");
    }

    const { files, totalBytes, truncated } = extractZip(bytes);
    if (files.length === 0) {
      throw new Error("No Python files found in the ZIP");
    }

    return {
      files,
      repo: data.name || "uploaded.zip",
      totalBytes,
      truncated,
    };
  });
