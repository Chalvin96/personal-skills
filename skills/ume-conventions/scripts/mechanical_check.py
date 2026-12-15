#!/usr/bin/env python3
"""Run deterministic Ume convention checks on changed source files.

The checker uses Python's AST and tokenizer for Python files and offset-preserving
lexical scans for CSS, JavaScript, and TypeScript files. It never imports or
executes the target project.
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import re
import sys
import tokenize
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Iterator

from design_tokens import (
    check_design_tokens,
    describe_allowances,
    discover_tokens,
    is_generated_source,
)
from token_source import (
    collect_css_comments,
    collect_javascript_comments,
    mask_javascript,
)


K_SOURCE_SUFFIXES = {".css", ".js", ".jsx", ".py", ".pyi", ".ts", ".tsx"}
K_SKIP_DIRS = {
    ".git",
    ".mypy_cache",
    ".next",
    ".nuxt",
    ".pytest_cache",
    ".turbo",
    ".venv",
    "__pycache__",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "out",
    "storybook-static",
    "third_party",
    "vendor",
    "venv",
}
K_TRANSPORT_MODULES = {"aiohttp", "httpx", "requests", "urllib"}
K_HTTP_METHODS = {"delete", "get", "head", "patch", "post", "put", "request"}
K_NETWORK_CALLS = {
    *(f"requests.{method}" for method in K_HTTP_METHODS),
    *(f"httpx.{method}" for method in K_HTTP_METHODS),
    "httpx.Client",
    "httpx.AsyncClient",
    "urllib.request.urlopen",
    "aiohttp.ClientSession",
}
K_BLOCKING_CALLS = {
    *(f"requests.{method}" for method in K_HTTP_METHODS),
    *(f"httpx.{method}" for method in K_HTTP_METHODS),
    "urllib.request.urlopen",
    "subprocess.run",
    "time.sleep",
}
K_SECRET_NAME = re.compile(
    r"(?:API_KEY|SECRET|PASSWORD|PRIVATE_KEY|ACCESS_TOKEN|AUTH_TOKEN|CLIENT_SECRET)$",
    re.IGNORECASE,
)
K_JS_SECRET_ASSIGN = re.compile(
    r"\b[A-Za-z0-9_]*(?:API_KEY|SECRET|PASSWORD|PRIVATE_KEY|ACCESS_TOKEN|AUTH_TOKEN|CLIENT_SECRET)\b\s*[:=]\s*(['\"])(.*?)\1",
    re.IGNORECASE,
)
K_SECRET_VALUE = re.compile(
    r"(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)"
)
K_SNAKE_CASE = re.compile(r"^[a-z_][a-z0-9_]*$")
K_UNITTEST_LIFECYCLE = frozenset(
    {"setUp", "tearDown", "setUpClass", "tearDownClass", "setUpModule", "tearDownModule"}
)
K_CONSTANT_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")
K_PASCAL_CASE = re.compile(r"^[A-Z][A-Za-z0-9]*$")
K_PYTHON_CLASS_NAME = re.compile(r"^_?[A-Z][A-Za-z0-9]*$")
K_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
K_NOQA = re.compile(
    r"(?:#|//|/\*).*?(?:noqa|ume-ignore):\s*([A-Za-z0-9_-]+(?:\s*,\s*[A-Za-z0-9_-]+)*)",
    re.IGNORECASE,
)
K_TEST_SOURCE = re.compile(r"\.(?:test|spec|stories)\.[cm]?[jt]sx?$")
K_CLASS_ASSERTION = re.compile(r"\.(?:toHaveClass|className|classList)\b")
K_CLASS_ASSERTION_EXEMPT_DIRS = ("packages/ui/",)
K_SLEEP_CALLS = {"time.sleep", "asyncio.sleep"}
K_CLOCK_MEASURE_CALLS = {"time.perf_counter", "time.perf_counter_ns"}
K_SQL_PLAN = re.compile(
    r"^\s*EXPLAIN\s+(?:ANALYZE\b|VERBOSE\b|\(|SELECT\b|INSERT\b|UPDATE\b|DELETE\b|WITH\b)"
)
K_SQL_CAPTURE_EVENTS = {"before_cursor_execute", "after_cursor_execute"}
K_JS_SLEEP = re.compile(
    r"\.waitForTimeout\s*\(|new\s+Promise\s*\(\s*\(?\s*[A-Za-z_$][\w$]*\s*\)?\s*=>\s*setTimeout\s*\("
)
K_JS_ZERO_TIMEOUT = re.compile(r"setTimeout\s*\(\s*[A-Za-z_$][\w$]*\s*,\s*0\s*\)")
K_JS_CLOCK_MEASURE = re.compile(r"\bperformance\.now\s*\(")
K_DATABASE_ROOTS = {"db", "database", "session", "unit_of_work", "uow"}
K_TYPE_VAR_CONSTRUCTORS = {"TypeVar", "ParamSpec", "TypeVarTuple", "typing.TypeVar", "typing.ParamSpec", "typing.TypeVarTuple"}
K_BOOLEAN_BAD_PREFIX = re.compile(r"^_?(?:should|can|supports|needs)_[a-z0-9_]+$")
K_PYTHON_DEBUG_CALLS = {"breakpoint", "pdb.set_trace", "ipdb.set_trace"}
K_ABSENCE_EXCEPTION_NAMES = frozenset(
    {
        "AttributeError",
        "CancelledError",
        "Empty",
        "FileNotFoundError",
        "IndexError",
        "KeyError",
        "LookupError",
        "NoResultFound",
        "NotADirectoryError",
        "OSError",
        "ProcessLookupError",
        "StopAsyncIteration",
        "StopIteration",
        "SyntaxError",
        "TypeError",
        "UnicodeDecodeError",
        "ValidationError",
        "ValueError",
        "YAMLError",
    }
)
K_ABSENCE_EXCEPTION_SUFFIXES = (
    "DecodeError",
    "DoesNotExist",
    "LookupError",
    "Missing",
    "MissingError",
    "NotFound",
    "NotFoundError",
    "ParseError",
)
K_ABSENCE_EXCEPTION_PREFIXES = ("NoSuch",)
K_EMPTY_CONSTRUCTOR_CALLS = frozenset({"dict", "frozenset", "list", "set", "tuple"})
K_EXIT_CALLS = frozenset({"exit", "sys.exit"})
K_PY_ENCODING = re.compile(r"^#\s*.*coding[:=]\s*[-\w.]+")
K_PY_DIRECTIVE = re.compile(
    r"^#\s*(?:(?:ruff:\s*)?noqa:\s*[A-Za-z0-9_,-]+|ume-ignore:\s*[A-Za-z0-9_,-]+|type:\s*ignore\[[^\]]+\]|pyright:\s*\S+|pragma:\s*no\s+cover\b|fmt:\s*(?:off|on|skip)\b|isort:\s*\S+)",
    re.IGNORECASE,
)
K_PY_BARE_SUPPRESSION = re.compile(
    r"^#\s*(?:(?:ruff:\s*)?noqa(?:\s*$|\s+[^:])|ume-ignore(?:\s*$|\s+[^:])|type:\s*ignore(?:\s*$|\s+(?!\[)))",
    re.IGNORECASE,
)
K_JS_DIRECTIVE = re.compile(
    r"^(?:///\s*<reference\b|(?://|/\*)\s*(?:ume-ignore:\s*[A-Za-z0-9_,-]+|eslint-disable(?:-(?:next-)?line)?\s+[A-Za-z0-9@/_-]+|@ts-expect-error\s+\S+|@ts-nocheck\b|@vite-ignore\b|prettier-ignore\b|biome-ignore\s+\S+|(?:v8|c8|istanbul)\s+ignore\s+\S+))",
    re.IGNORECASE,
)
K_JS_BARE_SUPPRESSION = re.compile(
    r"^(?://|/\*)\s*(?:ume-ignore(?:\s*(?:\*/)?$|\s+[^:])|eslint-disable(?:-(?:next-)?line)?(?:\s*(?:\*/)?$|\s*--)|@ts-ignore\b|@ts-expect-error\s*(?:\*/)?$)",
    re.IGNORECASE,
)
K_CSS_DIRECTIVE = re.compile(
    r"^/\*\s*(?:ume-ignore:\s*[A-Za-z0-9_,-]+|stylelint-disable(?:-(?:next-)?line)?\s+[A-Za-z0-9/_-]+|prettier-ignore\b)",
    re.IGNORECASE,
)
K_CSS_BARE_SUPPRESSION = re.compile(
    r"^/\*\s*(?:ume-ignore(?:\s*\*/$|\s+[^:])|stylelint-disable(?:-(?:next-)?line)?\s*(?:--|\*/))",
    re.IGNORECASE,
)
K_MIGRATION_DESTRUCTIVE_CALLS = {
    "op.drop_table",
    "op.drop_column",
    "migrations.DeleteModel",
    "migrations.RemoveField",
    "DeleteModel",
    "RemoveField",
}
K_JS_MAP_CALL = re.compile(r"\.map\s*\(")
K_JS_HOOK_DECL = re.compile(
    r"\b(?:function\s+use[A-Z][\w$]*|(?:const|let|var)\s+use[A-Z][\w$]*\s*=)"
)
K_JS_NON_HOOK_DECL = re.compile(
    r"^\s*(?:export\s+(?:default\s+)?)?(?:(?:async\s+)?function|class|const|let|var|if|for|while|switch|try|return|type|interface)\b"
)
K_SUBPROCESS_CALLS = {
    "subprocess.run",
    "subprocess.Popen",
    "subprocess.call",
    "subprocess.check_call",
    "subprocess.check_output",
}
K_SHELL_CALLS = {
    "os.system",
    "os.popen",
    "subprocess.getoutput",
    "subprocess.getstatusoutput",
    "asyncio.create_subprocess_shell",
}
K_WEAK_HASH_CALLS = {"hashlib.md5", "hashlib.sha1", "md5", "sha1"}
K_WEAK_HASH_NAMES = {"md5", "sha1", "sha-1"}
K_RULE_CATALOG: dict[str, str] = {
    "UME-CMT001": "Code comments in Python, JS/TS, or CSS source (exempt: shebangs, encoding cookies, rule-coded tool directives).",
    "UME-SUP001": "Bare tool suppression (# noqa, # type: ignore, // eslint-disable, // @ts-ignore, bare ume-ignore) without an explicit rule code.",
    "UME-DBG001": "Debug statements (breakpoint(), pdb.set_trace(), debugger, console.log()) left in non-test source.",
    "UME-PY001": "Mutable Python default values ([], {}, set(), comprehensions, list()/dict()/set()).",
    "UME-PY002": "Cross-module import, export, or access of a single-leading-underscore Python name.",
    "UME-PY003": "Public Python module functions or class methods placed after private helpers.",
    "UME-PY004": "Python identifier shape: snake_case functions (unittest lifecycle exempt) and PascalCase classes (_PascalCase allowed for file-local classes).",
    "UME-PY005": "Blocking calls directly inside async def (nested sync helpers exempt).",
    "UME-PY006": "Direct module-level Python constants in production code and tests/integration must start with K_.",
    "UME-PY007": "Bare except: or silent except Exception: pass / ....",
    "UME-PY008": "Python boolean callable (-> bool) prefixed with should_, can_, supports_, or needs_ instead of is_/has_.",
    "UME-PY009": "Naive Python datetime.now() without tz= or deprecated datetime.utcnow(); use timezone-aware UTC.",
    "UME-PY010": "Handler for a failure exception whose only statement returns None, nothing, an empty value, or False, passes, or exits 0.",
    "UME-SA001": "Legacy SQLAlchemy .query() usage.",
    "UME-SA002": "Legacy SQLAlchemy Column or declarative_base() outside migrations.",
    "UME-SA003": "SQLAlchemy relationship() missing explicit lazy= outside migrations.",
    "UME-FAPI001": "Database mutation/transaction calls directly inside a FastAPI route function.",
    "UME-FAPI002": "`clients/<vendor>/` folder missing api.py, manager.py, or config.py.",
    "UME-FAPI003": "HTTP/SDK transport imports inside `clients/<vendor>/manager.py`.",
    "UME-FAPI004": "Local DB transaction calls inside `clients/<vendor>/manager.py`.",
    "UME-DJ001": "Direct Django settings-module imports (use django.conf.settings).",
    "UME-DJ002": "Django mark_safe, .raw(), .extra(), or interpolated .execute() SQL.",
    "UME-MIG001": "Destructive or locking migration operations (drop_table, drop_column, DeleteModel, RemoveField, alter_column nullable=False without server_default).",
    "UME-NET001": "Direct external HTTP calls or clients without an explicit timeout=.",
    "UME-SEC001": "Direct eval, exec, unsafe pickle/dill loading, or unsafe yaml.load.",
    "UME-SEC002": "Hard-coded literal credentials assigned to Python credential-like names.",
    "UME-SEC003": "Hard-coded literal credentials in JS/TS source.",
    "UME-SEC004": "Known secret token or private-key prefixes in source.",
    "UME-SEC005": "Shell injection sinks: subprocess run/Popen/call/check_call/check_output with truthy shell=, subprocess.getoutput/getstatusoutput, os.system/popen, asyncio.create_subprocess_shell.",
    "UME-SEC006": "Weak hash (hashlib.md5, hashlib.sha1, hashlib.new('md5'|'sha1')) without usedforsecurity=False.",
    "UME-TS001": "Explicit TypeScript any.",
    "UME-TS002": "TypeScript non-null assertions (!).",
    "UME-TS003": "JS/TS function names containing underscores.",
    "UME-TS004": "JS/TS class, interface, or type names not in PascalCase.",
    "UME-TS005": "Double type assertion (as unknown as).",
    "UME-REACT001": "Hook call passed directly as another function's argument.",
    "UME-REACT002": "createContext with a usable non-nullish default outside tests/stories.",
    "UME-REACT003": "dangerouslySetInnerHTML or eslint-disable of react-hooks/exhaustive-deps.",
    "UME-REACT004": "Array-index React key (key={index}/key={idx}/key={i}) inside .map().",
    "UME-REACT005": "Direct useContext(...) call outside a use* hook definition (tests/stories exempt).",
    "UME-DS001": "!-forced Tailwind utility inside a className.",
    "UME-DS002": "eslint-disable of no-restricted-syntax or no-restricted-imports.",
    "UME-DS003": "Cast (as any/never/unknown) inside a JSX className or style prop.",
    "UME-DS004": "toHaveClass, className, or classList assertion in a test/spec/story outside packages/ui/.",
    "UME-DS005": "Raw literal in a Tailwind arbitrary value/property or @apply.",
    "UME-DS006": "Arbitrary var(--token) class with an equivalent named utility, role mismatch, or undefined token.",
    "UME-DS007": "Raw colour or non-scale length in CSS outside token definitions.",
    "UME-DS008": "Palette variable or utility read outside the theme layer.",
    "UME-TEST001": "Non-zero real sleeps in tests.",
    "UME-TEST002": "Wall-clock measurements in tests.",
    "UME-TEST003": "EXPLAIN plans or SQLAlchemy cursor-capture listeners in Python tests.",
    "UME-TOOL001": "Unparseable Python syntax.",
}


@dataclass(frozen=True)
class Finding:
    rule: str
    path: str
    line: int
    message: str


class Checker:
    def __init__(self, root: Path, changed_lines: dict[str, set[int]] | None) -> None:
        self.root = root
        self.changed_lines = changed_lines
        self.findings: list[Finding] = []
        self._seen: set[Finding] = set()

    def emit(
        self,
        path: str,
        line: int,
        rule: str,
        message: str,
        lines: list[str],
        related_lines: Iterable[int] = (),
    ) -> None:
        candidates = [line, *related_lines]
        if _is_suppressed(lines, line, rule):
            return
        if self.changed_lines is not None:
            changed = self.changed_lines.get(path, set())
            changed_candidates = [candidate for candidate in candidates if candidate in changed]
            if not changed_candidates:
                return
            line = changed_candidates[0]
        if _is_suppressed(lines, line, rule):
            return
        finding = Finding(rule, path, line, message)
        if finding not in self._seen:
            self._seen.add(finding)
            self.findings.append(finding)


def main() -> int:
    args = _parse_args()
    if args.list_rules:
        print("| Rule | Enforced Check |")
        print("| --- | --- |")
        for rule_id, summary in K_RULE_CATALOG.items():
            print(f"| `{rule_id}` | {summary} |")
        return 0
    if args.list_allowances:
        print(describe_allowances())
        return 0
    root = Path(args.root).resolve()
    changed_lines: dict[str, set[int]] | None = None
    if args.diff_stdin:
        changed_lines = _parse_diff(sys.stdin.read())
        inputs = list(changed_lines)
    else:
        inputs = args.paths or ["."]

    source_paths = _collect_source_paths(root, inputs)
    checker = Checker(root, changed_lines)
    all_source_paths = _collect_source_paths(root, ["."])
    token_catalog = discover_tokens(all_source_paths)
    existing = {relative for relative, _ in all_source_paths}
    imported_modules = _collect_repo_python_imports(all_source_paths)
    django_evidence = (
        (root / "manage.py").exists()
        or _has_dependency_evidence(root, "django")
        or "django" in imported_modules
    )
    sqlalchemy_evidence = (
        _has_dependency_evidence(root, "sqlalchemy") or "sqlalchemy" in imported_modules
    )
    fastapi_evidence = (
        _has_dependency_evidence(root, "fastapi") or "fastapi" in imported_modules
    )
    react_dependency = _has_dependency_evidence(root, "react")

    for relative, file in source_paths:
        try:
            text = file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if is_generated_source(text):
            continue
        lines = text.splitlines()
        suffix = file.suffix.lower()
        _check_secret_prefixes(checker, relative, lines)
        if suffix in {".py", ".pyi"}:
            _check_python_comments(checker, relative, text, lines)
            _check_python(
                checker,
                relative,
                text,
                django_evidence,
                sqlalchemy_evidence,
                fastapi_evidence,
            )
        elif suffix == ".css":
            _check_css_comments(checker, relative, text, lines)
        else:
            _check_javascript(checker, relative, text, react_dependency)

        if suffix not in {".py", ".pyi"}:
            for finding in check_design_tokens(relative, text, token_catalog):
                checker.emit(
                    relative,
                    finding.line,
                    finding.rule,
                    finding.message,
                    lines,
                    finding.related_lines,
                )

    _check_client_layout(
        checker, [relative for relative, _ in source_paths], existing, fastapi_evidence
    )
    checker.findings.sort(key=lambda finding: (finding.path, finding.line, finding.rule))
    if args.format == "json":
        print(json.dumps([asdict(finding) for finding in checker.findings], indent=2))
    elif checker.findings:
        for finding in checker.findings:
            print(f"{finding.rule} {finding.path}:{finding.line} — {finding.message}")
    else:
        print("No mechanical findings.")
    return 1 if checker.findings else 0


def _is_single_private(name: str) -> bool:
    return name.startswith("_") and not name.startswith("__")


def _build_qualified_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _build_qualified_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return None


def _build_root_name(node: ast.AST) -> str | None:
    while isinstance(node, ast.Attribute):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def _is_database_receiver(node: ast.AST) -> bool:
    root = _build_root_name(node)
    if root in K_DATABASE_ROOTS:
        return True
    if isinstance(node, ast.Attribute) and node.attr in K_DATABASE_ROOTS:
        return True
    return False


def _collect_target_names(node: ast.AST) -> Iterable[str]:
    if isinstance(node, ast.Name):
        yield node.id
    elif isinstance(node, (ast.Tuple, ast.List)):
        for child in node.elts:
            yield from _collect_target_names(child)


def _has_keyword(call: ast.Call, name: str) -> bool:
    return any(keyword.arg == name for keyword in call.keywords)


def _is_safe_yaml_loader(call: ast.Call) -> bool:
    for keyword in call.keywords:
        if keyword.arg != "Loader":
            continue
        qualified = _build_qualified_name(keyword.value)
        return qualified in {"SafeLoader", "yaml.SafeLoader"}
    return False


def _is_suppressed(lines: list[str], line: int, rule: str) -> bool:
    for index in (line - 1, line - 2):
        if index < 0 or index >= len(lines):
            continue
        match = K_NOQA.search(lines[index])
        if not match:
            continue
        codes = match.group(1)
        if rule.lower() in {code.strip().lower() for code in codes.split(",")}:
            return True
    return False


def _walk_function_body(function: ast.AST) -> Iterable[ast.AST]:
    stack = list(getattr(function, "body", ()))
    while stack:
        current = stack.pop()
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        yield current
        stack.extend(ast.iter_child_nodes(current))


def _collect_python_imports(tree: ast.AST) -> tuple[set[str], set[str], set[str]]:
    imported_names: set[str] = set()
    legacy_names: set[str] = set()
    legacy_qualified: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                bound_name = alias.asname or alias.name.split(".")[0]
                imported_names.add(bound_name)
                if alias.name.startswith("sqlalchemy.") or alias.name == "sqlalchemy":
                    legacy_qualified.update(
                        {
                            f"{bound_name}.Column",
                            f"{bound_name}.orm.declarative_base",
                        }
                    )
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "*":
                    continue
                bound_name = alias.asname or alias.name
                imported_names.add(bound_name)
                if node.module == "sqlalchemy" and alias.name == "Column":
                    legacy_names.add(bound_name)
                if node.module == "sqlalchemy.orm" and alias.name == "declarative_base":
                    legacy_names.add(bound_name)

    return imported_names, legacy_names, legacy_qualified


def _is_route_decorator(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return False
    return node.func.attr in K_HTTP_METHODS - {"request"}


def _manifest_files(root: Path) -> Iterable[Path]:
    patterns = (
        "pyproject.toml",
        "requirements*.txt",
        "setup.cfg",
        "setup.py",
        "Pipfile",
        "package.json",
    )
    for pattern in patterns:
        yield from root.glob(pattern)
        for child in root.iterdir():
            if child.is_dir() and child.name not in K_SKIP_DIRS:
                yield from child.glob(pattern)


def _has_dependency_evidence(root: Path, package: str) -> bool:
    package = package.lower()
    for file in _manifest_files(root):
        try:
            text = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if file.name == "package.json":
            try:
                manifest = json.loads(text)
            except json.JSONDecodeError:
                continue
            dependency_sections = (
                "dependencies",
                "devDependencies",
                "peerDependencies",
                "optionalDependencies",
            )
            if any(package in manifest.get(section, {}) for section in dependency_sections):
                return True
            continue
        if re.search(rf"(?im)^\s*[\"']?{re.escape(package)}[\"']?\s*(?:[<>=!~\[]|$)", text):
            return True
        if re.search(rf"(?i)[\"']{re.escape(package)}[\"']", text):
            return True
    return False


def _is_migration_path(path: str) -> bool:
    parts = set(Path(path).parts)
    return bool(parts & {"alembic", "migrations"}) or Path(path).name.startswith("migration")


def _is_k_constant_scope(path: str) -> bool:
    if _is_migration_path(path):
        return False
    parts = Path(path).parts
    try:
        tests_index = parts.index("tests")
    except ValueError:
        tests_index = -1
    if tests_index >= 0:
        if tests_index + 1 < len(parts) and parts[tests_index + 1] == "integration":
            return True
        return False
    filename = Path(path).name
    if filename.startswith("test_") or filename.endswith("_test.py"):
        return False
    return True


def _check_secret_prefixes(checker: Checker, path: str, lines: list[str]) -> None:
    for number, line in enumerate(lines, 1):
        if K_SECRET_VALUE.search(line):
            checker.emit(
                path,
                number,
                "UME-SEC004",
                "known secret token or private key prefix appears in source",
                lines,
            )


def _check_python_comments(checker: Checker, path: str, text: str, lines: list[str]) -> None:
    try:
        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        for token in tokens:
            if token.type != tokenize.COMMENT:
                continue
            comment = token.string.strip()
            line_number = token.start[0]
            if line_number == 1 and comment.startswith("#!"):
                continue
            if line_number in {1, 2} and K_PY_ENCODING.match(comment):
                continue
            if K_PY_BARE_SUPPRESSION.match(comment):
                checker.emit(
                    path,
                    line_number,
                    "UME-SUP001",
                    "bare suppression disables checks without naming an explicit rule code",
                    lines,
                )
                continue
            if K_PY_DIRECTIVE.match(comment):
                continue
            checker.emit(
                path,
                line_number,
                "UME-CMT001",
                "code comments are prohibited; express intent in names, types, tests, or knowledge docs",
                lines,
            )
    except tokenize.TokenError:  # noqa: UME-PY010
        return


def _check_css_comments(checker: Checker, path: str, text: str, lines: list[str]) -> None:
    for offset, comment in collect_css_comments(text):
        line_number = text.count("\n", 0, offset) + 1
        stripped = comment.strip()
        if K_CSS_BARE_SUPPRESSION.match(stripped):
            checker.emit(
                path,
                line_number,
                "UME-SUP001",
                "bare suppression disables checks without naming an explicit rule code",
                lines,
            )
            continue
        if K_CSS_DIRECTIVE.match(stripped):
            continue
        checker.emit(
            path,
            line_number,
            "UME-CMT001",
            "code comments are prohibited; express intent in names, types, tests, or knowledge docs",
            lines,
        )


def _is_noop_handler_body(body: list[ast.stmt]) -> bool:
    if len(body) != 1:
        return False
    statement = body[0]
    if isinstance(statement, ast.Pass):
        return True
    if (
        isinstance(statement, ast.Expr)
        and isinstance(statement.value, ast.Constant)
        and statement.value.value is Ellipsis
    ):
        return True
    return False


def _is_broad_exception_type(handler_type: ast.expr | None) -> bool:
    if handler_type is None:
        return True
    if isinstance(handler_type, ast.Name):
        return handler_type.id in {"Exception", "BaseException"}
    if isinstance(handler_type, ast.Tuple):
        return any(
            isinstance(elt, ast.Name) and elt.id in {"Exception", "BaseException"}
            for elt in handler_type.elts
        )
    return False


def _check_swallowed_failures(checker: Checker, path: str, tree: ast.AST, lines: list[str]) -> None:
    for function in ast.walk(tree):
        if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for handler in _iter_own_except_handlers(function):
            if _is_failure_handler_type(handler.type) and _is_silent_failure_body(handler):
                checker.emit(
                    path,
                    handler.lineno,
                    "UME-PY010",
                    "handler turns a caught failure into a result that reads as success; "
                    "re-raise or return a value that carries the error",
                    lines,
                )


def _iter_own_except_handlers(function: ast.FunctionDef | ast.AsyncFunctionDef) -> Iterator[ast.ExceptHandler]:
    pending: list[ast.AST] = list(function.body)
    while pending:
        node = pending.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        if isinstance(node, ast.ExceptHandler) and node.type is not None:
            yield node
        pending.extend(ast.iter_child_nodes(node))


def _is_failure_handler_type(handler_type: ast.expr | None) -> bool:
    names = handler_type.elts if isinstance(handler_type, ast.Tuple) else [handler_type]
    return any(_is_failure_exception_name(_terminal_name(name)) for name in names)


def _terminal_name(node: ast.expr | None) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _is_failure_exception_name(name: str | None) -> bool:
    if name is None:
        return False
    return not (
        name in K_ABSENCE_EXCEPTION_NAMES
        or name.endswith(K_ABSENCE_EXCEPTION_SUFFIXES)
        or name.startswith(K_ABSENCE_EXCEPTION_PREFIXES)
    )


def _is_silent_failure_body(handler: ast.ExceptHandler) -> bool:
    if len(handler.body) != 1:
        return False
    statement = handler.body[0]
    if _is_noop_handler_body(handler.body):
        return not _is_broad_exception_type(handler.type)
    if isinstance(statement, ast.Return):
        return statement.value is None or _is_empty_value(statement.value)
    if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
        return _is_exit_zero_call(statement.value)
    if isinstance(statement, ast.Raise) and isinstance(statement.exc, ast.Call):
        return _terminal_name(statement.exc.func) == "SystemExit" and _has_zero_status(statement.exc)
    return False


def _is_empty_value(value: ast.expr) -> bool:
    if isinstance(value, ast.Constant):
        return value.value is None or value.value is False or value.value in ("", b"")
    if isinstance(value, (ast.List, ast.Tuple)):
        return not value.elts
    if isinstance(value, ast.Dict):
        return not value.keys
    if isinstance(value, ast.Call):
        return _call_name(value.func) in K_EMPTY_CONSTRUCTOR_CALLS and not value.args and not value.keywords
    return False


def _is_exit_zero_call(call: ast.Call) -> bool:
    return _call_name(call.func) in K_EXIT_CALLS and _has_zero_status(call)


def _has_zero_status(call: ast.Call) -> bool:
    if not call.args:
        return True
    status = call.args[0]
    return isinstance(status, ast.Constant) and (status.value == 0 or status.value is None) and status.value is not False


def _call_name(func: ast.expr) -> str | None:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return f"{func.value.id}.{func.attr}"
    return None


def _is_bool_annotation(annotation: ast.expr | None) -> bool:
    if annotation is None:
        return False
    if isinstance(annotation, ast.Name) and annotation.id == "bool":
        return True
    if isinstance(annotation, ast.Constant) and annotation.value == "bool":
        return True
    return False


def _is_migration_nullable_false_without_default(call: ast.Call) -> bool:
    if _build_qualified_name(call.func) != "op.alter_column":
        return False
    nullable_false = any(
        kw.arg == "nullable"
        and isinstance(kw.value, ast.Constant)
        and kw.value.value is False
        for kw in call.keywords
    )
    has_default = any(kw.arg == "server_default" for kw in call.keywords)
    return nullable_false and not has_default


def _check_python(
    checker: Checker,
    path: str,
    text: str,
    django_evidence: bool,
    sqlalchemy_evidence: bool,
    fastapi_evidence: bool,
) -> None:
    lines = text.splitlines()
    try:
        tree = ast.parse(text, filename=path)
    except SyntaxError as error:
        checker.emit(
            path,
            error.lineno or 1,
            "UME-TOOL001",
            f"Python file cannot be parsed: {error.msg}",
            lines,
        )
        return

    imported_names, legacy_names, legacy_qualified = _collect_python_imports(tree)
    django_imported = _has_python_module_import(tree, "django")
    test_path = _is_python_test_path(path)
    migration_path = _is_migration_path(path)
    if test_path:
        _check_python_test_patterns(checker, path, tree, lines)
    _check_swallowed_failures(checker, path, tree, lines)

    if django_evidence or django_imported:
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(
                    alias.name == "settings" or alias.name.endswith(".settings")
                    for alias in node.names
                ):
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-DJ001",
                        "import Django settings through `django.conf.settings`, not a settings module",
                        lines,
                    )
            elif isinstance(node, ast.ImportFrom):
                if node.module and (
                    node.module == "settings"
                    or node.module.endswith(".settings")
                    or (
                        node.module != "django.conf"
                        and any(alias.name == "settings" for alias in node.names)
                    )
                ):
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-DJ001",
                        "import Django settings through `django.conf.settings`, not a settings module",
                        lines,
                    )
                if node.module and (
                    node.module == "django.utils.safestring"
                    or node.module.startswith("django.utils.safestring.")
                ) and any(alias.name == "mark_safe" for alias in node.names):
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-DJ002",
                        "`mark_safe` bypasses HTML escaping; use `format_html` or a template",
                        lines,
                    )
            elif isinstance(node, ast.Call):
                qualified = _build_qualified_name(node.func)
                if qualified in {
                    "mark_safe",
                    "safestring.mark_safe",
                    "django.utils.safestring.mark_safe",
                }:
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-DJ002",
                        "`mark_safe` bypasses HTML escaping; use `format_html` or a template",
                        lines,
                    )
                elif isinstance(node.func, ast.Attribute) and node.func.attr in {"raw", "extra"}:
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-DJ002",
                        f"raw SQL helper `.{node.func.attr}()` needs an explicit parameterization check",
                        lines,
                    )
                elif isinstance(node.func, ast.Attribute) and node.func.attr == "execute":
                    if node.args and isinstance(node.args[0], (ast.JoinedStr, ast.BinOp)):
                        checker.emit(
                            path,
                            node.lineno,
                            "UME-DJ002",
                            "dynamically interpolated SQL passed to `.execute()`; pass bound parameters",
                            lines,
                        )

    mutable_nodes = (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defaults = list(node.args.defaults)
            defaults.extend(default for default in node.args.kw_defaults if default is not None)
            for default in defaults:
                if isinstance(default, mutable_nodes) or (
                    isinstance(default, ast.Call)
                    and _build_qualified_name(default.func) in {"list", "dict", "set"}
                ):
                    checker.emit(
                        path,
                        default.lineno,
                        "UME-PY001",
                        "mutable default argument; use a sentinel or a factory",
                        lines,
                    )
            if _is_bool_annotation(node.returns) and K_BOOLEAN_BAD_PREFIX.fullmatch(node.name):
                checker.emit(
                    path,
                    node.lineno,
                    "UME-PY008",
                    f"boolean callable `{node.name}` uses a non-canonical prefix; prefer `is_` or `has_`",
                    lines,
                )

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if any(_is_single_private(part) for part in alias.name.split(".")):
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-PY002",
                        "private module name is imported across a file boundary",
                        lines,
                    )
        elif isinstance(node, ast.ImportFrom):
            if node.module and any(_is_single_private(part) for part in node.module.split(".")):
                checker.emit(
                    path,
                    node.lineno,
                    "UME-PY002",
                    "private module name is imported across a file boundary",
                    lines,
                )
            for alias in node.names:
                if _is_single_private(alias.name):
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-PY002",
                        "private function or method is imported across a file boundary",
                        lines,
                    )
        elif isinstance(node, ast.Attribute) and _is_single_private(node.attr):
            if _build_root_name(node.value) in imported_names:
                checker.emit(
                    path,
                    node.lineno,
                    "UME-PY002",
                    "private attribute is accessed across a file boundary",
                    lines,
                )
        elif isinstance(node, ast.Call) and _build_qualified_name(node.func) == "getattr":
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                private_name = node.args[1].value
                if (
                    isinstance(private_name, str)
                    and _is_single_private(private_name)
                    and _build_root_name(node.args[0]) in imported_names
                ):
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-PY002",
                        "private attribute is accessed dynamically across a file boundary",
                        lines,
                    )
        elif isinstance(node, ast.ExceptHandler):
            if node.type is None or (
                _is_broad_exception_type(node.type) and _is_noop_handler_body(node.body)
            ):
                checker.emit(
                    path,
                    node.lineno,
                    "UME-PY007",
                    "bare or silent broad exception handler hides failures; catch a specific exception and handle or re-raise it",
                    lines,
                )

    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if not any(isinstance(target, ast.Name) and target.id == "__all__" for target in targets):
            continue
        values = node.value.elts if isinstance(node.value, (ast.List, ast.Tuple, ast.Set)) else []
        for value in values:
            if (
                isinstance(value, ast.Constant)
                and isinstance(value.value, str)
                and _is_single_private(value.value)
            ):
                checker.emit(
                    path,
                    value.lineno,
                    "UME-PY002",
                    "private name is exported through `__all__`; use a public name",
                    lines,
                )

    private_seen = False
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if _is_single_private(node.name):
            private_seen = True
        elif private_seen and not node.name.startswith("__"):
            checker.emit(
                path,
                node.lineno,
                "UME-PY003",
                "public module function appears after a private helper",
                lines,
                related_lines=[
                    prior.lineno
                    for prior in tree.body[: tree.body.index(node)]
                    if isinstance(prior, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and _is_single_private(prior.name)
                ],
            )

    for class_node in (node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)):
        private_seen = False
        for node in class_node.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if _is_single_private(node.name):
                private_seen = True
            elif private_seen and (node.name == "__init__" or not node.name.startswith("_")):
                checker.emit(
                    path,
                    node.lineno,
                    "UME-PY003",
                    f"public method `{node.name}` appears after a private helper",
                    lines,
                    related_lines=[
                        prior.lineno
                        for prior in class_node.body[: class_node.body.index(node)]
                        if isinstance(prior, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and _is_single_private(prior.name)
                    ],
                )

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                not node.name.startswith("__")
                and node.name not in K_UNITTEST_LIFECYCLE
                and not K_SNAKE_CASE.fullmatch(node.name)
            ):
                checker.emit(
                    path,
                    node.lineno,
                    "UME-PY004",
                    f"function name `{node.name}` is not snake_case",
                    lines,
                )
        elif isinstance(node, ast.ClassDef) and not K_PYTHON_CLASS_NAME.fullmatch(node.name):
            checker.emit(
                path,
                node.lineno,
                "UME-PY004",
                f"class name `{node.name}` is not PascalCase",
                lines,
            )

    if _is_k_constant_scope(path):
        for node in tree.body:
            if isinstance(node, ast.Assign):
                targets = node.targets
                assigned_value = node.value
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                targets = [node.target]
                assigned_value = node.value
            else:
                continue
            if (
                isinstance(assigned_value, ast.Call)
                and _build_qualified_name(assigned_value.func) in K_TYPE_VAR_CONSTRUCTORS
            ):
                continue
            invalid_names = [
                name
                for target in targets
                for name in _collect_target_names(target)
                if K_CONSTANT_NAME.fullmatch(name) and not name.startswith("K_")
            ]
            if invalid_names:
                checker.emit(
                    path,
                    node.lineno,
                    "UME-PY006",
                    f"module-level constant(s) {', '.join(invalid_names)} must start with `K_`",
                    lines,
                )

    unsafe_calls = {
        "eval",
        "exec",
        "pickle.load",
        "pickle.loads",
        "dill.load",
        "dill.loads",
        "yaml.unsafe_load",
    }
    import_aliases = _collect_python_import_aliases(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        raw_qualified = _build_qualified_name(node.func)
        qualified = _resolve_qualified_name(raw_qualified, import_aliases)
        if qualified in unsafe_calls or (qualified == "yaml.load" and not _is_safe_yaml_loader(node)):
            checker.emit(
                path,
                node.lineno,
                "UME-SEC001",
                f"unsafe evaluation or deserialization call `{qualified}`",
                lines,
            )
        if qualified in K_SHELL_CALLS or (
            qualified in K_SUBPROCESS_CALLS
            and any(
                kw.arg == "shell"
                and isinstance(kw.value, ast.Constant)
                and bool(kw.value.value)
                for kw in node.keywords
            )
        ):
            checker.emit(
                path,
                node.lineno,
                "UME-SEC005",
                f"shell execution sink `{qualified}` enables command injection; pass an argv list without `shell=True`",
                lines,
            )
        if _is_weak_hash_call(qualified, node) and not any(
            kw.arg == "usedforsecurity"
            and not (isinstance(kw.value, ast.Constant) and kw.value.value is True)
            for kw in node.keywords
        ):
            checker.emit(
                path,
                node.lineno,
                "UME-SEC006",
                f"weak hash `{qualified}` without `usedforsecurity=False`; use SHA-256 or mark non-security checksum",
                lines,
            )
        if qualified in {"datetime.utcnow", "datetime.datetime.utcnow"} or (
            qualified in {"datetime.now", "datetime.datetime.now"}
            and _is_naive_datetime_now(node)
        ):
            checker.emit(
                path,
                node.lineno,
                "UME-PY009",
                f"naive timestamp `{qualified}()`; pass `timezone.utc` for timezone-aware UTC instants",
                lines,
            )
        if not test_path and qualified in K_PYTHON_DEBUG_CALLS:
            checker.emit(
                path,
                node.lineno,
                "UME-DBG001",
                f"debug statement `{qualified}()` left in source",
                lines,
            )
        if qualified in K_NETWORK_CALLS and not _has_keyword(node, "timeout"):
            checker.emit(
                path,
                node.lineno,
                "UME-NET001",
                "direct external call has no explicit timeout",
                lines,
            )
        if migration_path and (
            qualified in K_MIGRATION_DESTRUCTIVE_CALLS
            or _is_migration_nullable_false_without_default(node)
        ):
            checker.emit(
                path,
                node.lineno,
                "UME-MIG001",
                f"destructive or locking migration operation `{qualified}`; verify expand-migrate-contract and rollback",
                lines,
            )

    for function in (node for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef)):
        for node in _walk_function_body(function):
            if (
                isinstance(node, ast.Call)
                and _resolve_qualified_name(_build_qualified_name(node.func), import_aliases)
                in K_BLOCKING_CALLS
            ):
                checker.emit(
                    path,
                    node.lineno,
                    "UME-PY005",
                    "blocking call is made inside an async function",
                    lines,
                )

    if sqlalchemy_evidence:
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                qualified = _build_qualified_name(node.func)
                if isinstance(node.func, ast.Attribute) and node.func.attr == "query":
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-SA001",
                        "legacy SQLAlchemy `.query()` usage; use `select()`",
                        lines,
                    )
                elif not migration_path and (
                    qualified in legacy_names or qualified in legacy_qualified
                ):
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-SA002",
                        "legacy SQLAlchemy constructor; use the typed SQLAlchemy 2.x API",
                        lines,
                    )
                elif (
                    not migration_path
                    and qualified in {"relationship", "orm.relationship", "sqlalchemy.orm.relationship"}
                    and not _has_keyword(node, "lazy")
                ):
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-SA003",
                        "SQLAlchemy `relationship()` omits explicit `lazy=`; set `lazy='raise'` and load per query",
                        lines,
                    )

    client = _parse_client_parts(path)
    if fastapi_evidence and client and client[1] == "manager.py":
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                transport_imported = any(
                    alias.name.split(".", 1)[0] in K_TRANSPORT_MODULES for alias in node.names
                )
            elif isinstance(node, ast.ImportFrom):
                transport_imported = bool(
                    node.module and node.module.split(".", 1)[0] in K_TRANSPORT_MODULES
                )
            else:
                continue
            if transport_imported:
                checker.emit(
                    path,
                    node.lineno,
                    "UME-FAPI003",
                    "client manager imports transport code; keep HTTP/SDK setup in `api.py`",
                    lines,
                )

        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in {"commit", "flush", "rollback"} and _is_database_receiver(
                    node.func.value
                ):
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-FAPI004",
                        "client manager owns a local transaction operation; delegate the write to a service",
                        lines,
                    )

    mutation_methods = {"add", "delete", "merge", "bulk_save_objects"}
    transaction_methods = {"commit", "flush", "rollback"}
    for function in (
        node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ):
        if not fastapi_evidence or not any(
            _is_route_decorator(decorator) for decorator in function.decorator_list
        ):
            continue
        for node in _walk_function_body(function):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if (
                    node.func.attr in (transaction_methods | mutation_methods)
                    and _is_database_receiver(node.func.value)
                ):
                    checker.emit(
                        path,
                        node.lineno,
                        "UME-FAPI001",
                        "route function performs a database mutation; delegate the write to a service",
                        lines,
                    )

    for node in ast.walk(tree):
        targets: list[str] = []
        if isinstance(node, ast.Assign):
            for target in node.targets:
                targets.extend(_collect_target_names(target))
            value = node.value
        elif isinstance(node, ast.AnnAssign):
            targets.extend(_collect_target_names(node.target))
            value = node.value
        else:
            continue
        if not isinstance(value, ast.Constant) or not isinstance(value.value, str) or not value.value:
            continue
        if any(K_SECRET_NAME.search(target) for target in targets):
            checker.emit(
                path,
                node.lineno,
                "UME-SEC002",
                "credential-like value is hard-coded in source",
                lines,
            )


def _is_python_test_path(path: str) -> bool:
    parts = Path(path).parts
    name = parts[-1] if parts else ""
    return (
        name.startswith("test_")
        or name.endswith("_test.py")
        or name == "conftest.py"
        or "tests" in parts
    )


def _is_zero_constant(node: ast.Call) -> bool:
    return bool(node.args) and isinstance(node.args[0], ast.Constant) and node.args[0].value == 0


def _check_python_test_patterns(
    checker: Checker, path: str, tree: ast.AST, lines: list[str]
) -> None:
    import_aliases = _collect_python_import_aliases(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            qualified = _resolve_qualified_name(_build_qualified_name(node.func), import_aliases)
            if qualified in K_SLEEP_CALLS and not _is_zero_constant(node):
                checker.emit(
                    path,
                    node.lineno,
                    "UME-TEST001",
                    "a real sleep makes the test slow and timing-dependent; wait for an "
                    "observable condition or control the clock",
                    lines,
                )
            elif qualified in K_CLOCK_MEASURE_CALLS:
                checker.emit(
                    path,
                    node.lineno,
                    "UME-TEST002",
                    "a wall-clock measurement in a test asserts the host's speed, not the "
                    "behaviour; keep performance budgets out of the default suite",
                    lines,
                )
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if K_SQL_PLAN.match(node.value) or node.value in K_SQL_CAPTURE_EVENTS:
                checker.emit(
                    path,
                    node.lineno,
                    "UME-TEST003",
                    "a query plan or captured SQL pins the implementation; assert the "
                    "returned or persisted result",
                    lines,
                )


def _is_class_assertion_scope(path: str) -> bool:
    if not K_TEST_SOURCE.search(path):
        return False
    normalised = Path(path).as_posix()
    return not normalised.startswith(K_CLASS_ASSERTION_EXEMPT_DIRS)


def _check_javascript(checker: Checker, path: str, text: str, react_dependency: bool) -> None:
    original_lines = text.splitlines()
    comment_free_lines = mask_javascript(text, mask_strings=False).splitlines()
    code_lines = mask_javascript(text, mask_strings=True).splitlines()
    is_cli_script = bool(original_lines and original_lines[0].startswith("#!"))

    react_file_evidence = bool(
        re.search(
            r"(?:from\s+|import\s+|require\(\s*)['\"]react(?:/[^'\"]*)?['\"]",
            "\n".join(comment_free_lines),
        )
    )
    react_evidence = react_dependency or react_file_evidence
    class_assertion_scope = _is_class_assertion_scope(path)
    test_source = bool(K_TEST_SOURCE.search(path))

    for offset, comment in collect_javascript_comments(text):
        line_number = text.count("\n", 0, offset) + 1
        stripped = comment.strip()
        if re.search(
            r"eslint-disable[\w-]*\s+(?:[^\n]*,\s*)?(?:no-restricted-syntax|no-restricted-imports)\b",
            stripped,
        ):
            checker.emit(
                path,
                line_number,
                "UME-DS002",
                "project policy rule is switched off at the call site it would have caught",
                original_lines,
            )
            continue
        if react_evidence and re.search(
            r"eslint-disable[\w-]*\s+[^\n]*react-hooks/exhaustive-deps\b", stripped
        ):
            checker.emit(
                path,
                line_number,
                "UME-REACT003",
                "silencing `react-hooks/exhaustive-deps` hides stale-closure bugs; fix the effect dependencies",
                original_lines,
            )
            continue
        if K_JS_BARE_SUPPRESSION.match(stripped):
            checker.emit(
                path,
                line_number,
                "UME-SUP001",
                "bare suppression disables checks without naming an explicit rule code",
                original_lines,
            )
            continue
        if K_JS_DIRECTIVE.match(stripped):
            continue
        checker.emit(
            path,
            line_number,
            "UME-CMT001",
            "code comments are prohibited; express intent in names, types, tests, or knowledge docs",
            original_lines,
        )

    map_lines = _find_js_map_lines(code_lines) if react_evidence else set()
    hook_lines = _find_js_hook_lines(code_lines) if react_evidence else set()

    for number, (line, code) in enumerate(zip(comment_free_lines, code_lines), 1):
        if re.search(r"(?::\s*any\b|\bas\s+any\b|<\s*any\s*>|\bArray\s*<\s*any\s*>)", code):
            checker.emit(
                path,
                number,
                "UME-TS001",
                "explicit `any` hides the type boundary",
                original_lines,
            )

        if re.search(r"(?<![=!])[A-Za-z_$][\w$]*!\s*(?=[.;,)\]:\[(])", code):
            checker.emit(
                path,
                number,
                "UME-TS002",
                "non-null assertion hides an unchecked nullability boundary",
                original_lines,
            )

        if re.search(r"\bas\s+unknown\s+as\b", code):
            checker.emit(
                path,
                number,
                "UME-TS005",
                "double assertion `as unknown as` bypasses the type system; narrow or validate the value",
                original_lines,
            )

        if react_evidence and re.search(
            r"\b[A-Za-z_$][\w$]*\(\s*(?:await\s+)?use[A-Z][\w$]*\(", code
        ):
            checker.emit(
                path,
                number,
                "UME-REACT001",
                "hook call is passed directly as another function's argument",
                original_lines,
            )

        if (
            react_evidence
            and not test_source
            and re.search(
                r"\bcreateContext\s*(?:<.*?>)?\s*\((?!\s*(?:null|undefined)\b|\s*\)|\s*$)",
                code,
            )
        ):
            checker.emit(
                path,
                number,
                "UME-REACT002",
                "context has a usable default, so a missing provider fails silently",
                original_lines,
            )

        if react_evidence and re.search(r"\bdangerouslySetInnerHTML\b", code):
            checker.emit(
                path,
                number,
                "UME-REACT003",
                "`dangerouslySetInnerHTML` bypasses React XSS escaping; render structured JSX or sanitize at the boundary",
                original_lines,
            )

        if react_evidence and number in map_lines and re.search(r"(?<![\w-])key\s*=\s*\{\s*(?:index|idx|i)\s*\}", code):
            checker.emit(
                path,
                number,
                "UME-REACT004",
                "array-index React key breaks reconciliation on reorder/insert/delete; use a stable unique ID",
                original_lines,
            )

        if (
            react_evidence
            and not test_source
            and number not in hook_lines
            and re.search(r"\buseContext\s*\(", code)
        ):
            checker.emit(
                path,
                number,
                "UME-REACT005",
                "raw `useContext(...)` outside an encapsulating `use*` hook; consume context through its reading hook",
                original_lines,
            )

        if not test_source and not is_cli_script and re.search(r"\b(?:debugger\b|console\.log\s*\()", code):
            checker.emit(
                path,
                number,
                "UME-DBG001",
                "debug statement (`debugger` or `console.log`) left in source",
                original_lines,
            )

        secret = K_JS_SECRET_ASSIGN.search(line)
        if secret and len(secret.group(2)) >= 6:
            checker.emit(
                path,
                number,
                "UME-SEC003",
                "credential-like value is hard-coded in browser-delivered source",
                original_lines,
            )

        if test_source and K_JS_SLEEP.search(code) and not K_JS_ZERO_TIMEOUT.search(code):
            checker.emit(
                path,
                number,
                "UME-TEST001",
                "a real sleep makes the test slow and timing-dependent; wait for an "
                "observable condition or use fake timers",
                original_lines,
            )
        if test_source and K_JS_CLOCK_MEASURE.search(code):
            checker.emit(
                path,
                number,
                "UME-TEST002",
                "a wall-clock measurement in a test asserts the host's speed, not the "
                "behaviour; keep performance budgets out of the default suite",
                original_lines,
            )
        if class_assertion_scope and K_CLASS_ASSERTION.search(code):
            checker.emit(
                path,
                number,
                "UME-DS004",
                "class assertion pins the recipe, not the contract; assert the "
                "ARIA state, role, or accessible name, and delete the "
                "assertion when nothing perceives the difference",
                original_lines,
            )

        function = re.search(
            r"\b(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)",
            code,
        )
        if function and "_" in function.group(1):
            checker.emit(
                path,
                number,
                "UME-TS003",
                f"function name `{function.group(1)}` is not camelCase",
                original_lines,
            )

        arrow = re.search(
            r"\b(?:export\s+)?(?:const|let)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?(?:<[^>]+>\s*)?(?:\([^)]*\)(?:\s*:\s*[^=]+)?|[A-Za-z_$][\w$]*)\s*=>",
            code,
        )
        if arrow and "_" in arrow.group(1):
            checker.emit(
                path,
                number,
                "UME-TS003",
                f"function name `{arrow.group(1)}` is not camelCase",
                original_lines,
            )

        important = re.search(
            r"""(?:className|class)\s*=\s*(?:\{\s*)?["'`][^"'`]*(?<![\w!])!(?:bg|text|border|rounded|shadow|p|m|w|h|min-|max-|flex|grid|gap|inset|top|right|bottom|left|z|opacity|font|leading|tracking)[\w./\[\]-]*""",
            line,
        )
        if important:
            checker.emit(
                path,
                number,
                "UME-DS001",
                "`!` forces a utility past the component's own recipe",
                original_lines,
            )

        closed_cast = re.search(
            r"\b(?:className|style)\s*=\s*\{.*?\bas\s+(?:any|never|unknown)\b",
            code,
        )
        if closed_cast:
            checker.emit(
                path,
                number,
                "UME-DS003",
                "cast reaches a `className`/`style` past a closed component surface",
                original_lines,
            )

        if not re.match(r"^\s*import\s+type\b", code):
            declaration = re.search(
                r"\b(?:export\s+)?(?:class|interface|type)\s+([A-Za-z_$][\w$]*)", code
            )
            if declaration and not K_PASCAL_CASE.fullmatch(declaration.group(1)):
                checker.emit(
                    path,
                    number,
                    "UME-TS004",
                    f"type or class name `{declaration.group(1)}` is not PascalCase",
                    original_lines,
                )


def _parse_client_parts(path: str) -> tuple[str, str] | None:
    parts = Path(path).parts
    for index, part in enumerate(parts[:-2]):
        if part == "clients":
            return Path(*parts[: index + 2]).as_posix(), parts[index + 2]
    return None


def _check_client_layout(
    checker: Checker,
    paths: list[str],
    existing: set[str],
    fastapi_evidence: bool,
) -> None:
    if not fastapi_evidence:
        return
    checked: set[str] = set()
    for path in paths:
        client = _parse_client_parts(path)
        if client is None:
            continue
        directory, filename = client
        if filename not in {"api.py", "manager.py", "config.py"} or directory in checked:
            continue
        checked.add(directory)
        for required in ("api.py", "manager.py", "config.py"):
            if f"{directory}/{required}" not in existing:
                anchor = 1
                if checker.changed_lines is not None:
                    anchor = min(checker.changed_lines.get(path, {1}))
                checker.emit(
                    path,
                    anchor,
                    "UME-FAPI002",
                    f"vendor client folder is missing `{required}`",
                    [""]
                    if not (checker.root / path).exists()
                    else (checker.root / path).read_text(encoding="utf-8").splitlines(),
                )


def _parse_diff(diff: str) -> dict[str, set[int]]:
    changed: dict[str, set[int]] = defaultdict(set)
    path: str | None = None
    new_line: int | None = None
    for raw in diff.splitlines():
        if raw.startswith("+++ b/"):
            path = raw[6:]
            new_line = None
            continue
        if raw.startswith("+++ /dev/null"):
            path = None
            new_line = None
            continue
        hunk = K_HUNK.match(raw)
        if hunk:
            new_line = int(hunk.group(1))
            continue
        if path is None or new_line is None or raw.startswith("\\"):
            continue
        if raw.startswith("+"):
            changed[path].add(new_line)
            new_line += 1
        elif raw.startswith("-"):
            continue
        else:
            new_line += 1
    return dict(changed)


def _get_relative_path(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root).as_posix()


def _is_skipped_path(parts: tuple[str, ...]) -> bool:
    for index, part in enumerate(parts):
        if part == "vendor" and index > 0 and parts[index - 1] == "clients":
            continue
        if part in K_SKIP_DIRS:
            return True
    return False


def _collect_source_paths(root: Path, inputs: list[str]) -> list[tuple[str, Path]]:
    paths: list[tuple[str, Path]] = []
    seen: set[str] = set()
    for value in inputs:
        candidate = (
            (root / value).resolve() if not Path(value).is_absolute() else Path(value).resolve()
        )
        if not candidate.exists():
            continue
        candidates = candidate.rglob("*") if candidate.is_dir() else [candidate]
        for file in candidates:
            if not file.is_file() or file.suffix.lower() not in K_SOURCE_SUFFIXES:
                continue
            if _is_skipped_path(file.relative_to(root).parts):
                continue
            relative = _get_relative_path(root, file)
            if relative not in seen:
                seen.add(relative)
                paths.append((relative, file))
    return paths


def _has_python_module_import(tree: ast.AST, module: str) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(
            alias.name == module or alias.name.startswith(f"{module}.") for alias in node.names
        ):
            return True
        if isinstance(node, ast.ImportFrom) and node.module and (
            node.module == module or node.module.startswith(f"{module}.")
        ):
            return True
    return False


def _collect_repo_python_imports(source_paths: list[tuple[str, Path]]) -> set[str]:
    modules: set[str] = set()
    targets = {"django", "sqlalchemy", "fastapi"}
    for relative, file in source_paths:
        if file.suffix.lower() not in {".py", ".pyi"}:
            continue
        if modules == targets:
            break
        try:
            tree = ast.parse(file.read_text(encoding="utf-8"), filename=relative)
        except (OSError, UnicodeDecodeError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".", 1)[0]
                    if top in targets:
                        modules.add(top)
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".", 1)[0]
                if top in targets:
                    modules.add(top)
    return modules


