"""Shared ECH-9 receiving-core pilot, authored jointly by Codex and Hermes. INTERFACE_VERSION 1.

Codex and Hermes each vendor these exact bytes privately; neither edits its copy alone. Pure, standard library
only: no I/O, no imports, no wording, no units, no scope rules. Each host decides which items it passes in and
maps the codes below to its own report text, flags, state and receipts.

  compare_pair(left, right) -> None | (flag, magnitude)

LEFT and RIGHT are quantities (int) or None. None means the source has no row, never zero; 0 is a present value.
  None                          equal, or both missing
  ('over', left - right)        left > right
  ('short', right - left)       left < right
  ('left-only', None)           only left is present
  ('right-only', None)          only right is present
Negative numbers, bools and anything that is not an int (or None) raise ValueError.
"""

INTERFACE_VERSION = 1


def _check(value):
    if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
        raise ValueError(f'quantity must be a non-negative int or None, got {value!r}')


def compare_pair(left, right):
    _check(left)
    _check(right)
    if left is None and right is None:
        return None
    if right is None:
        return ('left-only', None)
    if left is None:
        return ('right-only', None)
    if left > right:
        return ('over', left - right)
    if left < right:
        return ('short', right - left)
    return None
