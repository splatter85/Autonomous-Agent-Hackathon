"""Source-only Prompt 2 contract checks (no role, network or desk mutation)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROMPT = ROOT.parents[1] / 'setup/PROMPT_02_BUILD_OPERATOR_V0_14.md'
EXPECTED_COMPONENTS = {'OPERATOR.md', 'SKILLS.md', 'LESSONS.md',
                       'DIRECTOR_ADVICE.md', 'ITERATIVE_RESEARCH.md', 'TASK_BOUNDARY.md', 'README.md'}
# Prompt 3 skill procedures the menu may link, exactly.
RECEIVING_SKILLS = {'receiving/ORDER_STEP.md', 'receiving/MATCH_SHIPMENT.md', 'receiving/RECONCILE_AND_REPORT.md',
                    'receiving/DELIVER_RESULT.md', 'calendar/CALENDAR_INVITES.md'}
# Prompt 3B resilience procedures the menu links.
RESILIENCE_SKILLS = {'resilience/WORK_ORDER.md', 'resilience/DATA_CHECKS.md',
                     'resilience/AMBIGUITY.md', 'resilience/ACTION_SAFETY.md'}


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
                    self.assertIn(link, EXPECTED_COMPONENTS | RECEIVING_SKILLS | RESILIENCE_SKILLS)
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

    def test_menu_links_every_resilience_skill_and_their_links_resolve(self):
        menu = (ROOT / 'SKILLS.md').read_text(encoding='utf-8')
        self.assertIn('## Resilience', menu)
        for name in sorted(RESILIENCE_SKILLS):
            with self.subTest(skill=name):
                self.assertIn(f']({name})', menu)
                path = ROOT / name
                self.assertTrue(path.is_file())
                text = path.read_text(encoding='utf-8')
                self.assertRegex(text, r'(?m)^## Procedure$')
                for link in re.findall(r'\]\(([^)#]+)\)', text):
                    self.assertTrue((path.parent / link).resolve().is_file(), link)


if __name__ == '__main__':
    unittest.main()
