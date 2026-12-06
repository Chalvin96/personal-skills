import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path


K_SPEC = importlib.util.spec_from_file_location(
    "validator", Path(__file__).with_name("validate-wayfinder-change.py")
)
assert K_SPEC and K_SPEC.loader
K_VALIDATOR = importlib.util.module_from_spec(K_SPEC)
K_SPEC.loader.exec_module(K_VALIDATOR)


class ValidatorTest(unittest.TestCase):
    def make_change(self) -> Path:
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        (root / "specs/cap").mkdir(parents=True)
        (root / "tickets").mkdir()
        (root / "tasks").mkdir()
        (root / "proposal.md").write_text("# Proposal\n", encoding="utf-8")
        (root / "specs/cap/spec.md").write_text("### Requirement: R-001\n", encoding="utf-8")
        (root / "tickets/index.md").write_text("# Tickets\n", encoding="utf-8")
        (root / "tickets/D-001-choice.md").write_text(
            "---\nid: D-001\ntype: research\nstatus: CLOSED\nblocking: true\n"
            "depends_on: []\nintegrated: true\n---\n\n# Choice\n\n"
            "## Decision\n\nUse it.\n\n## Consequences\n\nIt applies.\n",
            encoding="utf-8",
        )
        (root / "trd.md").write_text("# TRD\n\nD-001\n", encoding="utf-8")
        (root / "tasks/C-01-build.md").write_text(
            "---\nid: C-01\ndepends_on: []\n---\n\n# Build\n\n"
            "## Outcome\n\nWorking increment.\n\n## Scope\n\nOne module.\n\n"
            "## Procedure\n\nImplement it.\n\n## Tests and verification\n\nRun tests.\n\n"
            "## Rollback\n\nRevert.\n\n## Stop conditions\n\nStop on drift.\n",
            encoding="utf-8",
        )
        (root / "tasks.md").write_text("- [ ] C-01 Build\n", encoding="utf-8")
        return root

    def test_valid_change(self):
        self.assertEqual([], K_VALIDATOR.validate(self.make_change()))

    def test_rejects_unresolved_blocker(self):
        root = self.make_change()
        ticket = root / "tickets/D-001-choice.md"
        ticket.write_text(ticket.read_text().replace("CLOSED", "OPEN"))
        self.assertTrue(any("unresolved blocking" in e for e in K_VALIDATOR.validate(root)))

    def test_rejects_cycle_checkbox(self):
        root = self.make_change()
        cycle = root / "tasks/C-01-build.md"
        cycle.write_text(cycle.read_text() + "\n- [ ] C-02 Wrong\n")
        self.assertTrue(any("checkboxes belong" in e for e in K_VALIDATOR.validate(root)))

    def test_rejects_invalid_ticket_type(self):
        root = self.make_change()
        ticket = root / "tickets/D-001-choice.md"
        ticket.write_text(ticket.read_text().replace("type: research", "type: bogus"))
        self.assertTrue(any("invalid type" in e for e in K_VALIDATOR.validate(root)))

    def test_block_yaml_depends_on_catches_unknown_and_cycles(self):
        root = self.make_change()
        (root / "tickets/D-002-next.md").write_text(
            "---\nid: D-002\ntype: grilling\nstatus: CLOSED\nblocking: true\n"
            "depends_on:\n  - D-999\nintegrated: true\n---\n\n# Next\n\n"
            "## Decision\n\nDecided.\n\n## Consequences\n\nNoted.\n",
            encoding="utf-8",
        )
        (root / "trd.md").write_text("# TRD\n\nD-001\nD-002\n", encoding="utf-8")
        self.assertTrue(any("unknown dependency D-999" in e for e in K_VALIDATOR.validate(root)))

        (root / "tickets/D-001-choice.md").write_text(
            (root / "tickets/D-001-choice.md").read_text().replace("depends_on: []", "depends_on:\n  - D-002")
        )
        (root / "tickets/D-002-next.md").write_text(
            (root / "tickets/D-002-next.md").read_text().replace("D-999", "D-001")
        )
        self.assertTrue(any("ticket dependency cycle" in e for e in K_VALIDATOR.validate(root)))

    def test_rejects_unintegrated_closed_deferred_blocking_missing_trd_and_duplicates(self):
        root = self.make_change()
        ticket = root / "tickets/D-001-choice.md"
        ticket.write_text(ticket.read_text().replace("integrated: true", "integrated: false"))
        self.assertTrue(any("not integrated" in e for e in K_VALIDATOR.validate(root)))

        root2 = self.make_change()
        ticket2 = root2 / "tickets/D-001-choice.md"
        ticket2.write_text(ticket2.read_text().replace("status: CLOSED", "status: DEFERRED"))
        errors = K_VALIDATOR.validate(root2)
        self.assertTrue(any("deferred ticket cannot remain blocking" in e for e in errors))
        self.assertTrue(any("deferred ticket lacks rationale" in e for e in errors))

        root3 = self.make_change()
        (root3 / "trd.md").write_text("# TRD\n", encoding="utf-8")
        self.assertTrue(any("missing integrated decision D-001" in e for e in K_VALIDATOR.validate(root3)))

        root4 = self.make_change()
        (root4 / "tasks.md").write_text("- [ ] C-01 Build\n- [ ] C-01 Build\n", encoding="utf-8")
        self.assertTrue(any("duplicate cycle checkbox" in e for e in K_VALIDATOR.validate(root4)))


if __name__ == "__main__":
    unittest.main()
