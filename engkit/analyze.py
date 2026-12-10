from __future__ import annotations

import ast
from pathlib import Path
from .core import files, policy, sha


FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
BRANCHES = (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler)
LOOPS = (ast.For, ast.AsyncFor, ast.While)


class Metrics(ast.NodeVisitor):
    def __init__(self):
        self.cc = 1
        self.cognitive = 0
        self.depth = 0
        self.max_depth = 0
        self.loop_depth = 0
        self.max_loop = 0
        self.calls = False
        self.comprehensions = False

    def visit_FunctionDef(self, node):
        # Nested functions measured independently.
        return

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef

    def generic_visit(self, node):
        branch = isinstance(node, BRANCHES)
        loop = isinstance(node, LOOPS)
        if branch:
            self.cc += 1
            self.cognitive += 1 + self.depth
            self.depth += 1
            self.max_depth = max(self.max_depth, self.depth)
        if loop:
            self.loop_depth += 1
            self.max_loop = max(self.max_loop, self.loop_depth)
        if isinstance(node, ast.BoolOp):
            self.cc += len(node.values) - 1
            self.cognitive += len(node.values) - 1
        if isinstance(node, ast.Match):
            self.cc += max(0, len(node.cases) - 1)
            self.cognitive += len(node.cases)
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            self.comprehensions = True
            self.cc += sum(1 + len(g.ifs) for g in node.generators)
        if isinstance(node, ast.Call):
            self.calls = True
        super().generic_visit(node)
        if branch:
            self.depth -= 1
        if loop:
            self.loop_depth -= 1


def metrics(fn):
    m = Metrics()
    for statement in fn.body:
        m.visit(statement)
    estimate = "unknown"
    if not m.calls and not m.comprehensions:
        estimate = {0: "O(1)", 1: "O(n)", 2: "O(n^2)"}.get(m.max_loop, "O(n^" + str(m.max_loop) + ")")
    return {"cyclomatic_approx": m.cc, "cognitive_approx": m.cognitive, "nesting": m.max_depth,
            "loop_depth": m.max_loop, "time_candidate": estimate, "space_candidate": "unknown",
            "assumptions": "Syntactic estimate only; assumes each loop scales with the same n and constant-time body. While termination and library/operator costs not proved."}


def is_placeholder(fn):
    body = [s for s in fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))]
    return not body or (len(body) == 1 and (
        isinstance(body[0], ast.Pass) or
        isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and body[0].value.value is Ellipsis or
        isinstance(body[0], ast.Raise) and isinstance(body[0].exc, (ast.Name, ast.Call)) and
        getattr(body[0].exc if isinstance(body[0].exc, ast.Name) else body[0].exc.func, "id", "") == "NotImplementedError"))


def scan(root: Path):
    p = policy(root)
    rows, findings, imports = [], [], {}
    incomplete = []
    def finding(rule, path, symbol, line, message):
        findings.append({"id": sha((rule + "|" + path + "|" + symbol).encode())[:16], "rule": rule, "path": path, "symbol": symbol, "line": line, "message": message})

    python_paths = [(name, path) for name, path in files(root) if name.endswith(".py")]
    modules = {name.removesuffix(".py").replace("/", ".").removesuffix(".__init__"): name for name, _ in python_paths}
    for name, path in python_paths:
        try:
            source = path.read_bytes()
            tree = ast.parse(source, filename=name)
            compile(tree, name, "exec")
        except (SyntaxError, UnicodeError, OSError, RecursionError, ValueError) as exc:
            incomplete.append(name)
            rule = "syntax" if isinstance(exc, (SyntaxError, UnicodeError, ValueError)) else "analysis_incomplete"
            finding(rule, name, "", getattr(exc, "lineno", 0) or 0, str(exc))
            continue
        package = name.removesuffix(".py").replace("/", ".").split(".")[:-1]
        refs = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            prefix = package[:len(package) - node.level + 1] if node.level and node.level <= len(package) else []
            base = ".".join([*prefix, *([node.module] if node.module else [])])
            if base:
                refs.add(base)
                refs.update(base + "." + a.name for a in node.names)
        imports[name] = sorted(refs)
        class Walker(ast.NodeVisitor):
            def __init__(self):
                self.stack = []
            def visit_ClassDef(self, node):
                self.stack.append(node.name)
                self.generic_visit(node)
                self.stack.pop()
            def visit_FunctionDef(self, node):
                symbol = ".".join([*self.stack, node.name])
                row = {"path": name, "symbol": symbol, "line": node.lineno, **metrics(node)}
                rows.append(row)
                for field, limit in [("cyclomatic_approx", p["max_cyclomatic"]), ("cognitive_approx", p["max_cognitive_estimate"]), ("nesting", p["max_nesting"])]:
                    if row[field] > limit:
                        finding(field, name, symbol, node.lineno, str(row[field]) + " > " + str(limit))
                if is_placeholder(node):
                    finding("placeholder_candidate", name, symbol, node.lineno, "Empty or NotImplementedError body; human review required")
                self.stack.append(node.name)
                self.generic_visit(node)
                self.stack.pop()
            visit_AsyncFunctionDef = visit_FunctionDef
        try:
            Walker().visit(tree)
        except RecursionError as exc:
            incomplete.append(name)
            finding("analysis_incomplete", name, "", 0, str(exc))
    edges = {name: sorted({modules[m] for m in values if m in modules and modules[m] != name}) for name, values in imports.items()}
    visiting, visited, cycles = set(), set(), []
    def dfs(node, stack):
        if node in visiting:
            cycles.append(stack[stack.index(node):] + [node])
            return
        if node in visited:
            return
        visiting.add(node)
        for nxt in edges.get(node, []):
            dfs(nxt, stack + [node])
        visiting.remove(node)
        visited.add(node)
    for node in edges:
        dfs(node, [])
    for cycle in cycles:
        finding("import_cycle_candidate", cycle[0], " -> ".join(cycle), 0, "Static import cycle")
    return {"language": "Python", "files_scanned": len(python_paths), "files_analyzed": len(python_paths) - len(incomplete), "files_incomplete": incomplete, "functions": rows, "findings": findings, "imports": imports, "dependency_edges": edges, "cycles": cycles, "limitations": ["Relative imports are best-effort; dynamic imports and package resolution are incomplete", "Complexity metrics are approximations", "No automatic proof of semantic correctness or memory complexity"]}
