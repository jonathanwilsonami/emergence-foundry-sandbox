from pathlib import Path

import pytest

from emergence_foundry.experiments import rq1
from emergence_foundry.experiments.manifest import Manifest

SMOKE = Path(__file__).parent.parent / "experiments" / "manifests" / "rq1_smoke.toml"


def _tiny():
    m = Manifest.load(SMOKE)
    return Manifest(**{**m.__dict__, "macroreps": 1, "decisions": 2, "oracle_reps": 20})


def test_example_manifests_are_valid():
    for path in SMOKE.parent.glob("*.toml"):
        Manifest.load(path)


def test_invalid_manifest_is_rejected(tmp_path):
    bad = SMOKE.read_text().replace('fallback_policy = "home_center"', 'fallback_policy = "nope"')
    path = tmp_path / "bad.toml"
    path.write_text(bad)
    with pytest.raises(ValueError, match="fallback_policy"):
        Manifest.load(path)


def test_benchmark_is_reproducible_and_complete():
    m = _tiny()
    first, second = list(rq1.run(m)), list(rq1.run(m))
    assert first == second
    decisions = [r for kind, r in first if kind == "decision"]
    assert len(decisions) == m.decisions * len(m.budgets) * len(m.methods)
    for r in decisions:
        assert r["compute_used"] <= r["budget"] + 1e-9
    summary = rq1.summarize(decisions)
    assert len(summary) == len(m.budgets) * len(m.methods)
    assert "| Budget |" in rq1.summary_table(summary)


def test_methods_share_samples_so_bigger_budgets_never_use_fewer_reps():
    m = _tiny()
    decisions = [r for kind, r in rq1.run(m) if kind == "decision" and r["method"] == "equal"]
    by_state = {}
    for r in decisions:
        by_state.setdefault((r["macrorep"], r["decision"]), []).append(r["total_reps"])
    for reps in by_state.values():
        assert reps == sorted(reps)
