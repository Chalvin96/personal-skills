import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


K_CHECKER = (
    Path(__file__).parents[1]
    / "skills"
    / "ume-conventions"
    / "scripts"
    / "mechanical_check.py"
)


class MechanicalCheckSuppressionTest(unittest.TestCase):
    def run_checker(
        self,
        source: str,
        filename: str = "unsafe.py",
        extra_files: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
            for relative, content in (extra_files or {}).items():
                extra = root / relative
                extra.parent.mkdir(parents=True, exist_ok=True)
                extra.write_text(content, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(K_CHECKER), "--root", str(root), filename],
                capture_output=True,
                check=False,
                text=True,
            )

    def test_original_design_rule_given_existing_syntax_expect_original_id(self):
        cases = {
            "UME-DS001": '<Button className="!bg-surface" />;',
            "UME-DS002": "// eslint-disable-next-line no-restricted-syntax",
            "UME-DS003": '<Button className={"other" as never} />;',
            "UME-DS004": 'expect(button).toHaveClass("bg-surface");',
        }
        for rule, source in cases.items():
            with self.subTest(rule=rule):
                result = self.run_checker(source, filename="frontend/src/Feature.test.tsx")
                self.assertIn(rule, result.stdout)

    def test_original_design_rule_given_matching_suppression_expect_no_finding(self):
        cases = {
            "UME-DS001": '<Button className="!bg-surface" />;',
            "UME-DS002": "// eslint-disable-next-line no-restricted-syntax",
            "UME-DS003": '<Button className={"other" as never} />;',
            "UME-DS004": 'expect(button).toHaveClass("bg-surface");',
        }
        for rule, source in cases.items():
            with self.subTest(rule=rule):
                result = self.run_checker(
                    f"// ume-ignore: {rule}\n{source}",
                    filename="frontend/src/Feature.test.tsx",
                )
                self.assertNotIn(rule, result.stdout)

    def test_bare_noqa_does_not_suppress_ume_rule(self):
        result = self.run_checker("result = eval(payload)  # noqa\n")

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-SEC001", result.stdout)

    def test_matching_noqa_rule_suppresses_finding(self):
        result = self.run_checker("result = eval(payload)  # noqa: UME-SEC001\n")

        self.assertEqual(0, result.returncode)
        self.assertEqual("No mechanical findings.\n", result.stdout)

    def test_unrelated_noqa_rule_does_not_suppress_finding(self):
        result = self.run_checker("result = eval(payload)  # noqa: UME-PY001\n")

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-SEC001", result.stdout)

    def test_matching_ume_ignore_suppresses_finding(self):
        result = self.run_checker(
            "# ume-ignore: UME-SEC001\n"
            "result = eval(payload)\n"
        )

        self.assertEqual(0, result.returncode)
        self.assertEqual("No mechanical findings.\n", result.stdout)

    def test_bare_ume_ignore_does_not_suppress_finding(self):
        result = self.run_checker(
            "# ume-ignore\n"
            "result = eval(payload)\n"
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-SEC001", result.stdout)

    def test_unrelated_ume_ignore_rule_does_not_suppress_finding(self):
        result = self.run_checker(
            "# ume-ignore: UME-PY001\n"
            "result = eval(payload)\n"
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-SEC001", result.stdout)

    def test_local_dynamic_private_access_is_not_cross_module_access(self):
        result = self.run_checker('value = getattr(self, "_value")\n')

        self.assertEqual(0, result.returncode)
        self.assertEqual("No mechanical findings.\n", result.stdout)

    def test_imported_dynamic_private_access_is_reported(self):
        result = self.run_checker(
            "import package\n"
            'value = getattr(package, "_value")\n'
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-PY002", result.stdout)


    def test_class_assertion_in_feature_test_is_reported(self):
        result = self.run_checker(
            "expect(button).toHaveClass('bg-primary');\n",
            filename="frontend/src/Button.test.tsx",
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-DS004", result.stdout)

    def test_class_name_read_in_story_is_reported(self):
        result = self.run_checker(
            "const tone = chip.className;\n",
            filename="frontend/src/Chip.stories.tsx",
        )

        self.assertIn("UME-DS004", result.stdout)

    def test_class_assertion_in_design_system_package_is_exempt(self):
        result = self.run_checker(
            "expect(button).toHaveClass('bg-primary');\n",
            filename="packages/ui/src/button.test.tsx",
        )

        self.assertNotIn("UME-DS004", result.stdout)

    def test_class_assertion_in_production_source_is_not_reported(self):
        result = self.run_checker(
            "const names = element.classList;\n",
            filename="frontend/src/measure.ts",
        )

        self.assertNotIn("UME-DS004", result.stdout)


class FrameworkEvidenceTest(unittest.TestCase):
    def run_checker(
        self,
        source: str,
        filename: str = "module.py",
        extra_files: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
            for relative, content in (extra_files or {}).items():
                extra = root / relative
                extra.parent.mkdir(parents=True, exist_ok=True)
                extra.write_text(content, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(K_CHECKER), "--root", str(root), filename],
                capture_output=True,
                check=False,
                text=True,
            )

    def test_plain_python_query_method_is_not_sqlalchemy_finding(self):
        result = self.run_checker("records = builder.query()\n")

        self.assertEqual(0, result.returncode)

    def test_sqlalchemy_import_enables_query_check(self):
        result = self.run_checker(
            "from sqlalchemy import select\n"
            "records = builder.query()\n"
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-SA001", result.stdout)

    def test_sqlalchemy_dependency_enables_query_check(self):
        result = self.run_checker(
            "records = builder.query()\n",
            extra_files={"requirements.txt": "SQLAlchemy>=2\n"},
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-SA001", result.stdout)

    def test_plain_route_decorator_is_not_fastapi_finding(self):
        result = self.run_checker(
            '@app.get("/")\n'
            "def read(db):\n"
            "    db.commit()\n"
        )

        self.assertEqual(0, result.returncode)

    def test_fastapi_import_enables_route_check(self):
        result = self.run_checker(
            "from fastapi import FastAPI\n"
            "app = FastAPI()\n"
            '@app.get("/")\n'
            "def read(db):\n"
            "    db.commit()\n"
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-FAPI001", result.stdout)

    def test_fastapi_dependency_enables_route_check(self):
        result = self.run_checker(
            '@app.get("/")\n'
            "def read(db):\n"
            "    db.commit()\n",
            extra_files={"requirements.txt": "fastapi>=0.1\n"},
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-FAPI001", result.stdout)

    def test_plain_typescript_hook_expression_is_not_react_finding(self):
        result = self.run_checker("const value = compose(useValue());\n", "module.ts")

        self.assertEqual(0, result.returncode)

    def test_react_import_enables_hook_check(self):
        result = self.run_checker(
            'import { useValue } from "react";\n'
            "const value = compose(useValue());\n",
            "module.ts",
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-REACT001", result.stdout)

    def test_react_dependency_enables_hook_check(self):
        result = self.run_checker(
            "const value = compose(useValue());\n",
            "module.ts",
            extra_files={"package.json": '{"dependencies":{"react":"^19.0.0"}}\n'},
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-REACT001", result.stdout)

    def test_context_with_usable_default_is_react_finding(self):
        result = self.run_checker(
            'import { createContext } from "react";\n'
            "export const modeContext = createContext({ allowRetry: true });\n",
            "mode.ts",
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-REACT002", result.stdout)

    def test_context_with_null_default_is_allowed(self):
        result = self.run_checker(
            'import { createContext } from "react";\n'
            "export const lookupContext = createContext<Lookup<Value> | null>(null);\n"
            "export const otherContext = createContext<Other | undefined>(undefined);\n"
            "export const splitContext = createContext<Split | null>(\n"
            "  null,\n"
            ");\n",
            "lookup.ts",
        )

        self.assertEqual(0, result.returncode, result.stdout)

    def test_context_call_inside_string_is_not_react_finding(self):
        result = self.run_checker(
            'import { createContext } from "react";\n'
            "const example = \"createContext({ allowRetry: true })\";\n",
            "docs.ts",
        )

        self.assertEqual(0, result.returncode, result.stdout)

    def test_context_default_in_test_or_story_is_allowed(self):
        for filename in ("mode.test.tsx", "mode.stories.tsx"):
            result = self.run_checker(
                'import { createContext } from "react";\n'
                "const fakeContext = createContext({ allowRetry: true });\n",
                filename,
            )

            self.assertEqual(0, result.returncode, result.stdout)

    def test_client_checks_are_limited_to_client_modules(self):
        result = self.run_checker(
            "import requests\n"
            "requests.get(\"/health\", timeout=1)\n",
            "manager.py",
        )

        self.assertEqual(0, result.returncode)

    def test_client_manager_transport_check_has_client_path_evidence(self):
        result = self.run_checker(
            "import requests\n",
            "clients/acme/manager.py",
            extra_files={
                "app.py": "from fastapi import FastAPI\n",
                "clients/acme/api.py": "",
                "clients/acme/config.py": "",
            },
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-FAPI003", result.stdout)

    def test_client_manager_transport_check_requires_fastapi_evidence(self):
        result = self.run_checker(
            "import requests\n",
            "clients/acme/manager.py",
            extra_files={
                "clients/acme/api.py": "",
                "clients/acme/config.py": "",
            },
        )

        self.assertEqual(0, result.returncode)

    def test_client_layout_requires_fastapi_evidence(self):
        result = self.run_checker("", "clients/acme/api.py")

        self.assertEqual(0, result.returncode)

    def test_client_layout_is_checked_with_fastapi_evidence(self):
        result = self.run_checker(
            "",
            "clients/acme/api.py",
            extra_files={"app.py": "from fastapi import FastAPI\n"},
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-FAPI002", result.stdout)


class ConstantScopeTest(unittest.TestCase):
    def run_checker(self, filename: str) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("EXPECTED = 1\n", encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(K_CHECKER), "--root", str(root), filename],
                capture_output=True,
                check=False,
                text=True,
            )

    def test_test_module_at_repository_root_is_exempt(self):
        result = self.run_checker("test_demo.py")

        self.assertEqual(0, result.returncode)

    def test_nested_test_module_outside_tests_is_exempt(self):
        result = self.run_checker("package/test_demo.py")

        self.assertEqual(0, result.returncode)

    def test_unit_test_module_under_tests_is_exempt(self):
        result = self.run_checker("tests/unit/fixtures.py")

        self.assertEqual(0, result.returncode)

    def test_production_module_still_requires_k_prefix(self):
        result = self.run_checker("package/config.py")

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-PY006", result.stdout)

    def test_integration_test_still_requires_k_prefix(self):
        result = self.run_checker("tests/integration/test_demo.py")

        self.assertEqual(1, result.returncode)
        self.assertIn("UME-PY006", result.stdout)


class TestPatternRuleTest(unittest.TestCase):
    """Test patterns that measure the machine or the implementation."""

    def run_checker(self, source: str, filename: str) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(K_CHECKER), "--root", str(root), filename],
                capture_output=True,
                check=False,
                text=True,
            )

    def assert_rule(self, rule: str, source: str, filename: str) -> None:
        result = self.run_checker(source, filename=filename)
        self.assertEqual(1, result.returncode, result.stdout)
        self.assertIn(rule, result.stdout)

    def assert_silent(self, rule: str, source: str, filename: str) -> None:
        result = self.run_checker(source, filename=filename)
        self.assertNotIn(rule, result.stdout)

    def test_real_sleep_given_python_test_expect_test001(self):
        self.assert_rule("UME-TEST001", "import time\n\ntime.sleep(0.5)\n", "tests/test_poll.py")

    def test_real_sleep_given_zero_yield_or_production_expect_silent(self):
        self.assert_silent("UME-TEST001", "import asyncio\n\nasyncio.sleep(0)\n", "tests/test_poll.py")
        self.assert_silent("UME-TEST001", "import time\n\ntime.sleep(1)\n", "app/worker.py")

    def test_real_sleep_given_playwright_or_promise_timeout_expect_test001(self):
        for source in (
            "await page.waitForTimeout(500);\n",
            "await new Promise((resolve) => setTimeout(resolve, 5000));\n",
        ):
            with self.subTest(source=source):
                self.assert_rule("UME-TEST001", source, "frontend/e2e/flow.spec.ts")

    def test_real_sleep_given_fake_timers_expect_silent(self):
        self.assert_silent("UME-TEST001", "vi.advanceTimersByTime(5000);\n", "frontend/src/poll.test.ts")
        self.assert_silent(
            "UME-TEST001", "await new Promise((r) => setTimeout(r, 0));\n", "frontend/src/flush.test.ts"
        )

    def test_clock_measure_given_test_expect_test002(self):
        self.assert_rule(
            "UME-TEST002", "import time\n\nstart = time.perf_counter()\n", "tests/test_budget.py"
        )
        self.assert_rule("UME-TEST002", "const start = performance.now();\n", "src/budget.test.ts")

    def test_clock_measure_given_production_or_monotonic_deadline_expect_silent(self):
        self.assert_silent("UME-TEST002", "import time\n\nstart = time.perf_counter()\n", "app/metrics.py")
        self.assert_silent(
            "UME-TEST002", "import time\n\ndeadline = time.monotonic() + 5\n", "tests/test_wait.py"
        )

    def test_sql_plan_given_test_expect_test003(self):
        for source in (
            'rows = conn.execute(text("EXPLAIN SELECT 1"))\n',
            'event.listen(engine, "before_cursor_execute", count)\n',
        ):
            with self.subTest(source=source):
                self.assert_rule("UME-TEST003", source, "tests/integration/test_plan.py")

    def test_sql_plan_given_prose_or_production_expect_silent(self):
        self.assert_silent("UME-TEST003", 'note = "explains the result"\n', "tests/test_doc.py")
        self.assert_silent("UME-TEST003", 'message = "Explain this."\n', "tests/test_chat.py")
        self.assert_silent("UME-TEST003", 'task = "EXPLAIN what went wrong"\n', "tests/test_chat.py")
        self.assert_silent("UME-TEST003", 'sql = "EXPLAIN SELECT 1"\n', "app/diagnostics.py")

    def test_test_rule_given_matching_suppression_expect_no_finding(self):
        self.assert_silent(
            "UME-TEST001",
            "import time\n\ntime.sleep(1)  # ume-ignore: UME-TEST001\n",
            "tests/test_poll.py",
        )


class ComprehensiveRuleCoverageTests(unittest.TestCase):
    def run_checker(
        self,
        source: str,
        filename: str = "app/module.py",
        *,
        extras: dict[str, str] | None = None,
    ) -> list[dict]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {filename: source, **(extras or {})}
            for relative, content in files.items():
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(K_CHECKER), "--root", str(root), "--format", "json", filename],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertIn(result.returncode, {0, 1}, result.stderr)
            return json.loads(result.stdout)

    def rules(
        self,
        source: str,
        filename: str = "app/module.py",
        *,
        extras: dict[str, str] | None = None,
    ) -> list[str]:
        return [item["rule"] for item in self.run_checker(source, filename, extras=extras)]

    def test_comments_prohibited_and_directives_allowed(self):
        self.assertIn("UME-CMT001", self.rules("x = 1  # explain\n"))
        self.assertIn("UME-CMT001", self.rules("// comment\nconst x = 1;\n", "src/a.ts"))
        self.assertIn("UME-CMT001", self.rules("/* block */\n.a { display: block; }\n", "src/a.css"))
        self.assertNotIn("UME-CMT001", self.rules("#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\nx = 1\n"))
        self.assertNotIn("UME-CMT001", self.rules('s = "# not a comment"\n'))
        self.assertNotIn("UME-CMT001", self.rules('const url = "https://example.com";\n', "src/a.ts"))
        self.assertNotIn("UME-CMT001", self.rules("const pattern = /\\/\\//;\n", "src/a.ts"))
        self.assertIn("UME-TS001", self.rules("const pattern = /\\/\\//; const x: any = 1;\n", "src/a.ts"))
        self.assertIn("UME-CMT001", self.rules("const ratio = a / b; // comment\n", "src/a.ts"))
        self.assertNotIn("UME-CMT001", self.rules("x = 1  # type: ignore[assignment]\n"))
        self.assertNotIn("UME-CMT001", self.rules("// @ts-expect-error narrow fixture\nconst x = 1;\n", "src/a.ts"))

    def test_bare_suppressions_flagged_and_coded_allowed(self):
        self.assertIn("UME-SUP001", self.rules("x = 1  # noqa\n"))
        self.assertIn("UME-SUP001", self.rules("x = 1  # type: ignore\n"))
        self.assertIn("UME-SUP001", self.rules("// eslint-disable\nconst x = 1;\n", "src/a.ts"))
        self.assertIn("UME-SUP001", self.rules("// @ts-ignore\nconst x = 1;\n", "src/a.ts"))
        self.assertNotIn("UME-SUP001", self.rules("x = 1  # noqa: E501\n"))
        self.assertNotIn("UME-SUP001", self.rules("x = 1  # type: ignore[arg-type]\n"))
        self.assertNotIn("UME-SUP001", self.rules("// eslint-disable-next-line no-unused-vars\nconst x = 1;\n", "src/a.ts"))

    def test_debug_statements_trigger_and_near_miss(self):
        self.assertIn("UME-DBG001", self.rules("def f():\n    breakpoint()\n"))
        self.assertIn("UME-DBG001", self.rules("console.log('hi');\n", "src/app.ts"))
        self.assertIn("UME-DBG001", self.rules("debugger;\n", "src/app.ts"))
        self.assertNotIn("UME-DBG001", self.rules("def test_f():\n    breakpoint()\n", "tests/test_f.py"))
        self.assertNotIn("UME-DBG001", self.rules("#!/usr/bin/env node\nconsole.log('cli');\n", "bin/run.js"))

    def test_python_core_rules_trigger_and_near_miss(self):
        self.assertIn("UME-PY001", self.rules("def f(items=[]):\n    return items\n"))
        self.assertNotIn("UME-PY001", self.rules("def f(items=None):\n    return items or []\n"))

        self.assertIn("UME-PY002", self.rules("from pkg._private import pub\n"))
        self.assertIn("UME-PY003", self.rules("def _helper():\n    return 1\n\ndef public():\n    return _helper()\n"))
        self.assertNotIn("UME-PY003", self.rules("def public():\n    return _helper()\n\ndef _helper():\n    return 1\n"))

        self.assertIn("UME-PY004", self.rules("def badName():\n    return 1\n"))
        self.assertIn("UME-PY004", self.rules("class bad_class:\n    pass\n"))
        self.assertNotIn("UME-PY004", self.rules("class _FileLocalHelper:\n    pass\n"))
        self.assertNotIn("UME-PY004", self.rules("class MyTest:\n    def setUp(self):\n        pass\n", "tests/test_x.py"))

        self.assertIn("UME-PY005", self.rules("import time\n\nasync def run():\n    time.sleep(1)\n"))
        self.assertNotIn(
            "UME-PY005",
            self.rules(
                "import asyncio, time\n\nasync def run():\n    def _work():\n        time.sleep(1)\n    await asyncio.to_thread(_work)\n"
            ),
        )

        self.assertNotIn("UME-PY006", self.rules('from typing import TypeVar\n\nT = TypeVar("T")\n'))

        self.assertIn("UME-PY007", self.rules("try:\n    work()\nexcept:\n    log()\n"))
        self.assertIn("UME-PY007", self.rules("try:\n    work()\nexcept Exception:\n    pass\n"))
        self.assertNotIn("UME-PY007", self.rules("try:\n    work()\nexcept ValueError:\n    pass\n"))

        swallow = "def run():\n    try:\n        return call()\n    except {kind}:\n        {body}\n"
        for kind, body in [
            ("ProviderError", "return None"),
            ("K_FAILURES", "return"),
            ("(KeyError, QuotaError)", "return []"),
            ("Exception", "return False"),
            ("httpx.HTTPError", "return {}"),
            ("sqlite3.OperationalError", "return set()"),
            ("TimeoutError", 'return b""'),
            ("ConnectionError", "return None"),
            ("subprocess.CalledProcessError", "return None"),
            ("ProviderError", "pass"),
            ("ProviderError", "sys.exit(0)"),
            ("ProviderError", "raise SystemExit(0)"),
        ]:
            with self.subTest(kind=kind, body=body):
                self.assertIn("UME-PY010", self.rules(swallow.format(kind=kind, body=body)))
        for kind, body in [
            ("(KeyError, FileNotFoundError)", "return None"),
            ("OSError", "return False"),
            ("SyntaxError", "return None"),
            ("yaml.YAMLError", "return []"),
            ("YAMLError", "return []"),
            ("json.JSONDecodeError", "return None"),
            ("S3ObjectMissingError", "return False"),
            ("NoSuchKey", "return None"),
            ("queue.Empty", "return None"),
            ("ProviderError as exc", "return {'error': str(exc)}"),
            ("ProviderError", "raise"),
            ("ProviderError", "sys.exit(1)"),
            ("ProviderError", "return 0"),
        ]:
            with self.subTest(kind=kind, body=body):
                self.assertNotIn("UME-PY010", self.rules(swallow.format(kind=kind, body=body)))
        self.assertNotIn(
            "UME-PY010",
            self.rules("def run():\n    try:\n        return call()\n    except ProviderError:\n        logger.warning('down')\n        return None\n"),
        )
        self.assertIn(
            "UME-PY010",
            self.rules("def find_user(key):\n    try:\n        return lookup(key)\n    except UserUnavailable:\n        return None\n"),
        )
        self.assertNotIn(
            "UME-PY010",
            self.rules("def find_user(key):\n    try:\n        return lookup(key)\n    except UserNotFoundError:\n        return None\n"),
        )
        broad_pass = self.rules("def run():\n    try:\n        call()\n    except Exception:\n        pass\n")
        self.assertIn("UME-PY007", broad_pass)
        self.assertNotIn("UME-PY010", broad_pass)

        self.assertIn("UME-PY008", self.rules("def should_retry() -> bool:\n    return True\n"))
        self.assertNotIn("UME-PY008", self.rules("def is_retryable() -> bool:\n    return True\n"))

        self.assertIn("UME-PY009", self.rules("from datetime import datetime\n\nnow = datetime.now()\n"))
        self.assertIn("UME-PY009", self.rules("from datetime import datetime\n\nnow = datetime.utcnow()\n"))
        self.assertNotIn("UME-PY009", self.rules("from datetime import datetime, timezone\n\nnow = datetime.now(timezone.utc)\n"))

        self.assertIn("UME-SEC005", self.rules("import subprocess\n\nsubprocess.run(cmd, shell=True)\n"))
        self.assertIn("UME-SEC005", self.rules("import os\n\nos.system(cmd)\n"))
        self.assertNotIn("UME-SEC005", self.rules("import subprocess\n\nsubprocess.run(['echo', 'ok'])\n"))

        self.assertIn("UME-SEC006", self.rules("import hashlib\n\ndigest = hashlib.md5(data)\n"))
        self.assertNotIn("UME-SEC006", self.rules("import hashlib\n\ndigest = hashlib.md5(data, usedforsecurity=False)\n"))

        self.assertIn("UME-NET001", self.rules("import requests\n\nrequests.get('https://example.com')\n"))
        self.assertNotIn("UME-NET001", self.rules("import requests\n\nrequests.get('https://example.com', timeout=5)\n"))

        self.assertIn("UME-TOOL001", self.rules("def broken(:\n"))

    def test_framework_and_migration_rules(self):
        dj = {"manage.py": ""}
        self.assertIn("UME-DJ001", self.rules("from myproj import settings\n", extras=dj))
        self.assertNotIn("UME-DJ001", self.rules("from django.conf import settings\n", extras=dj))
        self.assertIn("UME-DJ002", self.rules("from django.utils.safestring import mark_safe\n", extras=dj))
        self.assertNotIn("UME-DJ002", self.rules("from django.utils.html import format_html\n", extras=dj))

        sa = {"pyproject.toml": 'dependencies = ["sqlalchemy"]\n'}
        self.assertIn("UME-SA002", self.rules("from sqlalchemy import Column\n\nx = Column()\n", extras=sa))
        self.assertNotIn("UME-SA002", self.rules("from sqlalchemy.orm import mapped_column\n\nx = mapped_column()\n", extras=sa))
        self.assertIn("UME-SA003", self.rules("from sqlalchemy.orm import relationship\n\nitems = relationship('Item')\n", extras=sa))
        self.assertNotIn("UME-SA003", self.rules("from sqlalchemy.orm import relationship\n\nitems = relationship('Item', lazy='raise')\n", extras=sa))

        fapi = {"pyproject.toml": 'dependencies = ["fastapi"]\n'}
        self.assertIn("UME-FAPI004", self.rules("def sync(session):\n    session.commit()\n", "clients/vendor/manager.py", extras=fapi))
        self.assertNotIn("UME-FAPI004", self.rules("def sync(logger):\n    logger.flush()\n", "clients/vendor/manager.py", extras=fapi))
        self.assertNotIn(
            "UME-FAPI001",
            self.rules("@router.post('/x')\ndef create(stream):\n    stream.flush()\n", "app/routes.py", extras=fapi),
        )

        self.assertIn("UME-MIG001", self.rules("def upgrade():\n    op.drop_column('users', 'old')\n", "alembic/versions/001.py"))
        self.assertIn(
            "UME-MIG001",
            self.rules("def upgrade():\n    op.alter_column('users', 'name', nullable=False)\n", "alembic/versions/002.py"),
        )
        self.assertNotIn(
            "UME-MIG001",
            self.rules(
                "def upgrade():\n    op.alter_column('users', 'name', nullable=False, server_default='')\n",
                "alembic/versions/003.py",
            ),
        )

    def test_security_and_typescript_rules_and_lexer_fixes(self):
        self.assertIn("UME-SEC002", self.rules('API_KEY = "supersecret"\n'))
        self.assertNotIn("UME-SEC002", self.rules('API_KEY = os.environ["API_KEY"]\n'))
        self.assertIn("UME-SEC003", self.rules('const MY_API_KEY = "abcdef123";\n', "src/config.ts"))
        self.assertNotIn("UME-SEC003", self.rules('const MY_API_KEY = import.meta.env.VITE_KEY;\n', "src/config.ts"))
        token_prefix = "ghp_" + "A" * 24
        self.assertIn("UME-SEC004", self.rules(f'val = "{token_prefix}"\n'))
        self.assertNotIn("UME-SEC004", self.rules('val = "ghp_short"\n'))

        self.assertIn("UME-TS001", self.rules("const x: any = 1;\n", "src/a.ts"))
        self.assertNotIn("UME-TS001", self.rules('const msg = "Note: any user can view";\n', "src/a.ts"))
        self.assertIn("UME-TS001", self.rules('const glob = "src/*";\nconst x: any = 1;\n', "src/a.ts"))
        self.assertIn("UME-TS001", self.rules('const u = "https://example.com"; const x: any = 1;\n', "src/a.ts"))

        self.assertIn("UME-TS002", self.rules("const x = arr![0];\n", "src/a.ts"))
        self.assertIn("UME-TS002", self.rules("const y = fn!();\n", "src/a.ts"))
        self.assertNotIn("UME-TS002", self.rules('const msg = "(hello!)";\n', "src/a.ts"))

        self.assertIn("UME-TS003", self.rules("const bad_fn = (x: number): number => x;\n", "src/a.ts"))
        self.assertNotIn("UME-TS003", self.rules("const goodFn = (x: number): number => x;\n", "src/a.ts"))

        self.assertIn("UME-TS004", self.rules("type bad_type = string;\n", "src/a.ts"))
        self.assertNotIn("UME-TS004", self.rules('import type foo from "./foo";\n', "src/a.ts"))

        self.assertIn("UME-TS005", self.rules("const x = raw as unknown as Target;\n", "src/a.ts"))
        self.assertNotIn("UME-TS005", self.rules("const x: unknown = raw;\n", "src/a.ts"))

        react_pkg = {"package.json": '{"dependencies": {"react": "19.0.0"}}'}
        self.assertIn(
            "UME-REACT003",
            self.rules('const el = <div dangerouslySetInnerHTML={{ __html: raw }} />;\n', "src/A.tsx", extras=react_pkg),
        )
        self.assertIn(
            "UME-REACT003",
            self.rules("// eslint-disable-next-line react-hooks/exhaustive-deps\nuseEffect(() => {}, []);\n", "src/A.tsx", extras=react_pkg),
        )
        self.assertNotIn(
            "UME-REACT003",
            self.rules("const el = <div>{text}</div>;\n", "src/A.tsx", extras=react_pkg),
        )
        self.assertIn(
            "UME-REACT004",
            self.rules("const list = items.map((x, index) => <li key={index}>{x}</li>);\n", "src/A.tsx", extras=react_pkg),
        )
        self.assertIn(
            "UME-REACT004",
            self.rules("const list = items.map((x, idx) => (\n  <li key={idx}>{x}</li>\n));\n", "src/A.tsx", extras=react_pkg),
        )
        self.assertNotIn(
            "UME-REACT004",
            self.rules("const list = items.map((x) => <li key={x.id}>{x.name}</li>);\n", "src/A.tsx", extras=react_pkg),
        )
        self.assertNotIn(
            "UME-REACT004",
            self.rules("const panel = <Panel key={index} />;\n", "src/A.tsx", extras=react_pkg),
        )
        self.assertNotIn(
            "UME-REACT004",
            self.rules("const list = items.map((x, index) => <li key={x.id} data-key={index}>{x}</li>);\n", "src/A.tsx", extras=react_pkg),
        )
        self.assertIn(
            "UME-REACT004",
            self.rules("<p>Don't reorder</p>\nconst list = items.map((x, index) => <li key={index}>{x}</li>);\n", "src/A.tsx", extras=react_pkg),
        )
        self.assertIn(
            "UME-REACT005",
            self.rules("function Card() {\n  const v = useContext(ThemeContext);\n  return <div>{v}</div>;\n}\n", "src/A.tsx", extras=react_pkg),
        )
        self.assertIn(
            "UME-REACT005",
            self.rules(
                "function useTheme() {\n  return useContext(ThemeContext);\n}\nfunction Card() {\n  return <div>{useContext(ThemeContext)}</div>;\n}\n",
                "src/A.tsx",
                extras=react_pkg,
            ),
        )
        self.assertIn(
            "UME-REACT005",
            self.rules(
                "const useTheme = () => useContext(ThemeContext)\nconst Card = () => useContext(ThemeContext)\n",
                "src/A.tsx",
                extras=react_pkg,
            ),
        )
        self.assertIn(
            "UME-REACT005",
            self.rules(
                "function Banner() { return <p>It's fine</p>; }\nfunction Card() { return <div>{useContext(ThemeContext)}</div>; }\n",
                "src/A.tsx",
                extras=react_pkg,
            ),
        )
        self.assertNotIn(
            "UME-REACT005",
            self.rules("function useTheme(): { mode: string } {\n  return useContext(ThemeContext);\n}\n", "src/A.tsx", extras=react_pkg),
        )

        self.assertIn("UME-PY009", self.rules("from datetime import datetime\n\nx = datetime.now(None)\n"))
        self.assertIn("UME-PY009", self.rules("from datetime import datetime\n\nx = datetime.now(tz=None)\n"))
        self.assertIn("UME-PY009", self.rules("from datetime import datetime as dt\n\nx = dt.now()\n"))
        self.assertNotIn("UME-PY009", self.rules("from datetime import datetime as dt, timezone\n\nx = dt.now(timezone.utc)\n"))
        self.assertIn("UME-SEC005", self.rules("from os import system\n\nsystem('ls')\n"))
        self.assertIn("UME-SEC005", self.rules("from subprocess import run\n\nrun('ls', shell=True)\n"))
        self.assertIn("UME-SEC005", self.rules("import subprocess\n\nsubprocess.run('ls', shell=1)\n"))
        self.assertIn("UME-SEC005", self.rules("import subprocess\n\nsubprocess.getoutput('ls')\n"))
        self.assertIn("UME-SEC005", self.rules("import asyncio\n\nasyncio.create_subprocess_shell('ls')\n"))
        self.assertNotIn("UME-SEC005", self.rules("from subprocess import run\n\nrun(['ls'])\n"))
        self.assertIn("UME-SEC006", self.rules("from hashlib import md5 as digest\n\ndigest(b'x')\n"))
        self.assertIn("UME-SEC006", self.rules("from hashlib import new as hf_new\n\nhf_new('sha1')\n"))
        self.assertNotIn("UME-SEC006", self.rules("from hashlib import md5 as digest\n\ndigest(b'x', usedforsecurity=False)\n"))
        self.assertNotIn("UME-SEC006", self.rules("import hashlib\n\nhashlib.md5(b'x', usedforsecurity=flag)\n"))
        self.assertNotIn("UME-SEC006", self.rules("import hashlib\n\nhashlib.new('sha256')\n"))
        self.assertIn("UME-PY005", self.rules("from subprocess import run\n\nasync def f():\n    run(['ls'])\n"))
        self.assertIn("UME-TEST001", self.rules("from time import sleep\n\ndef test_x():\n    sleep(1)\n", "tests/test_x.py"))

        rules_out = subprocess.run(
            [sys.executable, str(K_CHECKER), "--list-rules"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        self.assertTrue(rules_out.startswith("| Rule | Enforced Check |\n| --- | --- |\n"))
        self.assertIn("UME-CMT001", rules_out)
        self.assertIn("UME-REACT005", rules_out)
        allow_out = subprocess.run(
            [sys.executable, str(K_CHECKER), "--list-allowances"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        self.assertIn("Text scale", allow_out)

    def test_mechanical_hook_blocks_staged_violation(self):
        hook_script = K_CHECKER.with_name("mechanical_hook.py")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
            (repo / "app.py").write_text("x = 1  # forbidden comment\n", encoding="utf-8")
            subprocess.run(["git", "add", "app.py"], cwd=repo, check=True)
            blocked = subprocess.run(
                [sys.executable, str(hook_script), "--mode", "git-pre-commit"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(1, blocked.returncode)
            self.assertIn("UME-CMT001", blocked.stderr)

            (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
            subprocess.run(["git", "add", "app.py"], cwd=repo, check=True)
            clean = subprocess.run(
                [sys.executable, str(hook_script), "--mode", "git-pre-commit"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(0, clean.returncode, clean.stderr)

    def test_claude_pre_commit_handles_git_global_options_and_vendor_skip(self):
        hook_script = K_CHECKER.with_name("mechanical_hook.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "nested"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
            (repo / "app.py").write_text("x = 1  # forbidden\n", encoding="utf-8")
            (repo / "vendor").mkdir()
            (repo / "vendor" / "lib.js").write_text("// vendored comment\nvar a_b = 1;\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, check=True)

            for command, cwd in (
                (f"git -C {repo} commit -m msg", str(root)),
                ("git --no-pager push origin main", str(repo)),
            ):
                with self.subTest(command=command):
                    payload = json.dumps({"cwd": cwd, "tool_input": {"command": command}})
                    blocked = subprocess.run(
                        [sys.executable, str(hook_script), "--mode", "claude-pre-commit"],
                        input=payload,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(2, blocked.returncode, blocked.stderr)
                    self.assertIn("UME-CMT001", blocked.stderr)
                    self.assertNotIn("vendor/lib.js", blocked.stderr)

            (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
            full_check = subprocess.run(
                [sys.executable, str(K_CHECKER), "--root", str(repo)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(0, full_check.returncode, full_check.stdout)


if __name__ == "__main__":
    unittest.main()
