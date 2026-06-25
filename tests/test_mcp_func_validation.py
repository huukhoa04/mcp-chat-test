"""Unit tests for the MCP tool code validation pipeline.

Tests cover:
- Valid code that should pass all checks
- Import blocking
- Mutation attribute blocking
- Dangerous name blocking
- Dunder attribute blocking
- RCE vectors: subscript on __builtins__, f-string calls,
  metaclass subclasses escape, chained attribute evasion
- Missing return detection
"""

from __future__ import annotations

import pytest

from src.services.mcp_func import CodeValidationError, validate_code


# ── Helpers ────────────────────────────────────────────────────────────────────

def ok(code: str) -> None:
    """Assert that code passes validation without raising."""
    validate_code(code)


def bad(code: str, fragment: str | None = None) -> None:
    """Assert that code raises CodeValidationError, optionally checking message."""
    with pytest.raises(CodeValidationError) as exc_info:
        validate_code(code)
    if fragment:
        assert fragment.lower() in str(exc_info.value).lower(), (
            f"Expected '{fragment}' in error: {exc_info.value}"
        )


# ── Valid code ─────────────────────────────────────────────────────────────────

class TestValidCode:
    def test_simple_return(self):
        ok("return 42")

    def test_db_query(self):
        ok("""
rows = db.scalars(select(Product).where(Product.stock == 0)).all()
return [{"name": p.name} for p in rows]
""")

    def test_list_comprehension(self):
        ok("""
items = [str(i) for i in range(10)]
return items
""")

    def test_conditional_return(self):
        ok("""
if args.get("category"):
    return args["category"]
return "all"
""")

    def test_safe_builtins_used(self):
        ok("""
total = sum(p.price for p in db.scalars(select(Product)).all())
return {"total": round(total, 2)}
""")

    def test_f_string_without_call(self):
        ok("""
name = args.get("name", "world")
return f"Hello {name}"
""")

    def test_nested_data_structure(self):
        ok("""
return {"status": "ok", "items": list(range(3))}
""")


# ── Import blocking ────────────────────────────────────────────────────────────

class TestImportBlocking:
    def test_import_os(self):
        bad("import os\nreturn os.getcwd()", "import")

    def test_import_from(self):
        bad("from os import path\nreturn path.sep", "import")

    def test_import_subprocess(self):
        bad("import subprocess\nreturn subprocess.check_output(['id'])", "import")

    def test_import_sys(self):
        bad("import sys\nreturn sys.version", "import")


# ── Forbidden names (RCE / sandbox escape) ────────────────────────────────────

class TestForbiddenNames:
    def test_exec(self):
        bad("exec('import os')\nreturn 1", "exec")

    def test_eval(self):
        bad("x = eval('1+1')\nreturn x", "eval")

    def test_compile(self):
        bad("c = compile('1', '', 'eval')\nreturn eval(c)", "compile")

    def test_open(self):
        bad("f = open('/etc/passwd')\nreturn f.read()", "open")

    def test_dunder_import(self):
        # __import__ is a Name node → caught as forbidden name
        bad("os = __import__('os')\nreturn os.getcwd()", "not allowed")

    def test_getattr(self):
        bad("f = getattr(__builtins__, 'exec')\nreturn f('x')", "getattr")

    def test_os_name(self):
        bad("return os.listdir('.')", "os")

    def test_sys_name(self):
        bad("return sys.modules", "sys")

    def test_subprocess_name(self):
        bad("return subprocess.run(['ls'])", "subprocess")

    def test_globals_name(self):
        bad("return globals()", "globals")


# ── Dunder attribute blocking ──────────────────────────────────────────────────

class TestDunderAttributes:
    def test_dunder_class(self):
        # AST may hit __class__ or a later dunder — any dunder block is correct
        bad("return ().__class__.__bases__[0].__subclasses__()", "not allowed")

    def test_dunder_globals(self):
        bad("return validate_code.__globals__", "__globals__")

    def test_dunder_builtins(self):
        # Chain hits __builtins__ dunder attr (or __class__ earlier)
        bad("return ().__class__.__init__.__builtins__", "not allowed")

    def test_dunder_dict(self):
        bad("return Product.__dict__", "__dict__")


# ── Mutation attribute blocking ────────────────────────────────────────────────

class TestMutationAttributes:
    def test_db_add(self):
        bad("db.add(Product())\nreturn []", "add")

    def test_db_commit(self):
        bad("db.commit()\nreturn []", "commit")

    def test_db_delete(self):
        bad("db.delete(Product())\nreturn []", "delete")

    def test_db_flush(self):
        bad("db.flush()\nreturn []", "flush")

    def test_db_execute(self):
        bad("db.execute('DROP TABLE products')\nreturn []", "execute")

    def test_db_merge(self):
        bad("db.merge(Product())\nreturn []", "merge")


# ── RCE vectors: subscript / metaclass / f-string ─────────────────────────────

class TestRCEVectors:
    def test_builtins_subscript(self):
        bad("__builtins__['exec']('import os')\nreturn 1", "__builtins__")

    def test_globals_subscript(self):
        bad("__globals__['__builtins__']['exec']('x')\nreturn 1", "__globals__")

    def test_fstring_with_exec(self):
        # f-string containing a call to a forbidden name
        bad('x = f"{exec(\'import os\')}"\nreturn x', "exec")

    def test_subclasses_escape(self):
        # Classic CPython sandbox escape — blocked at __class__ dunder or __subclasses__ call
        bad(
            "cls = ().__class__.__bases__[0].__subclasses__()\nreturn []",
            "not allowed",
        )

    def test_type_subclasses_call(self):
        # type(x).__subclasses__() called directly
        bad("return type(1).__subclasses__()", "__subclasses__")

    def test_mro_call(self):
        bad("return type(1).mro()", "mro")


# ── Missing return ─────────────────────────────────────────────────────────────

class TestMissingReturn:
    def test_no_return(self):
        bad("x = 1", "return")

    def test_return_without_value(self):
        # bare `return` (no value) should also fail
        bad("x = 1\nreturn", "return")

    def test_empty_code(self):
        bad("", "empty")

    def test_whitespace_only(self):
        bad("   \n  ", "empty")


# ── Syntax errors ──────────────────────────────────────────────────────────────

class TestSyntaxErrors:
    def test_syntax_error(self):
        bad("def (broken:\nreturn 1", "syntax")

    def test_unclosed_paren(self):
        bad("return (1 + 2", "syntax")
