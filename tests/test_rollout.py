from emergence_foundry.sim.policies import POLICIES
from emergence_foundry.sim.rollout import derive_seed, drive, rollout
from emergence_foundry.sim.world import World


def _snapshot():
    world = World(seed=11, spawn_interval=(3, 8), item_ttl=25, log_events=False)
    drive(world, "home_center", 20, seed=1)
    return world.snapshot()


def test_derive_seed_is_stable_and_key_sensitive():
    assert derive_seed(1, "a", 2) == derive_seed(1, "a", 2)
    assert derive_seed(1, "a", 2) != derive_seed(1, "a", 3)


def test_rollout_is_reproducible_and_does_not_touch_the_snapshot():
    snap = _snapshot()
    before = repr(snap)
    for name in POLICIES:
        assert rollout(snap, name, 30, seed=5) == rollout(snap, name, 30, seed=5)
    assert repr(snap) == before


def test_different_seeds_give_different_futures():
    snap = _snapshot()
    outcomes = {rollout(snap, "home_center", 30, seed=k) for k in range(30)}
    assert len(outcomes) > 1


def test_drive_advances_time_by_the_horizon_and_world_keeps_running():
    world = World(seed=2, spawn_interval=(3, 8), log_events=False)
    drive(world, "sweep", 15, seed=0)
    assert world.env.now == 15
    drive(world, "scan_random_walk", 10, seed=0)  # a second policy can take over
    assert world.env.now == 25


def test_policies_collect_items():
    snap = _snapshot()
    assert sum(rollout(snap, "greedy_nearest", 30, seed=k).collected for k in range(10)) > 0
