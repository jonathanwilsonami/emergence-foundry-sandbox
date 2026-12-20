import random

import pytest

from emergence_foundry.selection.allocation import Stats, equal, ocba, ocba_targets
from emergence_foundry.selection.procedure import ComputeClock, select_under_budget


def _stats(spec):
    out = {}
    for name, values in spec.items():
        s = Stats()
        for v in values:
            s.add(v)
        out[name] = s
    return out


def test_stats_match_textbook_formulas():
    s = _stats({"a": [1.0, 2.0, 4.0]})["a"]
    assert s.n == 3 and s.mean == pytest.approx(7 / 3)
    assert s.var == pytest.approx(((1 - 7 / 3) ** 2 + (2 - 7 / 3) ** 2 + (4 - 7 / 3) ** 2) / 2)


def test_equal_picks_least_sampled_in_order():
    stats = _stats({"a": [1, 2], "b": [1], "c": [1]})
    assert equal(stats, 2) == "b"


def test_ocba_targets_favour_close_competitors_and_sum_to_one():
    stats = _stats({"best": [10, 11, 9, 10], "close": [9.5, 10, 9, 9.7], "far": [2, 3, 1, 2]})
    t = ocba_targets(stats)
    assert sum(t.values()) == pytest.approx(1.0)
    assert t["close"] > t["far"]
    assert t["best"] > t["far"]


def test_ocba_samples_n0_first():
    stats = _stats({"a": [1, 2, 3], "b": [1]})
    assert ocba(stats, 2) == "b"


def test_compute_clock_cuts_off_at_the_deadline():
    clock = ComputeClock(budget=5)
    assert clock.charge(3)
    assert not clock.charge(3)
    assert clock.used == 5 and clock.wasted == 2
    with pytest.raises(ValueError):
        clock.charge(0)


def _sampler(means, cost=1.0, violate=()):
    def sample(name, k):
        rng = random.Random(hash((name, k)))
        return means[name] + rng.gauss(0, 1), name in violate, cost

    return sample


def test_selection_finds_a_clear_winner_with_enough_budget():
    means = {"a": 0.0, "b": 3.0, "c": 1.0}
    res = select_under_budget(list(means), _sampler(means), ocba, budget=60, n0=2, fallback="a")
    assert res.status == "selected" and res.chosen == "b"
    assert sum(res.reps.values()) == 60


def test_deadline_miss_falls_back():
    means = {"a": 0.0, "b": 3.0, "c": 1.0}
    res = select_under_budget(list(means), _sampler(means), equal, budget=4, n0=2, fallback="a")
    assert res.status == "deadline_miss" and res.chosen == "a"


def test_constraint_filters_and_abstains():
    means = {"a": 0.0, "b": 3.0}
    res = select_under_budget(
        list(means), _sampler(means, violate={"b"}), equal, budget=20, n0=2, fallback="a", alpha=0.1
    )
    assert res.chosen == "a" and res.feasible == {"a": True, "b": False}
    res = select_under_budget(
        list(means), _sampler(means, violate={"a", "b"}), equal, budget=20, n0=2, fallback="a", alpha=0.1
    )
    assert res.status == "abstained"
