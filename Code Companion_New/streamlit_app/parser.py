"""Python source parsing using the stdlib `ast` module.

Extracts imports, classes (with methods), and top-level functions plus
their docstrings, parameters and return annotations.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field, asdict
from typing import List, Optional


@dataclass
class Param:
    name: str
    annotation: Optional[str] = None
    default: Optional[str] = None


@dataclass
class FunctionInfo:
    name: str
    params: List[Param] = field(default_factory=list)
    returns: Optional[str] = None
    docstring: Optional[str] = None
    lineno: int = 0


@dataclass
class ClassInfo:
    name: str
    bases: List[str] = field(default_factory=list)
    docstring: Optional[str] = None
    methods: List[FunctionInfo] = field(default_factory=list)
    lineno: int = 0


@dataclass
class ParsedModule:
    imports: List[str] = field(default_factory=list)
    classes: List[ClassInfo] = field(default_factory=list)
    functions: List[FunctionInfo] = field(default_factory=list)
    loc: int = 0
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


def _ann(node) -> Optional[str]:
    if node is None:
        return None
    try:
        return ast.unparse(node)
    except Exception:
        return None


def _func(node: ast.FunctionDef | ast.AsyncFunctionDef) -> FunctionInfo:
    params: List[Param] = []
    args = node.args
    defaults = [None] * (len(args.args) - len(args.defaults)) + [
        _ann(d) for d in args.defaults
    ]
    for a, default in zip(args.args, defaults):
        params.append(Param(name=a.arg, annotation=_ann(a.annotation), default=default))
    for a in args.kwonlyargs:
        params.append(Param(name=a.arg, annotation=_ann(a.annotation)))
    return FunctionInfo(
        name=node.name,
        params=params,
        returns=_ann(node.returns),
        docstring=ast.get_docstring(node),
        lineno=node.lineno,
    )


def parse_python(code: str) -> ParsedModule:
    result = ParsedModule(loc=len(code.splitlines()))
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        result.error = f"SyntaxError: {e.msg} (line {e.lineno})"
        return result

    for node in tree.body:
        if isinstance(node, ast.Import):
            for n in node.names:
                result.imports.append(n.name)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            for n in node.names:
                result.imports.append(f"{mod}.{n.name}" if mod else n.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            result.functions.append(_func(node))
        elif isinstance(node, ast.ClassDef):
            ci = ClassInfo(
                name=node.name,
                bases=[_ann(b) or "" for b in node.bases],
                docstring=ast.get_docstring(node),
                lineno=node.lineno,
            )
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    ci.methods.append(_func(sub))
            result.classes.append(ci)
    return result


def summarize(p: ParsedModule) -> str:
    lines = [f"Lines of code: {p.loc}"]
    if p.error:
        lines.append(f"Parse error: {p.error}")
    if p.imports:
        lines.append(f"Imports ({len(p.imports)}):")
        for imp in p.imports[:40]:
            lines.append(f"  {imp}")
    if p.classes:
        lines.append(f"Classes ({len(p.classes)}):")
        for c in p.classes:
            bases = f"({', '.join(c.bases)})" if c.bases else ""
            lines.append(f"  class {c.name}{bases}")
            if c.docstring:
                lines.append(f'    """{c.docstring.splitlines()[0]}"""')
            for m in c.methods:
                params = ", ".join(p.name for p in m.params)
                ret = f" -> {m.returns}" if m.returns else ""
                lines.append(f"    def {m.name}({params}){ret}")
    if p.functions:
        lines.append(f"Functions ({len(p.functions)}):")
        for f in p.functions:
            params = ", ".join(p.name for p in f.params)
            ret = f" -> {f.returns}" if f.returns else ""
            lines.append(f"  def {f.name}({params}){ret}")
            if f.docstring:
                lines.append(f'    """{f.docstring.splitlines()[0]}"""')
    return "\n".join(lines)
