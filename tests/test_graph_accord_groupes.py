"""Unit tests for the agreement figure helpers (no database)."""

from graph_accord_groupes import RAMP, order_groups, ramp_color


def test_ramp_color_endpoints_and_clamping():
    assert ramp_color(0.0, RAMP) == RAMP[0]
    assert ramp_color(1.0, RAMP) == RAMP[-1]
    assert ramp_color(-1.0, RAMP) == RAMP[0]
    assert ramp_color(2.0, RAMP) == RAMP[-1]


def _rows(pairs):
    # (type, a, b, n, p, lo, hi, ok) as returned by the mart query
    return [("tous", a, b, 100, p, p - 0.05, p + 0.05, True) for a, b, p in pairs]


def test_order_groups_puts_blocs_together_and_is_stable():
    # Two blocs: A-B agree, C-D agree, cross-bloc agreement is low.
    rows = _rows(
        [("A", "B", 0.9), ("C", "D", 0.9), ("A", "C", 0.2),
         ("A", "D", 0.2), ("B", "C", 0.2), ("B", "D", 0.2)]
    )  # fmt: skip
    order = order_groups(rows)
    assert {frozenset(order[:2]), frozenset(order[2:])} == {frozenset("AB"), frozenset("CD")}
    assert order == order_groups(list(reversed(rows)))
