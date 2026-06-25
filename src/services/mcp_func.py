"""Validation + compilation pipeline for user-submitted MCP tool code.

Pipeline stages
---------------
1. ``validate_code`` — static AST analysis that rejects anything that could
   mutate the database, escape the sandbox, or touch the host. This is what the
   task calls "exclude mutation / repo logic".
2. ``build_handler`` — wraps the validated body in a structured template that
   injects the DB *model context* (read-only session + model classes) and
   returns a callable suitable for ``ToolRegistry``.

The submitted ``code`` is the *body* of a function. It receives:
    ``args``   - dict of the tool parameters
    ``db``     - a read-only SQLAlchemy Session
    ``select`` - sqlalchemy.select
    plus every model in ``models.MODEL_CONTEXT`` (e.g. ``Product``)
and must ``return`` a JSON-serialisable value.
"""

from __future__ import annotations

import ast
from typing import Any, Callable, Dict

from sqlalchemy import select as _sa_select

from src.db import models
from src.db.sqlite import readonly_session

# --------------------------------------------------------------------------- #
# Static analysis rules
# --------------------------------------------------------------------------- #

# Attribute / method names that would mutate state. Blocking them at the AST
# level is what keeps dynamic tools read-only ("exclude mutation repo logic").
FORBIDDEN_ATTRS = {
    "add", "add_all", "delete", "commit", "flush", "merge", "save",
    "bulk_save_objects", "bulk_insert_mappings", "bulk_update_mappings",
    "execute", "connection", "begin", "close", "expunge",
}

# Builtins / names that allow sandbox escape or host access.
FORBIDDEN_NAMES = {
    "exec", "eval", "compile", "__import__", "open", "input",
    "globals", "locals", "vars", "getattr", "setattr", "delattr",
    "memoryview", "breakpoint", "exit", "quit", "help",
    # os / sys / subprocess references are banned even as names
    "os", "sys", "subprocess", "importlib", "builtins",
    "socket", "shutil", "pathlib", "ctypes", "threading",
}

# Top-level names that are always dangerous regardless of attribute chain.
# e.g. ``__builtins__["exec"]`` — caught via ast.Subscript on Name("__builtins__").
_FORBIDDEN_SUBSCRIPT_ROOTS = {"__builtins__", "__globals__", "__locals__"}

# A minimal, safe builtin set handed to the executed code.
SAFE_BUILTINS = {
    "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float",
    "int", "len", "list", "map", "max", "min", "range", "reversed", "round",
    "set", "sorted", "str", "sum", "tuple", "zip", "print",
}


class CodeValidationError(ValueError):
    """Raised when submitted tool code fails the validation pipeline."""


def _safe_builtins() -> Dict[str, Any]:
    import builtins

    return {n: getattr(builtins, n) for n in SAFE_BUILTINS if hasattr(builtins, n)}


def validate_code(code: str) -> ast.AST:
    """Static-analyse ``code`` (a function body). Returns the parsed tree on
    success, raises ``CodeValidationError`` otherwise."""
    if not code or not code.strip():
        raise CodeValidationError("Tool code is empty.")

    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise CodeValidationError(f"Syntax error: {exc.msg} (line {exc.lineno})") from exc

    has_return = False
    for node in ast.walk(tree):
        # No imports — dynamic tools must rely only on the injected context,
        # which also blocks pulling in repo mutation helpers.
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            raise CodeValidationError("import statements are not allowed.")

        # Block dunder attribute access (e.g. ``x.__globals__``, ``x.__class__``).
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise CodeValidationError(f"Access to '{node.attr}' is not allowed.")

        # Block mutating attribute access regardless of how it is reached.
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            raise CodeValidationError(
                f"Use of '{node.attr}' is not allowed (read-only tools only)."
            )

        # Block dangerous bare names / builtins.
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            raise CodeValidationError(f"Use of '{node.id}' is not allowed.")

        # Block subscript access on __builtins__ / __globals__ etc.
        # e.g. __builtins__["exec"] or ({}|__builtins__)["exec"]
        if isinstance(node, ast.Subscript):
            root = node.value
            if isinstance(root, ast.Name) and root.id in _FORBIDDEN_SUBSCRIPT_ROOTS:
                raise CodeValidationError(
                    f"Subscript access on '{root.id}' is not allowed."
                )

        # Block f-string expressions that embed arbitrary calls.
        # We allow f-strings but forbid calls inside them to prevent
        # obfuscated eval-like patterns such as f"{exec('...')}".
        if isinstance(node, ast.JoinedStr):
            for child in ast.walk(node):
                if isinstance(child, ast.Call):
                    func = child.func
                    fname = (
                        func.id if isinstance(func, ast.Name)
                        else func.attr if isinstance(func, ast.Attribute)
                        else None
                    )
                    if fname and fname in FORBIDDEN_NAMES:
                        raise CodeValidationError(
                            f"Call to '{fname}' inside an f-string is not allowed."
                        )

        # Block type(...).__subclasses__() and similar metaclass escapes.
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in {"__subclasses__", "mro", "__mro_entries__"}
        ):
            raise CodeValidationError(
                f"Call to '{node.func.attr}' is not allowed."
            )

        if isinstance(node, ast.Return) and node.value is not None:
            has_return = True

    if not has_return:
        raise CodeValidationError("Tool code must 'return' a value.")

    return tree


# --------------------------------------------------------------------------- #
# Compilation / handler construction
# --------------------------------------------------------------------------- #

_TEMPLATE = """\
def __mcp_tool__(args, __ctx):
    db = __ctx["db"]
    select = __ctx["select"]
{model_lines}
{body}
"""


def _compile_body(name: str, code: str) -> Callable[..., Any]:
    # Re-indent the user body by 4 spaces so it sits inside the wrapper fn.
    body = "\n".join("    " + line for line in code.splitlines()) or "    return None"
    model_lines = "\n".join(
        f'    {alias} = __ctx["models"]["{alias}"]' for alias in models.MODEL_CONTEXT
    )
    source = _TEMPLATE.format(model_lines=model_lines, body=body)

    sandbox_globals: Dict[str, Any] = {"__builtins__": _safe_builtins()}
    try:
        compiled = compile(source, filename=f"<mcp_tool:{name}>", mode="exec")
        exec(compiled, sandbox_globals)  # sandboxed namespace
    except Exception as exc:  # pragma: no cover - defensive
        raise CodeValidationError(f"Failed to compile tool: {exc}") from exc
    return sandbox_globals["__mcp_tool__"]


def build_handler(name: str, code: str) -> Callable[[Dict[str, Any]], Any]:
    """Validate + compile ``code`` into a registry handler."""
    validate_code(code)
    fn = _compile_body(name, code)

    def handler(args: Dict[str, Any]) -> Any:
        with readonly_session() as db:
            ctx = {
                "db": db,
                "select": _sa_select,
                "models": models.MODEL_CONTEXT,
            }
            return fn(args or {}, ctx)

    return handler
