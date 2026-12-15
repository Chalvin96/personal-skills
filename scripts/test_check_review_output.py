import subprocess
import sys
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

K_SCRIPT = Path(__file__).parents[1] / "skills" / "ume-review" / "scripts" / "check_review_output.py"

K_FINDING = (
    "**warning** · reliability.md · src/store.py:76 → overlapping first runs can fail while enabling WAL\n"
    "\n"
    "Each saver opens its own connection, so two first runs can switch journal mode together.\n"
    "\n"
    "---\n"
    "\n"
    "Serialize first-time setup across both workflows.\n"
)
K_TAIL = "\n## Checks\n\n- pytest: 12 passed\n\n**Request changes**\n"


def load_module():
    spec = spec_from_file_location("check_review_output", K_SCRIPT)
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class CheckReviewOutputTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checker = load_module()

    def check(self, text, **options):
        return self.checker.check_review(text, **options)

    def test_well_formed_review_passes(self):
        self.assertEqual(self.check(K_FINDING + K_TAIL), [])

    def test_no_findings_review_passes(self):
        self.assertEqual(self.check("No findings.\n\n## Checks\n\n- ruff: clean\n\nApprove\n"), [])

    def test_markdown_link_and_backticked_locations_pass(self):
        linked = K_FINDING.replace("src/store.py:76", "[src/store.py:76](/abs/src/store.py:76)")
        backticked = K_FINDING.replace("src/store.py:76", "`src/store.py:76`")
        self.assertEqual(self.check(linked + K_TAIL), [])
        self.assertEqual(self.check(backticked + K_TAIL), [])

    def test_separator_inside_suggestion_fence_is_ignored(self):
        fenced = K_FINDING + "\n~~~suggestion\n---\n~~~\n"
        self.assertEqual(self.check(fenced + K_TAIL), [])

    def test_header_drift_is_reported(self):
        cases = {
            "unknown severity": (K_FINDING.replace("**warning**", "**high**"), "severity 'high'"),
            "unknown origin": (K_FINDING.replace("reliability.md", "concurrency"), "origin 'concurrency'"),
            "bad location": (K_FINDING.replace("src/store.py:76", "src/store.py"), "is not 'path:line'"),
            "missing arrow": (K_FINDING.replace(" → ", " - "), "needs ' → '"),
            "rule id summary": (
                K_FINDING.replace("overlapping first runs can fail while enabling WAL", "UME-PY010 handler"),
                "rule ID UME-PY010",
            ),
            "terse summary": (
                K_FINDING.replace("overlapping first runs can fail while enabling WAL", "E501"),
                "too short",
            ),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(name):
                problems = self.check(text + K_TAIL)
                self.assertTrue(any(expected in problem for problem in problems), problems)

    def test_block_drift_is_reported(self):
        cases = {
            "no separator": (K_FINDING.replace("---\n", ""), "exactly one '---'"),
            "no assessment": (
                K_FINDING.replace("Each saver opens its own connection, so two first runs can switch journal mode together.\n\n", ""),
                "no assessment",
            ),
            "no fix": (K_FINDING.replace("Serialize first-time setup across both workflows.\n", ""), "no fix"),
            "tight separator": (K_FINDING.replace("\n---\n\n", "---\n\n"), "blank line on both sides"),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(name):
                problems = self.check(text + K_TAIL)
                self.assertTrue(any(expected in problem for problem in problems), problems)

    def test_review_must_open_with_findings(self):
        problems = self.check("This PR adds a cache.\n\n" + K_FINDING + K_TAIL)
        self.assertTrue(any("must open with a finding" in problem for problem in problems), problems)

    def test_warning_needs_request_changes_verdict(self):
        problems = self.check(K_FINDING + K_TAIL.replace("**Request changes**", "**Approve**"))
        self.assertTrue(any("need 'Request changes'" in problem for problem in problems), problems)

    def test_suggestion_allows_approve(self):
        suggestion = K_FINDING.replace("**warning** · reliability.md", "**suggestion** · naming.md")
        self.assertEqual(self.check(suggestion + K_TAIL.replace("**Request changes**", "Verdict: Approve")), [])

    def test_verdict_count_is_checked(self):
        missing = self.check(K_FINDING + "\n## Checks\n\n- pytest: 12 passed\n")
        doubled = self.check(K_FINDING + K_TAIL + "\nComment\n")
        self.assertTrue(any("found 0" in problem for problem in missing), missing)
        self.assertTrue(any("found 2" in problem for problem in doubled), doubled)

    def test_inline_comment_omits_location_and_verdict(self):
        inline = K_FINDING.replace(" · src/store.py:76", "")
        self.assertEqual(self.check(inline, inline=True), [])
        problems = self.check(K_FINDING, inline=True)
        self.assertTrue(any("omits the location" in problem for problem in problems), problems)

    def test_cli_exit_codes(self):
        clean = subprocess.run(
            [sys.executable, str(K_SCRIPT)], input=K_FINDING + K_TAIL, capture_output=True, text=True, check=False
        )
        dirty = subprocess.run(
            [sys.executable, str(K_SCRIPT)], input="Looks good to me.\n", capture_output=True, text=True, check=False
        )
        self.assertEqual((clean.returncode, clean.stdout), (0, ""))
        self.assertEqual(dirty.returncode, 1)
        self.assertIn("must open with a finding", dirty.stdout)


if __name__ == "__main__":
    unittest.main()