def _collect_python_import_aliases(tree: ast.AST) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                bound = alias.asname or alias.name.split(".", 1)[0]
                aliases[bound] = alias.name if alias.asname else bound
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for alias in node.names:
                if alias.name == "*":
                    continue
                bound = alias.asname or alias.name
                aliases[bound] = f"{node.module}.{alias.name}"
    return aliases


def _resolve_qualified_name(qualified: str, aliases: dict[str, str]) -> str:
    if not qualified:
        return ""
    head, sep, tail = qualified.partition(".")
    target = aliases.get(head)
    if not target:
        return qualified
    return f"{target}.{tail}" if sep else target


def _is_weak_hash_call(qualified: str, node: ast.Call) -> bool:
    if qualified in K_WEAK_HASH_CALLS:
        return True
    if qualified != "hashlib.new":
        return False
    name_arg: ast.expr | None = node.args[0] if node.args else None
    if name_arg is None:
        for kw in node.keywords:
            if kw.arg == "name":
                name_arg = kw.value
                break
    return (
        isinstance(name_arg, ast.Constant)
        and isinstance(name_arg.value, str)
        and name_arg.value.lower() in K_WEAK_HASH_NAMES
    )


def _is_naive_datetime_now(node: ast.Call) -> bool:
    if node.args:
        first = node.args[0]
        return isinstance(first, ast.Constant) and first.value is None
    for kw in node.keywords:
        if kw.arg == "tz":
            return isinstance(kw.value, ast.Constant) and kw.value.value is None
    return True


