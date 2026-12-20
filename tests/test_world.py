from emergence_foundry.sim.world import World


def test_items_appear_over_time():
    world = World(seed=1)
    assert world.items == {}
    world.run_until(100)
    assert len(world.items) > 0
    assert any("appeared" in e for e in world.events)


def test_move_and_walls():
    world = World(size=3)
    assert "Blocked" in world.move("south")  # (0, 0) is a corner
    world.move("north")
    world.move("east")
    assert world.robot == (1, 1)
    assert "Unknown direction" in world.move("up")


def test_pick_requires_same_cell():
    world = World(size=3)
    world.items["box"] = (1, 0)
    assert "but the robot is at" in world.pick("box")
    world.move("east")
    assert world.pick("box") == "Picked up box."
    assert world.carrying == ["box"]
    assert "box" not in world.items


def test_scan_only_sees_nearby_items():
    world = World(size=5, scan_range=2)
    world.items["near"] = (1, 1)
    world.items["far"] = (4, 4)
    assert set(world.scan()["visible_items"]) == {"near"}


def test_snapshot_round_trip_preserves_state_and_isolates_copies():
    world = World(seed=7, spawn_interval=(3, 8), item_ttl=25)
    world.run_until(40)
    world.move("north")
    snap = world.snapshot()
    copy = World.from_snapshot(snap, seed=1)
    assert copy.snapshot() == snap
    copy.run_until(100)  # the copy's future must not leak into the original
    assert world.snapshot() == snap


def test_from_snapshot_keeps_the_pending_spawn_time():
    world = World(seed=3, spawn_interval=(3, 8))
    world.run_until(10)
    copy = World.from_snapshot(world.snapshot(), seed=99)
    count = copy.spawn_count
    copy.run_until(world.next_spawn_at + 0.5)  # events at exactly t fire after run(until=t)
    assert copy.spawn_count == count + 1


def test_items_expire_after_ttl():
    world = World(seed=1, spawn_interval=(3, 3), max_items=1, item_ttl=5)
    world.run_until(3.5)
    assert len(world.items) == 1
    world.run_until(8.5)
    assert world.expired == 1
