import subprocess
import sys
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

K_SCRIPT = Path(__file__).parents[1] / "skills" / "ume-implement" / "scripts" / "check_final_report.py"


def load_module():
    spec = spec_from_file_location("check_final_report", K_SCRIPT)
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def make_repo(root):
    git(root, "init", "-q")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "base")
    base = git(root, "rev-parse", "HEAD")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "head")
    return base, git(root, "rev-parse", "HEAD")


def report(base="155a374", head="cd72ad9", visual="visual proof: not applicable — prose-only change, nothing runs"):
    return (
        "- Changed: retry now stops after three attempts.\n"
        f"- Base {base}, final head {head}.\n"
        "- Checks: `mechanical_check.py --diff-stdin` → No mechanical findings; pytest 12 passed.\n"
        f"- {visual}\n"
        "- Choices: kept the existing backoff.\n"
        "- Gaps: none.\n"
    )


def pr_body(proof):
    return (
        "## Problem\n\nRetries never stop.\n\n"
        "## Solution\n\nCap retries at three.\n\n"
        "## Behaviour Changes\n\n- A fourth failure raises.\n\n"
        f"## Proof\n\n{proof}\n"
        "🤖 Generated with [Claude Code](https://claude.com/claude-code)\n"
    )


K_GOOD_PROOF = (
    "- Proven at cd72ad9: `pytest -q` → 12 passed.\n"
    "- Skipped: visual proof, not applicable; the change has no UI.\n"
)


class CheckFinalReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checker = load_module()

    def assert_reports(self, problems, expected):
        self.assertTrue(any(expected in problem for problem in problems), problems)

    def test_complete_report_passes(self):
        self.assertEqual(self.checker.check_report(report(), None), [])

    def test_before_after_capture_passes(self):
        visual = "visual proof: before /tmp/base.txt shows 4 retries, after /tmp/head.txt shows 3"
        self.assertEqual(self.checker.check_report(report(visual=visual), None), [])

    def test_report_drift_is_reported(self):
        cases = {
            "no base": (report().replace("Base 155a374, ", ""), "no base revision"),
            "no head": (report().replace(", final head cd72ad9", ""), "no final head"),
            "no visual line": (report(visual="screenshots attached"), "no 'visual proof:' line"),
            "gap without reason": (report(visual="visual proof: Pending"), "<label> — <reason>"),
            "capture without before": (report(visual="visual proof: after.png"), "before and after"),
            "no mechanical run": (report().replace("`mechanical_check.py --diff-stdin` → No mechanical findings; ", ""), "mechanical checker"),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(name):
                self.assert_reports(self.checker.check_report(text, None), expected)

    def test_report_revisions_are_tied_to_repo(self):
        with tempfile.TemporaryDirectory() as root:
            base, head = make_repo(Path(root))
            repo = self.checker.RepoRevisions(Path(root))
            self.assertEqual(self.checker.check_report(report(base[:7], head[:7]), repo), [])
            stale = self.checker.check_report(report(base[:7], base[:9]), repo)
            unknown = self.checker.check_report(report("deadbee", head[:7]), repo)
        self.assert_reports(stale, "is not the repository HEAD")
        self.assert_reports(unknown, "is not a commit")

    def test_pr_body_passes(self):
        self.assertEqual(self.checker.check_pr_body(pr_body(K_GOOD_PROOF), None), [])

    def test_pr_body_allows_closes_trailer(self):
        self.assertEqual(self.checker.check_pr_body(pr_body(K_GOOD_PROOF + "\nCloses #12\n"), None), [])

    def test_pr_body_drift_is_reported(self):
        cases = {
            "wrong sections": (pr_body(K_GOOD_PROOF).replace("## Behaviour Changes", "## Test plan"), "in order"),
            "unlabelled claim": (pr_body(K_GOOD_PROOF + "- pytest passes locally.\n"), "must start with one of"),
            "proven without revision": (pr_body(K_GOOD_PROOF.replace(" at cd72ad9", "")), "names no revision"),
            "pending without action": (pr_body(K_GOOD_PROOF + "- Pending: soon\n"), "what runs next"),
            "no visual proof": (pr_body("- Proven at cd72ad9: `pytest -q` → 12 passed.\n"), "no visual proof"),
            "empty section": (pr_body(K_GOOD_PROOF).replace("Cap retries at three.", ""), "'Solution' is empty"),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(name):
                self.assert_reports(self.checker.check_pr_body(text, None), expected)

    def test_pr_body_proven_must_name_final_head(self):
        with tempfile.TemporaryDirectory() as root:
            base, head = make_repo(Path(root))
            repo = self.checker.RepoRevisions(Path(root))
            current = self.checker.check_pr_body(pr_body(K_GOOD_PROOF.replace("cd72ad9", head[:7])), repo)
            stale = self.checker.check_pr_body(pr_body(K_GOOD_PROOF.replace("cd72ad9", base[:7])), repo)
        self.assertEqual(current, [])
        self.assert_reports(stale, "not the final head")

    def test_cli_exit_codes(self):
        clean = subprocess.run(
            [sys.executable, str(K_SCRIPT), "--pr-body"], input=pr_body(K_GOOD_PROOF), capture_output=True, text=True, check=False
        )
        dirty = subprocess.run(
            [sys.executable, str(K_SCRIPT)], input="Done.\n", capture_output=True, text=True, check=False
        )
        with tempfile.TemporaryDirectory() as root:
            no_repo = subprocess.run(
                [sys.executable, str(K_SCRIPT), "--repo", root], input=report(), capture_output=True, text=True, check=False
            )
        self.assertEqual((clean.returncode, clean.stdout), (0, ""))
        self.assertEqual(dirty.returncode, 1)
        self.assertEqual(no_repo.returncode, 2)


if __name__ == "__main__":
    unittest.main()
