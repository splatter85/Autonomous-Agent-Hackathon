"""Agentware ETHOS Convergence & Hardening (ECH-9) shared receiving core.

Interface v1. Canonical implementation authored in the Codex entry by the
ECH-9 Codex Sol worker for joint use by the Codex and Hermes entries.
"""


def compare_pair(left: int | None, right: int | None) -> tuple[str, int | None] | None:
    """Compare the left count against the right reference.

    Use None only for an absent count. Handle unreadable inputs before calling.
    """
    for count in (left, right):
        if count is not None and (type(count) is not int or count < 0):
            raise ValueError("Counts must be nonnegative integers or None")
    if left == right:
        return None
    if right is None:
        return "left-only", None
    if left is None:
        return "right-only", None
    if left > right:
        return "over", left - right
    return "short", right - left
