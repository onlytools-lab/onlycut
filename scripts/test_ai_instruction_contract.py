#!/usr/bin/env python3
"""Guard the cross-agent entry points and the canonical ONLYTOOLS Skill contract."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent.parent
ENTRY_POINTS = (
    "CLAUDE.md",
    "GEMINI.md",
    "CODEX.md",
    ".github/copilot-instructions.md",
)
REQUIRED_REFERENCES = (
    "AGENTS.md",
    "onlytools.config.json",
    "skills/onlytools-product-engineering/SKILL.md",
)

class InstructionContractTests(unittest.TestCase):
    def test_all_agent_entry_points_reference_same_sources(self):
        for relative in ENTRY_POINTS:
            with self.subTest(path=relative):
                body = (ROOT / relative).read_text(encoding="utf-8")
                for reference in REQUIRED_REFERENCES:
                    self.assertIn(reference, body)

    def test_canonical_instructions_keep_release_authorization_gate(self):
        body = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for phrase in (
            "Do not publish a public Release",
            "push a release tag",
            "explicit user approval",
            "NOT TESTED",
            "Draft PRs",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)

    def test_skill_has_cross_stack_and_evidence_boundaries(self):
        body = (ROOT / "skills/onlytools-product-engineering/SKILL.md").read_text(encoding="utf-8")
        for phrase in (
            "Cross-stack validation",
            "Tauri / web frontend",
            ".NET / WPF / WiX",
            "NOT TESTED",
            "Release readiness (preparation is not authorization)",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)

if __name__ == "__main__":
    unittest.main(verbosity=2)
