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
