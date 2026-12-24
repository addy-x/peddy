import random

import pytest

from peddy.bubble import WAIT_S, lowest, run as moved
from peddy.motion import FAST, JUMP, LOOP, NAP_EVERY, NEAR, SHOW, STRIDE, STRIDES, TRICKS, Motion, speed
from peddy.sources import Item

DT, ROOM = 0.02, 8
both = pytest.mark.parametrize("flies", [False, True])


def run(m, seconds, pace=95, left=0, right=3000, **more):
    return [m.step(DT, pace, left, right, ROOM, **more) for _ in range(round(seconds / DT))]


def test_less_left_is_slower_and_nothing_left_stops():
    got = [speed(v) for v in (1.0, 0.6, 0.3, 0.1, 0.01)]
    assert got == sorted(got, reverse=True) and got[-1] > 0
    assert speed(0.0) == speed(0.004) == 0
    assert speed(None) > 0


def test_a_long_line_waits_runs_and_stops_at_its_end():
    assert moved(0, 500, 85) == moved(WAIT_S, 500, 85) == 0
    assert moved(WAIT_S + 2, 500, 85) == 170 and moved(99, 500, 85) == 500


def test_the_item_with_the_least_energy_counts():
    assert lowest([Item("a", (), 0.9), Item("b", ()), Item("c", (), 0.2)]) == 0.2
    assert lowest([Item("b", ())]) is None and lowest([]) is None


@both
def test_it_stays_on_the_taskbar_and_moves_smoothly(flies):
    m = Motion(flies, 1500, rng=random.Random(3))
    poses = run(m, 300, left=1000, right=2000)
    assert all(1000 <= p.x <= 2000 and 0 <= p.up <= 2 * ROOM for p in poses)
    steps = [b.x - a.x for a, b in zip(poses, poses[1:])]
    assert max(map(abs, steps)) <= 1.1 * FAST * DT + 0.01
    assert max(abs(b - a) for a, b in zip(steps, steps[1:])) < 0.2   # no jerks
    assert any(s > 1 for s in steps) and any(s < -1 for s in steps) and any(s == 0 for s in steps)


@both
def test_it_looks_where_it_goes(flies):
    poses = run(Motion(flies, 1500, rng=random.Random(5)), 200)
    wrong = [1 for a, b in zip(poses, poses[1:]) if abs(b.x - a.x) > 0.5 and (b.x - a.x) * b.face < 0]
    assert len(wrong) < len(poses) * 0.01


@pytest.mark.parametrize("name", [*TRICKS, None])
def test_a_trick_ends_as_it_began_and_stays_on_the_taskbar(name):
    trick = TRICKS.get(name, JUMP)
    m = Motion(name in ("Manto", "Twirl", "Mochi", "Bloop", "Echo", "Zip"), 1500, trick, rng=random.Random(1))
    run(m, 0.4)
    m.do_trick()
    poses = run(m, trick.seconds - 2 * DT)
    assert m.trick_u is not None and all(0 <= p.up <= (2 * ROOM if name != "Manto" else 2 * LOOP + ROOM) for p in poses)
    assert len({(p.lean, p.high, round(p.face, 1), round(p.up)) for p in poses}) > 8
    assert name in (None, "Manto", "Hugo", "Lime") or any(p.look == "trick" for p in poses)     # the last two have rows of drawings
    last = trick.at(0.999)
    assert last.spin % 360 < 2 or last.spin % 360 > 358
    assert abs(last.high - 1) < 0.02 and last.turn > 0.98 and last.up < 0.02
    run(m, 0.1)
    assert m.trick_u is None


@both
def test_nothing_left_or_put_to_bed_it_lands_and_sleeps(flies):
    for more in ({"pace": 0}, {"sleep": True}):
        m = Motion(flies, 1500, rng=random.Random(1))
        run(m, 20)
        pose = run(m, 5, **more)[-1]
        assert pose.look == "sleep" and pose.up == 0
        assert run(m, 1, **more)[-1].x == pose.x
        assert run(m, 30)[-1].x != pose.x and not m.asleep   # and wakes up again


def test_it_naps_now_and_then():
    m = Motion(False, 1500, rng=random.Random(2))
    asleep = [p.look == "sleep" for p in run(m, 2 * NAP_EVERY[1])]
    assert 0 < sum(asleep) < len(asleep) / 4


@both
def test_it_waits_while_the_bubble_is_open(flies):
    m = Motion(flies, 1500, rng=random.Random(1))
    run(m, 10)
    poses = run(m, 8, still=True)
    assert poses[-1].x == poses[100].x and poses[-1].look != "sleep"


@both
def test_put_elsewhere_it_comes_down_and_stays_near(flies):
    m = Motion(flies, 200, rng=random.Random(4))
    run(m, 5)
    m.hang(DT, 300)
    m.drop(2000, 0, 400)
    down = [p.up for p in run(m, 6)]
    assert down[0] > 350 and down[-1] <= ROOM
    assert all(abs(p.x - 2000) <= NEAR + 1 for p in run(m, 300))
    assert any(abs(p.x - 2000) > 2 * NEAR for p in run(m, 900))   # later it goes about again


