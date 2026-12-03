"""tests/support/tree: the source tree read at collection — modules, imports, providers, config — for the structure tests.

Everything here is computed once, on import, so the structure tests parametrize over it: the event loop does no file
I/O. `FORBIDDEN` and `FRAMEWORKS` are the rules the tree is held to; the rest is what the tree says."""

import ast
import importlib
from collections import Counter
from pathlib import Path
from typing import Final

PACKAGE: Final = Path(__file__).resolve().parents[2] / "src" / "etrack"
LIMIT: Final = 120
LIFECYCLE: Final = ("__aenter__", "__aexit__", "health")
### the modules of a provider's package that hold no provider: what it hands out, corrects, speaks or runs on.
COMPANIONS: Final = frozenset({"auth", "bank", "base", "handle", "models", "ports", "vendor", "wires"})
FORBIDDEN: Final[dict[str, frozenset[str]]] = {
    "models": frozenset({"ports", "providers", "processors", "logic", "infra", "api"}),
    "ports": frozenset({"providers", "processors", "logic", "api"}),
    "providers/drivers": frozenset({"providers", "processors", "logic", "api"}),
    "providers/adapters": frozenset({"providers", "processors", "logic", "api"}),
    "processors": frozenset({"providers", "logic", "api"}),
    "api": frozenset({"providers", "processors", "logic"}),
    "logic": frozenset({"providers"}),
    "infra": frozenset({"ports", "providers", "processors", "logic", "models", "api"}),
    "ops": frozenset({"ports", "providers", "processors", "logic", "models", "api"}),
}
FRAMEWORKS: Final[dict[str, frozenset[str]]] = {
    "langchain_core": frozenset(
        {"providers/adapters/source/langgraph/adapter.py", "providers/adapters/source/langgraph/vendor.py"}
    ),
    "langgraph": frozenset(
        {
            "providers/adapters/source/langgraph/adapter.py",
            "providers/adapters/source/langgraph/vendor.py",
            "providers/adapters/topology/langgraph/adapter.py",
        }
    ),
    "opentelemetry": frozenset({"providers/drivers/sink/otlp/driver.py", "providers/drivers/sink/otlp/vendor.py"}),
    "rustworkx": frozenset({"processors/layout/processor.py", "processors/layout/vendor.py"}),
    "eserde": frozenset({"providers/drivers/sink/otlp/driver.py", "api/viewer.py"}),
    "litestar": frozenset({"api/viewer.py"}),
    "granian": frozenset({"providers/adapters/server/granian.py"}),
}


def modules(folder: str) -> list[Path]:
    """Every module under a folder of the package, sorted."""
    return sorted(path for path in (PACKAGE / folder).rglob("*.py") if "__pycache__" not in path.parts)


def dotted(path: Path) -> str:
    """The importable name of a module of the package."""
    return "etrack." + path.relative_to(PACKAGE).with_suffix("").as_posix().replace("/", ".")


def names(path: Path) -> set[str]:
    """Every module a file imports, read with `ast`."""
    nodes = list(ast.walk(ast.parse(path.read_text("utf-8"))))
    named = {node.module for node in nodes if isinstance(node, ast.ImportFrom) and node.module}
    return named | {alias.name for node in nodes if isinstance(node, ast.Import) for alias in node.names}


def layers(path: Path) -> set[str]:
    """The layers of the package a file imports — a provider's own companions (`models`, `vendor`…) not among them."""
    own = dotted(path).split(".")

    def companion(name: str) -> bool:
        parts = name.split(".")
        return parts[-1] in COMPANIONS and parts[:4] == own[:4] and own[1] == "providers"

    return {name.split(".")[1] for name in names(path) if name.startswith("etrack.") and not companion(name)}


def providers() -> list[tuple[str, type]]:
    """Every driver and adapter class, with the folder it lives in."""
    layout = (("providers/drivers", "Driver"), ("providers/adapters", "Adapter"))
    found = [
        (folder, surname, importlib.import_module(dotted(path)))
        for folder, surname in layout
        for path in modules(folder)
    ]
    return [
        (folder, cls)
        for folder, surname, module in found
        for name, cls in vars(module).items()
        if isinstance(cls, type) and name.endswith(surname) and cls.__module__ == module.__name__
    ]


CASES: Final = [(folder, path) for folder in FORBIDDEN for path in modules(folder)]
EVERY: Final = modules(".")
PROVIDERS: Final = providers()
PORTS: Final = frozenset(path.stem for path in modules("ports/providers")) - {"base"}
HOLDERS: Final = [
    path
    for folder in ("providers/drivers", "providers/adapters")
    for path in modules(folder)
    if path.stem not in COMPANIONS
]


def lineage(cls: type) -> tuple[str, str]:
    """The capability and the brand of a provider: `<capability>/<brand>/adapter.py`, or `<capability>/<brand>.py`."""
    *_, capability, brand, entity = cls.__module__.split(".")
    return (capability, brand) if entity in {"adapter", "driver"} else (brand, entity)


BRANDS: Final = Counter(lineage(cls)[1] for _, cls in PROVIDERS)
MODULES: Final = [
    (path.relative_to(PACKAGE).with_suffix("").as_posix(), ast.get_docstring(ast.parse(path.read_text("utf-8"))))
    for path in sorted(PACKAGE.rglob("*.py"))
    if "__pycache__" not in path.parts
]
