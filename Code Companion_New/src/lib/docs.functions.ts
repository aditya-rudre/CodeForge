import { createServerFn } from "@tanstack/react-start";
import { generateText } from "ai";
import { z } from "zod";
import { createLovableAiGatewayProvider } from "./ai-gateway.server";
import { parsePython, type PyParsed } from "./python-parser";


function summarizeParsed(p: PyParsed): string {
  const lines: string[] = [];
  lines.push(`Lines of code: ${p.loc}`);
  if (p.imports.length) {
    lines.push(`Imports (${p.imports.length}):`);
    for (const imp of p.imports.slice(0, 40)) lines.push(`  ${imp}`);
  }
  if (p.classes.length) {
    lines.push(`Classes (${p.classes.length}):`);
    for (const c of p.classes) {
      lines.push(`  class ${c.name}${c.bases.length ? `(${c.bases.join(", ")})` : ""}`);
      if (c.docstring) lines.push(`    """${c.docstring.split("\n")[0]}"""`);
      for (const m of c.methods) {
        const params = m.params.map((p) => p.name).join(", ");
        lines.push(`    def ${m.name}(${params})${m.returns ? ` -> ${m.returns}` : ""}`);
      }
    }
  }
  if (p.functions.length) {
    lines.push(`Functions (${p.functions.length}):`);
    for (const f of p.functions) {
      const params = f.params.map((p) => p.name).join(", ");
      lines.push(`  def ${f.name}(${params})${f.returns ? ` -> ${f.returns}` : ""}`);
      if (f.docstring) lines.push(`    """${f.docstring.split("\n")[0]}"""`);
    }
  }
  return lines.join("\n");
}

const InputSchema = z.object({
  code: z.string().min(1).max(800_000),
  projectName: z.string().max(120).optional(),
  fileList: z.array(z.string()).max(500).optional(),
});

export const generateDocs = createServerFn({ method: "POST" })
  .inputValidator((input: unknown) => InputSchema.parse(input))
  .handler(async ({ data }) => {
    const apiKey = process.env.LOVABLE_API_KEY;
    if (!apiKey) throw new Error("Missing LOVABLE_API_KEY");

    const parsed = parsePython(data.code);
    const summary = summarizeParsed(parsed);
    const isMulti = (data.fileList?.length ?? 0) > 0;

    const gateway = createLovableAiGatewayProvider(apiKey);
    const model = gateway("google/gemini-3-flash-preview");

    const fileListBlock = isMulti
      ? `\n## Files in this project (${data.fileList!.length})\n${data.fileList!.map((f) => `- ${f}`).join("\n")}\n`
      : "";

    const prompt = `You are a senior engineer writing developer documentation.
Generate comprehensive Markdown documentation for the following Python ${isMulti ? "project" : "code"}.

Project name: ${data.projectName || (isMulti ? "Untitled Project" : "Untitled Snippet")}
${fileListBlock}
${isMulti ? "The source below contains multiple files separated by `# === FILE: path ===` markers. Treat each section as a separate module and use file paths as module identifiers." : ""}

## Parsed structure
\`\`\`
${summary}
\`\`\`

## Source code
\`\`\`python
${data.code.slice(0, 200_000)}
\`\`\`

Produce well-structured Markdown with these sections:
1. # Project Overview — what the project does, in 2–4 paragraphs.
2. ## Architecture — modules${isMulti ? " (one entry per file)" : ""}, key dependencies, how pieces fit together.
3. ## Modules / Classes — for each class: purpose, attributes, methods (with parameters & return values).
4. ## Functions — for each top-level function: purpose, parameters, return values, example usage.
5. ## Getting Starters — install hints (inferred from imports) and a minimal usage example.

Use clean Markdown. Use code fences with language tags. Be concrete and reference real names from the code. Do not invent functionality that isn't there.`;

    const { text } = await generateText({
      model,
      prompt,
    });

    return { markdown: text, parsed };
  });

export const parseOnly = createServerFn({ method: "POST" })
  .inputValidator((input: unknown) => z.object({ code: z.string() }).parse(input))
  .handler(async ({ data }) => {
    return { parsed: parsePython(data.code) };
  });