@pytest.mark.parametrize("look", [1, -1])
def test_the_loop_is_a_way_through_the_air_with_the_nose_in_front(look):
    m = Motion(True, 1500, TRICKS["Manto"], rng=random.Random(1))
    run(m, 0.4)
    m.face = look
    m.do_trick()
    poses = run(m, 2.36)
    assert max(p.up for p in poses) > 1.8 * LOOP
    assert (poses[-1].x - poses[0].x) * look > 50
    jumps = [abs(b.x - a.x) + abs(b.up - a.up) for a, b in zip(poses, poses[1:])]
    assert max(jumps) < 9
    top = max(poses, key=lambda p: p.up)
    assert 150 <= top.lean % 360 <= 210          # upside down at the top
    turns = [(b.lean - a.lean) % 360 for a, b in zip(poses, poses[1:])]
    assert all(t < 45 or t > 340 for t in turns)


def test_a_crawler_stays_on_the_ground_and_glides_in_pulls():
    m = Motion(False, 1500, rng=random.Random(4), crawls=True)
    m.trick_in = 999
    poses = run(m, 120, left=1000, right=2000)
    going = [(a, b) for a, b in zip(poses, poses[1:]) if a.look == b.look == "move" and a.phase < b.phase and a.face == b.face]
    assert all(p.lean == 0 for p in poses) and all(a.up == 0 for a, _ in going) and len(going) > 1000
    fast = [abs(b.x - a.x) for a, b in going if 0.4 < a.phase < 0.6]
    slow = [abs(b.x - a.x) for a, b in going if a.phase < 0.08 or a.phase > 0.92]
    assert sum(fast) / len(fast) > 2 * sum(slow) / len(slow)
    assert max(abs(b.x - a.x) for a, b in zip(poses, poses[1:])) < FAST * DT      # never a jump


@pytest.mark.parametrize("kind", [{"flies": False}, {"flies": True}, {"flies": False, "crawls": True}])
def test_in_one_place_it_still_walks_turns_and_does_tricks(kind):
    m = Motion(x=1500, trick=TRICKS["Donut"], rng=random.Random(7), **kind)
    poses = run(m, 240, stay=True)
    assert all(abs(p.x - 1500) < 1 for p in poses) and m.x == 1500
    assert len({round(p.phase, 1) for p in poses if p.look == "move"}) > 5 and {-1, 1} <= {p.face for p in poses}
    assert any(p.look == "trick" for p in poses)
    m.drop(1800, 0, 0)
    assert run(m, 20, stay=True)[-1].x == 1800
    assert len({round(p.x) for p in run(m, 60)}) > 50        # let go, it goes about again


def test_tricks_of_drawings_run_through_their_row_and_all_get_their_turn():
    m, seen = Motion(False, 1500, rng=random.Random(2), crawls=True, shows=3), set()
    for _ in range(20):
        m.do_trick()
        poses = [p for p in run(m, SHOW + 0.1) if p.look.startswith("show")]
        assert len({p.look for p in poses}) == 1 and poses[-1].phase > 0.98
        assert [p.phase for p in poses] == sorted(p.phase for p in poses) and all(p.high == 1 and p.lean == 0 for p in poses)
        seen.add(poses[0].look)
        run(m, 1)
    assert seen == {"show0", "show1", "show2"} and m.trick_u is None


def test_short_legs_take_more_steps_for_the_same_way():
    rounds = {}
    for stride in (STRIDE, STRIDES["Hugo"]):
        m, turned, before = Motion(False, 1500, rng=random.Random(3), stride=stride), 0.0, 0.0
        for _ in range(2000):
            m.step(0.02, 80, 0, 3000, 11)
            turned, before = turned + (m.phase - before) % 1 * (m.phase > 0), m.phase
        rounds[stride] = turned
    assert rounds[STRIDES["Hugo"]] > 1.3 * rounds[STRIDE]


def test_the_drawn_tricks_of_a_built_in_pet_take_their_own_time():
    m = Motion(False, 1500, TRICKS["Hugo"], rng=random.Random(1), shows=4)
    m.do_trick()
    looks = [m.step(0.02, 80, 0, 3000, 11).look for _ in range(round(TRICKS["Hugo"].seconds / 0.02) + 3)]
    assert looks.count(f"show{m.show}") * 0.02 == pytest.approx(TRICKS["Hugo"].seconds, abs=0.05)


def test_a_drawn_walk_does_not_rock_and_ends_with_both_feet_down():
    m = Motion(False, 1500, rng=random.Random(3), shows=4, drawn=True)
    poses = [m.step(0.02, 80, 0, 3000, 11) for _ in range(6000)]
    walks = [p for p in poses if p.look == "move" and abs(p.face) == 1]
    assert len(walks) > 500 and all(p.lean == 0 and p.up == 0 for p in walks)
    ends = [a.phase % 0.5 for a, b in zip(poses, poses[1:]) if a.look == "move" and b.look == "stand"]
    assert ends and all(e > 0.4 for e in ends)     # just before a foot passes the other, as when it stands
