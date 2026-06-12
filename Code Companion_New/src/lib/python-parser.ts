// Lightweight regex-based Python parser.
// Extracts imports, top-level classes, and functions (with parameters & docstrings).
// Good enough for an MVP — not a full AST.

export interface PyParam {
  name: string;
  annotation?: string;
  default?: string;
}

export interface PyFunction {
  name: string;
  params: PyParam[];
  returns?: string;
  docstring?: string;
  decorators: string[];
  lineno: number;
  isMethod?: boolean;
}

export interface PyClass {
  name: string;
  bases: string[];
  docstring?: string;
  methods: PyFunction[];
  lineno: number;
}

export interface PyParsed {
  imports: string[];
  classes: PyClass[];
  functions: PyFunction[];
  loc: number;
}

function parseParams(raw: string): PyParam[] {
  const params: PyParam[] = [];
  // split on commas not inside brackets
  let depth = 0;
  let buf = "";
  const pieces: string[] = [];
  for (const ch of raw) {
    if (ch === "(" || ch === "[" || ch === "{") depth++;
    else if (ch === ")" || ch === "]" || ch === "}") depth--;
    if (ch === "," && depth === 0) {
      pieces.push(buf);
      buf = "";
    } else buf += ch;
  }
  if (buf.trim()) pieces.push(buf);

  for (const p of pieces) {
    const part = p.trim();
    if (!part || part === "self" || part === "cls" || part === "/" || part === "*") {
      if (part === "self" || part === "cls") params.push({ name: part });
      continue;
    }
    let name = part;
    let annotation: string | undefined;
    let def: string | undefined;

    const eq = name.indexOf("=");
    if (eq >= 0) {
      def = name.slice(eq + 1).trim();
      name = name.slice(0, eq).trim();
    }
    const colon = name.indexOf(":");
    if (colon >= 0) {
      annotation = name.slice(colon + 1).trim();
      name = name.slice(0, colon).trim();
    }
    name = name.replace(/^\*+/, "");
    if (name) params.push({ name, annotation, default: def });
  }
  return params;
}

function extractDocstring(lines: string[], startIdx: number, bodyIndent: number): string | undefined {
  for (let i = startIdx; i < Math.min(startIdx + 3, lines.length); i++) {
    const line = lines[i];
    if (!line.trim()) continue;
    const indent = line.match(/^\s*/)?.[0].length ?? 0;
    if (indent < bodyIndent) return undefined;
    const m = line.trim().match(/^(?:r|u|b)?("""|''')([\s\S]*?)$/);
    if (!m) return undefined;
    const quote = m[1];
    // single-line docstring
    const rest = m[2];
    if (rest.endsWith(quote) && rest.length >= quote.length) {
      return rest.slice(0, rest.length - quote.length).trim();
    }
    // multi-line
    const parts = [rest];
    for (let j = i + 1; j < lines.length; j++) {
      const l = lines[j];
      const endIdx = l.indexOf(quote);
      if (endIdx >= 0) {
        parts.push(l.slice(0, endIdx));
        return parts.join("\n").trim();
      }
      parts.push(l);
    }
    return parts.join("\n").trim();
  }
  return undefined;
}

export function parsePython(source: string): PyParsed {
  const lines = source.split(/\r?\n/);
  const parsed: PyParsed = {
    imports: [],
    classes: [],
    functions: [],
    loc: lines.length,
  };

  const classRe = /^(\s*)class\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(([^)]*)\))?\s*:/;
  const funcRe = /^(\s*)(?:async\s+)?def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)\s*(?:->\s*([^:]+))?\s*:/;
  const importRe = /^\s*(?:from\s+([\w.]+)\s+import\s+(.+)|import\s+(.+))/;
  const decoratorRe = /^(\s*)@(.+)$/;

  let currentClass: PyClass | null = null;
  let pendingDecorators: string[] = [];

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];

    const imp = line.match(importRe);
    if (imp) {
      parsed.imports.push(line.trim());
      continue;
    }

    const dec = line.match(decoratorRe);
    if (dec) {
      pendingDecorators.push(dec[2].trim());
      continue;
    }

    const cls = line.match(classRe);
    if (cls) {
      const indent = cls[1].length;
      const cl: PyClass = {
        name: cls[2],
        bases: cls[3] ? cls[3].split(",").map((s) => s.trim()).filter(Boolean) : [],
        methods: [],
        lineno: i + 1,
        docstring: extractDocstring(lines, i + 1, indent + 1),
      };
      parsed.classes.push(cl);
      currentClass = cl;
      pendingDecorators = [];
      continue;
    }

    const fn = line.match(funcRe);
    if (fn) {
      const indent = fn[1].length;
      const f: PyFunction = {
        name: fn[2],
        params: parseParams(fn[3]),
        returns: fn[4]?.trim(),
        decorators: pendingDecorators,
        lineno: i + 1,
        docstring: extractDocstring(lines, i + 1, indent + 1),
      };
      pendingDecorators = [];
      if (currentClass && indent > 0) {
        f.isMethod = true;
        currentClass.methods.push(f);
      } else {
        currentClass = null;
        parsed.functions.push(f);
      }
      continue;
    }

    // dedent — close current class context
    if (line.trim() && currentClass && /^\S/.test(line)) {
      currentClass = null;
    }
  }

  return parsed;
}
