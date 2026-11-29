"""Source-only Prompt 2 contract checks (no role, network or desk mutation)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROMPT = ROOT.parents[1] / 'setup/PROMPT_02_BUILD_OPERATOR_V0_14.md'
EXPECTED_COMPONENTS = {'OPERATOR.md', 'SKILLS.md', 'LESSONS.md',
                       'DIRECTOR_ADVICE.md', 'ITERATIVE_RESEARCH.md', 'TASK_BOUNDARY.md', 'README.md'}


class OperatorSourceTest(unittest.TestCase):
    def test_guide_opens_with_the_owner_supplied_paragraph(self):
        prefix = '**What the Operator is and why you use it.**'
        (expected,) = [line[2:] for line in PROMPT.read_text(encoding='utf-8').splitlines()
                       if line.startswith('> ' + prefix)]
        actual = (ROOT / 'OPERATOR.md').read_text(encoding='utf-8').splitlines()
        self.assertEqual(actual[0], expected)

    def test_relative_links_in_the_package_are_valid(self):
        self.assertTrue(EXPECTED_COMPONENTS.issubset(p.name for p in ROOT.glob('*.md')))
        for name in sorted(EXPECTED_COMPONENTS):
            text = (ROOT / name).read_text(encoding='utf-8')
            for link in re.findall(r'\]\(([^)]+)\)', text):
                with self.subTest(document=name, link=link):
                    # Prompt 3 skill procedures live in receiving/; everything else is a suit component.
                    if not link.startswith('receiving/'):
                        self.assertIn(link, EXPECTED_COMPONENTS)
                    self.assertTrue((ROOT / link).resolve().is_relative_to(ROOT))
                    self.assertTrue((ROOT / link).is_file())

    def test_task_boundary_names_the_objective_guide_menu_and_notes(self):
        text = (ROOT / 'TASK_BOUNDARY.md').read_text(encoding='utf-8')
        for expected in ('`current-objectives.json`', 'approved work order',
                         '`operator/OPERATOR.md`', '`operator/SKILLS.md`', '`operator/LESSONS.md`'):
            with self.subTest(reference=expected):
                self.assertIn(expected, text)

    def test_skill_menu_routes_to_both_detailed_procedures(self):
        text = (ROOT / 'SKILLS.md').read_text(encoding='utf-8')
        self.assertIn('(DIRECTOR_ADVICE.md)', text)
        self.assertIn('(ITERATIVE_RESEARCH.md)', text)


if __name__ == '__main__':
    unittest.main()