def _find_js_map_lines(code_lines: list[str]) -> set[int]:
    map_lines: set[int] = set()
    paren_depth = 0
    map_depths: list[int] = []
    for number, code in enumerate(code_lines, 1):
        in_map = bool(map_depths)
        open_positions = {match.end() - 1 for match in K_JS_MAP_CALL.finditer(code)}
        for pos, ch in enumerate(code):
            if ch == "(":
                paren_depth += 1
                if pos in open_positions:
                    map_depths.append(paren_depth)
                    in_map = True
            elif ch == ")":
                if map_depths and map_depths[-1] == paren_depth:
                    map_depths.pop()
                paren_depth = max(0, paren_depth - 1)
        if in_map:
            map_lines.add(number)
    return map_lines


def _find_js_hook_lines(code_lines: list[str]) -> set[int]:
    hook_lines: set[int] = set()
    brace_depth = 0
    hook_depths: list[int] = []
    pending_base_depth: int | None = None
    for number, code in enumerate(code_lines, 1):
        stripped = code.strip()
        is_hook_decl = bool(K_JS_HOOK_DECL.search(code))
        if pending_base_depth is not None and not is_hook_decl and K_JS_NON_HOOK_DECL.search(code):
            pending_base_depth = None
        base_depth = brace_depth
        if is_hook_decl:
            pending_base_depth = base_depth
        in_hook = bool(hook_depths) or pending_base_depth is not None
        for ch in code:
            if ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth = max(0, brace_depth - 1)
                while hook_depths and hook_depths[-1] > brace_depth:
                    hook_depths.pop()
        if pending_base_depth is not None:
            if brace_depth > pending_base_depth:
                hook_depths.append(pending_base_depth + 1)
                pending_base_depth = None
            elif brace_depth == pending_base_depth and (
                stripped.endswith(";") or stripped.endswith("}")
            ):
                pending_base_depth = None
        if in_hook or bool(hook_depths):
            hook_lines.add(number)
    return hook_lines


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="source files or directories to inspect")
    parser.add_argument(
        "--root", default=".", help="repository root; defaults to the current directory"
    )
    parser.add_argument(
        "--diff-stdin",
        action="store_true",
        help="read a unified diff from stdin and inspect changed lines only",
    )
    parser.add_argument("--format", choices={"text", "json"}, default="text")
    parser.add_argument(
        "--list-rules",
        action="store_true",
        help="print the authoritative rule catalog as a Markdown table and exit",
    )
    parser.add_argument(
        "--list-allowances",
        action="store_true",
        help="print design-token scales and allowances from design_tokens.py and exit",
    )
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
