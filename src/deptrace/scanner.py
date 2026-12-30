"""AST-based extraction of modules and internal import dependencies."""

from __future__ import annotations

import ast
import importlib.util
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .models import ImportEdge, Module, module_sort_key

IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    "build",
    "dist",
    "docs",
    "doc",
    "examples",
    "example",
    "benchmarks",
    "benchmark",
    "scripts",
    "tools",
    "tests",
    "test",
    "testing",
    "dummyserver",
}

EDGE_WEIGHTS = {
    "top_level": 1.0,
    "conditional": 0.85,
    "dynamic": 0.80,
    "deferred": 0.70,
}


@dataclass
class ScanDiagnostics:
    files_scanned: int = 0
    parse_errors: int = 0
    internal_imports: int = 0
    external_imports: int = 0
    unresolved_dynamic: int = 0
    source_roots: list[str] = field(default_factory=list)
    packages: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _is_test_or_doc_dir(name: str) -> bool:
    return name in IGNORED_DIRS or name.startswith("test_") or name.endswith("_tests")


def _discover_packages(root: Path) -> list[tuple[str, Path]]:
    """Find importable top-level packages in root, ``src`` and ``lib`` layouts.

    Regular packages (directories with ``__init__.py``) are preferred.  If a
    source root contains no regular packages, namespace packages with at least
    one Python file are accepted as a conservative fallback.
    """

    root = root.resolve()
    found: dict[str, tuple[str, Path]] = {}
    for base_name in ("src", "lib", ""):
        base = root / base_name if base_name else root
        if not base.is_dir():
            continue
        regular: list[Path] = []
        namespace: list[Path] = []
        for child in sorted(base.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir() or _is_test_or_doc_dir(child.name) or child.name.startswith("."):
                continue
            if (child / "__init__.py").is_file():
                regular.append(child)
            elif any(p.is_file() for p in child.rglob("*.py")):
                namespace.append(child)
        use = regular or namespace
        if not regular:
            # A source root such as src/ should only be treated as namespace
            # packages when there is no regular package there.  At repository
            # root, avoid sweeping arbitrary non-package folders.
            use = namespace if base_name in {"src", "lib"} else []
        for package in use:
            if package.name not in found:
                found[package.name] = ("src" if base_name == "src" else base_name or "root", package)
    if not found:
        # A single-module distribution (for example ``foo.py``) is uncommon in
        # the evaluation corpus but easy to support at module granularity.
        for path in sorted(root.glob("*.py")):
            name = path.stem
            if name.startswith("test_") or name.startswith("_") or name in {"setup", "conftest"}:
                continue
            found[name] = ("root", path)
    return [found[name] for name in sorted(found, key=lambda n: n.lower())]


def _module_name(path: Path, package_dir: Path, package_name: str) -> str:
    if path == package_dir:
        return package_name
    relative = path.relative_to(package_dir).with_suffix("")
    parts = [package_name, *relative.parts]
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _iter_python_files(package_dir: Path) -> Iterable[Path]:
    if package_dir.is_file():
        yield package_dir
        return
    for path in sorted(package_dir.rglob("*.py")):
        relative_parts = path.relative_to(package_dir).parts[:-1]
        if any(_is_test_or_doc_dir(part) or part.startswith(".") for part in relative_parts):
            continue
        if path.name.startswith("."):
            continue
        yield path


def _literal_all(tree: ast.Module) -> list[str] | None:
    names: list[str] = []
    found = False
    for node in tree.body:
        targets: list[ast.expr] = []
        value: ast.expr | None = None
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign):
            targets, value = [node.target], node.value
        if not any(isinstance(t, ast.Name) and t.id == "__all__" for t in targets):
            continue
        if isinstance(value, (ast.List, ast.Tuple, ast.Set)):
            strings = [e.value for e in value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if strings:
                found = True
                names.extend(strings)
    return sorted(set(names)) if found else None


def _classified_imports(tree: ast.Module) -> list[tuple[ast.AST, str]]:
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent

    def classify(node: ast.AST) -> str:
        current = parents.get(node)
        conditional = False
        while current is not None:
            if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                return "deferred"
            if isinstance(current, (ast.If, ast.Try, ast.With, ast.For, ast.While)):
                conditional = True
            current = parents.get(current)
        return "conditional" if conditional else "top_level"

    found: list[tuple[ast.AST, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            found.append((node, classify(node)))
        elif isinstance(node, ast.Call) and _dynamic_import_name(node) is not None:
            found.append((node, classify(node)))
    return found


def _dynamic_import_name(node: ast.Call) -> str | None:
    func = node.func
    is_import_module = (
        isinstance(func, ast.Attribute)
        and func.attr == "import_module"
        and isinstance(func.value, ast.Name)
        and func.value.id == "importlib"
    )
    is_builtin_import = isinstance(func, ast.Name) and func.id == "__import__"
    if not (is_import_module or is_builtin_import) or not node.args:
        return None
    first = node.args[0]
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        return first.value
    return None


class _ImportCollector:
    """Turn raw AST imports into candidate dotted module names."""

    def __init__(self, current_module: str, is_package: bool, known: set[str]):
        self.current_module = current_module
        self.known = known
        self.package = current_module if is_package else current_module.rpartition(".")[0]

    def resolve(self, candidate: str) -> str | None:
        if candidate in self.known:
            return candidate
        parts = candidate.split(".")
        for end in range(len(parts), 0, -1):
            prefix = ".".join(parts[:end])
            if prefix in self.known:
                return prefix
        return None

    def from_import(self, node: ast.ImportFrom) -> list[str]:
        if node.level:
            parts = self.package.split(".") if self.package else []
            up = node.level - 1
            if up > len(parts):
                return []
            base_parts = parts[: len(parts) - up] if up else parts
            if node.module:
                base = ".".join([*base_parts, node.module]) if base_parts else node.module
            else:
                base = ".".join(base_parts)
        else:
            base = node.module or ""
        candidates: list[str] = []
        for alias in node.names:
            if alias.name == "*":
                continue
            full = f"{base}.{alias.name}" if base else alias.name
            # Prefer a real submodule over the package that contains it.  For
            # ``from . import name`` an unresolved name is an attribute, not a
            # dependency on the parent package, so leave it unresolved.
            candidates.append(full)
        if node.module is not None:
            candidates.append(base)
        elif not node.level:
            candidates.append(base)
        resolved: list[str] = []
        for candidate in dict.fromkeys(candidates):
            target = self.resolve(candidate)
            if target and target != self.current_module:
                resolved.append(target)
        return resolved

    def import_names(self, node: ast.Import) -> list[str]:
        resolved: list[str] = []
        for alias in node.names:
            target = self.resolve(alias.name)
            if target and target != self.current_module:
                resolved.append(target)
        return resolved

    def dynamic_name(self, name: str) -> list[str]:
        candidate = name
        if name.startswith(".") and self.package:
            try:
                candidate = importlib.util.resolve_name(name, self.package)
            except (ImportError, ValueError):
                return []
        target = self.resolve(candidate)
        return [target] if target and target != self.current_module else []


def _parse_module(
    path: Path, package_dir: Path, package_name: str, known: set[str], root: Path
) -> Module:
    relative = path.relative_to(root).as_posix()
    module_name = _module_name(path, package_dir, package_name)
    is_package = path.name == "__init__.py"
    source = path.read_text(encoding="utf-8", errors="replace")
    loc = sum(1 for line in source.splitlines() if line.strip())
    module = Module(name=module_name, path=relative, loc=loc)
    try:
        tree = ast.parse(source, filename=relative)
    except SyntaxError as exc:
        module.parse_error = f"{exc.msg} at line {exc.lineno}"
        return module
    collector = _ImportCollector(module_name, is_package, known)
    edges: dict[str, ImportEdge] = {}

    def add(targets: Iterable[str], kind: str, line: int) -> None:
        weight = EDGE_WEIGHTS[kind]
        for target in targets:
            previous = edges.get(target)
            if previous is None or weight > previous.weight:
                edges[target] = ImportEdge(target=target, kind=kind, weight=weight, line=line)

    for node, kind in _classified_imports(tree):
        if isinstance(node, ast.Import):
            add(collector.import_names(node), kind, node.lineno)
        elif isinstance(node, ast.ImportFrom):
            add(collector.from_import(node), kind, node.lineno)
        else:
            dynamic = _dynamic_import_name(node)
            if dynamic is not None:
                add(collector.dynamic_name(dynamic), "dynamic", node.lineno)

    functions = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    module.functions = len(functions)
    module.classes = len(classes)
    exported = _literal_all(tree)
    if exported is None:
        exported = [
            node.name
            for node in [*functions, *classes]
            if not node.name.startswith("_")
        ]
        exported.extend(
            target.id
            for node in tree.body
            if isinstance(node, ast.Assign)
            for target in node.targets
            if isinstance(target, ast.Name) and target.id.isupper()
        )
    module.exports = sorted(set(exported))
    module.imports = sorted(edges.values(), key=lambda e: (e.target, e.line))
    return module


def scan_repository(root: str | Path) -> dict[str, Any]:
    """Scan a repository checkout and return modules, edges and diagnostics."""

    root_path = Path(root).resolve()
    if not root_path.is_dir():
        raise ValueError(f"not a directory: {root_path}")
    packages = _discover_packages(root_path)
    if not packages:
        raise ValueError(
            "no Python package found (expected src/<pkg>, <pkg>/__init__.py or a root module)"
        )

    # A two-pass scan is needed because import resolution depends on the full
    # set of known modules.
    pending: list[tuple[Path, Path, str, str]] = []
    names: set[str] = set()
    for source_root, package in packages:
        if package.is_file():
            module_paths = [package]
            package_name = package.stem
            package_dir = package
        else:
            module_paths = list(_iter_python_files(package))
            package_name = package.name
            package_dir = package
        if not module_paths:
            continue
        # Normalise source-root labels for diagnostics.
        label = source_root
        for path in module_paths:
            rel = path.relative_to(root_path).as_posix()
            pending.append((path, package_dir, package_name, label))
            # Derive the same module name used by the real scanner.  For single
            # files the path itself is used and ignore the package_dir logic.
            if package.is_file():
                names.add(package_name)
            else:
                rel_inside = path.relative_to(package_dir).with_suffix("")
                parts = [package_name, *rel_inside.parts]
                if parts[-1] == "__init__":
                    parts.pop()
                names.add(".".join(parts))

    modules: dict[str, Module] = {}
    diagnostics = ScanDiagnostics(
        files_scanned=len(pending),
        source_roots=sorted({item[3] or "root" for item in pending}),
        packages=sorted({item[2] for item in pending}),
    )
    for path, package_dir, package_name, _ in pending:
        module = _parse_module(path, package_dir, package_name, names, root_path)
        modules[module.name] = module
        if module.parse_error:
            diagnostics.parse_errors += 1

    edges: list[dict[str, Any]] = []
    incoming_targets: set[str] = set()
    for module in modules.values():
        for edge in module.imports:
            edges.append(
                {
                    "source": module.name,
                    "target": edge.target,
                    "kind": edge.kind,
                    "weight": edge.weight,
                }
            )
            incoming_targets.add(edge.target)
    diagnostics.internal_imports = len(edges)

    # External import candidates are inferred from the AST without creating
    # edges.  We expose a conservative count for diagnostics only.
    external_count = 0
    for module in modules.values():
        try:
            source = (root_path / module.path).read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source)
            top_names: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    top_names.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                    top_names.add(node.module.split(".")[0])
            external_count += len({name for name in top_names if name not in names})
        except (OSError, SyntaxError):
            pass
    diagnostics.external_imports = external_count

    ordered = sorted(modules, key=module_sort_key)
    return {
        "modules": {name: modules[name].to_dict() for name in ordered},
        "edges": sorted(edges, key=lambda e: (module_sort_key(e["source"]), module_sort_key(e["target"]))),
        "diagnostics": diagnostics.to_dict(),
    }
