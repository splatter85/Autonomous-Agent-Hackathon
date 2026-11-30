"""ECH-9 shared receiving core: pure cases, and shadow equivalence with the Hermes _compare path. No I/O."""
import hashlib
import itertools
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'receiving'))

import receiving_core as core  # noqa: E402
import reconcile  # noqa: E402
PIN = '6b2bc9dcae7a5c72dc7484aead992a74686dcecffd2faa57a78a591a3cc35f25'  # Codex ECH-9 canonical bytes


class ComparePair(unittest.TestCase):
    def test_cases(self):
        cases = [((5, 5), None), ((0, 0), None), ((None, None), None), ((7, 5), ('over', 2)),
                 ((4, 5), ('short', 1)), ((0, 5), ('short', 5)), ((5, 0), ('over', 5)),
                 ((3, None), ('left-only', None)), ((None, 3), ('right-only', None)),
                 ((0, None), ('left-only', None)), ((None, 0), ('right-only', None))]
        for args, want in cases:
            with self.subTest(args):
                self.assertEqual(core.compare_pair(*args), want)

    def test_rejects_bad_values(self):
        for bad in (-1, True, False, 1.0, '3', [1]):
            with self.subTest(bad):
                with self.assertRaises(ValueError):
                    core.compare_pair(bad, 1)
                with self.assertRaises(ValueError):
                    core.compare_pair(1, bad)

    def test_file_matches_the_pin(self):
        data = (Path(core.__file__)).read_bytes()
        self.assertNotIn(bytes([13]), data)
        self.assertEqual(hashlib.sha256(data).hexdigest(), PIN)


class ShadowEquivalence(unittest.TestCase):
    """For every in-scope item the core path and the old _compare path give identical results."""

    QTY = (0, 3, 5, None)
    UNITS = ((), ('each',), (' EACH ',), ('EACH',), ('ea',), ('unknown',), ('each', 'case'))

    def options(self):
        yield None
        for qty, units, rows in itertools.product(self.QTY, self.UNITS, (1, 2)):
            yield (qty, list(units), rows)

    def test_grid(self):
        checked = skipped = 0
        for o, s, c in itertools.product(self.options(), repeat=3):
            given = {'po': o[1] if o else [], 'slip': s[1] if s else [], 'dock': c[1] if c else []}
            rows = {'po': o[2] if o else 0, 'slip': s[2] if s else 0, 'dock': c[2] if c else 0}
            q = [x[0] if x else None for x in (o, s, c)]
            present = (o is not None, s is not None, c is not None)
            if not reconcile._core_scope(*q, present, given, rows, single=True):
                skipped += 1
                continue
            old = reconcile._old_checks(*q, *present, given)
            new = reconcile._core_checks(*q, present)
            self.assertEqual(old, new, (o, s, c))
            for key in old:
                if old[key]:
                    self.assertEqual(list(old[key]), list(new[key]))
            checked += 1
        self.assertGreater(checked, 50)
        self.assertGreater(skipped, 0)

    def test_scope_rules(self):
        scope = reconcile._core_scope
        ok = {'po': 1, 'slip': 1, 'dock': 1}
        none = {'po': [], 'slip': [], 'dock': []}
        each = {'po': ['each'], 'slip': ['each'], 'dock': ['each']}
        three = (True, True, True)
        gap = (True, False, True)
        self.assertTrue(scope(5, None, 5, gap, none, ok, single=True))
        self.assertTrue(scope(5, 5, 5, three, each, ok, single=True))

    def test_each_fallback_trigger(self):
        scope = reconcile._core_scope
        ok = {'po': 1, 'slip': 1, 'dock': 1}
        three, gap = (True, True, True), (True, False, True)
        each = {'po': ['each'], 'slip': ['each'], 'dock': ['each']}
        cases = {
            'each needs all three rows': (5, None, 5, gap, each, ok),
            'non-literal EACH': (5, 5, 5, three, {**each, 'po': ['EACH']}, ok),
            'non-literal spaced': (5, 5, 5, three, {**each, 'dock': [' each']}, ok),
            'partial units': (5, 5, 5, three, {**each, 'dock': []}, ok),
            'other unit': (5, 5, 5, three, {'po': ['ea'], 'slip': ['ea'], 'dock': ['ea']}, ok),
            'unknown': (5, 5, 5, three, {'po': ['unknown']} | {'slip': ['unknown'], 'dock': ['unknown']}, ok),
            'multiple units': (5, 5, 5, three, {**each, 'po': ['each', 'case']}, ok),
            'duplicate rows': (5, None, 5, gap, {'po': [], 'slip': [], 'dock': []}, {**ok, 'po': 2}),
            'unreadable': (5, None, None, (True, True, True), {'po': [], 'slip': [], 'dock': []}, ok),
            'unitless but one unit': (5, None, 5, gap, {'po': ['each'], 'slip': [], 'dock': []}, ok),
        }
        for name, args in cases.items():
            with self.subTest(name):
                self.assertFalse(scope(*args, single=True))

    def test_shipment_and_revision_fallbacks(self):
        scope = reconcile._core_scope
        ok = {'po': 1, 'slip': 1, 'dock': 1}
        none = {'po': [], 'slip': [], 'dock': []}
        gap = (True, False, True)
        self.assertTrue(scope(5, None, 5, gap, none, ok, single=True))
        self.assertFalse(scope(5, None, 5, gap, none, ok, single=False))   # more than one shipment, or a known revision


if __name__ == '__main__':
    unittest.main()
